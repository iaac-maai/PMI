# PROGRESS REGISTER — pmi_dec03_jury_plus (development candidate, not frozen)
Started 2026-12-02 16:11 from R1. Developer-verified only; nothing here is independently accepted.

| # | Time | Item | Status | Evidence |
|---|---|---|---|---|
| 0 | 16:12 | Preserve releases; verify fingerprints | DONE | frozen `fef136e1…23d4e9` OK; R1 `9a2032c5…466329` OK and `sha256sum -c SHA256SUMS.txt` clean; first candidate `d3004bc3…5ada` OK; SNAPSHOT_verified directory has no RELEASE_MANIFEST.json (not modified, not fingerprinted by me) |
| 1 | 16:15 | Locate Ahmed/Nandini packages | DONE | Desktop: `PMI_Intelligence_Observatory_MLP(.zip)` zip sha256 `467befa0…a734a0`, internal SHA256SUMS all OK; `PMI_Intelligence_Observatory_V2.1(.zip)` zip `ca22a519…ee8`; Nandini: `PMI_Nandini_20261202/` (Jury_Comparison_Evidence, Autonomous_Engine_Benchmark zips) |
| 2a | 16:25 | Backend inference trace + /network endpoint | DONE (dev-verified) | `test_jury_plus.py` 10 tests incl. 305 parameters, weight identity with checkpoint, numpy float64 reference equivalence, binding, refusal paths |
| 2b | 17:05 | Explore Neural Network (canvas 3D, actual weights, replay, compare), Predict A–F hierarchy, comparison table, scenarios, JSON/CSV export | DONE (dev-verified) | `dev_controls/jury_plus_browser_suite.py` 102/102 at 1920×1080, 1600×900, 1366×768 with real pointer events: rotate/zoom/pan, neuron + connection select, replay, compare, stale invalidation, negative control, Sl.no 12 preserved, dispose on leave, export; independent numpy reference checks of both traces |
| 2c | 17:05 | Design note | — | Three.js is not packaged in the repo; the explorer is a dependency-free 2D-canvas 3D projection (no WebGL needed) |
| 3 | 17:08 | New requirement received: RIBA lifecycle Gantt + 3D progression | STARTED | see below |
| 4 | 16:35 | P1 Persistent project memory (SQLite + write-once content-addressed IFC store, immutable revisions/comparisons/decisions, four revision pointers, any-pair comparison, duplicate/reversion handling, hash-chained decisions) | DONE backend (dev-verified) | `test_project_memory.py` 13 tests incl. real V1→V3 engine run; `test_memory_api.py` 3 tests incl. restart simulation and connector rehydration |
| 5 | 16:35 | P2 RACI + rule-based review tasks (RR-01..RR-06 deterministic table, validation R and exactly one A, explicit-only assignment) | DONE backend | same tests |
| 6 | 16:35 | P3/P4 role views + permissions | BACKEND DEMO PERMISSIONS DONE (self-declared header; NOT secure); UI PENDING | memory_api.ALLOW table |
| 7 | 18:30 | Client blank viewer: root cause (client depended on an opened Project Memory comparison; Model Intelligence-only sessions never populate it) + fix via shared ensureModels() | DONE (dev-verified) | dev_controls/client_repro.py, correction_suite.py 178/178 |
| 8 | 18:45 | Lifecycle status register (append-only), Stage 2 scenario, stage-aware impact reasoning bound to the triggering revision, RACI link | DONE (dev-verified) | test_memory_api.py::test_03, suite |
| 9 | 19:20 | Project programme (dates, deadlines, milestones, proposals, adoption, demonstration programme), calendar Gantt, three modes, resizable split, full-screen, zoom, client programme view | DONE (dev-verified) | test_memory_api.py::test_04, correction_suite.py, restart_verify.py 9/9 |
| 10 | 19:30 | Wording: MLP = 40 development rows / 39 project IDs / 32 fitting + 8 validation | DONE | search of ui and docs |
| 11 | 19:35 | Earlier-sprint items not completed: feature-mapping CSV, Rhino verification, F-OBS-1, Nandini scoping document, MLP report | OPEN | see JURY_PLUS_HANDOVER.md |
