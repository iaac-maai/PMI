"""A2 IFC revision detection and quantity audit (PMI, Teammate A, Stage A2).

Independent, read-only comparison of the four IFC4 exports:
    V1 (baseline) -> V2_Columns, V3_Slab, V4_Beams

For each IfcColumn / IfcBeam / IfcSlab it extracts identity (GlobalId, class,
name, Revit tag), storey, material association, representation, authored
quantities (with their units, converted to SI), geometry-derived volume and
extents, then matches elements by GlobalId and classifies every element as
UNCHANGED / MODIFIED / ADDED / REMOVED / IDENTITY_CONFLICT / UNMATCHED_CANDIDATE.

Authored IFC quantities and geometry-derived values are kept in separate
columns. A missing authored quantity stays empty (flagged MISSING); it is never
replaced by a geometry or nominal value.

The inputs are only read. Their SHA-256 hashes are taken before and after the
run and the run fails if they differ. Outputs go to ./reports only.

Usage:
    python -I a2_ifc_audit.py            # writes the 7 deliverables to ./reports
    python -I -m pytest tests -q         # automated tests
"""
import csv
import hashlib
import json
import math
import os
import platform
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue
import ifcopenshell.util.placement as up
import ifcopenshell.util.shape as us
import ifcopenshell.util.unit as uu
import ifcopenshell.validate

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
REPORTS = HERE / "reports"

INPUTS = {
    "V1": PROJECT / "01_Baseline_V1" / "PMI_Frame_V1_IFC4.ifc",
    "V2_Columns": PROJECT / "02_Revisions" / "V2_Columns" / "PMI_Frame_V2_Columns_IFC4.ifc",
    "V3_Slab": PROJECT / "02_Revisions" / "V3_Slab" / "PMI_Frame_V3_Slab_IFC4.ifc",
    "V4_Beams": PROJECT / "02_Revisions" / "V4_Beams" / "PMI_Frame_V4_Beams_IFC4.ifc",
}
REFERENCE = "V1"
# The class each revision is meant to change (from the revision definitions).
INTENDED_CLASS = {"V2_Columns": "IfcColumn", "V3_Slab": "IfcSlab", "V4_Beams": "IfcBeam"}
STRUCTURAL = ["IfcColumn", "IfcBeam", "IfcSlab"]
EXPECTED_COUNTS = {"IfcColumn": 48, "IfcBeam": 72, "IfcSlab": 3}
EXPECTED_MATERIAL_TOKEN = "C30/37"

# Class totals (m3) from 04_Documentation/IFC_Validation_Report.md (validate_ifc.py).
REPORTED_TOTALS = {
    "V1": {"IfcColumn": 26.016, "IfcBeam": 54.432, "IfcSlab": 194.400},
    "V2_Columns": {"IfcColumn": 40.650, "IfcBeam": 53.460, "IfcSlab": 194.400},
    "V3_Slab": {"IfcColumn": 25.800, "IfcBeam": 49.896, "IfcSlab": 243.000},
    "V4_Beams": {"IfcColumn": 26.016, "IfcBeam": 66.528, "IfcSlab": 194.400},
}
REPORTED_TOL = 0.0005   # m3; reported values are rounded to 3 decimals
VOLUME_TOL = 1e-6       # m3; element-level change threshold
LENGTH_TOL = 0.0005     # m; 0.5 mm for extents / placement
VOLUME_KEYS = ("NetVolume", "GrossVolume", "Volume")
STRENGTH_PATTERN = re.compile(r"compress|strength|fck|f_ck|concrete.?grade|strengthclass", re.I)

QUANTITY_KIND = {
    "IfcQuantityLength": "LENGTHUNIT",
    "IfcQuantityArea": "AREAUNIT",
    "IfcQuantityVolume": "VOLUMEUNIT",
    "IfcQuantityWeight": "MASSUNIT",
    "IfcQuantityCount": None,
    "IfcQuantityTime": "TIMEUNIT",
}
SI_UNIT_LABEL = {"LENGTHUNIT": "m", "AREAUNIT": "m2", "VOLUMEUNIT": "m3",
                 "MASSUNIT": "kg", "TIMEUNIT": "s", None: "count"}


# --------------------------------------------------------------------------- units
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def project_scales(f):
    """Scale factors from the project's unit of each kind to SI."""
    scales = {}
    for kind in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT", "MASSUNIT", "TIMEUNIT"):
        try:
            scales[kind] = uu.calculate_unit_scale(f, kind)
        except Exception:
            scales[kind] = None
    return scales


def unit_label(f, kind):
    """Human-readable project unit, e.g. 'MILLI METRE'."""
    if kind is None:
        return "count"
    for ua in f.by_type("IfcUnitAssignment"):
        for u in ua.Units:
            if u.is_a("IfcNamedUnit") and u.UnitType == kind:
                prefix = getattr(u, "Prefix", None)
                return " ".join(x for x in (prefix, u.Name) if x)
    return "UNDEFINED"


def si_value(value, kind, scales, explicit_scale=None):
    """Convert a raw quantity value to SI. Returns None when it cannot be done
    (never guesses a unit)."""
    if value is None or not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    if kind is None:            # counts have no unit
        return float(value)
    scale = explicit_scale if explicit_scale is not None else scales.get(kind)
    if scale is None:
        return None
    return float(value) * scale


SI_PREFIX = {None: 1.0, "EXA": 1e18, "PETA": 1e15, "TERA": 1e12, "GIGA": 1e9, "MEGA": 1e6,
             "KILO": 1e3, "HECTO": 1e2, "DECA": 1e1, "DECI": 1e-1, "CENTI": 1e-2,
             "MILLI": 1e-3, "MICRO": 1e-6, "NANO": 1e-9, "PICO": 1e-12, "FEMTO": 1e-15, "ATTO": 1e-18}
SI_EXPONENT = {"METRE": 1, "SQUARE_METRE": 2, "CUBIC_METRE": 3, "GRAM": 1, "SECOND": 1}


def explicit_unit_scale(unit):
    """Scale of an explicit IfcSIUnit to SI base (m, m2, m3, kg, s); None otherwise.
    The IFC prefix applies to the base unit, so MILLI SQUARE_METRE = 1e-6 m2."""
    if unit is None or not unit.is_a("IfcSIUnit") or unit.Name not in SI_EXPONENT:
        return None
    if unit.Prefix not in SI_PREFIX:
        return None
    scale = SI_PREFIX[unit.Prefix] ** SI_EXPONENT[unit.Name]
    return scale / 1000.0 if unit.Name == "GRAM" else scale


# --------------------------------------------------------------------------- extraction
def storey_of(el):
    c = ue.get_container(el)
    while c is not None and not c.is_a("IfcBuildingStorey"):
        c = ue.get_aggregate(c)
    return c


def describe_representation(el):
    parts = []
    if not el.Representation:
        return "NONE"
    for r in el.Representation.Representations:
        items = []
        for it in r.Items:
            if it.is_a("IfcMappedItem"):
                src = it.MappingSource.MappedRepresentation
                inner = ",".join(sorted({i.is_a() for i in src.Items}))
                items.append("IfcMappedItem->%s(%s)" % (src.RepresentationType, inner))
            else:
                items.append(it.is_a())
        parts.append("%s:%s[%s]" % (r.RepresentationIdentifier, r.RepresentationType, ",".join(items)))
    return "; ".join(parts)


def describe_material(el):
    """Association entity, material names, categories and layer/profile detail."""
    m = ue.get_material(el, should_skip_usage=False)
    if m is None:
        return {"association": "NONE", "names": [], "categories": [], "detail": "",
                "materials": []}
    detail = ""
    if m.is_a("IfcMaterialLayerSetUsage"):
        layers = m.ForLayerSet.MaterialLayers
        detail = "layers=" + "|".join("%s:%gmm" % (l.Material.Name if l.Material else None,
                                                    l.LayerThickness) for l in layers)
    elif m.is_a("IfcMaterialProfileSetUsage"):
        profs = m.ForProfileSet.MaterialProfiles
        detail = "profiles=" + "|".join("%s:%s" % (p.Name, p.Material.Name if p.Material else None)
                                         for p in profs)
    mats = ue.get_materials(el)
    return {"association": m.is_a(), "names": sorted({x.Name for x in mats}),
            "categories": sorted({x.Category or "" for x in mats}), "detail": detail,
            "materials": mats}


def authored_quantities(el, f, scales):
    """All quantities from IfcElementQuantity sets: name -> raw, unit, SI."""
    out = {}
    for rel in getattr(el, "IsDefinedBy", []) or []:
        if not rel.is_a("IfcRelDefinesByProperties"):
            continue
        qset = rel.RelatingPropertyDefinition
        if not qset.is_a("IfcElementQuantity"):
            continue
        for q in qset.Quantities:
            if not q.is_a("IfcPhysicalSimpleQuantity"):
                continue
            kind = QUANTITY_KIND.get(q.is_a(), "UNKNOWN")
            raw = q[3]
            unit = unit_label(f, kind) if kind != "UNKNOWN" else "UNKNOWN"
            if kind == "UNKNOWN":
                si = None
            elif q.Unit is not None:
                # A quantity-level unit overrides the project unit. Only SI units
                # are converted; anything else stays unconverted (si=None).
                unit = "explicit:%s %s" % (getattr(q.Unit, "Prefix", None) or "", q.Unit.Name)
                explicit = explicit_unit_scale(q.Unit)
                si = si_value(raw, kind, scales, explicit) if explicit is not None else None
            else:
                si = si_value(raw, kind, scales)
            out["%s.%s" % (qset.Name, q.Name)] = {
                "raw": raw, "unit": unit, "si": si, "si_unit": SI_UNIT_LABEL.get(kind, "?")}
    return out


def pick_authored_volume(qtys):
    """First available volume in priority order; (value_m3, source) or (None, 'MISSING')."""
    for key in VOLUME_KEYS:
        for name, q in sorted(qtys.items()):
            if name.split(".", 1)[1] == key and q["si"] is not None:
                return q["si"], name
    return None, "MISSING"


def qto_value(qtys, short_name):
    for name, q in qtys.items():
        if name.split(".", 1)[1] == short_name:
            return q["si"]
    return None


def geometry_of(el, settings):
    try:
        sh = ifcopenshell.geom.create_shape(settings, el)
    except Exception as e:
        return {"volume": None, "extents": None, "plan_center": None,
                "note": "geometry failed: %s" % e}
    v = list(sh.geometry.verts)
    xs, ys, zs = v[0::3], v[1::3], v[2::3]
    return {"volume": float(us.get_volume(sh.geometry)),
            "extents": (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)),
            # Plan centre of the body: not moved by join cut-backs (symmetric trims,
            # vertical cuts), so it is used as a positional identity cross-check.
            "plan_center": ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2),
            "note": ""}


def strength_properties(el, materials):
    """Machine-readable strength properties on the materials, element or type."""
    found = []
    for m in materials:
        for props in getattr(m, "HasProperties", []) or []:
            for p in getattr(props, "Properties", []) or []:
                if STRENGTH_PATTERN.search(p.Name or ""):
                    found.append("material:%s.%s=%s" % (props.Name, p.Name,
                                                        getattr(p, "NominalValue", None)))
    for scope, obj in (("element", el), ("type", ue.get_type(el))):
        if obj is None:
            continue
        for pset, vals in ue.get_psets(obj).items():
            for k, v in vals.items():
                if k != "id" and STRENGTH_PATTERN.search(k):
                    found.append("%s:%s.%s=%s" % (scope, pset, k, v))
    return found


def extract(version, path):
    f = ifcopenshell.open(str(path))
    scales = project_scales(f)
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    records = []
    for cls in STRUCTURAL:
        for el in f.by_type(cls):
            st = storey_of(el)
            mat = describe_material(el)
            qtys = authored_quantities(el, f, scales)
            vol, vol_src = pick_authored_volume(qtys)
            geo = geometry_of(el, settings)
            loc = None
            if el.ObjectPlacement is not None:
                m = up.get_local_placement(el.ObjectPlacement)
                loc = tuple(float(m[i][3]) * scales["LENGTHUNIT"] for i in range(3))
            t = ue.get_type(el)
            records.append({
                "version": version, "global_id": el.GlobalId, "ifc_class": el.is_a(),
                "name": el.Name, "tag": el.Tag, "type_name": t.Name if t else None,
                "storey": st.Name if st else None,
                "storey_elevation_m": (float(st.Elevation) * scales["LENGTHUNIT"]
                                       if st is not None and st.Elevation is not None else None),
                "material_association": mat["association"],
                "material_names": mat["names"], "material_categories": mat["categories"],
                "material_detail": mat["detail"],
                "strength_properties": strength_properties(el, mat["materials"]),
                "representation": describe_representation(el),
                "location_m": loc, "quantities": qtys,
                "authored_volume_m3": vol, "authored_volume_source": vol_src,
                "geometry_volume_m3": geo["volume"], "geometry_extents_m": geo["extents"],
                "plan_center_m": geo["plan_center"],
                "geometry_note": geo["note"],
            })
    meta = {"schema": f.schema, "header_view_definition": list(f.header.file_description.description),
            "originating_system": f.header.file_name.originating_system,
            "units": {k: unit_label(f, k) for k in ("LENGTHUNIT", "AREAUNIT", "VOLUMEUNIT")},
            "unit_scales_to_si": scales,
            "materials_in_file": sorted({m.Name for m in f.by_type("IfcMaterial")}),
            "ifc_material_properties_count": len(f.by_type("IfcMaterialProperties"))}
    try:
        logger = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(f, logger)
        meta["schema_errors"] = len(logger.statements)
    except Exception as e:
        meta["schema_errors"] = "validation failed: %s" % e
    return records, meta


# --------------------------------------------------------------------------- comparison
def _close(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= tol


def _vec_close(a, b, tol):
    if a is None or b is None:
        return a is None and b is None
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _fmt(v, nd=4):
    if v is None:
        return "None"
    if isinstance(v, (tuple, list)):
        return "(" + ",".join(_fmt(x, nd) for x in v) + ")"
    if isinstance(v, float):
        return ("%." + str(nd) + "f") % v
    return str(v)


def compare_pair(ref, rev):
    """Attribute differences between two records with the same GlobalId.
    Returns (identity_problems, changed_attributes, evidence)."""
    identity = []
    for key in ("ifc_class", "tag"):
        if ref[key] != rev[key]:
            identity.append("%s %s->%s" % (key, ref[key], rev[key]))
    if not _vec_close(ref["location_m"], rev["location_m"], LENGTH_TOL):
        identity.append("placement %s->%s" % (_fmt(ref["location_m"], 3), _fmt(rev["location_m"], 3)))
    if not _vec_close(ref.get("plan_center_m"), rev.get("plan_center_m"), LENGTH_TOL):
        identity.append("plan centre %s->%s" % (_fmt(ref.get("plan_center_m"), 3),
                                                 _fmt(rev.get("plan_center_m"), 3)))
    changed, evidence = [], []
    for key in ("type_name", "storey", "material_names", "material_detail"):
        if ref[key] != rev[key]:
            changed.append(key)
            evidence.append("%s: %s -> %s" % (key, ref[key], rev[key]))
    if not _vec_close(ref["geometry_extents_m"], rev["geometry_extents_m"], LENGTH_TOL):
        changed.append("geometry_extents")
        evidence.append("extents m: %s -> %s" % (_fmt(ref["geometry_extents_m"], 3),
                                                  _fmt(rev["geometry_extents_m"], 3)))
    for key, label in (("authored_volume_m3", "authored_volume"), ("geometry_volume_m3", "geometry_volume")):
        if not _close(ref[key], rev[key], VOLUME_TOL):
            changed.append(label)
            evidence.append("%s m3: %s -> %s" % (label, _fmt(ref[key]), _fmt(rev[key])))
    names = sorted(set(ref["quantities"]) | set(rev["quantities"]))
    for n in names:
        a = ref["quantities"].get(n, {}).get("si")
        b = rev["quantities"].get(n, {}).get("si")
        tol = VOLUME_TOL if n.endswith("Volume") else LENGTH_TOL
        if not _close(a, b, tol):
            changed.append("qto:" + n)
    return identity, changed, evidence


def classify(changed, identity):
    if identity:
        return "IDENTITY_CONFLICT", "NONE"
    if not changed:
        return "UNCHANGED", "NONE"
    if "type_name" in changed:
        return "MODIFIED", "DIRECT_TYPE_CHANGE"
    if any(c in changed for c in ("material_names", "material_detail", "storey")):
        return "MODIFIED", "DIRECT_ATTRIBUTE_CHANGE"
    return "MODIFIED", "INDIRECT_GEOMETRY_CHANGE"


def compare_versions(ref_records, rev_records, label):
    """GlobalId matching plus a fallback search for unmatched elements.
    Returns (gid_rows, change_rows)."""
    ref = {r["global_id"]: r for r in ref_records}
    rev = {r["global_id"]: r for r in rev_records}
    gid_rows, change_rows = [], []
    for gid in sorted(set(ref) | set(rev)):
        a, b = ref.get(gid), rev.get(gid)
        row = {"comparison": label, "global_id": gid, "in_reference": a is not None,
               "in_revision": b is not None,
               "class_reference": a and a["ifc_class"], "class_revision": b and b["ifc_class"],
               "tag_reference": a and a["tag"], "tag_revision": b and b["tag"],
               "storey_reference": a and a["storey"], "storey_revision": b and b["storey"],
               "location_delta_mm": None, "plan_center_delta_mm": None,
               "match_status": None, "note": ""}
        if a and b:
            identity, changed, evidence = compare_pair(a, b)
            if a["location_m"] and b["location_m"]:
                row["location_delta_mm"] = round(1000 * math.dist(a["location_m"], b["location_m"]), 3)
            if a.get("plan_center_m") and b.get("plan_center_m"):
                row["plan_center_delta_mm"] = round(1000 * math.dist(a["plan_center_m"], b["plan_center_m"]), 3)
            row["match_status"] = "IDENTITY_CONFLICT" if identity else "MATCHED"
            row["note"] = "; ".join(identity)
            status, kind = classify(changed, identity)
            change_rows.append({"comparison": label, "global_id": gid, "ifc_class": a["ifc_class"],
                                "tag": a["tag"], "storey": a["storey"], "change_status": status,
                                "change_kind": kind, "changed_attributes": "|".join(changed),
                                "evidence": "; ".join(identity + evidence), "fallback_match": ""})
        else:
            row["match_status"] = "ONLY_IN_REFERENCE" if a else "ONLY_IN_REVISION"
        gid_rows.append(row)

    # Unmatched elements: look for a counterpart with a different GlobalId but the
    # same class, Revit tag and location. Such pairs are reported, never merged.
    only_ref = [ref[g] for g in ref if g not in rev]
    only_rev = [rev[g] for g in rev if g not in ref]
    for side, items, others, status in (("reference", only_ref, only_rev, "REMOVED"),
                                        ("revision", only_rev, only_ref, "ADDED")):
        for r in items:
            cand = [o for o in others if o["ifc_class"] == r["ifc_class"] and
                    (o["tag"] == r["tag"] or
                     (o.get("plan_center_m") is not None and o["storey"] == r["storey"] and
                      _vec_close(o.get("plan_center_m"), r.get("plan_center_m"), LENGTH_TOL)))]
            st = "UNMATCHED_CANDIDATE" if cand else status
            change_rows.append({"comparison": label, "global_id": r["global_id"],
                                "ifc_class": r["ifc_class"], "tag": r["tag"], "storey": r["storey"],
                                "change_status": st, "change_kind": "NONE", "changed_attributes": "",
                                "evidence": ("possible identity change, candidates: " +
                                             ",".join(o["global_id"] for o in cand)) if cand else
                                            "present only in %s" % side,
                                "fallback_match": ",".join(o["global_id"] for o in cand)})
    return gid_rows, change_rows


# --------------------------------------------------------------------------- quantities
def class_totals(records):
    """Per class: count, authored sum over available values, missing count,
    geometry sum. The authored total is None when any value is missing."""
    out = {}
    for cls in STRUCTURAL:
        rs = [r for r in records if r["ifc_class"] == cls]
        auth = [r["authored_volume_m3"] for r in rs]
        missing = sum(v is None for v in auth)
        geo = [r["geometry_volume_m3"] for r in rs]
        out[cls] = {"count": len(rs), "missing_authored": missing,
                    "authored_sum_available": sum(v for v in auth if v is not None),
                    "authored_total": None if missing else sum(auth),
                    "geometry_total": None if any(v is None for v in geo) else sum(geo)}
    return out


def quantity_rows(all_records):
    rows = []
    ref = {r["global_id"]: r for r in all_records[REFERENCE]}
    totals = {v: class_totals(rs) for v, rs in all_records.items()}
    for ver, recs in all_records.items():
        rv = {r["global_id"]: r for r in recs}
        label = "%s->%s" % (REFERENCE, ver)
        for cls in STRUCTURAL:
            t0, t1 = totals[REFERENCE][cls], totals[ver][cls]
            rep0, rep1 = REPORTED_TOTALS[REFERENCE][cls], REPORTED_TOTALS[ver][cls]
            d = lambda a, b: None if a is None or b is None else b - a
            rows.append({
                "level": "class", "comparison": label, "ifc_class": cls, "global_id": "",
                "count_reference": t0["count"], "count_revision": t1["count"],
                "missing_authored_reference": t0["missing_authored"],
                "missing_authored_revision": t1["missing_authored"],
                "authored_m3_reference": t0["authored_total"], "authored_m3_revision": t1["authored_total"],
                "authored_delta_m3": d(t0["authored_total"], t1["authored_total"]),
                "geometry_m3_reference": t0["geometry_total"], "geometry_m3_revision": t1["geometry_total"],
                "geometry_delta_m3": d(t0["geometry_total"], t1["geometry_total"]),
                "authored_equals_geometry": _close(t1["authored_total"], t1["geometry_total"], 1e-4),
                "reported_m3_reference": rep0, "reported_m3_revision": rep1,
                "reconciled_with_report": (t1["authored_total"] is not None and
                                           abs(t1["authored_total"] - rep1) <= REPORTED_TOL),
                "authored_source": "Qto NetVolume (IFC authored)", "note": ""})
        for gid in sorted(set(ref) | set(rv)):
            a, b = ref.get(gid), rv.get(gid)
            cls = (a or b)["ifc_class"]
            av0, av1 = a and a["authored_volume_m3"], b and b["authored_volume_m3"]
            gv0, gv1 = a and a["geometry_volume_m3"], b and b["geometry_volume_m3"]
            note = []
            if b is not None and av1 is None:
                note.append("authored volume MISSING (not substituted)")
            if a is None or b is None:
                note.append("unmatched GlobalId")
            rows.append({
                "level": "element", "comparison": label, "ifc_class": cls, "global_id": gid,
                "count_reference": int(a is not None), "count_revision": int(b is not None),
                "missing_authored_reference": int(a is not None and av0 is None),
                "missing_authored_revision": int(b is not None and av1 is None),
                "authored_m3_reference": av0, "authored_m3_revision": av1,
                "authored_delta_m3": None if av0 is None or av1 is None else av1 - av0,
                "geometry_m3_reference": gv0, "geometry_m3_revision": gv1,
                "geometry_delta_m3": None if gv0 is None or gv1 is None else gv1 - gv0,
                "authored_equals_geometry": _close(av1, gv1, 1e-6) if b is not None else None,
                "reported_m3_reference": "", "reported_m3_revision": "",
                "reconciled_with_report": "", "authored_source": (b or a)["authored_volume_source"],
                "note": "; ".join(note)})
    return rows, totals


# --------------------------------------------------------------------------- materials
def material_rows(all_records):
    rows = []
    for ver, recs in all_records.items():
        for r in recs:
            has_token = any(EXPECTED_MATERIAL_TOKEN in n for n in r["material_names"])
            rows.append({
                "version": ver, "global_id": r["global_id"], "ifc_class": r["ifc_class"],
                "association_entity": r["material_association"],
                "material_names": "|".join(r["material_names"]),
                "material_categories": "|".join(r["material_categories"]),
                "layer_or_profile_detail": r["material_detail"],
                "name_contains_C30_37": has_token,
                "machine_readable_strength_properties": "|".join(r["strength_properties"]),
                "machine_readable_strength_found": bool(r["strength_properties"]),
                "status": "PASS" if has_token and len(r["material_names"]) == 1 else "FAIL"})
    return rows


# --------------------------------------------------------------------------- analysis
def change_patterns(change_rows):
    """Group modified elements by (comparison, class, kind, extents change)."""
    groups = Counter()
    for c in change_rows:
        if c["change_status"] != "MODIFIED":
            continue
        ext = next((e for e in c["evidence"].split("; ") if e.startswith("extents")), "extents unchanged")
        vol = next((e for e in c["evidence"].split("; ") if e.startswith("authored_volume")), "")
        groups[(c["comparison"], c["ifc_class"], c["change_kind"], ext, vol)] += 1
    return groups


def status_counts(change_rows):
    out = defaultdict(Counter)
    for c in change_rows:
        out[c["comparison"]][c["change_status"]] += 1
    return out


# --------------------------------------------------------------------------- output
def write_csv(path, rows, fields=None):
    fields = fields or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})


def inventory_rows(all_records):
    rows = []
    for ver, recs in all_records.items():
        for r in recs:
            q = r["quantities"]
            rows.append({
                "version": ver, "file": INPUTS[ver].name, "global_id": r["global_id"],
                "ifc_class": r["ifc_class"], "name": r["name"], "tag": r["tag"],
                "type_name": r["type_name"], "storey": r["storey"],
                "storey_elevation_m": r["storey_elevation_m"],
                "material_association": r["material_association"],
                "material_names": "|".join(r["material_names"]),
                "representation": r["representation"],
                "placement_x_m": r["location_m"][0] if r["location_m"] else None,
                "placement_y_m": r["location_m"][1] if r["location_m"] else None,
                "placement_z_m": r["location_m"][2] if r["location_m"] else None,
                "geom_plan_center_x_m": r["plan_center_m"][0] if r["plan_center_m"] else None,
                "geom_plan_center_y_m": r["plan_center_m"][1] if r["plan_center_m"] else None,
                "geom_extent_x_m": r["geometry_extents_m"][0] if r["geometry_extents_m"] else None,
                "geom_extent_y_m": r["geometry_extents_m"][1] if r["geometry_extents_m"] else None,
                "geom_extent_z_m": r["geometry_extents_m"][2] if r["geometry_extents_m"] else None,
                "authored_quantities_json": json.dumps(q, sort_keys=True),
                "authored_length_m": qto_value(q, "Length"),
                "authored_cross_section_area_m2": qto_value(q, "CrossSectionArea"),
                "authored_volume_m3": r["authored_volume_m3"],
                "authored_volume_source": r["authored_volume_source"],
                "geometry_volume_m3": r["geometry_volume_m3"],
                "authored_minus_geometry_m3": (None if r["authored_volume_m3"] is None or
                                               r["geometry_volume_m3"] is None else
                                               r["authored_volume_m3"] - r["geometry_volume_m3"]),
                "geometry_note": r["geometry_note"],
                "authored_qto_anomaly": qto_anomaly(r) or ""})
    return rows


def member_axis_extent(rec):
    """Body extent along the member axis: vertical for columns, the longer plan
    extent for beams. Geometry-derived, used only to check authored quantities."""
    e = rec["geometry_extents_m"]
    if e is None:
        return None
    return e[2] if rec["ifc_class"] == "IfcColumn" else max(e[0], e[1])


def qto_anomaly(rec):
    """Reason why authored Length / CrossSectionArea are inconsistent, or None.
    Checks: both present; Length equals the body extent along the member axis
    (1 mm); Length x CrossSectionArea equals the authored NetVolume (1e-4 m3)."""
    if rec["ifc_class"] not in ("IfcColumn", "IfcBeam"):
        return None
    L = qto_value(rec["quantities"], "Length")
    A = qto_value(rec["quantities"], "CrossSectionArea")
    V = rec["authored_volume_m3"]
    axis = member_axis_extent(rec)
    reasons = []
    if L is None:
        reasons.append("Length missing")
    if A is None:
        reasons.append("CrossSectionArea missing")
    if L is not None and axis is not None and abs(L - axis) > 1e-3:
        reasons.append("Length %.3f m != body axis extent %.3f m" % (L, axis))
    if L is not None and A is not None and V is not None and abs(L * A - V) > 1e-4:
        reasons.append("Length x CSA %.4f != NetVolume %.4f m3" % (L * A, V))
    return "; ".join(reasons) or None


def length_qto_anomalies(all_records):
    out = []
    for ver, recs in all_records.items():
        for r in recs:
            why = qto_anomaly(r)
            if why:
                out.append((ver, r["global_id"], r["ifc_class"],
                            qto_value(r["quantities"], "Length"),
                            qto_value(r["quantities"], "CrossSectionArea"),
                            r["authored_volume_m3"], r["geometry_extents_m"], why))
    return out


def run():
    REPORTS.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc).isoformat()
    before = {v: {"path": str(p), "size_bytes": p.stat().st_size, "sha256": sha256(p)}
              for v, p in INPUTS.items()}

    all_records, metas = {}, {}
    for ver, path in INPUTS.items():
        all_records[ver], metas[ver] = extract(ver, path)

    gid_rows, change_rows = [], []
    for ver in INPUTS:
        if ver == REFERENCE:
            continue
        g, c = compare_versions(all_records[REFERENCE], all_records[ver], "%s->%s" % (REFERENCE, ver))
        gid_rows += g
        change_rows += c
    q_rows, totals = quantity_rows(all_records)
    m_rows = material_rows(all_records)

    after = {v: sha256(p) for v, p in INPUTS.items()}
    unchanged_inputs = all(after[v] == before[v]["sha256"] for v in INPUTS)

    write_csv(REPORTS / "A2_IFC_Element_Inventory.csv", inventory_rows(all_records))
    write_csv(REPORTS / "A2_GlobalId_Comparison.csv", gid_rows)
    write_csv(REPORTS / "A2_Element_Change_Register.csv", change_rows)
    write_csv(REPORTS / "A2_Quantity_Delta_Report.csv", q_rows)
    write_csv(REPORTS / "A2_Material_Audit.csv", m_rows)

    manifest = {
        "stage": "PMI Teammate A - A2 IFC revision detection and quantity audit",
        "generated_utc": started, "tool": str(Path(__file__).name),
        "python": sys.version.split()[0], "ifcopenshell": ifcopenshell.version,
        "platform": platform.platform(), "reference_version": REFERENCE,
        "read_only": True, "inputs_unchanged_after_run": unchanged_inputs,
        "inputs": {v: dict(before[v], sha256_after=after[v], **{
            k: metas[v][k] for k in ("schema", "header_view_definition", "originating_system",
                                     "units", "unit_scales_to_si", "schema_errors",
                                     "materials_in_file", "ifc_material_properties_count")})
            for v in INPUTS},
        "reported_totals_source": str(PROJECT / "04_Documentation" / "IFC_Validation_Report.md"),
        "tolerances": {"element_volume_m3": VOLUME_TOL, "length_m": LENGTH_TOL,
                       "report_reconciliation_m3": REPORTED_TOL},
    }
    (REPORTS / "A2_Input_Manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    ctx = {"records": all_records, "metas": metas, "gid_rows": gid_rows, "change_rows": change_rows,
           "q_rows": q_rows, "totals": totals, "m_rows": m_rows, "manifest": manifest}
    (REPORTS / "A2_IFC_Revision_Validation.md").write_text(render_markdown(ctx), encoding="utf-8")
    if not unchanged_inputs:
        raise SystemExit("INPUT FILES CHANGED DURING THE RUN")
    return ctx


# --------------------------------------------------------------------------- markdown
def render_markdown(ctx):
    from a2_report import render   # kept separate so the narrative is easy to review
    return render(ctx)


if __name__ == "__main__":
    os.chdir(HERE)
    sys.path.insert(0, str(HERE))
    c = run()
    for comp, cnt in status_counts(c["change_rows"]).items():
        print(comp, dict(cnt))
    print("inputs unchanged:", c["manifest"]["inputs_unchanged_after_run"])
