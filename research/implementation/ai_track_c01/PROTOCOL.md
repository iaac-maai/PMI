# PMI AI track, Phase A: pre-registered protocol (synthetic resource-waiting GNN experiment)

- Protocol ID: `PMI-AI-PhaseA-resource-wait-v1`. Branch `development/pmi-autonomous`. Author: PMI AI and decision-science specialist (subagent), on the coordinator's authorization of 2026-11-30.
- Scope: `hypothetical_fixture_only`, `real_project_eligible: false`. Evidence level: 1 (synthetic fixtures; pipeline and architecture test). No result of this protocol is accuracy evidence for real projects, S4, Cambridge, DSLIB or any PMI schedule. Stage 5.6 ML remains NO-GO. All 88 engineering approvals remain PENDING.
- Design origin: `docs/research/2026-11-30_ai_track_assessment.md` sections 4-5 (proposal), adapted to the coordinator's requirements. Deviations from the assessment are listed in section 13.
- Code: `research/implementation/ai_track/{generator,simulator,graph,baselines,models,train,evaluate}.py`. Where this text and the code disagree, the discrepancy is recorded in `PROTOCOL_ERRATA.md`; this file is never edited after freezing.

## 1. Research question

Can a graph neural network predict resource-induced activity waiting time from pre-scheduling graph and resource information (declared precedence, holds, durations, resource demands and capacities), better than non-graph learners given the same per-activity information and hand-made aggregates, and better than matched graph controls without the true edges?

## 2. Targets

All quantities are per activity, produced by the simulator in section 3 (label_origin = simulator). They are not real construction outcomes.

| Symbol | Name | Definition | Unit | Role |
|---|---|---|---|---|
| `r_i` | release | `max_p (f_p + h_pi)` over predecessors `p` (0 if none), `h_pi` = engineering/curing hold on edge `p -> i` | calendar minute | input to the label only |
| `e_i` | eligible instant | first working instant `>= r_i` | calendar minute | |
| `s_i`, `f_i` | start, finish | dispatched start and finish | calendar minute | never a feature |
| **`y_i` (primary)** | **direct resource waiting** | **working minutes in `[r_i, s_i)`** (equal to working minutes in `[e_i, s_i)`) | working minutes | primary target |
| `y2_i` (secondary) | total resource-induced start displacement | working minutes in `[s_i^U, s_i)`, where `s_i^U` is the start in the unconstrained reference schedule (same simulator, same calendar, same holds, capacities ignored) | working minutes | secondary, exploratory |
| `p_i` | propagated delay | working minutes in `[s_i^U, e_i)` ; identity `y2_i = p_i + y_i` holds exactly | working minutes | diagnostic only |

Distinctions, stated explicitly:

- **Direct resource waiting** (`y`): the activity is ready (all predecessors finished, all holds elapsed) and the calendar is working, but the required resource units are not available.
- **Propagated delay** (`p`): the activity is later than in the unconstrained reference because predecessors were themselves delayed. It is not counted in `y`.
- **Dependency waiting**: time before all predecessors finish. Not counted in `y`.
- **Curing / engineering holds**: calendar-minute lags after a predecessor's finish (`h_pi`). They elapse on calendar time, regardless of working windows. Not counted in `y`; reported as diagnostic `hold_extension_cal = r_i - max_p f_p`.
- **Nonworking calendar time**: nights, lunch breaks, weekends. Never counted in `y` or `y2` (both count working minutes only); reported as diagnostic `nonworking_in_wait_cal = (s_i - e_i) - y_i`.
- **Productive duration**: the activity's own working-minute duration `d_i`. Never part of any waiting label.

## 3. Simulator (exact)

Implementation `simulator.py`, pure Python, no imports beyond the standard library. It does not import PMI production code and does not call any PMI estimator, CPM or CP-SAT optimizer.

- **Clock**: integer calendar minutes, tick = 1 minute, `t = 0` is Monday 00:00.
- **Calendar**: working days Monday-Friday; working windows `[08:00, 12:00)` and `[13:00, 17:00)`; 480 working minutes per day, 2,400 per week; no holidays. Windows are half-open. One calendar for all projects and resources.
- **Activities**: non-preemptive in the resource sense (once started, an activity holds its resource units continuously until it finishes, including across nonworking time); its work progresses only during working minutes. `f_i = ` the instant at which `d_i` working minutes after `s_i` have elapsed (may equal a window end, e.g. 17:00).
- **Resources**: 4 renewable resource slots per project (R0-R3), integer capacities `c_k >= 1`, integer demands `0 <= a_ik <= c_k`. Units are released at `f_i` and are available to activities starting at `f_i`.
- **Precedence**: finish-to-start only, with a non-negative calendar-minute hold per edge.
- **Dispatch policy** (deterministic list dispatch; a parallel schedule-generation scheme in which, at each decision instant, eligible activities are considered serially in priority order):
  1. Decision instants: `t_0 = ` first working instant (Monday 08:00); thereafter `t = next_working(min(E))`, where `E` = pending finish times and pending release times later than the current instant.
  2. At a decision instant `t`: release units of all activities with `f <= t`; compute releases of newly unblocked activities; candidates are unstarted activities with all predecessors finished and `r_i <= t`.
  3. Candidates are sorted by **priority = rank positional weight (RPW) descending**, RPW = longest path in working minutes from the activity to any sink including its own duration, holds ignored; **tie-break: lower activity index first**.
  4. In that order, each candidate starts at `t` if `a_ik <= available_k` for all k (later candidates may start if an earlier one does not fit; i.e. backfilling within the instant is allowed).
- **Unconstrained reference**: the same procedure with capacities ignored; every activity starts at `e_i^U`. It is used only to compute `y2` and `p`.
- **Invariants checked in code/tests**: `y >= 0`, `p >= 0`, `y2 = p + y`, capacity never exceeded, all waits 0 in the unconstrained variant.

## 4. Project families, variants, volumes

Generator `generator.py`, seeded by `numpy.random.SeedSequence([20261130, family_no, index])`; smoke runs use master seed 999 (never used for evaluation). No real project, no S4 data, no frozen PMI fixture.

Common: durations `d = clip(30 * round(base * exp(N(0, 0.4)) / 30), 60, 4800)` working minutes; capacities per slot drawn once per base project from the family range; demand per used slot is 1, or 2 with probability 0.3 when the capacity is at least 2.

| Family | Topology | Contention label | Structure parameters | Capacity range | Holds (calendar min) | Activities (per project) |
|---|---|---|---|---|---|---|
| F1_frame_low | frame | low | storeys 2-3, zones 2-3, 8 roles per zone | 2-3 | column_pour->slab_formwork U[480,1440]; slab_pour->strip and slab_pour->next storey set_out U[1440,2880] | 32-72 |
| F2_frame_high | frame | high | storeys 3-4, zones 3-4 | 1-2 | as F1 | 72-128 |
| F3_repetitive_low | repetitive | low | units 8-12, trades 4-5, trade j uses slot j mod 4, per-trade base U[480,1920] | 2-3 | none | 32-60 |
| F4_repetitive_high | repetitive | high | units 10-15, trades 5-6 | 1-2 | none | 50-90 |
| F5_layered_sparse | layered DAG | mixed | layers 5-8, width 6-12, edge prob 0.2 to previous layer (at least one), 0.05 to layer-2; 0/1/2 slots w.p. 0.1/0.7/0.2; base U[240,2400] | 2-4 | 10% of edges U[480,2880] | 30-96 |
| F6_layered_dense | layered DAG | mixed | layers 6-10, width 6-14, edge prob 0.45 (0.1125 to layer-2) | 1-3 | as F5 | 36-140 |
| F7_chains_low | parallel chains | low | chains 8-12, length 4-6, 1 random slot w.p. 0.9 | 3-4 | none | 32-72 |
| F8_chains_high | parallel chains | high | chains 10-15, length 4-8 | 1-2 | none | 40-120 |
| F9_frame_holds | frame | mixed | storeys 3-5, zones 2-3 | 1-3 | curing U[2880,7200]; column hold as F1 | 48-120 |
| F10_hub_fan | hub/fan-out-fan-in | mixed | stages 4-7; each stage: hub -> fan of 7-15 activities (1 random slot) -> next hub; hubs use slot R2 | 1-3 | none | 33-113 |

Frame roles in zone order (base duration wm; slots with demand): set_out (240; none), column_rebar (960; R1), column_formwork (720; R0), column_pour (240; R2+R3), slab_formwork (1440; R0), slab_rebar (1200; R1), slab_pour (480; R2+R3), strip (480; R0). Role labels are not features.

**Variants** (generated from each base project; all three share the group ID and therefore the split):
- `base`: as drawn.
- `tight`: `c'_k = max(1, c_k - 1)`, demands clipped to `c'_k`.
- `unconstrained`: `c'_k = max(c_k, sum_i a_ik)` so capacity never binds; all `y = 0` (zero-wait cases). Zero demand activities (e.g. frame `set_out`) give additional zero-wait cases in every variant.

Volume: 60 base projects per family x 3 variants = 180 projects per family; 1,800 projects in total. Spec-level counts (generated, no labels inspected): train 900 projects / 53,550 activities; validation 360 / 25,350; Test-A 360 / 28,059; Test-B 180 / 11,922.

## 5. Split policy

| Split | Families | Purpose |
|---|---|---|
| train | F1, F2, F3, F5, F7 | fitting |
| validation | F4, F8 | early stopping, hyperparameter and baseline selection |
| Test-A | F6, F9 | held-out families of topologies seen in training |
| Test-B | F10 | held-out topology (hub/fan never seen in train or validation) |

- Family-disjoint by construction; base project groups (with their variants) never straddle splits.
- No tuning, early stopping, feature selection, threshold choice or baseline choice on Test-A or Test-B. Test data are generated only by `evaluate.py` and evaluated once (`outputs/ai_track/run/TEST_OPENED` marker; a second evaluation is refused).
- Scalers (feature mean/std) are fitted on training nodes only.

## 6. Feature schema (pre-scheduling only)

28 node features (`graph.FEATURE_NAMES`), all computed by `graph.features(project)` from the project specification only:

| Group | Features |
|---|---|
| own activity | `log_duration`, `duration_over_cpm`, `dem_cap_r0..r3` (demand / capacity), `n_resources_used`, `max_in_hold_days` (max incoming hold, calendar days) |
| project resources | `log_cap_r0..r3`, `intensity_r0..r3` = `sum_i a_ik d_i / (c_k * L_cpm)`, `log_n_activities` |
| precedence structure | `log_n_pred`, `log_n_succ`, `log_n_ancestors`, `log_n_descendants` |
| unconstrained CPM (independent implementation in `graph.py`, working minutes, holds converted at 2400/10080 wm per calendar minute; approximate) | `cpm_es_norm`, `cpm_float_norm`, `cpm_critical`, `rpw_norm` (all divided by CPM length `L_cpm`) |
| hand-made competition aggregates | `log_n_competitors` (activities sharing a slot and precedence-incomparable), `load_score` = max over used slots of `(a_ik + sum_{j competing on k} a_jk * overlap(CPM windows) / window_i) / c_k`, `load_excess = max(0, load_score - 1)` |

CPM window of i = `[ES_i, LF_i]` from the resource-unconstrained CPM. RPW is also the dispatcher's priority input; it is a pre-scheduling quantity.

Excluded (never features): any dispatched start/finish, release, eligible instant, realised overlap, simulated wait, displacement, propagated delay, hold extension, nonworking-in-wait, unconstrained-reference start times from the simulator, role names, family names, variant names, project IDs.

### Leakage checklist (each item must hold; items 1-5 are enforced by tests)

1. `graph.py` does not import `simulator.py` (AST test).
2. Feature names contain none of the tokens `start, finish, wait, waiting, delay, displacement, actual, realised, realized, sim, simulated, label, y, propagated, slip` (test).
3. Features and edges are bit-identical when labels are replaced by arbitrary values (test).
4. Competition edges are derived from declared demands and the precedence closure only, never from realised overlap (test: every edge is between precedence-incomparable activities sharing a slot).
5. Generator, simulator and graph modules do not import PMI production code (AST and text test).
6. Labels live only in `data.y` / `data.y2`, attached after feature construction by `attach_labels`.
7. Splits by family; groups never straddle splits (test).
8. Scalers fitted on training nodes only.
9. Early stopping and hyperparameter selection on validation only; the strongest non-graph baseline is chosen on validation.
10. Test generated and evaluated once; no rerun after inspection.
11. No identifiers, family or variant names as features.
12. No real data, no S4, no Cambridge records, no frozen PMI fixtures.

## 7. Graph semantics

- One `torch_geometric.data.Data` per project; nodes = activities; `x` = 28 features (float32).
- `edge_index` (2 x E): directed precedence, predecessor -> successor, as declared by the generator. The model also passes messages along the reversed direction (successor -> predecessor) with a separate convolution.
- `edge_index_comp` (2 x E_c): **resource-competition edges**, stored in both directions, between every pair of activities that (a) both have positive demand on at least one common slot and (b) are precedence-incomparable (neither is an ancestor of the other). Chosen over per-node load features alone because the research question is whether message passing over the declared structure adds information beyond hand-made aggregates; those aggregates (`log_n_competitors`, `load_score`, `load_excess`) are nevertheless given to every learned arm, so the graph must add information beyond them. Edges carry no attributes (SAGEConv ignores edge attributes).
- Edge types used by the GNN: precedence forward, precedence reverse, competition (symmetric). No element, support or resource nodes; `HeteroData` deferred.

## 8. Model arms

All learned arms use the same 28 standardized features. Neural arms share training budget and grid.

| Arm | Description | Role |
|---|---|---|
| A0z | predict 0 | statistical baseline |
| A0m | predict the training-node mean of `y` | statistical baseline |
| A1 | resource-load heuristic: OLS on train of `y ~ 1 + load_score + load_excess` | heuristic baseline |
| A2 | Ridge regression (scikit-learn 1.9.1, present in `.venv`) | linear baseline |
| A3 | `HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, early_stopping=False)` | tree baseline |
| A4 | MLP: Linear(28,h)-ReLU-Dropout-Linear(h,h)-ReLU-Dropout-Linear(h,1) | neural non-graph baseline |
| **A5** | **GraphSAGE, true edges**: encoder Linear(28,h)-ReLU-Dropout; 2 layers of `h <- LayerNorm(h + Dropout(ReLU(SAGE_fwd(h) + SAGE_rev(h) + SAGE_comp(h))))` (mean aggregation); head Linear(h,h)-ReLU-Linear(h,1) | test arm |
| A6 | same module as A5 with all edge sets emptied (each SAGEConv reduces to its root map + bias; identical parameter count) | matched no-edge control |
| A7 | same module as A5 on shuffled edges: per project and per edge type, the destination column is randomly permuted (preserves out-degree and in-degree; self-loops and duplicates may arise and are kept); permutation seed 20261130 + project ordinal | matched shuffled-edge control |
| A8 | same module as A5, precedence edges only (competition emptied) | diagnostic ablation, not in success criteria |

Eligible non-graph baselines for criterion 1: A0z, A0m, A1, A2, A3, A4. The strongest is the one with the lowest post-processed validation MAE.

## 9. Training, hyperparameters, seeds, budget

- Neural arms (A4-A8): Adam, weight decay 1e-4, dropout 0.1, L1 loss on `y / 480` (working days), batches of 32 projects, at most 100 epochs, early stopping with patience 15 on validation MAE (post-processed, working minutes); best-validation weights restored.
- Grid (each tunable arm separately, seed 0, selection by validation MAE): neural `hidden in {32, 64} x lr in {1e-3, 3e-3}`; A2 `alpha in {0.1, 1, 10, 100}`; A3 `max_depth in {4, 8} x learning_rate in {0.05, 0.1}`. A0z, A0m, A1 have no hyperparameters.
- Seeds 0, 1, 2 for the selected configuration of every stochastic arm (A3 is deterministic without early stopping; its seed is still set). `torch.manual_seed`, `numpy` seeds and `PYTHONHASHSEED=0` logged.
- Secondary target `y2`: exploratory only, arms A0z, A3, A4, A5, A6, A7 with the configurations selected for `y` (no re-tuning), seeds 0-2. No success criteria.
- Budget: total training wall time <= 45 min CPU, <= 4 GB RAM, one process. If the cumulative training time reaches 45 min, training stops, the run is recorded as budget-exceeded and **no test evaluation is performed** without an errata entry approved by the reviewer.
- Code guideline about 12 files / about 1,500 lines.

## 10. Metrics

Computed on Test-A, Test-B and pooled test (Test-A + Test-B), in working minutes, for raw predictions and for post-processed predictions (`max(0, prediction)`; the only output handling allowed):

- Primary: MAE.
- Secondary: RMSE, median absolute error, R2, P90 absolute error, MAE on zero-wait nodes (`y = 0`) and on positive-wait nodes (`y > 0`), project-aggregate error (mean over projects of `|sum_i pred_i - sum_i y_i|`), per-project macro MAE, subgroup MAE by variant (base / tight / unconstrained) and by family contention label, fraction of raw negative predictions.
- Seeds: metrics per seed, then mean and standard deviation over seeds 0-2. For comparisons, per-node absolute errors are averaged over seeds.
- Paired bootstrap: 2,000 resamples of base-project groups (all variants of a group move together) within the evaluated partition, RNG seed 20261130; statistic `r = 1 - MAE_A5 / MAE_X` and `MAE_X - MAE_A5`; 95% percentile intervals.

## 11. Pre-registered success criteria (verbatim, then operationalized)

(1) >=10% lower MAE than strongest eligible non-graph baseline; (2) >=5% lower MAE than matched no-edge; (3) >=5% lower MAE than matched shuffled-edge; (4) project-level paired bootstrap CIs supporting the improvements; (5) generalization to held-out project families; (6) no negative waiting outputs after documented output handling; (7) no feature/target leakage. If relative comparisons undefined, report absolute differences. Thresholds may not be revised after seeing test results. A negative result is acceptable. No production readiness claims.

Operationalization (post-processed predictions, primary target `y`, pooled test unless stated):

- C1: `r(A5 vs strongest eligible non-graph baseline) >= 0.10`.
- C2: `r(A5 vs A6) >= 0.05`.
- C3: `r(A5 vs A7) >= 0.05`.
- C4: for each of C1-C3, the 95% bootstrap interval lower bound of `r` is > 0.
- C5: on Test-A and on Test-B separately, the point estimate of `r` is > 0 for each of the three comparisons, and the 95% interval lower bound of `r` for the C1 comparison is > 0.
- C6: every post-processed prediction is >= 0 and no output handling other than clipping at 0 was applied; the raw negative fraction is reported.
- C7: leakage tests pass in the evaluated code state and the section 6 checklist is attested by the methodological reviewer.
- If a reference MAE is 0, `r` is undefined; the absolute difference is reported and that criterion is recorded as "not evaluable".
- The experiment is reported as **positive** only if C1-C7 all hold; otherwise as negative or partial, listing each criterion. A positive result supports only: "on these simulator-labelled synthetic families, message passing over declared precedence and competition edges predicted simulated direct resource waiting better than the listed controls". It supports no claim about real projects, PMI schedules or production use.

## 12. Restrictions

- Generator and simulator do not import PMI production code and do not call any PMI estimator or optimizer (tested).
- No S4 data (D13), no Ahmed or teammate models, no frozen production fixtures, no Cambridge data (the 99 locked blocks are never accessed), no Everse, no DSLIB.
- LSTM, GNN-LSTM and `HeteroData` are deferred. No production integration; outputs go only to `outputs/ai_track/` (git-ignored). No checkpoint is fit for use or committed.
- `train.py` and `evaluate.py` refuse full runs unless `research/implementation/ai_track/REVIEW_APPROVED` exists and `PROTOCOL.sha256` matches this file. Only the reviewer/coordinator creates `REVIEW_APPROVED`.
- No package installation, no network access.

## 13. Deviations from the assessment proposal

- Stochastic durations and disruption events (assessment 5.1) are dropped: durations are deterministic planned values, so the label is a deterministic function of the specification and the dispatch policy. Rationale: clean separation of direct, propagated, hold and calendar effects.
- Y2 (duration ratio) of the assessment is dropped; the assessment's Y3 becomes the secondary target `y2`.
- Arm numbering differs (A0-A8 here vs B0-B8 there). The assessment's B8 "oracle feature" is folded into all arms through the competition aggregates; its "resource edges removed" ablation is A8.
- 10 families instead of 8; 60 base projects (180 projects) per family instead of 600/100/200 projects per split; 3 seeds instead of 5; at most 100 epochs instead of 150.
- File names differ from assessment 7.3.

## 14. Known limitations (declared before training)

- The label is produced by one specific deterministic heuristic dispatcher (RPW priority). A model may learn the dispatcher's priority rule rather than any property of construction. Results do not transfer to other policies, to CP-SAT schedules or to real execution.
- Holds are converted approximately in the CPM features; the calendar is identical for all projects.
- Family parameters are invented for this test (hypothetical), not derived from any real project.
- Three seeds give limited information on seed variance.

## Freeze record

- Frozen: 2026-11-30, before any model training (only simulator/generator/graph unit tests had been run; train-family label summary statistics were inspected once for generator sanity: zero-wait fraction 0.64-0.88 per training family).
- Status: **pending methodological review (Codex)**. Full training and test evaluation are not authorized until `REVIEW_APPROVED` exists.
- SHA-256 of this file: `PROTOCOL.sha256`. Corrections go to `PROTOCOL_ERRATA.md` only.
