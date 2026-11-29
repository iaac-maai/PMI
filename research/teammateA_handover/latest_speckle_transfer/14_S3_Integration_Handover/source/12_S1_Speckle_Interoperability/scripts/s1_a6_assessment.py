"""S1 - A6 compatibility assessment for the direct Speckle route (reads A6 code/specs read-only).

    <venv>/python -I -B scripts/s1_a6_assessment.py
Writes handover/S1_A6_Compatibility_Assessment.csv. Verifies every cited A6 symbol exists before writing.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
A6 = HERE.parent / "10_A6_Integration_Adapter_Design" / "adapter" / "a6_adapter.py"
A6_TEXT = A6.read_text(encoding="utf-8")

ROWS = [
    # component, a6_symbol, assessment, coupling, speckle_route_equivalent, s1_status
    ("Membership fingerprint", "def fingerprint", "REUSABLE", "None (operates on any id list)",
     "fingerprint over Speckle application_ids and over PMI IDs (s1_speckle_to_pmi.fingerprint)", "IMPLEMENTED"),
    ("Canonical JSON / SHA-256 helpers", "def canonical_json", "REUSABLE", "None", "same pattern in S1 outputs", "IMPLEMENTED"),
    ("Authorization guard", "def export_for_scheduler", "REUSABLE", "None", "s1_speckle_to_pmi.export_for_scheduler always raises; payload NOT_AUTHORIZED", "IMPLEMENTED"),
    ("Unsupported-field sidecar", "def build_sidecar", "REUSABLE_PATTERN", "Field list taken from the A5 IFC/A3 matrix",
     "S1 keeps all non-mapped Speckle data in retrieved/<version>/inventory.json (raw + normalized)", "PARTIAL (no separate sidecar file yet)"),
    ("Revision classification", "def revision_class", "REUSABLE_WITH_ADAPTATION", "Parses A2 status strings (MODIFIED:DIRECT_*)",
     "DIRECT/INDIRECT/UNCHANGED computed from retrieved geometry fingerprints and derived net volume", "IMPLEMENTED"),
    ("Input loader", "class Inputs", "IFC_AND_A3_COUPLED", "Reads A3 handover/registers, A4 register, A5 matrix and scheduler Stage 5.2A outputs of IFC imports",
     "s1_speckle_to_pmi.load_inventory reads Speckle retrieval inventories", "REPLACED"),
    ("A5 matrix check", "def check_matrix", "IFC_AND_A3_COUPLED", "Expects the 26 A3 field names",
     "Needs an S1 field matrix (S1_Element_Property_Mapping.csv is the evidence basis)", "NOT_STARTED"),
    ("Transformer source_ifc_sha256", "def _t_source_ifc_sha256", "IFC_COUPLED", "IFC file hash",
     "source .3dm SHA-256 + Speckle version id + referencedObject (bundle reference)", "MAPPED"),
    ("Transformer work_package_id", "def _t_work_package_id", "REUSABLE_WITH_ADAPTATION", "A3 package ids",
     "S1 proposed packages S1-WP-<storey>-<class>-Z01 (PROPOSED_NOT_APPROVED)", "MAPPED"),
    ("Transformer membership_fingerprint", "def _t_membership_fingerprint", "REUSABLE_WITH_ADAPTATION", "Fingerprint over IFC GlobalIds",
     "Fingerprint over application_ids / PMI IDs", "MAPPED"),
    ("Transformer model_version", "def _t_model_version", "REUSABLE_WITH_ADAPTATION", "Joins A3 label to scheduler model_version_id via IFC hash",
     "Speckle version id; no scheduler model_version_id exists because the scheduler imports IFC only", "MAPPED (scheduler side NOT_AVAILABLE)"),
    ("Transformer ifc_class", "def _t_ifc_class", "IFC_COUPLED", "IfcColumn/IfcBeam/IfcSlab -> COL/BEAM/SLAB",
     "PMI_CLASS custom metadata (COLUMN/BEAM/SLAB); speckle_type is generic BrepX", "MAPPED (CUSTOM_METADATA)"),
    ("Transformer storey_global_id", "def _t_storey_global_id", "IFC_COUPLED", "IfcBuildingStorey GlobalId",
     "PMI_STOREY custom metadata + collection path; bundle levels empty", "MAPPED (no native level)"),
    ("Transformer element_global_ids", "def _t_element_global_ids", "IFC_COUPLED", "IFC GlobalIds",
     "Speckle application_ids (Rhino GUIDs); IFC GlobalId not available and not fabricated", "MAPPED (no GlobalId)"),
    ("Transformer quantity_source", "def _t_quantity_source", "REUSABLE_WITH_ADAPTATION", "IFC Qto NetVolume record",
     "Connector-derived Brep volume (gross) + PMI-derived net volume (hypothetical rule)", "MAPPED"),
    ("Crosswalk to scheduler per-element candidates", "def build_crosswalk", "NOT_AVAILABLE_ON_SPECKLE_ROUTE",
     "Requires scheduler Stage 5.2A construction output, produced only from an IFC import (pmi_core.cli build-construction --input <ifc>)",
     "Only via an IFC conversion (see ifc_prototype) and only with scheduler-owner approval (A6.1 OD-C08)", "BLOCKED"),
    ("Engineering input template", "def build_template", "REUSABLE_PATTERN", "Quantity rows come from scheduler requirements of IFC imports",
     "S1 missing inputs listed per element (MISSING_ENGINEERING_INPUTS)", "PARTIAL"),
    ("Scheduling gates", "BLOCKERS", "UNCHANGED", "Scheduler fixture scope, approvals, missing inputs",
     "Identical: S1 data remains NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION", "NO-GO"),
]


def main():
    missing = [sym for _, sym, *_ in ROWS if sym not in A6_TEXT]
    if missing:
        raise SystemExit(f"A6 symbols not found: {missing}")
    out = HERE / "handover" / "S1_A6_Compatibility_Assessment.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["component", "a6_symbol", "a6_file", "assessment", "ifc_or_a3_coupling", "speckle_route_equivalent", "s1_status"])
        for c, sym, a, cpl, eq, st in ROWS:
            w.writerow([c, sym, "10_A6_Integration_Adapter_Design/adapter/a6_adapter.py", a, cpl, eq, st])
    print(len(ROWS), "rows; all A6 symbols verified")


if __name__ == "__main__":
    main()
