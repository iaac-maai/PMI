# PMI next optimization and research candidate

From the repository root in PowerShell:

```powershell
& .\.venv\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/benchmark_unseen.py
& .\.venv\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/probe_specification_ifcs.py
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/graphsage_smoke.py
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/mlp_protocol_smoke.py
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/temporal_smoke.py
& .\.venv\Scripts\python.exe -B outputs/pmi_performance_ai_research/next_stage/audit_dslib_sequences.py
Push-Location outputs/pmi_performance_ai_research/next_stage
& ..\..\..\.venv\Scripts\python.exe -B -m unittest -v test_next_stage
Pop-Location
```

The seven new controls, three retained IFC coverage controls and ten inherited synthetic tests passed. The 83 standalone accepted cases and 17 frozen reference cases passed. Registered source hashes passed 9/9. Combined baseline remains FAIL because of the independently reproduced three protected deltas and 180 extra protected paths. The baseline reported unchanged protected fingerprints during its run. Keep reproduction JSON and CSV separate from scientific authorization.

The indexed contact prototype, immutable cache, scoped job wrapper, adjacency reuse, GraphSAGE adapter, temporal comparison and audits are confined to this directory. Retire this directory from the application import path to roll back use of the prototypes. Existing C03 remains unchanged. Dependency rollback, if later needed, can remove exactly the 18 additions recorded in the receipt from `.venv-gpu` after separate verification. The existing base PyTorch never needs replacement for that rollback.

- [C03 contracts and reuse scope](CLAUDE_C03_HANDOFF.md)
- [Benchmark report](BENCHMARK_REPORT.md) and [fixture measurements](UNSEEN_IFC_BENCHMARKS.csv)
- [GPU dependency record](GPU_DEPENDENCY_RECORD.md)
- [MLP authorization](MLP_AUTHORIZATION_REQUEST.md), [Cambridge GraphSAGE authorization](CAMBRIDGE_GNN_AUTHORIZATION_REQUEST.md), [DSLIB temporal authorization](DSLIB_TEMPORAL_AUTHORIZATION_REQUEST.md), and [IFC revision prediction authorization](IFC_REVISION_PREDICTION_AUTHORIZATION_REQUEST.md)
- [Unseen IFC test](DECEMBER_14_GENERALIZATION_TEST.md) and [December 14 roadmap](DECEMBER_14_INTEGRATION_ROADMAP.md)
