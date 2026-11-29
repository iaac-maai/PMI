# PMI S3: Architectural handover and scheduler-integration transfer

**For:** Chloe (project lead), Agent 1 (scheduler) and Nandini (engineering).
**From:** Ahmed.
**Date:** 2026-11-29. Final demonstration: 3 December 2026.

**Model:**
- PMI-Speckle-Structural-Test-01: nine elements (C01–C04, B01–B04, S01).
- Speckle `https://app.speckle.systems`, project `ee5d87be2f`, model `a23d927f70`.
- **V1** `dc8f18a010` (gross 14.032 / net 12.320 m³); **V2** `42e005c4d4` (gross 15.292 / net 13.510 m³).

**Status:** a controlled architectural interoperability result. **It is not an engineering approval or a scheduling approval.**
- Every engineering value is HYPOTHETICAL / NOT_APPROVED.
- The data is `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`.
- **Transfer readiness ≠ scheduling authorization** (see `S3_Integration_Readiness_Report.md`).

## Start here

| Reader | Read first |
|---|---|
| Chloe | `S3_Integration_Readiness_Report.md`, then the decision column of `S3_Scheduler_Compatibility_Gap_Analysis.csv` |
| Agent 1 | `S3_Agent1_Contract_Request.md`, `S3_Shared_Input_Contract.md` / `.json`, `S3_Identity_Crosswalk.csv` |
| Nandini | `S3_Nandini_Engineering_Input_Request.md` / `.csv` |

## Deliverables

| # | Deliverable | Path |
|---|---|---|
| 1 | Complete original S1 handover: 7 files + cover note, byte-exact | `source/12_S1_Speckle_Interoperability/handover/`:<ul><li>`S1_Live_Speckle_Model_Manifest.json`</li><li>`S1_Element_Identity_Crosswalk.csv`</li><li>`S1_Element_Property_Mapping.csv`</li><li>`S1_V1_V2_Comparison.csv`</li><li>`S1_Quantity_Reconciliation.csv`</li><li>`S1_Engineering_Configuration.json`</li><li>`S1_A6_Compatibility_Assessment.csv`</li><li>`S1_Nandini_Handover.md`</li></ul> |
| 2 | Existing engineering configuration. This is the **architectural template, not Nandini's configuration** | `source/12_S1_…/handover/S1_Engineering_Configuration.json` |
| 3 | V1 and V2 IFC4 prototypes, exact | `source/12_S1_…/ifc_prototype/S1_V1_prototype_IFC4.ifc`, `S1_V2_prototype_IFC4.ifc` |
| 4 | IFC conversion script and validation reports | <ul><li>`source/12_S1_…/scripts/s1_ifc_prototype.py`</li><li>`…/ifc_prototype/S1_IFC_Prototype_Audit.json` (original)</li><li>`S3_IFC_Prototype_Register.json` / `.md`</li><li>`evidence/S3_IFC_Reproduction_Check.json`</li></ul> |
| 5 | Identity crosswalk, 9 elements × 2 versions | `S3_Identity_Crosswalk.csv` / `.json` |
| 6 | Quantity reconciliation | <ul><li>`S3_Quantity_Reconciliation.csv`</li><li>`source/12_S1_…/handover/S1_Quantity_Reconciliation.csv`</li><li>`source/12_S1_…/reference/`</li></ul> |
| 7 | Proposed shared input contract | `S3_Shared_Input_Contract.json` / `.md` |
| 8 | Scheduler compatibility gap analysis | <ul><li>`S3_Scheduler_Compatibility_Gap_Analysis.csv`</li><li>`evidence/S3_Static_Qualification_Predicates.json`</li><li>`evidence/S3_Agent1_Source_Inspection.json`</li></ul> |
| 9 | Viewer verification protocol and evidence | <ul><li>`S3_Viewer_Verification_Protocol.md`</li><li>`evidence/viewer_verification/`: **no evidence yet**, template only</li><li>`source/13_S2_…/S2_Viewer_Selection_Results.md`</li></ul> |
| 10 | S1/S2 implementation and launch instructions | <ul><li>`S3_Launch_Instructions.md`</li><li>`source/12_S1_…/scripts/`, `source/13_S2_…/src/`, `web/`, `README.md`</li></ul> |
| 11 | Dependencies and environment | <ul><li>`requirements-s3-lock.txt` (complete)</li><li>`source/12_S1_…/audit/S1_Environment_Audit.md`</li><li>`…/audit/requirements-lock.txt` (original; lacks `rhino3dm`)</li></ul> |
| 12 | SHA-256 manifest | `S3_SHA256_Manifest.json`, `SHA256SUMS.txt` |
| 13 | Transfer README | this file |
| 14 | Integration readiness report | `S3_Integration_Readiness_Report.md` |
| 15 | ZIP archive | `_transfer/PMI_S3_Integration_Handover_20261129.zip` (+ `.sha256`). The ZIP contains everything except `_transfer/` |

**Also included:**
- A6 adapter `source/10_A6_Integration_Adapter_Design/adapter/a6_adapter.py`, referenced by the S1 A6 assessment; unchanged copy.
- S2 demo, complete: `source/13_S2_Interactive_Demo/`, with cached and live snapshots.
- S1 and S2 test logs from the package copy: `evidence/test_runs/`.
- Copy verification: `evidence/S3_Source_Copy_Verification.json`.

## Identity rules (summary)

| Category | Identifiers | Notes |
|---|---|---|
| **Stable source** | PMI ID, Rhino object GUID, Speckle `application_id` (= Rhino GUID) | 9/9 stable from V1 to V2 |
| **Derived** | IFC GlobalId = `compress(UUID(application_id).hex)` | Prototype only; stable for elements. **Storey GlobalIds differ from V1 to V2** |
| **Regenerated** | Embedded `.3dm` object ID | Changes on every publish; never an identity |
| **Version-scoped** | Version ID, `<version>:<application_id>` | |
| **Not available** | Separate Speckle element ID | Bundle objects have only `application_id` |
| **Unverified** | Viewer-selectable object ID | |

## Verification

```powershell
python tools\s3_verify.py                                        # unpacked folder vs manifest
python tools\s3_verify.py --zip _transfer\PMI_S3_Integration_Handover_20261129.zip
python tools\s3_verify.py --restore-read-only                    # once, after unzipping (see below)
```

**After unzipping.** Unzipping drops the read-only flag on the two frozen S1 sources (the V1 `.3dm` and `authored_V1.frozen.json`). Run `--restore-read-only` once, or S1's frozen-source test reports 11/12. This was tested: from an extracted copy, the result is 12/12 S1 and 14/14 S2 after the restore.

**Excluded:**
- tokens and credentials (none were ever written; the S1/S2 suites and an S3 scan checked against the live token in memory);
- `.env` files;
- virtual environments;
- `__pycache__`;
- Rhino lock files (none present);
- the large A1–A6.1 Revit/IFC data, which is unrelated to the nine-element model and frozen in place.

## Boundaries kept

- No scheduler was developed, run or modified.
- Agent 1's code was read through `git archive` only.
- **A1–A6.1, S1 and S2 originals are unchanged** (`evidence/S3_Originals_Unchanged_Check.txt`).
- The Speckle version history and project visibility are untouched.
- No API writes.
- Nothing was committed or pushed.
- No message has been sent to any teammate.
