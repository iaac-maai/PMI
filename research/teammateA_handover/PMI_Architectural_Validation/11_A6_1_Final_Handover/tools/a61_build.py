"""A6.1 final architectural handover builder.

    python -I tools/a61_build.py            (from 11_A6_1_Final_Handover/)

Reads A1-A6 evidence read-only. Writes only inside 11_A6_1_Final_Handover/:
  Architectural_Handover_Manifest.json, Canonical_IFC_Input_Register.csv,
  Engineering_Requirements_Summary.csv, Outstanding_Decisions_Register.csv,
  frozen_research_reference/ and transfer_package/.
Never imports or runs the scheduler; grants no approvals; populates no engineering values.
"""
import csv
import hashlib
import json
import shutil
import stat
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

H = Path(__file__).resolve().parent.parent            # 11_A6_1_Final_Handover
ROOT = H.parent                                        # PMI_Architectural_Validation
PACKAGE = H / "transfer_package" / "PMI_Architectural_Validation"
FROZEN_REF = H / "frozen_research_reference"
SCHEDULER_COMMIT = "d05e284b2bcdb61dd0dd455c0925d20fe1288504"
VERSIONS = {
    "V1": ("01_Baseline_V1", "PMI_Frame_V1", "Baseline frame: columns 400x400, beams 300x600, slabs 200 mm", Decimal("274.848")),
    "V2_Columns": ("02_Revisions/V2_Columns", "PMI_Frame_V2_Columns", "Revision: all 48 columns 400x400 -> 500x500 (type change)", Decimal("288.510")),
    "V3_Slab": ("02_Revisions/V3_Slab", "PMI_Frame_V3_Slab", "Revision: all 3 slabs 200 -> 250 mm (type change)", Decimal("318.696")),
    "V4_Beams": ("02_Revisions/V4_Beams", "PMI_Frame_V4_Beams", "Revision: 72 beams 300x600 -> 300x700 (type change)", Decimal("286.944")),
}
A6 = "10_A6_Integration_Adapter_Design"


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_csv(path, rows, columns):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


# ------------------------------------------------------------------ Task 1: classification
def classify(rel):
    """Return (classification, role, in_transfer_package)."""
    name = rel.split("/")[-1]
    if "__pycache__" in rel or ".pytest_cache" in rel:
        return None
    if rel.startswith(("01_", "02_")):
        if name.endswith("_IFC4.ifc"):
            return "REQUIRED_FOR_INTEGRATION", "Canonical frozen IFC4 model", True
        if name.endswith("_IFC2X3.ifc"):
            return "SUPPORTING_EVIDENCE", "IFC2X3 companion export (consistency-checked; not canonical)", False
        if name == "PMI_Frame_V4_Beams.0003.rvt":
            return "FROZEN_RESEARCH_REFERENCE", "Byte-exact frozen original V4 RVT (Revit backup)", False
        if ".000" in name and name.endswith(".rvt"):
            return "HISTORICAL_OR_REDUNDANT", "Revit rotating backup (intermediate build save)", False
        if name.endswith(".rvt"):
            role = "Authoring model" + (" (post-freeze re-save, non-substantive; see A6 Revit report)" if "V4" in name else "")
            return "SUPPORTING_EVIDENCE", role, False
        if name.endswith("_validation.json"):
            return "SUPPORTING_EVIDENCE", "IFC validation evidence (validate_ifc.py)", True
    if rel.startswith("04_Documentation"):
        return "SUPPORTING_EVIDENCE", "IFC validation report", True
    if rel.startswith("05_Rhino_Optional"):
        return "HISTORICAL_OR_REDUNDANT", "Empty optional placeholder", False
    if rel == "README.md":
        return "SUPPORTING_EVIDENCE", "Original folder README (lists workbooks/PDFs that do not exist)", True
    if rel.startswith("scripts/"):
        if name in ("build_v1.py", "build_workbooks.py", "check_model.py", "export_ifc.py", "make_revision.py"):
            return "HISTORICAL_OR_REDUNDANT", "NotImplementedError stub (never used)", False
        if name == "revit_build_all.py":
            return "HISTORICAL_OR_REDUNDANT", "Superseded Dynamo build route (models were built by the C# add-in)", False
        if "/bin/" in rel:
            return "HISTORICAL_OR_REDUNDANT", "Compiled add-in binary (regenerable with build_addin.ps1)", False
        if "revit_addin" in rel:
            return "REPRODUCTION_CODE", "A1 Revit add-in that built V1-V4 ('PMI Build Frame V1-V4')", True
        if name == "validate_ifc.py":
            return "REPRODUCTION_CODE", "A1 IFC validation", True
        if "/logs/" in rel:
            return "SUPPORTING_EVIDENCE", "A1 build/validation log", True
    if rel.startswith("06_A2"):
        if name.endswith(".py"):
            return "REPRODUCTION_CODE", "A2 IFC revision audit", True
        return "SUPPORTING_EVIDENCE", "A2 revision/quantity audit output", True
    if rel.startswith("07_A3"):
        if name.endswith(".py"):
            return "REPRODUCTION_CODE", "A3 work-package mapping", True
        if name == "A3_Mapping_Validation.md":
            return "SUPPORTING_EVIDENCE", "A3 validation report", True
        return "REQUIRED_FOR_INTEGRATION", "A3 handover / register (adapter input)", True
    if rel.startswith("08_A4"):
        if name.endswith(".py"):
            return "REPRODUCTION_CODE", "A4 engineering handover", True
        if name == "A4_Engineering_Approval_Register.csv":
            return "REQUIRED_FOR_INTEGRATION", "Pending engineering decisions EA/TX (adapter input)", True
        if name in ("A4_Scheduler_Compatibility_Matrix.csv", "A4_Integration_Gates.md"):
            return "HISTORICAL_OR_REDUNDANT", "Superseded by A5 matrix and A5/A6 gate status", True
        return "SUPPORTING_EVIDENCE", "A4 reconciliation / Teammate B quantity handover / manifest", True
    if rel.startswith("09_A5"):
        if name in ("A5_Scheduler_Contract_Compatibility.csv", "A5_Missing_Engineering_Inputs.csv"):
            return "REQUIRED_FOR_INTEGRATION", "A5 contract matrix / missing inputs (adapter input)", True
        if "/scripts/" in rel:
            return "REPRODUCTION_CODE", "A5 probes (need an isolated scheduler snapshot)", True
        return "SUPPORTING_EVIDENCE", "A5 report / provenance / probe evidence", True
    if rel.startswith("10_A6"):
        if "/rvt_preserved/" in rel:
            return "FROZEN_RESEARCH_REFERENCE", "A6 preserved copy of frozen V4 RVT", False
        if "/inputs/scheduler_construction_run2/" in rel:
            return "REQUIRED_FOR_INTEGRATION", "Scheduler Stage 5.2A outputs captured in A5 (adapter input)", True
        if "/inputs/scheduler_construction_run1/" in rel:
            return "SUPPORTING_EVIDENCE", "Independent A5 scheduler run (determinism test input)", True
        if "/adapter/" in rel or "/tests/" in rel:
            return "REQUIRED_FOR_INTEGRATION", "A6 adapter source / automated tests", True
        if name in ("A6_Adapter_Specification.md", "A6_Work_Package_Crosswalk.csv", "A6_Cross_Version_Identity_Register.csv",
                    "A6_Candidate_Integration_Payload.json", "A6_Unsupported_Field_Sidecar.json",
                    "A6_Engineering_Input_Template.csv", "A6_Input_Manifest.json"):
            return "REQUIRED_FOR_INTEGRATION", "A6 adapter deliverable", True
        return "SUPPORTING_EVIDENCE", "A6 report / evidence", True
    return "SUPPORTING_EVIDENCE", "Unclassified", False


def inventory():
    rows = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or p.is_relative_to(H):
            continue
        rel = p.relative_to(ROOT).as_posix()
        c = classify(rel)
        if c is None:
            continue
        cls, role, include = c
        rows.append({"path": rel, "stage": rel.split("/")[0], "classification": cls, "role": role,
                     "size_bytes": p.stat().st_size, "sha256": sha(p), "in_transfer_package": include})
    return rows


# ------------------------------------------------------------------ Task 2: canonical IFC register
def ifc_register():
    a3m = json.loads((ROOT / "07_A3_Work_Package_Mapping/A3_Input_Manifest.json").read_text(encoding="utf-8"))
    ident = list(csv.DictReader((ROOT / A6 / "A6_Cross_Version_Identity_Register.csv").open(encoding="utf-8")))
    rows, base = [], None
    for v, (folder, stem, desc, expected) in VERSIONS.items():
        ifc = ROOT / folder / f"{stem}_IFC4.ifc"
        val = json.loads((ROOT / folder / "evidence" / f"{stem}_IFC4_validation.json").read_text(encoding="utf-8"))
        vols = {k: Decimal(str(x)) for k, x in val["volumes_m3"].items()}
        total = sum(vols.values())
        sub = [r for r in ident if r["version"] == v]
        reg_total = sum(Decimal(r["verified_net_volume_m3"]) for r in sub)
        rc = Counter(r["revision_class"] for r in sub)
        base = total if base is None else base
        rvt = ROOT / folder / f"{stem}.rvt"
        rows.append({
            "version": v, "description": desc, "filename": ifc.name, "relative_path": f"{folder}/{ifc.name}",
            "schema": val["schema"], "size_bytes": ifc.stat().st_size, "sha256": sha(ifc),
            "sha256_matches_a3_frozen": sha(ifc) == a3m["inputs"]["ifc"][v]["sha256"],
            "ifc_columns": val["counts"]["IfcColumn"], "ifc_beams": val["counts"]["IfcBeam"], "ifc_slabs": val["counts"]["IfcSlab"],
            "structural_elements": val["counts"]["IfcColumn"] + val["counts"]["IfcBeam"] + val["counts"]["IfcSlab"],
            "storeys": val["counts"]["IfcBuildingStorey"],
            "column_volume_m3": f"{vols['IfcColumn']}", "beam_volume_m3": f"{vols['IfcBeam']}", "slab_volume_m3": f"{vols['IfcSlab']}",
            "total_concrete_volume_m3": f"{total:.3f}", "reconciled_total_m3": f"{expected:.3f}",
            "total_matches_reconciled": f"{total:.3f}" == f"{expected:.3f}" and f"{reg_total:.3f}" == f"{expected:.3f}",
            "delta_vs_v1_m3": f"{total - base:.3f}",
            "revision_direct_elements": rc.get("DIRECT", 0), "revision_indirect_elements": rc.get("INDIRECT", 0),
            "revision_unchanged_elements": rc.get("UNCHANGED", 0) + rc.get("REFERENCE", 0),
            "volume_basis": "IFC Qto_*BaseQuantities.NetVolume (Revit exporter, net of joins); A3 spatial register 6 dp",
            "validation_passed": val["passed"], "schema_errors": val["schema_errors"],
            "source_rvt": rvt.name, "source_rvt_sha256_current": sha(rvt),
            "source_rvt_sha256_frozen": a3m["inputs"]["rvt"][v]["sha256"],
            "source_rvt_status": "UNCHANGED" if sha(rvt) == a3m["inputs"]["rvt"][v]["sha256"] else
                "POST_FREEZE_RESAVE_NON_SUBSTANTIVE; frozen original preserved in frozen_research_reference/",
            "ifc_status": "FROZEN_CANONICAL",
        })
    return rows


# ------------------------------------------------------------------ Task 4: engineering requirements summary
REQ_COLUMNS = ("req_id", "category", "title", "input_ids", "template_sections", "template_rows",
               "proposed_value_scope", "distinct_entries_if_reuse_approved", "reuse_basis_observed",
               "element_specific_verification", "contract_target", "required_evidence", "provider_role",
               "approver_role", "approval_refs", "depends_on", "blocking_gate", "value", "status")
REQUIREMENTS = [
    # --- unique engineering decisions
    ("ER-01", "ENGINEERING_DECISION", "Accept or reject A3 package grouping (zones, column storey assignment, beam/slab split, join allocation, trade)", "EA-01..EA-05, UI16", "A_APPROVAL; D_DESIGN_DECISION(UI16)", 5 + 36, "project", "5 decisions", "One rule set applies to all 9 packages in all 4 versions", "no", "A4_Engineering_Approval_Register.csv", "Engineering review record with decision reference per EA item", "Teammate A (proposal)", "Engineering reviewer", "EA-01..EA-05", "", "G1"),
    ("ER-02", "ENGINEERING_DECISION", "Approve or reject sub-activity taxonomy (formwork, reinforcement, inspection, concreting, curing, stripping)", "TX-01..TX-06", "A_APPROVAL", 6, "project", "6 decisions", "Taxonomy is project-wide", "no", "Scheduler work items <FAM>-REBAR/FORM/CONC, CURE, FRM-STRIP; optimizer kind inspection", "Versioned taxonomy with definitions", "Teammate A (proposal)", "Engineering reviewer", "TX-01..TX-06", "ER-01", "G2"),
    ("ER-03", "ENGINEERING_DECISION", "Activity granularity: scheduler per-element activities (123/version) vs package-level activities (9/version)", "AM-01", "P_PRODUCTIVITY_DURATION (scope of rows)", 0, "project", "1 decision", "Determines whether P-rows are per package or per element", "no", "A5_Activity_Mapping_Requirements.md AM-01", "Decision record", "Chloe + engineering reviewer", "Chloe (scheduler owner)", "AM-01", "ER-01, ER-02", "G2/G4"),
    ("ER-04", "ENGINEERING_DECISION", "Construction method per element group", "UI06", "D_DESIGN_DECISION", 36, "family (COL/BEAM/SLAB) or project", "1-3", "All 492 element-versions classified cast_in_place_concrete by the scheduler", "no", "required_user_inputs.csv UI06", "Structural drawings / method statement", "Teammate B", "Engineering reviewer", "scheduler AP-CR01, AP-CR05, AP-CR13, AP-CR14", "ER-01", "G2"),
    ("ER-05", "ENGINEERING_DECISION", "Concrete class and consistency", "UI08", "D_DESIGN_DECISION", 36, "project or family", "1-3", "All 492 element-versions carry material name 'Concrete, Cast-in-Place - C30/37' (name only; not machine-readable)", "no", "*-CONC variant selection", "Specification confirming class and consistency", "Teammate B", "Engineering reviewer", "scheduler AP-W-*-CONC", "ER-04", "G3"),
    ("ER-06", "ENGINEERING_DECISION", "Exposed/architectural finish requirement", "UI11", "D_DESIGN_DECISION", 36, "family or face type", "1-3", "No finish data in IFC", "possible (only if specific faces differ)", "*-FORM variant", "Architectural finish specification", "Teammate A / architect", "Engineering reviewer", "scheduler AP-W-*-FORM", "ER-04", "G3"),
    ("ER-07", "ENGINEERING_DECISION", "Curing method and duration or strength criterion", "UI12", "D_DESIGN_DECISION", 36, "family", "1-3", "Same concrete for all elements", "no", "CURE elapsed_hold; strength_events", "Curing specification / strength test regime", "Teammate B", "Engineering reviewer", "scheduler AP-W-CURE, AP-DR07", "ER-05", "G3"),
    ("ER-08", "ENGINEERING_DECISION", "Formwork striking criterion (sides, soffits, props)", "UI13", "D_DESIGN_DECISION", 36, "family (soffit vs side)", "2-3", "Columns: sides only; beams/slabs: soffits and props", "no", "FRM-STRIP; release_events; reservation release_condition", "Striking specification", "Teammate B", "Engineering reviewer", "scheduler AP-W-FRM-STRIP, AP-DR08", "ER-07", "G3"),
    ("ER-09", "ENGINEERING_DECISION", "Inspection hold before pours", "UI17", "D_DESIGN_DECISION", 36, "family or pour type", "1-3", "One inspection category proposed (TX-03)", "no", "inspection activities; inspection_pass_events; inspector resource", "Inspection and test plan", "Teammate B", "Engineering reviewer", "TX-03", "ER-02", "G2"),
    ("ER-10", "ENGINEERING_DECISION", "Slab-on-grade identification", "UI21", "D_DESIGN_DECISION", 12, "element (3 slabs)", "3", "All 3 slabs are on S01-S03 (none at S00), so likely suspended; confirmation required", "yes (3 slabs)", "slab_on_grade selection", "Structural drawings", "Teammate B", "Engineering reviewer", "", "", "G3"),
    ("ER-11", "ENGINEERING_DECISION", "Column height measurement rule at joints (clear / through)", "UI22", "D_DESIGN_DECISION", 12, "project", "1", "Join allocation proposed in EA-04", "no", "COL-CONC quantity rule", "Measurement rule statement", "Teammate B", "Engineering reviewer", "EA-04", "ER-01", "G1/G3"),
    ("ER-12", "ENGINEERING_DECISION", "Rebar/formwork sequence per column (cage_first / overlap / formwork_first)", "SC-08", "S_SEQUENCE_CHOICE", 192, "project or family", "1", "48 identical-role columns per version; one policy could cover all 192 rows", "only if exceptions exist", "construction sequences{element_id: method}", "Method statement", "Teammate B", "Engineering reviewer", "scheduler AP-DR05", "ER-02", "G2"),
    ("ER-13", "ENGINEERING_DECISION", "Accept IFC NetVolume as scheduler material_concrete_volume for profile/layer-associated elements (or supply volumes)", "SC-11", "Q_ELEMENT_QUANTITY (SC-11)", 488, "project rule", "1 rule (or 488 values)", "IFC NetVolume exists for 488/488 rows and reconciles 492/492 with the scheduler import; scheduler accepts it only for single-material elements", "only if the rule is rejected", "construction provided_quantities basis=material_concrete_volume", "Engineering acceptance of Revit join allocation (EA-04) and of NetVolume as placement volume", "Teammate B", "Engineering reviewer", "EA-04; scheduler AP-TOL", "ER-01, ER-11", "G3"),
    # --- values reusable subject to approval
    ("ER-14", "REUSABLE_VALUE_SUBJECT_TO_APPROVAL", "Reinforcement mass", "UI09", "Q_ELEMENT_QUANTITY (UI09)", 492, "element type x span (signature)", "<=19 (distinct class/type/volume signatures across 492 element-versions)", "6 type names; 19 class/type/volume signatures; 54 of 369 revision element-versions identical to V1", "yes: confirm per signature; element-specific where detailing differs", "construction provided_quantities basis=reinforcement_mass (kg)", "Bar schedule or rebar design per type/signature", "Teammate B", "Engineering reviewer", "scheduler AP-W-*-REBAR, AP-DC05", "ER-04, ER-05", "G3"),
    ("ER-15", "REUSABLE_VALUE_SUBJECT_TO_APPROVAL", "Productivity rates and crew modes per work item", "SC-03/UI14", "P_PRODUCTIVITY_DURATION", 216, "work item (<=11)", "<=11 rates + crew modes", "216 rows = 4 versions x 9 packages x 6 categories over 11 scheduler work items", "no", "activities[].duration_minutes via estimation; crew_mode, positive_capacity, demand_hours", "Productivity source (e.g. reference catalogue) with applicability", "Teammate B", "Engineering reviewer", "TX-01..TX-06", "ER-02, ER-03, ER-17", "G3/G4"),
    # --- genuinely element-specific
    ("ER-16", "ELEMENT_SPECIFIC_VERIFICATION", "Formwork contact area", "UI10", "Q_ELEMENT_QUANTITY (UI10)", 492, "element-version", "up to 492 (or 1 approved geometric derivation rule)", "Area depends on joins and neighbouring elements (edge vs interior), not only on type", "yes (or approve a deterministic derivation from IFC geometry with formed-face rules)", "construction provided_quantities basis=formwork_contact_area (m2)", "Formwork drawings or approved formed-face rule (UI10) with evidence", "Teammate B", "Engineering reviewer", "scheduler AP-W-*-FORM, AP-DC02", "ER-06", "G3"),
    # --- resources and calendar
    ("ER-17", "RESOURCE_INPUT", "Labour trades, equipment, reusable formwork/prop assets, concrete supply, inspector", "SC-04, SC-05, SC-06, UI14", "R_RESOURCE", 5, "project", "1 resource set", "Contract fields only; none provided", "no", "resources[id] (kind, unit, integer capacity, calendar, input_state, evidence_ref); reservations; supply sources", "Site resource plan / supplier data", "Planner (Chloe) + Teammate B", "Chloe (scheduler owner)", "scheduler AP-X-*/addendum as applicable", "ER-15", "G4"),
    ("ER-18", "CALENDAR_INPUT", "Project calendar, timezone, start, horizon, tick", "UI15, SC-09", "C_CALENDAR", 5, "project", "1 calendar", "None provided", "no", "project_calendar {timezone, working_windows, date_exceptions, date_overrides, input_state, evidence_ref}", "Project calendar with holidays", "Planner (Chloe)", "Chloe (scheduler owner)", "", "", "G4"),
    # --- dependencies
    ("ER-19", "DEPENDENCY_DEFINITION", "Inter-package precedence: DR09 column->beam/slab above, DR10 storey n->n+1, beam/slab relation (EA-03); FS only, lags >= 0", "SC-07", "L_DEPENDENCY", 48, "rule", "3 rule decisions + lags", "12 candidate pairs per version from scheduler rule library; identical pattern in all versions", "no", "dependencies[] {FS, lag_minutes>=0, lag_basis=elapsed, rule_id}", "Approved sequencing logic with lag basis", "Teammate B", "Engineering reviewer", "EA-03; scheduler AP-DR05..AP-DR08", "ER-01, ER-07, ER-08", "G2/G4"),
    # --- approvals (scheduler register)
    ("ER-20", "APPROVAL", "Scheduler approval register items referenced by the candidate activities", "28 AP-* ids", "A_APPROVAL", 28, "project", "28 decisions", "All PENDING; the controlled registry requires all 88 to stay PENDING", "no", "registry.py (88 PENDING); construction approval_register", "Engineering decisions recorded in the scheduler register", "Engineering reviewer", "Engineering reviewer + Chloe (route for approved inputs)", "AP-CR*, AP-DC*, AP-DR*, AP-TOL, AP-W-*", "OD-C03", "G1/G2"),
]


def requirements():
    rows = []
    for r in REQUIREMENTS:
        row = dict(zip(REQ_COLUMNS[:17], r))
        row.update(value="", status="OPEN")
        rows.append(row)
    return rows


# ------------------------------------------------------------------ decisions register
DEC_COLUMNS = ("decision_id", "owner_role", "decision", "needed_before", "options", "evidence", "blocks", "a6_1_note", "status")
DECISIONS = [
    ("OD-C01", "Chloe (scheduler owner)", "Confirm or replace the scheduler reference commit d05e284b2bcdb61dd0dd455c0925d20fe1288504", "A7", "confirm | supply other commit (A5/A6 re-validation needed)", "A5_Repository_Provenance.json; A6_Repository_Reproducibility_Report.md", "All A5/A6 contract conclusions", "Currently PENDING_OWNER_CONFIRMATION"),
    ("OD-C02", "Chloe (scheduler owner)", "Whether and how real-project scope may enter the optimizer, estimation and CPM", "Scheduling execution", "keep fixture-only | add registered project scope | other", "engine.py:28; preparation.py:33; estimation/engine.py:190-194; scheduling/fixture.py:74", "Scheduling execution (decision 4)", "A6 must not bypass; scheduler change outside Teammate A scope"),
    ("OD-C03", "Chloe + engineering reviewer", "Verified route for approved engineering inputs and for approval IDs outside the 88-row registry (EA/TX)", "Scheduling execution", "extend registry | separate project registry | other", "input_states.py:14; registry.py:27; A5 probes P06, P10, P13", "Any approved input reaching the optimizer", ""),
    ("OD-C04", "Chloe + engineering reviewer", "Activity granularity AM-01 (per-element vs package-level activities)", "A7", "per-element (scheduler native) | package-level (adapter-generated)", "A5_Activity_Mapping_Requirements.md section 3", "Productivity rows; payload-to-problem converter design", "Per-element keeps one GlobalId per activity in pmi-schedule/1"),
    ("OD-C05", "Chloe (scheduler owner)", "Accept evidence_ref + activity_metadata as the A3 identity carrier, or add first-class fields to the scheduler contract", "A7", "keep string carrier | add fields (scheduler change)", "A5 probes P02-P05, P11; A6 payload", "Automated validation of provenance links inside the scheduler (G5)", ""),
    ("OD-C06", "Chloe (scheduler owner)", "Repository placement, .gitattributes/LFS policy and size limits for the architectural package", "Repository merge", "see Proposed_Repository_Integration.md", "Proposed_Repository_Integration.md", "Merge into iaac-maai/PMI", "Proposal only; nothing pushed"),
    ("OD-C07", "Chloe (scheduler owner)", "Fix frozen-manifest line-ending basis (52 CRLF-hashed vs 17 LF-hashed files) via .gitattributes or re-recorded manifests", "Repository merge", ".gitattributes per path | re-record manifests", "A6_Repository_Reproducibility_Report.md", "Fresh-clone reproducibility of Stage 5.4B tests", ""),
    ("OD-C08", "Chloe (scheduler owner)", "Whether the Stage 5.2A construction builder may be run on the A3 IFCs inside the project, and with which project_id", "A7", "reuse A5 outputs (project_id A5-PROBE) | regenerate under an agreed project_id", "pmi_core/adapters/ifc.py:105; A6 crosswalk scheduler_id_scope", "Scheduler IDs in crosswalk/register (they change with project_id)", "Version-scoped IDs are never used as permanent identity"),
    ("OD-C09", "Chloe (scheduler owner)", "Define A7 scope and its stop conditions", "A7", "", "Final_Architectural_Readiness_Report.md", "A7", ""),
    ("OD-E01", "Engineering reviewer", "EA-01..EA-05 package grouping assumptions", "Scheduling execution", "approve | reject | revise", "A4_Engineering_Approval_Register.csv", "G1", ""),
    ("OD-E02", "Engineering reviewer", "TX-01..TX-06 sub-activity taxonomy", "Scheduling execution", "approve | reject | revise", "A4_Engineering_Approval_Register.csv", "G2", ""),
    ("OD-E03", "Engineering reviewer", "Inter-package dependency rules DR09, DR10 and beam/slab relation (EA-03)", "Scheduling execution", "approve with lags | reject", "A6 template L_DEPENDENCY", "G2/G4", ""),
    ("OD-E04", "Engineering reviewer", "Accept IFC NetVolume as placement volume (ER-13) or require supplied volumes", "Scheduling execution", "accept rule | supply 488 values", "Engineering_Requirements_Summary.csv ER-13", "G3", ""),
    ("OD-E05", "Engineering reviewer", "Reuse policy for rebar mass by element signature (ER-14) and for productivity rates by work item (ER-15)", "Teammate B data collection", "allow reuse | require per element", "Engineering_Requirements_Summary.csv", "Size of Teammate B effort", ""),
    ("OD-E06", "Engineering reviewer", "Formwork area: per-element values or an approved geometric derivation rule (ER-16)", "Teammate B data collection", "per element | derivation rule", "Engineering_Requirements_Summary.csv ER-16", "G3", ""),
    ("OD-E07", "Engineering reviewer", "Decisions on the 28 scheduler register approvals referenced by the candidate activities", "Scheduling execution", "", "A6 template A_APPROVAL", "G1/G2", "Requires OD-C03 route"),
    ("OD-B01", "Teammate B", "Supply quantities, design decisions, productivity, resources and calendar inputs with evidence (ER-04..ER-19)", "Scheduling execution", "", "Engineering_Requirements_Summary.csv; A6_Engineering_Input_Template.csv", "G3/G4", "Template rows may be filled at signature/rule level once OD-E05/E06 allow"),
    ("OD-A01", "Teammate A + Chloe", "Canonical V4 RVT: restore frozen bytes (.0003) or keep the current re-save and record it", "Repository merge", "restore | keep and record", "A6_Revit_Provenance_Report.md", "RVT provenance only (IFC unaffected)", "Frozen original preserved in frozen_research_reference/"),
    ("OD-A02", "Teammate A", "Correct the original folder README (lists workbooks/PDFs that do not exist) and relativise absolute paths in manifests in a repository copy", "Repository merge", "", "Architectural_Handover_Manifest.json notes", "Repository hygiene / privacy of local paths", "Originals not modified in A6.1"),
]


def decisions():
    rows = []
    for d in DECISIONS:
        row = dict(zip(DEC_COLUMNS[:8], d))
        row["status"] = "OPEN"
        rows.append(row)
    return rows


# ------------------------------------------------------------------ packaging
def copy_readonly(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        dst.chmod(stat.S_IWRITE)
    shutil.copy2(src, dst)
    assert sha(src) == sha(dst)


def main():
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    inv = inventory()

    # frozen V4 RVT research reference (separate, read-only)
    src = ROOT / "02_Revisions/V4_Beams/PMI_Frame_V4_Beams.0003.rvt"
    ref = FROZEN_REF / "V4_Beams_original_rvt" / "PMI_Frame_V4_Beams.0003.rvt"
    copy_readonly(src, ref)
    ref.chmod(stat.S_IREAD)
    (FROZEN_REF / "V4_Beams_original_rvt" / "README.md").write_text(
        "# Frozen research reference: original V4 Revit model\n\n"
        "`PMI_Frame_V4_Beams.0003.rvt` is the byte-exact state frozen by A3 "
        f"(SHA-256 `{sha(src)}`). It was rotated into a Revit backup slot when the working file was re-saved "
        "on 2026-11-20 17:16 without model changes (see `10_A6_Integration_Adapter_Design/A6_Revit_Provenance_Report.md`).\n\n"
        "Read-only reference. Do not open and save in Revit. The current `02_Revisions/V4_Beams/PMI_Frame_V4_Beams.rvt` "
        "was not overwritten.\n", encoding="utf-8")

    # transfer package (mirrors original layout so relative paths in code keep working)
    if PACKAGE.exists():
        for p in PACKAGE.rglob("*"):
            if p.is_file():
                p.chmod(stat.S_IWRITE)
        shutil.rmtree(PACKAGE)
    for row in inv:
        if row["in_transfer_package"]:
            copy_readonly(ROOT / row["path"], PACKAGE / row["path"])

    ifc_rows = ifc_register()
    write_csv(H / "Canonical_IFC_Input_Register.csv", ifc_rows, list(ifc_rows[0]))
    write_csv(H / "Engineering_Requirements_Summary.csv", requirements(), REQ_COLUMNS)
    write_csv(H / "Outstanding_Decisions_Register.csv", decisions(), DEC_COLUMNS)

    docs = ("README.md", "Reproduction_Instructions.md", "Proposed_Repository_Integration.md", "Final_Architectural_Readiness_Report.md",
            "Canonical_IFC_Input_Register.csv", "Engineering_Requirements_Summary.csv", "Outstanding_Decisions_Register.csv")
    handover_files = {d: sha(H / d) for d in docs if (H / d).exists()}
    for d in handover_files:                                    # handover docs travel with the package
        copy_readonly(H / d, PACKAGE.parent / d)
    for t in ("tools/a61_build.py", "tools/verify_handover.py"):
        if (H / t).exists():
            copy_readonly(H / t, PACKAGE.parent / t)

    counts = Counter(r["classification"] for r in inv)
    manifest = {
        "handover": "PMI Teammate A - A6.1 final architectural handover",
        "generated_utc": started,
        "audience": ["Chloe (scheduler owner)", "scheduling agents", "Teammate B"],
        "scheduler_reference": {"repository": "iaac-maai/PMI", "commit": SCHEDULER_COMMIT, "status": "PENDING_OWNER_CONFIRMATION"},
        "authorization": {"candidate_payload_status": "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION",
                          "scheduling_execution_authorized": False, "engineering_approvals_granted": 0},
        "classification_counts": dict(sorted(counts.items())),
        "classification_definitions": {
            "REQUIRED_FOR_INTEGRATION": "Needed by the adapter or by a scheduling integration (canonical IFC4, A3 handover/registers, A4 approval register, A5 matrix, A6 adapter, tests and outputs)",
            "REPRODUCTION_CODE": "Code needed to regenerate A1-A5 evidence",
            "SUPPORTING_EVIDENCE": "Audit trail, reports, validation evidence, authoring models",
            "FROZEN_RESEARCH_REFERENCE": "Byte-exact frozen originals kept read-only",
            "HISTORICAL_OR_REDUNDANT": "Superseded outputs, stubs, Revit rotating backups, compiled binaries; retained in place, excluded from the transfer package",
        },
        "stages": {
            "A1": "01_Baseline_V1, 02_Revisions, 04_Documentation, scripts (Revit add-in build + IFC validation)",
            "A2": "06_A2_IFC_Revision_Audit (GlobalId revision detection, quantity audit)",
            "A3": "07_A3_Work_Package_Mapping (nine proposed work packages, scheduling handover)",
            "A4": "08_A4_Engineering_Handover (approval register, Teammate B quantity handover, gates)",
            "A5": "09_A5_Scheduler_Contract_Compatibility (contract verification against d05e284)",
            "A6": "10_A6_Integration_Adapter_Design (isolated adapter, crosswalk, identity register, payload, sidecar, template)",
            "A6.1": "11_A6_1_Final_Handover (this package)",
        },
        "files": inv,
        "frozen_research_reference": {"path": "11_A6_1_Final_Handover/frozen_research_reference/V4_Beams_original_rvt/PMI_Frame_V4_Beams.0003.rvt",
                                      "sha256": sha(ref), "equals_a3_frozen_v4_rvt": sha(ref) == sha(src),
                                      "read_only": not (ref.stat().st_mode & stat.S_IWRITE)},
        "transfer_package": {"path": "11_A6_1_Final_Handover/transfer_package/PMI_Architectural_Validation",
                             "files": sum(r["in_transfer_package"] for r in inv),
                             "bytes": sum(r["size_bytes"] for r in inv if r["in_transfer_package"]),
                             "excluded": "Revit models and backups, IFC2X3 companions, stubs, compiled binaries, caches, A6 preserved RVT copy, virtual environments, scratch files"},
        "handover_documents": handover_files,
        "notes": [
            "Original files were not deleted or modified; the transfer package is a copy.",
            "Original manifests (A3, A5, A6, scheduler import.json) contain absolute local Windows paths; they are copied unchanged.",
            "Original folder README lists 03_Reference_Quantities workbooks and 04_Documentation PDFs that do not exist.",
        ],
    }
    (H / "Architectural_Handover_Manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    copy_readonly(H / "Architectural_Handover_Manifest.json", PACKAGE.parent / "Architectural_Handover_Manifest.json")
    print(json.dumps({"files": len(inv), "classes": manifest["classification_counts"], "transfer": manifest["transfer_package"]["files"],
                      "transfer_mb": round(manifest["transfer_package"]["bytes"] / 1e6, 1),
                      "ifc_totals": [(r["version"], r["total_concrete_volume_m3"], r["total_matches_reconciled"]) for r in ifc_rows]}, indent=1))


if __name__ == "__main__":
    main()
