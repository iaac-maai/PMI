# Approval request 1 · development-only MLP comparison

**Status: awaiting independent protocol review and lead authorization.** Scope is research-only. The runner explicitly opens only the archived 40-row development table and its split manifest. It has no test-file option.

| Item | Proposed |
|---|---|
| Dataset | Retained Mendeley table, `data/processed/mendeley_train.csv`. 40 rows, 39 supplied project IDs, one repeated project grouped together. Pin exact table, split and implementation bytes in the binding. |
| Target | `ProjDura`, whole-project duration. The unit remains unverified. Report MAE and RMSE in native recorded units. |
| Split | Reuse the 15 published grouped splits from three repeats of five folds. Honor fit, stopping and outer development evaluation IDs. Resolve project groups before fitting. Pool only development results, accounting for repeated projects. |
| Holdout | Keep the separately sealed 10-row file closed. Candidate selection and approval for any single future held-out evaluation require a distinct reviewed request. |
| Arms | Original 9→16→8→1, BatchNorm1d, LayerNorm, dropout .15 and AdamW decay 1e-3. Same features, split manifest, seeds 42–44 and maximum 200 epochs. Batch 8 or 16 where supported. The fit folds have fewer than 32 rows, so omit 32 and 64. Apply the same no-drop singleton policy to every arm. |
| Baselines | Fit mean and Ridge α=1. Fit medians, scales and target scaling only on fit rows. Early stop only on the inner validation set and apply the same schedule across arms. |
| Budget | Four CPU threads inside the existing GPU interpreter, one process, 90 minutes elapsed maximum for fitting. No model checkpoints are published. A refusal or timeout leaves any partial output identified as incomplete. |
| Scientific acceptance | Pair by project/repeat. Report MAE, RMSE, seed and fold spread and paired uncertainty at project-family level. Require a consistent material gain over Ridge across repeats plus an independent uncertainty review before selecting a more complex architecture. No strong out-of-domain inference based on these 39 IDs. |

Safe binding command, already permitted for preparation:

```powershell
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/run_mlp_development.py --binding
```

Exact development execution from the repo root, for use only after independent review and a separately issued lead receipt bound to that command:

```powershell
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/run_mlp_development.py --approval-receipt '<lead-issued-receipt-path>' --receipt-sha256 '<lead-issued-SHA256>'
```

The receipt references the lead authorization and independent review and pins protocol, runner, architecture, development source and split file. The only output path is a new `next_stage/approved_runs/mlp-development-1` directory. The scientific C02 and O6 mechanisms are separate and unchanged. No approval or official result has been created.
