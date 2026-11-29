# S4: Automated and manual test report (2026-11-29)

**Command:** `tools/s4_run_all.py --express-python <express venv>`. **Result: ALL PASS** (`test_runs/S4_run_all_summary.json`). Logs are in `test_runs/`.

## Automated

| # | Test | Result | Evidence |
|---|---|---|---|
| 1 | Computational IFC build V1/V2 (0 unresolved cells) | PASS | `01_geometry_build.log` |
| 2 | Byte-reproducible rebuild in a separate process and folder | PASS (V1, V2 identical) | `02_geometry_reproducibility.json` |
| 3 | Independent geometry validation: 22 gate checks per version (elements, storeys, identities, C30/37, units, closed solids, volumes, 0 intersections, union preserved, quantities) | PASS 22/22 V1, 22/22 V2 | `S4_Geometry_Validation_Report.json` |
| 4 | Validator negative control: detects the 20 overlaps in the original prototypes | PASS | same report, `pairwise_intersections_original_m3` |
| 5 | IfcOpenShell schema validation | 0 errors (V1, V2) | `03_validate.log` |
| 6 | EXPRESS rules (separate venv; negative control injected a WR31 violation, which was detected) | 0 issues on the 2 computational and 2 accepted IFCs | `S4_Geometry_Validation_Report.json` `express_rules` |
| 7 | Pairwise intersection report | 72/72 pairs DISJOINT | `S4_Pairwise_Intersection_Report.csv` |
| 8 | Element and total reconciliation | 20/20 RECONCILED (12.320 / 13.510) | `S4_Element_Quantity_Reconciliation.csv` |
| 9 | Face/contact register | V1 74 faces / 16 contacts; V2 94 / 24; hand-checked C01, B01, S01 | `../nandini/` |
| 10 | S4 app: inherited S2 suite (14) | 14/14 | `07_app_tests.log` |
| 11 | S4 app: adapter, server, demo/fixture separation (10) | 10/10 | `07_app_tests.log` |
| 12 | S4 app: headless Edge self-test, **no schedule** | 15/15 checks | `S4_browser_selftest_no_schedule.json` |
| 13 | S4 app: headless Edge self-test, **synthetic fixture** | 26/26 checks | `S4_browser_selftest_synthetic_fixture.json` |
| 14 | Frozen S1 suite (read-only regression) | 12/12 | `08_s1_frozen_tests.log` |
| 15 | Frozen S2 suite (read-only regression) | 14/14 | `09_s2_frozen_tests.log` |
| 16 | S3 manifest | 188/188 PASS | `10_s3_verify.log` |
| 17 | Credential scan (live token in memory) over the package | 0 hits | `../S4_SHA256_Manifest.json` `credential_scan` |
| 18 | Originals (A1–A6.1, S1, S2, S3) unchanged before and after S4 | IDENTICAL, 597/597 files | `S4_Originals_Unchanged_Check.txt` |
| 19 | **Self-contained package**: ZIP extracted to an empty folder with no S1/S2/S3 alongside; `s4_package.py verify`, then `s4_run_all.py` | PASS: rebuild gives byte-identical IFCs (`f142bef8…`, `bb97ad70…`), validation gate PASS, app tests 26 (2 skipped: they compare against the original S1 folder) | run on 2026-11-29 |

**What the browser self-tests verify programmatically, in the PMI renderer only:**
- mesh keys equal the `application_id` values in the S4 crosswalk, for both versions;
- revision classes;
- API selection and selection events;
- multi-selection, isolate and reset;
- table selection;
- the exact empty-state text, with playback and comparison disabled;
- Gantt → elements (package-linked and `viewer.json`-linked many-to-many) and elements → activities;
- playback states against engine dates (computed independently in the test);
- the engine timezone label;
- play, pause and reset;
- V1/V2 schedule switching;
- missing cost shown as "not available" rather than 0;
- makespan difference;
- resource demand from the ledger.

**Synthetic fixtures are used only here:** `app/tests/fixtures`, IDs `SYNTHETIC-*`, dates in 2099, marker file plus red banner. A test asserts that no schedule or fixture exists in `app/data`.

## Manual (NOT RUN; needs your browser)

| Test | Protocol | Status |
|---|---|---|
| Official Speckle viewer, 18 version-element combinations | `viewer/S4_Viewer_Verification_Protocol.md` | NOT RUN, so identities stay UNVERIFIED |
| PMI renderer mouse picking (click, Ctrl+click, isolate, reset) | same document, last section | NOT RUN |
