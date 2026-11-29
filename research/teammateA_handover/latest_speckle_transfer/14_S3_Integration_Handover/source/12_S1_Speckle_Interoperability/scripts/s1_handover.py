"""S1 - build Nandini's handover deliverables from the retrieved V1/V2 Speckle data (no network access).

    <venv>/python -I -B scripts/s1_handover.py

Inputs: retrieved/<version>/{version_metadata.json, inventory.json, raw/raw_manifest.json}, model/authored_V*.json,
model/*_definition.json, reference/*.csv, normalized/*.json. Writes handover/.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import s1_speckle_to_pmi as norm  # noqa: E402

V1, V2 = "dc8f18a010", "42e005c4d4"
VERSIONS = {"V1": V1, "V2": V2}
OUT = HERE / "handover"
NANDINI = {"V1": {"gross": 14.032, "net": 12.320}, "V2": {"gross": 15.292, "net": 13.510}}
CONNECTOR = {"name": "Speckle for Rhino + Grasshopper", "version": "2026.9.6",
             "evidence": ["Windows uninstall registry DisplayVersion 2026.9.6 (installed 2026-11-26)",
                          "connector log: 'Initialized logger inside Rhino 8/2026.9.6'"]}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_csv(name, rows):
    with (OUT / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load():
    data = {}
    for label, vid in VERSIONS.items():
        meta, inv = norm.load_inventory(vid)
        authored = json.loads((HERE / "model" / f"authored_{label}.json").read_text(encoding="utf-8"))
        normalized = json.loads((HERE / "normalized" / f"S1_PMI_Normalized_{vid}.json").read_text(encoding="utf-8"))
        data[label] = {"vid": vid, "meta": meta, "inv": inv, "authored": {r["pmi_id"]: r for r in authored["elements"]},
                       "authored_doc": authored, "elements": {e["custom_properties"]["PMI_ID"]: e for e in inv["elements"]},
                       "norm": {r["pmi_element_id"]: r for r in normalized["elements"]}, "normalized": normalized}
    return data


def manifest(d):
    versions = {}
    for label, x in d.items():
        m, v = x["meta"], x["meta"]["version"]
        src = HERE / "model" / f"PMI-Speckle-Structural-Test-01_{label}.3dm"
        versions[label] = {
            "version_id": v["id"], "created_at_utc": v["createdAt"], "source_application": v["sourceApplication"],
            "referenced_object": v["referencedObject"], "representation": m["representation"],
            "author": v["authorUser"]["name"], "message": v["message"], "viewer_url": m["viewer_url"],
            "source_3dm": {"file": src.name, "sha256": sha(src), "read_only": not (src.stat().st_mode & 0o200)},
            "bundle_meta": x["inv"]["bundle_meta"], "counts": x["inv"]["counts"],
            "raw_bundle_files": json.loads((HERE / "retrieved" / x["vid"] / "raw" / "raw_manifest.json").read_text(encoding="utf-8")),
            "inventory_sha256": sha(HERE / "retrieved" / x["vid"] / "inventory.json"),
        }
    m = d["V1"]["meta"]
    return {
        "model_name": "PMI-Speckle-Structural-Test-01", "status": "HYPOTHETICAL_RESEARCH_MODEL_NOT_APPROVED_DESIGN",
        "server_url": m["server_url"], "workspace_id": m["project"]["workspaceId"],
        "project": {"id": m["project"]["id"], "name": m["project"]["name"], "visibility": m["project"]["visibility"]},
        "model": m["model"], "model_url": m["model_url"],
        "access": {"visibility": "WORKSPACE (workspace members only; not public, not link-shared)",
                   "workspace_members": [{"name": "Ahmed Belahcen", "role": "workspace:admin"},
                                         {"name": "chloe hraibeh", "role": "workspace:member; project stream:owner"},
                                         {"name": "Nandini Rathod", "role": "workspace:member"}],
                   "verified_by": "GraphQL project.team / workspace.team queries with the local account (2026-11-26)",
                   "confirmed_by_collaborators_themselves": False},
        "connector": CONNECTOR, "retrieval": {"sdk": "specklepy 2026.9.3 [bundle]", "method": "operations.receive3 with explicit version ids",
                                               "authentication": "local connector account (get_default_account); no token stored or reported"},
        "versions": versions,
        "credentials_included": False,
    }


def crosswalk(d):
    rows = []
    for pid in sorted(d["V1"]["elements"]):
        r = {"pmi_element_id": pid}
        for label, x in d.items():
            e, a = x["elements"][pid], x["authored"][pid]
            r.update({f"{label}_rhino_object_guid": a["rhino_object_id"], f"{label}_speckle_application_id": e["application_id"],
                      f"{label}_speckle_reference": e["speckle_reference"], f"{label}_object_name": e["name"],
                      f"{label}_embedded_3dm_object_id": norm.solid(e)["embedded_object_id"]})
        r["rhino_guid_stable"] = r["V1_rhino_object_guid"] == r["V2_rhino_object_guid"]
        r["application_id_stable"] = r["V1_speckle_application_id"] == r["V2_speckle_application_id"]
        r["application_id_equals_rhino_guid"] = all(r[f"{l}_speckle_application_id"] == r[f"{l}_rhino_object_guid"] for l in d)
        r["pmi_id_stable"] = all(x["elements"][pid]["custom_properties"]["PMI_ID"] == pid for x in d.values())
        r["embedded_3dm_object_id_stable"] = r["V1_embedded_3dm_object_id"] == r["V2_embedded_3dm_object_id"]
        r["speckle_reference_stable"] = r["V1_speckle_reference"] == r["V2_speckle_reference"]
        r["ifc_global_id"] = "NOT_AVAILABLE (direct Speckle route; not fabricated)"
        rows.append(r)
    return rows


def prop_rows(d):
    rows = []

    def add(label, pid, field, authored, speckle, cls, note=""):
        rows.append({"version": label, "pmi_element_id": pid, "field": field, "authoring_value": authored,
                     "speckle_value": speckle, "classification": cls, "note": note})
    for label, x in d.items():
        for pid in sorted(x["elements"]):
            e, a, n = x["elements"][pid], x["authored"][pid], x["norm"][pid]
            s, m = norm.solid(e), norm.display(e)
            same_box = [round(v, 9) for v in s["bbox_min"]] == [round(v, 9) for v in a["bbox_min"]] and \
                       [round(v, 9) for v in s["bbox_max"]] == [round(v, 9) for v in a["bbox_max"]]
            add(label, pid, "source_application_id", a["rhino_object_id"], e["application_id"],
                "PRESERVED" if a["rhino_object_id"] == e["application_id"] else "TRANSFORMED", "Rhino object GUID carried as bundle application_id")
            add(label, pid, "speckle_object_reference", "", e["speckle_reference"], "DERIVED",
                "Bundle has no content-hash object id; reference = <version_id>:<application_id> built by PMI")
            add(label, pid, "object_name", a["name"], e["name"], "PRESERVED" if a["name"] == e["name"] else "TRANSFORMED", "Rhino object name")
            add(label, pid, "pmi_element_id", a["user_text"]["PMI_ID"], e["custom_properties"].get("PMI_ID"), "CUSTOM_METADATA",
                "Rhino user text added by PMI authoring script; carried by the connector as a property")
            add(label, pid, "ifc_global_id", "", "", "NOT_APPLICABLE", "No IFC in the Rhino source; not fabricated")
            add(label, pid, "structural_classification", a["user_text"]["PMI_CLASS"], e["custom_properties"].get("PMI_CLASS"), "CUSTOM_METADATA",
                f"No native structural class: speckle_type {e['speckle_type']}")
            add(label, pid, "geometry_type", a["geometry_type"], f"{e['speckle_type']} (SOLID role: {s['geometry_type']})", "PRESERVED",
                "Brep embedded as .3dm in the SOLID geometry record")
            add(label, pid, "boundary_representation", f"solid={a['is_solid']}, faces={a['faces']}",
                f"solid={s['is_solid']}, faces={s['faces']}, embedded id {s['embedded_object_id']}", "PRESERVED",
                "Brep intact; the object id inside the embedded .3dm is regenerated and is not an identity carrier")
            add(label, pid, "display_mesh", "", f"triangles={m['triangles']}, closed={m['closed_and_consistently_oriented']}, euler={m['euler_characteristic']}",
                "DERIVED", "Render mesh generated by the connector; closure verified by PMI")
            add(label, pid, "coordinates_bbox", json.dumps([a["bbox_min"], a["bbox_max"]]), json.dumps([s["bbox_min"], s["bbox_max"]]),
                "PRESERVED" if same_box else "TRANSFORMED", "World coordinates")
            add(label, pid, "transformation", "none (world-space Brep)", json.dumps([g["transform"] for g in e["geometries"]]),
                "PRESERVED", "No instance/placement transform on either geometry record")
            add(label, pid, "units", x["authored_doc"]["units"], x["inv"]["units"], "PRESERVED", "Meters -> 'm' (value-equivalent encoding)")
            dims = [round(b - c, 6) for c, b in zip(s["bbox_min"], s["bbox_max"])]
            add(label, pid, "dimensions_m", json.dumps([round(b - c, 6) for c, b in zip(a["bbox_min"], a["bbox_max"])]), json.dumps(dims),
                "PRESERVED" if same_box else "TRANSFORMED", "From solid bounding box (axis-aligned boxes)")
            add(label, pid, "section_label", a["user_text"]["PMI_SECTION"], e["custom_properties"].get("PMI_SECTION"), "CUSTOM_METADATA", "")
            add(label, pid, "material_designation", a["user_text"]["PMI_MATERIAL"], e["custom_properties"].get("PMI_MATERIAL"), "CUSTOM_METADATA", "")
            add(label, pid, "render_material", a["material"], n["material"]["render_material"] or "", "TRANSFORMED",
                f"Moved from object to display-geometry material; element material field = {e['object_material']}")
            add(label, pid, "object_hierarchy", a["layer"], " / ".join(e["collection_path"]), "PRESERVED", "Rhino layer path -> Speckle collection path")
            add(label, pid, "storey_native_level", "", e["level"] or "", "MISSING", "Bundle 'levels' is empty: Rhino has no level concept")
            add(label, pid, "storey_assignment", a["user_text"]["PMI_STOREY"], e["custom_properties"].get("PMI_STOREY"), "CUSTOM_METADATA",
                "Also implied by the collection path (layer name), not a semantic level")
            add(label, pid, "authored_quantities", "", "", "NOT_APPLICABLE", "Rhino has no authored quantity takeoff; reference register is external to the model")
            add(label, pid, "gross_volume_connector", a["volume_m3"], e["connector_properties"]["volume"], "DERIVED", "Computed by the connector from the Brep")
            add(label, pid, "area_connector", "", e["connector_properties"]["area"], "DERIVED", "Computed by the connector from the Brep")
            add(label, pid, "display_mesh_volume", "", m["signed_volume_m3"], "DERIVED", "Divergence theorem on the closed display mesh (PMI)")
            add(label, pid, "net_volume", "", n["quantities"]["net_volume_m3"], "DERIVED", "PMI allocation SLAB > COLUMN > BEAM, HYPOTHETICAL")
            for k in ("PMI_MODEL", "PMI_STATUS", "PMI_AUTHORED_VERSION"):
                add(label, pid, k.lower(), a["user_text"].get(k), e["custom_properties"].get(k), "CUSTOM_METADATA", "")
            add(label, pid, "viewer_selection_properties", "", "", "UNVERIFIED", "Requires an interactive browser session (see handover)")
    return rows


def comparison(d):
    rows = []
    v1, v2 = d["V1"], d["V2"]
    by1 = {e["application_id"]: e for e in v1["inv"]["elements"]}
    by2 = {e["application_id"]: e for e in v2["inv"]["elements"]}
    for app in sorted(set(by1) | set(by2), key=lambda a: (by1.get(a) or by2.get(a))["name"]):
        e1, e2 = by1.get(app), by2.get(app)
        if not e1 or not e2:
            rows.append({"application_id": app, "pmi_element_id": (e1 or e2)["custom_properties"]["PMI_ID"],
                         "status": "ADDED" if e2 else "REMOVED"})
            continue
        pid1, pid2 = e1["custom_properties"]["PMI_ID"], e2["custom_properties"]["PMI_ID"]
        geo = norm.geometry_fingerprint(e1) != norm.geometry_fingerprint(e2)
        meta = sorted(k for k in set(e1["custom_properties"]) | set(e2["custom_properties"])
                      if e1["custom_properties"].get(k) != e2["custom_properties"].get(k))
        other = [k for k in ("collection_path", "name") if e1[k] != e2[k]]
        s1, s2 = norm.solid(e1), norm.solid(e2)
        n1, n2 = v1["norm"][pid1]["quantities"]["net_volume_m3"], v2["norm"][pid2]["quantities"]["net_volume_m3"]
        status = "UNRESOLVED" if pid1 != pid2 else ("MODIFIED" if geo or meta or other else "UNCHANGED")
        rows.append({
            "application_id": app, "pmi_element_id": pid1 if pid1 == pid2 else f"{pid1}->{pid2}", "status": status,
            "geometry_change": geo,
            "v1_bbox": json.dumps([s1["bbox_min"], s1["bbox_max"]]), "v2_bbox": json.dumps([s2["bbox_min"], s2["bbox_max"]]),
            "v1_gross_m3": round(e1["connector_properties"]["volume"], 9), "v2_gross_m3": round(e2["connector_properties"]["volume"], 9),
            "metadata_change": bool(meta or other), "metadata_fields_changed": "|".join(meta + other),
            "metadata_detail": "; ".join(f"{k}: {e1['custom_properties'].get(k)} -> {e2['custom_properties'].get(k)}" for k in meta),
            "serialization_change_embedded_3dm": s1["sha256"] != s2["sha256"],
            "serialization_change_without_geometry_change": (s1["sha256"] != s2["sha256"]) and not geo,
            "v1_net_m3": round(n1, 9), "v2_net_m3": round(n2, 9), "net_volume_change_m3": round(n2 - n1, 9),
            "pmi_revision_status": v2["norm"][pid2]["revision_status"],
        })
    return rows


def quantities(d):
    ref = list(csv.DictReader((HERE / "reference" / "S1_Reference_Quantity_Register.csv").open(encoding="utf-8")))
    rows = []
    for label, x in d.items():
        r = {q["pmi_id"]: q for q in ref if q["version"] == label}
        tot = {"ref_g": 0.0, "con": 0.0, "mesh": 0.0, "auth": 0.0, "net": 0.0}
        for pid in sorted(x["elements"]):
            e, a, n = x["elements"][pid], x["authored"][pid], x["norm"][pid]
            g, net = float(r[pid]["gross_volume_m3"]), float(r[pid]["net_volume_m3"])
            con, mesh, rn = e["connector_properties"]["volume"], norm.display(e)["signed_volume_m3"], n["quantities"]["net_volume_m3"]
            tot["ref_g"] += g; tot["con"] += con; tot["mesh"] += mesh; tot["auth"] += a["volume_m3"]; tot["net"] += rn
            rows.append({"version": label, "pmi_element_id": pid, "reference_gross_m3": g, "rhino_authored_gross_m3": round(a["volume_m3"], 9),
                         "speckle_connector_gross_m3": round(con, 9), "speckle_display_mesh_m3": mesh,
                         "mesh_closed": norm.display(e)["closed_and_consistently_oriented"],
                         "reference_net_m3": net, "speckle_derived_net_m3": round(rn, 9),
                         "nandini_gross_m3": "", "nandini_net_m3": "",
                         "max_abs_diff_exact_m3": round(max(abs(con - g), abs(a["volume_m3"] - g), abs(rn - net)), 12),
                         "max_abs_diff_mesh_m3": round(abs(mesh - g), 9),
                         "status": "RECONCILED" if max(abs(con - g), abs(a["volume_m3"] - g), abs(rn - net)) < 1e-9 and abs(mesh - g) < 2e-6 else "DIFFERENCE",
                         "net_convention": "HYPOTHETICAL SLAB > COLUMN > BEAM"})
        tg, tn = float(r["TOTAL"]["gross_volume_m3"]), float(r["TOTAL"]["net_volume_m3"])
        nd = NANDINI[label]
        diffs = [abs(tot["con"] - tg), abs(tot["auth"] - tg), abs(tot["net"] - tn), abs(nd["gross"] - tg), abs(nd["net"] - tn)]
        rows.append({"version": label, "pmi_element_id": "TOTAL", "reference_gross_m3": tg, "rhino_authored_gross_m3": round(tot["auth"], 9),
                     "speckle_connector_gross_m3": round(tot["con"], 9), "speckle_display_mesh_m3": round(tot["mesh"], 9), "mesh_closed": "",
                     "reference_net_m3": tn, "speckle_derived_net_m3": round(tot["net"], 9),
                     "nandini_gross_m3": nd["gross"], "nandini_net_m3": nd["net"],
                     "max_abs_diff_exact_m3": round(max(diffs), 12), "max_abs_diff_mesh_m3": round(abs(tot["mesh"] - tg), 9),
                     "status": "RECONCILED" if max(diffs) < 1e-6 and abs(tot["mesh"] - tg) < 2e-5 else "DIFFERENCE",
                     "net_convention": "HYPOTHETICAL SLAB > COLUMN > BEAM; Nandini values from independent USDZ check (totals only)"})
    return rows


def overlap_check(d):
    """Task 5: verify the stated convention against the definition and the retrieved solids."""
    definition = json.loads((HERE / "model" / "PMI-Speckle-Structural-Test-01_definition.json").read_text(encoding="utf-8"))
    out = {}
    for label, x in d.items():
        els = x["elements"]
        cz = {p: (round(norm.solid(els[p])["bbox_min"][2], 9), round(norm.solid(els[p])["bbox_max"][2], 9)) for p in els if p.startswith("C")}
        bz = {p: (round(norm.solid(els[p])["bbox_min"][2], 9), round(norm.solid(els[p])["bbox_max"][2], 9)) for p in els if p.startswith("B")}
        sz = (round(norm.solid(els["S01"])["bbox_min"][2], 9), round(norm.solid(els["S01"])["bbox_max"][2], 9))
        boxes = {p: norm.box_element(els[p]) for p in els}
        ints = list(csv.DictReader((HERE / "reference" / "S1_Reference_Intersections.csv").open(encoding="utf-8")))
        out[label] = {
            "columns_z_0_to_3_5": all(v == (0.0, 3.5) for v in cz.values()), "columns_z": cz,
            "beams_z_3_0_to_3_5": all(v == (3.0, 3.5) for v in bz.values()), "beams_z": bz,
            "slab_z_3_3_to_3_5": sz == (3.3, 3.5), "slab_z": sz,
            "all_solids_axis_aligned_boxes": all(norm.is_axis_aligned_box(e) for e in els.values()),
            "retrieved_boxes_equal_definition": all(
                [round(v, 9) for v in boxes[e["pmi_id"]]["box_min"]] == e["box_min"] and [round(v, 9) for v in boxes[e["pmi_id"]]["box_max"]] == e["box_max"]
                for e in definition["versions"][label]),
            "pairwise_intersections_reference": sum(1 for i in ints if i["version"] == label),
            "allocation_priority": "SLAB > COLUMN > BEAM (stated in the definition 'conventions.net_volume' and implemented in s1_reference_model.PRIORITY)",
            "status": "HYPOTHETICAL_CONVENTION_NOT_ENGINEERING_APPROVED",
        }
    return out


def engineering_config(d, overlaps):
    definition = json.loads((HERE / "model" / "PMI-Speckle-Structural-Test-01_definition.json").read_text(encoding="utf-8"))
    return {
        "status": "HYPOTHETICAL", "approval_status": "NOT_APPROVED", "approved_by": None,
        "statement": "Hypothetical research inputs for interoperability testing. Not a structural design and not engineering-approved.",
        "coordinate_system": definition["coordinate_system"],
        "geometry": {"bay_m": [6.0, 6.0], "storey_height_m": 3.5,
                     "columns": {"ids": ["C01", "C02", "C03", "C04"], "V1_section_mm": "400x400", "V2_section_mm": "500x500", "z_m": [0.0, 3.5]},
                     "beams": {"ids": ["B01", "B02", "B03", "B04"], "section_mm": "300x500", "z_m": [3.0, 3.5], "solid_length_m": 6.0,
                               "extent": "column centre to column centre"},
                     "slab": {"id": "S01", "thickness_mm": 200, "z_m": [3.3, 3.5], "plan_extent_m": [[-0.2, -0.2], [6.2, 6.2]]}},
        "material": {"designation": "C30/37", "status": "HYPOTHETICAL (name only; no engineering specification)"},
        "quantity_conventions": definition["conventions"],
        "overlap_verification": overlaps,
        "missing_engineering_inputs": norm.MISSING_ENGINEERING_INPUTS,
        "proposed_work_packages": d["V2"]["normalized"]["proposed_work_packages"],
    }


def main():
    OUT.mkdir(exist_ok=True)
    d = load()
    m = manifest(d)
    (OUT / "S1_Live_Speckle_Model_Manifest.json").write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    write_csv("S1_Element_Identity_Crosswalk.csv", crosswalk(d))
    write_csv("S1_Element_Property_Mapping.csv", prop_rows(d))
    cmp_rows = comparison(d)
    write_csv("S1_V1_V2_Comparison.csv", cmp_rows)
    q = quantities(d)
    write_csv("S1_Quantity_Reconciliation.csv", q)
    ov = overlap_check(d)
    (OUT / "S1_Engineering_Configuration.json").write_text(json.dumps(engineering_config(d, ov), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cmp": [(r["pmi_element_id"], r["status"], r.get("geometry_change"), r.get("metadata_fields_changed"),
                               r.get("serialization_change_without_geometry_change"), r.get("net_volume_change_m3")) for r in cmp_rows],
                      "totals": [(r["version"], r["speckle_connector_gross_m3"], r["speckle_derived_net_m3"], r["max_abs_diff_exact_m3"], r["max_abs_diff_mesh_m3"], r["status"]) for r in q if r["pmi_element_id"] == "TOTAL"],
                      "element_status": sorted({r["status"] for r in q}),
                      "overlap": {k: {kk: vv for kk, vv in v.items() if isinstance(vv, bool)} for k, v in ov.items()}}, indent=1))


if __name__ == "__main__":
    main()
