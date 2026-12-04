# Synthetic IFC fixtures (hypothetical_fixture_only)

Three SYNTHETIC reinforced-concrete IFC4 models, independent of S4 and of each other. `real_project_eligible: false`; no approval, duration, cost or schedule is implied.

| File | Purpose |
|---|---|
| `small_frame.ifc` | single level, L layout, 3 columns (0.30x0.50), 2 beams, 1 L-shaped slab, no footings |
| `multistorey_core.ifc` | 3 storeys (0, 3.2, 6.0; top 8.8), pad and strip footings, 3-wall core continuous over all storeys, columns/beams/slab per storey, roof slab; storey 2 is deliberately named "Level 99" |
| `edge_cases.ifc` | wall + slab pair, steel beam, stair, window (unsupported), column without representation, column without storey |

Regenerate from the repo root: `.\.venv\Scripts\python.exe -B outputs/pmi_autonomous_construction_20261202/fixtures/make_fixtures.py [out_dir]` (rewrites the IFCs and `manifest.json`). Output is byte-stable (GlobalIds from uuid5 by file/class/name, fixed header timestamp, hash-ordering sorted); checked across PYTHONHASHSEED values. `manifest.json` holds sha256, counts, storeys and the expected phase properties.

Revised variants for tests (written to a temp dir, not committed): `small_frame_revised(path)` and `multistorey_core_extra_storey(path)`. Unchanged elements keep their GlobalIds.

Tests: `.\.venv\Scripts\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p test_fixtures.py`.
