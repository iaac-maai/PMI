# Final architectural readiness report (A6.1)

## Decision

| Question | Decision |
|---|---|
| **Architectural handover readiness** | **GO.** The handover package is complete, hash-verified, reproducible and documented. It is ready to be handed to Chloe, the scheduling agents and Teammate B. |
| **Scheduling execution readiness** | **NO-GO.** The candidate payload is `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`. The scheduler's real-project gates, the missing engineering inputs and the 0 granted approvals all block execution. |

These are separate decisions. Handover readiness does not imply, and must not be read as, permission to schedule.

### Sub-decisions carried from A6

| Area | Decision |
|---|---|
| Architectural identity transfer | CONDITIONAL GO (pending OD-C01 commit confirmation and EA-01..05) |
| Deterministic field transformation | GO, within the isolated adapter |
| Engineering data completeness | NO-GO |
| Scheduling execution authorisation | NO-GO |

## Evidence for "handover GO"

| Check | Result |
|---|---|
| Inventory | 125 A1–A6 files hashed and classified: 33 required for integration, 16 reproduction code, 54 supporting evidence, 2 frozen research references, 20 historical or redundant |
| Canonical IFC4 inputs | 4/4 hashes equal the A3 frozen values; totals 274.848 / 288.510 / 318.696 / 286.944 m³ equal the reconciled figures; each model has 48 columns, 72 beams, 3 slabs, 4 storeys; validation passed with 0 schema errors |
| Frozen V4 RVT | Byte-exact original (`908758ba…`) preserved read-only in `frozen_research_reference/`; the current V4 RVT was not overwritten |
| Transfer package | 97 files, 50.3 MB; `verify_handover.py` PASS on the package and on the original tree (97/97 hashes, 5/5 A6 outputs rebuilt byte-identically, payload refused, 4/4 IFC hashes) |
| Test suites on the original tree (A6.1 run) | A2 26 passed, A3 23 passed, A4 15 passed (pytest); A6 32 OK (unittest) |
| Earlier, not re-run in A6.1 | A5: Stage 5.4B 27 + 5 tests and 16 contract probes in an isolated scheduler snapshot (needs OR-Tools and a scheduler snapshot) |
| Frozen evidence | No file under `01_`–`10_` modified; no caches written into frozen folders |

## Why scheduling execution is NO-GO

1. The scheduler accepts only fixture scope; estimation and CPM are fixture-locked (scheduler owner decision OD-C02).
2. There is no route for approved inputs; the registry is fixed at 88 PENDING; EA/TX IDs are rejected (OD-C03).
3. Engineering inputs are missing: 20 requirements are open (`Engineering_Requirements_Summary.csv`), with 0 values supplied.
4. Approvals: EA-01..05 and TX-01..06 are `PROPOSED_NOT_APPROVED`; 28 scheduler-register approvals are `PENDING`.
5. The reference commit is `PENDING_OWNER_CONFIRMATION`.

## Known limitations

- The V4 RVT re-save is judged non-substantive from Revit journal evidence, not from an element-level model diff.
- The scheduler-side IDs in the crosswalk come from the A5 construction run under `project_id A5-PROBE` and are version-scoped.
- The original evidence manifests contain absolute local paths and are copied unchanged.
- The original folder README lists reference workbooks and PDFs that do not exist.

## Restrictions observed in A6.1

- The production scheduler was not modified or run.
- No restriction was bypassed.
- No approvals were granted.
- No durations, costs or quantities were generated.
- No models were trained.
- No frozen evidence was overwritten.
- Nothing was committed or pushed.

A6.1 stops here.
