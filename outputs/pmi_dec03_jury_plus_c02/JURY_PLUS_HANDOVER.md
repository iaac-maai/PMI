# Jury-plus candidate: handover (2 December 2026)

Position: **Computational functionality is demonstrated; engineering validation is not yet achieved.** D13 is active. All 88 engineering approvals remain pending; AP-TOL is unset. Nothing here is validated, approved or independently accepted (my own verification is not independent acceptance).

Candidate: `outputs/pmi_dec03_jury_plus/` (started from R1). R1 (`outputs/pmi_dec03_live_inference_r1/`), the earlier release `outputs/pmi_dec03_live_inference/`, `outputs/pmi_dec03_final_integrated/` and the verified snapshot were not modified.

## What the candidate adds to R1

| Area | What exists | Evidence |
|---|---|---|
| Neural-network explainability | `Explore Neural Network` in Construction Intelligence → Predict: actual weights (`GET /api/v1/prediction/network`), one forward pass that yields both the prediction and the per-layer trace bound to the request, canvas 3D explorer, original-versus-revised comparison | `test_jury_plus.py` (10), `dev_controls/jury_plus_browser_suite.py` (102 checks, 3 viewports) |
| Project Memory | SQLite (WAL, one connection per thread) plus a write-once content-addressed IFC store; immutable revisions, comparisons, decisions, RACI history, review tasks; four revision pointers; stored comparisons reused, never recomputed; connector write-through and rehydration | `test_project_memory.py` (13), `test_memory_api.py` (5) |
| RACI and review tasks | Deterministic rule table RR-01..RR-06 (not trained AI, nobody assigned, no notification, no approval) | same tests |
| Roles | Professional, Project manager, Client demonstration views. **Self-declared header; not secure authentication.** A client decision is a separate scope and never approves engineering or alters D13 | `test_memory_api.py`, `correction_suite.py` |
| Lifecycle status register | Eight RIBA stages, statuses (not started, in progress, completed, on hold, awaiting review, not applicable), separate current-stage marker, overlapping stages, append-only log, Stage 2 demonstration scenario (operator-declared) | `test_memory_api.py::test_03`, browser suite |
| Project programme | Operator-entered planned/actual dates, fixed or flexible, open-ended, milestones, responsible role, declared dependencies (acyclic), notes, provenance; unknown dates stay null; original baseline kept; revision-bound proposals need a reason; adoption is a separate explicit decision; labelled demonstration programme | `test_memory_api.py::test_04`, browser suite |
| Lifecycle workspace | Modes: Programme (full-width calendar Gantt), 4D coordination (linked Gantt and 3D, resizable split), Building progression; full-screen Gantt; horizontal zoom; sticky labels; all eight stage rows shown, Stage 5 collapsed by default; Stage 5 expands to a separate ordinal untimed sequence | `dev_controls/correction_suite.py` |
| Client workspace | Large interactive actual IFC viewer; original, revised, changes, side by side; construction build-up; plain-language summary; readiness statuses; stage rail; declared target dates; proposed dates; decisions needing attention | same |

## Root cause of the blank client viewer (reported 2 December)

The first client view drew from two sources that a Model Intelligence-only session never populates: the opened Project Memory comparison (`PMIMemory.state().open`) and the generated models (which exist only after "Generate construction phases"). A user who uploaded V1/V3 in Model Intelligence and switched to the client therefore reached the empty-state branch, which had no project-selection action and no viewer. It was not CSS, WebGL or container size: reproduced with `dev_controls/client_repro.py` (before the fix: `memory data: None`, `models: False`, no viewer; after: 132 meshes drawn).

Fix: the client (and lifecycle) now resolve shared state through `PMIMemory.ensureModels()`: already generated models, then files chosen in Model Intelligence (`PMIConstruct.ensure()` runs the existing generation, no re-upload), then a stored comparison, then stored revisions. The empty state now offers "Select a project" and "Compare two IFC files". A second defect found while testing: a draw in flight during viewer disposal threw a Plotly error; `viewer3d.js` now guards it. A third (not UI): concurrent GETs shared one SQLite connection and returned intermittent 500s; Project Memory now uses one connection per thread.

Before/after screenshots: a "before" image could not be captured because the pre-fix build was not kept (the fix replaced `client.js` in place); the before behaviour is recorded in text above. After: `dev_controls/acceptance/client_1920.png`, `client_1600.png`, `client_1366.png`, `client_programme_*.png`, `after_restart_client.png`.

## Scientific wording correction

The MLP is now described as **fitted offline on 40 development rows from 39 project IDs (32 fitting rows, 8 validation rows)**; the target duration unit remains unverified. Changed in `ui/js/prediction.js`, `ui/js/lifecycle.js`, `LIVE_INFERENCE_IMPLEMENTATION.md`. Not changed: archived research text in the Observatory and `option_a` (grepped, none matched "40 historical"). The "39 project IDs" figure is taken from the user's correction and has not been independently recounted by me.

## Verification performed (developer, not independent)

- Unit suites: 112 tests OK (`test_memory_api`, `test_project_memory`, `test_live_inference`, `test_jury_plus`, `test_impact_candidate`, `test_architecture_ifc`, `test_cr_controls`).
- `dev_controls/correction_suite.py`: 178 / 178 (real pointer interactions; 1920×1080, 1600×900, 1366×768; V1/V3 actual geometry; identical-file negative control).
- `dev_controls/restart_verify.py`: 9 / 9 after a real server restart (statuses, programme, proposal, adoption, client inheritance from stored revisions).
- `dev_controls/jury_plus_browser_suite.py`: 102 / 102 on the final run. One earlier run failed a single check (`1366x768: JSON experiment record complete`); it passed on rerun with no code change. I treat it as an unexplained intermittent failure, not as fixed.
- `dev_controls/connector_checks.py`: 15 / 15. `dev_controls/r0_check.py`: the embedded authenticated R0 viewer iframe loads and is visible (its content was not inspected; R0's data endpoint was not read).
- Not run: the 83-test baseline of the repository, and Rhino-side connector verification.

## Decisions made without explicit user authorization

1. Default lifecycle mode is Programme (calendar Gantt first) rather than the viewer; 4D and Building progression are one click away.
2. Demonstration programme dates (`2027-01-11` … `2029-04-02`) are illustrative values I chose; they are labelled DEMONSTRATION everywhere and stored as `is_demo`. They are not project data.
3. Rule table for stage-by-stage recommendations (LR-S0…LR-S7 for an added storey, LR-E2/3/4 for other element changes) and the default proposed responsible/accountable roles (labelled "proposed template, not contractual") are my own drafting.
4. Client-role sees stage statuses and target dates, never raw ids or hashes.
5. Adoption of a date proposal uses a browser prompt for the reason (explicit, recorded) and is allowed to the professional and project-manager demo roles only.
6. Tab order: 06 Project Lifecycle, 07 Project Memory; "Client summary" appears only in the client role.
7. `option_a/js/shell.js` (a copy inside this candidate) was edited to register the new views; the original release copies were not touched.

## Not completed from the earlier sprint request (stated plainly)

Not done in this candidate: the IFC feature-mapping register CSV and the explanation for Ahmed's 3/4-storey models versus the MLP fitting range; Rhino connector operator test procedure and Rhino-side verification (the connector API is tested only through HTTP clients); the F-OBS-1 reproduction and isolated test; the Nandini evidence scoping document; `MLP_EXPLAINABILITY_REPORT.md`. `INFERENCE_TRACE_CONTRACT.md` exists in short form. The offline self-containment statement is limited to: no external network is needed by the new scripts (Plotly is served from the installed package, as in R1); this was not re-audited end to end.

## Freeze

See `RELEASE_MANIFEST.json`, `SHA256SUMS.txt` and `FREEZE_FINGERPRINT.txt` once generated by `dev_controls/build_release_manifest.py`. This candidate has not been transferred to Codex; that is the user's decision. No commits or pushes were made.
