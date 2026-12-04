"""AI track Phase A: training skeleton (PROTOCOL.md section 9).

Full mode is refused unless REVIEW_APPROVED exists and PROTOCOL.sha256 matches PROTOCOL.md.
Smoke mode (--smoke) uses tiny data from training families with the smoke seed only.
Never generates or reads Test-A / Test-B data. Outputs go to outputs/ai_track/ only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "outputs", "ai_track")

import baselines as B  # noqa: E402
import generator as G  # noqa: E402
import graph as GR  # noqa: E402
import models as M  # noqa: E402
import simulator as S  # noqa: E402

NEURAL = ("A4", "A5", "A6", "A7", "A8")
SAGE_MODE = {"A5": "full", "A6": "none", "A7": "full", "A8": "prec_only"}
GRID = {"neural": [(h, lr) for h in (32, 64) for lr in (1e-3, 3e-3)],
        "A2": [0.1, 1.0, 10.0, 100.0], "A3": [(d, lr) for d in (4, 8) for lr in (0.05, 0.1)]}
FULL = dict(n_base=G.N_BASE_PER_FAMILY, seed=G.MASTER_SEED, epochs=100, patience=15,
            seeds=(0, 1, 2), budget_s=45 * 60)
SMOKE = dict(n_base=1, seed=G.SMOKE_SEED, epochs=3, patience=2, seeds=(0,), budget_s=120)
SCALE = 480.0


def protocol_ok() -> bool:
    """SHA-256 of PROTOCOL.md (CRLF normalised to LF) equals the frozen value."""
    with open(os.path.join(HERE, "PROTOCOL.md"), "rb") as fh:
        digest = hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()
    with open(os.path.join(HERE, "PROTOCOL.sha256"), encoding="ascii") as fh:
        return fh.read().split()[0] == digest


def require_review():
    if not os.path.exists(os.path.join(HERE, "REVIEW_APPROVED")):
        raise SystemExit("REFUSED: full run requires research/implementation/ai_track/REVIEW_APPROVED")
    if not protocol_ok():
        raise SystemExit("REFUSED: PROTOCOL.md does not match PROTOCOL.sha256")


def build(split, cfg, families=None):
    projects = (G.generate_split(split, cfg["n_base"], cfg["seed"]) if families is None else
                [p for f in families for p in G.generate_family(f, cfg["n_base"], cfg["seed"])])
    return [GR.build_data(p, S.simulate_project(p)) for p in projects]


def scaled(datas, scaler):
    out = []
    for d in datas:
        c = d.clone()
        c.x = torch.from_numpy(scaler(d.x.numpy()))
        out.append(c)
    return out


def predict_nn(model, datas):
    from torch_geometric.loader import DataLoader
    model.eval()
    with torch.no_grad():
        return np.concatenate([model(b.x, b.edge_index, b.edge_index_comp).numpy() * SCALE
                               for b in DataLoader(datas, batch_size=64)])


def fit_nn(arm, hidden, lr, seed, tr, va, cfg, target="y"):
    from torch_geometric.loader import DataLoader
    torch.manual_seed(seed)
    np.random.seed(seed)
    n_in = tr[0].x.shape[1]
    model = (B.MLP(n_in, hidden) if arm == "A4" else
             M.ActivitySAGE(n_in, hidden, edge_mode=SAGE_MODE[arm]))
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    yv = np.concatenate([getattr(d, target).numpy() for d in va])
    best, best_state, stale = float("inf"), None, 0
    for _epoch in range(cfg["epochs"]):
        model.train()
        for b in DataLoader(tr, batch_size=32, shuffle=True):
            opt.zero_grad()
            pred = model(b.x, b.edge_index, b.edge_index_comp)
            loss = torch.nn.functional.l1_loss(pred, getattr(b, target) / SCALE)
            loss.backward()
            opt.step()
        mae = float(np.mean(np.abs(np.clip(predict_nn(model, va), 0, None) - yv)))
        if mae < best:
            best, stale = mae, 0
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
        else:
            stale += 1
            if stale >= cfg["patience"]:
                break
    model.load_state_dict(best_state)
    return model, best


def fit_tabular(arm, hp, seed, Xtr, ytr, scaler):
    if arm == "A0z":
        return B.ZeroBaseline().fit(Xtr, ytr), False
    if arm == "A0m":
        return B.MeanBaseline().fit(Xtr, ytr), False
    if arm == "A1":
        return B.LoadHeuristic().fit(Xtr, ytr), False
    if arm == "A2":
        return B.ridge(hp).fit(scaler(Xtr), ytr), True
    return B.tree(hp[0], hp[1], seed).fit(Xtr, ytr), False


def run(cfg, out_dir, families=None):
    GR.assert_no_leakage()
    t0 = time.time()
    tr_raw = build("train", cfg, families)
    va_raw = build("val", cfg, None if families is None else families)
    Xtr, ytr, _ = B.stack(tr_raw)
    Xva, yva, _ = B.stack(va_raw)
    scaler = B.Scaler().fit(Xtr)
    tr, va = scaled(tr_raw, scaler), scaled(va_raw, scaler)
    shuf = {"tr": [M.shuffled_copy(d, i) for i, d in enumerate(tr)],
            "va": [M.shuffled_copy(d, 100_000 + i) for i, d in enumerate(va)]}
    log = {"protocol": "PMI-AI-PhaseA-resource-wait-v1", "scope": "hypothetical_fixture_only",
           "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"), "tuning": {}, "selected": {},
           "val_mae": {}}
    os.makedirs(out_dir, exist_ok=True)

    def mae(p):
        return float(np.mean(np.abs(np.clip(p, 0, None) - yva)))

    for arm in ("A0z", "A0m", "A1", "A2", "A3"):
        grid = GRID.get(arm, [None])
        scores = []
        for hp in grid:
            m, std = fit_tabular(arm, hp, 0, Xtr, ytr, scaler)
            scores.append(mae(m.predict(scaler(Xva) if std else Xva)))
        k = int(np.argmin(scores))
        log["tuning"][arm] = list(zip(map(str, grid), scores))
        log["selected"][arm], log["val_mae"][arm] = grid[k], scores[k]
    for arm in NEURAL:
        trd, vad = (shuf["tr"], shuf["va"]) if arm == "A7" else (tr, va)
        scores = []
        for hidden, lr in GRID["neural"]:
            if time.time() - t0 > cfg["budget_s"]:
                log["budget_exceeded"] = True
                break
            model, best = fit_nn(arm, hidden, lr, 0, trd, vad, cfg)
            scores.append(best)
        if log.get("budget_exceeded"):
            break
        k = int(np.argmin(scores))
        hidden, lr = GRID["neural"][k]
        log["tuning"][arm] = list(zip(map(str, GRID["neural"]), scores))
        log["selected"][arm] = [hidden, lr]
        seed_mae = []
        for seed in cfg["seeds"]:
            model, best = fit_nn(arm, hidden, lr, seed, trd, vad, cfg)
            torch.save(model.state_dict(), os.path.join(out_dir, f"{arm}_seed{seed}.pt"))
            seed_mae.append(best)
        log["val_mae"][arm] = float(np.mean(seed_mae))
    if not log.get("budget_exceeded"):
        log["strongest_non_graph"] = B.strongest_non_graph(log["val_mae"])
    log["scaler"] = {"mu": scaler.mu.tolist(), "sd": scaler.sd.tolist()}
    log["n_in"] = int(Xtr.shape[1])
    log["wall_s"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "selection.json"), "w", encoding="utf-8") as fh:
        json.dump(log, fh, indent=1, default=str)
    return log


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--smoke", action="store_true")
    g.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    if a.full:
        require_review()
        return run(FULL, os.path.join(OUT, "run"))
    return run(SMOKE, os.path.join(OUT, "smoke"), families=("F1_frame_low", "F3_repetitive_low"))


if __name__ == "__main__":
    print(json.dumps({k: v for k, v in main().items() if k != "scaler"}, indent=1, default=str))
