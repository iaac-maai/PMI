# Inference reproduction report

Developer evidence, not independent acceptance. Script: `dev_controls/capture_api_examples.py` (API) and `DurationModel.reproduce()` (also `GET /api/v1/prediction/duration/reproduction`). Tests: `test_live_inference.py`.

## Method
The original architecture and saved weights (hash-verified `model.pt`) were run in `eval()` mode under `torch.no_grad()` on the ten original held-out rows (`mendeley_test.csv`), using the saved preprocessing parameters and the inverse target transform. No training, fine-tuning or random initialisation. The recomputed values were compared with the archived `test_predictions.csv` and the archived `metrics.json`.

## Result: held-out predictions (actual forward pass)
| Sl.no | Project | Actual | Recomputed | Archived | |Δ| |
|---|---|---|---|---|---|
| 5 | Pr22 | 30.0 | 29.929057 | 29.929058 | 1.4e-6 |
| 10 | Pr15 | 42.0 | 37.639572 | 37.639572 | 2.8e-7 |
| 12 | Pr16 | 48.0 | 50.395190 | 50.395187 | 2.7e-6 |
| 17 | Pr33 | 39.0 | 44.346993 | 44.346992 | 8.2e-7 |
| 20 | Pr49 | 37.0 | 37.048684 | 37.048683 | 6.9e-7 |
| 24 | Pr08 | 32.0 | 31.291693 | 31.291693 | 1.6e-7 |
| 26 | Pr04 | 36.0 | 39.386628 | 39.386627 | 1.2e-6 |
| 27 | Pr34 | 29.0 | 36.673448 | 36.673447 | 1.2e-6 |
| 30 | Pr48 | 54.0 | 53.555739 | 53.555740 | 5.0e-7 |
| 45 | Pr28 | 60.0 | 57.577914 | 57.577910 | 3.8e-6 |

Maximum absolute difference **3.8e-6**.

## Result: held-out metrics
| Metric | Recomputed | Archived | |Δ| |
|---|---|---|---|
| MAE | 2.685697 | 2.685696 | 5.8e-7 |
| RMSE | 3.609219 | 3.609219 | 5.2e-7 |
| R² | 0.865720 | 0.865720 | 3.9e-8 |

The reported **MAE 2.686 and R² 0.866 are reproduced.**

## Tolerance and discrepancies
- Tolerances used: predictions 1e-4, metrics 1e-5 (absolute). The archived CSV prints six decimals (rounding ≤ 5e-7) and the forward pass is float32 on values up to about 60, so a few 1e-6 are expected; the tolerances are two orders above that and four orders below the 2.69 MAE.
- Observed differences are all below 4e-6. **No discrepancy requires explanation.**
- Preprocessing: extracted parameters equal the saved sklearn transformer on all 50 rows (max absolute difference 0.0).
- The grouped-CV figures (6.485, −0.278; 6.254, −0.182) were read from the archived `summary.csv` and shown; they were **not recomputed**, because that requires retraining 15 fold models and no training is authorised. Observatory V2's evidence recomputation (earlier this session) agreed with them.
- Test evidence that the output is a real forward pass: (i) the forward-pass counter increments on every call, including repeated identical inputs; (ii) a fresh network built from the same verified weights gives the same value; (iii) a randomly initialised network gives a different value; (iv) tampered or missing weights make the service refuse with 503 instead of answering.

## What this does and does not show
It shows the saved network and preprocessing run correctly and reproduce their archived results. It does not validate the model: the 10-row held-out score is favourable, whereas repeated grouped cross-validation gives R² −0.278 (worse than the mean). The target unit is unverified.

## Illustrative live outputs (not validation; one-line each)
Inputs S (AreaSite 9000, BuiltArea 25000, TowerNum 2, TowerHgt 50, TowerFlr 16, BasementNum 1, AreaBase 2500, UnitNum 150, AreaUnit 1800) → 42.6155. Changing TowerFlr to 20 and TowerHgt to 60 → 42.4618 (a small decrease: the model need not be monotonic in its inputs, and no monotonic behaviour is claimed). Historical example Sl.no 5 → 29.9291 (archived 29.929058).
