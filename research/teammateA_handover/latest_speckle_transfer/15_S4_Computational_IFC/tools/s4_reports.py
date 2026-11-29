"""S4 - tabular reports from the validation / transformation outputs (no new geometry computed here).

    <venv>/python -I -B tools/s4_reports.py
"""
import csv
import json
from itertools import combinations
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
V = json.loads((S4 / "reports" / "S4_Geometry_Validation_Report.json").read_text(encoding="utf-8"))
T = json.loads((S4 / "reports" / "S4_Geometry_Transformation_Data.json").read_text(encoding="utf-8"))
XW = list(csv.DictReader((S4 / "inputs" / "reference" / "S3_Identity_Crosswalk.csv").open(encoding="utf-8")))
VIEWER = S4 / "viewer" / "S4_Viewer_Verification_Results.csv"


def write(name, rows):
    p = S4 / "reports" / name
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    ref = {}
    for r in csv.DictReader((S4 / "inputs" / "reference" / "S1_Quantity_Reconciliation.csv").open(encoding="utf-8")):
        ref[(r["version"], r["pmi_element_id"])] = r
    pair_rows, rec_rows = [], []
    for lab in VERSIONS:
        v = V[lab]
        pc, po = v["pairwise_intersections_computational_m3"], v["pairwise_intersections_original_m3"]
        ids = sorted(v["geometry"])
        for a, b in combinations(ids, 2):
            k = f"{a}-{b}"
            pair_rows.append({"version": lab, "pair": k, "original_intersection_m3": round(po.get(k, 0.0), 9),
                              "computational_intersection_m3": round(pc[k], 12),
                              "status": "DISJOINT" if pc[k] <= 1e-9 else "INTERSECTING",
                              "method": "ray-cast point-in-mesh on tessellated IFC, vertex grid; tolerance 1e-9 m3 (computational, not AP-TOL)"})
        tot = {"g": 0, "c": 0, "s1n": 0, "q": 0}
        for e in ids:
            g, rr, q = v["geometry"][e], v["reconciliation"][e], v["quantities"][e]
            t = T[lab]["elements"][e]
            s1 = ref[(lab, e)]
            qv = list(q["qto"].values())[0]
            rec_rows.append({"version": lab, "speckle_version_id": VERSIONS[lab], "pmi_element_id": e,
                             "s1_reference_gross_m3": s1["reference_gross_m3"],
                             "accepted_ifc_gross_m3__tessellated": round(rr["original_gross_m3"], 9),
                             "computational_ifc_solid_m3__tessellated": round(g["volume_m3"], 9),
                             "computational_ifc_qto_NetVolume_m3": round(qv, 9),
                             "s1_derived_net_m3__hypothetical_rule": s1["speckle_derived_net_m3"],
                             "removed_intersection_m3": round(rr["removed_m3"], 9),
                             "removed_to": "; ".join(f"{k}:{round(x, 9)}" for k, x in sorted(t["removed_to"].items())) or "none",
                             "representation": t["representation"],
                             "status": "RECONCILED" if abs(g["volume_m3"] - float(s1["speckle_derived_net_m3"])) <= 1e-9
                             and abs(qv - g["volume_m3"]) <= 1e-9 else "NOT_RECONCILED"})
            tot["g"] += rr["original_gross_m3"]; tot["c"] += g["volume_m3"]; tot["q"] += qv; tot["s1n"] += float(s1["speckle_derived_net_m3"])
        s1t = ref[(lab, "TOTAL")]
        rec_rows.append({"version": lab, "speckle_version_id": VERSIONS[lab], "pmi_element_id": "TOTAL",
                         "s1_reference_gross_m3": s1t["reference_gross_m3"], "accepted_ifc_gross_m3__tessellated": round(tot["g"], 9),
                         "computational_ifc_solid_m3__tessellated": round(tot["c"], 9), "computational_ifc_qto_NetVolume_m3": round(tot["q"], 9),
                         "s1_derived_net_m3__hypothetical_rule": s1t["speckle_derived_net_m3"], "removed_intersection_m3": round(tot["g"] - tot["c"], 9),
                         "removed_to": "", "representation": "",
                         "status": "RECONCILED" if abs(tot["c"] - {"V1": 12.32, "V2": 13.51}[lab]) <= 1e-9 else "NOT_RECONCILED"})
    write("S4_Pairwise_Intersection_Report.csv", pair_rows)
    write("S4_Element_Quantity_Reconciliation.csv", rec_rows)

    viewer = {}
    if VIEWER.exists():
        for r in csv.DictReader(VIEWER.open(encoding="utf-8")):
            if r["viewer"] == "official_speckle":
                viewer[(r["version_label"], r["pmi_element_id"])] = r
    out = []
    for r in XW:
        lab, e = r["version_label"], r["pmi_element_id"]
        t = T[lab]["elements"][e]
        vv = viewer.get((lab, e), {})
        out.append({
            "pmi_element_id": e, "version_label": lab, "speckle_project_id": r["speckle_project_id"], "speckle_model_id": r["speckle_model_id"],
            "speckle_version_id": r["speckle_version_id"], "rhino_object_guid": r["rhino_object_guid"],
            "speckle_application_id": r["speckle_application_id"], "speckle_element_id": r["speckle_element_id"],
            "speckle_version_specific_reference": r["speckle_version_specific_reference"],
            "ifc_global_id_accepted_prototype": r["ifc_global_id"], "ifc_global_id_computational": t["global_id"],
            "ifc_global_id_preserved": str(r["ifc_global_id"] == t["global_id"]), "ifc_entity_class": t["ifc_class"],
            "ifc_storey": t["storey"], "accepted_prototype_file": T[lab]["source"], "accepted_prototype_sha256": T[lab]["source_sha256"],
            "computational_ifc_file": T[lab]["output"], "computational_ifc_sha256": T[lab]["output_sha256"],
            "computational_representation": t["representation"],
            "official_viewer_identifier_displayed": vv.get("observed_identifier_verbatim") or "UNVERIFIED",
            "official_viewer_object_id": "UNVERIFIED" if not vv.get("viewer_object_id_verified") else vv["viewer_object_id_verified"],
            "official_viewer_evidence_file": vv.get("screenshot_file", ""), "official_viewer_status": vv.get("result") or "NOT_RUN",
            "pmi_renderer_selection_key": r["speckle_application_id"],
            "pmi_renderer_selection_key_status": "PROGRAMMATICALLY_VERIFIED (S4 app tests: mesh key == application_id == crosswalk); this is PMI's renderer, not the official viewer",
            "construction_package_id": "NOT_AVAILABLE (no authorized PMI engine output)",
            "schedule_activity_ids": "NOT_AVAILABLE (no authorized PMI engine output)",
            "identity_note": ("PMI ID, Rhino GUID and application_id are stable source identifiers; IFC GlobalId is DERIVED (compress of application_id) "
                              "and preserved from the accepted prototype; viewer object id, package id and activity ids are separate identifiers and "
                              "never inferred from any of the others.")})
    write("S4_Identity_Crosswalk.csv", out)
    print(len(pair_rows), "pairs;", sorted({r["status"] for r in pair_rows}), "|", len(rec_rows), "recon rows;",
          sorted({r["status"] for r in rec_rows}), "|", len(out), "crosswalk rows; preserved", sum(r["ifc_global_id_preserved"] == "True" for r in out))


if __name__ == "__main__":
    main()
