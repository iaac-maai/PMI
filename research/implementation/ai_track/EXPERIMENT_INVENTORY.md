# Experiment inventory E1-E8 (read-only audit)

- Generated 2026-11-30 on `development/pmi-autonomous`. Mode: read-only. No model loaded, retrained or modified; Cambridge locked records not parsed.
- Sources: `research/evaluation/stage4_0a/stage4_0a_evaluation_report.md` (L30-41 inventory, L596-671 checkpoints), `docs/research/2026-11-30_ai_track_assessment.md` section 1, `training/train_cambridge_experiment.py`, `git log`.
- Each metric applies only within its own dataset, partition and target transformation. There is no cross-experiment ranking. No checkpoint is fit for use. Stage 5.6 ML is NO-GO.

| ID | Dataset | Architecture | Target (transformation) | Baselines | Split | Metrics reported | Checkpoint | Reproducibility | Limitations |
|---|---|---|---|---|---|---|---|---|---|
| E1 | Mendeley tabular | MLP | ProjDura (unit unverified), standardized | none in-run | single held-out split, 10-row test | MSE (scaled) | `models/duration_v1/model.pt` | low: 10-row test | tiny test set; unit unverified |
| E2 | Mendeley | MLP | as E1 | as E3 | grouped 5-fold, 1 repeat (duplicate of E3 r1) | MSE, MAE | fold checkpoints | duplicate of E3 | as E3 |
| E3 | Mendeley | MLP vs ridge | as E1 | ridge | grouped 5-fold x 3 repeats | MAE: ridge 6.25 d, MLP 6.48 d; negative mean R2 | 15 fold `model.pt` under `data/processed/duration_validation_repeated/` | repeated CV recorded | not a usable predictor |
| E4 | synthetic schedules | GraphSAGE vs MLP | log(actual/planned), reported in days | MLP | per Stage 3.5 | GNN MAE 0.80 d vs MLP 1.63 d | `models/gnn_synthetic` | per-epoch histories not saved; mtime conflict with the run log is unresolved | planted neighbour rule; a pipeline test only |
| E5 | DSLIB G/G, 53 projects / 17 groups | GraphSAGE | log ratio (Huber 0.5) | planned, MLP | grouped | plan 2.69 d beats GNN 3.01 and MLP 3.09; overrun AUC 0.40-0.57 | `models/gnn_*` | losses not saved | negative result |
| E6 | DSLIB filtered | GraphSAGE | log ratio | planned | grouped | plan 3.37 d beats GNN 3.56 d | `models/gnn_*` | losses not saved | negative result |
| E7 | Cambridge, Stage 2.3E | median, ridge, RF, small MLP | raw reported elapsed calendar days (MLP standardized) | median | frozen conservative split; held-out evaluation already run once on the locked blocks | held-out MAE per model (frozen) | `models/cambridge_duration_v1/{mlp_state.pt, classical_models.joblib, preprocessing.joblib}` | seed and hashes in `model_metadata.json`; no creation manifest | FROZEN; locked blocks must not be reused; labels unverified |
| E8 | Cambridge dev, 70 blocks | GraphSAGE vs matched no-graph | log1p(days); expm1 and clip at 0 | median, ridge, no-graph | grouped CV on development blocks only | block MAE 41.59 vs 44.38 d; difference -2.79 d, CI [-4.21, -1.76]; R2 0.014 | `models/gnn_cambridge/checkpoints/*.pt` | 15+15 runs logged | development-only; seed spread comparable to the effect |

## `models/cambridge_duration_v1/mlp_state.pt` (assessment Q6: resolved)

- **Identity:** the E7 (Stage 2.3E) final SmallMLP `state_dict`. It is written by `training/train_cambridge_experiment.py:325` (`torch.save(mlp.state_dict(), MODELS / "mlp_state.pt")`). Stage 4.0A labels it "Final SmallMLP state_dict refit on development (stopping on 10% dev blocks)" (`build_stage4_0a_report.py:350`).
- **Hash:** SHA-256 `20e5a59748b5785c0f246a3eda3d2620c14722f3d20194ae5b0086aedcc7af03`, 44,589 bytes. It is identical to both preservation baselines, so it is unchanged since Stage 4.0A and Stage 4.0B.
- **Git:** added in commit `cc38083` ("hi 3.6", 2026-11-16). That commit is reachable only from the branches `backup-before-size-fix` and `feature/ifc-to-gantt`. It is untracked on the current branch and now ignored by `.gitignore` (`models/**/*.pt`). The same commit also added `classical_models.joblib` (101,128,764 bytes), which is above GitHub's 100 MB file limit. The branch name `backup-before-size-fix` suggests that this was the reason for the size fix; this is an inference, not verified.
- **Status:** a frozen E7 artefact. It was evaluated once on held-out blocks, and it was not loaded in this audit. It is not fit for use, and it must not be used to evaluate the locked blocks again.
