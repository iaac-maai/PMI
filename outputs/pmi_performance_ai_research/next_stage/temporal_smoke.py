"""Functional comparison on generated chronological observations only."""
import json
from pathlib import Path
import sys

import numpy as np
import torch


OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from experimental_models import TemporalRegressor, clip_gradients, mlp, ridge_baseline, seed_experiment


def generated(count, seed):
    rng = np.random.default_rng(seed)
    sequences, masks, lengths, summaries, expected, persistence, trend = [], [], [], [], [], [], []
    for _ in range(count):
        length = int(rng.integers(2, 8))
        times = np.sort(rng.choice(np.arange(2, 70), length, replace=False))
        cutoff = times[-1]
        finish = int(rng.integers(78, 161))
        progress = np.clip(times / finish + rng.normal(0, .018, length), 0, .99)
        reported_remaining = np.maximum(0, finish - times + rng.normal(0, 9, length))
        observed = np.ones((8, 3), dtype=bool)
        observed[length:] = False
        observed[:length-1, 2] = rng.random(length-1) > .3
        seq = np.zeros((8, 3), dtype=np.float32)
        seq[:length] = np.column_stack((times/100, progress, reported_remaining/100))
        slope, intercept = np.polyfit(times, progress, 1)
        estimate = max(0, (1-intercept)/slope-cutoff) if slope > 1e-4 else reported_remaining[-1]
        trend.append(min(200, estimate))
        persistence.append(reported_remaining[-1])
        summaries.append([cutoff/100, progress[-1], reported_remaining[-1]/100, slope*100])
        expected.append(finish-cutoff)
        sequences.append(seq)
        masks.append(observed)
        lengths.append(length)
    return (np.asarray(sequences), np.asarray(masks), np.asarray(lengths, dtype=np.int64), np.asarray(summaries, dtype=np.float32),
            np.asarray(expected, dtype=np.float32), np.asarray(persistence), np.asarray(trend))


def main():
    seed_experiment(14)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    training = generated(48, 41)
    evaluation = generated(16, 42)
    truth = evaluation[4]
    output = {"persistence": evaluation[5], "trend": evaluation[6],
              "ridge": ridge_baseline(training[3], training[4])(evaluation[3])}
    for name in ("mlp", "gru", "lstm", "lstm_layer_norm"):
        tabular = name == "mlp"
        model = mlp(features=4) if tabular else TemporalRegressor(3, hidden=16, cell="gru" if name == "gru" else "lstm",
                                                                 layer_norm=name == "lstm_layer_norm")
        model.to(device)
        opt = torch.optim.AdamW(model.parameters(), lr=.015)
        def score(data):
            seq, masks, sizes, summary, *_ = data
            if tabular:
                return model(torch.from_numpy(summary).to(device)).flatten()
            return model(torch.from_numpy(seq).to(device), torch.from_numpy(sizes), torch.from_numpy(masks).to(device)).flatten()
        target = torch.from_numpy(training[4] / 100).to(device)
        for _ in range(24):
            opt.zero_grad(set_to_none=True)
            loss = (score(training) - target).square().mean()
            assert loss.isfinite()
            loss.backward()
            clip_gradients(model)
            opt.step()
        model.eval()
        with torch.inference_mode():
            output[name] = score(evaluation).cpu().numpy() * 100
    data = {"scope": "generated chronological synthetic smoke only", "device": str(device),
            "fit_sequences": 48, "evaluation_sequences": 16, "optimizer_steps": 24,
            "mae_synthetic_days": {name: float(np.abs(values - truth).mean()) for name, values in output.items()}}
    assert all(np.isfinite(v) for v in data["mae_synthetic_days"].values())
    (OUT / "temporal_smoke.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(json.dumps(data, indent=2))


if __name__ == "__main__":
    main()
