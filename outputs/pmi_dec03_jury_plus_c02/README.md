# PMI Construction Impact Intelligence

Developer candidate `construction-impact/1` for the December 3 demonstration. The workspace compares two actual IFC uploads, generates each construction graph independently, assesses revision consequences, and highlights phases and element geometry. It uses the proposed autonomous activity graph for impact analysis. Engineering evidence remains qualified according to its original source.

## Start the workspace

From the PMI repository root in PowerShell, run:

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\pmi_construction_impact_20261202\launch_impact.py
```

The command verifies source hashes for the controlled R0 replay, authenticates the existing listener or starts the controlled viewer on port 8765, and checks the impact service on 8784 before opening the browser. `--check-only` checks readiness and closes any services it started. Ctrl+C stops the services owned by the command. If the integrated demo is already running, its separate port remains available. The port 8765 viewer is reused only after authentication.

## Operator sequence

1. Open Model Intelligence and choose the baseline and revised IFC files. For the registered example use `S4_V1_computational_IFC4.ifc` and `S4_V2_computational_IFC4.ifc` from the preserved S4 transfer. For arbitrary pairs use revisions with a shared IFC project GlobalId. The candidate accepts IFC2X3 and IFC4 within the installed comparison and construction readers' supported scope.
2. Select **Analyze revisions**. After architectural comparison, construction impact starts automatically. **Analyze construction impact** retries the request when the service is busy or an assessment returns an error.
3. Select **View construction impact**. Red geometry marks direct element changes. Pale red covers potential impact or engineering reassessment, blue indicates no identified impact, and purple indicates unresolved evidence. A marked phase can carry several statuses. For each phase, select a linked literal mesh, activity, explanation or dependency edge. Use **Original** and **Revised** to inspect both snapshots, including removed elements on the baseline side. **Isolate affected elements** and **Fit Model** support inspection.
4. Play the construction sequence. The strip shows dependency layers. Its widths encode layer spans. No elapsed time or date is available from the preview.
5. Inspect joint operation coverage and engineering readiness. Explain that S4 horizontal endpoint reachability is separate from verifying each joint. Export the assessment JSON from the right rail. The file contains the source and edge evidence catalogs used by the inspector.
6. Use **Controlled Reference R0** for its separate authenticated replay. The controlled reference represents its own test frame. An uploaded building's untimed preview stays in Construction Intelligence.

For rollback, close the impact launcher and open the preserved integrated jury candidate or Claude's autonomous candidate on its own port. The impact workspace overlays five files locally and falls back to read-only shared Option A assets for other routes. There is no migration or shared file replacement.

## Release controls

D13 remains active. All 88 approvals are pending. Scope is `hypothetical_fixture_only` and `real_project_eligible` is false. Timed schedule, delay, critical path, cost and environmental outcomes are unavailable. Registered S4 quantities retain their hypothetical and synthetic classifications. Uploaded concrete quantities are geometry-derived previews where supported. The paired architectural comparison remains available when the autonomous analysis rejects a model.

The comparator and construction generator process real files. Their underlying scope limits apply, including bounding-box contact candidates, unresolved complex identity and geometry, and unsupported non-RC generation. Large or ambiguous proposed graphs can yield incomplete impact coverage. A path provides an evidence trail for review and may use candidate edges. Any unmatched Nandini interface or declaration remains visible as a coverage or attribution gap. The UI shows a bounded explanation list per selection, and the JSON export provides the complete retained record set.

[API contract](API.md) · [Engineering comparison and ownership handover](CLAUDE_HANDOVER.md) · [Verification](VERIFICATION.md) · [December 14 roadmap](DECEMBER_14_ROADMAP.md)
