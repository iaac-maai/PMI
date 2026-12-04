# Model and feature contract: duration_v1 MLP

Machine-readable form: `inference/model_contract.json` (built by `inference/build_contract.py`, read-only on the originals). Research-only; D13 active; 88 approvals pending.

## 1. Model identity (located and verified)
| Item | Value |
|---|---|
| Class | `torch.nn.Sequential(Linear(9,16), ReLU, Linear(16,8), ReLU, Linear(8,1))`, identical to `make_model()` in `training/train_model.py` |
| Architecture | 9 → 16 → 8 → 1. The nine inputs **are nine independent raw numeric project descriptors** (no one-hot or other encoding). Verified in the training script and the checkpoint. |
| Weights | `models/duration_v1/model.pt`, sha256 `67eecf4e02defeae87be8d7e34019835502a93289faa91abe3e144223f95632c` (checkpoint holds `state_dict`, `features`, `architecture`, `target`, `duration_unit`) |
| Preprocessing | `models/duration_v1/preprocessing.joblib`, sha256 `86adb24d…016378`: `SimpleImputer(median)` then `StandardScaler` on the features; `StandardScaler` on the target |
| Training script | `training/train_model.py`, sha256 `522098cc…448b99` (seed 42, Adam lr 0.001, weight decay 0.001, up to 2000 epochs, patience 150, best epoch 1957) |
| Training data | `data/processed/mendeley_train.csv` (40 rows; 32 fit, 8 inner validation, grouped by project name), sha256 `55781ad5…8ec3`. Held-out `mendeley_test.csv` (10 rows) `e60489af…8fc3`. Both hashes equal those recorded in the original `metrics.json`. |
| Baselines | Ridge (alpha 1) and mean, `baselines.joblib` (not used at inference; their archived metrics are shown for context) |
| Training environment | Python 3.12.4, torch 2.15.0+cpu, scikit-learn 1.9.1, numpy 2.5.4, pandas 3.1.0 (the repository `.venv` runs torch 2.15.0 and scikit-learn 1.9.1) |
| Copies | `model_artifacts/` holds byte-identical copies, hash-checked at build and at every server start |

## 2. Feature order (fixed) and register
Order: `AreaSite, BuiltArea, TowerNum, TowerHgt, TowerFlr, BasementNum, AreaBase, UnitNum, AreaUnit`.

**No data dictionary exists anywhere in the repository or the source CSV.** Meanings below are name-based readings and are labelled as such in the application; units are unverified except counts. The relation AreaUnit versus BuiltArea / UnitNum does not reconcile (for example BuiltArea 6,888 with 21 units gives about 328 per unit, but AreaUnit is 2,561), so AreaUnit's exact definition is unverified.

| Feature | Name-based meaning | Unit | Type | Valid range | Training range (40 dev rows) | From IFC? | Source |
|---|---|---|---|---|---|---|---|
| AreaSite | Site area | unverified | number | ≥ 0 | 1,344 – 41,682 | No | manual |
| BuiltArea | Total built area | unverified | number | ≥ 0 | 3,450 – 127,535 | No | manual |
| TowerNum | Number of towers | count | integer | ≥ 0, whole | 1 – 5 | No | manual |
| TowerHgt | Tower height | unverified | number | ≥ 0 | 36 – 94 | No | manual |
| TowerFlr | Floors per tower | count | integer | ≥ 0, whole | 11 – 33 | No | manual |
| BasementNum | Number of basements | count | integer | ≥ 0, whole | 0 – 2 | No | manual |
| AreaBase | Basement area | unverified | number | ≥ 0 | 0 – 19,327 | No | manual |
| UnitNum | Number of dwelling units | count | integer | ≥ 0, whole | 11 – 555 | No | manual |
| AreaUnit | Unit area | unverified | number | ≥ 0 | 838 – 5,050 | No | manual |

**IFC extraction: none is performed.** Semantic equivalence between any IFC quantity and these training descriptors is not established. In particular concrete volume is not floor area, element or storey counts are not project complexity or tower floors, and an IFC model's height is not necessarily the dataset's tower height (unit unknown). Every value is therefore entered by the user, or taken from a historical held-out row in the labelled demonstration mode.

## 3. Missing values
The saved pipeline contains a median imputer, but **all 50 source rows have zero missing feature cells** (`mendeley_quality_report.json`); imputation was never exercised in training or evaluation. It is therefore **not enabled**: a missing, null, empty or non-numeric value is rejected (HTTP 422, field-level message) and no inference runs. Its fitted medians are recorded in the contract for transparency only.

## 4. Target and transformation
- Target `ProjDura`, task total project duration. **Unit unverified** (the source CSV and every project document say so; the application labels it "UNVERIFIED" everywhere).
- Training standardizes the target with a `StandardScaler` fitted on the 32 fitting rows; the network predicts the standardized value; inference applies `y = z × scale + mean` (mean and scale recorded in the contract). The metrics are in source units.

## 5. Evaluation (archived, reproduced; see `INFERENCE_REPRODUCTION_REPORT.md`)
| | MAE | R² |
|---|---|---|
| Held-out 10 rows: MLP | 2.686 | 0.866 |
| Held-out: Ridge / mean | 4.522 / 8.239 | 0.639 / −0.000 |
| Repeated grouped CV (5 folds × 3 repeats): MLP | 6.485 ± 1.665 | −0.278 ± 0.755 |
| Repeated grouped CV: Ridge / mean | 6.254 ± 1.955 / 7.263 ± 2.306 | −0.182 ± 1.011 / −0.322 ± 0.407 |

Reading: the 10-row held-out result is favourable, but under repeated grouped cross-validation the MLP's R² is negative (worse than predicting the mean) and not better than Ridge. R² is not prediction accuracy. No confidence interval or probability is produced (none is justified by 50 rows).

## 6. Input-domain policy
1. **Out of range:** any feature outside [min, max] of the 40 development rows → HTTP 422, `code: "out_of_domain"`, `withheld: true`, `executed: false`, `prediction: null` (r1; the first candidate answered 200). No archived or substitute value is returned. Historical evaluation eligibility (all ten held-out rows were scored in the archived evaluation) differs from live eligibility (descriptors inside the training range): Sl.no 12 (AreaUnit 5164) is evaluated historically but not live-eligible. HTTP policy: 200 only for an executed numeric prediction; 422 invalid/out-of-domain; 400/404 malformed/unknown; 503 model unavailable; 500 structured internal error. The model is not extrapolated.
2. **Unusual combination (warning, not withheld):** every feature in range but the scaled distance to the nearest training project exceeds the largest leave-one-out nearest-neighbour distance among the 40 development rows (3.29).
3. **Inconsistent basement pair (warning):** BasementNum = 0 with AreaBase > 0 or the reverse (never seen in training).
4. **Invalid:** negative, non-finite, boolean, string, non-integer for count features, unknown feature names → 422.

## 7. Loading policy
- Weights: `torch.load(weights_only=True)` after SHA-256 verification against the contract.
- Preprocessing: plain-numpy parameters extracted once from `preprocessing.joblib` and proven equal to the saved sklearn transformer on all 50 rows (max absolute difference 0.0). **No pickle is loaded at run time.**
- Build time: the joblib file (a pickle) was loaded once, only after a static opcode scan found no references outside numpy/sklearn/joblib. The scan is a sanity check on a file this repository's own training script wrote, not a security proof (it pairs only literal module strings, so it did not list every class). Its recorded globals: `Pipeline`, `SimpleImputer`, numpy array reconstruction and joblib's array wrapper.
- Any missing or mismatching artifact makes the model "unavailable": every prediction endpoint answers 503 (`model_unavailable`, `preprocessing_unavailable`, `artifact_unavailable`, `contract_unavailable`), nothing is fabricated, and the UI shows the reason.

## 8. Not a construction programme
The model predicts the **total duration of a whole project**. It does not predict activity durations and must not be used to create activity durations, change CPM or CP-SAT inputs, or unlock timed scheduling (D13). The IFC geometry is not an input: a geometric revision cannot change the prediction unless the user changes the nine descriptors.
