# ERRATA_C01: corrective candidate C01 for PMI AI track Phase A

- Candidate: `PMI-AI-PhaseA-C01`, folder `research/implementation/ai_track_c01/`. It corrects the original candidate, which Codex reviewed as FAIL and the coordinator accepted (2026-11-30).
- Protocol: `PROTOCOL.md` is a byte-identical copy of the frozen original, LF SHA-256 `fb8da0e3de7422a91fa43cc479a5120aa773b87e4b1f3200e8e7ab8359bb124a`. It is never edited.
- This file: separately fingerprinted. The fingerprint is recorded in `CANDIDATE_C01.json`, and every run is bound to it (`provenance.errata_fp`).
- **Status of every entry: PROPOSED, pending methodological review (Codex). Not self-approved.**
- Scope: `hypothetical_fixture_only`, `real_project_eligible: false`, evidence level 1 (synthetic pipeline test). Stage 5.6 ML remains NO-GO. All 88 engineering approvals remain PENDING.
- What the entries leave unchanged:
  - success thresholds (10 % / 5 % / 5 %), C1-C7 and success criteria;
  - generator, simulator, graph, split, feature and training-only-scaling semantics (`generator.py`, `simulator.py`, `graph.py`, `models.py` and `baselines.py` are byte-identical to the original; equivalence is tested);
  - model architectures. No graph-without-aggregates arm was added.
- Source of findings P1-P7: the coordinator's relay of Codex's report. The report itself is not in the repository. **Codex's 17 simulator control specifications are not available.** They are not reproduced or invented here, and the simulator is unchanged.

## Carried forward from `PROTOCOL_ERRATA.md` (ER01-ER05)

| ID | Original status | C01 status |
|---|---|---|
| ER01 (y2 not wired) | open | Implemented in C01; see ER-C01-01. Proposed closure, pending review. |
| ER02 (LF hash normalisation) | open | Carried unchanged. `provenance.sha256_lf` uses the same convention. Binary artefacts are hashed raw. |
| ER03 (smoke reuses smoke train families) | open | Superseded for C01 smoke runs by ER-C01-03. The original smoke artefacts are covered by ER-C01-11. |
| ER04 (C5 applies per non-pooled partition) | open | Carried. C01 applies C5 to exactly the configured held-out partitions (`test_A` and `test_B` in official mode). |
| ER05 (shuffle seed ordinals) | open | Carried unchanged. Note: `test_A` and `test_B` both start at ordinal 200000, as in the original (ER-C01-14). |

## New entries

**ER-C01-01 (P1, ER01): secondary target `y2`.**
- Arms: A0z, A3, A4, A5, A6, A7 (protocol section 9).
- Hyperparameters: each arm reuses the configuration selected for `y` on validation. `y2` is never tuned, and no `y2` label of any held-out partition is used before evaluation.
- Seeds: 0, 1 and 2 for A3 and the neural arms. A0z is fitted once.
- Neural early stopping: on validation `y2` MAE (post-processed). This is the original `fit_nn(target=...)` behaviour, read as part of "training" rather than "tuning".
  - **Open question:** Codex may instead require early stopping on validation `y`.
- Comparisons: A5 against each other `y2` arm (paired, base-group bootstrap). They are exploratory and carry no criteria.
- Target separation is kept and tested:
  - `y` (direct resource waiting) and `y2` (total displacement) are the only targets;
  - propagated delay (`y2 - y`), hold extension and nonworking-in-wait are diagnostics only and never targets or features.
- Final-fit policy for `y`: A3 is now fitted for seeds 0-2 (protocol section 9: "its seed is still set"). The original evaluated seed 0 only. A0z, A0m, A1 and A2 are deterministic, fitted once and reported as seed-invariant.

**ER-C01-02 (P2): strict stage separation and bindings.**
- Stages run in this order, each as a separate child process:
  1. + 2. `select`: scaler fitted on training nodes; full grids scored on validation.
  3. `final_fit`: the plan of every target × arm × seed, fitted on train with early stopping on validation. Train+validation refitting is not done because the protocol does not provide for it.
  4. `freeze`: `FROZEN_MANIFEST.json` with the SHA-256 of every artefact.
  5. `evaluate`.
- **Correction:** the original evaluator refitted the tabular baselines on training data at evaluation time. In C01 every baseline, the scaler and every checkpoint is fitted before freezing. The evaluator only loads hash-verified artefacts. Tabular artefacts are pickles, loaded only after hash verification.
- Strongest non-graph baseline: chosen on validation MAE after the final fits (mean over seeds), with the original eligible set.
- A run is bound at creation to:
  - the protocol, errata and full implementation fingerprints (all `.py` files, tests included);
  - the environment versions, the experiment configuration, the generator and split definitions, and the seeds.
- Before held-out labels are generated, the evaluator also checks:
  - selected hyperparameters and their completeness (every grid point scored);
  - the scaler (hash, and reproduction from training nodes);
  - all fitted baselines and checkpoints (hash and plan completeness);
  - configuration reuse;
  - train/validation data fingerprints;
  - the ledger showing `select`, `final_fit` and `freeze` completed, supervised for official runs;
  - remaining budget.
- Any missing, altered, contradictory or incomplete item refuses evaluation before `TEST_OPENED` is created.
- `TEST_OPENED` is created exclusively, once per run. In official mode, a marker in any other run also refuses evaluation.

**ER-C01-03: smoke configuration (pipeline test only).**
- Seed 999, one base project per family.
- Partitions: train F1; validation F3; smoke evaluation partitions F5 and F7.
- Smoke mode never uses the official seed or the held-out families F6, F9 and F10 (refused by `check_config`). Smoke results are never protocol results and are never publishable.
- Official mode accepts only the preregistered `FULL` configuration.

**ER-C01-04 (P2): C7.**
- `leakage.run_checks` produces automated evidence for all 12 checklist items of protocol section 6. Items 8-10 use frozen-run evidence.
- C7 is `True` only if all 12 items PASS and an independent attestation `approvals/C7_LEAKAGE_ATTESTATION.json` verifies. The attestation must contain:
  - `kind` = `PMI-AI-PhaseA-C01-C7-leakage-attestation`;
  - `implementation_fp`, `protocol_fp` and `errata_fp` equal to the evaluated candidate;
  - `items_attested` = 1..12;
  - `reviewer`, with `reviewer_role` = `independent_methodological_reviewer`.
- If the file is absent, C7 is `"UNVERIFIED"`. If it is unbound or partial, C7 is `"INVALID"`. In either case `positive` is false.
- No code in the candidate writes this file (tested).

**ER-C01-05 (P3): metrics.**
- **Correction:** the original computed `macro_project_MAE` and `aggregate_error` over base-project *group* IDs, which merged the three variants. C01 uses individual project IDs. The paired bootstrap still resamples base-project groups, so all three variants move together.
- Reporting:
  - partitions: per partition and pooled;
  - per arm, raw and post-processed, per seed, with mean and SD across seeds;
  - breakdowns by variant, contention label and family;
  - zero-wait and positive-wait MAE;
  - paired comparisons for C1-C3 on `y` and the exploratory `y2` comparisons;
  - positive-wait-only bootstrap comparisons, as diagnostics.
- The official held-out families are all labelled `mixed`, so the contention breakdown is not informative there.
- **CI scope:** held-out synthetic families only. Intervals are not statements about real projects, PMI schedules or other dispatch policies.

**ER-C01-06 (P5): A7 limitation.**
- The shuffled-edge control permutes destinations per edge type. It can create self-loops and duplicate edges. Shuffled competition edges are generally no longer symmetric and may join comparable activities.
- A7 therefore also controls for "edges with a plausible structure" only partially. This is documented, not changed.

**ER-C01-07 (P2): raw-scale baselines.**
- Protocol section 8 says that all learned arms use the 28 standardized features. The original code, unchanged in C01, fits A1 (OLS) and A3 (HistGradientBoosting) on raw features, fits A2 and the neural arms on standardized features, and uses no features for A0z and A0m.
- **Proposed resolution:** keep raw scale (no methodology change).
  - OLS with an intercept is invariant to per-feature positive affine transforms. On smoke-seed data the measured difference was at most 6.5e-5 working minutes, from float32 rounding.
  - Histogram gradient boosting bins by quantiles and is invariant to monotone transforms. On smoke-seed data, predictions for all four grid points were identical.
  - This is evidence on one tiny sample, not a proof under float32 rounding. Codex may instead require standardized input, which would be a new candidate.

**ER-C01-08 (P4): budget accounting compared with the protocol.**
- Protocol section 9: "total training wall time <= 45 min CPU, <= 4 GB RAM, one process".
- C01 accounting:
  - **Wall clock:** 45 min (2,700 s), measured from the run's first ledger entry and covering all stages (baselines, grids, final seed fits, `y2` arms, artefact generation and held-out evaluation) and the gaps between them. This is stricter than "training wall time".
  - **Memory:** 4 GiB (4 × 1024³ bytes) over the process tree. The stage child runs in a Windows Job Object whose `JobMemoryLimit` is 4 GiB minus the supervisor's private bytes at launch. Grandchildren inherit the job.
  - **Processes:** a supervisor and one stage child at a time, not "one process". This is a deviation, required for tree-wide enforcement.
  - **CPU only:** `CUDA_VISIBLE_DEVICES=""`; the installed torch build is CPU-only.
- Enforcement:
  - the job's memory-limit notification and a psutil tree-RSS sample (secondary; it can miss short spikes) are polled every 0.05 s;
  - on a memory event, at the deadline or on a non-zero exit, the whole job is terminated and `RUN_INCOMPLETE.json` is written; publication and held-out evaluation are then blocked permanently.
- The append-only, hash-chained `budget_ledger.jsonl` fixes the start time, so a restart cannot reset the clock. In official mode the register `outputs/ai_track_c01/official_runs.jsonl` permits one official run, so a fresh directory cannot reset it either.
- The protocol's route "evaluate after an over-budget run with an approved erratum" exists only as a new candidate.
- Measurement notes:
  - the job counter is committed private memory, not RSS;
  - Windows reported a `PeakJobMemoryUsed` equal to the size of an allocation it refused;
  - time comes from `time.time()`, so a manual system-clock change is not defended against.
- **Consequence:** if fitting uses most of the 45 minutes, evaluation fails closed. Full-scale wall time and memory are unknown because no full run was executed.

**ER-C01-09 (P5): symmetric-activity information limit.**
- Activities can have identical feature rows and symmetric graph positions but different direct-wait labels. The simulator breaks RPW ties by activity index, and the index is not a feature (protocol section 3).
- Example (tested): two identical 120-minute activities on one unit get waits of 0 and 120.
- No model can separate such pairs. This bounds attainable MAE for every arm. Activity-index or realized-dispatch features are deliberately **not** added.

**ER-C01-10 (P5): mechanisms not isolated.** The comparisons do not isolate every graph mechanism:
- A6 removes all edge types together.
- A7 changes structure as described in ER-C01-06.
- A8 (precedence only) is diagnostic.
- Every arm receives the hand-made competition aggregates, and RPW is both a feature and the dispatcher's priority.
- A positive result would not attribute the gain to a specific message type or show that the model learned anything beyond the dispatcher's rule.

**ER-C01-11 (P6): smoke provenance.** See `SMOKE_PROVENANCE.md`.
- The original smoke run updated parameters.
- The review packet's sentence "Not trained" (`docs/verification/2026-11-30_PhaseA_review_packet.md` line 4) conflicts with this and is reported rather than resolved.
- Official C01 runs use a fresh, exclusively created `outputs/ai_track_c01/runs/<run_id>/`.

**ER-C01-12: approval mechanism (proposed).**
- A full run needs two external files in `research/implementation/ai_track_c01/approvals/`. Both bind `implementation_fp`, `protocol_fp` and `errata_fp`, and both contain `decision` = `approved_for_single_full_run`:
  - `REVIEW_ATTESTATION.json`, written by the independent reviewer;
  - `COORDINATOR_AUTHORIZATION.json`, written by the coordinator.
- C7 additionally needs `C7_LEAKAGE_ATTESTATION.json` (ER-C01-04).
- No `REVIEW_APPROVED` file is used or created. Code only reads these files.

**ER-C01-13: unavailable inputs.** The Codex report and its 17 simulator control specifications were not available to the implementer.

**ER-C01-14: shuffle ordinals across held-out partitions.**
- As in the original, both held-out partitions number their projects from 200000, so project *i* of `test_A` and project *i* of `test_B` use the same permutation seed.
- These are independent graphs, so this is not leakage. It is recorded for transparency and left unchanged.
