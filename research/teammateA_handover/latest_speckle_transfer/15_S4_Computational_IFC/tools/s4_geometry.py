"""S4 Phase 1 - computational (non-overlapping) IFC4 representations of the nine-element S1 model.

    <venv>/python -I -B tools/s4_geometry.py inputs      # copy + hash-check the accepted S1 IFC4 prototypes
    <venv>/python -I -B tools/s4_geometry.py build       # write ifc/S4_<V>_computational_IFC4.ifc + reports
    <venv>/python -I -B tools/s4_geometry.py build --out <dir>   # same, into another folder (reproducibility check)

Run from 15_S4_Computational_IFC/. Read-only towards S1/S2/S3 and A1-A6.1.

Method (HYPOTHETICAL allocation convention SLAB > COLUMN > BEAM, Chloe-authorized Option A for compatibility
testing; not engineering-approved):
  1. Read each element's Body solid from the ACCEPTED S1 prototype (IfcExtrudedAreaSolid of an
     IfcRectangleProfileDef, extrusion +Z, identity placements). Refuse anything else.
  2. Cross-check every box against the retrieved Speckle solids (S1 normalized bbox) - must be identical.
  3. Partition space into the cells of the grid formed by all box coordinates (exact for axis-aligned boxes).
     Each cell inside >= 1 original solid is owned by exactly one element of the highest-priority category
     present. If that category has more than one member in the cell, the cell is UNRESOLVED (reported, never
     assigned). Lower-priority members lose the cell (= removed intersection volume).
  4. Each element's computational solid = union of its cells. A box is written as IfcExtrudedAreaSolid (same
     form as the source); a non-box is written as one closed IfcFacetedBrep built from the boundary cell faces.
  5. Everything else in the accepted file is kept: GlobalIds, storeys, containment, material C30/37,
     PMI_Speckle_Source. Qto GrossVolume (original architectural) is replaced by Qto NetVolume = represented
     computational solid volume, so there is exactly one authored volume and it equals the body. The original
     gross and the removed volume move to Pset PMI_Computational_Geometry under names that are not quantity
     bases (no double subtraction downstream).
"""
import hashlib
import json
import shutil
import sys
import uuid
from itertools import product
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
ROOT = S4.parent
S1 = ROOT / "12_S1_Speckle_Interoperability"
INPUTS = S4 / "inputs" / "accepted_prototypes"
REF = S4 / "inputs" / "reference"      # byte-exact S1/S3 reference files, so the package runs on its own
REFERENCE_FILES = {"S1_PMI_Normalized_dc8f18a010.json": "12_S1_Speckle_Interoperability/normalized/S1_PMI_Normalized_dc8f18a010.json",
                   "S1_PMI_Normalized_42e005c4d4.json": "12_S1_Speckle_Interoperability/normalized/S1_PMI_Normalized_42e005c4d4.json",
                   "S1_Quantity_Reconciliation.csv": "12_S1_Speckle_Interoperability/handover/S1_Quantity_Reconciliation.csv",
                   "S3_Identity_Crosswalk.csv": "14_S3_Integration_Handover/S3_Identity_Crosswalk.csv"}
VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
ACCEPTED = {"V1": "769f9f07912f042a192e62c54703a0cd0119222c3207cbfef12dc795a8864a86",
            "V2": "21e38e147b3e357fb16c790de39475ee1f5701b378c0e1341fa47e1704e59f46"}
PRIORITY = {"SLAB": 3, "COLUMN": 2, "BEAM": 1}
CLASS_OF = {"IfcSlab": "SLAB", "IfcColumn": "COLUMN", "IfcBeam": "BEAM"}
SNAP = 9            # coordinates snapped to 1e-9 m (removes float noise of centre +/- dim/2 reconstruction)
NS = uuid.UUID("3b8f6a52-0c1e-5d7a-9a44-5f4d2c9e8b10")
RULE = ("SLAB > COLUMN > BEAM (HYPOTHETICAL allocation convention; Option A authorized by Chloe for scheduler "
        "compatibility testing; NOT engineering-approved; tolerances are not AP-TOL)")
DIRS = {"+X": (0, 1), "-X": (0, -1), "+Y": (1, 1), "-Y": (1, -1), "+Z": (2, 1), "-Z": (2, -1)}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def snap(v):
    r = round(v, SNAP)
    return 0.0 if r == 0 else r


def write_json(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ inputs
def cmd_inputs():
    rec = {}
    for lab in VERSIONS:
        src = S1 / "ifc_prototype" / f"S1_{lab}_prototype_IFC4.ifc"
        if sha(src) != ACCEPTED[lab]:
            raise SystemExit(f"{src} does not carry the accepted hash")
        dst = INPUTS / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copy2(src, dst)
        rec[lab] = {"file": dst.relative_to(S4).as_posix(), "original": f"12_S1_Speckle_Interoperability/ifc_prototype/{src.name}",
                    "sha256_original": sha(src), "sha256_copy": sha(dst), "accepted_sha256": ACCEPTED[lab],
                    "match": sha(dst) == ACCEPTED[lab] == sha(src),
                    "registered_in": ["12_S1_Speckle_Interoperability/ifc_prototype/S1_IFC_Prototype_Audit.json",
                                      "14_S3_Integration_Handover/S3_IFC_Prototype_Register.json",
                                      "14_S3_Integration_Handover/S3_SHA256_Manifest.json"]}
    for name in ("S1_IFC_Prototype_Audit.json",):
        shutil.copy2(S1 / "ifc_prototype" / name, INPUTS / name)
    REF.mkdir(parents=True, exist_ok=True)
    refs = {}
    for name, orig in REFERENCE_FILES.items():
        if not (REF / name).exists():
            shutil.copy2(ROOT / orig, REF / name)
        refs[name] = {"original": orig, "sha256_original": sha(ROOT / orig), "sha256_copy": sha(REF / name),
                      "match": sha(ROOT / orig) == sha(REF / name)}
    write_json(S4 / "inputs" / "S4_Input_Provenance.json", {
        "description": "Accepted S1 IFC4 prototypes, copied byte-exact. They are inputs only and are never modified.",
        "speckle": {"server": "https://app.speckle.systems", "project": "ee5d87be2f", "model": "a23d927f70",
                    "versions": VERSIONS}, "files": rec, "reference_files": refs})
    print(json.dumps({k: v["match"] for k, v in {**rec, **refs}.items()}))


# ------------------------------------------------------------------ source solids
def read_boxes(f):
    import numpy as np
    import ifcopenshell.util.placement as up
    boxes = {}
    for el in f.by_type("IfcElement"):
        cls = CLASS_OF[el.is_a()]
        m = up.get_local_placement(el.ObjectPlacement)
        if not np.allclose(m, np.eye(4), atol=1e-12):
            raise ValueError(f"{el.Tag}: non-identity placement")
        body = [r for r in el.Representation.Representations if r.RepresentationIdentifier == "Body"]
        (item,) = body[0].Items
        if not item.is_a("IfcExtrudedAreaSolid") or not item.SweptArea.is_a("IfcRectangleProfileDef"):
            raise ValueError(f"{el.Tag}: not a rectangular extrusion")
        p, pos = item.SweptArea, item.Position
        if (p.Position.RefDirection not in (None,) and tuple(p.Position.RefDirection.DirectionRatios) != (1.0, 0.0)) \
                or pos.Axis or pos.RefDirection or tuple(item.ExtrudedDirection.DirectionRatios) != (0.0, 0.0, 1.0):
            raise ValueError(f"{el.Tag}: rotated or non-vertical extrusion")
        cx, cy = p.Position.Location.Coordinates
        z0 = pos.Location.Coordinates[2]
        lo = (snap(cx - p.XDim / 2), snap(cy - p.YDim / 2), snap(z0))
        hi = (snap(cx + p.XDim / 2), snap(cy + p.YDim / 2), snap(z0 + item.Depth))
        boxes[el.Tag] = {"cls": cls, "lo": lo, "hi": hi, "global_id": el.GlobalId}
    return boxes


def speckle_boxes(vid):
    d = json.loads((REF / f"S1_PMI_Normalized_{vid}.json").read_text(encoding="utf-8"))
    return {e["pmi_element_id"]: (tuple(snap(v) for v in e["geometry"]["bbox_min"]),
                                  tuple(snap(v) for v in e["geometry"]["bbox_max"]),
                                  e["geometry"]["axis_aligned_box"]) for e in d["elements"]}


# ------------------------------------------------------------------ exact cell partition
def partition(boxes):
    axes = [sorted({b[k][i] for b in boxes.values() for k in ("lo", "hi")}) for i in range(3)]
    shape = [len(a) - 1 for a in axes]
    owner, members_of, unresolved = {}, {}, []
    for idx in product(*[range(n) for n in shape]):
        c = [(axes[i][idx[i]] + axes[i][idx[i] + 1]) / 2 for i in range(3)]
        mem = sorted(pid for pid, b in boxes.items() if all(b["lo"][i] < c[i] < b["hi"][i] for i in range(3)))
        if not mem:
            continue
        members_of[idx] = mem
        top = max(PRIORITY[boxes[p]["cls"]] for p in mem)
        winners = [p for p in mem if PRIORITY[boxes[p]["cls"]] == top]
        if len(winners) > 1:
            unresolved.append({"cell": idx, "members": mem})
            continue
        owner[idx] = winners[0]
    return axes, shape, owner, members_of, unresolved


def cell_volume(axes, idx):
    v = 1.0
    for i in range(3):
        v *= axes[i][idx[i] + 1] - axes[i][idx[i]]
    return v


def element_solid(pid, axes, owner):
    cells = [c for c, o in owner.items() if o == pid]
    vol = sum(cell_volume(axes, c) for c in cells)
    lo = tuple(min(axes[i][c[i]] for c in cells) for i in range(3))
    hi = tuple(max(axes[i][c[i] + 1] for c in cells) for i in range(3))
    bbox_vol = (hi[0] - lo[0]) * (hi[1] - lo[1]) * (hi[2] - lo[2])
    is_box = abs(bbox_vol - vol) <= 1e-12
    quads = []
    for c in cells:
        for name, (ax, sgn) in DIRS.items():
            n = list(c)
            n[ax] += sgn
            if owner.get(tuple(n)) == pid:
                continue
            quads.append((name, cell_face(axes, c, ax, sgn)))
    return {"cells": cells, "volume": vol, "lo": lo, "hi": hi, "is_box": is_box, "quads": quads}


def cell_face(axes, c, ax, sgn):
    """4 corners of the cell face normal to axis ax on side sgn, counter-clockwise seen from outside."""
    u, v = [a for a in range(3) if a != ax]
    plane = axes[ax][c[ax] + (1 if sgn > 0 else 0)]
    u0, u1 = axes[u][c[u]], axes[u][c[u] + 1]
    v0, v1 = axes[v][c[v]], axes[v][c[v] + 1]

    def pt(a, b):
        p = [0.0, 0.0, 0.0]
        p[ax], p[u], p[v] = plane, a, b
        return tuple(p)
    loop = [pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)]
    # (u, v, ax) right-handed for ax = 0 (y,z,x), 1 (x,z,y)? use explicit check: normal of loop must equal sgn*e_ax
    import numpy as np
    a, b, d = (np.array(x) for x in loop[:3])
    nrm = np.cross(b - a, d - b)
    if nrm[ax] * sgn < 0:
        loop.reverse()
    return loop


# ------------------------------------------------------------------ IFC writing
def gid(*key):
    import ifcopenshell.guid
    return ifcopenshell.guid.compress(uuid.uuid5(NS, "S4|" + "|".join(key)).hex)


def build_version(lab, out_dir):
    import ifcopenshell
    import ifcopenshell.api.pset
    import ifcopenshell.util.element as uel
    src = INPUTS / f"S1_{lab}_prototype_IFC4.ifc"
    if sha(src) != ACCEPTED[lab]:
        raise SystemExit(f"input {src} hash mismatch")
    f = ifcopenshell.open(str(src))
    boxes = read_boxes(f)
    sp = speckle_boxes(VERSIONS[lab])
    cross = {pid: (b["lo"], b["hi"]) == sp[pid][:2] and sp[pid][2] for pid, b in boxes.items()}
    if not all(cross.values()):
        raise SystemExit(f"{lab}: IFC solids differ from the retrieved Speckle solids: {cross}")
    axes, shape, owner, members_of, unresolved = partition(boxes)
    if unresolved:
        # never silently assign: stop and report
        write_json(S4 / "reports" / f"S4_{lab}_UNRESOLVED_cells.json", unresolved)
        raise SystemExit(f"{lab}: {len(unresolved)} unresolved same-category cells; see report")
    solids = {pid: element_solid(pid, axes, owner) for pid in boxes}

    # removed volume and who received it
    removed = {pid: {} for pid in boxes}
    same_cat = []
    for c, mem in members_of.items():
        o = owner[c]
        vol = cell_volume(axes, c)
        for p in mem:
            if p != o:
                removed[p][o] = removed[p].get(o, 0.0) + vol
        cats = [boxes[p]["cls"] for p in mem]
        for cat in set(cats):
            if cats.count(cat) > 1:
                same_cat.append({"cell": list(c), "category": cat, "members": [p for p in mem if boxes[p]["cls"] == cat],
                                 "resolved_by": o, "resolved_by_category": boxes[o]["cls"], "volume_m3": vol})

    body_ctx = next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier == "Body")
    records = {}
    for el in sorted(f.by_type("IfcElement"), key=lambda e: e.Tag):
        pid = el.Tag
        s = solids[pid]
        b = boxes[pid]
        rep = [r for r in el.Representation.Representations if r.RepresentationIdentifier == "Body"][0]
        old = rep.Items[0]
        if s["is_box"]:
            (x0, y0, z0), (x1, y1, z1) = s["lo"], s["hi"]
            prof = f.createIfcRectangleProfileDef("AREA", None, f.createIfcAxis2Placement2D(
                f.createIfcCartesianPoint((snap((x0 + x1) / 2), snap((y0 + y1) / 2)))), snap(x1 - x0), snap(y1 - y0))
            item = f.createIfcExtrudedAreaSolid(prof, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, z0))),
                                                f.createIfcDirection((0.0, 0.0, 1.0)), snap(z1 - z0))
            rep_type, item_type = "SweptSolid", "IfcExtrudedAreaSolid"
        else:
            pts = {}

            def P(p):
                if p not in pts:
                    pts[p] = f.createIfcCartesianPoint(p)
                return pts[p]
            faces = [f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop([P(p) for p in loop]), True)])
                     for _, loop in sorted(s["quads"], key=lambda q: (q[0], q[1]))]
            item = f.createIfcFacetedBrep(f.createIfcClosedShell(faces))
            rep_type, item_type = "Brep", "IfcFacetedBrep"
        rep.Items = [item]
        rep.RepresentationType = rep_type
        uel.remove_deep2(f, old)

        # quantities: one authored volume = represented computational solid
        qto = next(r.RelatingPropertyDefinition for r in el.IsDefinedBy
                   if r.is_a("IfcRelDefinesByProperties") and r.RelatingPropertyDefinition.is_a("IfcElementQuantity"))
        (q,) = qto.Quantities
        original_gross = q.VolumeValue
        q.Name, q.VolumeValue = "NetVolume", s["volume"]
        q.Description = "Represented computational solid volume (equals the Body); HYPOTHETICAL allocation SLAB > COLUMN > BEAM"
        for r in list(el.IsDefinedBy):
            if r.is_a("IfcRelDefinesByProperties") and r.RelatingPropertyDefinition.Name == "PMI_Quantities_Hypothetical":
                ifcopenshell.api.pset.remove_pset(f, product=el, pset=r.RelatingPropertyDefinition)
        ps = ifcopenshell.api.pset.add_pset(f, product=el, name="PMI_Computational_Geometry")
        rem_total = sum(removed[pid].values())
        topo = describe(pid, b, s, removed[pid])
        ifcopenshell.api.pset.edit_pset(f, pset=ps, properties={
            "AllocationRule": RULE,
            "OriginalArchitecturalGross_m3": float(original_gross),
            "RemovedIntersection_m3": float(round(rem_total, 12)),
            "RemovedTo": "; ".join(f"{k}:{round(v, 9)}" for k, v in sorted(removed[pid].items())) or "none",
            "ComputationalSolid_m3": float(s["volume"]),
            "RepresentationType": f"{rep_type}/{item_type}",
            "TopologyChange": topo,
            "SourcePrototypeFile": src.name, "SourcePrototypeSHA256": ACCEPTED[lab],
            "SourceSpeckleVersionId": VERSIONS[lab],
            "Status": "HYPOTHETICAL_COMPUTATIONAL_REPRESENTATION_NOT_APPROVED"})
        records[pid] = {"ifc_class": el.is_a(), "global_id": el.GlobalId, "storey": el.ContainedInStructure[0].RelatingStructure.Name,
                        "original_lo": b["lo"], "original_hi": b["hi"], "original_gross_m3": original_gross,
                        "computational_lo": s["lo"], "computational_hi": s["hi"], "computational_m3": s["volume"],
                        "removed_m3": rem_total, "removed_to": removed[pid], "is_box": s["is_box"],
                        "representation": f"{rep_type}/{item_type}", "brep_faces": None if s["is_box"] else len(s["quads"]),
                        "topology_change": topo, "cells_owned": len(s["cells"])}

    # deterministic identities for new IfcRoot entities; sort SET attributes as S1 did
    for ent in sorted(f.by_type("IfcRoot"), key=lambda x: x.id()):
        if ent.is_a("IfcPropertySet") and ent.Name == "PMI_Computational_Geometry":
            owner_tag = ent.DefinesOccurrence[0].RelatedObjects[0].Tag
            ent.GlobalId = gid(lab, "Pset", owner_tag)
            ent.DefinesOccurrence[0].GlobalId = gid(lab, "RelDefines", owner_tag)
    for ent in [*f.by_type("IfcRelationship"), *f.by_type("IfcUnitAssignment")]:
        for i, value in enumerate(ent):
            if isinstance(value, tuple) and value and all(isinstance(v, ifcopenshell.entity_instance) for v in value):
                ent[i] = tuple(sorted(value, key=lambda v: v.id()))
    name = f"S4_{lab}_computational_IFC4.ifc"
    f.header.file_name.name = name
    f.header.file_name.time_stamp = "2026-11-29T00:00:00"
    out = out_dir / name
    out.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(out))
    return out, {"version": lab, "speckle_version_id": VERSIONS[lab], "source": src.name, "source_sha256": ACCEPTED[lab],
                 "output": name, "output_sha256": sha(out), "speckle_crosscheck_identical": cross,
                 "grid_axes_m": axes, "cells_total": shape[0] * shape[1] * shape[2], "cells_occupied": len(members_of),
                 "unresolved_cells": unresolved, "same_category_overlaps": same_cat,
                 "original_union_m3": sum(cell_volume(axes, c) for c in members_of),
                 "computational_total_m3": sum(r["computational_m3"] for r in records.values()),
                 "original_gross_total_m3": sum(r["original_gross_m3"] for r in records.values()),
                 "elements": records}


def describe(pid, b, s, removed):
    if not removed:
        return "unchanged (no lower-priority loss)"
    parts = []
    lo, hi = s["lo"], s["hi"]
    if s["is_box"]:
        d = [f"{ax}:{b['lo'][i]}..{b['hi'][i]} -> {lo[i]}..{hi[i]}" for i, ax in enumerate("xyz")
             if (b["lo"][i], b["hi"][i]) != (lo[i], hi[i])]
        parts.append("box trimmed: " + ", ".join(d))
    else:
        parts.append("non-box: original box minus slab region; remains a single closed non-convex solid "
                     f"(bbox unchanged {b['lo']}..{b['hi']}); written as IfcFacetedBrep")
    parts.append("removed to " + ", ".join(sorted(removed)))
    return "; ".join(parts)


def cmd_build(out_dir):
    reports = {}
    for lab in VERSIONS:
        _, rep = build_version(lab, out_dir)
        reports[lab] = rep
    target = S4 / "reports" if out_dir == S4 / "ifc" else out_dir
    write_json(target / "S4_Geometry_Transformation_Data.json", reports)
    for lab, r in reports.items():
        print(lab, r["output_sha256"][:16], "union", round(r["original_union_m3"], 9), "comp", round(r["computational_total_m3"], 9),
              "unresolved", len(r["unresolved_cells"]), "same-cat", len(r["same_category_overlaps"]),
              {k: (round(v["computational_m3"], 6), v["representation"]) for k, v in r["elements"].items()})


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["inputs"]:
        cmd_inputs()
    elif a[:1] == ["build"]:
        cmd_build(Path(a[2]).resolve() if a[1:2] == ["--out"] else S4 / "ifc")
    else:
        raise SystemExit(__doc__)
