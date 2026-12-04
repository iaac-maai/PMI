"""Verify archived group assignments and exercise MLP arms with synthetic data only."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys

import numpy as np
import torch


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from experimental_models import (assert_disjoint_families, batch_sizes, mlp, optimizer_and_schedule,
                                 ridge_baseline, seed_experiment)
from run_mlp_development import SOURCE, SPLITS, VARIANTS


def audit_splits():
    with SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        identifiers = {int(row["Sl.no"]): row["ProjName"] for row in csv.DictReader(stream)}
    split_policy = json.loads(SPLITS.read_bytes())
    evaluation_coverage = Counter()
    sizes = Counter()
    for row in split_policy:
        ids = [row[key] for key in ("fit_row_ids", "validation_row_ids", "test_row_ids")]
        assert len(set().union(*map(set, ids))) == len(identifiers) == sum(map(len, ids))
        assert_disjoint_families(*([identifiers[i] for i in partition] for partition in ids))
        for i in ids[2]:
            evaluation_coverage[row["repeat"], i] += 1
        sizes[len(ids[0])] += 1
    assert len(evaluation_coverage) == 3 * len(identifiers) and set(evaluation_coverage.values()) == {1}
    return {"rows": len(identifiers), "project_ids": len(set(identifiers.values())), "folds": len(split_policy),
            "fit_size_histogram": dict(sorted(sizes.items())),
            "reused_batches_by_fit_size": {n: batch_sizes(n) for n in sorted(sizes)}}


def smoke():
    torch.set_num_threads(4)
    seed_experiment(14)
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    x = torch.randn(80, 9)
    y = torch.rand(80) * 0.1 + x[:, :3].sum(dim=1)
    fit, val = x[:64].to(dev), x[64:].to(dev)
    target, stop = y[:64].to(dev), y[64:].to(dev)
    scores = []
    for variant in VARIANTS:
        for size in (8, 16, 32, 64):
            seed_experiment(170)
            network = mlp(variant).to(dev)
            opt, scheduler = optimizer_and_schedule(network, variant)
            for _ in range(3):
                network.train()
                for indices in torch.randperm(64).split(size):
                    opt.zero_grad(set_to_none=True)
                    loss = (network(fit[indices]).flatten() - target[indices]).square().mean()
                    assert loss.isfinite()
                    loss.backward()
                    opt.step()
                network.eval()
                with torch.inference_mode():
                    mse = (network(val).flatten() - stop).square().mean().item()
                assert np.isfinite(mse)
                scheduler.step(mse)
            scores.append({"variant": variant, "batch": size, "synthetic_mse": mse})
    ridge = ridge_baseline(x[:64].numpy(), y[:64].numpy())(x[64:].numpy())
    return {"device": str(dev), "arms": scores,
            "fit_mean_synthetic_mse": float(((y[:64].mean() - y[64:])**2).mean()),
            "ridge_synthetic_mse": float(np.mean((ridge - y[64:].numpy())**2))}


if __name__ == "__main__":
    audit = {"archived_development_split_metadata": audit_splits(), "generated_data_only": smoke()}
    (HERE / "mlp_protocol_smoke.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
    print(json.dumps(audit["archived_development_split_metadata"], indent=2))
    print(len(audit["generated_data_only"]["arms"]), "synthetic variant/batch combinations")
