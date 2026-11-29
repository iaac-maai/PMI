# PMI S4: Computational IFC, viewer integration and visualization

**For:** Chloe, Agent 1 and Nandini.
**From:** Ahmed.
**Date:** 2026-11-29.

**Model:** nine-element S1 model, Speckle `ee5d87be2f` / `a23d927f70`, V1 `dc8f18a010`, V2 `42e005c4d4`.

**Status:**
- **HYPOTHETICAL** computational geometry, allocation SLAB > COLUMN > BEAM (Option A, authorized by Chloe for compatibility testing).
- **Not engineering-approved.**
- All 88 approvals and AP-TOL remain PENDING.
- No scheduling was run.

## Results

| | V1 | V2 |
|---|---|---|
| Computational IFC4 | `ifc/S4_V1_computational_IFC4.ifc` | `ifc/S4_V2_computational_IFC4.ifc` |
| SHA-256 | `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` | `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` |
| Volume | 14.032 → **12.320 m³** | 15.292 → **13.510 m³** |
| Intersections / union change | 0 / 0 | 0 / 0 |
| Schema / EXPRESS | 0 / 0 | 0 / 0 |
| Engine compatibility | geometry OK; storey, material, specification and registration block | additionally **non-convex columns** and **bbox guard** |

**Start here:** `S4_Readiness_Report.md`.

## Deliverables

| # | Deliverable | Path |
|---|---|---|
| 1–2 | Computational IFC4 V1, V2 | `ifc/` |
| 3 | Reproducible transformation scripts | `tools/s4_geometry.py` (build), `tools/s4_validate.py` (independent validation), `tools/s4_run_all.py` (everything) |
| 4 | Updated identity crosswalk | `reports/S4_Identity_Crosswalk.csv` |
| 5 | Element geometry and quantity reconciliation | `reports/S4_Element_Quantity_Reconciliation.csv` |
| 6 | Pairwise intersection validation | `reports/S4_Pairwise_Intersection_Report.csv`, `reports/S4_Geometry_Validation_Report.json` |
| 7 | Geometry and topology transformation report | `reports/S4_Geometry_Topology_Transformation_Report.md`, `reports/S4_Geometry_Transformation_Data.json` |
| 8 | Face and contact-surface register | `nandini/S4_Face_Register.csv`, `S4_Contact_Surface_Register.csv`, `S4_Face_Contact_Register.json` |
| 9 | Nandini engineering geometry handover | <ul><li>`nandini/S4_Nandini_Geometry_Handover.md`</li><li>`S4_Element_Geometry_Summary.csv`</li><li>`diagrams/`</li><li>`MESSAGE_TO_NANDINI.txt` (draft, **not sent**)</li></ul> |
| 10 | Official viewer verification protocol and evidence | `viewer/S4_Viewer_Verification_Protocol.md`, `viewer/S4_Viewer_Verification_Results.csv` (18 rows, NOT_RUN), `viewer/evidence/` (**empty**) |
| 11 | Programmatic viewer capability assessment | `viewer/S4_Programmatic_Viewer_Capability_Assessment.md` |
| 12 | Updated S2-derived application | `app/`. Provenance: `app/S4_APP_PROVENANCE.json`, `app/S4_APP_MODIFICATIONS.json` |
| 13 | Scheduling-output adapter | `app/src/s4_schedule_adapter.py`, `app/data/schedules/README.md` |
| 14 | Agent 1 integration instructions | `agent1/S4_Agent1_Integration_Contract.md`, `reports/S4_Scheduler_Compatibility.md` |
| 15 | Test reports | `reports/S4_Test_Report.md`, `reports/test_runs/` |
| 16 | Blockers and readiness | `S4_Readiness_Report.md` |
| 17 | SHA-256 manifest | `S4_SHA256_Manifest.json`, `SHA256SUMS.txt` |
| 18 | Verified transfer ZIP | `_transfer/PMI_S4_Computational_IFC_20261129.zip` (+ `.sha256`) |

**Launch and dependencies:**
- `S4_Launch_Instructions.md`
- `requirements-s4-lock.txt` (main environment, unchanged from S3)
- `requirements-s4-express-lock.txt` (optional EXPRESS validation)

**Inputs:** `inputs/` holds byte-exact copies of the accepted S1 prototypes, plus `S4_Input_Provenance.json`.

## Identifier rules

These identifiers are never interchangeable:
- **PMI ID, Rhino GUID, Speckle `application_id`:** stable source identifiers.
- **IFC GlobalId:** DERIVED from `application_id`, preserved from the accepted prototypes.
- **Speckle element ID:** not available in bundles.
- **Official viewer object ID:** UNVERIFIED.
- **Construction package ID and schedule activity ID:** not available until authorized engine output exists.

## Preserved

- A1–A6.1, S1, S2 and S3 evidence are unchanged (`reports/S4_Originals_Unchanged_Check.txt`).
- The Rhino models, accepted IFC prototypes and published Speckle versions are untouched.
- Both storeys.
- C30/37.
- No Speckle publication.
- No commit or push.
