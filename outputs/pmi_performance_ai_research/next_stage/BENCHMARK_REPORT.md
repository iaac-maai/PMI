# Next-stage benchmark results

3 December 2026 · Isolated research only

| Unseen synthetic IFC elements | Fresh IFC extraction | Full contact scan | Indexed contact scan | Incremental contact update | Verified geometry cache hit |
|---:|---:|---:|---:|---:|---:|
| 32 | 33.21 ms | 0.263 ms | 0.035 ms | 0.037 ms | 0.017 ms |
| 288 | 280.95 ms | 21.40 ms | 0.778 ms | 0.435 ms | 0.029 ms |
| 1,536 | 4,438.55 ms | 1,344.09 ms | 48.62 ms | 18.89 ms | 0.111 ms |

Each fixture family has an explicit synthetic project identity and metre units. The preparation uses a sparse regular grid of supported axis-aligned solid boxes. The two revisions in each family share a project identity and include one added element, one removed element and one modified extent. Exact contact sets and graph adjacency matched complete recomputation. In the largest fixture, 766 contact edges and all but five nodes were reusable. Local adjacency went from 2.37 ms to 0.97 ms. Geometry extraction still parsed and meshed the revised IFC in full. An incremental contact timing excludes that work, and the cache-hit timing excludes raw source read, SHA-256 calculation and HTTP. Dense or overlapping geometries can still approach quadratic sweep work. The three separately retained IFC specification specimens exercised explicit unsupported-unit and partial-geometry returns, with prediction unavailable in every case.

The asynchronous controls tested same-scope work sharing, permission revocation, stale revision refusal and cancellation of one observer without killing shared work. The queue is a local reference without persistence. Alternative-value reuse is scoped to the same decision inputs and feasibility context. Stakeholder weights are separate ranking inputs. The adaptive dispatch test selected CUDA only for an exact, measured synthetic workload with available capacity and resident data. Unknown providers and workloads fall back to CPU; the registered MLP policy was not changed.

The actual Cambridge GraphSAGE ran with 687 synthetic nodes and 2,748 edges. The batched CUDA forward averaged 2.82 ms versus 10.88 ms for per-graph calls, with maximum absolute output delta 1.68×10⁻⁷. The workload recorded 10.50 MiB batched allocator peak and included no-edge, within-graph shuffled, non-graph, GraphNorm and BatchNorm controls. Three synthetic optimizer steps exercised the CUDA backward path. These timings do not establish an accuracy benefit from the graph.

The MLP protocol smoke checked 20 generated variant/batch combinations. The archived training split audit verified 15 family-grouped development folds. All had 24–26 fitting rows, supporting requested batches of 8 and 16 only. The temporal smoke exercised seven methods on 48 generated fitting sequences and 16 separately generated smoke sequences. Ridge and persistence had lower synthetic MAE than the neural approaches under this short smoke configuration. No real-data fit or held-out evaluation occurred.

[Raw IFC timings](UNSEEN_IFC_BENCHMARKS.csv) · [IFC equivalence and submission metadata](generalization_evidence.json) · [Non-box IFC fixture controls](specification_ifc_controls.json) · [Graph benchmark](graphsage_smoke.json) · [MLP protocol smoke](mlp_protocol_smoke.json) · [Temporal smoke](temporal_smoke.json)
