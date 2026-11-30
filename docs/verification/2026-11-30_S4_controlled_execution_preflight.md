# S4 controlled execution preflight and December 3 demonstration

Both actual V1 and V2 preflights completed using the registered IFC and accepted v5 evidence. Reports are in `outputs/pmi_s4_preflight_V1.json` and `outputs/pmi_s4_preflight_V2.json` under contract `pmi-s4-execution-preflight/1`. Both declare `execution_authorized: false` and `real_project_eligible: false`. All 88 approvals remain PENDING. AP-TOL remains unset, M-A remains open and Option A is limited to compatibility testing.

| Gate | Result on both versions |
| --- | --- |
| Source registration | Pass. B6 registry, the accepted v5 workbook and original candidate bindings agree. |
| Geometry qualification | Pass. Nine untimed packages across two storeys per version. |
| Engineering addendum | Blocked. Engineering response is outstanding. Curing conditions, release criterion, concrete delivery throughput or explicit unconstrained delivery, and staged batching and restart declarations remain missing. |
| Core readiness | Blocked. Each version has one unresolved concrete specification, nine element specification assignments, nine inspection-basis diagnostics and nine STRIP duration diagnostics. Substantive inspection effort and criteria and physical STRIP hours or productivity with an area basis are still required. |
| Joint preparation | Blocked. V1 has 16 affected interfaces, V2 has 24. Declare or affirm the engineering area, preparation method, positive effort or productivity, inspection, bounding events, successor owner and resource pools. |
| Dependency confirmation | Blocked. V1 has 16 candidate links and V2 has 20. Confirm lag and basis, including the four V2 column STRIP-to-slab FORM links. |
| Catalogue compatibility | Blocked. Confirm concrete specification and family catalogue choices, including the HA-30 correspondence if applicable. |
| Resource feasibility | Unverified for the final engineering declarations. Confirm resource and supply constraints and validate the resulting schedule when execution is authorized. |
| Phase 2 acceptance | Unverified. The legacy equivalence comparison passed against the frozen fixtures and builder. Formal independent sign-off remains outstanding. |
| Estimation and IFC4D admission | Blocked. The existing estimator and IFC4D admission are R0-specific. The nine-element handover to the existing CPM/CP-SAT worker, including STRIP productivity consumption where declared, also needs implementation and verification. |
| Output conformance | Unverified for actual S4. The synthetic local bundle passed through Ahmed’s adapter. The offline crosswalk covers all 18 identities. Official Speckle viewer verification remains `not_run`. |
| Integrity and provenance | Pass. The accepted manifest and the registered source checks passed. |
| D13 authorization | Blocked. D13 remains active. Separate execution authorization is required. |

A zero core diagnostic count leaves the other gates in force. The [response envelope](../contracts/s4_engineering_addendum_response.md) defines the additional engineering layer.

## Commands

Run from the repository root using the existing environments. Set `$report` to a new file path because preflight creates its output exclusively. To reproduce the current reports, omit `--addendum`. When the response arrives, save it at the shown path and use a new report name for each version.

```powershell
$base = 'outputs/pmi_s4_v5_phase2/intake_report.json'
$workbook = 'research/teammateB_handover/speckle_structural_test_01/workbooks/v5/PMI_S4_Hypothetical_Engineering_Config_v5.xlsx'
$addendum = 'outputs/engineering/s4_v5_response.json'
foreach ($version in 'V1', 'V2') {
    $report = "outputs/pmi_s4_preflight_${version}_with_response.json"
    & .\.venv\Scripts\python.exe -B -m pmi_core.construction.s4_application preflight --version $version --base $base --workbook $workbook --addendum $addendum --output $report
    if ($LASTEXITCODE) { throw "Preflight failed for $version" }
}
```

These are the proposed invocation arguments for future execution. The current entry point refuses before engine dispatch. The production handovers, readiness checks and explicit authorization must be in place before invoking either command.

```powershell
& .\.venv\Scripts\python.exe -B -m pmi_core.construction.s4_application execute --version V1 --base $base --workbook $workbook --addendum $addendum --output outputs/pmi_s4_controlled/V1
& .\.venv\Scripts\python.exe -B -m pmi_core.construction.s4_application execute --version V2 --base $base --workbook $workbook --addendum $addendum --output outputs/pmi_s4_controlled/V2
```

The proposed execution bundle contains `readiness.json`, canonical construction and engineering handovers, `schedule.json`, `manifest.json`, `ifc4d/scheduled.ifc`, `ifc4d/round_trip.json`, `ifc4d/viewer.json` and `pipeline_evidence.json` with input and output digests. For the local renderer handoff, provide `schedule.json`, `manifest.json` and the IFC4D `viewer.json` together. Conform the schedule to `pmi-schedule/1` and the viewer to `pmi-ifc4d-viewer/1`. Validate UTC timestamps, complete-project solver proof, IFC source and activity identities, the pinned crosswalk, all 88 PENDING approvals and declared capacity evidence before loading the bundle with Ahmed’s renderer.

## December 3 paths

- **Primary, gated.** Compare actual V1 and V2 controlled cost and schedules only after all prerequisites pass, D13 is lifted with separate execution authorization, and both generated bundles pass output conformance.
- **Fallback, available.** Present the accepted three-element schedule and local 4D viewer with the [existing demonstration run-book](../demo_runbook_2026-12-03.md). Then compare the registered nine-element V1 and V2 geometry, verified formwork, synthetic reinforcement and untimed packages using the [v5 verification report](2026-11-30_S4_v5_Agent1_verification.md) and the new preflights. Scheduling and cost figures in this path belong to the three-element reference.

The registered R0 application route was exercised separately through estimation, CPM, CP-SAT and IFC4D. It produced a complete-project `OPTIMAL` schedule for 21 activities in three packages with validated timestamps. Its evidence is in `outputs/pmi_phase2_reference`. For a new output directory, run the command below.

```powershell
& .\.venv\Scripts\python.exe -B -m pmi_core.construction.s4_application reference --output outputs/pmi_phase2_reference_rehearsal --ifc-python .\.venv\Scripts\python.exe --planning-python .\.venv-planning\Scripts\python.exe
```
