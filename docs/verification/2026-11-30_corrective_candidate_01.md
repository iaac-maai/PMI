# Corrective candidate 01: acceptance matrix

Base `5e6efccf` on `development/pmi-autonomous`. This candidate supersedes the rejected Phase 2 candidate `16b7f160…`, which is preserved byte for byte, with raw and LF hashes, in `outputs/phase2_rejected_candidate_16b7f160/PRESERVATION_MANIFEST.txt`. File fingerprints are in [the candidate JSON](2026-11-30_corrective_candidate_01.json).

**Status:** author self-review only, not independent acceptance. Codex's Phase 2 review report is not in the repository; the earlier findings below are taken from the lead's list.

## New findings

| ID | Claim | Tests (expected) | Independent reference | Negative controls | Known limits |
|---|---|---|---|---|---|
| STRIP-F1 | Workers per trade, crew composition, available complete crews, crew-hour productivity and person-hour effort are distinct. A headcount is never a crew count. Production refuses crew-hour productivity without a declared crew, or when planning capacity ≠ declared crews. | `test_workforce` (9), `test_addendum_v2` workforce case, `test_generalized_production.test_crew_and_formed_area_declarations_fail_closed` | 05HED00001 coefficients read directly from the BCCA decomposition CSV in the test. 20/3 = min(2/0.03, 1/0.15); 50/3 = 3/0.18; 10 m² × 0.18 = 1.8 person-h | 3 workers as 3 crews; missing composition, method or count; insufficient trade; shared workers; overlapping allocations; altered coefficients; non-derived value; installation item | Production still schedules one crew pool unit per STRIP. Trade-level worker pools for STRIP are not yet scheduled; the crew pool is the unit. No S4 productivity is populated. |
| STRIP-F2 | FORM and STRIP consume one formed area = F-B standard + staged addition + bundled stop-end. The addition is an explicit input. | `test_formed_area` (5), `test_staged_addition_enters_form_and_strip_once` | Per-element areas re-derived from Ahmed's face register (`4fecf177…`), independent of `verify_faces`. V1 80.00, V2 85.75 m², 0.18 m² per column | Missing panel; missing addition in production; legacy basis with a non-zero addition | The synthetic fixture declares zero additions (labelled). S4 quantities are reconciled only; no S4 estimate. |
| J-F1 | All 40 interfaces bind uniquely to one registered contact row and two reciprocal registered faces. | `test_joint_face_binding` (4) | Contact (`b9382b7b…`) and face registers, hash-checked | Missing plane; contradictory plane; altered register bytes | Geometric traceability only; no joint approval |
| C-F1 | Catalogue codes are checked fail-closed for existence, registered source (LF-pinned extraction plus BC3 digest), operation scope, unit, family and decomposition. A known item is not a correspondence. Applies to `/1` and `/2`. | `test_catalogue_registry` (4), `test_addendum_v2` catalogue case | BCCA concepts and decompositions | Fabricated `05HHP99999`; wrong family; stripping item as concrete; wrong unit; altered or missing source | Material and method applicability is checked by family and summary text only, not exposure or consistency |
| O-F1 | `/2` adds `restart_policy` (optimizer split schema); null stays unresolved and is never inferred from supply. Preflight reports missing restart policy and an `inspection_readiness` gate. | `test_addendum_v2` (5), updated `test_zero_core_diagnostics_does_not_enable_s4_execution` | — | Invalid states; `same_mode_on_restart` false; missing cold-joint ref; text value; `/2` fields in `/1` | No production binding of restart policy to the optimizer split yet |

## Earlier Phase 2 findings

| Finding | Status in this candidate |
|---|---|
| Resource-kind validation | Not changed (existing check: planning kind must match the qualified category) |
| Single-set bundled ownership | Not changed (existing `_check_reservations`; reconciled by the STRIP-F2 test) |
| Explicit strength and resource-release holds | **Not started** |
| Trusted fixture and approval binding | **Not started** |
| Renderer OPTIMAL publication gate | **Not started** |
| Generalized public IFC4D | Authorization requested (Request A) |
| Calendar-correct working lags | Authorization requested (Request B); production still refuses positive working lags |
| Phase 1 finding-closure matrix | **Not started**; NF14–NF16 still unavailable |

## Reproduction

```powershell
$env:PYTHONPATH = 'tests;.'
& .\.venv\Scripts\python.exe -B -m unittest tests.test_generalized_production tests.test_s4_application_integration tests.test_t12_multistorey tests.test_resource_lifecycle tests.test_s4_output_conformance tests.test_reference_three_element_frame tests.test_workforce tests.test_formed_area tests.test_joint_face_binding tests.test_catalogue_registry tests.test_addendum_v2 tests.test_s4_v5_workbook
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/check_integrity.py
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py
```

Lead run on 2026-11-30:
- Targeted suites: 111/111 OK.
- Baseline: 83/83.
- Integrity: 2,218/2,218 match, manifest `b321a33e…`.
- Provenance: 9/9.
