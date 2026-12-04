# Live neural-network inference: implementation

Candidate: `outputs/pmi_dec03_live_inference/` (separate from the frozen `outputs/pmi_dec03_final_integrated/`, manifest sha256 `fef136e1cb354fe2eacbbd0873920ce6f93546bf54711ac37438423acc23d4e9`, verified unchanged: every file equals its manifest entry, see `RELEASE_MANIFEST.json` section `frozen_release_binding`). Developer-verified, **not independently accepted**. D13 active; all 88 approvals pending; hypothetical fixtures only. No training, no commits or pushes, no protected production changes, no scheduling.

## Outcome
Genuine inference is feasible and implemented. The historical MLP (9→16→8→1), its saved weights and its preprocessing were located, hash-verified and run in `eval()` mode with gradients disabled. They reproduce the archived held-out predictions (max difference 3.8e-6) and metrics (MAE 2.686, R² 0.866). The prediction is a new forward pass on every request. The result is shown in Construction Intelligence (tab **Predict**) and served by `POST /api/v1/prediction/duration`.

## What was built (all inside the new candidate)
| Path | Role |
|---|---|
| `inference/build_contract.py` | One-time, read-only build: hashes the originals, checks CSV hashes against the original `metrics.json`, scans then loads the preprocessing pickle, extracts numpy parameters, proves equivalence, copies artifacts, writes `inference/model_contract.json` |
| `model_artifacts/` | Byte-identical copies of weights, preprocessing, metrics, held-out predictions, train/held-out CSVs, CV summary |
| `inference/duration_mlp.py` | Inference-only runtime: hash-verified load (`weights_only=True`, no pickle at run time), validation, domain policy, forward pass, reproduction |
| `prediction_api.py` | `GET /api/v1/prediction/duration/model`, `GET …/reproduction`, `POST /api/v1/prediction/duration` |
| `ui/js/prediction.js`, `ui/js/construction.js`, `ui/index.html` | New **Predict** pane in the Construction Intelligence rail (only the pane hook and the tab were added to the construction code) |
| `impact_server.py` | Routes, configurable port (`--port`, `PMI_LIVE_PORT`, default 8797), connector adapter |
| `connector.py`, `ui/js/connector.js`, `RHINO_CONNECTOR_API_CONTRACT.md` | Separate deliverable: external (Rhino) connector adapter reusing the normal workflow |
| `launch_impact.py` | Previous launcher with `--port` |
| `test_live_inference.py` | 20 new tests |

The previous launcher and the offline Observatory fallback in the frozen release are untouched. The candidate also carries the Observatory V2 and jury-evidence work of the frozen release (copied, unchanged).

## Endpoint: `POST /api/v1/prediction/duration`
Loopback only (`Host: 127.0.0.1:<port>`); `Content-Type: application/json`, at most 8 KiB. Fields: `project_id`, `revision_id` (required identifiers), `mode` (`manual` or `historical_heldout`), `inputs` (nine numbers) or `sl_no` (historical mode). Stateless: nothing is cached; every call runs a new forward pass; the response is bound to the project, revision and the exact inputs (`binding`, `input_sha256`) and has a unique `request_id` and a `forward_pass_count` that increases on every call.

Actual request and response (captured from the running server; abridged, full set in `dev_controls/api_examples.json`):
```
POST /api/v1/prediction/duration
{"project_id":"S4","revision_id":"V1","mode":"manual","inputs":{"AreaSite":9000,"BuiltArea":25000,"TowerNum":2,"TowerHgt":50,"TowerFlr":16,"BasementNum":1,"AreaBase":2500,"UnitNum":150,"AreaUnit":1800}}

200
{"request_id":"a6e6981520d0a51e","binding":{"project_id":"S4","revision_id":"V1"},"mode":"manual","executed":true,"status":"predicted",
 "prediction":42.6155,"unit":{"value":"unverified","status":"UNVERIFIED","note":"The unit of ProjDura (months, weeks, ...) is not documented in the source data."},
 "inputs":[{"feature":"AreaSite","value":9000.0,"provenance":"user_entered"}, … nine rows …],"input_sha256":"7936d82f…a461c",
 "domain":{"out_of_training_range":[],"warnings":[],"basis":"min and max of the 40 development rows; nearest-neighbour distance in scaled space"},
 "model":{"model_id":"duration_v1_mlp","architecture":[9,16,8,1],"weights_sha256":"67eecf4e…5632c","preprocessing_artifact_sha256":"86adb24d…16378","contract_sha256":"…","trained_with":{…}},
 "metrics":{"heldout_10_rows":{"mlp":{"MAE":2.6857,"R2":0.8657},…},"repeated_grouped_cv_5fold_x3":{"mlp":{"MAE":"6.485 +/- 1.665","R2":"-0.278 +/- 0.755"},…},"reading":"…R2 is not prediction accuracy."},
 "research_only":"Experimental research estimate … Not a construction programme …","prediction_utc":"2026-12-02T12:57:31Z","forward_pass_count":27,"forward_pass_ms":0.663}
```
Other captured outcomes: missing `UnitNum` → `422 {"code":"invalid_inputs","executed":false,"fields":{"UnitNum":"Required. Missing values are not imputed (the training data had no missing cells)."}}`; `BuiltArea` 5,000,000 and historical Sl.no 12 (AreaUnit 5164) → `422 {"code":"out_of_domain","executed":false,"prediction":null,"withheld":true,…}`; an unexpected internal error → `500 {"code":"internal_error","executed":false,"prediction":null}`; historical `sl_no` 5 → 29.9291 with `historical_comparison` (recorded 30.0, archived 29.929058, shown for comparison only).

Errors: 400 `invalid_request`/`invalid_json`; 404 `unknown_route`; 422 `invalid_inputs`/`invalid_binding`/`invalid_mode`/`unknown_heldout_row`; 503 `model_unavailable`/`preprocessing_unavailable`/`artifact_unavailable`/`contract_unavailable` (nothing fabricated; `executed:false`).

## Isolation and staleness
- Server: stateless, responses carry their binding and input hash; identical input still re-executes (`forward_pass_count` increments).
- Browser: results are stored per `project | revision-id` binding (revision ids carry the model SHA-256), so a prediction can never appear under another project or revision; a response whose echoed binding differs from the request is discarded; editing any input removes the displayed prediction at once; late responses for superseded requests are dropped.

## User interface (Construction Intelligence → Predict)
Shows the current project and revision; the deterministic outputs (phase and activity counts, labelled rule-based, untimed); the learned inference block (MLP 9→16→8→1, fitted offline on 40 development rows from 39 project IDs (32 fitting rows, 8 validation rows), weights fingerprint, status, target "total project duration, unit UNVERIFIED"); the nine-input form with training ranges and unit status; **Run prediction**; a historical held-out demonstration selector; input provenance per feature; held-out and grouped-CV evaluation with the R² caveat; limitations. Deterministic blocks use cobalt, learned inference uses vermilion, so the two are visually distinct. Where an original and a revised model are loaded, **Compare** offers two independent descriptor sets; a difference is reported only when both are valid, in range and both predictions ran, with the statement that it reflects only the entered descriptors and no geometric change. The prediction is never used by the construction sequence, CPM, CP-SAT or scheduling.

## Verification (developer)
| Check | Result |
|---|---|
| New live-inference tests (`test_live_inference.py`): reproduction, real forward pass, weights matter, repeat/changed input, missing/invalid/out-of-domain, isolation, unavailable model/preprocessing, tampered weights, API contract, no scheduling route | 31 of 31 OK (r1 adds Sl.no 12, other out-of-range historical row, missing/invalid descriptors, valid historical and manual, withheld during comparison, injected inference exception → 500 then recovery, valid-after-rejected, malformed-request fuzz and a 0–59 Sl.no sweep) |
| Inherited candidate suites (`test_impact_candidate`, `test_architecture_ifc`, `test_cr_controls`): existing construction functionality and engineering readiness gates | 33 of 33 OK (53 total with the above) |
| Accepted repository baseline (43 + 6 + 32 + 2) | 83 of 83 OK (repository files unchanged) |
| Browser (`dev_controls/prediction_browser_suite.py`, Edge, 1920×1080 and 1366×768, real server) | 55 of 55 (r1, real launcher on port 8797, actual multistorey IFCs, real pointer events; 20 prediction POSTs recorded; server log: 28×200 and 12×422 across both runs, 0 tracebacks, 0 5xx): display of a newly generated prediction, edit-then-rerun executes a new forward pass, missing and out-of-domain handling, compare mode, construction sequence still works, no page errors, same-origin only |
| Connector adapter | 15 of 15 negative checks plus 7 of 7 browser/rejection checks (`RHINO_CONNECTOR_API_CONTRACT.md`) |
| Launcher `launch_impact.py --port 8799 --check-only` | readiness passed (it started and stopped its own services) |

## Section 8: existing GNN checkpoints (investigation only; nothing connected)
Checkpoints **do exist in this repository** (this corrects nothing in Ahmed's audit, which concerned its own copies): `models/gnn_dslib`, `gnn_dslib_filtered`, `gnn_synthetic` (`model.pt` each, with metrics and out-of-fold predictions) and `models/gnn_cambridge/checkpoints` (GraphSAGE fold×seed checkpoints with fold featurizers, training config, provenance). I read their reports, metrics and configs; I did not load or run any of them.
- **Targets are activity-level, not project-level:** DSLIB predicts activity duration (days) on 53 projects in 17 groups using the project's own schedule graph; Cambridge predicts reported completed-activity elapsed calendar days from activity-description text (TF-IDF → SVD), project type and UK region, over a predecessor graph, trained on log1p(days).
- **Results do not support deployment:** DSLIB GNN MAE 3.013 days versus 2.69 for the plan baseline (+0.467, 95 % CI [0.288, 0.636], "no significant improvement"); Cambridge results are exploratory cross-validation fold models, not a single final model.
- **Feasibility for the live BIM graph: not feasible without new work.** PMI's generated activities are untimed, have generated labels rather than planner descriptions, and have no project type or region; the semantic equivalence required by the feature contract is not established; the DSLIB inputs include planned durations that PMI does not have. Connecting one would also mean presenting activity durations, which D13 forbids. No GNN was connected, no C02 training was started, O6 remains unauthorized.

## Limitations (also shown in the application)
Total project duration only; unit unverified; nine descriptors entered manually (no IFC extraction); 50 source rows (one repeated project name, Pr29); favourable 10-row held-out score but negative grouped-CV R²; no confidence interval; research estimate only; the connector registry is in memory.
