"""A5 - run the scheduler's Stage 5.2A construction builder on the four A3 IFCs (read-only).

Usage (from an isolated snapshot of the scheduler repository at d05e284):
    <ifc-python> -B scripts/a5_construction_probe.py <snapshot_root> <a3_validation_root> <output_dir>

Invokes `python -m pmi_core.cli build-construction --geometry` exactly as pmi_core/application.py does,
hashes each IFC before and after, and summarises packages, activities, dependencies and quantity status.
"""
import hashlib
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

VERSIONS = {
    "V1": "01_Baseline_V1/PMI_Frame_V1_IFC4.ifc",
    "V2_Columns": "02_Revisions/V2_Columns/PMI_Frame_V2_Columns_IFC4.ifc",
    "V3_Slab": "02_Revisions/V3_Slab/PMI_Frame_V3_Slab_IFC4.ifc",
    "V4_Beams": "02_Revisions/V4_Beams/PMI_Frame_V4_Beams_IFC4.ifc",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main(snapshot, validation, output):
    snapshot, validation, output = Path(snapshot), Path(validation), Path(output)
    summary, ids = {}, {}
    for version, rel in VERSIONS.items():
        ifc = validation / rel
        before = digest(ifc)
        target = output / f"construction_{version}"
        subprocess.run([sys.executable, "-B", "-m", "pmi_core.cli", "build-construction", "--geometry",
                        "--input", ifc, "--project-id", "A5-PROBE", "--output", target], cwd=snapshot, check=True)
        assert digest(ifc) == before, f"IFC changed: {ifc}"
        c = json.loads((target / "construction.json").read_text(encoding="utf-8-sig"))
        b = json.loads((target / "import.json").read_text(encoding="utf-8-sig"))
        package_of = {a["id"]: a["package_id"] for a in c["activities"]}
        gid = {e["id"]: e["global_id"] for e in b["elements"]}
        ids[version] = ({gid[i]: i for i in gid}, {gid[p["element_ids"][0]]: p["id"] for p in c["packages"]})
        summary[version] = {
            "ifc_sha256_before_and_after": before, "import_valid": c["import_valid"], "policy": c["policy"],
            "release_status": c["release_status"], "model_version_id": c["model_version_id"],
            "bim_model_sha256": b["model_version"]["sha256"], "packages": len(c["packages"]),
            "max_elements_per_package": max(len(p["element_ids"]) for p in c["packages"]),
            "activities": len(c["activities"]), "schedulable_activities": sum(a["schedulable"] for a in c["activities"]),
            "dependencies": len(c["dependencies"]),
            "cross_package_dependencies": sum(package_of[e["predecessor_id"]] != package_of[e["successor_id"]] for e in c["dependencies"]),
            "dependency_rules_emitted": sorted({e["rule_id"] for e in c["dependencies"]}),
            "ss_dependencies": sum(e["relation"] == "SS" for e in c["dependencies"]),
            "approval_register_rows": len(c["approval_register"]),
            "distinct_pending_approval_ids_on_activities": len({a for x in c["activities"] for a in x["pending_approval_ids"]}),
            "concrete_quantity_status": dict(Counter(q["status"] for q in c["quantity_requirements"] if q["work_item"].endswith("-CONC"))),
            "blockers": dict(Counter(x for a in c["activities"] for x in a["blockers"])),
            "families": dict(Counter(p["family"] for p in c["packages"])),
            "global_ids": len(set(gid.values())),
        }
    base_elements, base_packages = ids["V1"]
    for version in ("V2_Columns", "V3_Slab", "V4_Beams"):
        elements, packages = ids[version]
        shared = base_packages.keys() & packages.keys()
        summary[version]["id_stability_vs_V1"] = {
            "shared_global_ids": len(shared),
            "same_canonical_element_id": sum(base_elements[g] == elements[g] for g in shared),
            "same_package_id": sum(base_packages[g] == packages[g] for g in shared),
        }
    (output / "A5_construction_probe_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:4])
