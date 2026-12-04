"""Reconcile pinned S4 engineering evidence and export two untimed contracts."""

import argparse
import csv
from hashlib import sha256
import json
from math import fsum, isclose
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

from pmi_core.construction.addendum_merge import merge_responses
from pmi_core.construction.engineering_addendum import apply_addendum
from pmi_core.construction.formed_area import element_basis, reconcile
from dependency import compile_preview, require

NANDINI = "outputs/nandini_rev2_intake_20261201"
AHMED = "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2"
WORKBOOK = "research/teammateB_handover/speckle_structural_test_01"
PINS = {
    "source_registration": ("docs/contracts/s4_source_registration.json",
                            "f89c3d4dfc9e3b7426110fa444b3c1d4a8fdda530bccc4c00adbaff08d0b333f"),
    "v5_intake": ("outputs/pmi_s4_v5_phase2/intake_report.json",
                  "20f74a9d766261223bd350d1ca8b36d49b532913d3280ad6f1de2b46c1826d96"),
    "workbook_v5": (f"{WORKBOOK}/workbooks/v5/PMI_S4_Hypothetical_Engineering_Config_v5.xlsx",
                    "26d4bf437c0c42808f9977d0b957a51a612dd37efc2e343fc4dadc51daea18e6"),
    "decision_log_v7": (f"{WORKBOOK}/workbooks/v5/Teammate_B_Decision_Log_v7.xlsx",
                        "74a8f31d8ad54955f3d08e9a14e7bb2594d0f2b749adf1b3e5f895b1e2ec7979"),
    "draft2": (f"{WORKBOOK}/addenda/20261201_supplement01_r1/s4_v5_engineering_addendum_response_DRAFT2.json",
               "7d1aeccaa9244cf1d5b9d1d517377c4079f584ddf7d9e9571c5cb17a92939a65"),
    "r1_rev2": (f"{NANDINI}/received/s4_engineering_addendum_supplement01_R1_priority_response_rev2.json",
                "41b81cc272d655fdc90f6e56a9fed7be8390b40101f0387bf98d79c00ce0bc99"),
    "r2": ("outputs/nandini_s4_addendum_support/s4_engineering_addendum_supplement01_R2_remaining_response.json",
           "b92292892459cfee153e1dab26abc67d1802566ce227207c29ee8f967e9a6a0d"),
    "merged_receipt": (f"{NANDINI}/results/merged_response_DRYRUN_NOT_A_DECLARATION.json",
                       "11152513904df185b7391345e2496963c41678050bb64a9a879825c507767a82"),
    "merge_ledger": (f"{NANDINI}/results/merge_ledger.json",
                     "4d699d9a5ebc55053d681b006bad35eec8b5eac275ce027d0e64bd5578369233"),
    "prior_graph": ("outputs/dec03_codex_recovery_20261201/followup_v2/support_edge_inventory.json",
                   "68647bb83872157f5914531bdef66ed8a5d0596fc7d5b4ac6374f58e03f0686b"),
    "identity_crosswalk": (f"{AHMED}/reports/S4_Identity_Crosswalk.csv",
                          "3e4fc3b96d173a5fc637894f9f7dc84fe0fb744d9be7355a3ff2e21486a8f56c"),
    "face_register": (f"{AHMED}/nandini/S4_Face_Register.csv",
                      "4fecf1774a155c44d65375e9419bd57bb7ba2eb2d7f688d1402eeb361e7153d1"),
    "contact_register": (f"{AHMED}/nandini/S4_Contact_Surface_Register.csv",
                         "b9382b7b1bd347a6fc3786579e9d55a5a582edeb7f852391573dede7263a1d1f"),
    "unresolved_input_register": (f"{NANDINI}/received/S4_unresolved_inputs_register_2026-12-01.csv",
                                  "535a52e020db1f25700249f499036cedbf9d0a8f4a0f132024b9cab444df0c74"),
    "formed_area_recheck": (f"{NANDINI}/results/formed_area_recheck.json",
                           "980b41e83f7e99fa953d97e12a8a97435136f810912e671513bc29a3a105c998"),
    "workforce_review": (f"{NANDINI}/results/rev2_intake_report.json",
                         "393c026200e7965ee4963d58b271d05df7f079551bc9128b2b4897b599965ae6"),
}
SCOPED = {
    "project_id": "s4", "scope": "hypothetical_fixture_only", "purpose": "option_a_compatibility_testing",
    "real_project_eligible": False, "execution_authorized": False, "approval_state": "ALL_PENDING",
    "d13_active": True, "qualification_status": "blocked",
}


def pinned(relative, expected):
    data = (ROOT / relative).read_bytes()
    require(sha256(data).hexdigest() == expected, f"Source fingerprint mismatch: {relative}")
    return data


def materialize_inputs():
    raw = {name: pinned(path, digest) for name, (path, digest) in PINS.items()}
    records = {name: json.loads(data) for name, data in raw.items() if PINS[name][0].endswith(".json")}
    for name in ("identity_crosswalk", "unresolved_input_register"):
        records[name] = list(csv.DictReader(raw[name].decode("utf-8-sig").splitlines()))
    for revision, info in records["source_registration"]["sources"].items():
        pinned(info["path"], info["sha256"])
        pinned(f"{AHMED}/ifc/S4_{revision}_computational_IFC4.ifc", info["sha256"])
    ledger = records["merge_ledger"]
    merged, witnessed = merge_responses([(label, records[key]) for label, key in
                                          (("DRAFT2", "draft2"), ("R1", "r1_rev2"), ("R2", "r2"))],
                                         {"R1": ledger["supersessions"]})
    require(merged == records["merged_receipt"] and witnessed == ledger,
            "Current source merge differs from the verified receipt.")
    records["configured"] = apply_addendum(records["v5_intake"], merged)
    return records


def evidence_value(value, unit, classification, source_ref):
    return {"value": value, "unit": unit, "classification": classification,
            "source_ref": source_ref, "approval_state": "PENDING"}


def reconcile_number(value, expected, label):
    require(isclose(value, expected, rel_tol=0, abs_tol=1e-8), f"Quantity sources disagree: {label}")


def comparable_input_changes(before, after):
    choices = ("construction_method", "specification_id", "package_sequence", "requires_props")
    impact = [name for name in choices if before[name] != after[name]]
    for name in ("net_concrete", "formed_area", "reinforcement"):
        if not isclose(before["quantities"][name]["value"], after["quantities"][name]["value"],
                       rel_tol=0, abs_tol=1e-8):
            impact.append(name)
    if len(before["contact_interfaces"]) != len(after["contact_interfaces"]):
        impact.append("contact_interface_count")
    if len(before["dependency_declarations"]) != len(after["dependency_declarations"]):
        impact.append("declared_dependency_count")
    return impact


def version_evidence(revision, info, configured, graph, observed, records):
    bound_sha = info["sha256"]
    labels = [row for row in records["identity_crosswalk"] if row["version_label"] == revision]
    crosswalk = {row["ifc_global_id_computational"]: row for row in labels}
    config = configured["configuration"]
    section = config["versions"][revision]
    intake = configured["intake"]
    qualification = configured["package_qualification"]
    packages = {row["element_global_id"]: row for row in qualification["packages"]}
    require(len(labels) == len(crosswalk) == len(packages) == len(section["elements"])
            and crosswalk.keys() == packages.keys() == section["elements"].keys(), "Evidence identity mismatch.")
    require(all(row["computational_ifc_sha256"] == bound_sha for row in labels)
            and qualification["source_sha256"] == bound_sha, "Evidence source mismatch.")
    formed = element_basis(configured, revision)
    expected = records["v5_intake"]["quantities"][revision]
    formed_totals = reconcile(formed, expected)
    elements = []
    for gid, element in sorted(section["elements"].items()):
        identity = crosswalk[gid]
        package = packages[gid]
        concrete = intake["concrete_by_global_id"][gid]
        reinforcement = element["reinforcement"]["total_kg"]
        binding = [row for row in observed["registered_joint_bindings"]
                   if any(side["global_id"] == gid for side in row["elements"])]
        require(concrete["unit"] == "m3" and reinforcement["label"] == "SYNTHETIC_FIXTURE",
                "Unexpected quantity interpretation.")
        reconcile_number(package["geometry_volume_m3"], concrete["value"], gid)
        hold_path = f"versions.{revision}.holds.{identity['pmi_element_id']}-"
        input_needs = [
            row for row in configured["assessment"]["missing_input_register"]
            if row["path"].startswith(hold_path) or gid in row["path"].split(".")
            or (element.get("specification_id") and row["path"].startswith("concrete_specification."))
        ]
        links = [row["id"] for row in graph["cross_element_dependencies"]
                 if any(row[key].split(":")[0] == gid for key in ("predecessor", "successor"))]
        elements.append({
            "project_id": "s4", "revision": revision, "source_sha256": bound_sha,
            "global_id": gid, "pmi_element_id": identity["pmi_element_id"],
            "pmi_application_id": identity["speckle_application_id"],
            "ifc_class": identity["ifc_entity_class"], "family": element["family"],
            "material_designation": evidence_value(element["material_name"], None, "authored",
                                                   "Registered IFC occurrence material and v5 register"),
            "storey_global_id": element["storey_global_id"], "storey_name": identity["ifc_storey"],
            "representation": identity["computational_representation"], "geometry_basis": "overlap_resolved_computational_ifc",
            "quantities": {
                "net_concrete": evidence_value(concrete["value"], "m3", "calculated", concrete["evidence_ref"]),
                "formed_area": evidence_value(formed[gid]["formed_m2"], "m2", "hypothetical", formed[gid]["evidence"]),
                "reinforcement": evidence_value(reinforcement["value"], "kg", "synthetic",
                                                reinforcement["provenance"]["evidence_ref"]),
            },
            "formed_area_components": formed[gid],
            "reinforcement_boq_items": element["reinforcement"]["items"],
            "geometry_quantity": evidence_value(package["geometry_volume_m3"], "m3", "calculated",
                                                "stored untimed package mesh-volume receipt"),
            "construction_method": element["construction_method"],
            "specification_id": element.get("specification_id"),
            "package_sequence": element["package_sequence"],
            "activity_package": {"id": package["id"], "status": "untimed_preview",
                                 "activities": [{**row, "duration": None} for row in package["activities"]]},
            "requires_props": element["requires_props"],
            "workforce_assumption_ref": "workforce.crews.HYP-FORM",
            "resource_requirements": {"status": "unresolved", "confirmed_requirements": [],
                                      "stop_end_owner_pool": formed[gid]["stop_end_owner_pool"]},
            "dependency_declarations": links,
            "contact_interfaces": [row["interface_id"] for row in binding],
            "missing_inputs": input_needs,
            "identity_source_ref": "identity_crosswalk",
            "qualification_status": "blocked",
        })
    volume = fsum(row["quantities"]["net_concrete"]["value"] for row in elements)
    reinforcement = fsum(row["quantities"]["reinforcement"]["value"] for row in elements)
    reconcile_number(volume, expected["concrete_m3"], "V5 concrete total")
    reconcile_number(reinforcement, expected["reinforcement_kg"], "V5 reinforcement total")
    recalc = records["formed_area_recheck"]
    independent = recalc["intake_v4_evidence"]
    reconcile_number(volume, independent["net_concrete_m3"][revision], "registered IFC net total")
    reconcile_number(reinforcement, independent["rebar_total_kg"][revision], "independent synthetic BOQ total")
    require(all(recalc["agree_within_1e-6"][revision].values()), "Independent face register did not reconcile.")
    reconcile_number(formed_totals["formed_m2"], recalc["recomputed_from_face_register"][revision]["declared total"],
                     "independent face register total")
    return {
        "revision": revision, "source_path": info["path"], "source_sha256": bound_sha,
        "qualification_status": "blocked", "service_readiness": "available_read_only",
        "elements": sorted(elements, key=lambda row: row["pmi_element_id"]),
        "contact_interfaces": observed["registered_joint_bindings"],
        "totals": {
            "net_concrete_m3": round(volume, 9),
            "hypothetical_formed_area_m2": formed_totals["formed_m2"],
            "synthetic_reinforcement_kg": round(reinforcement, 9),
            "formed_area_components_m2": formed_totals,
        },
        "workforce": intake["accepted_addendum_inputs"]["workforce"],
        "workforce_arithmetic": records["workforce_review"]["step6_workforce"]["independent_fractions"],
        "source_resource_register": section["resources"],
        "concrete_specification": config["concrete_specification"],
        "missing_input_register": configured["assessment"]["missing_input_register"],
        "readiness": {
            "geometry_ready": True, "engineering_quantities_ready_for_preview": True,
            "isolated_dependency_translation_ready": True, "production_dependency_graph_ready": False,
            "workforce_declared_for_hypothetical_crew": True, "workforce_ready": False,
            "resource_capacity_ready": False, "productivity_ready": False, "calendar_ready": False,
            "concrete_specification_ready": False, "inspection_ready": False, "strength_release_ready": False,
            "cost_inputs_ready": False, "schedule_eligible": False, "publication_eligible": False,
        },
    }


def build():
    records = materialize_inputs()
    source_bindings = records["source_registration"]["sources"]
    observations = {item["version"]: item for item in records["prior_graph"]["results"]}
    require(records["prior_graph"]["merged_input_sha256"] == PINS["merged_receipt"][1],
            "Prior graph used a different merged intake.")
    supersessions = {row["address"]: row for row in records["merge_ledger"]["entries"]
                     if row["action"] == "superseded"}
    evidence, graphs = {}, {}
    for revision, binding in sorted(source_bindings.items()):
        candidate = records["configured"]["candidates"][revision]
        section = candidate["configuration"]["versions"][revision]
        graphs[revision] = compile_preview(revision, binding["sha256"], section, candidate["intake"],
                                          observations[revision], supersessions)
        evidence[revision] = version_evidence(revision, binding, candidate, graphs[revision],
                                              observations[revision], records)
    old, new = ({row["pmi_element_id"]: row for row in evidence[revision]["elements"]}
                for revision in ("V1", "V2"))
    require(old.keys() == new.keys(), "Revision register requires explicit additions and removals.")
    by_id = {}
    for label, before in sorted(old.items()):
        after = new[label]
        require(before["global_id"] == after["global_id"] and before["pmi_application_id"] == after["pmi_application_id"],
                f"Stable identity conflict: {label}")
        changed = comparable_input_changes(before, after)
        by_id[label] = {
            "global_id": before["global_id"],
            "changed_value_channels": changed,
            "quantity_deltas": {key: {"unit": value["unit"], "value": round(value["value"] - before["quantities"][key]["value"], 9),
                                      "classification": value["classification"]}
                                for key, value in after["quantities"].items()},
            "contact_interface_count": {"V1": len(before["contact_interfaces"]), "V2": len(after["contact_interfaces"])},
            "declared_dependency_count": {"V1": len(before["dependency_declarations"]), "V2": len(after["dependency_declarations"])},
            "qualification_rechecks": [
                {"net_concrete": "Review concrete quantity and construction method against the qualified model.",
                 "formed_area": "Review temporary works and crew applicability using the declared area basis.",
                 "reinforcement": "Request structural design evidence before any reinforcement procurement.",
                 "contact_interface_count": "Review physical interfaces and preparation/inspection obligations.",
                 "declared_dependency_count": "Review impact of changed typed dependencies on package ordering."}.get(channel, channel)
                for channel in changed
            ],
        }
    common = {**SCOPED, "evidence_version": records["merge_ledger"]["merged_sha256"],
              "source_inputs": {name: {"path": path, "sha256": digest} for name, (path, digest) in PINS.items()}}
    return (
        {**common, "schema_version": "pmi-s4-engineering-evidence-v1", "versions": evidence,
         "revision_impact_register": by_id, "nandini_unresolved_input_register": records["unresolved_input_register"],
         "limitations": ["Uses pinned untimed developer receipts for geometry and existing packages.",
                         "Calculated, authored, sourced and synthetic/hypothetical inputs are not approvals.",
                         "C30/37 designation does not establish a strength-based release criterion."]},
        {**common, "schema_version": "pmi-s4-dependency-preview-v1", "versions": graphs,
         "limitations": ["Untimed dependency translation for review. The live production compiler remains unchanged.",
                         "Joint preview ordering expresses obligations only. Joint executable edges are not emitted."]},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE)
    args = parser.parse_args()
    evidence, graph = build()
    targets = {"evidence.json": evidence, "dependency_preview.json": graph}
    require(all(not (args.output / name).exists() for name in targets), "Output files already exist.")
    for name, data in targets.items():
        with (args.output / name).open("x", encoding="utf-8", newline="\n") as file:
            json.dump(data, file, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False)
            file.write("\n")


if __name__ == "__main__":
    main()
