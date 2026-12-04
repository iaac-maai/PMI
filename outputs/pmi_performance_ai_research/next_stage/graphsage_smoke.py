"""Use the existing Cambridge GraphSAGE on generated graphs only."""
from hashlib import sha256
import importlib.metadata
import json
from pathlib import Path
import sys
import time

import torch
import torch_geometric
from torch_geometric.data import Batch, Data
from torch_geometric.nn import BatchNorm, GraphNorm

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
sys.path.insert(0, str(ROOT))
from research.gnn.cambridge_model import CambridgeSAGE


def shuffle_edges(edge_index, graph_ids, seed):
    source, target = edge_index
    owners = graph_ids[source]
    if not torch.equal(owners, graph_ids[target]):
        raise ValueError("cross-project edges are invalid")
    generator = torch.Generator(device=edge_index.device).manual_seed(seed)
    reordered = target.clone()
    for owner in torch.unique(owners):
        indexes = torch.nonzero(owners == owner).flatten()
        permuted = indexes[torch.randperm(len(indexes), generator=generator, device=edge_index.device)]
        reordered[indexes] = target[permuted]
    return torch.stack((source, reordered))


class NormalizedSAGE(CambridgeSAGE):
    """Same encoder, messages and head as CambridgeSAGE with explicit norm selection."""
    def __init__(self, features, kind, width=64, layers=2):
        super().__init__(features, hidden=width, layers=layers)
        if kind == "graph":
            self.norm = torch.nn.ModuleList(GraphNorm(width) for _ in range(layers))
        elif kind == "batch":
            self.norm = torch.nn.ModuleList(BatchNorm(width) for _ in range(layers))
        else:
            raise ValueError("normalization must be graph or batch")
        self.kind = kind

    def forward(self, x, edge_index, graph_ids):
        rev = edge_index.flip(0)
        h = self.enc(x)
        for fwd, bwd, norm in zip(self.fwd, self.bwd, self.norm):
            h = h + self.drop(torch.relu(fwd(h, edge_index) + bwd(h, rev)))
            h = norm(h, graph_ids) if self.kind == "graph" else norm(h)
        return self.head(h).squeeze(-1)


def main():
    torch.manual_seed(92141)
    torch.set_num_threads(4)
    assert torch.__version__ == "2.6.0+cu124" and torch.cuda.is_available()
    graphs = []
    for nodes in (23, 70, 193, 401):
        edges = torch.randint(nodes, (2, nodes * 4))
        graphs.append(Data(x=torch.randn(nodes, 12), edge_index=edges))
    cuda_graphs = [g.to("cuda") for g in graphs]
    batch = Batch.from_data_list(cuda_graphs)
    model = CambridgeSAGE(12).to("cuda").eval()
    shuffled = shuffle_edges(batch.edge_index, batch.batch, 77)
    assert not torch.equal(shuffled, batch.edge_index)
    no_edge = batch.edge_index[:, :0]
    alternatives = {
        "original_individual": lambda: torch.cat([model(g.x, g.edge_index) for g in cuda_graphs]),
        "original_batched": lambda: model(batch.x, batch.edge_index),
        "matched_no_edge": lambda: model(batch.x, no_edge),
        "within_graph_shuffled": lambda: model(batch.x, shuffled),
        "non_graph_linear": torch.nn.Linear(12, 1).to("cuda").eval(),
    }
    for norm in ("graph", "batch"):
        variant = NormalizedSAGE(12, norm).to("cuda").eval()
        alternatives[norm + "_norm"] = lambda net=variant: net(batch.x, batch.edge_index, batch.batch)
    linear = alternatives["non_graph_linear"]
    alternatives["non_graph_linear"] = lambda: linear(batch.x).squeeze(-1)
    rows = []
    predictions = {}
    with torch.inference_mode():
        for name, run in alternatives.items():
            for _ in range(5):
                result = run()
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            for _ in range(25):
                result = run()
            torch.cuda.synchronize()
            assert result.shape == (batch.num_nodes,) and result.isfinite().all()
            rows.append({"variant": name, "mean_ms": (time.perf_counter() - start) * 40,
                         "peak_mib": torch.cuda.max_memory_allocated() / 2**20})
            predictions[name] = result
    diff = (predictions["original_individual"] - predictions["original_batched"]).abs().max().item()
    assert torch.allclose(predictions["original_individual"], predictions["original_batched"], atol=1e-5, rtol=2e-5)
    assert not torch.allclose(predictions["original_batched"], predictions["matched_no_edge"])
    assert not torch.allclose(predictions["original_batched"], predictions["within_graph_shuffled"])
    model.train()
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
    target = torch.zeros(batch.num_nodes, device="cuda")
    before = next(model.parameters()).detach().clone()
    for _ in range(3):
        optimizer.zero_grad(set_to_none=True)
        loss = (model(batch.x, batch.edge_index) - target).square().mean()
        assert loss.isfinite()
        loss.backward()
        optimizer.step()
    assert not torch.equal(before, next(model.parameters()))

    packages = dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions()))
    source = Path(torch.__file__).parent
    old = json.loads((OUT / "gpu_before.json").read_bytes())
    hashes = {p: sha256((source / p).read_bytes()).hexdigest() for p in old["torch_binary_hashes"]}
    assert hashes == old["torch_binary_hashes"]
    assert all(packages[name] == version for name, version in old["packages"].items())
    lock = f"# CPython {sys.version.split()[0]}, Windows x64, PyTorch via its cu124 index\n"
    lock += "\n".join(f"{n}=={v}" for n, v in packages.items()) + "\n"
    (OUT / "requirements-gpu.lock.txt").write_text(lock, encoding="utf-8")
    evidence = {"torch": torch.__version__, "torch_geometric": torch_geometric.__version__,
                "torch_binary_hashes": hashes, "package_additions": {n: v for n, v in packages.items() if n not in old["packages"]},
                "nodes": batch.num_nodes, "edges": batch.edge_index.shape[1], "cuda": torch.version.cuda,
                "maximum_batch_error": diff, "synthetic_optimizer_steps": 3, "benchmarks": rows}
    (OUT / "graphsage_smoke.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in evidence.items() if k != "torch_binary_hashes"}, indent=2))


if __name__ == "__main__":
    main()
