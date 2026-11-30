"""Project the pinned Nandini v5 workbook into blocked S4 compatibility candidates."""

import json
import math
from collections import Counter
from dataclasses import asdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from pmi_core.construction import engineering_input as engineering
from pmi_core.construction.joint_preparation import assess_joint_preparation
from pmi_core.construction.s4_v5_quantities import verify_faces, verify_rebar
from pmi_core.construction.workbook_v4 import REGISTRY, _missing, _provenance, _value, _version

WORKBOOK_SHA256 = "26d4bf437c0c42808f9977d0b957a51a612dd37efc2e343fc4dadc51daea18e6"
DECISION_LOG_SHA256 = "74a8f31d8ad54955f3d08e9a14e7bb2594d0f2b749adf1b3e5f895b1e2ec7979"
BEAM_BEARINGS = {"B01": ("C01", "C02"), "B02": ("C02", "C03"),
                 "B03": ("C03", "C04"), "B04": ("C01", "C04")}
AUTHOR = "Nandini, v5 workbook delivery"


def _declared(value, evidence, label="HYPOTHETICAL"):
    return _value(value, evidence, label, author=AUTHOR)


def _finite_pool(pool_id, category, count, evidence):
    return {"pool_id": pool_id, "category": category,
            "capacity": {"state": "FINITE", "count": count, "label": "HYPOTHETICAL",
                         "provenance": _provenance(evidence, author=AUTHOR)}}


def _ifc_quantities(path, expected_sha, workbook, version):
    import ifcopenshell
    from ifcopenshell.util.element import get_psets
    from ifcopenshell.util.unit import calculate_unit_scale

    data = path.read_bytes()
    if sha256(data).hexdigest() != expected_sha:
        raise ValueError(f"Changed IFC bytes: {version}")
    model = ifcopenshell.file.from_string(data.decode("utf-8"))
    scale = calculate_unit_scale(model, "VOLUMEUNIT")
    volumes = {}
    for i, row in enumerate(workbook["Element_Config"].values, 1):
        if row[0] != version:
            continue
        guid = row[3]
        psets = get_psets(model.by_guid(guid), qtos_only=True)
        qto, = (p["NetVolume"] for p in psets.values() if "NetVolume" in p)
        volume = qto * scale
        if not math.isclose(volume, row[9], rel_tol=0, abs_tol=1e-9) or guid in volumes:
            raise ValueError(f"Concrete quantity mismatch: Element_Config!J{i}")
        volumes[guid] = {"value": volume, "unit": "m3",
                         "evidence_ref": f"Registered IFC NetVolume; Element_Config!J{i}"}
    return volumes


def _relationship_inputs(version, gids):
    columns = sorted({column for pair in BEAM_BEARINGS.values() for column in pair})
    supports, dependencies = [], []

    def support(a, b, evidence, basis, predecessor=None):
        supports.append({"relationship_id": f"{version}:{a}:{b}", "supporting_global_id": gids[a],
                         "supported_global_id": gids[b], "support_basis": basis,
                         "provenance": _provenance(evidence, author=AUTHOR, approvals=("AP-DR09",))})
        if predecessor:
            dependency(a, predecessor, b, "FORM", "support", evidence)

    def dependency(a, start, b, finish, role, evidence):
        dependencies.append({"predecessor_global_id": gids[a], "predecessor_event": start,
                             "successor_global_id": gids[b], "successor_event": finish, "relation": "FS",
                             "role": role, "lag_minutes": None, "lag_basis": None,
                             "provenance": _provenance(evidence, author=AUTHOR, approvals=("AP-DR09",))})

    for beam, pair in BEAM_BEARINGS.items():
        for column in pair:
            support(column, beam, "Support_vs_Contact!A2:E2; Release_vs_Strip!A5:E5",
                    "Beam bears on the two explicitly named columns", "RELEASE")
        support(beam, "S01", "Support_vs_Contact!A3:E3; Release_vs_Strip!A6:E6",
                "Slab bears on the beam tops", "RELEASE")
        dependency("S01", "STRIP", beam, "STRIP", "resource_retention", "Release_vs_Strip!A7:E7")
    for column in columns:
        support(column, "S01", "Support_vs_Contact!A4:E4", "Slab bears on column tops")
        if version == "V2":
            dependency(column, "STRIP", "S01", "FORM", "stop_end_removal", "Release_vs_Strip!A8:E8")
            dependencies[-1]["proposed_lag"] = {
                "lag_minutes": 0, "lag_basis": "elapsed", "execution_authorized": False,
                "status": "PENDING_ENGINEERING_CONFIRMATION",
                "provenance": _provenance("PMI proposal after completed stop-end removal; Release_vs_Strip!A8:E8",
                                          author="PMI engineering integration"),
            }
    return supports, dependencies


def _formwork(version, name, areas, references):
    categories = areas[version, name]

    def ref(keys):
        cells = [cell for key in keys for cell in references.get((version, name, key), [])]
        return ", ".join(cells) or "Formwork_Quantities!A10:D12; complete face allocation"

    base_keys = [k for k in categories if k.startswith("FB-")]
    results = {}
    for scenario in ("F-A", "F-B"):
        keys = [k for k in base_keys if scenario == "F-B" or k != "FB-SLAB-EDGE"]
        results[scenario] = {
            "standard_formwork_m2": _declared(round(math.fsum(categories[k] for k in keys), 9), ref(keys)),
            "temporary_stop_end_m2": _declared(round(categories["ADD-STOPEND"], 9), ref(["ADD-STOPEND"])),
        }
    panel = {"value": round(categories["ADD-COL-PANEL"], 9), "unit": "m2",
             "evidence_ref": ref(["ADD-COL-PANEL"])}
    return results, panel


def _source_version(workbook, root, info, version, evidence):
    areas, face_refs, bars = evidence
    path = root / info["path"]
    src = _version(workbook, version, path, info["sha256"], {}, {})
    ids = {row[2]: row[3] for row in workbook["Element_Config"].values if row[0] == version}
    volumes = _ifc_quantities(path, info["sha256"], workbook, version)
    source_ref = "Formwork_Sets!A2:F4"
    src["resources"] = [
        _finite_pool("COLUMN-FORMS", "formwork_sets", 2, source_ref),
        _finite_pool("BEAM-FORMS", "formwork_sets", 4, source_ref),
        _finite_pool("SLAB-FORMS", "formwork_sets", 1, source_ref),
        _finite_pool("HYP-FORM", "crew", 3, "Sequencing_Resources!B10; Release_vs_Strip!C4"),
        _finite_pool("HYP-REBAR", "crew", 2, "Sequencing_Resources!B10"),
        _finite_pool("HYP-CONC", "crew", 3, "Sequencing_Resources!B10"),
        _finite_pool("VIBRATOR", "equipment", 1, "Sequencing_Resources!B11"),
        {"pool_id": "PROPS", "category": "props", "capacity": {
            "state": "SYNTHETIC_SET_PER_ELEMENT", "label": "SYNTHETIC_FIXTURE", "synthetic_option": True,
            "element_sets": {guid: f"{name}-complete-props" for name, guid in ids.items()
                             if name.startswith(("B", "S"))},
            "provenance": _provenance("Authorized hypothetical software abstraction; Formwork_Sets!A8:D10",
                                      author="Chloe"),
        }},
        {"pool_id": "READY-MIX", "category": "concrete_delivery",
         "capacity": {"state": "UNCONSTRAINED", "provenance": _provenance("Sequencing_Resources!B12", author=AUTHOR)}},
    ]
    supports, dependencies = _relationship_inputs(version, ids)
    src["support_relationships"] = supports
    src["stop_end_bundles"] = []
    panels = {}
    for name, guid in ids.items():
        element = src["elements"][guid]
        element["package_sequence"] = _declared(element["package_sequence"]["value"], "Sequencing_Resources!B4")
        if element["family"] == "COL":
            element["support_boundary"] = _declared("ground_assumed_not_modelled", "Support_vs_Contact!C6")
        element["formwork"], panels[guid] = _formwork(version, name, areas, face_refs)
        stop_end = element["formwork"]["F-B"]["temporary_stop_end_m2"]
        if stop_end["value"] > 0:
            src["stop_end_bundles"].append({
                "element_global_id": guid, "owner_pool_id": "COLUMN-FORMS",
                "provenance": _provenance("Formwork_Sets!A2:F2; " + stop_end["provenance"]["evidence_ref"],
                                          author=AUTHOR),
            })
        members = bars[version, name, guid]
        refs = "; ".join(entry["evidence_ref"] for entry in members)
        element["reinforcement"] = {
            "total_kg": _declared(math.fsum(entry["mass_kg"] for entry in members), refs, "SYNTHETIC_FIXTURE"),
            "items": [{"mark": entry["mark"], "mass_kg": entry["mass_kg"]} for entry in members],
            "boq_ref": refs, "synthetic_fixture": True,
        }
        column = element["family"] == "COL"
        element["requires_props"] = _declared(not column, "Formwork_Sets!A8:C10")
        if not column:
            element["support_boundary"] = _declared("supported_by_relationships", "Support_vs_Contact!A2:E4")
        src["holds"].append({"hold_id": f"{name}-cure", "hold_type": "elapsed_time_placeholder",
                             "element_global_id": guid, "after_event": "POUR", "before_event": "CURE",
                             "duration_hours": _declared(24, "Release_vs_Strip!B2", "PLACEHOLDER")})
    for hold in src["holds"]:
        if hold["hold_id"].endswith("-release"):
            name = hold["hold_id"].removesuffix("-release")
            hold["duration_hours"] = _declared(24 if name.startswith("C") else 168,
                                                "Release_vs_Strip!B3", "PLACEHOLDER")
        elif hold["hold_id"].endswith("-inspection"):
            hold["duration_hours"] = _declared(0, "Sequencing_Resources!B9", "PLACEHOLDER")
        elif hold["hold_id"].endswith("-strip"):
            hold["after_event"] = "RELEASE"
            hold["duration_hours"] = _missing("Physical STRIP effort is undeclared; 24/168 h is the RELEASE hold")
    joint_records = [
        {"interface_id": f"{version}:J{i:02}", "element_global_ids": [row["element_a"], row["element_b"]],
         "orientation": "horizontal" if row["plane"].startswith("Z") else "vertical",
         "quantity": {"value": row["area_m2"], "unit": "m2"}, "requirement_source": "engineering_declaration",
         "method": None, "effort": None, "inspection": None, "dependencies": None,
         "provenance": _provenance(f"Joint_Treatment!A2:E7; Contact_Inputs {row['plane']}", author=AUTHOR)}
        for i, row in enumerate(src["contact_evidence"], 1)]
    joint_issues = assess_joint_preparation(joint_records, set(src["elements"]))
    return src, {
        "concrete_by_global_id": volumes, "column_panels_by_global_id": panels,
        "dependency_candidates": dependencies,
        "strip_crew": {"crew_id": "HYP-FORM", "evidence_ref": "Release_vs_Strip!C4"},
        "prop_abstraction": {"beam": 4, "slab": 1, "unit": "complete synthetic set",
                             "status": "SOFTWARE_TEST_ONLY", "physical_capacity": None,
                             "evidence_ref": "Formwork_Sets!A8:D10"},
        "stop_end_installation_and_removal": [
            {"element_global_id": bundle["element_global_id"], "owner_pool_id": bundle["owner_pool_id"],
             "quantity_m2": src["elements"][bundle["element_global_id"]]["formwork"]["F-B"]
                                               ["temporary_stop_end_m2"]["value"],
             "required_events": ["FORM", "STRIP"], "effort": None,
             "provenance": bundle["provenance"]}
            for bundle in src["stop_end_bundles"]],
        "non_demand_equipment": {"crane": 0, "pump": 0, "evidence_ref": "Sequencing_Resources!B11"},
        "joint_preparation": {"method": None, "continuity": None, "inspection": None,
                              "evidence_ref": "Joint_Treatment!A2:E7",
                              "interfaces": joint_records, "ready": not joint_issues,
                              "issues": [asdict(issue) for issue in joint_issues]},
    }


def adapt_v5(path, decision_log):
    """Verify both pinned deliveries and return separate, blocked v1-schema configurations."""
    from openpyxl import load_workbook

    data, log = Path(path).read_bytes(), Path(decision_log).read_bytes()
    if sha256(data).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("WORKBOOK_SHA_MISMATCH: expected the original v5 workbook")
    if sha256(log).hexdigest() != DECISION_LOG_SHA256:
        raise ValueError("DECISION_LOG_SHA_MISMATCH: expected the original v7 decision log")
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    root = REGISTRY.parents[2]
    register_dir = (root / registry["sources"]["V1"]["path"]).parent.parent / "nandini"
    workbook = load_workbook(BytesIO(data), read_only=True)
    try:
        totals, areas, face_refs = verify_faces(workbook, register_dir)
        rebar = verify_rebar(workbook)
        candidates = {}
        for version, info in registry["sources"].items():
            # The v5 workbook prints abbreviated digests. The registry and IFC
            # reads independently enforce the full SHA-256 for each source.
            digest = info["sha256"]
            suffix = digest[-4:] if version == "V1" else digest[-3:]
            if f"{version} {digest[:8]}...{suffix}" not in workbook["Read_me"]["A5"].value:
                raise ValueError(f"Workbook source digest disagrees for {version}")
            src, intake = _source_version(workbook, root, info, version, (areas, face_refs, rebar))
            doc = {
                "contract_version": engineering.CONTRACT_VERSION, "scope": engineering.SCOPE,
                "input_state": engineering.INPUT_STATE, "real_project_eligible": False,
                "project_id": workbook["Read_me"]["A4"].value.split("Speckle project ", 1)[1].split(",", 1)[0],
                "calendar": {"timezone": "Europe/Madrid", "start_date": "2027-01-04",
                             "working_days": ["MON", "TUE", "WED", "THU", "FRI"],
                             "working_windows": [{"start": "08:00", "end": "16:00"}],
                             "holidays": [], "hypothetical": True,
                             "provenance": _provenance("Chloe_Decisions!C7:D7", author="Chloe")},
                "sequence_mode": _declared("staged_pours", "Chloe_Decisions!C13"),
                "formwork_scenarios": [{"scenario_id": "F-A", "primary": False},
                                       {"scenario_id": "F-B", "primary": True}],
                "versions": {version: src},
            }
            result = engineering.assess(doc)
            totals[version]["concrete_m3"] = round(math.fsum(r["value"] for r in intake["concrete_by_global_id"].values()), 9)
            totals[version]["reinforcement_kg"] = math.fsum(e["reinforcement"]["total_kg"]["value"]
                                                            for e in src["elements"].values())
            candidates[version] = {"configuration": doc, "assessment": result.to_dict(), "intake": intake,
                                   "blocker_counts": dict(Counter(r.code for r in result.blockers)),
                                   "execution_authorized": False}
    finally:
        workbook.close()
    return {"workbook_sha256": WORKBOOK_SHA256, "decision_log_sha256": DECISION_LOG_SHA256,
            "scope": engineering.SCOPE, "approval_state": "ALL_PENDING", "execution_authorized": False,
            "real_project_eligible": False, "quantities": totals, "candidates": candidates,
            "concrete_evidence": {"strength_designation": "C30/37", "catalogue_candidate": "05HHP00103",
                                  "candidate_designation": "HA-30", "status": "CANDIDATE_ONLY",
                                  "equivalence_to_strength_designation": "NOT_ASSUMED",
                                  "evidence_ref": "Concrete_Spec!A2:D7"}}
