# December 3 PMI fallback

Run the commands from the repository root. Use the existing `.venv` with IfcOpenShell and Plotly, and Microsoft Edge with WebGL.

```powershell
& .\.venv\Scripts\python.exe -B -m research.implementation.stage5_4d.server --tick 5 --port 8765
```

Open `http://127.0.0.1:8765/` in Edge. The loopback server prints its URL and serves the accepted five-minute R0 replay at `/data.json`. Expect three IFC elements, three packages, 21 activities, CPM and CP-SAT views, an optimal proof, 88 PENDING approvals and the hypothetical-use banner. Select an element and its Gantt rows, switch CPM and CP-SAT, then clear selection and scrub or play to completion. When port 8765 is occupied, use `--port 8766` and open `http://127.0.0.1:8766/`. Stop the server with Ctrl+C. [Existing R0 replay instructions](../../research/implementation/stage5_4d/README.md)

The replay uses the accepted R0 schedule and IFC4D. If presenting the already verified fresh R0 reference, serve `--run-dir outputs/pmi_phase2_reference` in place of `--tick 5`. To reproduce it in a fresh directory, use the installed IFC and planning interpreters.

```powershell
& .\.venv\Scripts\python.exe -B -m pmi_core.construction.s4_application reference --output outputs/pmi_dec03_r0 --ifc-python .\.venv\Scripts\python.exe --planning-python .\.venv-planning\Scripts\python.exe
& .\.venv\Scripts\python.exe -B -m research.implementation.stage5_4d.server --run-dir outputs/pmi_dec03_r0 --port 8765
```

Expected fresh R0 outputs are `schedule.json`, `pipeline_evidence.json` and `ifc4d/scheduled.ifc`, `ifc4d/viewer.json` and `ifc4d/round_trip.json`. All schedule and direct reference cost figures presented in this demonstration belong to R0.

## Registered S4 comparison

| Verified quantity or package result | V1 | V2 |
| --- | ---: | ---: |
| Elements and storeys | 9 / 2 | 9 / 2 |
| Net concrete, m³ | 12.320 | 13.510 |
| Combined staged formwork, m² | 80.00 | 85.75 |
| Temporary stop-ends included above, m² | 0.00 | 0.72 |
| Synthetic reinforcement, kg | 990.097171591 | 1007.143202002 |
| Untimed packages | 9 | 9 |
| Core readiness diagnostics | 28 | 28 |
| Unconfirmed dependency links | 16 | 20 |
| Blocked joint interfaces | 16 | 24 |

Use the [verified V1/V2 quantities](../verification/2026-11-30_S4_v5_Agent1_verification.md) and the [preflight checklist](../verification/2026-11-30_S4_controlled_execution_preflight.md). For the live read-out, print the saved report summaries without starting any calculation.

```powershell
foreach ($version in 'V1', 'V2') {
    $r = Get-Content -Raw "outputs/pmi_s4_preflight_$version.json" | ConvertFrom-Json
    [pscustomobject]@{
        Version = $r.version
        Storeys = $r.qualification.storeys.Count
        Packages = $r.qualification.packages.Count
        CoreDiagnostics = $r.core_diagnostic_count
        UnconfirmedLinks = $r.unconfirmed_links.Count
        BlockedJoints = @($r.qualification.joint_preparation.activities | Where-Object status -eq blocked).Count
        ExecutionAuthorized = $r.execution_authorized
    }
}
```

Expected S4 execution authorization is `False` for both rows. Nandini’s response, final catalogue and resource checks, independent Phase 2 acceptance and separate execution authorization are pending. D13 remains active. Official Speckle viewer verification remains `not_run`.
