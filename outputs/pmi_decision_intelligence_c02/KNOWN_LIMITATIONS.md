# Known limitations (final candidate, 2 December 2026)

Position: **Computational functionality is demonstrated; engineering validation is not yet achieved.**

## Scientific and governance
1. All 88 engineering approvals are pending; AP-TOL is unset. Nothing is marked approved or validated.
2. Scope is `hypothetical_fixture_only`; `real_project_eligible` is false. D13 is active: no timed scheduling, estimation, duration, date or cost for the multistorey or uploaded models.
3. The construction sequence is untimed. Logically parallel work is not resource-feasible work. "No identified impact" is not proof of no impact.
4. The generated dependency graph is rule-derived. Beams, columns and slabs share one hypothetical cast-in-place reinforced concrete template; edges are candidates; lags are unknown. No forward support or joint edge links a slab to the next vertical lift, so impact may not propagate upward.
5. No physical interface IDs are declared; interface coverage is element-pair based. The reviewer's RC-1..RC-9 corrections are not implemented (`DECEMBER_14_ENGINEERING_ROADMAP.md`).
6. Fourteen engineering input categories are missing for every generated model (formed area, reinforcement quantity, concrete specification, productivities, crew, curing, release, striking, inspection, joint method, temporary works design, supply rate). Source categories shown are a developer proposal.
7. No neural network is part of the running engine. The historical MLP predicts total project duration only and is not applied to activities. Nothing in this release uses a trained model to produce a project result.
8. The production compiler's stored observation (0 of 16 horizontal bounds reachable) is reported, not re-run. The isolated correction (16 of 16) is not promoted.
9. Reviewer cases EP-1..EP-11 and EN-1..EN-8: 1 developer MATCH, 9 FAIL, 9 NOT COMPUTED (`ENGINEERING_ACCEPTANCE_DEVELOPER_RESULTS.md`). No acceptance claimed.
10. Own developer verification is not independent acceptance. Codex's final verification is pending.

## Provenance and release
11. Working-tree provenance was last reported 6 of 9 and combined integrity and baseline verdicts remain blocked. They were not re-evaluated in this release. The 83 of 83 regression baseline passed on 2 December; that is not a provenance result.
12. Uploads are limited to 12 MiB per IFC. Uploaded models do not inherit registered engineering evidence.

## Interface
13. Plotly renders the 3D scene (offline, from the installed `plotly` package). The embedded R0 viewer is the unmodified registered viewer.
14. At 1366×768 the embedded R0 frame has its structural 3D model below the fold; use "Widen viewer" or "Open R0 in a tab".
15. The AI Research 3D graph node click was verified only by emitting the Plotly event, not by a real pointer click (the 2D click was verified with a real pointer).
16. Benchmark and AI Research figures are static, source-cited reference data, not computed by this application. The benchmark concerns the registered S4 fixture and is shown beside uploaded models only as reviewer evidence.
17. `pmi_geometry.json` in Ahmed's evidence file does not match the repository copy (1 of 148 comparable records); it is not used.

## Added 2 December 2026 (Observatory V2 and jury evidence)
- **F-OBS-1:** clicking a node in the 3D Observatory graph raises a Plotly "Maximum call stack size exceeded" page error; reproduced in the unmodified standalone V2 dashboard; selection still works; not patched.
- The Observatory shows archived research results, not live inference. The target (total project duration) has an unverified unit. The grouped-validation result (MLP R2 -0.278, Ridge -0.182) shows no demonstrated generalization advantage.
- The jury findings (A1-A9, B1-B6, C1-C8) describe the historical S4 engine export; A9 remains a reported stored observation. The browser suites are developer checks only.

## Added in jury-plus (2 December 2026, evening)
- Demo roles (Professional, Project manager, Client) are self-declared via a request header: **not authentication**. Client decisions are a separate scope and never approve engineering or alter D13.
- Stage statuses, the programme (planned/actual dates, deadlines, milestones) and proposals are **operator-declared planning targets**. They are not computed, approved or derived from IFC geometry. Construction target dates are not a computed schedule; ordinal construction layers are never converted to days. No delay is quantified anywhere.
- The demonstration programme dates are illustrative and labelled; they are not project information.
- Stage-by-stage review recommendations are rule-based drafts (LR-*), not verified engineering or contractual obligations. Proposed responsible/accountable roles come from the RACI register or a labelled template.
- The calendar is one page-level Gantt; Stage 5's ordinal sequence is a separate block. A Stage 5 calendar target says nothing about the generated sequence.
- Project Memory is a local SQLite file: no multi-user locking beyond SQLite WAL, no backup, no authentication.
- The MLP was fitted offline on 40 development rows from 39 project IDs (32 fitting, 8 validation); its target unit is unverified. The 39 was recounted on 3 December: 39 distinct `ProjName` values in the 40-row development file (`Pr29` appears twice).
- Not done in this candidate: feature-mapping register CSV, Rhino-side connector verification and operator procedure, F-OBS-1 reproduction, Nandini evidence scoping document, MLP explainability report.
- One intermittent failure of an inherited browser check (`JSON experiment record complete`, 1366x768) occurred once and passed on rerun; its cause was not established.

## Candidate c02 (3 December 2026): change requests, roles, lifecycle
- Demo roles and actor names are self-declared; there is no authentication or access control. Hash chains are unsigned.
- Lifecycle and programme edits are now project-manager only. The Stage 0 storey review rule was removed.
- The bulk lifecycle route and the "Stage 2 demonstration scenario" button can set stages completed without a rationale; only the single-stage record requires one. Any status may follow any other.
- Revision binding checks provenance only, not whether the revised model does what was asked. Neither V2 nor V3 is claimed to satisfy a first-floor request.
- An upload can be tagged to an open request that is not yet authorized; the request status does not change.
- Once a stored project exists, the client page shows it, not loose session uploads.
- The Project Memory page can redraw shortly after entry and clear a just-chosen file.
- Revision markers and record timestamps use UTC dates.
- The candidate's own `project_memory/` starts empty. Opening an older store adds three tables in place.
- The server has no multi-user locking beyond one process; do not run two servers on one store.
- The inherited `dev_controls/prediction_browser_suite.py` stops on an ambiguous selector, identically on the untouched previous release; its remaining checks did not run.
- Inherited developer harnesses `restart_verify.py` and `smoke_*.py` were not run on c02; restart persistence is checked by `dev_controls/c02/browser_suite.py`.
- Developer checks only. No independent acceptance. The repository provenance and baseline gates were not re-evaluated here.
- Names are optional, typed in the "Your name" field beside the project selector; left blank, records show no name (`unknown`).
- Contradictory RACI entries (for example two Accountable roles) are saved and flagged as incomplete or conflicting, not rejected.
- The "propose review tasks" check failed at some viewports in two early correction-suite runs. It passed in all later runs, including two consecutive passes on one shared store and the final run. Cause not established.
- `connector_state/` is a fixed folder inside the candidate: two servers started from the same folder share it, whatever their `PMI_MEMORY_DIR`.
- `dev_controls/r0_check.py` exits 0 even when R0 is not running, and the workflow browser suite checks only the R0 route. Authenticated R0 and playback are checked by `dev_controls/c02/r0_auth_check.py`.
- The Stage 5 browser scenario sets up its records through the API, then checks the screens.
- Developer harnesses write screenshots and results inside the folder they run from: run them only in a copy of a frozen candidate.
- `offline_package/` was not rebuilt for c02.
