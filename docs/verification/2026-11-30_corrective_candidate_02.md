# Corrective candidate 02: acceptance matrix

Base commit `5e6efccf5e4bf75ccb822b405a26b6743c093f5c` (`development/pmi-autonomous`).

- This candidate supersedes corrective candidate 01 (`9e36d5cb…`, preserved; its JSON and md are unchanged).
- The rejected Phase 2 candidate `16b7f160…` is preserved in `outputs/phase2_rejected_candidate_16b7f160/`.
- Per-file LF fingerprints: [candidate JSON](2026-11-30_corrective_candidate_02.json).
- **Status: author self-review only. Not accepted. Not committed.**

## Source and approval bindings

| Binding | Value |
|---|---|
| Registered synthetic fixture (only admissible execution source) | `51fcf5ce8b7c11d0f1852501b142d7ff6ddc4e38f6a456ab48ccd0bde0f6b029`. Fixture bytes are deterministic after canonical ordering of relationship and unit-assignment members. |
| Actual S4 sources (always refused, D13) | V1 `f142bef8…`, V2 `bb97ad70…` |
| Approval evidence | `priority_approval_register.csv` (LF `bcdfaf6d…`, raw `d86a26ce…`) + `engineering_approval_addendum.csv` (LF `e2ea1309…`, raw `fdc1e1ce…`); exactly 88 unique, all PENDING; supplied approvals must equal them |
| S4 inputs (quantity reconciliation and import dry runs only) | v5 workbook `26d4bf43…`; base report `20f74a9d…`; R2 archive `66ddf316…`; contact register `b9382b7b…`; face register `4fecf177…` |

## Findings and evidence

| ID | Claim | Tests | Negative control |
|---|---|---|---|
| **A** resource kind | Catalogue labour lines map only to `labour_trade` pools, machine lines only to `equipment`. Planning units must match kind (labour person/crew, equipment unit/machine, assets set/piece/panel, supply m3/h). | `CorrectiveNegativeControls.test_a_labour_machine_pool_swap_refused` | labour→EQUIPMENT swap; machine line→labour pool; equipment unit `person` |
| **B** bundled stop-end | The owning formwork reservation of a bundled element is exactly one set for that element only. Other operations are unrestricted. | `test_b_bundled_stop_end_two_sets_refused`; existing two-owner `bundle` case | quantity 2 in the correct owner pool |
| **C** holds | Each declared hold must be one of inspection FORM→POUR, elapsed POUR→RELEASE, or STRIP RELEASE→STRIP. Any other hold refuses instead of being ignored. Premature release and reuse stay refused by the existing reservation checks. | `test_c_unrepresented_holds_refused`; existing `release` case | strength_based_release; resource_release; inspection with a wrong span |
| **D** trust and approvals | The source must be in the registered fixture set; a caller-supplied trust set cannot add to it. Supplied approvals must equal the digest-checked registers. Package approval references must be registered. | `test_d_trust_and_approval_binding` | altered digest; APPROVED; missing; duplicate; no status |
| **E** publication | Only validated complete-project OPTIMAL is `ELIGIBLE` and becomes `schedule`. FEASIBLE, INFEASIBLE and UNKNOWN are `REFUSED_NOT_OPTIMAL`; a FEASIBLE result goes to `internal_schedule`. The proof status is never relabelled. The renderer also requires OPTIMAL (`schedule_issues`). | `test_e_publication_requires_optimal` | the four statuses; not validated |
| **JA-F1** access | Joint preparation needs a declared `joint_surface_exposure` per interface. Its earlier bound may not precede exposure: a formed column face (panel or stop-end) is exposed at STRIP; an open top at POUR, so horizontal joints get no STRIP prerequisite. A missing or contradictory record refuses. | `test_ja_covered_joint_surface_refused`; `tests.test_joint_access` (4) | RELEASE bound on a covered face; missing exposure; contradictory element; unknown category |
| STRIP-F1 | Workforce and crew semantics as candidate 01 | `test_workforce` (9), `test_addendum_v2` | as candidate 01 |
| STRIP-F2 | Formed area = standard + staged + stop-end | `test_formed_area` (5), staged-addition test | as candidate 01 |
| J-F1 | All 40 interfaces bind; R2 five-source cross-check including the registered IFC geometry and face-contact JSON | `test_joint_face_binding` (4), `test_joint_access` | as candidate 01 |
| C-F1 / O-F1 | Catalogue fail-closed; contract `/2`; inspection readiness | `test_catalogue_registry` (4), `test_addendum_v2` (5) | as candidate 01 |

## Independent arithmetic expectations (synthetic fixture; unchanged by the corrections)

| Quantity | Expected | Observed (fresh run) |
|---|---|---|
| Packages / activities | 7 / 51 | 7 / 51, proof OPTIMAL, publication ELIGIBLE |
| Concrete | 0.96 + 1.20 + 1.60 = 3.76 m³ | 3.76 |
| Reinforcement | 200 + 300 + 200 = 700 kg | 700 |
| FORM / STRIP area | 21 + 30 + 20 = 71 m² each; staged additions declared 0 | 71 / 71 |
| Direct reference cost | €1,692.32 | 1692.32 |
| Declared links | 12 × 15 min elapsed | 12 |
| Beam STRIP | 10 m² / 20 m²/crew-h = 0.5 h = 30 min | 30 min |
| Joint preparation / inspection | 0.4 m² / 2 m²/crew-h = 0.2 h = 12 min (15 min at a 5 min tick) / 15 min | 12 / 15 |
| Peak occupancy | beam sets 3, form sets 2, props 5, crews 5 | 3, 2, 5, 5 |
| Two-beam-set control | INFEASIBLE | INFEASIBLE |

Justified fixture changes:
- Canonical member ordering, needed so the IFC digest can be registered.
- Equipment unit `person` changed to `unit`; the new unit check caught the defect.
- Explicit `staged_formwork_additions` (0, labelled), `workforce` (one-worker crews equal to capacity 8) and `joint_surface_exposure` (STRIP, labelled synthetic).

None of these changes any reference value.

## Reproduction

```powershell
$env:PYTHONPATH = 'tests;.'
# negative controls A-E and JA-F1
& .\.venv\Scripts\python.exe -B -m unittest tests.test_generalized_production.CorrectiveNegativeControls -v
# full targeted set (122 tests)
& .\.venv\Scripts\python.exe -B -m unittest tests.test_generalized_production tests.test_s4_application_integration tests.test_t12_multistorey tests.test_resource_lifecycle tests.test_s4_output_conformance tests.test_reference_three_element_frame tests.test_workforce tests.test_formed_area tests.test_joint_face_binding tests.test_joint_access tests.test_catalogue_registry tests.test_addendum_v2 tests.test_s4_v5_workbook
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/check_integrity.py
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py
```

Lead run on 2026-11-30:
- Targeted: 122/122 OK.
- Baseline: 83/83, four suites match, protected fingerprints unchanged by the run.
- Integrity: 0 changed and 0 missing. There are 176 ADDED, all R2 evidence arrival covered by the additive manifest proposal, so `matches manifest: False` until that proposal is applied.
- Provenance: 9/9.

## Remaining limitations

- STRIP is scheduled on a crew pool unit, not on trade-level worker pools.
- `strength_based_release` and `resource_release` holds are refused, not modelled.
- The restart policy has no optimizer binding.
- Production consumes joint exposure as an input; it is not yet derived automatically from the face categories for S4.
- Generalized public IFC4D and working lags await Requests A and B.
- The Phase 1 closure matrix is not in this candidate.
- `s4_application.MANIFEST_SHA256` still pins `b321a33e…`.
