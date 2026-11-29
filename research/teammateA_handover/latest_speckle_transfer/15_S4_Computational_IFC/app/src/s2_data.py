"""S2 data layer: live retrieval (supported SDK) and the cached demonstration dataset.

Reuses the S1 modules read-only:
  * s1_retrieve  (inventory + mesh/solid audit)    - its output folder is redirected to S2, never to S1
  * s1_speckle_to_pmi.normalize                    - identity, revision status, gross/net quantities

    <venv>/python -I -B src/s2_data.py build-cache     # live receive3 of V1 and V2 -> data/cache (demo snapshot)
"""
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

S2 = Path(__file__).resolve().parent.parent
S1 = S2 / "s1_modules"            # S4: byte-exact copies of the three S1 modules (see S4_APP_PROVENANCE.json)
sys.path.insert(0, str(S1 / "scripts"))
import s1_retrieve            # noqa: E402
import s1_speckle_to_pmi as norm  # noqa: E402

PROJECT, MODEL = "ee5d87be2f", "a23d927f70"
VERSIONS = {"V1": "dc8f18a010", "V2": "42e005c4d4"}
SERVER = "https://app.speckle.systems"
CACHE = S2 / "data" / "cache"
LIVE = S2 / "data" / "live"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch(root, versions=VERSIONS):
    """Live: operations.receive3 for each explicit version id. Writes <root>/retrieved/<vid>/ and geometry."""
    from specklepy.api import operations
    from specklepy.api.credentials import get_default_account
    account = get_default_account()                       # token stays in this process; never written or served
    s1_retrieve.OUT = root / "retrieved"                  # redirect: S1 evidence is never touched
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for label, vid in versions.items():
        s1_retrieve.retrieve(account, PROJECT, MODEL, vid)
        geometry = {}
        with operations.receive3(account, PROJECT, MODEL, vid, mark_received=False) as m:
            for o in m.objects:
                g = next(g for g in o.geometries if str(g.role).endswith("DISPLAY"))
                mesh = g.decode()
                f, i, tris = mesh.faces, 0, []
                while i < len(f):
                    n = f[i] if f[i] >= 3 else f[i] + 3
                    idx = f[i + 1:i + 1 + n]
                    tris += [x for k in range(1, n - 1) for x in (idx[0], idx[k], idx[k + 1])]   # fan
                    i += 1 + n
                geometry[o.application_id] = {"name": o.name, "vertices": [round(v, 6) for v in mesh.vertices],
                                              "triangles": tris, "units": mesh.units}
        (root / "retrieved" / vid / "display_geometry.json").write_text(json.dumps(geometry) + "\n", encoding="utf-8")
    (root / "retrieval.json").write_text(json.dumps({"retrieved_at_utc": retrieved_at, "method": "operations.receive3",
                                                     "server": SERVER, "project": PROJECT, "model": MODEL,
                                                     "versions": versions}, indent=2) + "\n", encoding="utf-8")
    return retrieved_at


def dataset(root):
    """Assemble the demo dataset from a retrieval root (cache or live) with the S1 normalization module."""
    info = json.loads((root / "retrieval.json").read_text(encoding="utf-8"))
    out = {"source": {"server": SERVER, "project_id": PROJECT, "model_id": MODEL, **info}, "versions": {}}
    norm_v1 = norm.normalize(VERSIONS["V1"], None, root=root)
    norm_v2 = norm.normalize(VERSIONS["V2"], VERSIONS["V1"], root=root)
    v1_by = {r["pmi_element_id"]: r for r in norm_v1["elements"]}
    for label, vid, n in (("V1", VERSIONS["V1"], norm_v1), ("V2", VERSIONS["V2"], norm_v2)):
        meta = json.loads((root / "retrieved" / vid / "version_metadata.json").read_text(encoding="utf-8"))
        inv_bytes = (root / "retrieved" / vid / "inventory.json").read_bytes()
        geom = json.loads((root / "retrieved" / vid / "display_geometry.json").read_text(encoding="utf-8"))
        elements = []
        for r in n["elements"]:
            base = v1_by[r["pmi_element_id"]]
            elements.append({
                "pmi_element_id": r["pmi_element_id"], "application_id": r["source_application_id"],
                "rhino_guid": r["source_application_id"], "speckle_reference": r["version_specific_source_ref"],
                "structural_class": r["structural_class"], "storey": r["storey"], "section": r["section"],
                "material": r["material"]["designation"], "render_material": r["material"]["render_material"],
                "gross_m3": round(r["quantities"]["gross_volume_m3"], 6), "net_m3": round(r["quantities"]["net_volume_m3"], 6),
                "mesh_m3": r["quantities"]["display_mesh_volume_m3"],
                "delta_gross_vs_v1_m3": round(r["quantities"]["gross_volume_m3"] - base["quantities"]["gross_volume_m3"], 6),
                "delta_net_vs_v1_m3": round(r["quantities"]["net_volume_m3"] - base["quantities"]["net_volume_m3"], 6),
                "revision_status": r["revision_status"], "proposed_work_package": r["proposed_work_package"],
                "provenance": {
                    "pmi_element_id": "CUSTOM_METADATA (Rhino user text PMI_ID)",
                    "application_id": "PRESERVED (Rhino object GUID = Speckle application_id)",
                    "structural_class": r["structural_class_provenance"], "storey": r["storey_provenance"],
                    "section": "CUSTOM_METADATA (PMI_SECTION)", "material": r["material"]["designation_provenance"],
                    "gross_m3": r["quantities"]["gross_volume_provenance"], "net_m3": r["quantities"]["net_volume_provenance"],
                    "revision_status": "DERIVED by PMI: geometry fingerprint vs V1 (DIRECT), else net-volume change (INDIRECT)",
                    "ifc_global_id": r["ifc_global_id_note"],
                },
                "geometry": geom[r["source_application_id"]],
            })
        out["versions"][label] = {"version_id": vid, "created_at": meta["version"]["createdAt"],
                                  "referenced_object": meta["version"]["referencedObject"], "representation": meta["representation"],
                                  "viewer_url": meta["viewer_url"], "inventory_sha256": sha(inv_bytes),
                                  "gross_total_m3": round(sum(e["gross_m3"] for e in elements), 6),
                                  "net_total_m3": round(n["net_total_m3"], 6), "elements": elements}
    out["engineering"] = {"status": "HYPOTHETICAL", "approval_status": "NOT_APPROVED",
                          "note": "Net-volume allocation SLAB > COLUMN > BEAM is a hypothetical PMI convention. "
                                  "Nandini's engineering configuration: NOT YET RECEIVED."}
    out["scheduling"] = {"status": norm.NOT_AUTHORIZED, "note": "Demonstration data only; never passed to the scheduler."}
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["build-cache"]:
        fetch(CACHE)
        d = dataset(CACHE)
        (CACHE / "demo_dataset.json").write_text(json.dumps(d, indent=1, sort_keys=True) + "\n", encoding="utf-8")
        print({v: (x["gross_total_m3"], x["net_total_m3"], [(e["pmi_element_id"], e["revision_status"]) for e in x["elements"]]) for v, x in d["versions"].items()})
