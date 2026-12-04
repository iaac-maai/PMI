"""AI track Phase A, corrective candidate C01: held-out evaluation (PROTOCOL sections 10-11; ERRATA_C01).

Stage 5 only. The evaluator loads frozen, hash-verified artefacts (scaler, tabular baselines, NN
checkpoints) and NEVER fits a model, a scaler or any preprocessing (tested by patching every fit
entry point to raise). Held-out labels are generated only after the frozen manifest has been
verified and the single-use TEST_OPENED marker has been created (exclusive create).

Metrics (P3): per-project metrics use individual project IDs; the paired bootstrap resamples
base-project groups (all three variants of a base project move together). Confidence intervals
describe resampling of held-out SYNTHETIC base projects of the evaluated families only; they say
nothing about real projects.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import os
import pickle
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import baselines as B  # noqa: E402
import generator as G  # noqa: E402
import models as M  # noqa: E402
import provenance as P  # noqa: E402
import train as T  # noqa: E402
import stage_authority as A  # noqa: E402

BOOT_N, BOOT_SEED = 2000, 20261130
THRESH = {"C1": 0.10, "C2": 0.05, "C3": 0.05}  # preregistered; never changed
CI_SCOPE = ("95% percentile intervals from a paired bootstrap over held-out synthetic base-project "
            "groups (variants resampled together) of the evaluated families only; not a statement "
            "about real projects, PMI schedules or other dispatch policies")
SCALAR = ("MAE", "RMSE", "MedAE", "R2", "P90AE", "MAE_zero", "MAE_pos", "neg_frac",
          "macro_project_MAE", "aggregate_error")


def _by(a, keys):
    return {str(k): float(a[keys == k].mean()) for k in np.unique(keys)}


def metrics(pred, y, project_ids, variants=None, contention=None, families=None):
    """Node and project metrics. ``project_ids`` are INDIVIDUAL project IDs (not group IDs)."""
    pred, y, project_ids = np.asarray(pred, float), np.asarray(y, float), np.asarray(project_ids)
    e = pred - y
    a = np.abs(e)
    ss = float(np.sum((y - y.mean()) ** 2))
    out = {"MAE": float(a.mean()), "RMSE": float(np.sqrt(np.mean(e ** 2))),
           "MedAE": float(np.median(a)), "R2": float(1 - np.sum(e ** 2) / ss) if ss > 0 else None,
           "P90AE": float(np.percentile(a, 90)),
           "MAE_zero": float(a[y == 0].mean()) if (y == 0).any() else None,
           "MAE_pos": float(a[y > 0].mean()) if (y > 0).any() else None,
           "neg_frac": float(np.mean(pred < 0))}
    up = np.unique(project_ids)
    out["macro_project_MAE"] = float(np.mean([a[project_ids == p].mean() for p in up]))
    out["aggregate_error"] = float(np.mean([abs(e[project_ids == p].sum()) for p in up]))
    out["n_projects"], out["n_nodes"] = int(len(up)), int(len(y))
    if variants is not None:
        out["by_variant"] = _by(a, np.asarray(variants))
    if contention is not None:
        out["by_contention"] = _by(a, np.asarray(contention))
    if families is not None:
        out["by_family"] = _by(a, np.asarray(families))
    return out


def group_weights(rng, n_groups):
    """Bootstrap multiplicities of whole groups (one draw)."""
    return np.bincount(rng.integers(0, n_groups, n_groups), minlength=n_groups)


def bootstrap(abs_a, abs_b, groups, n=BOOT_N, seed=BOOT_SEED):
    """Paired group bootstrap of r = 1 - MAE_a / MAE_b and d = MAE_b - MAE_a.
    ``groups`` are BASE-PROJECT group IDs so that related variants are resampled together."""
    ug, inv = np.unique(groups, return_inverse=True)
    sa = np.bincount(inv, abs_a)
    sb = np.bincount(inv, abs_b)
    cnt = np.bincount(inv)
    rng = np.random.default_rng(seed)
    rs, ds = [], []
    for _ in range(n):
        w = group_weights(rng, len(ug))
        ma, mb = (w * sa).sum() / (w * cnt).sum(), (w * sb).sum() / (w * cnt).sum()
        ds.append(mb - ma)
        rs.append(1 - ma / mb if mb > 0 else np.nan)
    ma, mb = abs_a.mean(), abs_b.mean()
    r = float(1 - ma / mb) if mb > 0 else None
    return {"r": r, "d": float(mb - ma), "n_groups": int(len(ug)),
            "r_ci": [float(np.nanpercentile(rs, 2.5)), float(np.nanpercentile(rs, 97.5))] if r is not None else None,
            "d_ci": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))]}


def criteria(cmp_pooled, cmp_parts, min_post_pred, c7_status):
    """C1-C7. ``c7_status`` is "VERIFIED", "UNVERIFIED" or "INVALID"; only VERIFIED counts as True."""
    def ok_r(c, t):
        return None if c["r"] is None else c["r"] >= t
    res = {k: ok_r(cmp_pooled[k], t) for k, t in THRESH.items()}
    res["C4"] = all(c["r_ci"] is not None and c["r_ci"][0] > 0 for c in cmp_pooled.values())
    res["C5"] = all(all(c["r"] is not None and c["r"] > 0 for c in parts.values())
                    and parts["C1"]["r_ci"] is not None and parts["C1"]["r_ci"][0] > 0
                    for parts in cmp_parts.values())
    res["C6"] = bool(min_post_pred >= 0)
    if c7_status is True or c7_status is False:  # legacy boolean callers
        c7_status = "VERIFIED" if c7_status else "INVALID"
    res["C7"] = True if c7_status == "VERIFIED" else c7_status
    res["positive"] = all(res[k] is True for k in ("C1", "C2", "C3", "C4", "C5", "C6", "C7"))
    return res


def seed_summary(per_seed):
    out = {}
    for k in SCALAR:
        vals = [m[k] for m in per_seed if m.get(k) is not None]
        out[k] = {"mean": float(np.mean(vals)) if vals else None,
                  "sd": float(np.std(vals, ddof=1)) if len(vals) > 1 else None, "n_seeds": len(vals)}
    return out


def seed_abs(preds, y):
    """Per-node absolute error of post-processed predictions, averaged over seeds (protocol 10)."""
    return np.mean([np.abs(np.clip(p, 0, None) - y) for p in preds], axis=0)


def report_target(parts, arms, comparisons, boot_n, boot_seed):
    """parts: {name: {"P": {arm: [pred per seed]}, "y", "pid", "gid", "var", "con", "fam"}}."""
    if len(parts) > 1:
        names = list(parts)
        pooled = {k: np.concatenate([parts[n][k] for n in names]) for k in ("y", "pid", "gid", "var", "con", "fam")}
        pooled["P"] = {a: [np.concatenate([parts[n]["P"][a][i] for n in names])
                           for i in range(len(parts[names[0]]["P"][a]))] for a in arms}
        parts = dict(parts, pooled=pooled)
    out = {"partitions": {}, "comparisons": {}}
    for name, d in parts.items():
        out["partitions"][name] = {}
        for arm in arms:
            raw = [metrics(p, d["y"], d["pid"], d["var"], d["con"], d["fam"]) for p in d["P"][arm]]
            post = [metrics(np.clip(p, 0, None), d["y"], d["pid"], d["var"], d["con"], d["fam"]) for p in d["P"][arm]]
            out["partitions"][name][arm] = {"raw_per_seed": raw, "post_per_seed": post,
                                            "post_across_seeds": seed_summary(post),
                                            "raw_across_seeds": seed_summary(raw)}
        ref = seed_abs(d["P"]["A5"], d["y"])
        out["comparisons"][name] = {c: dict(bootstrap(ref, seed_abs(d["P"][x], d["y"]), d["gid"], boot_n, boot_seed),
                                            reference=x, test_arm="A5") for c, x in comparisons.items()}
        pos = d["y"] > 0
        if pos.any() and not pos.all():
            out["comparisons"][name + "_positive_wait"] = {
                c: dict(bootstrap(ref[pos], seed_abs(d["P"][x], d["y"])[pos], d["gid"][pos], boot_n, boot_seed),
                        reference=x, test_arm="A5", diagnostic=True) for c, x in comparisons.items()}
    return out


# ----------------------------------------------------------------------------- stage 5
def _load_arm(run_dir, fit, n_in):
    A.require_heldout(run_dir)
    payload = (Path(run_dir) / fit["artifact"]).read_bytes()
    A.must(hashlib.sha256(payload).hexdigest() == fit["sha256"], "Checkpoint differs from frozen bytes")
    if fit["arm"] in T.NEURAL:
        hidden = fit["hp"][0]
        model = (B.MLP(n_in, hidden) if fit["arm"] == "A4" else
                 M.ActivitySAGE(n_in, hidden, edge_mode=T.SAGE_MODE[fit["arm"]]))
        model.load_state_dict(torch.load(io.BytesIO(payload), weights_only=True))
        return model
    return pickle.loads(payload)


def predict_frozen(run_dir, manifest, raw, ordinal0=200_000):
    """Predictions of every frozen fit on ``raw`` held-out data. No fitting of any kind."""
    A.require_heldout(run_dir)
    scaler = T.load_scaler(run_dir, manifest["artifacts"]["scaler.npz"])
    X = B.stack(raw)[0]
    sc = T.scaled(raw, scaler)
    sh = [M.shuffled_copy(d, ordinal0 + i) for i, d in enumerate(sc)]
    preds = {"y": {}, "y2": {}}
    for fit in manifest["fits"]:
        obj = _load_arm(run_dir, fit, manifest["n_in"])
        if fit["arm"] in T.NEURAL:
            p = T.predict_nn(obj, sh if fit["arm"] == "A7" else sc)
        else:
            p = np.asarray(obj["model"].predict(scaler(X) if obj["standardized_input"] else X), float)
        preds[fit["target"]].setdefault(fit["arm"], []).append(p)
    return preds


def evaluate_heldout(run_dir, manifest, cfg, c7_status):
    """Generate held-out partitions (after TEST_OPENED) and report y and y2."""
    A.require_heldout(run_dir, cfg)
    parts_y, parts_y2 = {}, {}
    min_post = np.inf
    for name, fams in cfg["heldout"].items():
        raw = T.build(None, cfg, fams)
        pr = predict_frozen(run_dir, manifest, raw)
        meta = {"pid": np.concatenate([[d.project_id] * d.num_nodes for d in raw]),
                "gid": np.concatenate([[d.group_id] * d.num_nodes for d in raw]),
                "var": np.concatenate([[d.variant] * d.num_nodes for d in raw]),
                "fam": np.concatenate([[d.family] * d.num_nodes for d in raw]),
                "con": np.concatenate([[G.FAMILIES[d.family]["contention"]] * d.num_nodes for d in raw])}
        for tgt, store in (("y", parts_y), ("y2", parts_y2)):
            y = B.stack(raw, tgt)[1]
            store[name] = dict(meta, y=y, P=pr[tgt])
        min_post = min(min_post, min(float(np.clip(p, 0, None).min()) for ps in pr["y"].values() for p in ps))
    strongest = manifest["strongest_non_graph"]
    rep_y = report_target(parts_y, list(T.TABULAR + T.NEURAL), {"C1": strongest, "C2": "A6", "C3": "A7"},
                          cfg["boot_n"], cfg["boot_seed"])
    rep_y2 = report_target(parts_y2, list(T.Y2_ARMS),
                           {f"A5_vs_{x}": x for x in T.Y2_ARMS if x != "A5"}, cfg["boot_n"], cfg["boot_seed"])
    cmp_parts = {k: v for k, v in rep_y["comparisons"].items()
                 if k in cfg["heldout"]}
    pooled = rep_y["comparisons"]["pooled"] if "pooled" in rep_y["comparisons"] else next(iter(cmp_parts.values()))
    crit = criteria(pooled, cmp_parts, min_post, c7_status)
    return {"scope": "hypothetical_fixture_only", "real_project_eligible": False, "label_origin": "simulator",
            "ci_scope": CI_SCOPE, "strongest_non_graph_y": strongest,
            "contention_note": "contention labels of the evaluated families are reported as generated; "
                               "official held-out families F6, F9, F10 are all labelled 'mixed'",
            "targets": {"y": dict(rep_y, definition=T.TARGETS["y"], success_criteria=True),
                        "y2": dict(rep_y2, definition=T.TARGETS["y2"], success_criteria=False,
                                   note="exploratory; configurations selected on y; no criteria")},
            "criteria": crit}


def main(argv=None):
    ap = argparse.ArgumentParser(description="C01 evaluation is stage 5 of pipeline.py")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--smoke", action="store_true")
    g.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    if a.full:
        T.require_review()
    raise SystemExit("REFUSED: evaluation runs only as stage 'evaluate' of pipeline.py on a frozen run")


if __name__ == "__main__":
    main()
