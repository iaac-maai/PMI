# Approval request 2 · Cambridge GraphSAGE development comparison

**Status: proposal only.** A synthetic run proved the existing architecture works on CUDA with disjoint PyG graph batches. Further code review is required for a real-data CUDA adapter and its separate experiment binding.

- Use the already pinned development graph cache in `data/processed/gnn_cambridge` and frozen conservative development blocks from the Stage 2 split. Archive reports 163 development graphs, 70 blocks and 144,110 labelled activities. Graph cache metadata records zero locked projects materialized. Keep all 99 Cambridge Stage 2.3E locked test blocks sealed. Do not mix with DSLIB.
- Target is reported completed-activity elapsed calendar days, with network `log1p` and report in days. Raw labels are reported records with historical data-quality limits. Hold out entire conservative blocks and keep inner stopping separate. Baselines are development-fit median, Ridge and matched tabular/no-edge controls.
- Existing node features are activity-description text, project type and UK region. Fit TF-IDF, SVD, categories and scaling inside fit blocks only. Inputs require confidence that upstream descriptions and topology existed at prediction time. The existing directed edge represents within-project predecessor relationships plus a distinct reverse pass. Calendar lags, dates and completed durations are excluded. Freeze the graph snapshot and avoid post-completion edges.
- Compare original per-graph GraphSAGE, the same computation batched, graph and batch normalization alternatives, no-edge, and destination shuffling within each graph with degree marginals preserved. No-edge and shuffled-edge comparisons share encoder, head, seeds, training budget and target. Report block-weighted MAE, RMSE and clustered paired uncertainty against Ridge and matched controls. Require repeatable improvement and positive evidence for the original topology before attributing a gain to graph structure.
- Allocate one GPU owner, explicit node/edge budgets, five development folds, three seeds, 100 epochs per arm maximum, and a proposed six-hour elapsed limit with 6 GiB device budget. Freeze card-specific worker and batch policies before authorization. Report peak memory, seconds, failures, coverage and variation across seeds. CUDA performance smoke evidence contains no real-data fit.

Exact existing run for a **separately approved development reference replay**, with a fresh destination:

```powershell
& .\.venv\Scripts\python.exe -B -m research.gnn.train_cambridge --out outputs/pmi_performance_ai_research/next_stage/approved_runs/cambridge-development-reference
```

This legacy reference runner covers the frozen Stage 3.7 arms only. It must not be used as evidence for the proposed CUDA normalization or shuffled-edge training comparison. The exact CUDA real-data command is pending a separately reviewed driver that enforces the block, GPU budget and feature-availability policy. The currently runnable CUDA command is synthetic only:

```powershell
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/graphsage_smoke.py
```
