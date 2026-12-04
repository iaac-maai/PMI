# PMI performance and AI research candidate

From the repository root in PowerShell:

```powershell
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/benchmark_hardware.py
& .\.venv-gpu\Scripts\python.exe -B outputs/pmi_performance_ai_research/benchmark_graph.py
& .\.venv\Scripts\python.exe -B outputs/pmi_performance_ai_research/benchmark_pipeline.py
& .\.venv-planning\Scripts\python.exe -B outputs/pmi_performance_ai_research/benchmark_reference_solvers.py
& .\.venv\Scripts\python.exe -B outputs/pmi_performance_ai_research/audit_temporal.py
Push-Location outputs/pmi_performance_ai_research
& ..\..\.venv-gpu\Scripts\python.exe -B -m unittest -v test_experimental_models test_optimization test_prediction_contract
Pop-Location
```

The pipeline profile requires the preserved Decision Intelligence archive, checked and extracted into the reviewed sibling `outputs/pmi_di2_independent_checkpoint_copy_20261203`. It performs local hypothetical-fixture computation with temporary state. Only the benchmarks use synthetic optimizer steps; no official training, real held-out evaluation, dependency changes or service deployment occurred in this research run. The separate Phase B independent verification exercised the inherited pinned inference regression using its accepted fixture evidence.

The final synthetic suite passed 10 tests. The optional PyG adapter also passed in the existing CPU environment. The independent computation compatibility contract has its own five passing cases.

[Hardware](HARDWARE_CUDA_AUDIT.md) · [Environment](GPU_ENVIRONMENT_SETUP.md) · [Timings and limitations](PIPELINE_PROFILING_REPORT.md) · [MLP protocol](MLP_NORMALIZATION_EXPERIMENTS.md) · [Graph audit](GNN_OPTIMIZATION_REPORT.md) · [Temporal audit](LSTM_GRU_DATASET_AUDIT.md) · [Hybrid gate](HYBRID_ARCHITECTURE_SPECIFICATION.md) · [Prediction contract](PREDICTION_INTEGRATION_CONTRACT.md) · [Roadmap](PRIORITIZED_OPTIMIZATION_ROADMAP.md)
