"""S1 - isolated Speckle-to-PMI normalization (direct Speckle route, no IFC).

Pure functions over the inventories written by s1_retrieve.py. No network access, no scheduler import.

Rules
  * Persistent PMI identity = custom PMI_ID (Rhino user text) cross-checked against the Speckle application_id
    (= Rhino object GUID). Version-specific reference = "<version_id>:<application_id>".
  * IFC GlobalId is NOT available on this route and is never fabricated (ifc_global_id = null).
  * Gross volume: connector-derived Brep volume, cross-checked by the closed display mesh.
  * Net volume: DERIVED by PMI from the retrieved solids with the HYPOTHETICAL allocation SLAB > COLUMN > BEAM.
  * Work packages: PROPOSED (trade=structure, storey, zone Z01, class) - same rule family as A3, not approved.
  * Output is NOT authorised for scheduling execution.
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
from s1_reference_model import allocate  # noqa: E402  (exact box-union allocation, shared with the reference)

NOT_AUTHORIZED = "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION"
STOREY_CODE = {"Level 00": "L00", "Level 01": "L01"}
CLASS_CODE = {"COLUMN": "COL", "BEAM": "BEAM", "SLAB": "SLAB"}
MISSING_ENGINEERING_INPUTS = [
    "construction method (UI06)", "concrete class confirmation beyond name-only C30/37 (UI08)",
    "reinforcement mass (UI09)", "formwork system and contact area (UI10)", "finish requirement (UI11)",
    "curing criterion (UI12)", "striking criterion (UI13)", "crew composition and productivity (UI14)",
    "project calendar (UI15)", "work zones (UI16)", "inspection holds (UI17)",
    "inter-element dependencies and lags", "acceptance of the net-volume allocation convention",
]


def load_inventory(version_id, root=HERE):
    d = root / "retrieved" / version_id
    return (json.loads((d / "version_metadata.json").read_text(encoding="utf-8")),
            json.loads((d / "inventory.json").read_text(encoding="utf-8")))


def solid(e):
    return next(g["solid"] for g in e["geometries"] if g["role"] == "SOLID")


def display(e):
    return next(g["mesh"] for g in e["geometries"] if g["role"] == "DISPLAY")


def box_element(e):
    s = solid(e)
    return {"pmi_id": e["custom_properties"]["PMI_ID"], "structural_class": e["custom_properties"]["PMI_CLASS"],
            "box_min": [round(v, 9) for v in s["bbox_min"]], "box_max": [round(v, 9) for v in s["bbox_max"]]}


def is_axis_aligned_box(e, tol=1e-9):
    """A 6-face closed Brep whose volume equals its bounding-box volume is the box itself."""
    s = solid(e)
    if not (s.get("is_solid") and s.get("faces") == 6):
        return False
    dims = [b - a for a, b in zip(s["bbox_min"], s["bbox_max"])]
    return abs(dims[0] * dims[1] * dims[2] - e["connector_properties"]["volume"]) <= tol


def geometry_fingerprint(e):
    s, m = solid(e), display(e)
    key = json.dumps({"bbox": [[round(v, 6) for v in s["bbox_min"]], [round(v, 6) for v in s["bbox_max"]]],
                      "volume": round(e["connector_properties"]["volume"], 6), "faces": s["faces"],
                      "mesh_bbox": [[round(v, 6) for v in m["bbox_min"]], [round(v, 6) for v in m["bbox_max"]]]},
                     sort_keys=True)
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def fingerprint(ids):
    return hashlib.sha256("\n".join(sorted(ids)).encode()).hexdigest()[:16]


def proposed_package(e):
    p = e["custom_properties"]
    return f"S1-WP-{STOREY_CODE.get(p['PMI_STOREY'], 'UNK')}-{CLASS_CODE[p['PMI_CLASS']]}-Z01"


def normalize(version_id, baseline_version_id=None, root=HERE):
    meta, inv = load_inventory(version_id, root)
    boxes = [box_element(e) for e in inv["elements"]]
    net, union = allocate(boxes)
    base = None
    if baseline_version_id and baseline_version_id != version_id:
        _, binv = load_inventory(baseline_version_id, root)
        bboxes = [box_element(e) for e in binv["elements"]]
        bnet, _ = allocate(bboxes)
        base = {e["application_id"]: (e, geometry_fingerprint(e), float(bnet[e["custom_properties"]["PMI_ID"]]))
                for e in binv["elements"]}
    records, packages = [], {}
    for e in inv["elements"]:
        p = e["custom_properties"]
        pid = p["PMI_ID"]
        wp = proposed_package(e)
        packages.setdefault(wp, []).append(e)
        if base is None:
            revision = "REFERENCE"
        elif e["application_id"] not in base:
            revision = "ADDED"
        else:
            be, bfp, bnetv = base[e["application_id"]]
            if bfp != geometry_fingerprint(e):
                revision = "DIRECT"
            elif abs(bnetv - float(net[pid])) > 1e-9:
                revision = "INDIRECT"
            else:
                revision = "UNCHANGED"
        records.append({
            "source_platform": "speckle",
            "server_url": meta["server_url"], "project_id": meta["project"]["id"], "model_id": meta["model"]["id"],
            "version_id": version_id, "representation": inv["representation"],
            "pmi_element_id": pid, "pmi_id_matches_object_name": pid == e["name"],
            "source_application": meta["version"]["sourceApplication"],
            "source_application_id": e["application_id"],
            "version_specific_source_ref": e["speckle_reference"],
            "ifc_global_id": None, "ifc_global_id_note": "Not available on the direct Speckle route; not fabricated.",
            "structural_class": p["PMI_CLASS"], "structural_class_provenance": "CUSTOM_METADATA (Rhino user text PMI_CLASS)",
            "storey": p["PMI_STOREY"], "storey_provenance": "CUSTOM_METADATA (PMI_STOREY); layer/collection path " + "/".join(e["collection_path"]),
            "section": p["PMI_SECTION"],
            "geometry": {"solid_encoding": "embedded .3dm Brep", "solid_sha256": solid(e)["sha256"], "is_solid": solid(e)["is_solid"],
                         "bbox_min": solid(e)["bbox_min"], "bbox_max": solid(e)["bbox_max"],
                         "axis_aligned_box": is_axis_aligned_box(e), "display_mesh_closed": display(e)["closed_and_consistently_oriented"],
                         "geometry_fingerprint": geometry_fingerprint(e)},
            "quantities": {"gross_volume_m3": e["connector_properties"]["volume"],
                           "gross_volume_provenance": "DERIVED by Speckle Rhino connector from the Brep",
                           "display_mesh_volume_m3": display(e)["signed_volume_m3"],
                           "net_volume_m3": float(net[pid]),
                           "net_volume_provenance": "DERIVED by PMI from retrieved solids; HYPOTHETICAL allocation SLAB > COLUMN > BEAM; not engineering-approved"},
            "material": {"designation": p["PMI_MATERIAL"], "designation_provenance": "CUSTOM_METADATA (PMI_MATERIAL)",
                         "render_material": next((g["material"] for g in e["geometries"] if g["material"]), None),
                         "render_material_provenance": "TRANSFORMED: Rhino object material carried on the display geometry; element material field empty"},
            "proposed_work_package": wp, "work_package_status": "PROPOSED_NOT_APPROVED",
            "revision_status": revision,
            "missing_engineering_inputs": MISSING_ENGINEERING_INPUTS,
        })
    records.sort(key=lambda r: r["pmi_element_id"])
    pk = [{"proposed_work_package": wp, "pmi_element_ids": sorted(x["custom_properties"]["PMI_ID"] for x in members),
           "membership_fingerprint_application_ids": fingerprint(x["application_id"] for x in members),
           "membership_fingerprint_pmi_ids": fingerprint(x["custom_properties"]["PMI_ID"] for x in members),
           "status": "PROPOSED_NOT_APPROVED"} for wp, members in sorted(packages.items())]
    return {"contract": "pmi-s1-speckle-normalized/0.1", "authorization": NOT_AUTHORIZED,
            "scheduling_execution_authorized": False, "source_platform": "speckle",
            "version_id": version_id, "baseline_version_id": baseline_version_id,
            "units": inv["units"], "net_total_m3": float(union), "elements": records, "proposed_work_packages": pk}


def export_for_scheduler(_payload):
    raise RuntimeError(f"{NOT_AUTHORIZED}: S1 normalized data cannot be passed to the scheduler.")


if __name__ == "__main__":
    out = HERE / "normalized"
    out.mkdir(exist_ok=True)
    v1, v2 = sys.argv[1], sys.argv[2]
    for vid, base in ((v1, None), (v2, v1)):
        data = normalize(vid, base)
        (out / f"S1_PMI_Normalized_{vid}.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(vid, data["net_total_m3"], [(r["pmi_element_id"], r["revision_status"]) for r in data["elements"]])
