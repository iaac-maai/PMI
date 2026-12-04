"""Synthetic same-runtime GraphSAGE batching check and CUDA memory measurement."""
import json
from pathlib import Path
import time

import torch

from experimental_models import GraphRegressor, batch_graphs, seed_experiment

OUT = Path(__file__).resolve().parent


def main():
    torch.set_num_threads(4)
    seed_experiment(1527)
    # This stress fixture sizes the batch without reading a source graph or checkpoint.
    graphs = []
    for _ in range(12):
        n = 400
        edge = torch.randint(n, (2, 2400))
        graphs.append((torch.randn(n, 12), edge, torch.randint(0, 3, (edge.size(1),))))
    inputs = batch_graphs(graphs)
    net = GraphRegressor(12, width=64).eval()
    rows = []
    values = {}
    with torch.inference_mode():
        for device in ("cpu", "cuda"):
            batch = inputs.to(device)
            network = net.to(device)
            for use_edges in (True, False):
                for _ in range(5):
                    output = network(batch, use_edges=use_edges)
                if device == "cuda":
                    torch.cuda.synchronize()
                    torch.cuda.reset_peak_memory_stats()
                start = time.perf_counter()
                for _ in range(40):
                    output = network(batch, use_edges=use_edges)
                if device == "cuda":
                    torch.cuda.synchronize()
                rows.append({"device": device, "typed_edges": use_edges, "nodes": len(batch.x),
                             "candidate_edges": batch.edge_index.size(1), "mean_ms": (time.perf_counter() - start) * 25,
                             "gpu_allocator_peak_mib": torch.cuda.max_memory_allocated() / 2**20 if device == "cuda" else None})
                values[device, use_edges] = output.cpu()
    for use_edges in (True, False):
        assert torch.allclose(values["cpu", use_edges], values["cuda", use_edges], rtol=2e-5, atol=1e-5)
    (OUT / "graph_benchmarks.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
