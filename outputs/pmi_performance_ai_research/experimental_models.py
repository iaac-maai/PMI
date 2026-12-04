"""Untrained research models. This module has no checkpoint or dataset access."""
from dataclasses import dataclass
import random

import numpy as np
import torch
from torch import nn
from torch.nn.utils.rnn import pack_padded_sequence


def seed_experiment(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def mlp(variant="original", *, features=9, dropout=0.15):
    widths = (features, 16, 8)
    if variant not in {"original", "batch_norm", "layer_norm", "dropout", "weight_decay"}:
        raise ValueError(f"unknown MLP variant: {variant}")
    parts = []
    for in_features, out_features in zip(widths, widths[1:]):
        parts.append(nn.Linear(in_features, out_features))
        if variant == "batch_norm":
            parts.append(nn.BatchNorm1d(out_features))
        elif variant == "layer_norm":
            parts.append(nn.LayerNorm(out_features))
        parts.append(nn.ReLU())
        if variant == "dropout":
            parts.append(nn.Dropout(dropout))
    return nn.Sequential(*parts, nn.Linear(widths[-1], 1))


def optimizer_and_schedule(net, variant, lr=1e-3):
    optimizer = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-3 if variant == "weight_decay" else 0)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, factor=.5, patience=8)
    return optimizer, scheduler


@dataclass
class EarlyStopping:
    patience: int = 20
    min_delta: float = 1e-5
    best: float = float("inf")
    stale_epochs: int = 0

    def observe_validation(self, score):
        if not np.isfinite(score):
            raise ValueError("validation metric is nonfinite")
        if score < self.best - self.min_delta:
            self.best = score
            self.stale_epochs = 0
        else:
            self.stale_epochs += 1
        return self.stale_epochs >= self.patience


def batch_sizes(training_rows):
    return [size for size in (8, 16, 32, 64) if training_rows >= size]


def assert_disjoint_families(*partitions):
    observed = set()
    for partition in partitions:
        families = set(partition)
        if not families or None in families or "" in families:
            raise ValueError("every partition needs explicit family IDs")
        if observed & families:
            raise ValueError("project family crosses dataset partitions")
        observed.update(families)


@dataclass(frozen=True)
class GraphBatch:
    x: torch.Tensor
    edge_index: torch.Tensor
    edge_type: torch.Tensor
    graph_id: torch.Tensor
    num_graphs: int

    def to(self, device):
        return GraphBatch(self.x.to(device), self.edge_index.to(device), self.edge_type.to(device),
                          self.graph_id.to(device), self.num_graphs)


def batch_graphs(graphs):
    """Batch independent graphs as disjoint edge sets. No shared-storey shortcut."""
    xs, edges, relations, ids = [], [], [], []
    offset = 0
    for index, (x, edge, types) in enumerate(graphs):
        if x.ndim != 2 or not x.size(0) or edge.ndim != 2 or edge.size(0) != 2 or types.shape != (edge.size(1),):
            raise ValueError("invalid graph shapes")
        if edge.dtype != torch.long or types.dtype != torch.long:
            raise ValueError("edge indices and relation IDs must be int64")
        if edge.numel() and (int(edge.min()) < 0 or int(edge.max()) >= x.size(0)):
            raise ValueError("edge endpoint is outside its graph")
        xs.append(x)
        edges.append(edge + offset)
        relations.append(types)
        ids.append(torch.full((x.size(0),), index, dtype=torch.long, device=x.device))
        offset += x.size(0)
    if not xs:
        raise ValueError("at least one graph is required")
    return GraphBatch(torch.cat(xs), torch.cat(edges, dim=1), torch.cat(relations), torch.cat(ids), len(xs))


def pyg_graph(x, edge_index, edge_type, *, project_family):
    """Optional PyG transport for the same graph schema."""
    from torch_geometric.data import Data

    if not project_family:
        raise ValueError("project family is required")
    graph = batch_graphs([(x, edge_index, edge_type)])
    return Data(x=graph.x, edge_index=graph.edge_index, edge_type=graph.edge_type, project_family=project_family)


def segment_sum(values, index, slots):
    return values.new_zeros((slots, values.shape[-1])).index_add_(0, index, values)


class GraphNorm(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.scale = nn.Parameter(torch.ones(width))
        self.shift = nn.Parameter(torch.zeros(width))
        self.mean_scale = nn.Parameter(torch.ones(width))

    def forward(self, x, graph_ids, count):
        populations = segment_sum(torch.ones_like(x[:, :1]), graph_ids, count).clamp_min(1)
        means = segment_sum(x, graph_ids, count) / populations
        centered = x - means[graph_ids] * self.mean_scale
        var = segment_sum(centered.square(), graph_ids, count) / populations
        return self.scale * centered * (var[graph_ids] + 1e-5).rsqrt() + self.shift


class TypedSAGE(nn.Module):
    """Mean aggregation per edge relation with independent destination/self weights."""
    def __init__(self, width, relations):
        super().__init__()
        self.root = nn.Linear(width, width)
        self.relations = nn.ModuleList(nn.Linear(width, width, bias=False) for _ in range(relations))

    def forward(self, x, edge, edge_type):
        origin, target = edge
        output = self.root(x)
        for relation_id, transform in enumerate(self.relations):
            mask = edge_type == relation_id
            dest = target[mask]
            observed = x[origin[mask]]
            count = segment_sum(torch.ones_like(observed[:, :1]), dest, x.size(0)).clamp_min(1)
            output = output + transform(segment_sum(observed, dest, x.size(0)) / count)
        return output


class GraphRegressor(nn.Module):
    def __init__(self, features, width=32, relations=3, dropout=.1):
        super().__init__()
        self.project = nn.Linear(features, width)
        self.message = TypedSAGE(width, relations)
        self.norm = GraphNorm(width)
        self.head = nn.Sequential(nn.ReLU(), nn.Dropout(dropout), nn.Linear(width, 1))
        self.num_relations = relations

    def forward(self, batch, *, use_edges=True):
        x = self.project(batch.x)
        if use_edges:
            x = x + self.message(x, batch.edge_index, batch.edge_type)
        else:
            # Same parameters and self path as the graph arm, with all edges withheld.
            x = x + self.message(x, batch.edge_index[:, :0], batch.edge_type[:0])
        return self.head(self.norm(x, batch.graph_id, batch.num_graphs))


class TemporalRegressor(nn.Module):
    def __init__(self, features, hidden=32, cell="gru", layer_norm=False):
        super().__init__()
        if cell not in {"gru", "lstm"}:
            raise ValueError("cell must be gru or lstm")
        self.rnn = (nn.GRU if cell == "gru" else nn.LSTM)(2 * features, hidden, batch_first=True)
        self.norm = nn.LayerNorm(hidden) if layer_norm else nn.Identity()
        self.output = nn.Linear(hidden, 1)

    def forward(self, sequence, lengths, observed):
        if observed.shape != sequence.shape or observed.dtype != torch.bool or sequence.ndim != 3:
            raise ValueError("expected values and boolean observation mask with matching N,T,F")
        if lengths.ndim != 1 or lengths.numel() != sequence.size(0) or lengths.dtype != torch.long:
            raise ValueError("lengths must be one int64 value per sequence")
        if not bool(((lengths >= 1) & (lengths <= sequence.size(1))).all()):
            raise ValueError("sequence length outside supported bounds")
        values = torch.where(observed, sequence, 0)
        joined = torch.cat((values, observed.to(sequence.dtype)), dim=-1)
        packed = pack_padded_sequence(joined, lengths.cpu(), batch_first=True, enforce_sorted=False)
        _, state = self.rnn(packed)
        hidden = state[0] if isinstance(state, tuple) else state
        return self.output(self.norm(hidden[-1]))


def clip_gradients(net, maximum=1.0):
    return nn.utils.clip_grad_norm_(net.parameters(), maximum, error_if_nonfinite=True)


def persistence(values):
    known = [value for value in values if value is not None]
    return known[-1] if known else None


def linear_trend(times, values, target_time):
    if len(times) != len(values) or any(t >= target_time for t in times):
        raise ValueError("timestamps must precede the requested target")
    known = [(x, y) for x, y in zip(times, values) if y is not None]
    if len({x for x, _ in known}) < 2:
        return None
    x, y = zip(*known)
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope * target_time + intercept)


def temporal_prefix(observed_at, available_at, values, cutoff, max_observations=12):
    """Keep ordered as-of observations with a separate publication/availability time."""
    if not (len(observed_at) == len(available_at) == len(values)) or max_observations < 1:
        raise ValueError("time axes must align and the cap must be positive")
    if any(a >= b for a, b in zip(observed_at, observed_at[1:])):
        raise ValueError("source observations must be strictly increasing")
    if any(a < t for t, a in zip(observed_at, available_at)):
        raise ValueError("availability cannot precede observation")
    visible = [(t, value) for t, a, value in zip(observed_at, available_at, values)
               if t <= cutoff and a <= cutoff]
    return visible[-max_observations:]


def ridge_baseline(training_x, training_y, *, penalty=1.0):
    """Fit a fixed-penalty linear baseline on an explicitly supplied training partition."""
    x = np.asarray(training_x, dtype=float)
    y = np.asarray(training_y, dtype=float)
    if x.ndim != 2 or not x.size or y.shape != (len(x),) or penalty <= 0 or not np.isfinite(penalty):
        raise ValueError("invalid Ridge training partition")
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("training features must already be imputed within the training partition")
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale[scale == 0] = 1
    z = (x - center) / scale
    intercept = y.mean()
    weights = np.linalg.solve(z.T @ z + penalty * np.eye(z.shape[1]), z.T @ (y - intercept))
    return lambda x: (np.asarray(x) - center) / scale @ weights + intercept
