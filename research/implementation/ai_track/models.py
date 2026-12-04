"""AI track Phase A: GraphSAGE test arm and matched controls (PROTOCOL.md section 8).

One module serves A5 (true edges), A6 (no edges), A7 (shuffled edges, applied to the data
with ``shuffled_copy``) and A8 (precedence only), so parameter counts match by construction.
"""
from __future__ import annotations

import torch
from torch import nn
from torch_geometric.nn import SAGEConv

EDGE_MODES = ("full", "none", "prec_only")
SHUFFLE_SEED = 20261130


class ActivitySAGE(nn.Module):
    def __init__(self, n_in: int, hidden: int = 64, layers: int = 2, dropout: float = 0.1,
                 edge_mode: str = "full"):
        super().__init__()
        if edge_mode not in EDGE_MODES:
            raise ValueError(edge_mode)
        self.edge_mode = edge_mode
        self.enc = nn.Sequential(nn.Linear(n_in, hidden), nn.ReLU(), nn.Dropout(dropout))
        self.fwd = nn.ModuleList(SAGEConv(hidden, hidden, aggr="mean") for _ in range(layers))
        self.rev = nn.ModuleList(SAGEConv(hidden, hidden, aggr="mean") for _ in range(layers))
        self.comp = nn.ModuleList(SAGEConv(hidden, hidden, aggr="mean") for _ in range(layers))
        self.norm = nn.ModuleList(nn.LayerNorm(hidden) for _ in range(layers))
        self.drop = nn.Dropout(dropout)
        self.head = nn.Sequential(nn.Linear(hidden, hidden), nn.ReLU(), nn.Linear(hidden, 1))

    def forward(self, x, edge_index, edge_index_comp):
        empty = edge_index.new_zeros((2, 0))
        if self.edge_mode == "none":
            edge_index, edge_index_comp = empty, empty
        elif self.edge_mode == "prec_only":
            edge_index_comp = empty
        rev = edge_index.flip(0)
        h = self.enc(x)
        for f, b, c, n in zip(self.fwd, self.rev, self.comp, self.norm):
            m = f(h, edge_index) + b(h, rev) + c(h, edge_index_comp)
            h = n(h + self.drop(torch.relu(m)))
        return self.head(h).squeeze(-1)


def shuffle_edges(edge_index: torch.Tensor, seed: int) -> torch.Tensor:
    """Permute the destination column: preserves every node's out- and in-degree."""
    if edge_index.shape[1] == 0:
        return edge_index.clone()
    g = torch.Generator().manual_seed(int(seed))
    perm = torch.randperm(edge_index.shape[1], generator=g)
    return torch.stack([edge_index[0], edge_index[1][perm]])


def shuffled_copy(data, ordinal: int):
    """A7 input: same nodes and features, edges shuffled per edge type (seed 20261130 + ordinal)."""
    d = data.clone()
    d.edge_index = shuffle_edges(data.edge_index, SHUFFLE_SEED + ordinal)
    d.edge_index_comp = shuffle_edges(data.edge_index_comp, SHUFFLE_SEED + ordinal + 7_000_000)
    return d


def n_params(model: nn.Module) -> int:
    return sum(p.numel() for p in model.parameters())
