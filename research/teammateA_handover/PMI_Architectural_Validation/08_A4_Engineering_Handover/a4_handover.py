"""A4 engineering handover and scheduling contract alignment (PMI, Teammate A, Stage A4).

Read-only over the frozen IFC4/RVT models, Stage A2 audit and Stage A3 mapping.
Produces, in this folder:
  A4_Quantity_Reconciliation.md        V4 total concrete reconciliation (Task 1)
  A4_Scheduler_Compatibility_Matrix.csv field matrix vs scheduler contract (Task 3)
  A4_Engineering_Approval_Register.csv EA-01..EA-05 + proposed taxonomy extension (Task 4)
  A4_Teammate_B_Quantity_Handover.csv  package quantities for engineering review (Task 5)
  A4_Integration_Gates.md              downstream integration gate (Task 6) + handover check (Task 2)
  A4_Handover_Manifest.json            hashes, checks, decisions

No approvals are granted, no activities, durations, costs, crews, reinforcement
or formwork quantities are produced, and no scheduler code is modified.

Usage:  python -I a4_handover.py
        python -I -m pytest tests -q -p no:cacheprovider
"""
import csv
import hashlib
import io
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.dont_write_bytecode = True
import ifcopenshell  # noqa: E402
import ifcopenshell.util.unit as uu  # noqa: E402

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
RESEARCH = PROJECT.parent
A2 = PROJECT / "06_A2_IFC_Revision_Audit" / "reports"
A3 = PROJECT / "07_A3_Work_Package_Mapping"
VERSIONS = ["V1", "V2_Columns", "V3_Slab", "V4_Beams"]
REFERENCE = "V1"
IFC = {
    "V1": PROJECT / "01_Baseline_V1" / "PMI_Frame_V1_IFC4.ifc",
    "V2_Columns": PROJECT / "02_Revisions" / "V2_Columns" / "PMI_Frame_V2_Columns_IFC4.ifc",
    "V3_Slab": PROJECT / "02_Revisions" / "V3_Slab" / "PMI_Frame_V3_Slab_IFC4.ifc",
    "V4_Beams": PROJECT / "02_Revisions" / "V4_Beams" / "PMI_Frame_V4_Beams_IFC4.ifc",
}
RVT = {v: p.with_name(p.name.replace("_IFC4.ifc", ".rvt")) for v, p in IFC.items()}
A2_FILES = sorted(p.name for p in A2.iterdir() if p.is_file())
A3_FILES = sorted(p.name for p in A3.iterdir() if p.is_file())
A2_CODE = PROJECT / "06_A2_IFC_Revision_Audit"
STRUCTURAL = ["IfcColumn", "IfcBeam", "IfcSlab"]

# Task 1: value quoted in the A4 brief as "the earlier A2 summary".
BRIEF_V4_TOTAL = 287.544
TOL = 0.0005  # m3, matches the 3-decimal reporting precision

# Task 3: where the scheduler contract was searched for (read-only searches).
SCHEDULER_SEARCH = {
    "patterns": ["CpModel", "cp_model", "from ortools", "Stage 5.4B", "5.4B", "stage_5_4b"],
    "locations": [str(RESEARCH), str(Path.home() / "Documents"), str(Path.home() / "Downloads"),
                  str(Path.home() / "OneDrive"), "GitHub repositories of the signed-in gh account",
                  "all local branches and commits of researchstudio/PMI ai (origin iaac-maai/PMI)"],
    "result": "NOT_FOUND",
    "reported_location": {
        "machine": "Chloe's laptop (not this machine)",
        "repository": r"C:\Users\Chloe\PMI\PMI",
        "cp_sat_implementation": "research/implementation/stage5_4b/",
        "source": "user statement in the Stage A4 instructions",
        "exists_on_this_machine": False,
        "access_status": "PENDING_EXTERNAL_REPOSITORY_ACCESS"},
    "local_candidates_not_used": [
        {"path": str(RESEARCH / "PMI ai" / "scripts" / "schedule_engine.py"),
         "description": "PMI STEP 3 rule-based mapping + Critical Path Method engine; no CP-SAT, "
                        "no Stage 5.4B contract. Not the contract named in the brief, so not used."},
        {"path": str(RESEARCH / "PMI-main" / "PMI-main" / "scripts" / "schedule_engine.py"),
         "description": "Older copy of the same rule-based CPM engine. Not used."},
    ],
}

APPROVALS = [
    ("EA-01", "One construction zone per storey",
     "Each storey is one construction zone (Z01). No IfcZone/IfcSpace, pour breaks or construction "
     "joints exist in the IFC, and each storey has a single slab element.",
     "zone_id of all 9 packages", "A3 Section 2: IfcZone=0, IfcSpace=0; 1 IfcSlab per storey",
     "Packages must be split by an approved pour / zoning plan; per-element grid references in "
     "A3_Element_Spatial_Register.csv support re-zoning without re-extraction."),
    ("EA-02", "Columns assigned to the storey from which they rise",
     "Column packages follow IFC containment: columns contained in storey Sk (their base) form "
     "package A3-WP-Sk-COL-Z01 and span to Sk+1.",
     "3 column packages", "A3 spatial register: columns contained in Level 00/01/02",
     "Columns could be grouped with the storey they support; package ids and membership change."),
    ("EA-03", "Separate beam and slab packages",
     "Beams and slabs of the same storey are separate packages although they may be cast "
     "monolithically.", "3 beam + 3 slab packages", "A3 work package register",
     "Merge beam+slab per storey into one package; volumes add without overlap (net of joins)."),
    ("EA-04", "Net volumes and Revit join-overlap allocation",
     "Package volume = sum of Revit-exported NetVolume, net of joins: slab-column and slab-beam "
     "overlap is kept by the slab, column-beam overlap by the column.",
     "net_volume_m3 of all packages and revision deltas",
     "A2 Section 5 (dimension checks), A2 Section 4 (GrossVolume = NetVolume)",
     "Re-allocate overlap concrete (e.g. to column pours) by an approved rule; totals unchanged, "
     "package volumes change."),
    ("EA-05", "Trade assignment from the indicative taxonomy",
     "IfcColumn, IfcBeam, IfcSlab -> trade 'structure', phase 2 'Frame', from the PMI synthetic "
     "generator taxonomy, which is marked 'indicative, to be completed and versioned'.",
     "trade / phase of all packages", "DATA SETS/pmi_synth default_config.yaml + spec section 4.2",
     "Map to an approved classification (e.g. Uniclass) once chosen."),
]
TAXONOMY_EXTENSION = [
    ("TX-01", "formwork", "Erect formwork for the package's concrete elements.",
     "Formwork contact area per package (not in IFC; must come from engineering worksheets)."),
    ("TX-02", "reinforcement", "Fix reinforcement for the package's concrete elements.",
     "Reinforcement mass/ratio per package (not in IFC; engineering design required)."),
    ("TX-03", "inspection", "Pre-pour inspection / hold point before concreting.",
     "Inspection regime and hold points (engineering / QA decision)."),
    ("TX-04", "concreting", "Place concrete for the package.",
     "Net concrete volume (available: A3 NetVolume, subject to EA-04)."),
    ("TX-05", "curing", "Curing period after concreting.",
     "Curing requirement per element type and season (engineering specification)."),
    ("TX-06", "stripping", "Strip formwork / remove props.",
     "Stripping criteria (strength or time based; engineering specification)."),
]

PENDING = "PENDING_EXTERNAL_REPOSITORY_ACCESS"
CHLOE_REPO = SCHEDULER_SEARCH["reported_location"]["repository"]
CHLOE_IMPL = SCHEDULER_SEARCH["reported_location"]["cp_sat_implementation"]
ALLOWED_COMPAT = ["DIRECTLY_COMPATIBLE", "COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION",
                  "REQUIRES_TEAMMATE_B_ENGINEERING_INPUT", "REQUIRES_ENGINEERING_APPROVAL", "UNSUPPORTED"]

# A3 handover fields offered to the scheduler (json path, evidence class).
A3_FIELDS = [
    ("work_package_id", "versions.*.work_packages[].work_package_id", "PROPOSED_GROUPING"),
    ("id_status", "versions.*.work_packages[].id_status", "PROPOSED_GROUPING"),
    ("membership_fingerprint", "versions.*.work_packages[].membership_fingerprint", "PROPOSED_GROUPING"),
    ("model_version", "versions.<key>", "VERIFIED_IFC_FACT"),
    ("source_ifc_sha256", "inputs.<version>", "VERIFIED_IFC_FACT"),
    ("ifc_class", "verified_ifc_facts.ifc_class", "VERIFIED_IFC_FACT"),
    ("storey_name", "verified_ifc_facts.storey_name", "VERIFIED_IFC_FACT"),
    ("storey_global_id", "verified_ifc_facts.storey_global_id", "VERIFIED_IFC_FACT"),
    ("element_global_ids", "verified_ifc_facts.element_global_ids", "VERIFIED_IFC_FACT"),
    ("element_tags", "verified_ifc_facts.element_tags", "VERIFIED_IFC_FACT"),
    ("element_type_names", "verified_ifc_facts.element_type_names", "VERIFIED_IFC_FACT"),
    ("material_names", "verified_ifc_facts.material_names", "VERIFIED_IFC_FACT"),
    ("net_volume_m3", "verified_ifc_facts.net_volume_m3", "VERIFIED_IFC_FACT"),
    ("quantity_source", "verified_ifc_facts.quantity_source", "VERIFIED_IFC_FACT"),
    ("grid_refs", "derived_geometry.grid_refs", "DERIVED_GEOMETRY"),
    ("bbox_min_m / bbox_max_m", "derived_geometry.bbox_*", "DERIVED_GEOMETRY"),
    ("trade", "proposed_grouping.trade", "PROPOSED_GROUPING"),
    ("phase", "proposed_grouping.phase", "PROPOSED_GROUPING"),
    ("storey_code", "proposed_grouping.storey_code", "PROPOSED_GROUPING"),
    ("zone_id", "proposed_grouping.zone_id", "PROPOSED_GROUPING"),
    ("candidate_activity_categories", "proposed_grouping.candidate_activity_categories", "UNSUPPORTED_OR_MISSING"),
    ("revision_impact_type", "revision_impacts[].impact_type", "PROPOSED_GROUPING"),
    ("engineering_assumptions", "work_packages[].engineering_assumptions", "ENGINEERING_ASSUMPTION"),
    ("engineering_approval_status", "work_packages[].engineering_approval_status", "ENGINEERING_ASSUMPTION"),
    ("validation_warnings", "work_packages[].validation_warnings", "PROPOSED_GROUPING"),
    ("unsupported_or_missing", "work_packages[].unsupported_or_missing", "UNSUPPORTED_OR_MISSING"),
]


# --------------------------------------------------------------------------- helpers
def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for c in iter(lambda: fh.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def read_csv(p):
    with open(p, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def csv_text(rows, fields):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in fields})
    return buf.getvalue()


def r6(v):
    return None if v is None else round(float(v), 6)


def source_hashes():
    return {
        "ifc": {v: sha256(p) for v, p in IFC.items()},
        "rvt": {v: sha256(p) for v, p in RVT.items()},
        "a2": {n: sha256(A2 / n) for n in A2_FILES},
        "a2_code": {p.name: sha256(p) for p in sorted(A2_CODE.glob("*.py"))},
        "a3": {n: sha256(A3 / n) for n in A3_FILES},
        "scheduler_candidates": {c["path"]: sha256(c["path"])
                                 for c in SCHEDULER_SEARCH["local_candidates_not_used"] if Path(c["path"]).exists()},
    }


# --------------------------------------------------------------------------- task 1
def ifc_net_volumes(path):
    """GlobalId -> (class, NetVolume m3) recomputed from the frozen IFC."""
    f = ifcopenshell.open(str(path))
    vs = uu.calculate_unit_scale(f, "VOLUMEUNIT")
    out = {}
    for cls in STRUCTURAL:
        for el in f.by_type(cls):
            vol = None
            for rel in el.IsDefinedBy or []:
                q = rel.RelatingPropertyDefinition if rel.is_a("IfcRelDefinesByProperties") else None
                if q is not None and q.is_a("IfcElementQuantity"):
                    for x in q.Quantities:
                        if x.is_a("IfcQuantityVolume") and x.Name == "NetVolume":
                            vol = float(x.VolumeValue) * vs
            out[el.GlobalId] = (cls, vol)
    return out


def a2_md_totals(text):
    """V*-totals from the A2 validation report quantity table (Section 4)."""
    tot = defaultdict(float)
    for m in re.finditer(r"^\| (V1|V2_Columns|V3_Slab|V4_Beams) \| (IfcColumn|IfcBeam|IfcSlab) \| \d+ \| \d+ \| "
                         r"([0-9.]+) \|", text, re.M):
        tot[m.group(1)] += float(m.group(3))
    return dict(tot)


def reconcile(vols):
    """Totals per version from every source; classification of the brief value."""
    a2q = read_csv(A2 / "A2_Quantity_Delta_Report.csv")
    a2_csv = defaultdict(float)
    for r in a2q:
        if r["level"] == "class":
            a2_csv[r["comparison"].split("->")[1]] += float(r["authored_m3_revision"])
    a2_md = a2_md_totals((A2 / "A2_IFC_Revision_Validation.md").read_text(encoding="utf-8"))
    a3_pkg = defaultdict(float)
    for r in read_csv(A3 / "A3_Work_Package_Register.csv"):
        a3_pkg[r["version"]] += float(r["net_volume_m3"])
    a3_total = {r["comparison"].split("->")[1]: float(r["revision_net_volume_m3"])
                for r in read_csv(A3 / "A3_Revision_Impact_Register.csv") if r["level"] == "total"}
    a3_total[REFERENCE] = next(float(r["v1_net_volume_m3"]) for r in read_csv(A3 / "A3_Revision_Impact_Register.csv")
                               if r["level"] == "total")
    rows = []
    for v in VERSIONS:
        ifc_total = sum(x[1] for x in vols[v].values())
        rows.append({"version": v, "ifc_recomputed": r6(ifc_total), "a2_quantity_csv": r6(a2_csv[v]),
                     "a2_validation_md": r6(a2_md.get(v)), "a3_package_register": r6(a3_pkg[v]),
                     "a3_revision_register_total": r6(a3_total[v])})
    # where does the brief value occur in the frozen evidence?
    occurrences = []
    for d, names in ((A2, A2_FILES), (A3, A3_FILES)):
        for n in names:
            if "287.544" in (d / n).read_text(encoding="utf-8", errors="ignore"):
                occurrences.append(str(d / n))
    v4 = next(r for r in rows if r["version"] == "V4_Beams")
    sources_agree = all(abs(v4[k] - v4["ifc_recomputed"]) <= TOL for k in v4 if k != "version")
    if not sources_agree:
        verdict = "CALCULATION_DEFECT_OR_SOURCE_MISMATCH"
    elif occurrences:
        verdict = "INCONSISTENT_EVIDENCE"
    elif abs(BRIEF_V4_TOTAL - v4["ifc_recomputed"]) > TOL:
        verdict = "REPORTING_TRANSCRIPTION_ERROR"
    else:
        verdict = "NO_DISCREPANCY"
    return {"rows": rows, "brief_value": BRIEF_V4_TOTAL, "difference": r6(BRIEF_V4_TOTAL - v4["ifc_recomputed"]),
            "brief_value_found_in": occurrences, "sources_agree": sources_agree, "verdict": verdict,
            "reconciled_v4_total": v4["ifc_recomputed"]}


# --------------------------------------------------------------------------- task 2
REQUIRED = [
    ("stable_identity", lambda p, ctx: bool(p.get("work_package_id")) and p.get("id_status") in
     ("REFERENCE", "STABLE_SAME_MEMBERS_AS_V1") and bool(p.get("membership_fingerprint")), "package"),
    ("model_version", lambda p, ctx: "version" in p, "document:versions.<key>"),
    ("source_ifc_hash", lambda p, ctx: "source_ifc_sha256" in p, "document:inputs.<version>"),
    ("assigned_global_ids", lambda p, ctx: bool(p["verified_ifc_facts"].get("element_global_ids")), "package"),
    ("trade", lambda p, ctx: bool(p["proposed_grouping"].get("trade")), "package"),
    ("storey", lambda p, ctx: bool(p["verified_ifc_facts"].get("storey_name")), "package"),
    ("proposed_zone", lambda p, ctx: bool(p["proposed_grouping"].get("zone_id")), "package"),
    ("net_concrete_volume", lambda p, ctx: p["verified_ifc_facts"].get("net_volume_m3") is not None, "package"),
    ("revision_classification", lambda p, ctx: "impact_type" in p, "document:revision_impacts[]"),
    ("quantity_provenance", lambda p, ctx: bool(p["verified_ifc_facts"].get("quantity_source")), "package"),
    ("approval_status", lambda p, ctx: p.get("engineering_approval_status") == "PROPOSED_NOT_APPROVED", "package"),
    ("unsupported_or_missing", lambda p, ctx: bool(p.get("unsupported_or_missing")), "package"),
]


def validate_handover(doc, vols):
    """Per package and required field: IN_PACKAGE, RESOLVABLE_AT_DOCUMENT_LEVEL or MISSING.
    Also checks package totals against the IFC-recomputed element volumes."""
    rows, totals = [], []
    impacts = {(r["comparison"].split("->")[1], r["id"]): r for r in doc["revision_impacts"]
               if r["level"] == "package"}
    for ver in VERSIONS:
        for p in doc["versions"][ver]["work_packages"]:
            for name, test, where in REQUIRED:
                if test(p, doc):
                    status = "IN_PACKAGE"
                elif name == "model_version":
                    status = "RESOLVABLE_AT_DOCUMENT_LEVEL" if ver in doc["versions"] else "MISSING"
                elif name == "source_ifc_hash":
                    status = "RESOLVABLE_AT_DOCUMENT_LEVEL" if doc.get("inputs", {}).get(ver) else "MISSING"
                elif name == "revision_classification":
                    status = ("NOT_APPLICABLE_REFERENCE" if ver == REFERENCE else
                              "RESOLVABLE_AT_DOCUMENT_LEVEL" if (ver, p["work_package_id"]) in impacts
                              else "MISSING")
                else:
                    status = "MISSING"
                rows.append({"version": ver, "work_package_id": p["work_package_id"], "field": name,
                             "status": status, "location": where})
            gids = p["verified_ifc_facts"]["element_global_ids"]
            recomputed = sum(vols[ver][g][1] for g in gids)
            totals.append({"version": ver, "work_package_id": p["work_package_id"], "elements": len(gids),
                           "a3_net_volume_m3": p["verified_ifc_facts"]["net_volume_m3"],
                           "ifc_recomputed_m3": r6(recomputed),
                           "reconciled": abs(recomputed - p["verified_ifc_facts"]["net_volume_m3"]) <= 1e-6,
                           "all_elements_in_ifc": all(g in vols[ver] for g in gids)})
    return rows, totals


# --------------------------------------------------------------------------- tasks 3-5
def compatibility_rows(contract_available=False):
    rows = []
    for name, path, ev in A3_FIELDS:
        rows.append({
            "a3_field": name, "a3_location": path, "a3_evidence_class": ev,
            "scheduler_contract": "PMI CP-SAT scheduler, Stage 5.4B activity/resource contract",
            "scheduler_field": "", "compatibility_class": PENDING,
            "transformation": "",
            "notes": "Pending read access to %s (%s) on Chloe's laptop. No scheduler field is assumed "
                     "and no compatibility is implied until the actual contract and input schemas "
                     "are read." % (CHLOE_REPO, CHLOE_IMPL)})
    if contract_available:  # pragma: no cover - enabled only once the contract is supplied
        raise NotImplementedError("Implement against the actual contract file")
    return rows


def approval_rows():
    rows = []
    for aid, title, statement, affects, evidence, alternative in APPROVALS:
        rows.append({"id": aid, "type": "GROUPING_ASSUMPTION", "title": title, "statement": statement,
                     "affects": affects, "evidence": evidence, "alternative_if_rejected": alternative,
                     "required_inputs": "", "requested_reviewer_role": "PMI engineering lead / Teammate B",
                     "status": "PROPOSED_NOT_APPROVED", "reviewer": "", "decision": "", "decision_date": "",
                     "decision_reference": ""})
    for tid, cat, definition, needs in TAXONOMY_EXTENSION:
        rows.append({"id": tid, "type": "TAXONOMY_EXTENSION", "title": "Sub-activity category: %s" % cat,
                     "statement": "Add '%s' under trade 'structure' (phase 2 Frame): %s" % (cat, definition),
                     "affects": "activity generation from all 9 packages",
                     "evidence": "PMI taxonomy (DATA SETS/pmi_synth) defines trades only; no sub-activities",
                     "alternative_if_rejected": "Keep one activity per package (taxonomy rule) without sub-activities",
                     "required_inputs": needs, "requested_reviewer_role": "PMI engineering lead / scheduling lead",
                     "status": "PROPOSED_NOT_APPROVED", "reviewer": "", "decision": "", "decision_date": "",
                     "decision_reference": ""})
    return rows


APPROVAL_FIELDS = ["id", "type", "title", "statement", "affects", "evidence", "alternative_if_rejected",
                   "required_inputs", "requested_reviewer_role", "status", "reviewer", "decision",
                   "decision_date", "decision_reference"]
TEAMMATE_B_FIELDS = ["version", "work_package_id", "id_status", "storey_code", "storey_name", "ifc_class",
                     "element_count", "net_volume_m3", "v1_net_volume_m3", "change_vs_v1_m3", "change_status",
                     "direct_elements", "indirect_elements", "quantity_source", "source_ifc_sha256",
                     "quantity_warnings", "formwork_quantity", "reinforcement_quantity",
                     "required_engineering_decisions", "teammate_b_check_status", "teammate_b_notes",
                     "membership_fingerprint", "element_global_ids"]
COMPAT_FIELDS = ["a3_field", "a3_location", "a3_evidence_class", "scheduler_contract", "scheduler_field",
                 "compatibility_class", "transformation", "notes"]


def teammate_b_rows(doc):
    impacts = {(r["comparison"].split("->")[1], r["id"]): r for r in doc["revision_impacts"]
               if r["level"] == "package"}
    v1 = {p["work_package_id"]: p["verified_ifc_facts"]["net_volume_m3"]
          for p in doc["versions"][REFERENCE]["work_packages"]}
    rows = []
    for ver in VERSIONS:
        for p in doc["versions"][ver]["work_packages"]:
            f = p["verified_ifc_facts"]
            imp = impacts.get((ver, p["work_package_id"]))
            decisions = ["EA-01", "EA-03", "EA-04", "EA-05"] + (["EA-02"] if f["ifc_class"] == "IfcColumn" else [])
            decisions += [t[0] for t in TAXONOMY_EXTENSION]
            warnings = [w for w in p["validation_warnings"]]
            if imp and imp["impact_type"] == "INDIRECT_JOIN_GEOMETRY":
                warnings.append("VOLUME_CHANGED_BY_JOIN_GEOMETRY_NOT_BY_EDIT")
            rows.append({
                "version": ver, "work_package_id": p["work_package_id"], "id_status": p["id_status"],
                "storey_code": p["proposed_grouping"]["storey_code"], "storey_name": f["storey_name"],
                "ifc_class": f["ifc_class"], "element_count": len(f["element_global_ids"]),
                "net_volume_m3": f["net_volume_m3"], "v1_net_volume_m3": v1.get(p["work_package_id"]),
                "change_vs_v1_m3": (r6(f["net_volume_m3"] - v1[p["work_package_id"]])
                                    if p["work_package_id"] in v1 else None),
                "change_status": "REFERENCE" if ver == REFERENCE else (imp["impact_type"] if imp else "MISSING"),
                "direct_elements": "" if ver == REFERENCE else imp["direct_elements"],
                "indirect_elements": "" if ver == REFERENCE else imp["indirect_elements"],
                "quantity_source": f["quantity_source"], "source_ifc_sha256": doc["inputs"][ver],
                "quantity_warnings": "|".join(sorted(warnings)),
                "formwork_quantity": "MISSING_NOT_IN_IFC_REQUIRES_ENGINEERING_WORKSHEET",
                "reinforcement_quantity": "MISSING_NOT_IN_IFC_REQUIRES_ENGINEERING_DESIGN",
                "required_engineering_decisions": "|".join(sorted(decisions)),
                "teammate_b_check_status": "PENDING_REVIEW", "teammate_b_notes": "",
                "membership_fingerprint": p["membership_fingerprint"],
                "element_global_ids": "|".join(f["element_global_ids"])})
    return rows


# --------------------------------------------------------------------------- gates
def gates(handover_rows, totals, recon):
    missing = [r for r in handover_rows if r["status"] == "MISSING"]
    doc_level = sorted({r["field"] for r in handover_rows if r["status"] == "RESOLVABLE_AT_DOCUMENT_LEVEL"})
    return [
        ("G1", "Approved package grouping assumptions",
         "EA-01..EA-05 approved by the named engineering reviewer, with decision references recorded in "
         "A4_Engineering_Approval_Register.csv.", "NOT_PASSED",
         "All 5 assumptions are PROPOSED_NOT_APPROVED."),
        ("G2", "Approved sub-activity taxonomy",
         "TX-01..TX-06 approved and versioned (or explicitly rejected), with definitions and required "
         "inputs per category.", "NOT_PASSED",
         "PMI taxonomy defines trades only; TX-01..TX-06 are PROPOSED_NOT_APPROVED."),
        ("G3", "Verified engineering quantities",
         "Teammate B confirms package concrete volumes against engineering worksheets and supplies "
         "formwork and reinforcement quantities per package.", "NOT_PASSED",
         "Concrete volumes reconcile with the IFC (%d/%d packages), but Teammate B review is PENDING and "
         "formwork/reinforcement quantities are missing." % (sum(t["reconciled"] for t in totals), len(totals))),
        ("G4", "Valid resource and calendar mappings",
         "Each proposed activity maps to resources and a calendar defined by the scheduler's activity/"
         "resource contract (Stage 5.4B).", PENDING,
         "Scheduler repository is on Chloe's laptop (" + CHLOE_REPO + ", " + CHLOE_IMPL + "), not "
         "accessible from this machine; no field-level comparison "
         "was possible."),
        ("G5", "Provenance-preserving activity-to-GlobalId links",
         "Every activity carries its work_package_id, membership_fingerprint, model version, source IFC "
         "SHA-256 and element GlobalIds; links validated automatically.", "PARTIALLY_MET",
         "Package-level links exist for all 36 package versions (%d required-field gaps; %s resolvable only "
         "at document level). No activities exist yet." % (len(missing), ", ".join(doc_level) or "none")),
        ("G6", "Controlled handling of design revisions",
         "Revisions are matched by GlobalId with fingerprinted package membership; direct vs indirect "
         "changes are separated; a re-baselining rule for changed membership is approved.",
         "PARTIALLY_MET",
         "Matching, fingerprints and direct/indirect classification are in place (A2/A3). The rule for "
         "membership changes and identity changes across independently authored models is not approved "
         "or tested."),
    ]


# --------------------------------------------------------------------------- render
def render_reconciliation(recon, hashes):
    L = ["# A4 - Quantity Reconciliation (V4 total concrete)", ""]
    w = L.append
    w("Correction record **A4-C01** (versioned; frozen A2/A3 evidence not modified).")
    w("")
    w("## Question")
    w("")
    w("The A4 brief quotes V4 total concrete as **%.3f m3** (\"earlier A2 summary\"); A3 reports "
      "**286.944 m3**." % recon["brief_value"])
    w("")
    w("## Totals by source (m3)")
    w("")
    w("| Version | Recomputed from frozen IFC4 (sum of NetVolume) | A2 Quantity Delta CSV | A2 Validation report | A3 Work Package Register | A3 Revision Impact Register |")
    w("|---|---|---|---|---|---|")
    for r in recon["rows"]:
        w("| %s | %.3f | %.3f | %.3f | %.3f | %.3f |" % (r["version"], r["ifc_recomputed"], r["a2_quantity_csv"],
                                                    r["a2_validation_md"], r["a3_package_register"],
                                                    r["a3_revision_register_total"]))
    w("")
    w("## Evidence")
    w("")
    w("- V4 IFC4 file: `%s`, SHA-256 `%s`." % (IFC["V4_Beams"], hashes["ifc"]["V4_Beams"]))
    w("- Same SHA-256 recorded in `A2_Input_Manifest.json` and `A3_Input_Manifest.json`: %s." % recon["hash_match"])
    w("- V4 class totals: columns 26.016 + beams 66.528 + slabs 194.400 = 286.944 m3 (A2 and A3).")
    w("- All five sources agree within %.4f m3: **%s**." % (TOL, recon["sources_agree"]))
    w("- The value %.3f occurs in the frozen A2/A3 evidence files: **%s**." % (
        recon["brief_value"], ", ".join(recon["brief_value_found_in"]) or "no (searched all A2 and A3 files)"))
    w("- Difference brief - recomputed: %+.3f m3." % recon["difference"])
    w("")
    w("## Classification")
    w("")
    w("**%s.**" % recon["verdict"])
    w("")
    if recon["verdict"] == "REPORTING_TRANSCRIPTION_ERROR":
        w("- Not a source-version mismatch: the IFC hash is identical in A2, A3 and now A4.")
        w("- Not a calculation defect: the independent recomputation from the IFC equals every report.")
        w("- The 287.544 m3 figure does not exist in any A2 or A3 deliverable; it entered in the "
          "brief's summary.")
    w("")
    w("## Correction")
    w("")
    w("| Id | Item | Incorrect value | Corrected value | Applies to | Frozen evidence changed |")
    w("|---|---|---|---|---|---|")
    w("| A4-C01 | V4_Beams total net concrete (IfcColumn + IfcBeam + IfcSlab) | %.3f m3 | **%.3f m3** | "
      "A4 brief / stage summaries | No |" % (recon["brief_value"], recon["reconciled_v4_total"]))
    w("")
    return "\n".join(L) + "\n"


def render_gates(gate_rows, handover_rows, totals, compat, recon, decision):
    L = ["# A4 - Downstream Integration Gates", ""]
    w = L.append
    w("Structural validity of the JSON handover is **not** a gate pass. A gate passes only when its "
      "criterion is met with recorded evidence and, where stated, a named approval.")
    w("")
    w("## Gate status")
    w("")
    w("| Gate | Condition | Pass criterion | Status | Evidence |")
    w("|---|---|---|---|---|")
    for g in gate_rows:
        w("| %s | %s | %s | **%s** | %s |" % g)
    w("")
    w("Gates passed: **%d / %d**. Integration gate overall: **%s**." % (
        sum(g[3] == "PASSED" for g in gate_rows), len(gate_rows),
        "PASSED" if all(g[3] == "PASSED" for g in gate_rows) else "NOT PASSED"))
    w("")
    w("## A3 handover validation (Task 2)")
    w("")
    by_field = defaultdict(lambda: defaultdict(int))
    for r in handover_rows:
        by_field[r["field"]][r["status"]] += 1
    statuses = ["IN_PACKAGE", "RESOLVABLE_AT_DOCUMENT_LEVEL", "NOT_APPLICABLE_REFERENCE", "MISSING"]
    w("36 package versions (9 packages x 4 models).")
    w("")
    w("| Required field | " + " | ".join(statuses) + " |")
    w("|---|" + "---|" * len(statuses))
    for name, _t, _w in REQUIRED:
        w("| %s | " % name + " | ".join(str(by_field[name].get(s, 0)) for s in statuses) + " |")
    w("")
    w("- `model_version`, `source_ifc_hash` and `revision_classification` are not inside each package "
      "object: they are keyed at document level (`versions.<version>`, `inputs.<version>`, "
      "`revision_impacts[]`). A consumer must join them deterministically; "
      "`A4_Teammate_B_Quantity_Handover.csv` does this join explicitly per package.")
    w("- Package totals reconciled with the IFC-recomputed element NetVolumes: **%d / %d**; every "
      "assigned GlobalId exists in its IFC: **%s**." % (sum(t["reconciled"] for t in totals), len(totals),
                                                       all(t["all_elements_in_ifc"] for t in totals)))
    w("")
    w("## Scheduler contract comparison (Task 3)")
    w("")
    loc = SCHEDULER_SEARCH["reported_location"]
    w("**Status: `%s`.**" % PENDING)
    w("")
    w("- Reported location: `%s`, CP-SAT implementation under `%s`, on %s (%s). Present on this "
      "machine: %s." % (loc["repository"], loc["cp_sat_implementation"], loc["machine"], loc["source"],
                        loc["exists_on_this_machine"]))
    w("")
    w("Earlier local search (before the location was known):")
    w("")
    w("")
    w("- Searched for: %s." % ", ".join("`%s`" % p for p in SCHEDULER_SEARCH["patterns"]))
    w("- Locations: %s." % "; ".join(SCHEDULER_SEARCH["locations"]))
    w("- Result: no CP-SAT scheduler code and no Stage 5.4B activity/resource contract found.")
    for c in SCHEDULER_SEARCH["local_candidates_not_used"]:
        w("- Found but not used: `%s` - %s" % (c["path"], c["description"]))
    w("- `A4_Scheduler_Compatibility_Matrix.csv` lists the %d A3 fields with class "
      "`%s`; counts per allowed class are all 0: %s." % (
          len(compat), PENDING, ", ".join("%s=0" % c for c in ALLOWED_COMPAT)))
    w("- No scheduler fields are invented and no compatibility is assumed.")
    w("- Needed to proceed: read access to that repository (a copy or clone with its commit hash), "
      "including `%s`, its activity/resource contract and input schemas. The matrix will then be "
      "filled field by field with file references." % CHLOE_IMPL)
    w("")
    w("## Decision")
    w("")
    for k, v in decision.items():
        w("- **%s**: %s" % (k, v))
    w("")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- build
def build(out_dir=HERE):
    out_dir = Path(out_dir)
    before = source_hashes()
    a2m = json.loads((A2 / "A2_Input_Manifest.json").read_text(encoding="utf-8"))
    a3m = json.loads((A3 / "A3_Input_Manifest.json").read_text(encoding="utf-8"))
    hash_match = all(a2m["inputs"][v]["sha256"] == before["ifc"][v] == a3m["inputs"]["ifc"][v]["sha256"]
                     for v in VERSIONS)
    doc = json.loads((A3 / "A3_Scheduling_Handover.json").read_text(encoding="utf-8"))
    vols = {v: ifc_net_volumes(IFC[v]) for v in VERSIONS}

    recon = reconcile(vols)
    recon["hash_match"] = hash_match
    if not hash_match:
        recon["verdict"] = "SOURCE_VERSION_MISMATCH"
    handover_rows, totals = validate_handover(doc, vols)
    compat = compatibility_rows()
    approvals = approval_rows()
    tb = teammate_b_rows(doc)
    gate_rows = gates(handover_rows, totals, recon)
    decision = {
        "Reconciled V4 total": "%.3f m3 (%s)" % (recon["reconciled_v4_total"], recon["verdict"]),
        "Teammate B quantity handover": ("READY_FOR_REVIEW" if all(t["reconciled"] for t in totals)
                                         else "NOT_READY"),
        "Engineering approvals outstanding": "%d (EA-01..EA-05, TX-01..TX-06)" % len(approvals),
        "Scheduler compatibility": PENDING,
        "Scheduling integration gate": "NOT PASSED (G1-G3 not passed, G4 %s, G5-G6 partial)" % PENDING,
        "Overall": ("CONDITIONAL GO for engineering review handover; NO-GO for scheduling integration"
                    if all(t["reconciled"] for t in totals) and recon["sources_agree"] else "NO-GO"),
    }
    files = {
        "A4_Quantity_Reconciliation.md": render_reconciliation(recon, before),
        "A4_Scheduler_Compatibility_Matrix.csv": csv_text(compat, COMPAT_FIELDS),
        "A4_Engineering_Approval_Register.csv": csv_text(approvals, APPROVAL_FIELDS),
        "A4_Teammate_B_Quantity_Handover.csv": csv_text(tb, TEAMMATE_B_FIELDS),
        "A4_Integration_Gates.md": render_gates(gate_rows, handover_rows, totals, compat, recon, decision),
    }
    for n, t in files.items():
        (out_dir / n).write_text(t, encoding="utf-8", newline="\n")
    after = source_hashes()
    manifest = {
        "stage": "PMI Teammate A - A4 engineering handover and scheduling contract alignment",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "tool": "a4_handover.py", "python": sys.version.split()[0], "ifcopenshell": ifcopenshell.version,
        "sources": before, "sources_unchanged_after_run": after == before,
        "ifc_hash_identical_in_a2_a3_a4": hash_match,
        "reconciliation": {k: recon[k] for k in ("brief_value", "reconciled_v4_total", "difference",
                                                 "verdict", "sources_agree", "brief_value_found_in")},
        "handover_validation": {
            "package_versions": len(totals), "totals_reconciled": sum(t["reconciled"] for t in totals),
            "field_status_counts": {s: sum(r["status"] == s for r in handover_rows)
                                    for s in sorted({r["status"] for r in handover_rows})}},
        "scheduler_search": SCHEDULER_SEARCH,
        "compatibility_counts": {c: sum(r["compatibility_class"] == c for r in compat)
                                 for c in ALLOWED_COMPAT + [PENDING]},
        "approvals": {"total": len(approvals),
                      "status_counts": {"PROPOSED_NOT_APPROVED": sum(a["status"] == "PROPOSED_NOT_APPROVED"
                                                                     for a in approvals)}},
        "gates": {g[0]: g[3] for g in gate_rows},
        "decision": decision,
        "outputs": {n: hashlib.sha256(t.encode("utf-8")).hexdigest() for n, t in sorted(files.items())},
    }
    (out_dir / "A4_Handover_Manifest.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                                       encoding="utf-8", newline="\n")
    if after != before:
        raise SystemExit("SOURCE FILES CHANGED DURING THE RUN")
    return {"recon": recon, "handover_rows": handover_rows, "totals": totals, "compat": compat,
            "approvals": approvals, "teammate_b": tb, "gates": gate_rows, "decision": decision,
            "manifest": manifest, "doc": doc, "vols": vols}


if __name__ == "__main__":
    c = build(HERE)
    print("V4 reconciled:", c["recon"]["reconciled_v4_total"], c["recon"]["verdict"])
    print("handover totals reconciled: %d/%d" % (sum(t["reconciled"] for t in c["totals"]), len(c["totals"])))
    print("field status:", c["manifest"]["handover_validation"]["field_status_counts"])
    print("gates:", c["manifest"]["gates"])
    print("sources unchanged:", c["manifest"]["sources_unchanged_after_run"])
