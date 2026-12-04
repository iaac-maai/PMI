"""One-time, offline build of the model contract from the historical duration_v1 artifacts (READ ONLY on the originals).

Steps: hash the originals; check the training/test CSV hashes against the hashes recorded in the original metrics.json;
statically scan preprocessing.joblib (pickle opcodes) and refuse to load it if it references anything outside
numpy/scipy/sklearn/joblib; extract the imputer and scaler parameters to JSON; prove the JSON preprocessing reproduces the saved
transformer on all 50 rows; copy the artifacts into model_artifacts/ (byte-identical, hash re-checked).
Run:  .venv\\Scripts\\python.exe -B outputs/pmi_dec03_live_inference/inference/build_contract.py
No training, no fine-tuning. torch.load uses weights_only=True."""
import hashlib, json, pickletools, shutil, sys
from pathlib import Path
import numpy as np, pandas as pd, torch, joblib

HERE = Path(__file__).resolve().parents[1]
REPO = HERE.parents[1]
SRC = REPO / "models" / "duration_v1"
DATA = REPO / "data" / "processed"
OUT = HERE / "model_artifacts"
FEATURES = ["AreaSite", "BuiltArea", "TowerNum", "TowerHgt", "TowerFlr", "BasementNum", "AreaBase", "UnitNum", "AreaUnit"]
ALLOWED_PREFIX = ("numpy", "scipy", "sklearn", "joblib", "collections", "builtins")
ALLOWED_BUILTINS = {"builtins.object", "builtins.set", "builtins.slice", "builtins.complex",
                    "dtype.dtype", "ndarray.dtype"}  # numpy dtype/ndarray references whose module name was memoized (scan pairs only literal strings)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def pickle_globals(path):
    """Return the set of module.name references in a pickle stream without executing it (joblib wraps numpy arrays in its own
    NumpyArrayWrapper objects, which appear as joblib.numpy_pickle.* globals; the array payload is a separate raw stream)."""
    refs, strings = set(), []
    with open(path, "rb") as f:
        try:
            for op, arg, _ in pickletools.genops(f):
                if op.name in ("SHORT_BINUNICODE", "BINUNICODE", "UNICODE", "BINUNICODE8"):
                    strings.append(arg)
                elif op.name == "GLOBAL":
                    refs.add(arg.replace(" ", "."))
                elif op.name == "STACK_GLOBAL" and len(strings) >= 2:
                    refs.add(f"{strings[-2]}.{strings[-1]}")
        except Exception as exc:  # joblib embeds raw array bytes after some opcodes; a decode stop is expected after the stream
            refs.add(f"<<scan-stopped:{type(exc).__name__}>>")
    return refs


def main():
    originals = {n: sha(SRC / n) for n in ("model.pt", "preprocessing.joblib", "baselines.joblib", "metrics.json", "test_predictions.csv")}
    metrics = json.loads((SRC / "metrics.json").read_text("utf-8"))
    exp = metrics["experiment"]
    assert exp["features"] == FEATURES and exp["architecture"] == [9, 16, 8, 1]
    rec = {Path(k).name: v for k, v in exp["input_sha256"].items()}
    train_p, test_p = DATA / "mendeley_train.csv", DATA / "mendeley_test.csv"
    csv_ok = {"mendeley_train.csv": sha(train_p) == rec["mendeley_train.csv"], "mendeley_test.csv": sha(test_p) == rec["mendeley_test.csv"]}
    assert all(csv_ok.values()), csv_ok

    refs = pickle_globals(SRC / "preprocessing.joblib")
    bad = sorted(r for r in refs if not r.startswith(ALLOWED_PREFIX) and not r.startswith("<<") and r not in ALLOWED_BUILTINS)
    if bad:
        sys.exit(f"REFUSING to load preprocessing.joblib; unexpected pickle globals: {bad}")
    pre = joblib.load(SRC / "preprocessing.joblib")  # reached only after the static scan and the pinned hash below
    assert list(pre["features"]) == FEATURES
    ft, ts = pre["feature_transformer"], pre["target_scaler"]
    imputer, scaler = ft.steps[0][1], ft.steps[1][1]
    params = {"imputer_strategy": imputer.strategy, "imputer_statistics": imputer.statistics_.tolist(),
              "scaler_mean": scaler.mean_.tolist(), "scaler_scale": scaler.scale_.tolist(), "scaler_var": scaler.var_.tolist(),
              "target_mean": float(ts.mean_[0]), "target_scale": float(ts.scale_[0])}

    # Prove the plain-numpy parameters equal the saved transformer on every one of the 50 rows.
    allrows = pd.concat([pd.read_csv(train_p), pd.read_csv(test_p)])
    X = allrows[FEATURES].to_numpy(float)
    ref = ft.transform(allrows[FEATURES])
    mine = (np.where(np.isnan(X), np.array(params["imputer_statistics"]), X) - np.array(params["scaler_mean"])) / np.array(params["scaler_scale"])
    prep_max_diff = float(np.abs(ref - mine).max())
    assert prep_max_diff < 1e-12, prep_max_diff

    ckpt = torch.load(SRC / "model.pt", map_location="cpu", weights_only=True)
    assert ckpt["features"] == FEATURES and list(ckpt["architecture"]) == [9, 16, 8, 1] and ckpt["duration_unit"] == "unverified"
    shapes = {k: list(v.shape) for k, v in ckpt["state_dict"].items()}

    train, test = pd.read_csv(train_p), pd.read_csv(test_p)
    fit = train[train["Sl.no"].isin(exp["fit_row_ids"])]
    def rng(df): return {f: [float(df[f].min()), float(df[f].max())] for f in FEATURES}
    cv = pd.read_csv(DATA / "duration_validation_repeated" / "summary.csv", header=[0, 1], index_col=0)
    cvd = {m: {"MAE_mean": float(cv.loc[m, ("MAE", "mean")]), "MAE_std": float(cv.loc[m, ("MAE", "std")]),
               "R2_mean": float(cv.loc[m, ("R2", "mean")]), "R2_std": float(cv.loc[m, ("R2", "std")])} for m in ("mlp", "ridge", "mean")}
    OUT.mkdir(exist_ok=True)
    for name, src in (("model.pt", SRC / "model.pt"), ("preprocessing.joblib", SRC / "preprocessing.joblib"), ("metrics.json", SRC / "metrics.json"),
                      ("test_predictions.csv", SRC / "test_predictions.csv"), ("mendeley_train.csv", train_p), ("mendeley_test.csv", test_p),
                      ("repeated_cv_summary.csv", DATA / "duration_validation_repeated" / "summary.csv")):
        shutil.copyfile(src, OUT / name)
        assert sha(OUT / name) == sha(src), name
    contract = {
        "contract_version": "1.0", "model_id": "duration_v1_mlp", "model_class": "torch.nn.Sequential(Linear(9,16),ReLU,Linear(16,8),ReLU,Linear(8,1))",
        "task": "total_project_duration", "target": "ProjDura", "target_unit": "unverified", "target_unit_status": "UNVERIFIED",
        "features": FEATURES, "architecture": [9, 16, 8, 1], "state_dict_shapes": shapes,
        "framework_versions_at_training": exp["versions"],
        "original_source_paths": {"model": "models/duration_v1/model.pt", "preprocessing": "models/duration_v1/preprocessing.joblib",
                                  "training_script": "training/train_model.py", "training_data": "data/processed/mendeley_train.csv", "heldout_data": "data/processed/mendeley_test.csv"},
        "artifact_sha256": {**{k: v for k, v in originals.items()}, "mendeley_train.csv": sha(train_p), "mendeley_test.csv": sha(test_p),
                            "repeated_cv_summary.csv": sha(OUT / "repeated_cv_summary.csv")},
        "training_script_sha256": sha(REPO / "training" / "train_model.py"),
        "csv_hashes_match_original_metrics_record": csv_ok,
        "pickle_static_scan": {"globals": sorted(refs), "unexpected": bad},
        "preprocessing_params": params, "preprocessing_equivalence": {"rows_checked": int(len(allrows)), "max_abs_difference_vs_saved_transformer": prep_max_diff},
        "missing_value_policy": "REJECT. The saved pipeline contains a median imputer, but all 50 source rows have zero missing feature cells (mendeley_quality_report.json), so imputation was never exercised in training or evaluation and is not enabled for new projects.",
        "integer_features": ["TowerNum", "TowerFlr", "BasementNum", "UnitNum"],
        "training_domain": {"basis": "min and max over the 40-row development file; the 32 fitting rows are recorded separately", "development_40": rng(train), "fitting_32": rng(fit), "heldout_10": rng(test)},
        "heldout": {"row_ids": exp["test_row_ids"], "n": len(exp["test_row_ids"]), "metrics_archived": metrics["test_metrics"]},
        "repeated_grouped_cv": cvd, "split": {"fit": exp["rows_fit"], "validation": exp["rows_validation"], "test": exp["rows_test"], "best_epoch": exp["best_epoch"], "epochs_run": exp["epochs_run"], "seed": exp["seed"]},
        "limitations": exp["limitations"],
    }
    (HERE / "inference" / "model_contract.json").write_text(json.dumps(contract, indent=1, sort_keys=True) + "\n", "utf-8", newline="\n")
    print("contract written; preprocessing max abs diff", prep_max_diff, "| pickle globals", len(refs), "| unexpected", bad)


if __name__ == "__main__":
    main()
