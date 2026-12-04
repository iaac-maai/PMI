# Final R1 independent verification

**Conditional go for the December 3 jury demonstration.** R1 ran the IFC workflow, the untimed construction sequence, genuine experimental MLP inference and authenticated R0 playback at all three requested viewport sizes. Rehearse from the R1 path below. State that the nine descriptors are entered manually and that the output is experimental total-project `ProjDura` with an unverified unit. Keep Observatory 3D node picking and the native Rhino workflow out of the jury script. The earlier integrated freeze is the fallback if live inference is omitted or a clean release directory is required.

Reviewed December 2, 2026 on `development/pmi-autonomous` at `02233a8a23c827cbeb79c0740621bc6490f7d703`. Acceptance applies to the fingerprinted bytes and tested workflow. Engineering validation remains open. Scientific generalization was not established.

## Acceptance matrix

| Area | Verdict | Independent result |
|---|---|---|
| R1 manifest, registered payloads and dependencies | PASS | Both expected manifest hashes, all 92 R1 payloads, and all 411 dependency files match. The earlier release has 390 matching payloads. |
| R1 directory cleanliness | CONDITIONAL | Six pre-existing unregistered IFC copies under `connector_state/`. Their hashes and paths are recorded, and they stayed unchanged. |
| Protected provenance and combined baseline | BLOCKED | 6/9 registered worktree hashes match. The official integrity and combined baseline checks stopped at Stage 5.4c access denied. |
| Direct regression and reference suites | PASS | R1 64/64, direct baseline 83/83 and frozen three-element reference 17/17. |
| Model, preprocessing and genuine inference | PASS | Independent NumPy forward pass agreed with the pinned checkpoint, historical rows and live manual results. |
| Historical and grouped evaluation arithmetic | PASS | All ten held-out rows reproduced. Archived grouped metrics independently recomputed from 15 folds. |
| Scientific validity beyond the archived evidence | NOT ESTABLISHED | Ten held-out rows, negative mean grouped-CV R², 39 development project IDs and unknown target unit. The live card misstates the development row count as a project count. |
| R1 refusal and recovery | PASS | 30/30 independent API assertions passed. Sl.no 12 returns structured HTTP 422, with immediate valid recovery. |
| Descriptor comparison and context switch | PASS with scope limit | Equal, single and multiple changes, both refusal combinations and repeat verified. Browser binding reset across revision and project switches. API accepts and echoes well-formed caller labels. |
| Operator's exact 29.9291 → 32.1475 comparison | NOT VERIFIED | Subtraction confirmed. Exact revised descriptor payload unavailable in the reviewed request evidence. |
| Predict and browser layout | PASS | 81/81 across 1920 × 1080, 1600 × 900 and 1366 × 768. No uncaught browser errors. |
| IFC upload, untimed autoplay and controlled R0 | PASS | Original V1/V2 bytes, comparison, construction playback, three R0 meshes, 21 Gantt rows and advancing R0 playhead at all three viewports. V1/V3 and S4 switching checked at 1920 × 1080. |
| Rhino connector API and browser | PASS | 23/23 independent HTTP and browser checks, including active-revision retention after a mismatched submission. |
| Native Rhino integration | NOT VERIFIED | The connector was exercised using HTTP and Edge. No Rhino application session was used. |
| Engineering and research boundary enforcement | PASS | D13 active, 88/88 approvals PENDING, experimental inference separate from planning and cost, and O6 still unauthorized. |
| Engineering validation | NOT ESTABLISHED | The controlled demonstration does not confer engineering acceptance or a real-project authorization. |
| Observatory 3D node picking | KNOWN LIMITATION | F-OBS-1 remains disclosed. R1's graph module, snapshot and standalone assets match the earlier freeze where the error was independently reproduced. |
| Jury-plus | AWAITING INTAKE | Independent test specification prepared. Execution awaits Claude's explicit ownership release and frozen manifest. |

## Fingerprints, exclusions and operator path

| Artifact | SHA-256 |
|---|---|
| R1 `RELEASE_MANIFEST.json` | `9a2032c5584a8ea50dc22e6f5d961b164c5b7e03b83d6d8fce8bb0d7d7466329` |
| Earlier integrated `RELEASE_MANIFEST.json` | `fef136e1cb354fe2eacbbd0873920ce6f93546bf54711ac37438423acc23d4e9` |
| R1 `SHA256SUMS.txt` | `db13161d938995185b0d1e4702c9998dba1f664e8546081b6f6f53045e311537` |
| R1 model checkpoint | `67eecf4e02defeae87be8d7e34019835502a93289faa91abe3e144223f95632c` |
| R1 saved preprocessing | `86adb24d6437537432eb61b8787b3c619e1049fba7fadc88d7e4465571016378` |
| R1 model contract | `06c1d55d2959138c02adee3ceb237fc8b7b88db583e5a0afa04dd2723a8d91d8` |
| R1 offline ZIP | `9565de9c5825669a23fe58c0a05087c5c14eb5d2d4c88fc258debb72d0246c39` |

Both freezes were rechecked after verification. The R1 checksum list matched all 93 entries. The external inventories matched at 260 files for autonomous construction, 92 for integrated development and 59 for IFC upload rev3. The original Ahmed V1/V2/V3 IFCs, three registered R0 digests, Observatory and Nandini archives, and installed Plotly also matched their registered hashes. The manifest's `baselines.joblib` hash was verified against its repository source. The artifact is archival, absent from the bundled R1 directory and unused on the live inference path. The other seven model artifacts matched both their bundle entries and originals. The original training source hash also matched.

The six unregistered files were present at intake. Five are exact copies of Ahmed's V1, V2 or V3. The sixth is stored as a submitted revision and its digest is recorded with the others. The paths are consistent with connector persistence. The review establishes their presence and bytes, with no evidence identifying the operator who created them. No registered R1 file showed an operator modification. Connector tests used a verifier-owned server with temporary storage.

The R1 guide's working-directory example points to the superseded candidate. The launcher verified here is the one in `pmi_dec03_live_inference_r1`. Run from the repository root with an available port. Port 8827 was free and used for verification.

```powershell
Set-Location 'C:\Users\Chloe\PMI\PMI'
& .\.venv\Scripts\python.exe -B .\outputs\pmi_dec03_live_inference_r1\launch_impact.py --port 8827
```

Open the loopback URL the launcher prints. Port 8765 is the separate authenticated R0 route. Keep any existing services running. Verification reused the authenticated 8765 listener, left the service on 8797 in place, and shut down only the reviewer-owned service on 8827.

The R1 ZIP sidecar, CRC and all 95 member hashes passed. The archive uses the old `pmi_dec03_final_integrated/` directory name despite holding R1 bytes. Extract into a separate path and keep the earlier freeze intact. Live launch depends on the repository layout, pinned external directories, source IFC access, Windows Edge and the installed PMI environment including PyTorch 2.15.0+cpu, NumPy, IfcOpenShell and Plotly. A clean-machine live restore was outside the tested scope.

## Model and scientific evidence

The actual checkpoint specifies nine numerical descriptors in this order: `AreaSite`, `BuiltArea`, `TowerNum`, `TowerHgt`, `TowerFlr`, `BasementNum`, `AreaBase`, `UnitNum`, `AreaUnit`. Feature order agreed across checkpoint metadata, the saved transformer and the release contract. Its three weight tensors have dimensions `16×9`, `8×16` and `1×8`, with biases of lengths 16, eight and one. That gives **305 trainable architecture parameters** (160 + 136 + 9). The inference runtime freezes all parameter gradients. Both original training source and R1 runtime show ReLU after the first two layers, followed by a linear scalar output.

The saved feature pipeline uses median imputation followed by standardization. The JSON extraction matched the saved transformer on all 50 rows, with maximum difference 0. Live requests require all descriptors and reject missing values. The saved target inverse transform is `z × 8.967330979859266 + 40.6953125`. The output is rounded to four decimal places by the API.

I loaded only the pinned MLP checkpoint using weights-only mode and loaded the preprocessing only after matching its pinned original. I independently calculated all affine layers and ReLUs in NumPy. Maximum absolute discrepancy against the ten archived held-out predictions was **3.50 × 10⁻⁶**. The API's new forward passes matched independent numerical references for three manual descriptor sets, including values absent from the archived predictions. Repeated inputs produced identical values with distinct request IDs and increasing forward-pass counts. The source path runs the saved network in evaluation mode and returns the inverse-transformed scalar. The application uses archived values for historical comparison and evaluation labels.

| Evidence | MAE | RMSE | R² |
|---|---:|---:|---:|
| Independent checkpoint calculation, held-out rows | 2.685697 | 3.609219 | 0.865720 |
| Archived held-out MLP, rounded to six places | 2.685696 | 3.609219 | 0.865720 |
| MLP, independently aggregated archived grouped folds | 6.484518 | 8.469803 | −0.278146 |
| Ridge, independently aggregated archived grouped folds | 6.254475 | 7.762598 | −0.182355 |
| Fitted mean baseline, independently aggregated archived grouped folds | 7.263285 | 9.173151 | −0.321538 |

The 120 grouped prediction events cover 40 development rows across 15 folds, with 39 distinct project IDs and one repeated group, Pr29. The archived fold manifest's test row lists match the prediction file. All 15 fit/validation/test partitions were disjoint by row and project ID, and each development row appears once per repeat. The ten held-out IDs are disjoint from development IDs. The reported grouped metrics were recomputed from archived predictions. No fold model was refit. The live card's “40 projects” should be presented orally as **40 development rows, 39 project IDs, 32 fitting rows and eight inner validation rows**. Negative test-fold R² compares with the test-fold mean reference. The archived fitted-mean comparator itself scored −0.322, while Ridge outperformed the MLP on aggregate. There is no engineering or scientific validity claim from these results.

## HTTP refusal, recovery and original/revised comparison

Sl.no 12 contains AreaUnit 5164. Both the 32 fitting rows and 40 development rows span 838–5050 for this descriptor. That request returned complete HTTP 422 JSON with `out_of_domain`, `executed:false`, `prediction:null` and the range. It returned no archived substitute or historical-comparison number. Sl.no 5 succeeded immediately afterward at 29.9291. The pass counter advanced only for the valid follow-up. The browser removed the prior result during edit/refusal and displayed the withheld state at all three sizes. The server uses normal connection-close responses. All controls received a complete HTTP response and the client could issue the next request. The verifier server logged no `NoneType` exception or 5xx.

Malformed JSON, array root and incorrect media type returned structured HTTP 400. Missing descriptors, NaN, both infinities and invalid binding syntax returned structured HTTP 422. A well-formed unregistered project/revision pair was accepted and echoed. The endpoint treats these values as caller-provided context labels and checks their syntax. In the browser, accepted results must echo the requested context. The browser also uses a state key containing the project and revision-side digest labels. Fresh V1/V3 and registered S4 switches cleared any displayed output from the prior context.

| Independent comparison | Original | Revised | Revised minus original |
|---|---:|---:|---:|
| Identical descriptors | 44.1789 | 44.1789 | 0.0000 |
| TowerFlr 17 → 19 only | 44.1789 | 44.5507 | 0.3718 |
| Multiple changed descriptors | 44.1789 | 44.9357 | 0.7568 |
| Revised side withheld | 44.1789 | Withheld | No result |
| Both sides withheld | Withheld | Withheld | No result |
| Single change repeated | 44.1789 | 44.5507 | 0.3718 |

The browser displays equality text in the identical case and the numerical difference for each unequal valid pair. A missing-field side also suppressed the difference in the independent API control. The operator's two observed rounded values subtract to 2.2184. Sl.no 5 provides the historical 29.9291 provenance. A search of the frozen R1 and initial live-inference control captures did not recover the exact revised request behind 32.1475, so the exact operator comparison remains unverified.

## Browser and connector observations

Installed Edge ran the frozen Predict browser control at all three requested resolutions, with real pointer navigation and manual typing. Its 81 assertions and 30 prediction exchanges covered layout, in-domain historical inference, manual edits, clearing, range refusal and recovery, valid and withheld comparison, and return to the construction viewer. The supplemental controls verified 31 architectural change rows including 30 dimensional rows, 327 unique affected activities and 2,042 attribution records for V1/V2, and actual autoplay movement before switching to Predict. At 1920 × 1080 they also verified V3 added scope and the S4 project switch, no stale output, and exact comparison arithmetic. The R0 iframe authenticated and showed three geometry meshes, 21 timed Gantt rows and an advancing clock and playhead at every size. The supplemental browser records retain expected console messages from deliberate HTTP 422 responses.

The first supplemental script tried to click the already-disabled Reset button at Stage 0. A later supplemental attempt hit Chromium's inspector-body cache limit when the verifier tried to copy the large V3 response. The final targeted replay read the application's bound state instead and passed. These were verifier harness issues. Logs and screenshots are retained for transparency.

The isolated connector service registered V1 by byte digest, polled V2 and V3 revisions to completion, verified project/workspace identity and exact served IFC bytes, and left V3 active after a different IFC project was rejected. Invalid JSON, absent name, malformed IFC, early revision, locked baseline and an inactive second project produced the expected responses. The browser opened the connector link, loaded V1 and active V3 and showed the `REV-0002` banner and construction view. This verifies the HTTP adapter and browser binding. Native Rhino or Grasshopper export, scripts and UI were outside the executed scope.

## Engineering, authorized checks and jury use

The two approval CSVs contain 75 and 13 distinct rows, all PENDING. D13 is active, AP-TOL is unset, M-A is open, Option A stays within compatibility scope, O6 is unauthorized and real-project eligibility is false. Uploaded and registered-pair assessment paths are untimed. The independent boundary inspection traced the inference result to the experimental presentation UI. The generated sequence still derives from IFC and rules. No result path into CPM, CP-SAT, cost or qualified IFC descriptors was found. No training was invoked during this review, and no training entry point is used by the reviewed live workflow.

Nandini's five archive payload hashes match. The benchmark data and integration code are byte-identical to the earlier independently reviewed release. They retain the historical S4 scope and production compiler stored-observation wording. The expected benchmark was not supplied to generation. No engineering approvals or RC promotions were made. F-OBS-1 is explicitly disclosed with the call-stack error and observed selection behavior. Its prior independent reproduction remains applicable to the byte-identical Observatory assets. R1 Predict workflows remained usable.

Authorized integrity and combined baseline scripts both stopped on `PermissionError` reading protected `stage5_4c/closure_report.md`. The provenance check reported three unavailable worktree hashes for Stage 5.4c and zero fresh-clone defects under the registered line-ending rules. The 83 direct baseline tests, 17 frozen reference tests and 64 candidate tests passed separately. Those results do not clear either repository gate. No release, original source, protected file or manifest was edited. No commit or push was made.

For the jury, use the actual IFC comparison and untimed sequence first, then demonstrate Sl.no 5, one controlled manual change and the Sl.no 12 refusal. Present the earlier integrated freeze as the fallback. The jury-plus candidate has no acceptance from this sprint, pending explicit release and a frozen manifest.

## Evidence index

- [Release and dependency fingerprints](release_fingerprints.json) and [post-review recheck](post_review_recheck.json)
- [Model reproduction, raw feature order and comparison vectors](model_reproduction.json) and [grouped split verification](grouped_cv_split_verification.json)
- [Independent negative controls and comparison requests](negative_controls_and_comparison.json)
- [Predict browser results](browser/prediction_browser_suite.json), [supplemental rehearsal](browser/supplemental_rehearsal_final.json) and [final context-switch rehearsal](browser/context_switch_rehearsal.json)
- [Historical inference screenshot](browser/predict_1920x1080_success.png), [refusal screenshot](browser/predict_1366x768_rejected_AreaUnit_5164.png), [R0 playback screenshot](browser/1920x1080_R0_playback.png) and [connector screenshot](browser/connector_1600x900.png)
- [R1 server log](server_r1_8827.log), [connector server log](server_connector.log) and [connector results](connector_verification.json)
- [Engineering boundary evidence](engineering_boundaries.json), [authorized integrity results](authorized_integrity_checks.log) and [direct baseline results](baseline_direct.log)
- [Exact commands and controls](VERIFICATION_COMMANDS.md) and [jury-plus independent test specification](JURY_PLUS_INDEPENDENT_TEST_SPECIFICATION.md)
