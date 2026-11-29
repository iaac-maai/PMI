"""A3 IFC-to-construction work package mapping (PMI, Teammate A, Stage A3).

Deterministic, read-only mapping of the IfcColumn / IfcBeam / IfcSlab elements
of the four frozen IFC4 models (V1, V2_Columns, V3_Slab, V4_Beams) to proposed
construction work packages, using the PMI trade taxonomy grouping rule
(trade, storey, zone) from DATA SETS/pmi_synth.

Evidence classes used throughout the outputs:
  VERIFIED_IFC_FACT        read directly from the IFC (GlobalId, tag, storey,
                           type, material name, Qto NetVolume, grid axes)
  DERIVED_GEOMETRY         computed by IfcOpenShell from the exported bodies
                           (bounding box, centre, grid reference)
  PROPOSED_GROUPING        this stage's work packages and zones
  ENGINEERING_ASSUMPTION   statements that need engineering approval
  UNSUPPORTED_OR_MISSING   information the IFC / taxonomy does not provide

No durations, costs, crews, reinforcement, formwork or curing data are
produced. Inputs (IFC, RVT, A2 audit) are only read; their hashes are checked
before and after the run.

Usage:
    python -I a3_mapping.py              # writes deliverables to this folder
    python -I -m pytest tests -q -p no:cacheprovider
"""
import csv
import hashlib
import io
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True

import ifcopenshell  # noqa: E402
import ifcopenshell.geom  # noqa: E402
import ifcopenshell.util.element as ue  # noqa: E402
import ifcopenshell.util.placement as up  # noqa: E402
import ifcopenshell.util.unit as uu  # noqa: E402

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
RESEARCH = PROJECT.parent
A2_DIR = PROJECT / "06_A2_IFC_Revision_Audit"
A2_REPORTS = A2_DIR / "reports"
TAXONOMY_CONFIG = RESEARCH / "DATA SETS" / "pmi_synth" / "pmi_synth" / "default_config.yaml"
TAXONOMY_SPEC = RESEARCH / "DATA SETS" / "pmi_synth" / "gnn_synthetic_generator_spec.md"

VERSIONS = ["V1", "V2_Columns", "V3_Slab", "V4_Beams"]
REFERENCE = "V1"
IFC = {
    "V1": PROJECT / "01_Baseline_V1" / "PMI_Frame_V1_IFC4.ifc",
    "V2_Columns": PROJECT / "02_Revisions" / "V2_Columns" / "PMI_Frame_V2_Columns_IFC4.ifc",
    "V3_Slab": PROJECT / "02_Revisions" / "V3_Slab" / "PMI_Frame_V3_Slab_IFC4.ifc",
    "V4_Beams": PROJECT / "02_Revisions" / "V4_Beams" / "PMI_Frame_V4_Beams_IFC4.ifc",
}
RVT = {
    "V1": PROJECT / "01_Baseline_V1" / "PMI_Frame_V1.rvt",
    "V2_Columns": PROJECT / "02_Revisions" / "V2_Columns" / "PMI_Frame_V2_Columns.rvt",
    "V3_Slab": PROJECT / "02_Revisions" / "V3_Slab" / "PMI_Frame_V3_Slab.rvt",
    "V4_Beams": PROJECT / "02_Revisions" / "V4_Beams" / "PMI_Frame_V4_Beams.rvt",
}
A2_FILES = ["A2_IFC_Element_Inventory.csv", "A2_GlobalId_Comparison.csv",
            "A2_Element_Change_Register.csv", "A2_Quantity_Delta_Report.csv",
            "A2_Material_Audit.csv", "A2_IFC_Revision_Validation.md", "A2_Input_Manifest.json"]

STRUCTURAL = ["IfcColumn", "IfcBeam", "IfcSlab"]
CLASS_CODE = {"IfcColumn": "COL", "IfcBeam": "BEAM", "IfcSlab": "SLAB"}
EXPECTED_ELEMENTS = 123
GRID_TOL_M = 0.005      # element centre to grid axis (5 mm)
VOLUME_TOL = 1e-6       # m3, element / package reconciliation
A2_CLASS_TOL = 0.0005   # m3, A2 class totals are reported to 3 decimals

# PMI trade taxonomy (DATA SETS/pmi_synth): IfcColumn, IfcBeam, IfcSlab(FLOOR) -> trade
# "structure", phase 2 "Frame"; grouping rule (trade, storey, zone). The taxonomy has
# no sub-activity level, so these categories are NOT proposed as supported.
TAXONOMY_TRADE = {"trade": "structure", "phase": 2, "phase_name": "Frame"}
TAXONOMY_CLASSES = {"IfcColumn", "IfcBeam", "IfcSlab"}
UNSUPPORTED_ACTIVITY_CATEGORIES = ["formwork", "reinforcement", "concreting", "inspection",
                                   "stripping", "curing"]
NOT_PRODUCED = ["durations", "costs", "crew sizes", "resource-feasible schedule",
                "reinforcement quantities", "formwork quantities", "curing periods",
                "precedence / construction sequence"]

EVIDENCE_CLASSES = {
    "VERIFIED_IFC_FACT": "Read directly from the frozen IFC4 file (entity attributes, relationships, "
                         "Qto_*BaseQuantities written by the Revit exporter).",
    "DERIVED_GEOMETRY": "Computed by IfcOpenShell from the exported Body geometry in project coordinates "
                        "(metres); not authored in the IFC.",
    "PROPOSED_GROUPING": "Work packages and zones proposed by this stage from the PMI taxonomy rule "
                         "(trade, storey, zone); not approved.",
    "ENGINEERING_ASSUMPTION": "Statement required for construction use that has not been approved by "
                              "engineering.",
    "UNSUPPORTED_OR_MISSING": "Information that neither the IFC nor the PMI taxonomy provides.",
}

ASSUMPTIONS = [
    {"id": "EA-01", "statement": "One construction zone per storey (whole floor). No pour breaks or "
     "construction joints are defined in the IFC; finer zoning needs an approved pour plan.",
     "affects": "zone_id of every package", "status": "REQUIRES_ENGINEERING_APPROVAL"},
    {"id": "EA-02", "statement": "Columns are grouped with the storey that contains them in the IFC "
     "(their base storey); each column package covers the columns from that storey up to the next.",
     "affects": "column packages", "status": "REQUIRES_ENGINEERING_APPROVAL"},
    {"id": "EA-03", "statement": "Beams and slabs of the same storey are separate packages "
     "(one package per IFC class) although they may be cast monolithically; merging them is an "
     "engineering decision.", "affects": "beam and slab packages",
     "status": "REQUIRES_ENGINEERING_APPROVAL"},
    {"id": "EA-04", "statement": "Package concrete volume = sum of Revit-exported NetVolume, which is "
     "net of Revit join cut-backs (slabs keep slab-column and slab-beam overlap, columns keep "
     "column-beam overlap). Joined concrete is therefore counted once, in the element Revit assigns "
     "it to; reassigning it between packages (e.g. for pour planning) is an engineering decision.",
     "affects": "net_volume_m3", "status": "REQUIRES_ENGINEERING_APPROVAL"},
    {"id": "EA-05", "statement": "Trade 'structure' / phase 2 'Frame' is taken from the PMI synthetic "
     "generator taxonomy (indicative, 'to be completed and versioned').",
     "affects": "trade, phase", "status": "REQUIRES_ENGINEERING_APPROVAL"},
]


# --------------------------------------------------------------------------- io helpers
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r6(v):
    return None if v is None else round(float(v), 6)


def csv_text(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})
    return buf.getvalue()


def fingerprint(global_ids):
    return hashlib.sha256("\n".join(sorted(global_ids)).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------- grid
def grid_axes(f):
    """All IfcGridAxis as (grid_gid, tag, (x0,y0), (x1,y1)) in project metres."""
    s = uu.calculate_unit_scale(f)
    out = []
    for g in f.by_type("IfcGrid"):
        m = up.get_local_placement(g.ObjectPlacement)
        for ax in list(g.UAxes or []) + list(g.VAxes or []) + list(g.WAxes or []):
            pts = [p.Coordinates for p in ax.AxisCurve.Points]
            world = []
            for p in (pts[0], pts[-1]):
                x, y = p[0], p[1]
                world.append(((m[0][0] * x + m[0][1] * y + m[0][3]) * s,
                              (m[1][0] * x + m[1][1] * y + m[1][3]) * s))
            out.append((g.GlobalId, ax.AxisTag, world[0], world[1]))
    return out


def natural_key(tag):
    return (0, int(tag), "") if str(tag).isdigit() else (1, 0, str(tag))


def axis_families(axes, tol=GRID_TOL_M):
    """Group unique axes by direction. Returns (families, issues); each family is
    a list of (tag, coordinate) sorted by coordinate, where coordinate is the
    signed offset of the axis along the family normal."""
    issues = []
    unique = {}
    for gid, tag, p0, p1 in axes:
        key = (tag, round(p0[0], 3), round(p0[1], 3), round(p1[0], 3), round(p1[1], 3))
        unique.setdefault(key, (tag, p0, p1))
    fams = defaultdict(dict)
    for tag, p0, p1 in unique.values():
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        n = math.hypot(dx, dy)
        dx, dy = dx / n, dy / n
        if dx < 0 or (abs(dx) < 1e-9 and dy < 0):
            dx, dy = -dx, -dy
        dkey = (round(dx, 4), round(dy, 4))
        coord = -dy * p0[0] + dx * p0[1]          # offset along the normal (-dy, dx)
        if tag in fams[dkey] and abs(fams[dkey][tag] - coord) > tol:
            issues.append("axis %s defined at two positions" % tag)
        fams[dkey][tag] = coord
    families = {}
    for d, v in fams.items():
        axes = sorted(v.items(), key=lambda kv: kv[1])
        # orient each family so that coordinates increase with the tag order (A->D, 1->4)
        sign = -1.0 if natural_key(axes[0][0]) > natural_key(axes[-1][0]) else 1.0
        families[d] = {"sign": sign, "axes": sorted(((t, sign * c) for t, c in v.items()),
                                                     key=lambda kv: kv[1])}
    if len(families) != 2:
        issues.append("expected 2 axis directions, found %d" % len(families))
    else:
        (a, b) = list(families)
        if abs(a[0] * b[0] + a[1] * b[1]) > 1e-3:
            issues.append("grid is not orthogonal")
    return families, issues


def grid_reference(centre, bbox_min, bbox_max, families, tol=GRID_TOL_M):
    """Grid reference of an element from its plan centre and bounding box.
    Returns (ref, status). Status: INTERSECTION (on one axis of each family),
    ON_AXIS_BETWEEN (on one axis, between two consecutive axes of the other),
    AREA (covers a range of axes in both directions), AMBIGUOUS / OFF_GRID."""
    if len(families) != 2:
        return "", "NO_GRID"
    parts = []
    for d, fam in sorted(families.items()):
        axes = fam["axes"]
        nx, ny = -d[1] * fam["sign"], d[0] * fam["sign"]
        c = nx * centre[0] + ny * centre[1]
        corners = [nx * x + ny * y for x in (bbox_min[0], bbox_max[0]) for y in (bbox_min[1], bbox_max[1])]
        lo, hi = min(corners), max(corners)
        on = [t for t, v in axes if abs(v - c) <= tol]
        inside = [t for t, v in axes if lo - tol <= v <= hi + tol]
        below = [t for t, v in axes if v < c - tol]
        above = [t for t, v in axes if v > c + tol]
        if len(on) == 1 and len(inside) <= 1:
            parts.append(("on", on[0]))
        elif len(inside) >= 2:
            parts.append(("range", "%s-%s" % (inside[0], inside[-1])))
        elif below and above:
            parts.append(("between", "%s-%s" % (below[-1], above[0])))
        else:
            return "", "OFF_GRID"
    kinds = sorted(k for k, _ in parts)
    # letter axes (A..D) first, number axes (1..4) second when tags allow it
    parts.sort(key=lambda p: (not p[1][:1].isalpha(), p[1]))
    if kinds == ["on", "on"]:
        return "%s-%s" % (parts[0][1], parts[1][1]), "INTERSECTION"
    if "on" in kinds and len(set(kinds)) == 2 and "range" not in kinds:
        return "/".join(p[1] for p in parts), "ON_AXIS_BETWEEN"
    if kinds == ["range", "range"]:
        return "/".join(p[1] for p in parts), "AREA"
    return "/".join(p[1] for p in parts), "AMBIGUOUS"


# --------------------------------------------------------------------------- extraction
def containment_path(el):
    path = []
    c = ue.get_container(el)
    while c is not None:
        path.append("%s:%s" % (c.is_a(), c.Name))
        c = ue.get_aggregate(c)
    return " < ".join(path)


def storey_of(el):
    c = ue.get_container(el)
    while c is not None and not c.is_a("IfcBuildingStorey"):
        c = ue.get_aggregate(c)
    return c


def net_volume(el, f):
    """Qto_*BaseQuantities.NetVolume in m3, or (None, 'MISSING')."""
    vs = uu.calculate_unit_scale(f, "VOLUMEUNIT")
    for rel in getattr(el, "IsDefinedBy", []) or []:
        q = rel.RelatingPropertyDefinition if rel.is_a("IfcRelDefinesByProperties") else None
        if q is not None and q.is_a("IfcElementQuantity"):
            for x in q.Quantities:
                if x.is_a("IfcQuantityVolume") and x.Name == "NetVolume" and x.Unit is None:
                    return float(x.VolumeValue) * vs, "%s.NetVolume" % q.Name
    return None, "MISSING"


def extract(version, path):
    f = ifcopenshell.open(str(path))
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    ls = uu.calculate_unit_scale(f)
    families, grid_issues = axis_families(grid_axes(f))
    storeys = sorted(f.by_type("IfcBuildingStorey"), key=lambda s: s.Elevation)
    storey_info = [{"global_id": s.GlobalId, "name": s.Name, "elevation_m": r6(s.Elevation * ls),
                    "storey_code": "S%02d" % i} for i, s in enumerate(storeys)]
    code_of = {s["global_id"]: s["storey_code"] for s in storey_info}
    elements = []
    for cls in STRUCTURAL:
        for el in sorted(f.by_type(cls), key=lambda e: e.GlobalId):
            st = storey_of(el)
            sh = ifcopenshell.geom.create_shape(settings, el)
            v = sh.geometry.verts
            xs, ys, zs = v[0::3], v[1::3], v[2::3]
            bmin, bmax = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
            centre = tuple((a + b) / 2 for a, b in zip(bmin, bmax))
            ref, ref_status = grid_reference(centre, bmin, bmax, families)
            vol, vol_src = net_volume(el, f)
            mat = ue.get_material(el, should_skip_usage=False)
            t = ue.get_type(el)
            elements.append({
                "version": version, "global_id": el.GlobalId, "tag": el.Tag, "ifc_class": cls,
                "name": el.Name, "type_name": t.Name if t else None,
                "storey_name": st.Name if st else None, "storey_global_id": st.GlobalId if st else None,
                "storey_code": code_of.get(st.GlobalId) if st else None,
                "storey_elevation_m": r6(st.Elevation * ls) if st else None,
                "containment_path": containment_path(el),
                "material_association": mat.is_a() if mat else "NONE",
                "material_names": "|".join(sorted({m.Name for m in ue.get_materials(el)})),
                "net_volume_m3": r6(vol), "net_volume_source": vol_src,
                "bbox_min": tuple(r6(x) for x in bmin), "bbox_max": tuple(r6(x) for x in bmax),
                "centre": tuple(r6(x) for x in centre),
                "grid_ref": ref, "grid_ref_status": ref_status,
            })
    meta = {"storeys": storey_info, "grid_families": {
                "%+.4f,%+.4f" % d: [(t, r6(c)) for t, c in fam["axes"]] for d, fam in sorted(families.items())},
            "grid_count": len(f.by_type("IfcGrid")), "grid_issues": grid_issues,
            "zones_in_file": len(f.by_type("IfcZone")), "spaces_in_file": len(f.by_type("IfcSpace")),
            "length_unit_scale_to_m": ls}
    return elements, meta


# --------------------------------------------------------------------------- A2 evidence
def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_a2():
    inv = read_csv(A2_REPORTS / "A2_IFC_Element_Inventory.csv")
    reg = read_csv(A2_REPORTS / "A2_Element_Change_Register.csv")
    qd = read_csv(A2_REPORTS / "A2_Quantity_Delta_Report.csv")
    manifest = json.loads((A2_REPORTS / "A2_Input_Manifest.json").read_text(encoding="utf-8"))
    return {
        "inventory": {(r["version"], r["global_id"]): r for r in inv},
        "changes": {(r["comparison"].split("->")[1], r["global_id"]): r for r in reg},
        "class_totals": {(r["comparison"].split("->")[1], r["ifc_class"]): float(r["authored_m3_revision"])
                         for r in qd if r["level"] == "class"},
        "manifest": manifest,
    }


def element_flags(el, a2):
    """Validation flags and revision status for one element, from A2 evidence."""
    flags = []
    inv = a2["inventory"].get((el["version"], el["global_id"]))
    if inv is None:
        flags.append("NOT_IN_A2_INVENTORY")
    else:
        if inv.get("authored_qto_anomaly"):
            flags.append("A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED")
        a2v = float(inv["authored_volume_m3"]) if inv["authored_volume_m3"] else None
        if a2v is None or el["net_volume_m3"] is None or abs(a2v - el["net_volume_m3"]) > VOLUME_TOL:
            flags.append("VOLUME_DIFFERS_FROM_A2")
    if el["net_volume_m3"] is None:
        flags.append("NET_VOLUME_MISSING")
    if "C30/37" in (el["material_names"] or ""):
        flags.append("STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE")
    if el["grid_ref_status"] not in ("INTERSECTION", "ON_AXIS_BETWEEN", "AREA"):
        flags.append("GRID_REF_" + el["grid_ref_status"])
    if el["version"] == REFERENCE:
        status = "REFERENCE"
    else:
        ch = a2["changes"].get((el["version"], el["global_id"]))
        status = ("%s:%s" % (ch["change_status"], ch["change_kind"])) if ch else "NOT_IN_A2_REGISTER"
    return flags, status


# --------------------------------------------------------------------------- packages
def package_key(el):
    return (el["storey_code"], CLASS_CODE[el["ifc_class"]], "Z01")


def package_id(key):
    storey, cls, zone = key
    return "A3-WP-%s-%s-%s" % (storey, cls, zone)


def build_packages(elements_by_version):
    """Group every element into exactly one package per version. IDs are
    stable when the member GlobalId set equals the reference package's set;
    otherwise the package gets a version suffix and is flagged."""
    ref_members = {}
    out = {}
    for ver in VERSIONS:
        groups = defaultdict(list)
        for el in elements_by_version[ver]:
            groups[package_key(el)].append(el)
        pkgs = []
        for key in sorted(groups):
            members = sorted(groups[key], key=lambda e: e["global_id"])
            gids = [m["global_id"] for m in members]
            fp = fingerprint(gids)
            base_id = package_id(key)
            if ver == REFERENCE:
                ref_members[base_id] = fp
                pid, id_status = base_id, "REFERENCE"
            elif ref_members.get(base_id) == fp:
                pid, id_status = base_id, "STABLE_SAME_MEMBERS_AS_V1"
            else:
                pid, id_status = "%s-%s" % (base_id, ver), ("MEMBERSHIP_CHANGED_NEW_ID" if base_id in ref_members
                                                           else "NEW_PACKAGE")
            vols = [m["net_volume_m3"] for m in members]
            pkgs.append({
                "version": ver, "work_package_id": pid, "base_id": base_id, "id_status": id_status,
                "membership_fingerprint": fp, "ifc_class": members[0]["ifc_class"],
                "storey_code": key[0], "storey_name": members[0]["storey_name"],
                "storey_global_id": members[0]["storey_global_id"], "zone_id": key[2],
                "element_count": len(members), "element_global_ids": gids,
                "net_volume_m3": None if any(v is None for v in vols) else r6(sum(vols)),
                "members": members,
            })
        out[ver] = pkgs
    return out


def package_warnings(pkg):
    w = ["ZONE_IS_WHOLE_STOREY_REQUIRES_APPROVAL (EA-01)", "PROPOSED_NOT_APPROVED"]
    flags = Counter(f for m in pkg["members"] for f in m["flags"])
    for f, n in sorted(flags.items()):
        w.append("%s x%d" % (f, n))
    if pkg["net_volume_m3"] is None:
        w.append("PACKAGE_VOLUME_INCOMPLETE")
    if pkg["id_status"] not in ("REFERENCE", "STABLE_SAME_MEMBERS_AS_V1"):
        w.append("ID_NOT_STABLE_REVIEW_REQUIRED")
    return w


def rationale(pkg):
    cls = pkg["ifc_class"]
    extra = {"IfcColumn": "columns contained in %s (base storey; EA-02)",
             "IfcBeam": "beams contained in %s",
             "IfcSlab": "slabs contained in %s"}[cls] % pkg["storey_name"]
    return ("PMI taxonomy rule (trade, storey, zone): %s -> trade 'structure' (phase 2 Frame); %s; "
            "single zone per storey (EA-01); one package per IFC class (EA-03)." % (cls, extra))


# --------------------------------------------------------------------------- revisions
def revision_impacts(packages, a2):
    """Package, class and total concrete volume changes vs V1, with direct
    (type change) and indirect (join geometry) element counts from A2."""
    rows = []
    ref = {p["base_id"]: p for p in packages[REFERENCE]}
    for ver in VERSIONS[1:]:
        comp = "%s->%s" % (REFERENCE, ver)
        for p in packages[ver]:
            r = ref.get(p["base_id"])
            kinds = Counter()
            for m in p["members"]:
                kinds[m["revision_status"]] += 1
            direct = sum(n for k, n in kinds.items() if k.endswith("DIRECT_TYPE_CHANGE")
                         or k.endswith("DIRECT_ATTRIBUTE_CHANGE"))
            indirect = sum(n for k, n in kinds.items() if k.endswith("INDIRECT_GEOMETRY_CHANGE"))
            unchanged = sum(n for k, n in kinds.items() if k.startswith("UNCHANGED"))
            other = p["element_count"] - direct - indirect - unchanged
            impact = ("DIRECT" if direct else "INDIRECT_JOIN_GEOMETRY" if indirect else
                      "NONE" if not other else "REVIEW")
            v0 = r["net_volume_m3"] if r else None
            delta = None if v0 is None or p["net_volume_m3"] is None else r6(p["net_volume_m3"] - v0)
            rows.append({"comparison": comp, "level": "package", "id": p["work_package_id"],
                         "reference_id": r["work_package_id"] if r else "", "ifc_class": p["ifc_class"],
                         "storey_code": p["storey_code"], "v1_net_volume_m3": v0,
                         "revision_net_volume_m3": p["net_volume_m3"], "delta_m3": delta,
                         "direct_elements": direct, "indirect_elements": indirect,
                         "unchanged_elements": unchanged, "unclassified_elements": other,
                         "impact_type": impact, "a2_reference_m3": "", "reconciled_with_a2": "",
                         "note": "" if r else "no V1 package with this base id"})
        for cls in STRUCTURAL + ["TOTAL"]:
            sel = lambda v: [p for p in packages[v] if cls == "TOTAL" or p["ifc_class"] == cls]
            v0 = r6(sum(p["net_volume_m3"] for p in sel(REFERENCE)))
            v1 = r6(sum(p["net_volume_m3"] for p in sel(ver)))
            a2v = (sum(a2["class_totals"][(ver, c)] for c in STRUCTURAL) if cls == "TOTAL"
                   else a2["class_totals"][(ver, cls)])
            direct = sum(r["direct_elements"] for r in rows if r["comparison"] == comp and r["level"] == "package"
                         and (cls == "TOTAL" or r["ifc_class"] == cls))
            indirect = sum(r["indirect_elements"] for r in rows if r["comparison"] == comp and r["level"] == "package"
                           and (cls == "TOTAL" or r["ifc_class"] == cls))
            unchanged = sum(r["unchanged_elements"] for r in rows if r["comparison"] == comp and r["level"] == "package"
                            and (cls == "TOTAL" or r["ifc_class"] == cls))
            rows.append({"comparison": comp, "level": "class" if cls != "TOTAL" else "total", "id": cls,
                         "reference_id": cls, "ifc_class": cls if cls != "TOTAL" else "",
                         "storey_code": "", "v1_net_volume_m3": v0, "revision_net_volume_m3": v1,
                         "delta_m3": r6(v1 - v0), "direct_elements": direct, "indirect_elements": indirect,
                         "unchanged_elements": unchanged, "unclassified_elements": "",
                         "impact_type": ("DIRECT" if direct else "INDIRECT_JOIN_GEOMETRY" if indirect else "NONE"),
                         "a2_reference_m3": r6(a2v),
                         "reconciled_with_a2": abs(v1 - a2v) <= A2_CLASS_TOL, "note": ""})
    return rows


# --------------------------------------------------------------------------- outputs
SPATIAL_FIELDS = [
    "version", "global_id", "fact_tag", "fact_ifc_class", "fact_name", "fact_type_name",
    "fact_storey_code", "fact_storey_name", "fact_storey_global_id", "fact_storey_elevation_m",
    "fact_containment_path", "fact_material_association", "fact_material_names",
    "fact_net_volume_m3", "fact_net_volume_source",
    "derived_bbox_min_x_m", "derived_bbox_min_y_m", "derived_bbox_min_z_m",
    "derived_bbox_max_x_m", "derived_bbox_max_y_m", "derived_bbox_max_z_m",
    "derived_centre_x_m", "derived_centre_y_m", "derived_centre_z_m",
    "derived_grid_ref", "derived_grid_ref_status",
    "a2_revision_status", "validation_flags"]
PACKAGE_FIELDS = [
    "version", "work_package_id", "id_status", "membership_fingerprint", "ifc_class",
    "storey_code", "storey_name", "storey_global_id", "zone_id", "element_count", "net_volume_m3",
    "quantity_source", "proposed_trade", "proposed_phase", "candidate_activity_categories",
    "unsupported_activity_categories", "mapping_rationale", "engineering_approval_status",
    "validation_warnings", "element_global_ids"]
MAP_FIELDS = ["version", "global_id", "ifc_class", "fact_tag", "fact_storey_code", "derived_grid_ref",
              "work_package_id", "assignment_rule", "net_volume_m3", "quantity_source",
              "a2_revision_status"]
IMPACT_FIELDS = ["comparison", "level", "id", "reference_id", "ifc_class", "storey_code",
                 "v1_net_volume_m3", "revision_net_volume_m3", "delta_m3", "direct_elements",
                 "indirect_elements", "unchanged_elements", "unclassified_elements", "impact_type",
                 "a2_reference_m3", "reconciled_with_a2", "note"]


def spatial_rows(elements_by_version):
    rows = []
    for ver in VERSIONS:
        for e in elements_by_version[ver]:
            rows.append({
                "version": ver, "global_id": e["global_id"], "fact_tag": e["tag"],
                "fact_ifc_class": e["ifc_class"], "fact_name": e["name"], "fact_type_name": e["type_name"],
                "fact_storey_code": e["storey_code"], "fact_storey_name": e["storey_name"],
                "fact_storey_global_id": e["storey_global_id"],
                "fact_storey_elevation_m": e["storey_elevation_m"],
                "fact_containment_path": e["containment_path"],
                "fact_material_association": e["material_association"],
                "fact_material_names": e["material_names"], "fact_net_volume_m3": e["net_volume_m3"],
                "fact_net_volume_source": e["net_volume_source"],
                "derived_bbox_min_x_m": e["bbox_min"][0], "derived_bbox_min_y_m": e["bbox_min"][1],
                "derived_bbox_min_z_m": e["bbox_min"][2], "derived_bbox_max_x_m": e["bbox_max"][0],
                "derived_bbox_max_y_m": e["bbox_max"][1], "derived_bbox_max_z_m": e["bbox_max"][2],
                "derived_centre_x_m": e["centre"][0], "derived_centre_y_m": e["centre"][1],
                "derived_centre_z_m": e["centre"][2], "derived_grid_ref": e["grid_ref"],
                "derived_grid_ref_status": e["grid_ref_status"],
                "a2_revision_status": e["revision_status"], "validation_flags": "|".join(e["flags"])})
    return rows


QUANTITY_SOURCE = "IFC Qto_*BaseQuantities.NetVolume (Revit exporter, net of joins)"


def package_rows(packages):
    rows = []
    for ver in VERSIONS:
        for p in packages[ver]:
            rows.append({
                "version": ver, "work_package_id": p["work_package_id"], "id_status": p["id_status"],
                "membership_fingerprint": p["membership_fingerprint"], "ifc_class": p["ifc_class"],
                "storey_code": p["storey_code"], "storey_name": p["storey_name"],
                "storey_global_id": p["storey_global_id"], "zone_id": p["zone_id"],
                "element_count": p["element_count"], "net_volume_m3": p["net_volume_m3"],
                "quantity_source": QUANTITY_SOURCE,
                "proposed_trade": TAXONOMY_TRADE["trade"],
                "proposed_phase": "%d %s" % (TAXONOMY_TRADE["phase"], TAXONOMY_TRADE["phase_name"]),
                "candidate_activity_categories": "",
                "unsupported_activity_categories": "|".join(UNSUPPORTED_ACTIVITY_CATEGORIES),
                "mapping_rationale": rationale(p),
                "engineering_approval_status": "PROPOSED_NOT_APPROVED",
                "validation_warnings": "|".join(p["warnings"]),
                "element_global_ids": "|".join(p["element_global_ids"])})
    return rows


def map_rows(packages):
    rows = []
    for ver in VERSIONS:
        for p in packages[ver]:
            for m in p["members"]:
                rows.append({"version": ver, "global_id": m["global_id"], "ifc_class": m["ifc_class"],
                             "fact_tag": m["tag"], "fact_storey_code": m["storey_code"],
                             "derived_grid_ref": m["grid_ref"], "work_package_id": p["work_package_id"],
                             "assignment_rule": "(trade=structure, storey=%s, zone=%s, class=%s)" % (
                                 m["storey_code"], p["zone_id"], CLASS_CODE[m["ifc_class"]]),
                             "net_volume_m3": m["net_volume_m3"], "quantity_source": QUANTITY_SOURCE,
                             "a2_revision_status": m["revision_status"]})
    rows.sort(key=lambda r: (VERSIONS.index(r["version"]), r["global_id"]))
    return rows


def handover(packages, metas, impacts, input_hashes):
    def pkg_obj(p):
        return {
            "work_package_id": p["work_package_id"],
            "id_status": p["id_status"],
            "membership_fingerprint": p["membership_fingerprint"],
            "verified_ifc_facts": {
                "ifc_class": p["ifc_class"], "storey_name": p["storey_name"],
                "storey_global_id": p["storey_global_id"], "element_global_ids": p["element_global_ids"],
                "element_tags": [m["tag"] for m in p["members"]],
                "element_type_names": sorted({m["type_name"] for m in p["members"]}),
                "material_names": sorted({m["material_names"] for m in p["members"]}),
                "net_volume_m3": p["net_volume_m3"], "quantity_source": QUANTITY_SOURCE},
            "derived_geometry": {
                "grid_refs": sorted({m["grid_ref"] for m in p["members"]}),
                "bbox_min_m": [min(m["bbox_min"][i] for m in p["members"]) for i in range(3)],
                "bbox_max_m": [max(m["bbox_max"][i] for m in p["members"]) for i in range(3)],
                "coordinate_system": "IFC project coordinates, metres, no IfcMapConversion"},
            "proposed_grouping": {
                "trade": TAXONOMY_TRADE["trade"], "phase": TAXONOMY_TRADE["phase"],
                "phase_name": TAXONOMY_TRADE["phase_name"], "storey_code": p["storey_code"],
                "zone_id": p["zone_id"], "grouping_rule": "(trade, storey, zone) + one package per IFC class",
                "candidate_activity_categories": [], "rationale": rationale(p)},
            "engineering_assumptions": ["EA-01", "EA-02" if p["ifc_class"] == "IfcColumn" else None,
                                        "EA-03", "EA-04", "EA-05"],
            "engineering_approval_status": "PROPOSED_NOT_APPROVED",
            "unsupported_or_missing": {
                "activity_categories_not_in_pmi_taxonomy": UNSUPPORTED_ACTIVITY_CATEGORIES,
                "not_provided": NOT_PRODUCED},
            "validation_warnings": p["warnings"],
        }
    doc = {
        "contract": {"name": "PMI A3 work package handover", "contract_version": "1.0.0",
                     "consumers": ["PMI engineering", "PMI scheduling"],
                     "evidence_classes": EVIDENCE_CLASSES,
                     "units": {"length": "m", "volume": "m3"},
                     "id_rule": "A3-WP-<storey_code>-<COL|BEAM|SLAB>-<zone_id>; stable across versions "
                                "when the member GlobalId set (membership_fingerprint) is identical, "
                                "otherwise suffixed with the version and flagged",
                     "scheduler_note": "No durations, costs, crews or precedence are supplied; the "
                                       "production scheduler is not modified by this stage."},
        "source_taxonomy": {"config": str(TAXONOMY_CONFIG), "spec": str(TAXONOMY_SPEC),
                            "trade_map": "IfcColumn, IfcBeam, IfcSlab (FLOOR) -> structure, phase 2 Frame",
                            "grouping_rule": "(trade, storey, zone)",
                            "sub_activity_categories_defined": False},
        "inputs": input_hashes,
        "engineering_assumptions": ASSUMPTIONS,
        "versions": {},
        "revision_impacts": impacts,
    }
    for ver in VERSIONS:
        m = metas[ver]
        doc["versions"][ver] = {
            "verified_ifc_facts": {"storeys": m["storeys"], "grid_axes": m["grid_families"],
                                   "grid_count": m["grid_count"], "ifc_zones": m["zones_in_file"],
                                   "ifc_spaces": m["spaces_in_file"]},
            "work_packages": [pkg_obj(p) for p in packages[ver]],
        }
        for wp in doc["versions"][ver]["work_packages"]:
            wp["engineering_assumptions"] = [a for a in wp["engineering_assumptions"] if a]
    return doc


# --------------------------------------------------------------------------- checks
def checks(elements_by_version, packages, impacts, a2, metas):
    res = []

    def add(name, ok, detail):
        res.append({"check": name, "passed": bool(ok), "detail": detail})

    for ver in VERSIONS:
        els = elements_by_version[ver]
        gids = [e["global_id"] for e in els]
        assigned = [g for p in packages[ver] for g in p["element_global_ids"]]
        add("%s element coverage" % ver, len(els) == EXPECTED_ELEMENTS and set(assigned) == set(gids),
            "%d elements, %d assigned" % (len(els), len(assigned)))
        add("%s GlobalIds unique" % ver, len(set(gids)) == len(gids), "%d unique" % len(set(gids)))
        add("%s each element in exactly one package" % ver,
            len(assigned) == len(set(assigned)) == len(gids), "%d assignments" % len(assigned))
        pkg_sum = sum(p["net_volume_m3"] for p in packages[ver])
        a2_sum = sum(a2["class_totals"][(ver, c)] for c in STRUCTURAL)
        add("%s package volumes = A2 class totals" % ver, abs(pkg_sum - a2_sum) <= A2_CLASS_TOL,
            "packages %.6f m3, A2 %.6f m3" % (pkg_sum, a2_sum))
        for c in STRUCTURAL:
            s = sum(p["net_volume_m3"] for p in packages[ver] if p["ifc_class"] == c)
            add("%s %s package sum = A2" % (ver, c), abs(s - a2["class_totals"][(ver, c)]) <= A2_CLASS_TOL,
                "%.6f vs %.6f" % (s, a2["class_totals"][(ver, c)]))
        diffs = sum("VOLUME_DIFFERS_FROM_A2" in e["flags"] or "NOT_IN_A2_INVENTORY" in e["flags"] for e in els)
        add("%s element volumes = A2 inventory" % ver, diffs == 0, "%d differing" % diffs)
        miss = sum(e["net_volume_m3"] is None for e in els)
        add("%s no missing NetVolume" % ver, miss == 0, "%d missing" % miss)
        bad = sum(e["grid_ref_status"] not in ("INTERSECTION", "ON_AXIS_BETWEEN", "AREA") for e in els)
        add("%s grid reference resolved" % ver, bad == 0, "%d unresolved" % bad)
        add("%s grid definition consistent" % ver, not metas[ver]["grid_issues"],
            "; ".join(metas[ver]["grid_issues"]) or "%d IfcGrid, identical axes" % metas[ver]["grid_count"])
        if ver != REFERENCE:
            unstable = [p["work_package_id"] for p in packages[ver] if p["id_status"] != "STABLE_SAME_MEMBERS_AS_V1"]
            add("%s package ids stable vs V1" % ver, not unstable, ", ".join(unstable) or "all stable")
    st = {ver: [s["global_id"] for s in metas[ver]["storeys"]] for ver in VERSIONS}
    add("storey GlobalIds identical across versions", all(st[v] == st[REFERENCE] for v in VERSIONS),
        "%d storeys" % len(st[REFERENCE]))
    rec = [r for r in impacts if r["level"] in ("class", "total")]
    add("class-level deltas reconcile with A2", all(r["reconciled_with_a2"] for r in rec),
        "%d class/total rows" % len(rec))
    review = [r for r in impacts if r["impact_type"] == "REVIEW"]
    add("every changed package classified direct/indirect", not review,
        ", ".join(r["id"] for r in review) or "all classified")
    return res


# --------------------------------------------------------------------------- run
def input_hash_table():
    t = {"ifc": {v: {"path": str(p), "size_bytes": p.stat().st_size, "sha256": sha256(p)} for v, p in IFC.items()},
         "rvt": {v: {"path": str(p), "size_bytes": p.stat().st_size, "sha256": sha256(p)} for v, p in RVT.items()},
         "a2": {n: {"path": str(A2_REPORTS / n), "sha256": sha256(A2_REPORTS / n)} for n in A2_FILES},
         "taxonomy": {str(p.name): {"path": str(p), "sha256": sha256(p)} for p in (TAXONOMY_CONFIG, TAXONOMY_SPEC)}}
    return t


def build(out_dir=HERE):
    """Compute everything and write the deliverables to out_dir. Returns context."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    before = input_hash_table()
    a2 = load_a2()
    a2_ifc = a2["manifest"]["inputs"]
    a2_hash_ok = {v: a2_ifc[v]["sha256"] == before["ifc"][v]["sha256"] for v in VERSIONS}
    if not all(a2_hash_ok.values()):
        raise SystemExit("IFC inputs differ from the files audited in A2: %s" % a2_hash_ok)

    elements, metas = {}, {}
    for ver in VERSIONS:
        elements[ver], metas[ver] = extract(ver, IFC[ver])
        for e in elements[ver]:
            e["flags"], e["revision_status"] = element_flags(e, a2)
    packages = build_packages(elements)
    for ver in VERSIONS:
        for p in packages[ver]:
            p["warnings"] = package_warnings(p)
    impacts = revision_impacts(packages, a2)
    chk = checks(elements, packages, impacts, a2, metas)

    files = {
        "A3_Element_Spatial_Register.csv": csv_text(spatial_rows(elements), SPATIAL_FIELDS),
        "A3_Work_Package_Register.csv": csv_text(package_rows(packages), PACKAGE_FIELDS),
        "A3_Element_to_Work_Package_Map.csv": csv_text(map_rows(packages), MAP_FIELDS),
        "A3_Revision_Impact_Register.csv": csv_text(impacts, IMPACT_FIELDS),
        "A3_Scheduling_Handover.json": json.dumps(
            handover(packages, metas, impacts, {v: before["ifc"][v]["sha256"] for v in VERSIONS}),
            indent=2, sort_keys=False) + "\n",
    }
    ctx = {"elements": elements, "metas": metas, "packages": packages, "impacts": impacts,
           "checks": chk, "a2": a2, "a2_hash_ok": a2_hash_ok}
    from a3_report import render
    files["A3_Mapping_Validation.md"] = render(ctx)
    for name, text in files.items():
        (out_dir / name).write_text(text, encoding="utf-8", newline="\n")

    after = input_hash_table()
    unchanged = after == before
    manifest = {
        "stage": "PMI Teammate A - A3 IFC-to-construction work package mapping",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tool": "a3_mapping.py", "python": sys.version.split()[0], "ifcopenshell": ifcopenshell.version,
        "read_only_inputs": True, "inputs_unchanged_after_run": unchanged,
        "ifc_hashes_match_a2_manifest": a2_hash_ok,
        "inputs": before,
        "outputs": {n: hashlib.sha256(t.encode("utf-8")).hexdigest() for n, t in sorted(files.items())},
        "tolerances": {"grid_axis_m": GRID_TOL_M, "element_volume_m3": VOLUME_TOL,
                       "a2_class_total_m3": A2_CLASS_TOL},
        "checks_passed": sum(c["passed"] for c in chk), "checks_total": len(chk),
    }
    (out_dir / "A3_Input_Manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                    encoding="utf-8", newline="\n")
    if not unchanged:
        raise SystemExit("INPUT FILES CHANGED DURING THE RUN")
    ctx["manifest"] = manifest
    return ctx


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    c = build(HERE)
    for ver in VERSIONS:
        print(ver, "packages:", len(c["packages"][ver]))
    print("checks: %d/%d passed" % (c["manifest"]["checks_passed"], c["manifest"]["checks_total"]))
    for ch in c["checks"]:
        if not ch["passed"]:
            print("FAILED:", ch["check"], "-", ch["detail"])
    print("inputs unchanged:", c["manifest"]["inputs_unchanged_after_run"])
