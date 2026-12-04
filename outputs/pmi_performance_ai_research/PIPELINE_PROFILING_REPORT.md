# Pipeline profiling

**Prioritize repeated IFC comparison and graph construction.** The V1–V3 untimed route took 3.32 s per uncached request in the local fixture. The ordered comparison and graph workers are measured suboperations of the overall route. Avoid summing nested timings.

| Operation | Measured median |
|---|---:|
| Full untimed revision-impact route | 3,321 ms |
| Ordered revision comparison | 1,109 ms |
| Untimed graph generation, V3 worker including process startup and JSON | 742 ms |
| V3 geometry, parse and Qto | 145 ms |
| IFC parse | 4.53 ms |
| Pair contact detection with resident geometry | 3.97 ms |
| Formwork and quantity aggregation with resident contacts | 2.85 ms |
| Four hypothetical alternative calculations with warm geometry | 7.19 ms |
| Pinned CPU MLP manual forward, two single calls | 0.321 ms |
| Same MLP, two descriptors in one batch | 0.138 ms |
| Scoped immutable comparison payload cache hit | 0.0077 ms |

The operating-system file cache was warm. First-request rows start with an empty application cache. Repeated stage runs use independent parses, explicit application cache hits, or resident data as listed in the CSV. Cold storage and production traffic were not tested. Reused payload bytes matched the independent computation for counts, graph changes and impacts. Request-specific wrappers may be reconstructed around the cached deterministic payload. Batch inference and the single-call outputs matched exactly for the two manual descriptor sets. Peak CPU working set was 567.29 MiB for the parent profiling process. The isolated graph worker's peak and a whole-process tree peak were not measured.

The authorized registered v1.1 controlled solver benchmark used the planning environment in memory. Median CPM comparison was 62.77 ms and CP-SAT was 720.03 ms. Every CP-SAT repeat was validated and returned the fixture's 40,445-minute optimum. The two solvers represent different scheduling constraints. They were not run on the multistorey models.

On the same PyTorch 2.6.0 build, FP32 CPU vs CUDA batch inference was 0.113 vs 0.275 ms at batch 8/width 16, 0.689 vs 0.362 ms at batch 64/width 256, and 9.55 vs 0.378 ms at batch 512/width 512. The 512-row synthetic optimizer-step workload reached about 26,045 vs 263,851 samples/s. Data were resident, so these are batch timings, not browser, upload or per-user latency. Ten warmups, synchronized blocks of eight iterations, and four CPU threads were used. Allocator peak on CUDA FP32 was 23.41 MiB and parent process high-water CPU working set reached 1,117.53 MiB over the sequential sweep. GPU utilization is sampled device-wide, so background activity and the short observation window can affect it.

FP32 CPU/CUDA maximum absolute forward difference was 2.09×10⁻⁷. AMP FP16 gave 1.81×10⁻⁴ and all synthetic outputs remained finite. AMP was slower than CUDA FP32 across this sweep. Retain FP32 while evaluating larger validated workloads separately. No real-data training, held-out scoring or training-convergence claim follows from the synthetic optimizer-step benchmark.

[Pipeline measurements](PERFORMANCE_BENCHMARKS.csv) · [Equivalence controls](pipeline_equivalence.json) · [CPU/GPU matrix](CPU_GPU_BENCHMARKS.csv) · [Controlled solvers](REFERENCE_SOLVER_BENCHMARKS.csv)
