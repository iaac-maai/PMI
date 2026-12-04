# Jury live-inference operator guide

Correction candidate r1 `outputs/pmi_dec03_live_inference_r1/` (supersedes the first candidate `outputs/pmi_dec03_live_inference/`, fingerprint `d3004bc3…5ada`, which had an unhandled error on out-of-range historical rows and must not be used). The frozen release and its launcher are untouched and remain the fallback.

## Start
```
cd C:\Users\Chloe\PMI\PMI\outputs\pmi_dec03_live_inference
..\..\.venv\Scripts\python.exe -B launch_impact.py --port 8797
```
Opens `http://127.0.0.1:8797/` in Edge InPrivate and starts the controlled-reference service it needs on 8765 if that port is free. Ctrl+C stops what the launcher started. API-only alternative: `..\..\.venv\Scripts\python.exe -B impact_server.py --port 8797`. Port: `--port N` or `PMI_LIVE_PORT`. Use `127.0.0.1`, not `localhost`. Fallback: launch the frozen release as before (port 8784).

## Demonstration sequence (about 3 minutes)
1. **Model Intelligence:** load the S4 reference pair (or upload two IFC files), analyse.
2. **Construction Intelligence → Predict tab** (right-hand panel). Point out the two kinds of output: blue **deterministic** (rule-based, untimed, from the IFC) and red **learned inference** (neural network, experimental).
3. Choose **Load historical example** (the selector defaults to the documented in-domain demonstration row, Sl.no 5) → **Run prediction**. Say: "A real forward pass of the saved 9→16→8→1 network, run just now; the recorded value and the archived prediction are shown only for comparison."
4. Change one descriptor (for example TowerFlr) → the old value disappears → **Run prediction** again. Say: "A new forward pass; nothing is reused. The model need not move monotonically."
5. Enter an absurd value (BuiltArea 9,000,000), or select held-out Sl.no 12 (AreaUnit 5164, above the training range 838–5050) → **Prediction withheld** (HTTP 422, no number shown; the next valid run works normally). Clear a field → field error, no prediction.
6. Open **Evaluation**: held-out MAE 2.686, R² 0.866 **and** grouped-CV R² −0.278.

## What to say, and not to say
- Say: it predicts the **total duration of a whole project** from nine descriptors typed in by the user; the **unit is unverified**; it is an experimental research estimate; it is not used for the construction sequence, CPM, CP-SAT, cost or scheduling; the IFC geometry is not an input.
- Say: computational functionality is demonstrated; engineering validation is not yet achieved. R² is not accuracy; the cross-validated R² is negative, so the 10-row score is not evidence of general accuracy.
- Do not say: it predicts the delay caused by an IFC revision, programme duration, or activity durations; that the nine numbers come from the model; that the output is validated, approved or accurate.
- Compare mode (original and revised descriptor sets) shows a difference of the **typed descriptors only**.

## If something fails
- Panel says the model is unavailable: an artifact or fingerprint check failed (reason shown; HTTP 503). Nothing is fabricated. Switch to the frozen release.
- "Prediction service unreachable": the server stopped; restart with the command above.
- Port occupied: the launcher tries the next port and prints the URL.

## Rhino connector (optional)
`RHINO_CONNECTOR_API_CONTRACT.md`; browser workspace URL `http://127.0.0.1:8797/?connector=<project_key>`.

## Standing constraints
D13 active; 88 engineering approvals pending; hypothetical fixtures only; no scheduling or estimation; no training; O6 unauthorized.
