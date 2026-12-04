"""AI track Phase A, corrective candidate C01: training stages (PROTOCOL.md section 9; ERRATA_C01).

Stages (P2): ``stage_select`` (1 training + 2 validation/model selection on train/val only) and
``stage_final_fit`` (3 final fitting of every arm, seed and target under the preregistered policy).
Freezing (4) and held-out evaluation (5) live in ``pipeline.py`` and ``evaluate.py``.
This module never generates held-out families (tested). Outputs go to a fresh run directory
under outputs/ai_track_c02/runs/<run_id>/ only. ``build``, ``scaled``, ``predict_nn`` and ``fit_nn``
are unchanged from the original candidate.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import json
import os
import pickle
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(REPO, "outputs", "ai_track_c02")
APPROVALS = os.path.join(HERE, "approvals")
REVIEW_ATTESTATION = "REVIEW_ATTESTATION.json"
COORDINATOR_AUTHORIZATION = "COORDINATOR_AUTHORIZATION.json"

import baselines as B  # noqa: E402
import generator as G  # noqa: E402
import graph as GR  # noqa: E402
import models as M  # noqa: E402
import provenance as P  # noqa: E402
import stage_authority as A  # noqa: E402
import simulator as S  # noqa: E402

NEURAL = ("A4", "A5", "A6", "A7", "A8")
TABULAR = ("A0z", "A0m", "A1", "A2", "A3")
DETERMINISTIC = ("A0z", "A0m", "A1", "A2")  # fitted once; reported as seed-invariant
Y2_ARMS = ("A0z", "A3", "A4", "A5", "A6", "A7")  # PROTOCOL section 9, ER01
TARGETS = {"y": "resource_wait_wm (direct resource waiting, primary)",
           "y2": "displacement_wm (total resource-induced start displacement, secondary)"}
DIAGNOSTICS = ("propagated_wm", "hold_extension_cal", "nonworking_in_wait_cal")  # never targets
SAGE_MODE = {"A5": "full", "A6": "none", "A7": "full", "A8": "prec_only"}
GRID = {"neural": [(h, lr) for h in (32, 64) for lr in (1e-3, 3e-3)],
        "A2": [0.1, 1.0, 10.0, 100.0], "A3": [(d, lr) for d in (4, 8) for lr in (0.05, 0.1)]}
_SPLIT_FAMS = {"train": list(G.SPLITS["train"]), "val": list(G.SPLITS["val"])}
FULL = dict(n_base=G.N_BASE_PER_FAMILY, seed=G.MASTER_SEED, epochs=100, patience=15, seeds=[0, 1, 2],
            budget_s=45 * 60, mem_bytes=4 * 1024 ** 3, boot_n=2000, boot_seed=20261130,
            families=_SPLIT_FAMS, heldout={"test_A": list(G.SPLITS["test_A"]), "test_B": list(G.SPLITS["test_B"])})
SMOKE = dict(n_base=1, seed=G.SMOKE_SEED, epochs=3, patience=2, seeds=[0], budget_s=600,
             mem_bytes=4 * 1024 ** 3, boot_n=2000, boot_seed=20261130,
             families={"train": ["F1_frame_low"], "val": ["F3_repetitive_low"]},
             heldout={"smoke_eval_A": ["F5_layered_sparse"], "smoke_eval_B": ["F7_chains_low"]})
SCALE = 480.0


def protocol_ok() -> bool:
    """SHA-256 of PROTOCOL.md (CRLF normalised to LF) equals the frozen value."""
    with open(os.path.join(HERE, "PROTOCOL.md"), "rb") as fh:
        digest = hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()
    with open(os.path.join(HERE, "PROTOCOL.sha256"), encoding="ascii") as fh:
        return fh.read().split()[0] == digest


def check_config(cfg: dict, mode: str) -> None:
    """Official runs use FULL verbatim; smoke runs never use the official seed or held-out families."""
    fams = cfg["families"]["train"] + cfg["families"]["val"]
    held = [f for v in cfg["heldout"].values() for f in v]
    if set(fams) & set(held):
        raise ValueError("held-out families overlap train/val")
    if mode == "official":
        if P.sha256_obj(cfg) != P.sha256_obj(FULL):
            raise ValueError("official runs must use the preregistered FULL configuration")
    else:
        official_heldout = set(G.SPLITS["test_A"]) | set(G.SPLITS["test_B"])
        if cfg["seed"] == G.MASTER_SEED or set(fams + held) & official_heldout:
            raise ValueError("smoke configuration touches the official seed or held-out families")


def require_review(run_id=None):
    """Return exact digests of the external evidence for the frozen candidate and authorized run."""
    import leakage as L

    live = {"implementation_fp": P.implementation_fp(), "protocol_fp": P.protocol_fp(), "errata_fp": P.errata_fp()}
    if not protocol_ok() or live["protocol_fp"] != P.ORIGINAL_PROTOCOL_FP:
        raise SystemExit("REFUSED: protocol fingerprint differs from the frozen original")
    documents = {}
    files = (REVIEW_ATTESTATION, COORDINATOR_AUTHORIZATION, L.C7_ATTESTATION_NAME)
    for name in files:
        base = Path(APPROVALS).absolute()
        path = base / name
        if not path.is_file() or path.resolve() != path:
            raise SystemExit(f"REFUSED: official run requires external {name}")
        raw = path.read_bytes()
        doc = json.loads(raw)
        if not isinstance(doc, dict) or any(doc.get(k) != v for k, v in live.items()):
            raise SystemExit(f"REFUSED: {name} differs from the live candidate")
        if name == L.C7_ATTESTATION_NAME:
            status, reasons = L.verify_attestation_obj(doc, live)
            if status != "VERIFIED":
                raise SystemExit(f"REFUSED: invalid C7 attestation ({reasons})")
        elif doc.get("decision") != "approved_for_single_full_run":
            raise SystemExit(f"REFUSED: {name} did not approve the single full run")
        elif name == COORDINATOR_AUTHORIZATION:
            if not run_id or doc.get("run_id") != run_id or not doc.get("coordinator"):
                raise SystemExit("REFUSED: coordinator decision does not bind this official run")
        elif not doc.get("reviewer") or doc.get("reviewer_role") != "independent_methodological_reviewer":
            raise SystemExit("REFUSED: reviewer decision lacks an independent reviewer")
        documents[name] = hashlib.sha256(raw).hexdigest()
    return documents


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
    if cfg["seed"] == G.MASTER_SEED:
        A.require_official_fit(cfg)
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
    """A2 on standardized X; A0z/A0m/A1/A3 on raw X (ERRATA_C01 ER-C01-07, unchanged from original)."""
    if arm == "A0z":
        return B.ZeroBaseline().fit(Xtr, ytr), False
    if arm == "A0m":
        return B.MeanBaseline().fit(Xtr, ytr), False
    if arm == "A1":
        return B.LoadHeuristic().fit(Xtr, ytr), False
    if arm == "A2":
        return B.ridge(hp).fit(scaler(Xtr), ytr), True
    return B.tree(hp[0], hp[1], seed).fit(Xtr, ytr), False


# ----------------------------------------------------------------------------- plans
def final_fit_plan(cfg) -> list:
    """Every (target, arm, seed) fitted in stage 3. Deterministic arms are fitted once (seed None)."""
    plan = []
    for target, arms in (("y", TABULAR + NEURAL), ("y2", Y2_ARMS)):
        for arm in arms:
            if arm in DETERMINISTIC:
                plan.append((target, arm, None))
            else:
                plan.extend((target, arm, s) for s in cfg["seeds"])
    return plan


def artifact_name(target, arm, seed) -> str:
    kind = "nn" if arm in NEURAL else "tabular"
    ext = "pt" if kind == "nn" else "pkl"
    return f"{kind}/{target}_{arm}_{'det' if seed is None else f'seed{seed}'}.{ext}"


def data_fingerprint(datas, targets=("y", "y2")) -> str:
    h = hashlib.sha256()
    for d in datas:
        h.update(d.project_id.encode())
        h.update(d.x.numpy().tobytes())
        h.update(d.edge_index.numpy().tobytes())
        h.update(d.edge_index_comp.numpy().tobytes())
        for t in targets:
            h.update(getattr(d, t).numpy().tobytes())
    return h.hexdigest()


def _trainval(cfg):
    tr_raw = build(None, cfg, cfg["families"]["train"])
    va_raw = build(None, cfg, cfg["families"]["val"])
    return tr_raw, va_raw


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    P.write_json_new(path, obj)


# ----------------------------------------------------------------------------- stage 1+2
def stage_select(run_dir, cfg):
    """Fit scaler on training nodes; grid-search every tunable arm on validation MAE (target y only)."""
    A.require_stage(run_dir, "select", cfg=cfg)
    GR.assert_no_leakage()
    tr_raw, va_raw = _trainval(cfg)
    Xtr, ytr, _ = B.stack(tr_raw)
    Xva, yva, _ = B.stack(va_raw)
    scaler = B.Scaler().fit(Xtr)
    np.savez(os.path.join(run_dir, "scaler.npz"), mu=scaler.mu, sd=scaler.sd)
    tr, va = scaled(tr_raw, scaler), scaled(va_raw, scaler)
    shuf = {"tr": [M.shuffled_copy(d, i) for i, d in enumerate(tr)],
            "va": [M.shuffled_copy(d, 100_000 + i) for i, d in enumerate(va)]}
    sel = {"protocol": P.PROTOCOL_ID, "scope": "hypothetical_fixture_only", "target": "y",
           "selection_partition": "val", "val_families": cfg["families"]["val"],
           "train_families": cfg["families"]["train"], "PYTHONHASHSEED": os.environ.get("PYTHONHASHSEED"),
           "train_data_fp": data_fingerprint(tr_raw), "val_data_fp": data_fingerprint(va_raw),
           "n_train_nodes": int(len(ytr)), "n_val_nodes": int(len(yva)), "n_in": int(Xtr.shape[1]),
           "tuning": {}, "selected": {}, "grid_val_mae": {}}

    def mae(p):
        return float(np.mean(np.abs(np.clip(p, 0, None) - yva)))

    for arm in TABULAR:
        grid = GRID.get(arm, [None])
        scores = []
        for hp in grid:
            m, std = fit_tabular(arm, hp, 0, Xtr, ytr, scaler)
            scores.append(mae(m.predict(scaler(Xva) if std else Xva)))
        k = int(np.argmin(scores))
        sel["tuning"][arm] = [[str(h), s] for h, s in zip(grid, scores)]
        sel["selected"][arm], sel["grid_val_mae"][arm] = grid[k], scores[k]
    for arm in NEURAL:
        trd, vad = (shuf["tr"], shuf["va"]) if arm == "A7" else (tr, va)
        scores = [fit_nn(arm, h, lr, 0, trd, vad, cfg)[1] for h, lr in GRID["neural"]]
        k = int(np.argmin(scores))
        sel["tuning"][arm] = [[str(g), s] for g, s in zip(GRID["neural"], scores)]
        sel["selected"][arm], sel["grid_val_mae"][arm] = list(GRID["neural"][k]), scores[k]
    sel["selected"] = {k: (list(v) if isinstance(v, tuple) else v) for k, v in sel["selected"].items()}
    _write(os.path.join(run_dir, "selection.json"), sel)
    return {"selection.json": P.sha256_raw(os.path.join(run_dir, "selection.json")),
            "scaler.npz": P.sha256_raw(os.path.join(run_dir, "scaler.npz"))}


def selection_problems(sel) -> list:
    """Model selection is complete only if every arm and every grid point was scored."""
    probs = []
    for arm in TABULAR + NEURAL:
        grid = GRID["neural"] if arm in NEURAL else GRID.get(arm, [None])
        if arm not in sel.get("selected", {}) or len(sel.get("tuning", {}).get(arm, [])) != len(grid):
            probs.append(f"selection incomplete for {arm}")
        elif not all(np.isfinite(s) for _h, s in sel["tuning"][arm]):
            probs.append(f"non-finite validation score for {arm}")
    if sel.get("selection_partition") != "val" or sel.get("target") != "y":
        probs.append("selection not on validation / primary target")
    return probs


def load_scaler(run_dir, expected_sha=None):
    raw = (Path(run_dir) / "scaler.npz").read_bytes()
    if expected_sha is not None:
        A.must(hashlib.sha256(raw).hexdigest() == expected_sha, "Scaler differs from frozen bytes")
    s = B.Scaler()
    with np.load(io.BytesIO(raw)) as z:
        s.mu, s.sd = z["mu"], z["sd"]
    return s



# ----------------------------------------------------------------------------- stage 3
def stage_final_fit(run_dir, cfg):
    """Fit every planned (target, arm, seed) with the y-selected configuration; no re-tuning."""
    A.require_stage(run_dir, "final_fit", cfg=cfg)
    sel = P.read_json(os.path.join(run_dir, "selection.json"))
    probs = selection_problems(sel)
    if probs:
        raise RuntimeError(f"REFUSED: {probs}")
    tr_raw, va_raw = _trainval(cfg)
    if (data_fingerprint(tr_raw), data_fingerprint(va_raw)) != (sel["train_data_fp"], sel["val_data_fp"]):
        raise RuntimeError("REFUSED: train/val data differ from the selection stage")
    scaler = load_scaler(run_dir)
    Xtr = B.stack(tr_raw)[0]
    recomputed = B.Scaler().fit(Xtr)
    scaler_ok = bool(np.array_equal(recomputed.mu, scaler.mu) and np.array_equal(recomputed.sd, scaler.sd))
    if not scaler_ok:
        raise RuntimeError("REFUSED: stored scaler is not the training-node scaler")
    tr, va = scaled(tr_raw, scaler), scaled(va_raw, scaler)
    shuf = {"tr": [M.shuffled_copy(d, i) for i, d in enumerate(tr)],
            "va": [M.shuffled_copy(d, 100_000 + i) for i, d in enumerate(va)]}
    rec = {"protocol": P.PROTOCOL_ID, "scope": "hypothetical_fixture_only", "early_stopping_partition": "val",
           "selection_sha256": P.sha256_raw(os.path.join(run_dir, "selection.json")),
           "scaler_sha256": P.sha256_raw(os.path.join(run_dir, "scaler.npz")),
           "scaler_reproduced_from_train_nodes": scaler_ok, "train_data_fp": sel["train_data_fp"],
           "val_data_fp": sel["val_data_fp"], "n_in": sel["n_in"], "fits": []}
    for target in ("y", "y2"):
        Xtr_, ytr_, _ = B.stack(tr_raw, target)
        Xva_, yva_, _ = B.stack(va_raw, target)
        for tgt, arm, seed in [p for p in final_fit_plan(cfg) if p[0] == target]:
            hp = sel["selected"][arm]  # configuration selected on y, reused for y2 (ER01)
            name = artifact_name(tgt, arm, seed)
            path = os.path.join(run_dir, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if arm in NEURAL:
                trd, vad = (shuf["tr"], shuf["va"]) if arm == "A7" else (tr, va)
                model, best = fit_nn(arm, hp[0], hp[1], seed, trd, vad, cfg, target=tgt)
                torch.save(model.state_dict(), path)
            else:
                hp_t = tuple(hp) if isinstance(hp, list) else hp
                model, std = fit_tabular(arm, hp_t, 0 if seed is None else seed, Xtr_, ytr_, scaler)
                best = float(np.mean(np.abs(np.clip(model.predict(scaler(Xva_) if std else Xva_), 0, None) - yva_)))
                with open(path, "xb") as fh:
                    pickle.dump({"model": model, "standardized_input": std}, fh)
            rec["fits"].append({"target": tgt, "arm": arm, "seed": seed, "hp": hp, "artifact": name,
                                "sha256": P.sha256_raw(path), "val_mae": best})
    val = {}
    for f in rec["fits"]:
        if f["target"] == "y":
            val.setdefault(f["arm"], []).append(f["val_mae"])
    rec["val_mae_y"] = {a: float(np.mean(v)) for a, v in val.items()}
    rec["strongest_non_graph"] = B.strongest_non_graph(rec["val_mae_y"])
    _write(os.path.join(run_dir, "final_fit.json"), rec)
    return {"final_fit.json": P.sha256_raw(os.path.join(run_dir, "final_fit.json"))}


def main(argv=None):
    ap = argparse.ArgumentParser(description="C01 training stages are run through pipeline.py")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--smoke", action="store_true")
    g.add_argument("--full", action="store_true")
    a = ap.parse_args(argv)
    if a.full:
        require_review()
        raise SystemExit("Use: python pipeline.py run --mode official")
    raise SystemExit("Use: python pipeline.py run --mode smoke")


if __name__ == "__main__":
    main()
