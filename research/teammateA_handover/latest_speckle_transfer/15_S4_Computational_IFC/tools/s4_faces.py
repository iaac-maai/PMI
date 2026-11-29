"""S4 Phase 2 - face and contact-surface register from the computational IFC4 files.

    <venv>/python -I -B tools/s4_faces.py

Derived from the written computational IFC files (tessellated with IfcOpenShell, inside/outside by ray casting on
the vertex grid, see s4_validate.py). Every boundary cell face is either EXTERNAL (no element beyond it) or a
CONTACT with exactly one other element. Coplanar, same-neighbour cell faces are merged into connected patches.

GEOMETRY ONLY. A geometric face or contact is NOT a formwork requirement. Formwork areas are for Nandini to
determine from construction sequence, temporary works and engineering rules.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

S4 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S4 / "tools"))
import s4_validate as val  # noqa: E402

VERSIONS = val.VERSIONS
ORIENT = {(0, 1): "+X", (0, -1): "-X", (1, 1): "+Y", (1, -1): "-Y", (2, 1): "+Z", (2, -1): "-Z"}
GEOM_ROLE = {"+Z": "upward-facing (top)", "-Z": "downward-facing (soffit/underside)", "+X": "vertical side", "-X": "vertical side",
             "+Y": "vertical side", "-Y": "vertical side"}


def grid_owner(lab):
    _, mc = val.meshes(S4 / "ifc" / f"S4_{lab}_computational_IFC4.ifc")
    allv = np.vstack([m[0] for m in mc.values()])
    axes = [np.unique(np.round(allv[:, i] / val.COORD_TOL) * val.COORD_TOL) for i in range(3)]
    n = [len(a) - 1 for a in axes]
    cen = [(a[:-1] + a[1:]) / 2 for a in axes]
    P = np.array(np.meshgrid(*cen, indexing="ij")).reshape(3, -1).T
    owner = np.full(len(P), "", dtype=object)
    for k in sorted(mc):
        ins = val.inside(P, *mc[k])
        if (ins & (owner != "")).any():
            raise SystemExit(f"{lab}: overlapping ownership at {k}; run s4_validate first")
        owner[ins] = k
    return axes, owner.reshape(n)


def patches(lab):
    axes, own = grid_owner(lab)
    n = own.shape
    quads = defaultdict(list)          # (element, orient, plane, neighbour) -> [(u-index, v-index)]
    for idx in np.ndindex(n):
        e = own[idx]
        if not e:
            continue
        for ax in range(3):
            for sgn in (1, -1):
                j = list(idx)
                j[ax] += sgn
                nb = own[tuple(j)] if 0 <= j[ax] < n[ax] else ""
                if nb == e:
                    continue
                plane = float(axes[ax][idx[ax] + (1 if sgn > 0 else 0)])
                u, v = [a for a in range(3) if a != ax]
                quads[(e, ORIENT[(ax, sgn)], ax, round(plane, 9), nb or "EXTERNAL")].append((idx[u], idx[v], u, v))
    out = []
    for (e, o, ax, plane, nb), qs in quads.items():
        # connected components on the (u, v) cell lattice
        left, comps = set((a, b) for a, b, _, _ in qs), []
        u, v = qs[0][2], qs[0][3]
        while left:
            stack, comp = [left.pop()], []
            while stack:
                c = stack.pop()
                comp.append(c)
                for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    m = (c[0] + d[0], c[1] + d[1])
                    if m in left:
                        left.remove(m)
                        stack.append(m)
            comps.append(comp)
        for comp in comps:
            area = sum((axes[u][a + 1] - axes[u][a]) * (axes[v][b + 1] - axes[v][b]) for a, b in comp)
            ur = (float(axes[u][min(a for a, _ in comp)]), float(axes[u][max(a for a, _ in comp) + 1]))
            vr = (float(axes[v][min(b for _, b in comp)]), float(axes[v][max(b for _, b in comp) + 1]))
            rect = abs(area - (ur[1] - ur[0]) * (vr[1] - vr[0])) <= 1e-12
            out.append({"version": lab, "element": e, "orientation": o, "normal_axis": "XYZ"[ax], "plane_coordinate_m": plane,
                        "neighbour": nb, "kind": "EXTERNAL" if nb == "EXTERNAL" else "CONTACT", "area_m2": round(float(area), 9),
                        f"{'XYZ'[u]}_range_m": [round(x, 9) for x in ur], f"{'XYZ'[v]}_range_m": [round(x, 9) for x in vr],
                        "patch_shape": "rectangle" if rect else "non-rectangular (union of rectangles)",
                        "geometric_role": GEOM_ROLE[o] + (" at z=0 base (no foundation element modelled)" if o == "-Z" and plane == 0.0 else ""),
                        "formwork_requirement": "NOT_DETERMINED (Nandini)"})
    out.sort(key=lambda r: (r["element"], r["kind"], r["orientation"], r["plane_coordinate_m"], r["neighbour"], -r["area_m2"]))
    count = defaultdict(int)
    for r in out:
        count[r["element"]] += 1
        r["face_id"] = f"{lab}-{r['element']}-F{count[r['element']]:02d}"
    return out


def main():
    xw = {(r["version_label"], r["pmi_element_id"]): r for r in csv.DictReader(
        (S4 / "inputs" / "reference" / "S3_Identity_Crosswalk.csv").open(encoding="utf-8"))}
    tr = json.loads((S4 / "reports" / "S4_Geometry_Transformation_Data.json").read_text(encoding="utf-8"))
    vr = json.loads((S4 / "reports" / "S4_Geometry_Validation_Report.json").read_text(encoding="utf-8"))
    faces, contacts, summary = [], [], []
    for lab in VERSIONS:
        ps = patches(lab)
        faces += ps
        pair = defaultdict(float)
        for r in ps:
            if r["kind"] == "CONTACT":
                pair[tuple(sorted((r["element"], r["neighbour"]))) + (r["normal_axis"], r["plane_coordinate_m"])] += r["area_m2"] / 2
        for (a, b, ax, pl), area in sorted(pair.items()):
            contacts.append({"version": lab, "element_a": a, "element_b": b, "contact_plane": f"{ax} = {pl}", "contact_area_m2": round(area, 9),
                             "geometric_contact_only": True, "formwork_requirement": "NOT_DETERMINED (Nandini)"})
        for e, rec in sorted(tr[lab]["elements"].items()):
            x = xw[(lab, e)]
            mine = [r for r in ps if r["element"] == e]
            ext = defaultdict(float)
            for r in mine:
                if r["kind"] == "EXTERNAL":
                    ext[r["orientation"]] += r["area_m2"]
            adj = sorted({r["neighbour"] for r in mine if r["kind"] == "CONTACT"})
            g = vr[lab]["geometry"][e]
            summary.append({
                "version": lab, "speckle_version_id": VERSIONS[lab], "pmi_element_id": e,
                "rhino_object_guid": x["rhino_object_guid"], "speckle_application_id": x["speckle_application_id"],
                "speckle_element_id": "NOT_AVAILABLE (bundle objects have only application_id)",
                "ifc_global_id": rec["global_id"], "ifc_entity_class": rec["ifc_class"], "storey": rec["storey"],
                "material_designation": "C30/37 (name only; HYPOTHETICAL)", "original_section": x["section"],
                "original_bbox_min_m": rec["original_lo"], "original_bbox_max_m": rec["original_hi"],
                "computational_bbox_min_m": rec["computational_lo"], "computational_bbox_max_m": rec["computational_hi"],
                "computational_shape": "box" if rec["is_box"] else "non-box (L-shaped cap 3.3-3.5 outside slab edge)",
                "representation": rec["representation"], "topology_change": rec["topology_change"],
                "original_gross_m3": round(rec["original_gross_m3"], 9), "computational_m3": round(g["volume_m3"], 9),
                "removed_intersection_m3": round(rec["removed_m3"], 9),
                "removed_to": "; ".join(f"{k}:{round(v, 9)}" for k, v in sorted(rec["removed_to"].items())) or "none",
                "external_area_total_m2": round(sum(ext.values()), 9),
                **{f"external_area_{o}_m2": round(ext.get(o, 0.0), 9) for o in ("+X", "-X", "+Y", "-Y", "+Z", "-Z")},
                "contact_area_total_m2": round(sum(r["area_m2"] for r in mine if r["kind"] == "CONTACT"), 9),
                "adjacent_elements": "; ".join(adj),
                "geometric_provenance": (f"Computed from {tr[lab]['output']} (sha256 {tr[lab]['output_sha256'][:16]}...), derived from accepted "
                                         f"{tr[lab]['source']} (sha256 {tr[lab]['source_sha256'][:16]}...) / Speckle {VERSIONS[lab]}; "
                                         "allocation SLAB > COLUMN > BEAM HYPOTHETICAL"),
                "formwork_requirement": "NOT_DETERMINED (Nandini)"})
    d = S4 / "nandini"
    d.mkdir(exist_ok=True)
    for name, rows in (("S4_Face_Register.csv", faces), ("S4_Contact_Surface_Register.csv", contacts), ("S4_Element_Geometry_Summary.csv", summary)):
        flat = [{k: (json.dumps(v) if isinstance(v, (list, tuple)) else v) for k, v in r.items()} for r in rows]
        keys = list(dict.fromkeys(k for r in flat for k in r))
        with (d / name).open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys, lineterminator="\n")
            w.writeheader()
            w.writerows(flat)
    (d / "S4_Face_Contact_Register.json").write_text(json.dumps({
        "status": "GEOMETRY ONLY - HYPOTHETICAL computational representation; not a formwork take-off; not engineering-approved",
        "source_files": {lab: {"file": tr[lab]["output"], "sha256": tr[lab]["output_sha256"]} for lab in VERSIONS},
        "elements": summary, "contacts": contacts, "faces": faces}, indent=1) + "\n", encoding="utf-8")
    for lab in VERSIONS:
        s = [r for r in summary if r["version"] == lab]
        print(lab, "faces", sum(1 for r in faces if r["version"] == lab), "contacts", sum(1 for r in contacts if r["version"] == lab),
              {r["pmi_element_id"]: (r["external_area_total_m2"], r["contact_area_total_m2"], r["adjacent_elements"]) for r in s})


if __name__ == "__main__":
    main()
