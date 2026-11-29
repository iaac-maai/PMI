# A6: Validation report and readiness decisions

## Readiness decisions

| # | Decision area | Decision | Basis |
|---|---|---|---|
| 1 | **Architectural identity transfer** | **CONDITIONAL GO** | All 9 package IDs and fingerprints, all 123 GlobalIds per version and all 4 source IFC hashes are carried and checked automatically. Conditions: Chloe confirms commit `d05e284`; the A3 grouping is still `PROPOSED_NOT_APPROVED` (EA-01..05); the carrier (`evidence_ref`, `activity_metadata`) is stored by the scheduler but not checked by it. |
| 2 | **Deterministic field transformation** | **GO** (isolated scope) | 8/8 A5-transformable fields implemented; every self-check is true in 36/36 package-versions; output is byte-identical on rebuild and across two independent A5 scheduler runs. Must be re-validated if a different scheduler commit is confirmed. |
| 3 | **Engineering data completeness** | **NO-GO** | 2,253 template rows, all empty; 0 of 615 scheduler candidate activities schedulable per version; 11 A4 decisions and 28 scheduler approvals pending. |
| 4 | **Scheduling execution authorisation** | **NO-GO** | The payload is `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`. The scheduler accepts only fixture scope, estimation and CPM are fixture-locked, and no approvals exist. A6 does not and cannot authorise execution. |

## Test run

Command, run from `10_A6_Integration_Adapter_Design/`:

```
python -I adapter/a6_build.py
python -I -m unittest discover -s tests -v
```

Result: **32 tests, OK** (`evidence/A6_test_run.log`).

| Area (brief) | Tests | Result |
|---|---|---|
| Complete coverage of 123 elements per version | `T1` (2) | 492/492 crosswalk and register rows. Each element maps to exactly 1 scheduler package; activity totals equal the scheduler's 615 per version; 0 schedulable. |
| Preservation of the 9 package identities | `T2` (5) | 9 IDs and fingerprints per version identical across A3, payload, crosswalk and sidecar; fingerprints recompute from GlobalIds; the A3 and scheduler groupings stay distinct; the transformer set equals the A5 matrix (8); every `verified*` flag is true; source hashes re-hashed from the frozen IFCs. |
| Quantity reconciliation | `T3` (4) | 492/492 element volumes equal the scheduler import (≤1e-6 m³). Package totals equal A3 (36/36). Package, class and total deltas equal the A3 revision register (39/39 rows). No template value is filled. |
| Cross-version GlobalId matching | `T4` (4) | The same 123 GlobalIds in V1-V4, with the A3 package stable for each. Scheduler element and package IDs differ in every revision and are marked not permanent. Revision classes equal A3 (V2: 48 direct / 72 indirect / 3 unchanged; V3: 3 / 120 / 0; V4: 72 / 0 / 51). Unchanged elements have zero delta. |
| Missing engineering input handling | `T5` (3) | Every A5 missing input is templated, except SC-01/SC-02 (scheduler code changes) and SC-10 (covered by approval rows). Quantity rows equal the scheduler's unavailable requirements (368 per version). State, evidence and provenance cells are empty. |
| Unsupported-field preservation | `T6` (3) | 18 non-transformed fields; 8 + 18 = 26 = A5 matrix. Sidecar values equal raw A3 for all 36 package-versions. The payload pins the sidecar by SHA-256. |
| Deterministic output | `T7` (2) | Rebuild is byte-identical and matches the published hashes; scheduler run 1 and run 2 give identical outputs. |
| Rejection of unauthorised scheduling execution | `T8` (5) | `export_for_scheduler` raises, including on a forged `authorized=true` payload. No `scope`, `fixture_exceptions`, durations, costs, resources, calendars or dependencies in the payload. All statuses are `PROPOSED_NOT_APPROVED` / `NOT_AUTHORIZED…`. No `pmi_core` or OR-Tools import. |
| Preservation of frozen source files | `T9` (4) | IFC V1-V4 and RVT V1-V3 equal the A3 manifest. The V4 RVT is the documented re-save, and its `.0003` backup and the preserved copy equal the frozen hash. A3, A4 and A5 outputs equal their own manifests. The snapshot of 73 files under `01`–`09` is unchanged during and after the build. |

## Quantity summary (verified IFC NetVolume, m³)

| Version | Total | Δ vs V1 | Revision classes |
|---|---:|---:|---|
| V1 | 274.848 | 0 | 123 reference |
| V2_Columns | 288.510 | +13.662 | 48 direct, 72 indirect, 3 unchanged |
| V3_Slab | 318.696 | +43.848 | 3 direct, 120 indirect |
| V4_Beams | 286.944 | +12.096 | 72 direct, 51 unchanged |

These are IFC facts carried through, not engineering-accepted quantities. The scheduler accepts IFC volume for 1/123 elements (A5).

## Gate status (from A5)

| Gate | A5 | A6 |
|---|---|---|
| G1 grouping approved | NOT_PASSED | NOT_PASSED |
| G2 taxonomy approved | NOT_PASSED | NOT_PASSED |
| G3 engineering quantities | NOT_PASSED | NOT_PASSED (template issued, empty) |
| G4 resource and calendar mappings | NOT_PASSED | NOT_PASSED |
| G5 provenance links | PARTIALLY_MET | PARTIALLY_MET: links are now built and checked automatically for every scheduler **candidate** activity (2,460). No approved or scheduled activities exist yet. |
| G6 revision handling | PARTIALLY_MET | PARTIALLY_MET: the cross-version identity register is complete; the re-baselining rule is not approved. |

## Other findings

- **V4 RVT:** a manual re-save at 17:16:30 with no journalled model command and `+0` model episodes. The original is recovered byte-exactly from `.0003` and preserved in `evidence/rvt_preserved/`. See `A6_Revit_Provenance_Report.md`.
- **Repository hashes:** 73 entries, 69 unique files. 17 match the committed bytes exactly; 52 match exactly after LF→CRLF; none match only after normalisation. This corrects A5's "67". See `A6_Repository_Reproducibility_Report.md`.
- **Volume precision:** the A3 element map rounds to 3 dp, which does not sum to A3 package totals (for example 13.552 vs 13.550). The adapter uses the 6-dp spatial register. A3 itself is unchanged.

## Restrictions observed

- The scheduler was not modified, imported or executed.
- No fixture flags were set, the approval register was not touched, and no approvals were granted.
- No IFC, RVT or A2-A5 evidence was changed.
- No durations, costs or quantities were created.
- No models were trained.
- Nothing was committed or pushed.
- A6 wrote only inside `10_A6_Integration_Adapter_Design/`.
