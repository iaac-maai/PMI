# A5: Integration readiness report (Stage 5.4B scheduling contract)

## Decision

| Question | Decision |
|---|---|
| **Scheduling integration of the A3 work packages** | **NO-GO** |
| Carrying A3 identity and provenance into the scheduler's contract | CONDITIONAL GO: possible today without changing the scheduler, under the conditions in §5 |
| Engineering review handover (A4 decision) | CONDITIONAL GO, unchanged |

The NO-GO rests on four hard blockers, each found in the repository and reproduced by test:

1. **The optimizer refuses real projects.** `solve()` and `prepare()` accept only `scope == "hypothetical_fixture_only"` (`pmi_core/optimization/engine.py:28`, `pmi_core/optimization/preparation.py:33`). Probe P01 returns `MODEL_INVALID`, "Controlled inputs only.". The published contract fixes `real_project_eligible: false` (`research/implementation/stage5_4b_integration/integration_contract.json:55`, `pmi_core/schedule_result.py:75`).
2. **Estimation and CPM are locked to one fixture IFC.** `pmi_core/estimation/engine.py:190-194` and `pmi_core/scheduling/fixture.py:74` require SHA `8932ed0e…`. Run on A3 V1, estimation exits with "Fixture scope only. Real-project estimation and release are disabled." (`evidence/estimation_gate_V1.log`).
3. **Approved engineering decisions cannot be entered.** `engineer_approved` is rejected (`input_states.py:14`, P06). The registry must hold exactly 88 PENDING rows (`registry.py:27`, P10). Unregistered IDs such as `EA-01` are rejected (P13). This is an intentional control, not a defect.
4. **No scheduling inputs exist for A3.** Durations, resources, calendars, crew modes, inter-package dependencies and accepted concrete quantities are all missing (`A5_Missing_Engineering_Inputs.csv`). The scheduler's own builder finds **0 of 615** activities schedulable on every A3 IFC.

Blockers 1-3 are scheduler-side controls. Clearing them is a decision for the Stage 5.4B owner, not for A5. Blocker 4 needs engineering input and approval, which A5 does not supply.

## Repository and method

| Item | Value |
|---|---|
| Repository | `https://github.com/iaac-maai/PMI.git`, read from the local clone `researchstudio/PMI ai` |
| Pinned commit | `d05e284b2bcdb61dd0dd455c0925d20fe1288504` (tree `caca4732…`, Chloe Hraibeh, 2026-11-22), `origin/main` fetched 2026-11-26 09:43 |
| Stage 5.4B lineage | `cf8f458` optimizer → `d72eda3` 84 mandatory criteria verified → `e14057e` application integration → `ee9676a` discrepancy register → `1342ca6` IFC4D export → `d05e284` |
| Pin source | **Chosen by A5.** The brief left the commit hash unfilled. Confirm `d05e284` or supply the intended hash. |
| Access | `git archive` into a session scratch directory. No checkout, branch, ref or working-tree change. The scheduler and its frozen fixtures were not modified in the repository. |
| Runtimes | IfcOpenShell 0.9.0.post1 and OR-Tools 9.15.6755, both matching the versions in the scheduler's own evidence |

A4 recorded the scheduler as only on Chloe's laptop. The same code is on `origin/main` of the shared repository and was fetched into this machine's clone on 2026-11-26.

## Tests run (read-only or isolated)

| Test | Result |
|---|---|
| Stage 5.4B unit suites (`test_engine`, `test_advanced`, `test_review`, `test_closure`) | **27 OK** (`evidence/test_stage5_4b_unittest.log`) |
| Stage 5.4B.3 integration suite, including end-to-end R0 IFC → CP-SAT | **5 OK** (`evidence/test_stage5_4b_integration_unittest.log`) |
| A5 contract probes P00-P13, P11a, P11b (`scripts/a5_contract_probes.py`) | **16 / 16 as expected** (`evidence/A5_contract_probes.json`). Control P00 reproduces the R0 optimum, 14,850 min. |
| Scheduler construction builder on A3 V1-V4 (`scripts/a5_construction_probe.py`) | Imports valid; 123 single-element packages; 615 activities; 0 schedulable; IFC SHA unchanged before and after (`evidence/A5_construction_probe_summary.json`) |
| Scheduler estimation on A3 V1 | Refused (fixture gate) |

The repository's acceptance record matches what was found: 86 criteria, 84 PASSED, 1 DEFERRED, 1 NOT_APPLICABLE (`research/implementation/stage5_4b/acceptance_matrix.csv`).

## 1. Field compatibility (A4 matrix updated)

`A5_Scheduler_Contract_Compatibility.csv` maps all 26 A3 fields to repository evidence. In A4, all 26 were `PENDING_EXTERNAL_REPOSITORY_ACCESS`.

| Class | Count | Fields |
|---|---:|---|
| DIRECTLY_COMPATIBLE | 1 | source_ifc_sha256 |
| COMPATIBLE_AFTER_DETERMINISTIC_TRANSFORMATION | 7 | work_package_id, membership_fingerprint, model_version, ifc_class, storey_global_id, element_global_ids, quantity_source |
| REQUIRES_TEAMMATE_B_ENGINEERING_INPUT | 3 | material_names (UI08), net_volume_m3, trade (UI14) |
| REQUIRES_ENGINEERING_APPROVAL | 2 | zone_id (EA-01/UI16), candidate_activity_categories (TX-01..06) |
| UNSUPPORTED | 13 | id_status, storey_name, element_tags, element_type_names, grid_refs, bbox, phase, storey_code, revision_impact_type, engineering_assumptions, engineering_approval_status, validation_warnings, unsupported_or_missing |

Notable findings:

- **A3 identity fields are rejected as optimizer fields.** `work_package_id`, `ifc_global_ids`, `membership_fingerprint` and `source_ifc_sha256` each return `UNSUPPORTED_CONSTRAINT` (P02-P05). The way through is the existing `evidence_ref` string together with `schedule_result()` metadata (P11).
- **`reference_id` cannot hold A3 identity on the R0 fixture.** It is the alias key for fixture-exception authorisation (`research/implementation/stage5_4b/controlled_metadata.py:22`, P11a). It does work on fixtures without exceptions (P11b).
- **A3 net volumes are verified IFC facts, but the scheduler does not accept them.** IFC `NetVolume` counts for placement only on single-material elements (`pmi_core/construction/engine.py:27-29`). 122 of 123 A3 elements have profile or layer material associations, so their concrete quantities resolve to `missing`. Teammate B has to supply `user_provided` concrete volumes with evidence.

## 2. Can the nine packages use the existing activity model?

**In structure, yes. In the existing generation pipeline, no.** The optimizer accepts the nine A3 package IDs as activity IDs and stops at the first missing value, `duration_minutes` (P12). The scheduler's construction layer, though, builds one package per element (max 1 element per package; `engine.py:146-154`) and emits no dependencies between packages (DR09, DR10 and DR11 are absent). A3's multi-element grouping and its package-to-package logic therefore have to come from an adapter outside the scheduler. Details: `A5_Activity_Mapping_Requirements.md`.

## 3. Provenance preservation

| Item | Preserved without a scheduler change? | Evidence |
|---|---|---|
| Source IFC SHA-256 | Yes: `pmi-schedule/1.source_ifc_sha256`. The scheduler's import hash equals A3's for V1-V4. | `schedule_result.py:53`; construction probe |
| Element GlobalIds | Yes per element (123/123 in each version). One GlobalId per activity. | `schedule_result.py:27` |
| Package GlobalId list | Only as a package record passed through unchanged (`work_packages[]`); not checked | `schedule_result.py:54`; P11 |
| Package ID and membership fingerprint | Yes, in `evidence_ref` (round-trip 9/9; objective unchanged) and in `activity_metadata` | P11 |
| Revision provenance across V1-V4 | **No.** Scheduler IDs are scoped to the model version (0/123 element or package IDs stable from V1). There is no revision model. Continuity has to be joined by GlobalId outside the scheduler. | `adapters/ifc.py:105`; construction probe |

## 4. Gate assessment (G1-G6, updated from A4)

| Gate | A4 status | **A5 status** | Basis |
|---|---|---|---|
| G1 Approved package grouping | NOT_PASSED | **NOT_PASSED** | EA-01..05 not approved. The scheduler cannot register them (P13). |
| G2 Approved sub-activity taxonomy | NOT_PASSED | **NOT_PASSED** | TX-01..06 not approved. Five of six map onto existing scheduler work items; inspection has no construction operation. |
| G3 Verified engineering quantities | NOT_PASSED | **NOT_PASSED** | The scheduler accepts concrete volume for 1/123 elements. Rebar and formwork are missing for 123/123. |
| **G4 Valid resource and calendar mappings** | PENDING_EXTERNAL_REPOSITORY_ACCESS | **NOT_PASSED** | Contract read at `d05e284`. No A3 activity has resources, crew modes or calendars. The real-project scope gate (P01) and the estimation and CPM fixture gates block any mapping. |
| G5 Activity-to-GlobalId provenance links | PARTIALLY_MET | **PARTIALLY_MET** | The carrier is now proven (P11) and the source hash matches. There are still no activities, links are not checked automatically, and package activities have no `ifc_global_id`. |
| G6 Controlled handling of revisions | PARTIALLY_MET | **PARTIALLY_MET** | The scheduler has no revision continuity (0/123 stable IDs). A2/A3 matching by GlobalId remains the only mechanism. The re-baselining rule is not approved. |

Gates passed: **0 / 6**. Integration gate: **NOT PASSED**.

## 5. Conditions for moving to GO

Scheduler owner, if they decide to (these are changes to the scheduler and outside A5):

- C1. A real-project scope, or a registered project scope, for `solve()`, estimation and CPM.
- C2. A verified route for approved engineering inputs and for approval IDs outside the current registry.

Engineering and Teammate B:

- C3. Decisions on EA-01..05, TX-01..06 and the scheduler's 88 pending approvals that apply to these work items.
- C4. UI06, UI08-UI17, UI21 and UI22 inputs, plus accepted concrete volumes (`A5_Missing_Engineering_Inputs.csv`).
- C5. Approved FS dependency definitions between packages (DR09/DR10, beam-slab), and a sequence choice per element so that no SS options remain.

A3/A4 side:

- C6. An adapter that applies AM-01..05 and the provenance rules in §7 of the mapping document, with automatic checking of GlobalId and fingerprint links (G5) and an approved re-baselining rule (G6).

## 6. Reproducibility finding (scheduler repository)

There is no `.gitattributes` file. The frozen manifests record SHA-256 of working-tree bytes, and the line-ending basis varies:

- `deliverable_manifest.json`: 50 files hashed as CRLF, 16 as LF;
- the C01 correction manifest: all CRLF;
- the Stage 5.3A `fixture_inputs.json`: LF.

A fresh `core.autocrlf=true` export fails 16 hash checks and 4 R0 tests. A `false` export fails the CRLF-hashed set instead, so no single setting passes all checks. All 67 files match their recorded hashes once line endings are normalised per file, so the content is intact. The tests above were run after that per-file alignment, done in the scratch copy only (`scripts/a5_eol_align.py`). A separate environment issue: OR-Tools crashed under the Anaconda interpreter (access violation in `CpSolver.solve`) and ran cleanly under standard CPython 3.12.

## 7. Limits of this assessment

- The commit pin was chosen by A5 (see above).
- No durations, costs, resources, calendars or schedules were created. The probes reuse the scheduler's own frozen R0 fixture and change only in-memory copies.
- No approvals were granted or recorded.
- **Evidence drift found, not caused by A5:** `02_Revisions/V4_Beams/PMI_Frame_V4_Beams.rvt` was last modified 2026-11-20 17:16, after the A4 freeze (16:53). Its SHA-256 is `84aee23e22602cdafc150473dcadb4600bfbbf68922b1c126fb46291d49266a3`; the A3 manifest records `908758ba…`. The V4 IFC still matches A3 (`a9b8f2f6…`), so this report is unaffected. The Revit change should be explained or reverted.
- Revit models, IFCs, A1-A4 evidence and the scheduler repository were not modified by A5. A5 wrote only to `09_A5_Scheduler_Contract_Compatibility/`. Nothing was committed or pushed.
