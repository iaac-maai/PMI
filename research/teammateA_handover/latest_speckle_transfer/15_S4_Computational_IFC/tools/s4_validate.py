"""S4 Phase 1.3 - independent validation of the computational IFC4 files.

    <venv>/python -I -B tools/s4_validate.py [--express-python <python with ifcopenshell + pytest>]

Independent of s4_geometry.py: it re-reads the written IFC files and the accepted prototypes, tessellates every
Body with IfcOpenShell (world coordinates) and decides inside/outside by ray casting on the grid of all
tessellated vertex coordinates. For orthogonal polyhedra every grid cell lies wholly inside or outside each solid,
so cell sums are exact up to floating point.

Numerical tolerances (computational checks only; NOT engineering tolerances and NOT AP-TOL):
  COORD_TOL = 1e-9 m    vertex snapping when forming the grid
  VOL_TOL   = 1e-9 m3   element / total / overlap / symmetric-difference volume comparisons
"""
import hashlib
import json
import subprocess
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np

S4 = Path(__file__).resolve().parent.parent
VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
EXPECTED_TOTAL = {"V1": 12.320, "V2": 13.510}
EXPECTED_GROSS = {"V1": 14.032, "V2": 15.292}
COORD_TOL, VOL_TOL = 1e-9, 1e-9
RAY = np.array([1.0, 0.0012345, 0.0016789])
QUANTITY_BASIS_NAMES = {"volume", "area", "representedbodyvolume", "materialconcretevolume", "netvolume", "grossvolume",
                        "netsidearea", "grosssidearea", "netsurfacearea", "grosssurfacearea", "netarea", "grossarea",
                        "netweight", "grossweight", "netmass", "grossmass"}   # pmi_core/bim/quantities.py COMMON_BASIS keys (subset shown there)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def meshes(path):
    import ifcopenshell
    import ifcopenshell.geom
    f = ifcopenshell.open(str(path))
    s = ifcopenshell.geom.settings()
    s.set("use-world-coords", True)
    out = {}
    for el in f.by_type("IfcElement"):
        g = ifcopenshell.geom.create_shape(s, el).geometry
        out[el.Tag] = (np.asarray(g.verts, float).reshape(-1, 3), np.asarray(g.faces, int).reshape(-1, 3))
    return f, out


def closed_manifold(v, faces):
    vr = np.round(v / COORD_TOL) * COORD_TOL
    uv, remap = np.unique(vr, axis=0, return_inverse=True)
    fc = remap.reshape(-1)[faces]
    edges = Counter((int(a), int(b)) for t in fc for a, b in zip(t, np.roll(t, -1)))
    paired = all(a != b and n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items())
    euler = len(uv) - len(edges) // 2 + len(fc)
    # connectivity (one shell)
    parent = list(range(len(uv)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b in edges:
        parent[find(a)] = find(b)
    shells = len({find(i) for i in set(fc.flat)})
    tri = uv[fc]
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    n = np.cross(b - a, c - a)
    vol = float(np.einsum("ij,ij->", a, n) / 6)
    # convexity (re-statement of pmi_core/bim/geometry.py:55-58; Agent 1 code not executed)
    pts = uv - uv.mean(axis=0)
    t2 = pts[fc]
    nn = np.cross(t2[:, 1] - t2[:, 0], t2[:, 2] - t2[:, 0])
    ln = np.linalg.norm(nn, axis=1)
    scale = float(np.ptp(pts, axis=0).max())
    convex = all(np.max((pts - p) @ (nv / l * np.sign(vol))) <= scale * 1e-8 for p, nv, l in zip(t2[:, 0], nn, ln))
    return {"closed_consistently_oriented": paired, "euler_characteristic": euler, "shells": shells,
            "signed_volume_positive": vol > 0, "volume_m3": abs(vol), "convex_pmi_core_restated": bool(convex),
            "triangles": len(fc), "degenerate_triangles": int((ln <= scale ** 2 * 1e-14).sum())}


def inside(points, v, faces):
    """Ray-cast parity for many points against one triangle mesh (Moller-Trumbore)."""
    tri = v[faces]
    e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    h = np.cross(RAY, e2)
    det = np.einsum("ij,ij->i", e1, h)
    ok = np.abs(det) > 1e-15
    inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
    s = points[:, None, :] - tri[None, :, 0]
    u = np.einsum("pti,ti->pt", s, h) * inv
    q = np.cross(s, e1[None])
    w = (q @ RAY) * inv
    t = np.einsum("pti,ti->pt", q, e2) * inv
    hit = ok & (u >= 0) & (u <= 1) & (w >= 0) & (u + w <= 1) & (t > 0)
    return hit.sum(axis=1) % 2 == 1


def validate_version(lab):
    import ifcopenshell.util.element as uel
    import ifcopenshell.validate
    comp_path = S4 / "ifc" / f"S4_{lab}_computational_IFC4.ifc"
    orig_path = S4 / "inputs" / "accepted_prototypes" / f"S1_{lab}_prototype_IFC4.ifc"
    fc, mc = meshes(comp_path)
    fo, mo = meshes(orig_path)
    R = {"version": lab, "file": comp_path.name, "sha256": sha(comp_path), "source": orig_path.name, "source_sha256": sha(orig_path)}
    chk = {}

    # --- structure & identity preservation
    els_c = {e.Tag: e for e in fc.by_type("IfcElement")}
    els_o = {e.Tag: e for e in fo.by_type("IfcElement")}
    chk["nine_structural_elements"] = sorted(els_c) == sorted(els_o) and len(els_c) == 9
    chk["class_counts"] = dict(Counter(e.is_a() for e in els_c.values()))
    chk["classes_preserved"] = all(els_c[k].is_a() == els_o[k].is_a() for k in els_c)
    st_c = {s.Name: s.GlobalId for s in fc.by_type("IfcBuildingStorey")}
    st_o = {s.Name: s.GlobalId for s in fo.by_type("IfcBuildingStorey")}
    chk["two_storeys_preserved_with_globalids"] = st_c == st_o and len(st_c) == 2
    chk["storey_elevations"] = {s.Name: s.Elevation for s in fc.by_type("IfcBuildingStorey")}
    chk["containment_preserved"] = all(
        len(els_c[k].ContainedInStructure) == 1 and
        els_c[k].ContainedInStructure[0].RelatingStructure.GlobalId == els_o[k].ContainedInStructure[0].RelatingStructure.GlobalId
        for k in els_c)
    chk["element_globalids_preserved"] = all(els_c[k].GlobalId == els_o[k].GlobalId for k in els_c)
    chk["spatial_globalids_preserved"] = all(
        {e.GlobalId for e in fc.by_type(c)} == {e.GlobalId for e in fo.by_type(c)} for c in ("IfcProject", "IfcSite", "IfcBuilding"))
    chk["name_tag_preserved"] = all((els_c[k].Name, els_c[k].Tag) == (els_o[k].Name, els_o[k].Tag) for k in els_c)
    chk["pset_PMI_Speckle_Source_identical"] = all(
        uel.get_pset(els_c[k], "PMI_Speckle_Source") | {"id": 0} == uel.get_pset(els_o[k], "PMI_Speckle_Source") | {"id": 0} for k in els_c)
    chk["speckle_version_in_pset"] = all(uel.get_pset(els_c[k], "PMI_Speckle_Source")["SpeckleVersionId"] == VERSIONS[lab] for k in els_c)
    mats = {k: [(m.RelatingMaterial.is_a(), m.RelatingMaterial.Name) for m in els_c[k].HasAssociations if m.is_a("IfcRelAssociatesMaterial")] for k in els_c}
    chk["material_C30_37_preserved"] = all(v == [("IfcMaterial", "C30/37")] for v in mats.values())
    u = lambda f: sorted((x.UnitType, x.Prefix, x.Name) for x in f.by_type("IfcProject")[0].UnitsInContext.Units)
    chk["units_preserved"] = u(fc) == u(fo)
    chk["units"] = u(fc)

    # --- representation, quantities
    rep = {}
    for k, e in els_c.items():
        bodies = [r for r in e.Representation.Representations if r.RepresentationIdentifier == "Body"]
        rep[k] = {"bodies": len(bodies), "items": [i.is_a() for i in bodies[0].Items], "type": bodies[0].RepresentationType,
                  "has_openings": bool(getattr(e, "HasOpenings", ()))}
    chk["single_body_single_item_no_openings"] = all(r["bodies"] == 1 and len(r["items"]) == 1 and not r["has_openings"] for r in rep.values())
    chk["item_types_supported_by_pmi_core_list"] = all(r["items"][0] in ("IfcExtrudedAreaSolid", "IfcFacetedBrep") for r in rep.values())

    # --- geometry per element
    geo = {k: closed_manifold(*mc[k]) for k in sorted(mc)}
    geo_o = {k: closed_manifold(*mo[k]) for k in sorted(mo)}
    chk["all_solids_closed_single_shell_oriented"] = all(g["closed_consistently_oriented"] and g["euler_characteristic"] == 2 and g["shells"] == 1
                                                        and g["signed_volume_positive"] and g["degenerate_triangles"] == 0 for g in geo.values())
    chk["all_volumes_positive"] = all(g["volume_m3"] > VOL_TOL for g in geo.values())
    chk["non_convex_elements_pmi_core_restated"] = sorted(k for k, g in geo.items() if not g["convex_pmi_core_restated"])

    qty = {}
    for k, e in els_c.items():
        qsets = uel.get_psets(e, qtos_only=True)
        psets = uel.get_psets(e, psets_only=True)
        vols = {(qn, n): v for qn, d in qsets.items() for n, v in d.items() if n != "id"}
        basis_props = [(pn, n) for pn, d in psets.items() for n in d if n != "id" and n.replace(" ", "").replace("_", "").replace("-", "").casefold() in QUANTITY_BASIS_NAMES]
        qty[k] = {"qto": {f"{a}.{b}": v for (a, b), v in vols.items()}, "pset_props_with_quantity_basis_names": basis_props,
                  "PMI_Computational_Geometry": {n: v for n, v in psets.get("PMI_Computational_Geometry", {}).items() if n != "id"},
                  "PMI_Quantities_Hypothetical_present": "PMI_Quantities_Hypothetical" in psets}
    chk["exactly_one_authored_volume_NetVolume_equals_body"] = all(
        len(q["qto"]) == 1 and list(q["qto"])[0].endswith(".NetVolume") and abs(list(q["qto"].values())[0] - geo[k]["volume_m3"]) <= 1e-8
        for k, q in qty.items())
    chk["no_GrossVolume_quantity"] = all(not any(n.endswith("GrossVolume") for n in q["qto"]) for q in qty.values())
    chk["no_pset_property_named_as_quantity_basis"] = all(not q["pset_props_with_quantity_basis_names"] for q in qty.values())
    chk["original_gross_preserved_in_pset"] = all(
        abs(q["PMI_Computational_Geometry"]["OriginalArchitecturalGross_m3"] - geo_o[k]["volume_m3"]) <= VOL_TOL for k, q in qty.items())

    # --- volume reconciliation vs S1 derived net (independent source)
    s1 = json.loads((S4 / "inputs" / "reference" / f"S1_PMI_Normalized_{VERSIONS[lab]}.json").read_text(encoding="utf-8"))
    net = {e["pmi_element_id"]: e["quantities"]["net_volume_m3"] for e in s1["elements"]}
    recon = {k: {"original_gross_m3": geo_o[k]["volume_m3"], "computational_m3": geo[k]["volume_m3"], "s1_derived_net_m3": net[k],
                 "removed_m3": geo_o[k]["volume_m3"] - geo[k]["volume_m3"], "diff_vs_s1_net_m3": geo[k]["volume_m3"] - net[k],
                 "status": "RECONCILED" if abs(geo[k]["volume_m3"] - net[k]) <= VOL_TOL else "NOT_RECONCILED"} for k in sorted(geo)}
    tot = sum(g["volume_m3"] for g in geo.values())
    chk["element_volumes_reconciled"] = all(r["status"] == "RECONCILED" for r in recon.values())
    chk["total_equals_expected"] = abs(tot - EXPECTED_TOTAL[lab]) <= VOL_TOL
    chk["original_gross_total_equals_expected"] = abs(sum(g["volume_m3"] for g in geo_o.values()) - EXPECTED_GROSS[lab]) <= VOL_TOL

    # --- grid: pairwise intersections and union comparison
    allv = np.vstack([m[0] for m in (*mc.values(), *mo.values())])
    axes = [np.unique(np.round(allv[:, i] / COORD_TOL) * COORD_TOL) for i in range(3)]
    cx, cy, cz = [(a[:-1] + a[1:]) / 2 for a in axes]
    dx, dy, dz = [np.diff(a) for a in axes]
    P = np.array(np.meshgrid(cx, cy, cz, indexing="ij")).reshape(3, -1).T
    W = np.array(np.meshgrid(dx, dy, dz, indexing="ij")).reshape(3, -1).T.prod(axis=1)
    inC = {k: inside(P, *mc[k]) for k in sorted(mc)}
    inO = {k: inside(P, *mo[k]) for k in sorted(mo)}
    grid_vol_c = {k: float(W[m].sum()) for k, m in inC.items()}
    chk["grid_volume_equals_mesh_volume"] = all(abs(grid_vol_c[k] - geo[k]["volume_m3"]) <= VOL_TOL for k in geo)
    pairs_c = {f"{a}-{b}": float(W[inC[a] & inC[b]].sum()) for a, b in combinations(sorted(inC), 2)}
    pairs_o = {f"{a}-{b}": float(W[inO[a] & inO[b]].sum()) for a, b in combinations(sorted(inO), 2)}
    chk["max_pairwise_intersection_m3_computational"] = max(pairs_c.values())
    chk["no_positive_volume_intersections"] = max(pairs_c.values()) <= VOL_TOL
    uc = np.any(np.array(list(inC.values())), axis=0)
    uo = np.any(np.array(list(inO.values())), axis=0)
    chk["union_original_m3"] = float(W[uo].sum())
    chk["union_computational_m3"] = float(W[uc].sum())
    chk["symmetric_difference_m3"] = float(W[uo ^ uc].sum())
    chk["union_preserved_no_gaps_no_additions"] = chk["symmetric_difference_m3"] <= VOL_TOL

    # --- Agent 1 bbox-overlap guard, restated (engineering.py:193-195)
    bb = {k: [(float(m[0][:, i].min()), float(m[0][:, i].max())) for i in range(3)] for k, m in mc.items()}
    bbox_pairs = [f"{a}-{b}" for a, b in combinations(sorted(bb), 2)
                  if all(min(x[1], y[1]) - max(x[0], y[0]) > 1e-8 for x, y in zip(bb[a], bb[b]))]
    chk["agent1_bbox_overlap_guard_pairs_restated"] = bbox_pairs

    # --- schema validation
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(fc, lg)
    chk["schema_errors"] = len(lg.statements)
    R.update({"checks": chk, "representation": rep, "geometry": geo, "quantities": qty, "reconciliation": recon,
              "total_computational_m3": tot, "pairwise_intersections_computational_m3": pairs_c,
              "pairwise_intersections_original_m3": {k: v for k, v in pairs_o.items() if v > VOL_TOL},
              "grid": {"cells": int(len(W)), "axes_lengths": [len(a) for a in axes]},
              "tolerances": {"COORD_TOL_m": COORD_TOL, "VOL_TOL_m3": VOL_TOL,
                             "statement": "Computational comparison tolerances only; not engineering tolerances; AP-TOL remains unset/PENDING."}})
    return R


def express(py):
    code = ("import sys,json,ifcopenshell,ifcopenshell.validate as v\nout={}\n"
            "for p in sys.argv[1:]:\n f=ifcopenshell.open(p); lg=v.json_logger(); v.validate(f,lg,express_rules=True)\n"
            " out[p.split('/')[-1].split(chr(92))[-1]]={'issues':len(lg.statements),'messages':[str(s.get('message'))[:300] for s in lg.statements][:20]}\n"
            "print(json.dumps({'ifcopenshell':ifcopenshell.version,'results':out}))")
    files = [str(S4 / "ifc" / f"S4_{l}_computational_IFC4.ifc") for l in VERSIONS] + \
            [str(S4 / "inputs" / "accepted_prototypes" / f"S1_{l}_prototype_IFC4.ifc") for l in VERSIONS]
    r = subprocess.run([py, "-I", "-B", "-c", code, *files], capture_output=True, text=True)
    if r.returncode:
        return {"run": False, "reason": r.stderr[-500:]}
    d = json.loads(r.stdout)
    d["run"] = True
    d["environment"] = "separate venv (ifcopenshell 0.9.0.post1 + pytest); accepted environments unchanged"
    d["negative_control"] = "Verified in S4: setting IfcExtrudedAreaSolid.ExtrudedDirection=(1,0,0) produces 1 rule violation (WR31) that schema-only validation does not report."
    return d


def main():
    out = {lab: validate_version(lab) for lab in VERSIONS}
    if "--express-python" in sys.argv:
        out["express_rules"] = express(sys.argv[sys.argv.index("--express-python") + 1])
    p = S4 / "reports" / "S4_Geometry_Validation_Report.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps(out, indent=2, default=float) + "\n", encoding="utf-8")
    for lab in VERSIONS:
        c = out[lab]["checks"]
        print(lab, {k: v for k, v in c.items() if not isinstance(v, (dict, list)) or k.startswith(("non_convex", "agent1"))})
    if "express_rules" in out:
        print("EXPRESS", {k: v["issues"] for k, v in out["express_rules"].get("results", {}).items()} or out["express_rules"])


if __name__ == "__main__":
    main()
