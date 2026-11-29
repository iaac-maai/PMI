# A4 - Downstream Integration Gates

Structural validity of the JSON handover is **not** a gate pass. A gate passes only when its criterion is met with recorded evidence and, where stated, a named approval.

## Gate status

| Gate | Condition | Pass criterion | Status | Evidence |
|---|---|---|---|---|
| G1 | Approved package grouping assumptions | EA-01..EA-05 approved by the named engineering reviewer, with decision references recorded in A4_Engineering_Approval_Register.csv. | **NOT_PASSED** | All 5 assumptions are PROPOSED_NOT_APPROVED. |
| G2 | Approved sub-activity taxonomy | TX-01..TX-06 approved and versioned (or explicitly rejected), with definitions and required inputs per category. | **NOT_PASSED** | PMI taxonomy defines trades only; TX-01..TX-06 are PROPOSED_NOT_APPROVED. |
| G3 | Verified engineering quantities | Teammate B confirms package concrete volumes against engineering worksheets and supplies formwork and reinforcement quantities per package. | **NOT_PASSED** | Concrete volumes reconcile with the IFC (36/36 packages), but Teammate B review is PENDING and formwork/reinforcement quantities are missing. |
| G4 | Valid resource and calendar mappings | Each proposed activity maps to resources and a calendar defined by the scheduler's activity/resource contract (Stage 5.4B). | **PENDING_EXTERNAL_REPOSITORY_ACCESS** | Scheduler repository is on Chloe's laptop (C:\Users\Chloe\PMI\PMI, research/implementation/stage5_4b/), not accessible from this machine; no field-level comparison was possible. |
| G5 | Provenance-preserving activity-to-GlobalId links | Every activity carries its work_package_id, membership_fingerprint, model version, source IFC SHA-256 and element GlobalIds; links validated automatically. | **PARTIALLY_MET** | Package-level links exist for all 36 package versions (0 required-field gaps; model_version, revision_classification, source_ifc_hash resolvable only at document level). No activities exist yet. |
| G6 | Controlled handling of design revisions | Revisions are matched by GlobalId with fingerprinted package membership; direct vs indirect changes are separated; a re-baselining rule for changed membership is approved. | **PARTIALLY_MET** | Matching, fingerprints and direct/indirect classification are in place (A2/A3). The rule for membership changes and identity changes across independently authored models is not approved or tested. |

Gates passed: **0 / 6**. Integration gate overall: **NOT PASSED**.

## A3 handover validation (Task 2)

36 package versions (9 packages x 4 models).

| Required field | IN_PACKAGE | RESOLVABLE_AT_DOCUMENT_LEVEL | NOT_APPLICABLE_REFERENCE | MISSING |
|---|---|---|---|---|
| stable_identity | 36 | 0 | 0 | 0 |
| model_version | 0 | 36 | 0 | 0 |
| source_ifc_hash | 0 | 36 | 0 | 0 |
| assigned_global_ids | 36 | 0 | 0 | 0 |
| trade | 36 | 0 | 0 | 0 |
| storey | 36 | 0 | 0 | 0 |
| proposed_zone | 36 | 0 | 0 | 0 |
| net_concrete_volume | 36 | 0 | 0 | 0 |
| revision_classification | 0 | 27 | 9 | 0 |
| quantity_provenance | 36 | 0 | 0 | 0 |
| approval_status | 36 | 0 | 0 | 0 |
| unsupported_or_missing | 36 | 0 | 0 | 0 |

- `model_version`, `source_ifc_hash` and `revision_classification` are not inside each package object: they are keyed at document level (`versions.<version>`, `inputs.<version>`, `revision_impacts[]`). A consumer must join them deterministically; `A4_Teammate_B_Quantity_Handover.csv` does this join explicitly per package.
- Package totals reconciled with the IFC-recomputed element NetVolumes: **36 / 36**; every assigned GlobalId exists in its IFC: **True**.

## Scheduler contract comparison (Task 3)

**Status: `PENDING_EXTERNAL_REPOSITORY_ACCESS`.**

- Reported location: `C:\Users\Chloe\PMI\PMI`, CP-SAT implementation under `research/implementation/stage5_4b/`, on Chloe's laptop (not this machine) (user statement in the Stage A4 instructions). Present on this machine: False.

Earlier local search (before the location was known):


- Searched for: `CpModel`, `cp_model`, `from ortools`, `Stage 5.4B`, `5.4B`, `stage_5_4b`.
- Locations: C:\Users\ahmed\OneDrive\Desktop\researchstudio; C:\Users\ahmed\Documents; C:\Users\ahmed\Downloads; C:\Users\ahmed\OneDrive; GitHub repositories of the signed-in gh account; all local branches and commits of researchstudio/PMI ai (origin iaac-maai/PMI).
- Result: no CP-SAT scheduler code and no Stage 5.4B activity/resource contract found.
- Found but not used: `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI ai\scripts\schedule_engine.py` - PMI STEP 3 rule-based mapping + Critical Path Method engine; no CP-SAT, no Stage 5.4B contract. Not the contract named in the brief, so not used.
- Found but not used: `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI-main\PMI-main\scripts\schedule_engine.py` - Older copy of the same rule-based CPM engine. Not used.
- `A4_Scheduler_Compatibility_Matrix.csv` lists the 26 A3 fields with class `PENDING_EXTERNAL_REPOSITORY_ACCESS`; counts per allowed class are all 0: DIRECTLY_COMPATIBLE=0, COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION=0, REQUIRES_TEAMMATE_B_ENGINEERING_INPUT=0, REQUIRES_ENGINEERING_APPROVAL=0, UNSUPPORTED=0.
- No scheduler fields are invented and no compatibility is assumed.
- Needed to proceed: read access to that repository (a copy or clone with its commit hash), including `research/implementation/stage5_4b/`, its activity/resource contract and input schemas. The matrix will then be filled field by field with file references.

## Decision

- **Reconciled V4 total**: 286.944 m3 (REPORTING_TRANSCRIPTION_ERROR)
- **Teammate B quantity handover**: READY_FOR_REVIEW
- **Engineering approvals outstanding**: 11 (EA-01..EA-05, TX-01..TX-06)
- **Scheduler compatibility**: PENDING_EXTERNAL_REPOSITORY_ACCESS
- **Scheduling integration gate**: NOT PASSED (G1-G3 not passed, G4 PENDING_EXTERNAL_REPOSITORY_ACCESS, G5-G6 partial)
- **Overall**: CONDITIONAL GO for engineering review handover; NO-GO for scheduling integration

