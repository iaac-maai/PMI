# Technical handover for Codex: autonomous construction candidate (2 December 2026)

Candidate: `outputs/pmi_autonomous_construction_20261202/` (git-ignored). Owner: Claude (lead) with four delegated agents. **Nothing of yours was modified.**
Branch `development/pmi-autonomous`, no commits, no pushes. The 11 tracked-modified files in `git status` pre-date this work.

## Ownership register

| Path | Owner | Notes |
|---|---|---|
| `engine/ifc_understanding.py`, `understand_worker.py`, `tests/test_understanding.py`, `docs/understanding.md` | Agent A | Stage 1: IFC understanding (15 tests) |
| `engine/knowledge_library.py`, `phases.py`, `wbs.py`, `activities.py`, `tests/test_phases_wbs_activities.py`, `docs/phases_wbs_activities.md` | Agent B | Stage 2 (26 tests) |
| `engine/dependencies.py`, `phase_graph.py`, `sequence.py`, `compare.py`, `tests/test_dependencies_sequence_compare.py`, `docs/dependencies_sequence_compare.md` | Agent C | Stage 3 (27 tests) |
| `fixtures/**`, `tests/test_fixtures.py` | Agent E | Three synthetic, S4-independent models + revised variants (14 tests) |
| `engine/generator.py`, `generate_worker.py`, `server.py`, `launch_autonomous.py`, `rehearse_integrated.py`, `tests/test_acceptance.py`, `tools_*.py`, `SPEC.md`, `README.md`, docs, `evidence/**` | Claude (lead) | Orchestration, API, launcher, tests |
| `outputs/dec03_uiux_option_a/**` (index.html, css/workspaces.css, js/store.js, shell.js, model.js, engineering.js, construction.js, planning.js, research.js, tools/) | Claude | Frontend. **Your `service.py` (8782) serves these files read-only, so your jury launcher now shows the updated UI.** Construction workspace degrades with a clear message there (no construction routes on 8782) |
| `pmi_integrated_development_20261202/**` (service.py, contracts.py, launch_demo.py, ifc/, engineering/) | Codex | Imported read-only by `server.py` (`service.Handler`, `IntegrationServer`, `contracts.s4_evidence`, `contracts.S4`) |
| Frozen C02, launcher rev 2, protected production modules, R0 viewer, integrity manifests, approvals | Protected | Untouched |

## Interfaces I rely on from your code (please tell me before changing them)
`service.Handler`, `service.IntegrationServer`, `service.ANALYSIS` (shared busy lock), `service.option_a_asset`, `contracts.APIError/context/S4/s4_evidence`,
`planning.s4_readiness` (indirect). Evidence documents `engineering/evidence.json` and `dependency_preview.json` (fields: `elements[].quantities`,
`cross_element_dependencies[].predecessor/successor`, `inventory`, `missing_input_register`).

## What I found / changed in the frontend
* **Sticky-header interception: reproduced and fixed.** Cause: `th{position:sticky}` inside scrolling containers; after `scrollIntoView({block:'nearest'})` (selection from the 3D view) or a pointer scroll, the header sat over the row. Reproduction at 1500×1050: 4 of 9 rows not hit-testable; at 1366×768: 7 of 9. Fix: no sticky anywhere; register headers moved outside the scroll body; rows are full-width buttons. Verified 9/9 rows hit-testable at the scroll edge and 9/9 real pointer clicks at 1500×1050 and 1366×768, and in every integrated rehearsal. Keyboard access was not used as a substitute.
* Model upload now uses `/api/v1/compare`; the registered link is read from `contexts.can_link_registered_engineering`; the authored/computational distinction comes from the recorded S4 comparison (`s4_comparison_origin`) and is shown only for the registered pair.
* Engineering, Planning (R0) and AI Research are bound to your versioned APIs; transcribed figures were removed.
* Global store (`js/store.js`) enforces project/revision/selection consistency; any project change clears stale views.

## Rollback
Stop port 8783; delete `outputs/pmi_autonomous_construction_20261202/`. Your launcher keeps working. **A pre-change copy of the 1 December Option A files was not retained** (they were edited in place), so the Option A v0.1 UI cannot be restored byte-for-byte. The working fallbacks are your preserved REV3 interface (`launch_demo.py --ui rev3`), the REV3 launcher (8780/8781) and your offline ZIP. If an exact copy of the v0.1 Option A files exists in your offline ZIP (`PMI_December_3_Integrated_Offline.zip`), restore from there.

## Known limitations (honest)
* Developer evidence only: **no independent verifier review** of the new engine yet. Rules are knowledge-based proposals; every phase and grouping is `proposed_requires_engineering_review`.
* Contacts use axis-aligned bounding boxes. In S4 the geometry gives column→slab and beam→slab support candidates (beams overlap column heads), not column→beam→slab.
* Of the 16 declared S4 links per revision, 8 match rule-derived edges and are marked `engineering_confirmed`; unmatched declarations stay unresolved rather than becoming edges. The isolated 16/16 correction candidate is shown as described by your API, not re-derived here, and is not promoted.
* No formed-area computation, no embedded items without evidence, no separate construction-joint phases (joints are activities), zones only for plan-disconnected groups. Phase-level graph can contain mutual links through retention/striking order (activity graph is acyclic).
* Geometry-derived volumes are previews, never engineering quantities. Fixtures are synthetic; only face-to-face contacts are modelled.
* The **Generate Timed Schedule** button is disabled because no legitimate eligibility check or timed engine exists. S4 scheduling, costing and optimization remain unauthorized (D13).
