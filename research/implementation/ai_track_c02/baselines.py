"""AI track Phase A: non-graph baselines A0z, A0m, A1, A2, A3, A4 (PROTOCOL.md section 8)."""
from __future__ import annotations

import numpy as np
import torch
from torch import nn

import graph as GR

I_LOAD = GR.FEATURE_NAMES.index("load_score")
I_EXCESS = GR.FEATURE_NAMES.index("load_excess")


def stack(datas, target="y"):
    """Node table: X (raw features), y, group ids per node."""
    X = np.concatenate([d.x.numpy() for d in datas])
    y = np.concatenate([getattr(d, target).numpy() for d in datas]).astype(float)
    groups = np.concatenate([[d.group_id] * d.num_nodes for d in datas])
    return X, y, groups


class Scaler:
    """Mean/std fitted on training nodes only."""

    def fit(self, X):
        self.mu = X.mean(0)
        self.sd = X.std(0)
        self.sd[self.sd < 1e-8] = 1.0
        return self

    def __call__(self, X):
        return ((X - self.mu) / self.sd).astype(np.float32)


class ZeroBaseline:  # A0z
    def fit(self, X, y):
        return self

    def predict(self, X):
        return np.zeros(len(X))


class MeanBaseline:  # A0m
    def fit(self, X, y):
        self.m = float(np.mean(y))
        return self

    def predict(self, X):
        return np.full(len(X), self.m)


class LoadHeuristic:  # A1: OLS y ~ 1 + load_score + load_excess (raw feature scale)
    def _design(self, X):
        return np.column_stack([np.ones(len(X)), X[:, I_LOAD], X[:, I_EXCESS]])

    def fit(self, X, y):
        self.coef, *_ = np.linalg.lstsq(self._design(X), y, rcond=None)
        return self

    def predict(self, X):
        return self._design(X) @ self.coef


def ridge(alpha: float):  # A2 (expects standardized X)
    from sklearn.linear_model import Ridge
    return Ridge(alpha=alpha)


def tree(max_depth: int, learning_rate: float, seed: int = 0):  # A3 (raw X)
    from sklearn.ensemble import HistGradientBoostingRegressor
    return HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, max_depth=max_depth,
                                         learning_rate=learning_rate, early_stopping=False,
                                         random_state=seed)


class MLP(nn.Module):  # A4; forward signature matches ActivitySAGE, edges ignored
    def __init__(self, n_in: int, hidden: int = 64, dropout: float = 0.1):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(n_in, hidden), nn.ReLU(), nn.Dropout(dropout),
                                 nn.Linear(hidden, hidden), nn.ReLU(), nn.Dropout(dropout),
                                 nn.Linear(hidden, 1))

    def forward(self, x, edge_index=None, edge_index_comp=None):
        return self.net(x).squeeze(-1)


def strongest_non_graph(val_mae: dict) -> str:
    """Eligible arms for criterion 1, chosen on validation MAE only."""
    eligible = {k: v for k, v in val_mae.items() if k in ("A0z", "A0m", "A1", "A2", "A3", "A4")}
    return min(eligible, key=eligible.get)
