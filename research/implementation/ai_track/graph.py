"""AI track Phase A: activity-level graph construction from pre-scheduling information only.

Features come from the project specification (durations, demands, capacities, declared
precedence and holds). Nothing here reads a dispatched schedule; labels are attached by
``attach_labels`` from a separate dict. This module must not import the simulator.
"""
from __future__ import annotations

import numpy as np

K = 4
HOLD_WM_FACTOR = 2400.0 / 10080.0  # working minutes per calendar minute in the default week
FEATURE_NAMES = (
    "log_duration", "duration_over_cpm",
    "dem_cap_r0", "dem_cap_r1", "dem_cap_r2", "dem_cap_r3",
    "log_cap_r0", "log_cap_r1", "log_cap_r2", "log_cap_r3",
    "log_n_pred", "log_n_succ", "cpm_es_norm", "cpm_float_norm", "cpm_critical",
    "max_in_hold_days", "rpw_norm", "n_resources_used",
    "log_n_activities", "intensity_r0", "intensity_r1", "intensity_r2", "intensity_r3",
    "log_n_competitors", "load_score", "load_excess", "log_n_ancestors", "log_n_descendants",
)
FORBIDDEN_TOKENS = {"start", "finish", "wait", "waiting", "delay", "displacement", "actual",
                    "realised", "realized", "sim", "simulated", "label", "y", "propagated", "slip"}


def assert_no_leakage(names=FEATURE_NAMES):
    bad = [n for n in names if FORBIDDEN_TOKENS & set(n.lower().split("_"))]
    if bad:
        raise ValueError(f"schedule-derived feature names: {bad}")
    return True


def cpm(durations, edges):
    """Resource-unconstrained CPM in working minutes; holds converted by HOLD_WM_FACTOR."""
    n = len(durations)
    dur = np.asarray(durations, dtype=float)
    preds = [[] for _ in range(n)]
    succs = [[] for _ in range(n)]
    for p, s, h in edges:
        preds[s].append((p, h * HOLD_WM_FACTOR))
        succs[p].append((s, h * HOLD_WM_FACTOR))
    indeg = [len(preds[i]) for i in range(n)]
    order, queue = [], [i for i in range(n) if indeg[i] == 0]
    while queue:
        i = queue.pop(0)
        order.append(i)
        for s, _h in succs[i]:
            indeg[s] -= 1
            if indeg[s] == 0:
                queue.append(s)
    if len(order) != n:
        raise ValueError("cycle")
    es = np.zeros(n)
    for i in order:
        es[i] = max((es[p] + dur[p] + h for p, h in preds[i]), default=0.0)
    length = float(max(es + dur)) if n else 0.0
    lf = np.full(n, length)
    rpw = np.zeros(n)
    for i in reversed(order):
        lf[i] = min((lf[s] - dur[s] - h for s, h in succs[i]), default=length)
        rpw[i] = dur[i] + max((rpw[s] for s, _h in succs[i]), default=0.0)
    reach = np.zeros((n, n), dtype=bool)  # reach[i, j]: j is an ancestor of i
    for i in order:
        for p, _h in preds[i]:
            reach[i] |= reach[p]
            reach[i, p] = True
    return {"order": order, "es": es, "lf": lf, "float": lf - dur - es, "length": max(length, 1.0),
            "rpw": rpw, "reach": reach, "preds": preds, "succs": succs}


def features(project):
    """Return (X float32 [n, F], competition edge index [2, E], precedence edge index [2, E])."""
    n = project.n
    dur = np.asarray(project.durations, dtype=float)
    dem = np.asarray(project.demands, dtype=float).reshape(n, K)
    cap = np.asarray(project.capacities, dtype=float)
    c = cpm(project.durations, project.edges)
    L = c["length"]
    reach = c["reach"]
    incomparable = ~(reach | reach.T) & ~np.eye(n, dtype=bool)
    lo = np.maximum(c["es"][:, None], c["es"][None, :])
    hi = np.minimum(c["lf"][:, None], c["lf"][None, :])
    overlap = np.clip(hi - lo, 0.0, None)
    win = np.maximum(c["lf"] - c["es"], dur)
    comp_any = np.zeros((n, n), dtype=bool)
    load = np.zeros(n)
    for r in range(K):
        users = dem[:, r] > 0
        mask = incomparable & users[:, None] & users[None, :]
        comp_any |= mask
        lr = (dem[:, r] + (mask * overlap * dem[None, :, r]).sum(1) / win) / cap[r]
        load = np.where(users, np.maximum(load, lr), load)
    n_pred = np.array([len(p) for p in c["preds"]], dtype=float)
    n_succ = np.array([len(s) for s in c["succs"]], dtype=float)
    max_hold = np.array([max((h for _p, h in c["preds"][i]), default=0.0) for i in range(n)])
    max_hold = max_hold / HOLD_WM_FACTOR / 1440.0
    intensity = (dem * dur[:, None]).sum(0) / (cap * L)
    cols = [
        np.log1p(dur), dur / L,
        *[dem[:, r] / cap[r] for r in range(K)],
        *[np.full(n, np.log1p(cap[r])) for r in range(K)],
        np.log1p(n_pred), np.log1p(n_succ), c["es"] / L, c["float"] / L,
        (c["float"] <= 1e-9).astype(float), max_hold, c["rpw"] / L, (dem > 0).sum(1).astype(float),
        np.full(n, np.log1p(n)), *[np.full(n, intensity[r]) for r in range(K)],
        np.log1p(comp_any.sum(1)), load, np.maximum(load - 1.0, 0.0),
        np.log1p(reach.sum(1)), np.log1p(reach.sum(0)),
    ]
    X = np.stack(cols, axis=1).astype(np.float32)
    assert X.shape[1] == len(FEATURE_NAMES)
    ii, jj = np.nonzero(comp_any)
    comp = np.stack([ii, jj]).astype(np.int64)
    prec = np.array([[p for p, _s, _h in project.edges], [s for _p, s, _h in project.edges]],
                    dtype=np.int64).reshape(2, -1)
    return X, comp, prec


def build_data(project, labels=None):
    """torch_geometric Data: x, edge_index (pred -> succ), edge_index_comp (symmetric)."""
    import torch
    from torch_geometric.data import Data

    X, comp, prec = features(project)
    d = Data(x=torch.from_numpy(X), edge_index=torch.from_numpy(prec),
             edge_index_comp=torch.from_numpy(comp), num_nodes=project.n)
    d.project_id, d.group_id, d.family, d.variant = (project.project_id, project.group_id,
                                                      project.family, project.variant)
    if labels is not None:
        attach_labels(d, labels)
    return d


def attach_labels(data, labels):
    import torch

    data.y = torch.tensor(labels["resource_wait_wm"], dtype=torch.float32)
    data.y2 = torch.tensor(labels["displacement_wm"], dtype=torch.float32)
    return data
