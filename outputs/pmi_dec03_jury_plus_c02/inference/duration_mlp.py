"""Inference-only runtime for the historical duration MLP (duration_v1, 9 -> 16 -> 8 -> 1). No training, no fine-tuning.

Trust model: every artifact is SHA-256 verified against inference/model_contract.json before use; weights load with
torch.load(weights_only=True); the preprocessing parameters were extracted once from the saved sklearn transformer and proven equal to it
(inference/build_contract.py), so no pickle is loaded at run time. The prediction is a genuine forward pass: model.eval(), torch.no_grad().
The architecture below is the original make_model() from training/train_model.py."""
from __future__ import annotations

import csv
import hashlib
import json
import math
import threading
import time
from pathlib import Path
from secrets import token_hex

import numpy as np
import torch
from torch import nn

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CONTRACT = HERE / "model_contract.json"
ARTIFACTS = ROOT / "model_artifacts"
RESEARCH_ONLY = ("Experimental research estimate of total project duration from nine historical tabular descriptors. Not a construction programme: "
                 "it is not used for activity durations, CPM or CP-SAT inputs, timed scheduling, cost or approval. D13 active; 88 engineering approvals pending.")


class Unavailable(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def make_model(inputs: int) -> nn.Sequential:  # identical to training/train_model.py
    return nn.Sequential(nn.Linear(inputs, 16), nn.ReLU(), nn.Linear(16, 8), nn.ReLU(), nn.Linear(8, 1))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class DurationModel:
    def __init__(self, artifacts: Path = ARTIFACTS, contract: Path = CONTRACT):
        self.artifacts, self.contract_path = Path(artifacts), Path(contract)
        self.lock, self.forward_passes = threading.Lock(), 0
        self.error = None
        self.model = None
        try:
            self._load()
        except Unavailable as exc:
            self.error = {"code": exc.code, "message": str(exc)}

    # ---- loading -------------------------------------------------------------------------------------------------------------
    def _load(self):
        if not self.contract_path.is_file():
            raise Unavailable("contract_unavailable", "The model contract file is missing.")
        c = json.loads(self.contract_path.read_text("utf-8"))
        self.c = c
        pre = c.get("preprocessing_params")
        if not pre:
            raise Unavailable("preprocessing_unavailable", "The contract carries no preprocessing parameters.")
        for name in ("preprocessing.joblib", "mendeley_train.csv", "mendeley_test.csv", "test_predictions.csv", "metrics.json"):
            p = self.artifacts / name
            if not p.is_file():
                code = "preprocessing_unavailable" if name == "preprocessing.joblib" else "artifact_unavailable"
                raise Unavailable(code, f"Required artifact is missing: {name}")
            if _sha(p) != c["artifact_sha256"][name]:
                code = "preprocessing_unavailable" if name == "preprocessing.joblib" else "artifact_unavailable"
                raise Unavailable(code, f"Artifact fingerprint mismatch: {name}")
        weights = self.artifacts / "model.pt"
        if not weights.is_file():
            raise Unavailable("model_unavailable", "The trained weights (model.pt) are missing.")
        if _sha(weights) != c["artifact_sha256"]["model.pt"]:
            raise Unavailable("model_unavailable", "The trained weights do not match their registered fingerprint.")
        try:
            ckpt = torch.load(weights, map_location="cpu", weights_only=True)
            if ckpt["features"] != c["features"] or list(ckpt["architecture"]) != c["architecture"]:
                raise ValueError("checkpoint features or architecture differ from the contract")
            model = make_model(len(c["features"]))
            model.load_state_dict(ckpt["state_dict"])
        except Exception as exc:  # noqa: BLE001 - any load problem makes the model unavailable, never a silent fallback
            raise Unavailable("model_unavailable", f"The trained weights could not be loaded: {type(exc).__name__}") from exc
        model.eval()
        for prm in model.parameters():
            prm.requires_grad_(False)
        self.model = model
        self.features = list(c["features"])
        self.imp = np.array(pre["imputer_statistics"], float)
        self.mean = np.array(pre["scaler_mean"], float)
        self.scale = np.array(pre["scaler_scale"], float)
        self.t_mean, self.t_scale = pre["target_mean"], pre["target_scale"]
        self.domain = {f: tuple(v) for f, v in c["training_domain"]["development_40"].items()}
        self.train_rows = self._csv("mendeley_train.csv")
        self.test_rows = self._csv("mendeley_test.csv")
        Z = self._scaled(np.array([[r[f] for f in self.features] for r in self.train_rows], float))
        d = np.sqrt(((Z[:, None, :] - Z[None, :, :]) ** 2).sum(-1))
        np.fill_diagonal(d, np.inf)
        self.nn_threshold = float(d.min(axis=1).max())  # largest leave-one-out nearest-neighbour distance among the 40 development rows
        self.Z_train = Z
        self.archived = {int(r["Sl.no"]): float(r["predicted_mlp"]) for r in self._csv("test_predictions.csv", numeric=False)}
        torch.set_num_threads(1)

    def _csv(self, name, numeric=True):
        with (self.artifacts / name).open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        if numeric:
            for r in rows:
                for k in self.c["features"] + ["ProjDura"]:
                    r[k] = float(r[k])
                r["Sl.no"] = int(r["Sl.no"])
        return rows

    @property
    def available(self):
        return self.model is not None

    def _scaled(self, X):
        return (np.where(np.isnan(X), self.imp, X) - self.mean) / self.scale

    # ---- validation ----------------------------------------------------------------------------------------------------------
    def validate(self, inputs):
        """Return (clean values, field errors, warnings, withheld reasons). Missing values are rejected (no imputation)."""
        errors, warnings, out_of_domain, clean = {}, [], [], {}
        if not isinstance(inputs, dict):
            return {}, {"inputs": "inputs must be an object with the nine feature names."}, [], []
        for extra in sorted(set(inputs) - set(self.features)):
            errors[extra] = "Unknown feature."
        for f in self.features:
            if f not in inputs or inputs[f] is None or inputs[f] == "":
                errors[f] = "Required. Missing values are not imputed (the training data had no missing cells)."
                continue
            v = inputs[f]
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                errors[f] = "Must be a finite number."
                continue
            if v < 0:
                errors[f] = "Must not be negative."
                continue
            if f in self.c["integer_features"] and float(v) != int(v):
                errors[f] = "Must be a whole number."
                continue
            clean[f] = float(v)
        if errors:
            return clean, errors, warnings, out_of_domain
        for f, v in clean.items():
            lo, hi = self.domain[f]
            if not lo <= v <= hi:
                out_of_domain.append({"feature": f, "value": v, "training_min": lo, "training_max": hi})
        if (clean["BasementNum"] == 0) != (clean["AreaBase"] == 0):
            warnings.append({"code": "basement_inconsistent", "message": "BasementNum and AreaBase are both zero or both positive in every training row; this combination was never seen."})
        if not out_of_domain:
            z = self._scaled(np.array([[clean[f] for f in self.features]], float))
            dist = float(np.sqrt(((self.Z_train - z) ** 2).sum(-1)).min())
            self._last_nn = dist
            if dist > self.nn_threshold:
                warnings.append({"code": "unusual_combination", "message": f"Every feature is inside its training range, but the combination is farther from any training project (scaled distance {dist:.2f}) than any training project is from its nearest neighbour (max {self.nn_threshold:.2f}). Treat the output with extra caution."})
        return clean, errors, warnings, out_of_domain

    # ---- inference -----------------------------------------------------------------------------------------------------------
    def forward(self, rows):
        """Genuine forward pass for an (n, 9) array of raw feature values. Returns predictions in the (unverified) target unit."""
        if not self.available:
            raise Unavailable(self.error["code"], self.error["message"])
        X = self._scaled(np.asarray(rows, float))
        with self.lock, torch.no_grad():
            self.model.eval()
            scaled = self.model(torch.tensor(X, dtype=torch.float32)).numpy()
            self.forward_passes += 1
        return scaled.astype(np.float64).ravel() * self.t_scale + self.t_mean

    def forward_trace(self, row):
        """Genuine forward pass for ONE row that also records every layer's pre- and post-activation values (float32, the
        arithmetic of the saved model). Used instead of forward() when a trace is requested, so the trace and the prediction
        come from the same single pass. The trained model is only read."""
        if not self.available:
            raise Unavailable(self.error["code"], self.error["message"])
        X = self._scaled(np.asarray([row], float))
        layers = []
        with self.lock, torch.no_grad():
            self.model.eval()
            h = torch.tensor(X, dtype=torch.float32)
            scaled_in = h[0].tolist()
            for m in self.model:
                if isinstance(m, nn.Linear):
                    h = m(h)
                    pre = h[0].tolist()
                    layers.append({"kind": "linear", "pre": pre})
                else:  # ReLU
                    h = m(h)
                    layers[-1]["post"] = h[0].tolist()
                    layers[-1]["activation"] = "ReLU"
            out = h[0, 0].item()
            self.forward_passes += 1
        layers[-1].setdefault("post", layers[-1]["pre"]); layers[-1].setdefault("activation", "linear")
        value = float(np.float64(out) * self.t_scale + self.t_mean)
        return value, {"scaled_input": scaled_in, "layers": layers, "scaled_output": out}

    def network(self):
        """The actual trained parameters (read from the loaded checkpoint) and the preprocessing needed to read a trace."""
        if not self.available:
            raise Unavailable(self.error["code"], self.error["message"])
        lin = [m for m in self.model if isinstance(m, nn.Linear)]
        return {"features": self.features, "architecture": self.c["architecture"],
                "layers": [{"weights": m.weight.tolist(), "bias": m.bias.tolist(), "in": m.in_features, "out": m.out_features,
                            "activation": "ReLU" if i < len(lin) - 1 else "linear"} for i, m in enumerate(lin)],
                "parameter_count": int(sum(p.numel() for p in self.model.parameters())),
                "preprocessing": {"imputer_statistics_unused_in_live_inference": self.imp.tolist(), "scaler_mean": self.mean.tolist(), "scaler_scale": self.scale.tolist(),
                                  "target_mean": self.t_mean, "target_scale": self.t_scale},
                "weights_sha256": self.c["artifact_sha256"]["model.pt"]}

    def identity(self):
        a = self.c["artifact_sha256"]
        return {"model_id": self.c["model_id"], "model_class": self.c["model_class"], "architecture": self.c["architecture"], "weights_sha256": a["model.pt"],
                "preprocessing_artifact_sha256": a["preprocessing.joblib"], "contract_sha256": _sha(self.contract_path), "training_script_sha256": self.c["training_script_sha256"],
                "trained_with": self.c["framework_versions_at_training"], "target": self.c["target"], "task": self.c["task"]}

    def metrics(self):
        m = self.c["heldout"]["metrics_archived"]
        cv = self.c["repeated_grouped_cv"]
        return {"heldout_10_rows": {"mlp": {"MAE": m["mlp"]["MAE"], "R2": m["mlp"]["R2"]}, "ridge": {"MAE": m["ridge"]["MAE"], "R2": m["ridge"]["R2"]}, "mean": {"MAE": m["mean"]["MAE"], "R2": m["mean"]["R2"]}},
                "repeated_grouped_cv_5fold_x3": {k: {"MAE": f"{v['MAE_mean']:.3f} +/- {v['MAE_std']:.3f}", "R2": f"{v['R2_mean']:.3f} +/- {v['R2_std']:.3f}"} for k, v in cv.items()},
                "reading": "The held-out split has only 10 rows. Across repeated grouped cross-validation the MLP's R2 is negative (-0.278), i.e. worse than predicting the mean, and no better than Ridge. R2 is not prediction accuracy."}

    def predict(self, inputs, *, binding, provenance, mode, extra=None, trace=False):
        clean, errors, warnings, ood = self.validate(inputs)
        base = {"request_id": token_hex(8), "binding": binding, "mode": mode, "model": self.identity(), "metrics": self.metrics(), "research_only": RESEARCH_ONLY,
                "unit": {"value": "unverified", "status": "UNVERIFIED", "note": "The unit of ProjDura (months, weeks, ...) is not documented in the source data."},
                "prediction_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        if errors:
            return None, errors, base
        order = {f: clean[f] for f in self.features}
        base["inputs"] = [{"feature": f, "value": order[f], "provenance": provenance.get(f, "user_entered")} for f in self.features]
        base["input_sha256"] = hashlib.sha256(json.dumps(order, sort_keys=True).encode()).hexdigest()
        base["domain"] = {"out_of_training_range": ood, "warnings": warnings, "basis": "min and max of the 40 development rows; nearest-neighbour distance in scaled space"}
        if ood:
            base.update(executed=False, status="withheld_out_of_domain", prediction=None,
                        message="At least one input lies outside the range of the training data; the prediction is withheld rather than extrapolated.")
            return base, None, None
        t0 = time.perf_counter()
        row = [order[f] for f in self.features]
        if trace:
            value, tr = self.forward_trace(row)
            tr["bound_to"] = {"request_id": base["request_id"], "project_id": binding["project_id"], "revision_id": binding["revision_id"],
                              "input_sha256": base["input_sha256"], "weights_sha256": self.c["artifact_sha256"]["model.pt"]}
            base["trace"] = tr
        else:
            value = float(self.forward([row])[0])
        base.update(executed=True, status="predicted", prediction=round(value, 4), forward_pass_count=self.forward_passes,
                    forward_pass_ms=round((time.perf_counter() - t0) * 1000, 3), **(extra or {}))
        return base, None, None

    def historical(self, sl_no):
        row = next((r for r in self.test_rows if r["Sl.no"] == sl_no), None)
        if row is None:
            return None
        inputs = {f: row[f] for f in self.features}
        prov = {f: f"historical held-out row Sl.no={sl_no} ({row['ProjName']}), mendeley_test.csv" for f in self.features}
        return inputs, prov, row

    def reproduce(self):
        """Forward pass over all held-out rows; compare with the archived predictions and archived metrics."""
        X = [[r[f] for f in self.features] for r in self.test_rows]
        pred = self.forward(X)
        y = np.array([r["ProjDura"] for r in self.test_rows])
        arch = np.array([self.archived[r["Sl.no"]] for r in self.test_rows])
        mae = float(np.abs(pred - y).mean())
        rmse = float(np.sqrt(((pred - y) ** 2).mean()))
        r2 = float(1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum())
        ref = self.c["heldout"]["metrics_archived"]["mlp"]
        return {"executed": True, "rows": [{"sl_no": r["Sl.no"], "project": r["ProjName"], "actual": float(r["ProjDura"]), "recomputed": float(p), "archived": float(a), "abs_difference": float(abs(p - a))}
                                           for r, p, a in zip(self.test_rows, pred, arch)],
                "max_abs_prediction_difference": float(np.abs(pred - arch).max()),
                "metrics_recomputed": {"MAE": mae, "RMSE": rmse, "R2": r2}, "metrics_archived": ref,
                "metric_differences": {"MAE": abs(mae - ref["MAE"]), "RMSE": abs(rmse - ref["RMSE"]), "R2": abs(r2 - ref["R2"])},
                "tolerance": {"prediction_abs": 1e-4, "metric_abs": 1e-5,
                              "justification": "The archived predictions are printed with 6 decimals (rounding error <= 5e-7); the forward pass is float32 on values up to ~60, so a few 1e-6 of float32 round-off is expected. 1e-4 is two orders above that and far below the 2.69 MAE."}}
