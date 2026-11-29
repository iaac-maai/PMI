"""A5 - build the scheduler contract compatibility deliverables.

Reads only: the A3 handover, the A4 matrix, the A5 probe outputs in ../evidence.
Writes only into this A5 folder. Creates no durations, costs, schedules or approvals.

Scheduler repository: iaac-maai/PMI, commit d05e284b2bcdb61dd0dd455c0925d20fe1288504
(read from the local clone's origin/main via `git archive`; no checkout, no modification).
"""
import csv
import hashlib
import json
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent          # 09_A5_Scheduler_Contract_Compatibility
ROOT = HERE.parent                                      # PMI_Architectural_Validation
A3 = ROOT / "07_A3_Work_Package_Mapping"
A4 = ROOT / "08_A4_Engineering_Handover"
EVIDENCE = HERE / "evidence"
CLONE = ROOT.parent / "PMI ai"
COMMIT = "d05e284b2bcdb61dd0dd455c0925d20fe1288504"

CLASSES = ("DIRECTLY_COMPATIBLE", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
           "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT", "REQUIRES_ENGINEERING_APPROVAL", "UNSUPPORTED")

# Contract layers at d05e284 (all paths relative to the scheduler repository root).
OPT = "pmi-optimization-result/2 normalized problem (pmi_core/optimization)"
SCH = "pmi-schedule/1 unified result (pmi_core/schedule_result.py)"
CON = "Stage 5.2A construction candidates (pmi_core/construction/engine.py)"
RES = "R2 resource contract (research/implementation/stage5_4b_integration/resource_handover/resource_contract_fields.csv)"

# a3_field -> (scheduler_layer, scheduler_field, class, transformation, blocking_condition, evidence)
MATRIX = {
    "work_package_id": (
        f"{OPT}; {SCH}",
        "activities[].id (any unique non-empty string); activities[].evidence_ref; pmi-schedule/1 activities[].work_package_id via activity_metadata.package_id",
        "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "Not accepted as an activity field. Derive activity id = f(work_package_id, approved sub-activity category); carry the package id in evidence_ref (string) and supply it to schedule_result(activity_metadata={id: {package_id}}). reference_id must not be used on the R0 fixture (fixture-exception alias key).",
        "G1 (EA-01..EA-05) and G2 (TX-01..TX-06): the grouping itself is PROPOSED_NOT_APPROVED.",
        "preparation.py:60-65 (activity allow-list); schedule_result.py:28; probes P02 (UNSUPPORTED_CONSTRAINT), P11 (evidence_ref round-trip, objective unchanged 14850 min), P11a (reference_id rejected on R0, controlled_metadata.py:22), P11b (reference_id accepted on RC01), P12 (A3 IDs accepted as activity IDs; stops at duration_minutes).",
    ),
    "id_status": (
        SCH, "work_packages[] (opaque pass-through)", "UNSUPPORTED",
        "No consumer. Survives only inside a package record passed verbatim through schedule_result(baseline={'packages': [...]}).",
        "None for transport; meaning is not validated by the scheduler.",
        "schedule_result.py:54; probe P11 (work_packages pass-through verbatim = true).",
    ),
    "membership_fingerprint": (
        f"{OPT}; {SCH}", "activities[].evidence_ref (string); work_packages[] (opaque)",
        "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "Rejected as an activity field. Encode as evidence_ref = 'A3:<work_package_id>@<membership_fingerprint>' (verified round-trip) and keep the full package record in work_packages[].",
        "The scheduler stores but does not recompute or validate the fingerprint.",
        "preparation.py:60-65; results.py:13 (activity echoed verbatim); probes P04 (UNSUPPORTED_CONSTRAINT), P11 (round-trip true for 9/9 tagged activities).",
    ),
    "model_version": (
        f"{SCH}; {CON}", "model_version_id (top level)", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "Different identity scheme: scheduler model_version_id = stable_id(project_id, namespace, IFC checksum). Join A3 'V1'/'V2_Columns'/... to the scheduler id through source_ifc_sha256 (document-level join, as in A4).",
        "None for the join. Scheduler ids differ for every IFC version (by design).",
        "adapters/ifc.py:105; schedule_result.py:53; evidence/A5_construction_probe_summary.json (4 distinct model_version_id).",
    ),
    "source_ifc_sha256": (
        f"{SCH}; pmi-pipeline-evidence/1", "source_ifc_sha256; pipeline input_sha256.ifc", "DIRECTLY_COMPATIBLE",
        "Same value and semantics (SHA-256 of the IFC bytes). The scheduler's own import recorded identical hashes for all four A3 IFCs. Rejected only as a field of the normalized optimizer problem (top level).",
        "Document-level in A3 (inputs.<version>); a consumer joins it per package as A4 already does.",
        "schedule_result.py:53; application.py:34-36,67; probe P05 (UNSUPPORTED_CONSTRAINT at optimizer level); construction probe bim_model_sha256 == A3 inputs for V1..V4.",
    ),
    "ifc_class": (
        CON, "classification -> package family COL / BEAM / SLAB", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "IfcColumn->COL, IfcBeam->BEAM, IfcSlab->SLAB. The scheduler re-derives this from the IFC itself (123/123 classified cast_in_place_concrete, rules CR01/CR05/CR14[/CR13]).",
        "Classification rules carry pending approvals in the scheduler's own register (75 rows, all PENDING).",
        "construction/engine.py:129-147; A5_construction_probe_summary.json (families COL 48, BEAM 72, SLAB 3 per version).",
    ),
    "storey_name": (
        "-", "-", "UNSUPPORTED",
        "Label only; no consumer. Storey identity travels through storey_global_id.",
        "None.", "construction/engine.py:151 (package storey_id is a canonical spatial id, not a name).",
    ),
    "storey_global_id": (
        CON, "packages[].storey_id (canonical spatial element of that GlobalId)", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "Map the IfcBuildingStorey GlobalId to the scheduler's spatial element id in the same model version.",
        "Storey sequencing (DR10) is not instantiated by the scheduler; see dependency requirements.",
        "construction/engine.py:151; A5_construction_probe_summary.json (dependency_rules_emitted = DR05-DR08 only).",
    ),
    "element_global_ids": (
        f"{CON}; {SCH}; {OPT}",
        "construction: one element per package (element.global_id); pmi-schedule/1 activities[].ifc_global_id (scalar); work_packages[] (opaque list)",
        "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "Per element: preserved (scheduler finds 123/123 A3 GlobalIds in every version). Per A3 package: the activity-level slot is a single GlobalId, so a multi-element package activity has ifc_global_id = null; the full list survives only in the verbatim work_packages[] record, or per element if the per-element activities are kept.",
        "No scheduler-side validation of multi-element membership. Optimizer rejects the list as an activity field.",
        "schedule_result.py:27,54; construction/engine.py:146-154; probes P03 (UNSUPPORTED_CONSTRAINT), P11 (ifc_global_id scalar = true; package pass-through = true).",
    ),
    "element_tags": ("-", "-", "UNSUPPORTED", "No consumer.", "None.", "preparation.py:60-65 (not in allow-list)."),
    "element_type_names": ("-", "-", "UNSUPPORTED", "No consumer; the scheduler reads types from the IFC itself.", "None.",
                           "construction import.json element record (object_type) is re-derived from IFC."),
    "material_names": (
        f"{CON}; {RES}", "UI08 concrete class and consistency (selects *-CONC variant)", "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT",
        "Material names are not machine-readable strength classes (A3 warning STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE x16). The scheduler blocks every *-CONC activity on UI08.",
        "UI08 per element group.", "required_user_inputs.csv UI08; construction/engine.py:19; construction probe blockers UI08 = 123/123.",
    ),
    "net_volume_m3": (
        f"{CON}; {OPT}",
        "quantity_requirements[place].value (basis material_concrete_volume, or net_volume only for single-material elements); activities[].planned_placed_volume_m3 (requires exactly one supply_source)",
        "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT",
        "Not consumable as supplied. The scheduler accepts IFC net_volume for placement only when the element has a single material association; 122/123 A3 elements use profile/layer associations, so 122/123 concrete quantities resolve to 'missing'. Teammate B must supply user_provided material_concrete_volume rows with evidence_ids (accepted, positive), or engineering must approve a rule change.",
        "G3. A4 reconciliation (36/36) remains valid as an IFC fact, not as a scheduler-accepted quantity.",
        "construction/engine.py:23-42 (esp. 27-29, 31-32); construction probe concrete_quantity_status {available 1, missing 122}; preparation.py:87-95.",
    ),
    "quantity_source": (
        CON, "quantities[].method / basis (ifc_quantity, net_volume)", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
        "A3 'Qto_*BaseQuantities.NetVolume' corresponds to scheduler method 'ifc_quantity', basis 'net_volume' (123/123 accepted records in the scheduler import).",
        "Acceptance for placement is limited as described for net_volume_m3.",
        "construction probe import.json quantities (net_volume, ifc_quantity, m3, accepted) = 123.",
    ),
    "grid_refs": ("-", "-", "UNSUPPORTED", "No consumer.", "None.", "preparation.py:60-65."),
    "bbox_min_m / bbox_max_m": ("-", "-", "UNSUPPORTED", "No consumer (scheduler computes its own geometry with --geometry).", "None.", "preparation.py:60-65."),
    "trade": (
        f"{OPT}; {RES}", "resources[id] with kind labour_trade, capacity, calendar, unit; activity crew_mode / positive_capacity / demand_hours",
        "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT",
        "A3 'structure' is a single coarse trade. The contract needs individual labour resources (e.g. BCCA trades) with integer capacity, calendar and evidence, and a selected crew mode per activity. No deterministic mapping exists.",
        "UI14 crew composition and daily hours; EA-05 trade assignment approval.",
        "preparation.py:109-142, 203-216; resource_contract_fields.csv Resource.*, CrewMode.*, SelectedMode.*; required_user_inputs.csv UI14.",
    ),
    "phase": ("-", "-", "UNSUPPORTED", "No consumer.", "None.", "preparation.py:38-43, 60-65."),
    "storey_code": (
        "-", "-", "UNSUPPORTED",
        "No scheduler field. Usable by an adapter to instantiate storey-to-storey precedence (DR10) once that rule is approved.",
        "DR10 instantiation requires approval.", "construction probe dependency_rules_emitted = DR05-DR08 (no DR10).",
    ),
    "zone_id": (
        RES, "UI16 work zones (DR11 zone-to-zone resource flow)", "REQUIRES_ENGINEERING_APPROVAL",
        "A3 zone = whole storey (EA-01). The scheduler consumes zones only through UI16/DR11, which it does not instantiate.",
        "EA-01 approval; UI16 input.", "required_user_inputs.csv UI16; construction probe (no DR11 edges).",
    ),
    "candidate_activity_categories": (
        f"{CON}; {OPT}", "construction OPERATIONS rebar/form/place/cure/strip; optimizer kind productive / inspection / elapsed_hold / milestone",
        "REQUIRES_ENGINEERING_APPROVAL",
        "A3 supplies an empty list. Proposed TX categories map to existing scheduler operations: formwork->*-FORM, reinforcement->*-REBAR, concreting->*-CONC, curing->CURE (elapsed_hold), stripping->FRM-STRIP. 'inspection' has an optimizer kind but no construction operation (UI17 holds).",
        "TX-01..TX-06 approval, plus the scheduler's own pending approvals on those work items.",
        "construction/engine.py:14-20; preparation.py:178-180; A4_Engineering_Approval_Register.csv TX-01..TX-06.",
    ),
    "revision_impact_type": (
        "-", "-", "UNSUPPORTED",
        "No revision model in the scheduler. Its element/package/activity ids are version-scoped: 0/123 element ids and 0/123 package ids persist from V1 to any revision. Continuity must be joined by GlobalId outside the scheduler.",
        "G6 re-baselining rule not approved.",
        "adapters/ifc.py:105; evidence/A5_construction_probe_summary.json; A5 ID-stability check (0/123 stable for V2, V3, V4).",
    ),
    "engineering_assumptions": (
        "pmi_core/optimization/registry.py", "activities[].pending_approval_ids (must be one of the 88 registered ids)", "UNSUPPORTED",
        "EA-xx ids are not in the registry. The registry must hold exactly 88 PENDING rows, so they cannot be added without changing the scheduler's controlled registry.",
        "Owner decision on the registry (scheduler change, outside A5).",
        "registry.py:27, 34-35; probe P13 (UNVERIFIED_APPROVAL).",
    ),
    "engineering_approval_status": (
        "pmi_core/optimization/input_states.py; registry.py", "input_state; registry approval status", "UNSUPPORTED",
        "The contract has no admissible 'approved' state: input_state 'engineer_approved' and any APPROVED registry row are rejected. This is a deliberate control, not a defect.",
        "Requires a verified approval path in the scheduler (scheduler change, outside A5).",
        "input_states.py:3,14; registry.py:27; probes P06, P10 (UNVERIFIED_APPROVAL).",
    ),
    "validation_warnings": ("-", "work_packages[] (opaque)", "UNSUPPORTED", "No consumer; transportable only inside the verbatim package record.", "None.", "schedule_result.py:54."),
    "unsupported_or_missing": (
        "-", "-", "UNSUPPORTED",
        "Informational. Concordant with the scheduler's own blockers on the same IFCs: 615/615 activities blocked (engineering_approval_pending), UI08-UI13/UI17/UI22 missing, 0 schedulable.",
        "None.", "construction/engine.py:194-211; A5_construction_probe_summary.json.",
    ),
}

# Missing inputs: id, input, scheduler contract target, required by, A3 status, provider, gate, evidence
MISSING = [
    ("SC-01", "Real-project scope enablement", "NormalizedProblem.scope must equal 'hypothetical_fixture_only'", "optimizer (engine.py:28, preparation.py:33)", "A3 IFCs are a real-model handover", "Scheduler owner (code change; not an engineering input)", "G4", "probe P01; integration_contract.json controlled_scope.real_project_eligible=false"),
    ("SC-02", "Estimation/CPM release for non-fixture IFC", "estimate_frame fixture SHA gate; scheduling fixture SHA gate", "estimation/engine.py:190-194; scheduling/fixture.py:74", "A3 V1 rejected: 'Fixture scope only'", "Scheduler owner (code change)", "G4", "evidence/estimation_gate_V1.log"),
    ("UI06", "Construction method per element group", "classification review input", "construction", "Not provided", "Engineering reviewer", "G2", "required_user_inputs.csv UI06"),
    ("UI08", "Concrete class and consistency", "*-CONC variant selection", "construction/estimation", "Name-only strengths (not machine-readable)", "Teammate B", "G3", "construction probe blockers UI08=123"),
    ("UI09", "Reinforcement mass per element or bar schedule (kg)", "quantity_requirements[rebar]", "construction/estimation", "Missing", "Teammate B", "G3", "construction probe REBAR missing 123/123"),
    ("UI10", "Formwork system and formed-face rules", "quantity_requirements[form] (formwork_contact_area m2)", "construction/estimation", "Missing", "Teammate B", "G3", "construction probe FORM missing 123/123"),
    ("UI11", "Exposed/architectural finish requirement", "*-FORM variant", "construction", "Missing", "Engineering reviewer", "G3", "construction probe blockers UI11=123"),
    ("UI12", "Curing method and duration / strength criterion", "CURE elapsed_hold; strength_events", "construction; optimizer advanced events", "Missing", "Engineering reviewer", "G3", "construction probe blockers UI12=123; resource_contract_fields.csv StrengthReleaseEvent.*"),
    ("UI13", "Formwork striking criterion", "FRM-STRIP; release_events / reservation release_condition", "construction; optimizer", "Missing", "Engineering reviewer", "G3", "construction probe blockers UI13=123"),
    ("UI14", "Crew composition per trade and daily working hours", "resources[labour_trade].capacity; activities[].crew_mode, positive_capacity, demand_hours", "optimizer (preparation.py:109-142, 203-216)", "A3 trade 'structure' only", "Teammate B / planner", "G4", "resource_contract_fields.csv Resource.*, CrewMode.*"),
    ("UI15", "Project calendar (holidays, working days)", "project_calendar {timezone, working_windows, date_exceptions, input_state, evidence_ref}", "optimizer (preparation.py:96-98; input_states.py)", "Not provided", "Planner", "G4", "resource_contract_fields.csv ResourceCalendar.*"),
    ("UI16", "Work zones", "DR11 zone flow", "construction dependency library", "Whole-storey zone (EA-01, not approved)", "Engineering reviewer", "G1", "required_user_inputs.csv UI16"),
    ("UI17", "Inspection holds before pours", "inspection activities; inspection_pass_events; InspectorRequirement.*", "construction/optimizer", "Missing (TX-03 proposed)", "Engineering reviewer", "G2", "construction probe blockers UI17=123"),
    ("UI21", "Slab-on-grade identification", "slab_on_grade selection (removes FORM/STRIP)", "construction", "Not identified", "Engineering reviewer", "G3", "construction probe blockers UI21=6"),
    ("UI22", "Column height measurement rule at joints", "COL-CONC quantity rule", "construction", "Join-overlap allocation proposed (EA-04)", "Engineering reviewer", "G1/G3", "construction probe blockers UI22=48"),
    ("SC-03", "Activity durations", "activities[].duration_minutes", "optimizer (preparation.py:187)", "Not provided (A3 does not provide durations)", "Teammate B estimation + engineering approval", "G3/G4", "probes P09, P12 (MISSING_INPUT)"),
    ("SC-04", "Resource declarations", "resources{id: resource_id, display_name, kind, unit, capacity, calendar, input_state, evidence_ref}", "optimizer (preparation.py:109-142; input_states.py)", "None", "Teammate B / planner", "G4", "resource_contract_fields.csv Resource.*"),
    ("SC-05", "Reusable formwork/prop assets and reservations", "resources[kind=reusable_asset, calendar=continuous, unit set|piece|panel]; reservations[] with release_condition", "optimizer (preparation.py:134-137)", "None", "Teammate B / engineering reviewer", "G4", "resource_contract_fields.csv Reservation.*, ReleaseCondition.*"),
    ("SC-06", "Concrete supply source", "resources[kind=supply_source, unit m3/h]; max_volume_per_day_m3; pour supply demands", "optimizer (preparation.py:87-95)", "None", "Planner / supplier", "G4", "resource_contract_fields.csv SupplySource.*, PourSupplyDemand.*"),
    ("SC-07", "Dependency definitions between packages", "dependencies[] {predecessor, successor, relation=FS, lag_minutes>=0, lag_basis=elapsed, rule_id}", "optimizer (preparation.py:75-82)", "None; scheduler emits no cross-package edges (DR09/DR10/DR11 absent)", "Engineering reviewer", "G2/G4", "construction probe cross_package_dependencies=0; probe P08"),
    ("SC-08", "Rebar/formwork sequence choice per element", "sequences {cage_first|overlap|formwork_first}; resolves DR05 SS options", "construction (engine.py:118-120)", "None (48 SS DR05 options per version)", "Engineering reviewer", "G2", "construction probe ss_dependencies=48; probe P08 (SS rejected)"),
    ("SC-09", "Project start, horizon end and timezone", "project_start, horizon_end, timezone, tick_minutes", "optimizer (preparation.py:48-53)", "None", "Planner", "G4", "resource_contract_fields.csv NormalizedProblem.*"),
    ("SC-10", "Engineering decisions on scheduler approval register", "88 registered approvals (75 Stage 5.2 + 13 addendum), all must remain PENDING in the controlled registry", "registry.py:27; estimation/engine.py:195-198", "Not decided; A3/A4 adds EA-01..05, TX-01..06 which the registry cannot hold", "Engineering reviewer + scheduler owner", "G1/G2", "probes P10, P13"),
    ("SC-11", "Concrete placement volumes accepted by the scheduler", "user_provided material_concrete_volume with evidence_ids (accepted, >0)", "construction (engine.py:23-42, 110-117)", "IFC NetVolume available; accepted by scheduler for 1/123 elements", "Teammate B", "G3", "construction probe concrete_quantity_status"),
]

FIELDS_ORDER = [
    "work_package_id", "id_status", "membership_fingerprint", "model_version", "source_ifc_sha256", "ifc_class",
    "storey_name", "storey_global_id", "element_global_ids", "element_tags", "element_type_names", "material_names",
    "net_volume_m3", "quantity_source", "grid_refs", "bbox_min_m / bbox_max_m", "trade", "phase", "storey_code",
    "zone_id", "candidate_activity_categories", "revision_impact_type", "engineering_assumptions",
    "engineering_approval_status", "validation_warnings", "unsupported_or_missing",
]


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git(*args):
    return subprocess.run(["git", "-C", str(CLONE), *args], capture_output=True, text=True, check=True).stdout.strip()


def main():
    a4_rows = list(csv.DictReader((A4 / "A4_Scheduler_Compatibility_Matrix.csv").open(encoding="utf-8")))
    assert [r["a3_field"] for r in a4_rows] == FIELDS_ORDER and set(MATRIX) == set(FIELDS_ORDER)
    out = HERE / "A5_Scheduler_Contract_Compatibility.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["a3_field", "a3_location", "a3_evidence_class", "a4_compatibility_class", "scheduler_commit",
                    "scheduler_contract_layer", "scheduler_field", "compatibility_class", "transformation_or_gap",
                    "blocking_condition", "repository_evidence"])
        for r in a4_rows:
            layer, field, cls, how, block, ev = MATRIX[r["a3_field"]]
            assert cls in CLASSES
            w.writerow([r["a3_field"], r["a3_location"], r["a3_evidence_class"], r["compatibility_class"], COMMIT[:7],
                        layer, field, cls, how, block, ev])
    counts = Counter(MATRIX[k][2] for k in FIELDS_ORDER)

    out2 = HERE / "A5_Missing_Engineering_Inputs.csv"
    with out2.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["input_id", "input", "scheduler_contract_target", "required_by", "status_for_A3_packages",
                    "provider", "gate", "repository_evidence", "approval_status"])
        for row in MISSING:
            w.writerow([*row, "NOT_GRANTED (A5 grants no approvals)"])

    probes = json.loads((EVIDENCE / "A5_contract_probes.json").read_text(encoding="utf-8"))
    construction = json.loads((EVIDENCE / "A5_construction_probe_summary.json").read_text(encoding="utf-8"))
    a3_inputs = json.loads((A3 / "A3_Scheduling_Handover.json").read_text(encoding="utf-8"))["inputs"]
    key_files = [
        "pmi_core/optimization/preparation.py", "pmi_core/optimization/input_states.py",
        "pmi_core/optimization/registry.py", "pmi_core/optimization/engine.py", "pmi_core/optimization/results.py",
        "pmi_core/schedule_result.py", "pmi_core/construction/engine.py", "pmi_core/construction/dependencies.py",
        "pmi_core/estimation/engine.py", "pmi_core/application.py", "pmi_core/adapters/ifc.py",
        "pmi_core/scheduling/fixture.py", "research/implementation/stage5_4b/controlled_metadata.py",
        "research/implementation/stage5_4b/implementation_report.md", "research/implementation/stage5_4b/acceptance_matrix.csv",
        "research/implementation/stage5_4b_integration/integration_contract.json",
        "research/implementation/stage5_4b_integration/implementation_report.md",
        "research/implementation/stage5_4b_integration/resource_handover/resource_contract_fields.csv",
        "research/implementation/stage5_4b_integration/resource_handover/required_user_inputs_mapping.csv",
        "research/implementation/stage5_4b_integration/resource_handover/csv_handover_structure.csv",
        "research/construction_knowledge/stage5_2_preparation/required_user_inputs.csv",
    ]
    files = []
    for path in key_files:
        blob = git("rev-parse", f"{COMMIT}:{path}")
        raw = subprocess.run(["git", "-C", str(CLONE), "cat-file", "-p", f"{COMMIT}:{path}"], capture_output=True, check=True).stdout
        files.append({"path": path, "git_blob": blob, "sha256_git_object_bytes": hashlib.sha256(raw).hexdigest()})
    meta = git("log", "-1", "--format=%H%n%T%n%an%n%cI%n%s", COMMIT).splitlines()
    lineage = []
    for c in ("cf8f4581e65e027cd843ed42c81384a5d60224ef", "d72eda3a7da47ef3f7bdf7498e4c7cef2e9aaa75",
              "e14057e06149f60b66e2c44b2a3b84fba98d045b", "ee9676ad122fe8d8dc53efde41cbcb45baf9128f",
              "1342ca6f0c8c24fd87e6038bb90240b1de375bdc", COMMIT):
        h, d, s = git("log", "-1", "--format=%H|%cI|%s", c).split("|", 2)
        lineage.append({"commit": h, "committed": d, "subject": s})
    provenance = {
        "stage": "PMI Teammate A - A5 scheduler contract compatibility verification",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repository": {
            "remote": git("remote", "get-url", "origin"),
            "local_clone": str(CLONE),
            "ref": "refs/remotes/origin/main",
            "ref_last_updated": "2026-11-26T09:43:48+01:00 (fetch: fast-forward, from local reflog)",
            "pinned_commit": meta[0], "tree": meta[1], "author": meta[2], "committed": meta[3], "subject": meta[4],
            "pin_source": "Selected by A5: the A5 brief left [INSERT COMMIT HASH] unfilled; d05e284 is origin/main as fetched in this clone and contains research/implementation/stage5_4b/. Confirm or replace before relying on this report.",
            "a4_reported_location": r"C:\Users\Chloe\PMI\PMI (not present on this machine); same repository content is available via origin/main",
            "stage5_4b_lineage": lineage,
            "commits_on_origin_main_not_in_local_main": int(git("rev-list", "--count", "main..origin/main")),
        },
        "access_method": {
            "read": "git archive <commit> | tar -x into a session scratch directory (no checkout, no branch change, no write to the clone's working tree or refs)",
            "scheduler_modified": False, "frozen_fixtures_modified_in_repository": False,
            "scratch_only_adjustments": [
                "Line endings of 17 frozen files were aligned in the scratch copy to their recorded SHA-256 (content unchanged): see reproducibility_findings.",
                "Directory junctions .venv and .venv-planning inside the scratch copy pointed to the IfcOpenShell interpreter and a scratch OR-Tools interpreter.",
            ],
        },
        "runtimes": {
            "ifc": {"python": "3.12.4 (Anaconda)", "ifcopenshell": "0.9.0.post1", "matches_scheduler_evidence": True},
            "planning": {"python": "3.12.14 (uv-managed CPython, scratch venv)", "ortools": "9.15.6755", "matches_scheduler_evidence": True},
            "note": "OR-Tools 9.15.6755 under the Anaconda 3.12.4 interpreter crashed with a Windows access violation inside CpSolver.solve; the clean CPython interpreter did not. Environment issue, not a scheduler defect.",
        },
        "contract_files": files,
        "a3_inputs": {
            "handover": {"path": str(A3 / "A3_Scheduling_Handover.json"), "sha256": sha256(A3 / "A3_Scheduling_Handover.json")},
            "a4_matrix": {"path": str(A4 / "A4_Scheduler_Compatibility_Matrix.csv"), "sha256": sha256(A4 / "A4_Scheduler_Compatibility_Matrix.csv")},
            "ifc_sha256": a3_inputs,
            "ifc_unchanged_after_probes": True,
        },
        "tests": {
            "stage5_4b_unit": {"command": "python -B -m unittest research.implementation.stage5_4b.test_engine research.implementation.stage5_4b.test_advanced research.implementation.stage5_4b.test_review research.implementation.stage5_4b.test_closure",
                               "result": "27 tests OK (after line-ending alignment)", "log": "evidence/test_stage5_4b_unittest.log",
                               "raw_first_run": "Before alignment: 16 failures (deliverable_manifest hashes) and 4 errors (Stage 5.3A fixture hash)"},
            "stage5_4b_integration": {"command": "python -B -m unittest research.implementation.stage5_4b_integration.test_integration",
                                      "result": "5 tests OK, including end-to-end R0 IFC->CP-SAT", "log": "evidence/test_stage5_4b_integration_unittest.log"},
            "contract_probes": {"script": "scripts/a5_contract_probes.py", "output": "evidence/A5_contract_probes.json",
                                "count": len(probes["probes"]), "as_expected": sum(p["as_expected"] for p in probes["probes"])},
            "construction_probe": {"script": "scripts/a5_construction_probe.py", "output": "evidence/A5_construction_probe_summary.json",
                                   "versions": list(construction)},
            "estimation_gate": {"log": "evidence/estimation_gate_V1.log", "result": "exit 2: Fixture scope only. Real-project estimation and release are disabled."},
        },
        "reproducibility_findings": [
            "No .gitattributes; frozen manifests record SHA-256 of working-tree bytes. deliverable_manifest.json: 50 files hashed as CRLF, 16 as LF; C01 correction_manifest: 6/6 CRLF; Stage 5.3A fixture_inputs.json: LF. Content matches 67/67 after per-file line-ending normalisation, but no single core.autocrlf setting reproduces every recorded hash from a fresh clone.",
        ],
        "matrix_counts": {c: counts.get(c, 0) for c in CLASSES},
        "deliverables": {},
    }
    for name in ("A5_Scheduler_Contract_Compatibility.csv", "A5_Missing_Engineering_Inputs.csv",
                 "A5_Activity_Mapping_Requirements.md", "A5_Integration_Readiness_Report.md"):
        p = HERE / name
        if p.exists():
            provenance["deliverables"][name] = sha256(p)
    (HERE / "A5_Repository_Provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
    print(dict(provenance["matrix_counts"]))


if __name__ == "__main__":
    main()
