# Independent Phase 2 review candidate

Checkpoint base `a483a666a84b79e80ba593bec01918282106e7a2` on `development/pmi-autonomous`. The implementation and verification below form the review candidate. Acceptance remains open. No separate reviewer recorded a verdict for this candidate. The implementing author ran the tests and wrote the separate arithmetic and occupancy assertions.

| Acceptance item | Implementation evidence | Independent decision |
| --- | --- | --- |
| Canonical legacy equivalence | T12 compares normalized column, beam and slab packages, catalogue choices, quantities, controls, approvals and dependencies against the frozen builder. | Pending |
| Package generation, methods and material | T12 preserves explicit CR05/CR06 routing and separates material evidence from construction method. The new fixture qualifies seven packages with repeated columns, beams and slabs across two storeys. | Pending |
| Version and identity scope | Source SHA-256, IFC GlobalId, storey and version bind each qualification and canonical activity identity. | Pending |
| Engineering validation and applicability | Shared specification, explicit family declarations, one declared crew for STRIP productivity, typed joint and link group expansion, positive effort, and missing/conflicting input rejection. The pinned v5 response template is unchanged. | Pending |
| Joint preparation | Vertical and horizontal untimed rule tests, plus preparation and inspection scheduled as distinct ordered activities in the synthetic production fixture. | Pending |
| Resource lifecycle | Formwork and props occupy intervals through declared STRIP finish. The bundled stop-end uses one owning formwork set. The solver refuses two beam sets for three retained beams. The established two-set negative control also remains in the targeted suite. | Pending |
| Estimator admission | Qualified quantities and explicit per-activity decompositions feed the existing `estimate_operation`. Synthetic cost and volume are independently recomputed by assertions. | Pending |
| CPM and CP-SAT | Existing engines run with registered synthetic input, FS dependencies, elapsed lag, working calendars and continuous reservations. Positive working-calendar lags are refused before solver handoff. | Pending |
| IFC4D | Existing protected writer and verifier round-trip 51 synthetic activities and check original entity preservation, associations, storeys, dependencies, timestamps, and approval evidence. Public generalized export, native IFC lag and IFC cost/resource representation remain open. | Pending |
| Renderer | Generalized synthetic bundle was checked with Ahmed’s adapter and offline browser. The existing 18 S4 identity matches remain offline evidence and official Speckle verification is `not_run`. | Pending |
| Failure and D13 controls | Negative cases exercise missing and competing links, premature release, public IFC4D refusal, disallowed working lag and unregistered sources. The actual S4 application rejects before dispatch. | Pending |
| Integrity and provenance | The accepted protection manifest and approval provenance remain in force. Re-run the commands below on the same candidate. | Pending |
| Phase 1 dependencies | Original Phase 1 verifier closure remains open. NF14–NF16 remain unavailable historical evidence. [Phase 1 verifier findings](2026-11-30_T09_phase1_geometry_verifier_report.md) | Pending |

## Reproduction and review request

Use the repository root and the already installed IFC, planning and Edge environments. Review the separate checks in the seven-element test against the original IFC fixture dimensions, declared per-quantity rate, release conditions, capacity limits and playback selection. Record the reviewer’s identity, date, file fingerprints, run results and acceptance verdict. Route unresolved protected changes to the lead. [Protected production seams proposal](../proposals/2026-11-30_protected_production_seams.md)

```powershell
$env:PYTHONPATH = 'tests;.'
& .\.venv\Scripts\python.exe -B -m unittest tests.test_generalized_production tests.test_s4_application_integration tests.test_t12_multistorey tests.test_resource_lifecycle tests.test_s4_output_conformance tests.test_reference_three_element_frame
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/check_integrity.py
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
```

## Production renderer contract

The producer supplies `schedule.json` under `pmi-schedule/1`, the round-trip `viewer.json` under `pmi-ifc4d-viewer/1`, and `manifest.json` with the schedule calendar time zone. Provide them together with the pinned version crosswalk. The accepted schedule contains a validated `OPTIMAL` complete-project proof, exact source SHA-256, offset-bearing dates, 88 PENDING approval identities, and EUR cost plus occupancy and capacity checks. Element selection uses the version’s IFC GlobalId and PMI element ID crosswalk. Activity selection and playback use the schedule activity IDs and validated optimized timestamps. CPM dates remain available for comparison. The synthetic marker applies only to test bundles. The local adapter requires immutable input files and no live Speckle account access.

Common addendum rules optionally use `joint_rules` or `link_rules`. Each rule provides explicit per-version `targets`, shared `fields`, and `provenance`. Joint targets list interface IDs and the rule supplies one `orientation`. Link targets list four-part endpoint identities and the fields supply `lag_minutes` and `lag_basis`. Each declaration expands to individual identities before existing validation and conflict checks. STRIP productivity may declare `area_basis: standard_and_bundled` and a version-specific `crew_pool_id` for the supported single-crew case.
