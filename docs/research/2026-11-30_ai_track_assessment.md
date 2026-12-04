# AI track assessment (Phase 4): PyG, GNN and LSTM for PMI

- Generated: 2026-11-30. Branch `development/pmi-autonomous`. Author: PMI research specialist.
- Mode: read-only research. No training, no installation, no downloads beyond landing-page fetches. Only this file was created.
- Scope: `hypothetical_fixture_only`. Nothing here is validated or approved. All 88 engineering approvals remain PENDING. D13 is active: actual S4 data is never used for training or scheduling.
- Evidence level (per `pmi-research-methodology`): repository-audit statements are level-1 (documents and artefacts read). Nothing here reaches level 2 or 3. Proposals are labelled "proposal", not decisions.
- Convention: "Repo" = read in the repository (path given). "Source states" = public web landing page, fetched 2026-11-30. "Inferred" = my inference.

## 0. Bottom line

1. PMI already has a working, tested GraphSAGE pipeline (`research/gnn/`). Its only real-data result is weak: on DSLIB, no model beat "actual = planned"; on Cambridge, GraphSAGE beat its matched no-graph ablation on development data by a small margin (-2.79 days mean block MAE) with R2 about 0.
2. The Cambridge figures you previously reported are all confirmed by repo files (section 2), with one added caveat: zero fully provenance-supported candidates and zero verified labels.
3. No existing dataset gives (a) BIM-linked elements, (b) typed dependencies, (c) real actuals, (d) repeated timestamped observations at once. LSTM work on real data is not currently feasible; no LSTM code exists in the repo.
4. A defensible next step is a synthetic, simulator-labelled GraphSAGE experiment (section 5) that tests whether message passing recovers resource-sharing structure. It is a pipeline and architecture test, never accuracy evidence for real projects.
5. The learned layer would be advisory only. It must not replace geometry, engineering, CPM or CP-SAT.

## 1. Audit of existing learning work

Classification key: **T+E** trained and evaluated; **FROZEN** protocol/results frozen, not to be rerun; **EXPL** exploratory; **INC** script only, no model/result.

| # | Item | Evidence | Class | Notes |
|---|---|---|---|---|
| E1-E3 | Stage 1 `duration_v1`, Mendeley tabular MLP (target ProjDura, unit unverified) | `research/evaluation/stage4_0a/stage4_0a_evaluation_report.md` L34-36, L192-246; files `models/duration_v1/{model.pt,metrics.json}`, `data/processed/duration_validation*/…/model.pt` (20 fold checkpoints) | T+E | E3: ridge MAE 6.25 d, MLP 6.48 d, all negative mean R2 (L236, L243). Not a usable predictor. |
| - | `models/cambridge_duration_v1/mlp_state.pt` | `Glob` found the file only | UNKNOWN | I found no report tying this file to a protocol. Not audited further; treat as unclassified. |
| E4 | GNN on synthetic schedules (`models/gnn_synthetic`) | Stage 4.0A report L37, L248-298; `research/gnn/README.md` L29-31 | T+E (synthetic) | Planted neighbour rule; GNN MAE 0.80 d vs MLP 1.63 d. Report L285: "pipeline test, NOT evidence of real-world accuracy". Stage 4.0A L664-666: per-epoch histories and fold checkpoints not saved. |
| E5 | GNN on DSLIB, all G/G (53 projects, 17 groups) | Stage 4.0A L38; `research/gnn/README.md` L32 | T+E, negative | Plan MAE 2.69 d beats MLP 3.09 and GNN 3.01. Overrun AUC folds 0.40-0.57. |
| E6 | GNN on DSLIB filtered | Stage 4.0A L39, L371-423; README L33 | T+E, negative | Plan 3.37 d beats GNN 3.56. |
| E7 | Cambridge classical models (median, ridge, RF, MLP), Stage 2.3E | Stage 4.0A L40, L433-500; `data/processed/stage2/cambridge_experiment_design/holdout_protocol.json` | FROZEN | A held-out evaluation on the 99 locked blocks already happened. They must not be reused to confirm anything. |
| E8 | Cambridge GraphSAGE vs matched no-graph (Stage 3.7), 15+15 runs | `research/gnn/cambridge_training_results.md` L1-17; Stage 4.0A L502-573 | FROZEN, development-only | Mean block MAE: graphsage 41.59, no_graph 44.38, median 50.84, ridge 47.01. Diff -2.79 d, CI [-4.21, -1.76]. R2 0.014; RMSE about 100 d (L552-567). Limitations listed there: seed spread comparable to the effect; relation types merged; lags omitted; cycles retained; executed protocol differs from the 3.7B proposal. |
| - | `research/gnn/*.py` (`model.py`, `cambridge_model.py`, `graph_schema.py`, `train*.py`, `evaluate_overrun.py`, `dslib.py`, `datasets.py`) | Glob of `research/gnn/` | Code backing E4-E8 | A script is not a model. Only the runs above count. |
| - | `training/{audit_cambridge,design_cambridge_experiment,review_cambridge_feasibility,train_model,validate_model}.py`, `scripts/*` | Glob | Support scripts; audits are not learning | `scripts/` is the legacy midterm prototype (change detection, schedule engine). |
| - | Stage 5.6 ML | `CLAUDE.md`, `pmi-ai-decision-science` skill: NO-GO (no IFC-linked actual durations) | NOT STARTED | Verdict taken from project instructions, not re-derived here. |
| - | LSTM / GRU / `HeteroData` / `to_hetero` | `Grep` over `*.py`: no match for LSTM, GRU, HeteroData | NONE | Existing PyG use is homogeneous `SAGEConv` only (`research/gnn/model.py:18,35-36`, `cambridge_model.py:15,23-24`). |

Checkpoints: `models/gnn_*/model.pt` and `models/gnn_cambridge/checkpoints/*.pt` exist locally (Glob). The `research/gnn/README.md` L15 and `cambridge_training_results.md` L17 say they are git-ignored. `pmi-ai-decision-science` states "no checkpoint is fit for use". I did not load any checkpoint.

Known unresolved conflict (kept, not resolved): E4/E7 `model.pt` mtime precedes the run log (Stage 4.0A L22, L28).

## 2. Cambridge dependency audit

### 2.1 Verification of previously reported figures

| Reported figure | Verdict | Quote and location |
|---|---|---|
| 444,156 audited activities | CONFIRMED | `data/processed/stage2/cambridge_audit/audit_summary.json` L11: `"activities": 444156`; `feasibility_summary.json` L2: `"audited_records": 444156` |
| 180,137 exploratory-eligible | CONFIRMED | `feasibility_summary.json` L9: `"exploratory_retrospective_eligible": 180137`. Derived from 180,335 structural candidates (L4) minus 123 outcome-text and 75 context exclusions (L14-17); 180335 - 198 = 180137 (arithmetic check, mine). |
| 268 source project IDs | CONFIRMED | `feasibility_summary.json` L10 `"structural_project_IDs": 268`, L11 `"exploratory_project_IDs": 268`; 299 project IDs in total (L18) |
| 169 conservative blocks | CONFIRMED | `feasibility_summary.json` L13 `"exploratory_conservative_blocks": 169`; `holdout_protocol.json` L17-23 (169 total, 99 test, 70 dev). Note that `grouping_scenarios.conservative_group` is 192 over all 299 IDs (L19-23); 169 of those hold eligible rows (inferred). |
| zero fully provenance-supported prospective training candidates | CONFIRMED, stronger form | `feasibility_summary.json` L36 `"fully_provenance_supported_candidates": 0`; L24 `"independently_verified_project_groups": 0`; L38 `"verified_original_baseline_feature_count": 0`; L39 `"verified_labels_released": 0`; L45 `"prospective_pre_execution_prediction_justified": false`; L44 `"retrospective_exploratory_experiment_justified": true`. `audit_summary.json` L928-929: `"verified_labels": 0`; L874 `"independent_projects_verified": 0`. |

Label class, quoted (`feasibility_summary.json` L47): "Exploratory reported timestamps; not verified historical ground truth, adjusted AOD, working duration or IFC delay". The target is reported elapsed calendar days (L46).

Largest conservative block: 96 project IDs, 99,636 activities, 55.3% of eligible rows (L25-27). This dominates any pooled metric.

### 2.2 Raw-file schema (first lines only, not parsed)

I read the first 8 lines of `data/raw/cambridge/JPF_Anonymised_Project_Data.json` (via a bounded regex, line-length capped) plus one match for `Activity_Relationships`. Observed: top key `Projects`; per-project key `"26256"` with `Project_ID`, `UK_Region`, `Project_Type`, `Earliest_Project_Start_Date`, `Status_Data_Date`; activities carry `Activity_Relationships`, a nested object keyed by predecessor ID (line 41-42). All further field facts below come from the repo audit dictionary, `data/processed/stage2/cambridge_audit/data_dictionary.csv`, not from me reading the raw data.

| Topic | What exists (dictionary row) | Limitation stated in the repo |
|---|---|---|
| Project IDs | `Project_ID` (299 records, row 35), `Projects` map | "ID is not proof of independent projects" (rows 32, 35) |
| Activity IDs | `Task_ID` (row 22); `Task_Type:` duplicates `Task_ID` for all 444,156 (`audit_summary.json` L19) | Reused across projects: 7,718 shared task IDs, 96 project pairs (`audit_summary.json` L865-867) |
| Predecessor/successor | `Activity_Relationships` present for 404,358 of 444,156 activities (row 3); relationship records 758,285 (rows 40-43). Only predecessors are stored; successors are derived. | Predecessor "may refer outside the local project" (row 42) |
| Relationship types | `Relationship_Type`, 5 distinct values, e.g. PR_FS, PR_FF (row 43) | In the 163 development projects: FS 412,679; SS 43,657; FF 43,534; SF 2,447; `PR_FF1` 1 (`research/gnn/cambridge_graph_feasibility.md` L33) |
| Lags | `Lag`, range -48,000 to 23,184, 4,713 negative, 709,785 zero (row 40) | Unit unverified ("working/calendar units not supplied") |
| Planned timestamps | `Planned_Start_Date`, `Planned_Finish_Date` on all 444,156 (rows 20-21) | "potentially revised rather than original" |
| Actual timestamps | `Actual_Start_Date` (267,490 present), `Actual_Finish_Date` (258,352 present) (rows 4-5) | Reported; "target_audit_only_exclude_from_inputs" |
| Baseline duration | `Original_Duration_Estimate(ODE)` (row 18) | "units and original-issue provenance unresolved"; `feasibility_summary.json` L38: 0 verified original-baseline features |
| Calendars | `Calendar_ID` only (row 7); `audit_summary.json` L875: `"calendar_definitions_found": false` | No working hours or holidays |
| Repeated progress observations | None. One `Status_Data_Date` per project (row 37); `Physical_Percent_Complete` is a single value per activity (row 19) | `cambridge_graph_feasibility.md` L57: "Earlier snapshot of the same schedule: None available" |

Consequence (inferred): Cambridge is a single-snapshot cross-section. It cannot support an LSTM over time.

### 2.3 Graph-quality statistics: stated vs NOT_COMPUTED

Only the existing report `research/gnn/cambridge_graph_feasibility.md` states these, and only for the 163 development projects (70 blocks, 305,681 activities). I did not compute anything.

| Statistic | Value stated | Scope | Location |
|---|---|---|---|
| Relationship records | 502,318 | development | L28 |
| Resolved in same project (edges kept) | 494,853 (98.5%) | development | L29 |
| Missing/unresolved refs, dropped | 7,465 | development | L30 |
| Self-loops / duplicate pairs | 0 / 0 | development | L31 |
| Activities with `null` relationship map | 30,770 (10.1%) | development | L32 |
| Projects with a precedence cycle | 34 (2,651 nodes in cycles) | development | L36 |
| Cross-project links | Handled by dropping unresolved IDs; shared IDs are identifier collisions (7,839 of 7,840 differ in description) | development | L46 |
| FS links where the successor started before the predecessor finished | 20.1% of 242,668 | development, labelled-both-ends | L52; shows the logic was not rebuilt from as-built dates |

| Statistic | Status |
|---|---|
| Relationship coverage, missing refs, duplicates, cross-project links, cycles over the **locked 99 blocks** | NOT_COMPUTED, and must stay so (locked; do not parse) |
| Same statistics over the **full 299 projects** | NOT_COMPUTED (no report found) |
| Stability of relationships over time | Cannot be tested (no earlier snapshot) |

Rule kept: no dependency is inferred from timestamp order.

### 2.4 Implications for the AI track

- Cambridge supports at most an exploratory, retrospective, development-only study. Its edges are as-exported at the status date and may have been edited during execution (graph feasibility L48).
- It must not be used to confirm any claim with the 99 locked blocks (`pmi-ai-decision-science`; Stage 4.0A L566).
- It carries no BIM, no resource, no geometry and no support information. It cannot train the proposed PMI element/support/resource graph.
- Refs: DOI https://doi.org/10.17863/CAM.53890 and https://github.com/fitzsimmonsjp/fitzsimmons_method_data were not re-fetched; the repo inventory records CC BY 4.0 (`research/datasets/cambridge_dataset_comparison.md` L9). The `master_dataset_inventory.csv` row for Cambridge was not located by my grep (pattern limits); licence taken from the comparison document. Check the CSV row before any new use.

## 3. External dataset suitability matrix

Fetched 2026-11-30. WebFetch summarises pages with a small model; field lists are as stated on the landing page only. I downloaded nothing.

| Dataset | Licence (source states) | Availability | Fields actually stated | Status | Suitability (inferred) |
|---|---|---|---|---|---|
| AWOPS building status, https://zenodo.org/records/6546609 | CC BY 4.0 | Open on Zenodo; 8.6 kB total | `Activities.csv`; 9 `progress_data_day{2..30}.json` snapshots covering 7 Mar-11 Apr 2022 | **Landing page only; files not downloaded.** Field contents unverified. | Only a repeated-snapshot candidate found. 9 snapshots of one renovation, hundreds of bytes each, so a toy for an LSTM pipeline test, not training evidence. |
| Power-plant work-package delays, https://zenodo.org/records/21929174 | CC BY 4.0 | Open; one 16.7 kB xlsx. Page also lists 2.2 MB total (mismatch; may be incomplete listing) | "Longitudinal records of schedule delays for individual work packages" across Projects A, B, C | **Landing page only; unverified.** Page states publication date 14 Aug 2026 | Possibly time-series of delays; only 3 projects; no dependencies or geometry stated. Verification of file needed. |
| Everse Buildings.Historical.Data, https://github.com/EverseDevelopment/Buildings.Historical.Data | README: MIT (page does not show LICENSE text) | Public GitHub; CSV of ">70" Primavera schedules | Fields not stated on the page | **Repo already holds a local copy**: `data/raw/everse_p6/{manifest.csv,selection.csv,SOURCE_LICENSE,...}` (Glob). Rights: `research/datasets/cambridge_alternative_shortlist.md` L47-48: the e-verse files came from a blog post that gives no owners/licence; MIT applied to data e-verse did not create. `CLAUDE.md`/`pmi-data-engineering`: "provenance and rights unclear; internal research only". | External validation only, after dedup and rights decision by the lead. Not for pooled training. Shortlist L108 values its typed dependencies, lags and calendars. |
| Schependomlaan, https://github.com/semantecture/DataSetSchependomlaan | README: use "for scientific and academic purposes"; LICENSE text not shown on page. Repo inventory says CC BY 4.0 (README) with repo NOASSERTION (`master_dataset_inventory.csv` row A-SCH) | The given URL is a fork (0 stars). Local copy exists: `data/raw/SCHEPENDOMLAAN`. The repo's audit cites `openBIMstandards/DataSetSchependomlaan` | IFC design and as-planned models, XML plan, event logs, as-built point clouds, comparison spreadsheet. Dated as-planned snapshots weeks 26-37 (page states; year not stated) | Local and audited. `research/gnn/new_dataset_audit.md` L9, L28, L108: 1 building, 73 element-linked tasks, **no actual dates**; "cannot provide supervised duration or delay labels". Page warns some files contain errors and one event log has fabricated actors. | Rejection/ingest and external case study only. Weekly as-planned snapshots are a possible revision-correspondence test fixture, not labels. |
| Wuhan, https://doi.org/10.1080/13467581.2023.2278887 | Unknown | DOI redirects to tandfonline; **HTTP 403** | Unknown | **UNVERIFIED** (publisher blocked). Title, data and licence not seen. | Cannot assess. |
| BIM/GNN bridge, https://doi.org/10.1080/17538947.2025.2564903 | Unknown | DOI redirects to tandfonline; **HTTP 403** | Unknown | **UNVERIFIED** | Cannot assess. |
| LSTM work templates, https://doi.org/10.1016/j.aei.2020.101198 | Unknown | DOI redirects to Elsevier linkinghub; page returned only "Redirecting" | Unknown | **UNVERIFIED** | Cannot assess. |

Notes: the three papers are bibliographic references I could not read. Do not describe their methods, results or data from memory. Access via the university library or an access request to the authors is the path; any such request is the lead's decision. None of the seven yields real labelled data with BIM element links, typed dependencies and repeated actuals together (inferred).

## 4. Proposed PyG graph contract (proposal, activity-level first)

Status: proposal for lead review; not a decision, not implemented.

### 4.1 Data vs HeteroData

- **Phase A, activity level (recommended first): `torch_geometric.data.Data`** per project, activities as nodes, one edge set (precedence) plus an optional second edge set stored as `edge_index_resource`. This mirrors the existing `research/gnn/cambridge_model.py` (separate forward and backward `SAGEConv`) and allows direct comparison to existing runs.
- **Phase B, element/activity/resource: `HeteroData`**, only after Phase A shows the edge types add information on synthetic data. `HeteroData` brings typed relations and `to_hetero`/`HeteroConv`. Cost: more code and more per-type parameters on small data.
- Rationale (inferred): small graphs, CPU budget, and a single ablation question per step.

### 4.2 Node types

| Node | Identity | Key attributes (units) | Provenance tag |
|---|---|---|---|
| element | IFC `GlobalId` (opaque string; never integer-reused) | volume m3, area m2, length m, height m, class, storey index; SI | `ifc_extracted` or `synthetic_generator` |
| activity | `activity_id` (PMI work-package ID) | planned duration min (calendar minutes), early start, float, critical flag (CPM output as input features only if CPM was computed from the same planning-time data) | `pmi_planning` or `synthetic_generator` |
| resource | `resource_id` (crew or equipment class) | capacity (integer crews), productivity unit/h | `contract_input` or `synthetic_generator` |

### 4.3 Edge types

| Edge | Direction | Units / attrs | Identity | Provenance and rule |
|---|---|---|---|---|
| geometric contact | element <-> element (undirected, stored both ways) | contact area m2, gap mm | GlobalId pair | `geometry_derived`. **Contact never implies support.** |
| declared support | supporting element -> supported element | none (boolean, declared) | GlobalId pair | Only from explicit source: authored relationship, engineering rule input, or an engineer's declaration. Missing declaration means no edge. Contact edges are not promoted to support, ever. In PMI the support/stability rules are pending approvals (pending). |
| precedence | predecessor activity -> successor activity | type (FS only in core CP-SAT; SS/FF/SF only if the source states them), lag in minutes | activity ID pair | `engineering_rule` or `source_exported`. Never inferred from timestamp order. |
| resource sharing | activity -> resource ("uses") plus derived activity <-> activity co-use | demand units; derived edge carries shared resource ID | (activity, resource) | `contract_input`. Derived co-use edges are a view, built at graph-build time. |
| revision correspondence | element(v1) <-> element(v2) | match type (same GlobalId, split, merge, new) | GlobalId pair across versions | `ifc_change_detection` (Stage 5 change channels by GlobalId). Cross-version only. |
| element -> activity (assignment) | element -> activity | quantity share | GlobalId, activity ID | `rule_csv_mapping` |

### 4.4 Rules

- Every edge and node carries `provenance` and `scope` fields (`hypothetical_fixture_only`). A graph builder must refuse mixed provenance without an explicit flag.
- Targets live outside the graph tensors under `y_*` with `label_origin = simulator`. Planning-time features and labels have disjoint column sets (leakage section 7).
- SI units; time in calendar minutes, as `canonical_data_contracts.md`. Original units are retained in provenance.
- The learned score is advisory. The CPM and CP-SAT remain the schedule authority.

## 5. Synthetic GraphSAGE experiment protocol (proposal)

Purpose: test whether message passing over precedence plus resource-sharing structure recovers a quantity that is not a closed-form function of the node features. Result level: a pipeline and architecture test on simulator data. It supports no claim about real projects, S4, or PMI accuracy. (Same status as E4: Stage 4.0A L285.)

### 5.1 Generator (independent)

- A standalone generator under a new directory. It must **not** import `pmi_core.scheduling`, `pmi_core.optimization` or the CPM code. It uses its own serial schedule generation scheme (an independent implementation) so that the label is not produced by the code that supplies baseline features.
- Project families: parameterised topology families (e.g. frame-like multi-storey, linear/repetitive, branched, wide-parallel), each with its own random seed stream. Per project: 30-150 activities, 1-5 resource classes with capacity 1-4, FS precedence (and optional SS with lag in a separate sensitivity set).
- Stochasticity: lognormal duration noise per trade and per-resource disruption events. Seeds are logged.
- Hypothetical declaration: every generated record carries `hypothetical_fixture: true`, `label_origin: simulator`, `real_project_eligible: false`.

### 5.2 Targets (not the deterministic formula)

| ID | Target | Why it is not a trivial function of node features |
|---|---|---|
| Y1 | Resource-induced waiting minutes per activity: `actual_start - max(predecessor finish times)`, under capacity-constrained execution with stochastic durations | Depends on which other activities compete for the same resource at that time, which is non-local and only visible via resource-sharing edges |
| Y2 | Actual duration / planned duration ratio (log) including disruption events | Mixes noise and neighbour-propagated disruptions |
| Y3 (optional) | Start-time slip relative to the unconstrained CPM start | Tests whether the model learns the CPM-versus-resource gap |

Primary target: Y1. Planning-time features exclude any resource-constrained schedule output and any realised duration. A deterministic formula baseline (planned duration, CPM float) is computed from planning-time inputs only.

### 5.3 Baselines and ablations

| Arm | Description |
|---|---|
| B0 engineering formula | CPM-based expectation using planning-time float and zero waiting; plus global/per-trade median |
| B1 linear | Ridge on node features and simple aggregated counts (degree, same-resource count) |
| B2 tree | Gradient boosting (scikit-learn 1.9.1 is in `.venv`) on the same features |
| B3 MLP, no edges | Matched capacity to GraphSAGE; mirrors `cambridge_model.py` no-graph arm |
| B4 GraphSAGE, precedence only | |
| B5 GraphSAGE, precedence + resource-sharing edges | The test arm |
| B6 edge ablation | B5 with resource edges removed, then with precedence removed |
| B7 shuffled edges | B5 with edges rewired by degree-preserving shuffle (tests that real structure, not edge count, matters) |
| B8 oracle-feature control | A feature "number of co-resource activities overlapping" added to B1/B2 to show how much a hand-made aggregate captures. If B2 with this feature matches B5, the graph adds nothing. |

### 5.4 Splits, seeds, budget

- Splits are by **project family**: the families used for validation and test are disjoint from the families used for training. Further: a held-out **topology** family never seen in training (out-of-family). Suggested 8 families: 5 train, 1 validation, 2 test (proposal).
- Sizes (proposal): 600 train, 100 validation, 200 test projects; at most about 90k labelled activities.
- Seeds: 5 model seeds per arm; generator seed list fixed in a pre-registered `protocol.json` before any training; the test split is opened once.
- Metrics: MAE and RMSE in minutes, per-project macro MAE, Spearman rank for Y1; paired bootstrap over projects; report effect against B2 and B7 with intervals. Success criteria are pre-registered (e.g. B5 beats B3, B2 and B7 with the bootstrap interval excluding zero on held-out families). The criteria values are the lead's to set. I propose none as a decision.
- Failure is a valid outcome and is reported.
- CPU budget (proposal): hidden 64, 2 layers, up to 150 epochs with patience 15 (as E8). Total wall time at most 45 min, RAM at most 4 GB, one process. For scale, Stage 3.7 ran 30 GraphSAGE/no-graph runs on 144k labelled rows in 1,505 s on CPU (`cambridge_training_results.md` L3); a 90k-activity synthetic study at the same architecture should be of the same order (inferred, not measured).
- No S4 data, no Ahmed's model, no Cambridge, no Everse in this experiment (D13; rights).

### 5.5 Reporting rules

State dataset, partition, target and transformation for every number. No cross-experiment ranking against E1-E8. No wording such as "validated".

## 6. LSTM feasibility and hybrid proposal

### 6.1 Requirements for an LSTM

An LSTM needs sequences of timestamped observations per activity or per project (progress snapshots, status updates, daily logs), with a defined forecast target and a persistence baseline.

### 6.2 What exists

| Candidate | Repeated timestamped observations? | Verdict |
|---|---|---|
| Cambridge | No: one `Status_Data_Date` per project; no earlier snapshot (`cambridge_graph_feasibility.md` L57; `data_dictionary.csv` rows 19, 37) | Not feasible |
| DSLIB | Only the last tracking period is labelled (`research/gnn/README.md` L66) | Not feasible |
| Schependomlaan | Weekly as-planned snapshots exist (weeks 26-37, per the landing page); no actual dates (`new_dataset_audit.md` L68) | Planned revisions only, no outcome sequence |
| AWOPS | 9 progress snapshots (landing page; contents unverified) | Toy-scale only; verify first |
| Power-plant delays | "Longitudinal" per work package, 3 projects (landing page; unverified) | Possible, unverified |
| Everse | Progressed P6 updates per shortlist L108, but rights unclear | Not for training |
| S4 | Excluded by D13 | Excluded |
| Papers (Wuhan, bridge, LSTM templates) | Unverified | Unknown |

Conclusion: an LSTM is **not currently justified on real data**. A synthetic LSTM test is possible but only as a pipeline test.

### 6.3 Baselines if ever attempted

Persistence (last observed delay carries forward), linear trend, exponential smoothing, plus a GRU/LSTM with identical inputs and a lag-window ridge model. The LSTM must beat persistence and ridge-on-lags on held-out projects, or it is not used.

### 6.4 Hybrid GNN-LSTM (conditional only)

Proposal, valid only if section 4 is accepted, section 5 shows a pre-registered edge benefit, and a real dataset with repeated timestamped observations and a rights clearance exists:

- A per-snapshot GraphSAGE encoder gives activity embeddings; an LSTM runs over the snapshot sequence per activity; a head predicts the next-period delay.
- Not to be built before those three preconditions are met. Today none of them is.

## 7. Leakage prevention, environment compatibility, authorization request

### 7.1 Leakage-prevention plan (proposal)

1. Planning-time versus outcome columns are declared in a typed schema, with a test that fails if a target or outcome column appears in `x`.
2. Splits are by project family and by topology; no activity-level or project-level random split.
3. Test split opened once; no tuning, feature selection or early stopping on it. Early stopping uses validation families only.
4. Scalers, vocabularies and encoders are fitted on training families only (E8 did this per fold; `holdout_protocol.json` L64-72).
5. No feature computed from the simulator's realised schedule (e.g. realised float) may enter `x`. CPM features come from the independent planning step only.
6. Edge construction never reads label columns, actual dates or timestamps. Precedence is from declared data only.
7. Resource-sharing co-use edges are built from declared demand, not from realised overlap (realised overlap would encode the target).
8. Shuffled-edge and oracle-feature controls (B7, B8) are mandatory arms.
9. No use of locked Cambridge blocks, S4, or any real model in this track. D13 stated in the protocol and enforced by a path check.
10. Labels carry `label_origin: simulator`; outputs carry `hypothetical_fixture_only` and `real_project_eligible: false`.
11. Any reuse of pooled data across projects requires deduplication by content hash, noting that Cambridge IDs collide (`audit_summary.json` L865-867).

### 7.2 Environment compatibility (read from folder names only; nothing imported or installed)

| Item | Evidence | Status |
|---|---|---|
| torch 2.15.0+cpu | `.venv\Lib\site-packages\torch-2.15.0+cpu.dist-info\METADATA` | Present, CPU build |
| torch_geometric 2.8.1 | `.venv\Lib\site-packages\torch_geometric-2.8.1.dist-info\METADATA` | Present |
| scikit-learn 1.9.1, numpy 2.5.4, pandas 3.1.0, scipy 1.18.1, networkx 3.7, joblib 1.6.0 | dist-info folder names | Present |
| `torch_scatter`, `torch_sparse`, `torch_cluster` | Glob found no matches | Absent. PyG 2.x does not require them for `SAGEConv` (stated from my general knowledge; not tested here). |
| Python | CLAUDE.md: `.venv` 3.14.7 | Present |
| Import test of `torch_geometric` under torch 2.15 | not run | **NOT VERIFIED.** Existing code imports `SAGEConv` (`research/gnn/model.py:18`), and Stage 3.7 ran on 2026-11-16, but the `.venv` versions at that time are unknown. The first implementation step should be an import smoke test. |
| `HeteroData` / `to_hetero` use | no repo code | Untested in this environment |
| LSTM | `torch.nn.LSTM` is part of torch | No extra dependency |
| `.venv-planning` (ortools) | CLAUDE.md | Not used by this track; no mixing of environments |

No new dependencies requested.

### 7.3 Implementation authorization request

Request: authorize implementation of the **synthetic Phase A experiment only** (sections 4.1 and 5), contingent on the lead setting the pre-registered success criteria. Not requested: any LSTM or hybrid work, `HeteroData` Phase B, any real data, any production integration.

Proposed new files (all new; no existing file edited; nothing under `pmi_core/`, `research/validation/**`, frozen R0 paths or `research/gnn/` is touched):

| Path | Purpose |
|---|---|
| `research/implementation/ai_track/__init__.py` | package marker |
| `research/implementation/ai_track/README.md` | scope, D13 statement, how to run |
| `research/implementation/ai_track/protocol.json` | pre-registered families, seeds, splits, arms, success criteria (lead-set) |
| `research/implementation/ai_track/synthetic_generator.py` | independent project generator and independent serial scheduler (no `pmi_core` imports) |
| `research/implementation/ai_track/graph_contract.py` | `Data` builder, provenance/scope fields, typed column schema |
| `research/implementation/ai_track/baselines.py` | B0-B3, B8 |
| `research/implementation/ai_track/sage_models.py` | B4-B7 (new `SAGEConv` module; does not edit `research/gnn/cambridge_model.py`) |
| `research/implementation/ai_track/splits.py` | family-disjoint and topology-held-out splits |
| `research/implementation/ai_track/leakage_checks.py` | column-schema, path (D13) and edge-source checks |
| `research/implementation/ai_track/run_protocol.py` | single entry point; writes only under `outputs/ai_track/` |
| `research/implementation/ai_track/test_ai_track.py` | unittest only (no pytest): generator determinism, no-label-in-features, shuffle degree preservation, split disjointness, D13 path rejection, import smoke test |
| `research/implementation/ai_track/results_report.md` | written after the run, by the lead; verifier review separate |

Budgets (proposal): at most about 1,500 lines of new code; at most 45 min CPU wall time per full run; at most 4 GB RAM; at most 200 MB outputs, in `outputs/ai_track/` (git-ignored); no new packages; no network; no checkpoint committed. Environment `.venv`, called directly, with `PYTHONHASHSEED` fixed and seeds logged.

Gates before any commit: tests run with `& .\.venv\Scripts\python.exe -B -m unittest research.implementation.ai_track.test_ai_track`; the accepted 83-test regression baseline unchanged; independent verifier review of leakage checks and generator independence; handover entry in `docs/development_handover.md`.

## 8. Open questions (for the lead)

1. Q1: Who sets the pre-registered success criteria and the effect-size threshold for B5 versus B7/B2?
2. Q2: May the three paywalled papers be obtained (library or author request) to read their data sections? Until then they are unverified.
3. Q3: Should the Zenodo AWOPS and power-plant files be downloaded for verification (small, CC BY 4.0 per the landing pages)? Not done here, per the no-download instruction.
4. Q4: Everse rights decision: external validation only, or excluded altogether?
5. Q5: The given Schependomlaan URL is a fork (`semantecture`); the repo audit cites `openBIMstandards`. Which is canonical for provenance?
6. Q6: What is `models/cambridge_duration_v1/mlp_state.pt`? No report found.
7. Q7: Should the `master_dataset_inventory.csv` Cambridge row be checked, since my grep only returned the Schependomlaan row?
8. Q8: Is the professor's scope (PyG, GNN, LSTM) satisfied by a synthetic-only GNN plus a documented "LSTM not feasible on available data" finding?

## 9. Decisions needed

- D-A: Authorize or reject the Phase A synthetic implementation (7.3).
- D-B: Choose the primary synthetic target (Y1 proposed).
- D-C: Confirm the independence rule (generator and scheduler do not import `pmi_core`).
- D-D: Confirm that LSTM and hybrid work stay deferred until a real, rights-cleared, repeated-observation dataset exists.

## 10. Limitations of this assessment

- Landing pages were summarised by a small model; page-stated licences and fields could be incomplete. File-level contents of AWOPS, power-plant, Everse and Schependomlaan were not inspected.
- Raw Cambridge data was read only for its first lines. All structural statistics come from earlier repo reports; none were recomputed.
- Data volume and wall-time estimates are inferences, not measurements.
- Nothing in this document validates any model, dataset or engineering decision. All 88 approvals remain PENDING.
