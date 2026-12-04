"""AI track Phase A: evaluation skeleton (PROTOCOL.md sections 10-11).

Full mode: requires REVIEW_APPROVED, a matching PROTOCOL.sha256 and outputs/ai_track/run/selection.json;
generates Test-A/Test-B, evaluates once and writes the TEST_OPENED marker (a second run is refused).
Smoke mode evaluates smoke-seed training-family data only (never test families).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import baselines as B  # noqa: E402
import generator as G  # noqa: E402
import models as M  # noqa: E402
import train as T  # noqa: E402

BOOT_N, BOOT_SEED = 2000, 20261130
THRESH = {"C1": 0.10, "C2": 0.05, "C3": 0.05}


def metrics(pred, y, groups, variants=None):
    e = pred - y
    a = np.abs(e)
    ss = float(np.sum((y - y.mean()) ** 2))
    out = {"MAE": float(a.mean()), "RMSE": float(np.sqrt(np.mean(e ** 2))),
           "MedAE": float(np.median(a)), "R2": float(1 - np.sum(e ** 2) / ss) if ss > 0 else None,
           "P90AE": float(np.percentile(a, 90)),
           "MAE_zero": float(a[y == 0].mean()) if (y == 0).any() else None,
           "MAE_pos": float(a[y > 0].mean()) if (y > 0).any() else None,
           "neg_frac": float(np.mean(pred < 0))}
    ug = np.unique(groups)
    out["macro_project_MAE"] = float(np.mean([a[groups == g].mean() for g in ug]))
    out["aggregate_error"] = float(np.mean([abs(e[groups == g].sum()) for g in ug]))
    if variants is not None:
        out["by_variant"] = {v: float(a[variants == v].mean()) for v in np.unique(variants)}
    return out


def bootstrap(abs_a, abs_b, groups, n=BOOT_N, seed=BOOT_SEED):
    """Paired group bootstrap of r = 1 - MAE_a / MAE_b and d = MAE_b - MAE_a."""
    ug, inv = np.unique(groups, return_inverse=True)
    sa = np.bincount(inv, abs_a)
    sb = np.bincount(inv, abs_b)
    cnt = np.bincount(inv)
    rng = np.random.default_rng(seed)
    rs, ds = [], []
    for _ in range(n):
        w = np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug))
        ma, mb = (w * sa).sum() / (w * cnt).sum(), (w * sb).sum() / (w * cnt).sum()
        ds.append(mb - ma)
        rs.append(1 - ma / mb if mb > 0 else np.nan)
    ma, mb = abs_a.mean(), abs_b.mean()
    r = float(1 - ma / mb) if mb > 0 else None
    return {"r": r, "d": float(mb - ma),
            "r_ci": [float(np.nanpercentile(rs, 2.5)), float(np.nanpercentile(rs, 97.5))] if r is not None else None,
            "d_ci": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))]}


def criteria(cmp_pooled, cmp_parts, min_post_pred, leakage_ok):
    def ok_r(c, t):
        return None if c["r"] is None else c["r"] >= t
    res = {k: ok_r(cmp_pooled[k], t) for k, t in THRESH.items()}
    res["C4"] = all(c["r_ci"] is not None and c["r_ci"][0] > 0 for c in cmp_pooled.values())
    res["C5"] = all(all(c["r"] is not None and c["r"] > 0 for c in parts.values())
                    and parts["C1"]["r_ci"] is not None and parts["C1"]["r_ci"][0] > 0
                    for parts in cmp_parts.values())
    res["C6"] = bool(min_post_pred >= 0)
    res["C7"] = bool(leakage_ok)
    res["positive"] = all(v is True for v in res.values())
    return res


def evaluate(sel, out_dir, cfg, parts, train_families=None):
    import graph as GR
    leakage_ok = GR.assert_no_leakage()
    scaler = B.Scaler()
    scaler.mu, scaler.sd = np.array(sel["scaler"]["mu"]), np.array(sel["scaler"]["sd"])
    tr_raw = T.build("train", cfg, train_families)
    Xtr, ytr, _ = B.stack(tr_raw)
    data = {name: T.build(None, cfg, fams) for name, fams in parts.items()}
    preds, report = {}, {"scope": "hypothetical_fixture_only", "label_origin": "simulator",
                         "partitions": {}, "comparisons": {}}
    for name, raw in data.items():
        X, y, g = B.stack(raw)
        v = np.concatenate([[d.variant] * d.num_nodes for d in raw])
        sc = T.scaled(raw, scaler)
        sh = [M.shuffled_copy(d, 200_000 + i) for i, d in enumerate(sc)]
        P = {}
        for arm in ("A0z", "A0m", "A1", "A2", "A3"):
            m, std = T.fit_tabular(arm, sel["selected"][arm], 0, Xtr, ytr, scaler)
            P[arm] = [m.predict(scaler(X) if std else X)]
        for arm in T.NEURAL:
            hidden, lr = sel["selected"][arm]
            P[arm] = []
            for seed in cfg["seeds"]:
                model = (B.MLP(sel["n_in"], hidden) if arm == "A4" else
                         M.ActivitySAGE(sel["n_in"], hidden, edge_mode=T.SAGE_MODE[arm]))
                model.load_state_dict(torch.load(os.path.join(out_dir, f"{arm}_seed{seed}.pt"),
                                                 weights_only=True))
                P[arm].append(T.predict_nn(model, sh if arm == "A7" else sc))
        report["partitions"][name] = {
            arm: {"raw": [metrics(p, y, g, v) for p in ps],
                  "post": [metrics(np.clip(p, 0, None), y, g, v) for p in ps]} for arm, ps in P.items()}
        preds[name] = (P, y, g)
    strongest = sel["strongest_non_graph"]
    pairs = {"C1": strongest, "C2": "A6", "C3": "A7"}

    def seed_abs(P, arm, y):
        return np.mean([np.abs(np.clip(p, 0, None) - y) for p in P[arm]], axis=0)

    cmp = {}
    for name, (P, y, g) in preds.items():
        cmp[name] = {c: bootstrap(seed_abs(P, "A5", y), seed_abs(P, x, y), g) for c, x in pairs.items()}
    if len(preds) > 1:
        Py = {arm: [np.concatenate([preds[n][0][arm][i] for n in preds]) for i in range(len(preds[next(iter(preds))][0][arm]))]
              for arm in preds[next(iter(preds))][0]}
        y = np.concatenate([preds[n][1] for n in preds])
        g = np.concatenate([preds[n][2] for n in preds])
        cmp["pooled"] = {c: bootstrap(seed_abs(Py, "A5", y), seed_abs(Py, x, y), g) for c, x in pairs.items()}
    pooled = cmp.get("pooled", cmp[next(iter(cmp))])
    min_post = min(float(np.clip(p, 0, None).min()) for P, _y, _g in preds.values() for ps in P.values() for p in ps)
    report["comparisons"] = cmp
    report["strongest_non_graph"] = strongest
    report["criteria"] = criteria(pooled, {k: v for k, v in cmp.items() if k != "pooled"}, min_post, leakage_ok)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--smoke", action="store_true")
    g.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    if a.full:
        T.require_review()
        out_dir = os.path.join(T.OUT, "run")
        marker = os.path.join(out_dir, "TEST_OPENED")
        if os.path.exists(marker):
            raise SystemExit("REFUSED: test partitions were already evaluated once")
        with open(os.path.join(out_dir, "selection.json"), encoding="utf-8") as fh:
            sel = json.load(fh)
        if sel.get("budget_exceeded"):
            raise SystemExit("REFUSED: training budget exceeded; errata required")
        open(marker, "w").close()
        parts = {"test_A": G.SPLITS["test_A"], "test_B": G.SPLITS["test_B"]}
        rep = evaluate(sel, out_dir, T.FULL, parts)
    else:
        out_dir = os.path.join(T.OUT, "smoke")
        with open(os.path.join(out_dir, "selection.json"), encoding="utf-8") as fh:
            sel = json.load(fh)
        fams = ("F1_frame_low", "F3_repetitive_low")
        rep = evaluate(sel, out_dir, T.SMOKE, {"smoke_eval": fams}, train_families=fams)
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as fh:
        json.dump(rep, fh, indent=1, default=str)
    return rep


if __name__ == "__main__":
    print(json.dumps(main()["criteria"], indent=1))
