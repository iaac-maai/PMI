"""Receipt-gated development-only MLP comparison. Never reads the sealed test file."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "data" / "processed" / "mendeley_train.csv"
SPLITS = ROOT / "data" / "processed" / "duration_validation_repeated" / "fold_manifest.json"
VARIANTS = ("original", "batch_norm", "layer_norm", "dropout", "weight_decay")
SEEDS = (42, 43, 44)
FEATURES = ("AreaSite", "BuiltArea", "TowerNum", "TowerHgt", "TowerFlr", "BasementNum", "AreaBase", "UnitNum", "AreaUnit")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def required_binding():
    return {"protocol": "pmi.mlp-development/1", "runner_sha256": digest(Path(__file__)),
            "architecture_sha256": digest(HERE.parent / "experimental_models.py"),
            "development_sha256": digest(SOURCE), "splits_sha256": digest(SPLITS),
            "policy_sha256": digest(HERE / "MLP_AUTHORIZATION_REQUEST.md"),
            "permitted_scope": "development_only", "heldout_allowed": False}


def run(receipt, receipt_hash):
    # The lead supplies the receipt and exact digest after independent review. This
    # separate runner has no access to, or authority over, scientific C02 or O6.
    if not receipt.is_file() or digest(receipt) != receipt_hash:
        raise SystemExit("Required lead authorization receipt missing or hash mismatch")
    approved = json.loads(receipt.read_bytes())
    if approved.get("binding") != required_binding() or approved.get("decision") != "approved":
        raise SystemExit("Approval does not bind this exact development-only experiment")
    if not approved.get("lead_approval_ref") or not approved.get("independent_review_ref"):
        raise SystemExit("Missing lead authorization or independent review reference")
    out = HERE / "approved_runs" / "mlp-development-1"
    out.mkdir(parents=True, exist_ok=False)
    (out / "receipt.json").write_bytes(receipt.read_bytes())
    clock = time.monotonic() + 5400
    sys.path.insert(0, str(HERE.parent))
    import numpy as np
    import torch
    from torch import nn
    from experimental_models import (EarlyStopping, assert_disjoint_families, batch_sizes, mlp, optimizer_and_schedule,
                                     ridge_baseline, seed_experiment)
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        table = {int(r["Sl.no"]): r for r in csv.DictReader(stream)}
    splits = json.loads(SPLITS.read_bytes())

    def values(ids):
        x = [[float(table[j][f]) if table[j][f] else np.nan for f in FEATURES] for j in ids]
        y = [float(table[j]["ProjDura"]) for j in ids]
        return np.asarray(x), np.asarray(y)

    def measure(fold, model_name, truth, estimate, **metadata):
        errors = truth - estimate
        if not np.isfinite(errors).all():
            raise ArithmeticError("nonfinite predictions")
        families = {}
        for row_id, error in zip(fold["test_row_ids"], errors, strict=True):
            family = sha256(table[row_id]["ProjName"].encode()).hexdigest()
            counts = families.setdefault(family, {"rows": 0, "absolute_error_sum": 0., "square_error_sum": 0.})
            counts["rows"] += 1
            counts["absolute_error_sum"] += float(abs(error))
            counts["square_error_sum"] += float(error**2)
        return {"repeat": fold["repeat"], "fold": fold["fold"], "model": model_name, **metadata,
                "mae": float(abs(errors).mean()), "rmse": float(np.sqrt((errors**2).mean())),
                "absolute_error_sum": float(abs(errors).sum()), "rows": len(errors), "per_family": families}

    for fold in splits:
        ids = [fold[key] for key in ("fit_row_ids", "validation_row_ids", "test_row_ids")]
        assert set().union(*map(set, ids)) == table.keys()
        assert_disjoint_families(*([table[i]["ProjName"] for i in partition] for partition in ids))
        (fit_x, fit_y), (validation_x, validation_y), (eval_x, eval_y) = map(values, ids)
        fill = np.nanmedian(fit_x, axis=0)
        if not np.isfinite(fill).all():
            raise ValueError("each feature needs fitting data")
        fit_x, validation_x, eval_x = [np.where(np.isnan(x), fill, x) for x in (fit_x, validation_x, eval_x)]
        mean = fit_x.mean(axis=0)
        std = fit_x.std(axis=0)
        std[std == 0] = 1
        y_mean, y_std = fit_y.mean(), fit_y.std() or 1
        x, v, e = map(lambda z: torch.as_tensor((z-mean)/std, dtype=torch.float32), (fit_x, validation_x, eval_x))
        t, vt = map(lambda z: torch.as_tensor((z-y_mean)/y_std, dtype=torch.float32), (fit_y, validation_y))
        rows = [measure(fold, "fit_mean", eval_y, np.full_like(eval_y, y_mean)),
                measure(fold, "ridge_alpha_1", eval_y, ridge_baseline(fit_x, fit_y)(eval_x))]
        for variant in VARIANTS:
            for size in batch_sizes(len(x)):
                for seed in SEEDS:
                    seed_experiment(seed)
                    net = mlp(variant)
                    optimizer, scheduler = optimizer_and_schedule(net, variant)
                    stop = EarlyStopping(patience=20)
                    best = None
                    for epoch in range(200):
                        if time.monotonic() >= clock:
                            raise SystemExit("Development budget exceeded; output incomplete")
                        net.train()
                        batches = list(torch.randperm(len(x)).split(size))
                        if len(batches) > 1 and len(batches[-1]) == 1:
                            # Same no-drop batching rule for every arm.
                            singleton = batches.pop()
                            batches[-1] = torch.cat((batches[-1], singleton))
                        for positions in batches:
                            optimizer.zero_grad(set_to_none=True)
                            loss = nn.functional.mse_loss(net(x[positions]).squeeze(-1), t[positions])
                            loss.backward()
                            optimizer.step()
                        net.eval()
                        with torch.inference_mode():
                            metric = nn.functional.mse_loss(net(v).squeeze(-1), vt).item()
                        scheduler.step(metric)
                        previous = stop.best
                        stopped = stop.observe_validation(metric)
                        if stop.best < previous:
                            best = {k: v.clone() for k, v in net.state_dict().items()}
                        if stopped:
                            break
                    net.load_state_dict(best)
                    with torch.inference_mode():
                        pred = net(e).squeeze(-1).numpy().astype(float) * y_std + y_mean
                    rows.append(measure(fold, variant, eval_y, pred, batch=size, seed=seed, epochs=epoch+1))
        name = f"repeat-{fold['repeat']}-fold-{fold['fold']}.json"
        (out / name).write_text(json.dumps(rows, indent=2), encoding="utf-8")
    (out / "DEVELOPMENT_COMPLETE.json").write_text(json.dumps(required_binding(), indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--binding", action="store_true")
    actions.add_argument("--approval-receipt", type=Path)
    parser.add_argument("--receipt-sha256")
    args = parser.parse_args()
    if args.binding:
        print(json.dumps(required_binding(), indent=2))
    else:
        run(args.approval_receipt, args.receipt_sha256)


if __name__ == "__main__":
    main()
