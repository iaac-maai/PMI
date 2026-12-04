# Independent verification request: live inference candidate (for Codex)

Candidate: `outputs/pmi_dec03_live_inference_r1/` (correction of the first candidate `outputs/pmi_dec03_live_inference/`, fingerprint `d3004bc3…5ada`, left untouched; its defect: a withheld out-of-range historical row, Sl.no 12, raised TypeError and dropped the connection). Please also verify the P0 fix: structured 422/500, no number shown on rejection, valid inference after a rejection, full-width Predict layout. Fingerprint: see `FREEZE_FINGERPRINT.txt` (sha256 of `RELEASE_MANIFEST.json`) and the value in the lead's report. Status: developer-verified; **not independently accepted**. Please do not rely on the lead's results; reproduce them. Do not modify the candidate, the frozen release or any original artifact; write only your own report.

## Constraints to confirm
D13 active; 88 approvals pending; no training; no scheduling or estimation route; frozen release `outputs/pmi_dec03_final_integrated/` unchanged (manifest sha256 `fef136e1cb354fe2eacbbd0873920ce6f93546bf54711ac37438423acc23d4e9`); no commits, pushes or protected production changes; originals under `models/duration_v1/`, `data/processed/mendeley_*.csv` and the Desktop multistorey IFCs unchanged.

## Requested checks
1. **Artifact identity.** Recompute sha256 of `model_artifacts/*` and the originals under `models/duration_v1/`; compare with `inference/model_contract.json` and the original `metrics.json` input hashes. Confirm the class equals `make_model()` in `training/train_model.py`.
2. **Reproduction.** Independently load `models/duration_v1/model.pt` and `preprocessing.joblib` (your own code, sklearn 1.9.1, torch 2.15) and recompute the ten held-out predictions and MAE/R²; compare with the candidate's `GET /api/v1/prediction/duration/reproduction` and `INFERENCE_REPRODUCTION_REPORT.md`. Confirm preprocessing parameters equal the saved transformer.
3. **Genuine forward pass.** Review `inference/duration_mlp.py`: eval mode, `no_grad`, no hard-coded or cached predictions, no random weights, no fallback when artifacts fail.
4. **Loading safety.** `weights_only=True`; no pickle at run time; assess `build_contract.py`'s one-time joblib load and its limited opcode scan.
5. **Contract honesty.** Unit shown as unverified everywhere; feature meanings labelled name-based; no IFC extraction; missing-value policy (reject) is justified; out-of-domain withholding.
6. **API.** Exercise `POST /api/v1/prediction/duration` (valid, missing, invalid, out-of-domain, repeated, changed input, wrong project/revision binding, model unavailable by renaming a *copy* of the artifacts directory only). Confirm isolation and no silent reuse.
7. **UI.** Construction Intelligence → Predict: stale-result handling, project/revision binding, deterministic versus learned distinction, evaluation including the negative grouped-CV R², limitations; confirm the construction sequence, CPM/CP-SAT and readiness gates are unaffected and no prediction feeds them.
8. **Scientific claims.** No claim of accuracy, validation, delay or activity-duration prediction, geometric sensitivity, confidence or probability.
9. **GNN section.** Check the statements about `models/gnn_*` (read from reports and configs only; nothing was loaded).
10. **Connector adapter** (`RHINO_CONNECTOR_API_CONTRACT.md`): verify endpoints, error codes, project isolation, that revisions pass through the normal workflow, and that no scheduling route exists.
11. **Regression.** Re-run: `test_live_inference` (20), `test_impact_candidate` + `test_architecture_ifc` + `test_cr_controls` (33), the 83-test accepted baseline, `dev_controls/prediction_browser_suite.py`, `dev_controls/connector_checks.py`, `dev_controls/connector_browser_check.py` (server on a free port).
12. **Release integrity.** Recompute `SHA256SUMS.txt`, the manifest's `frozen_release_binding` and `live_inference` sections.

## Known limitations to weigh (not hidden)
Provenance of the nine registered files was last reported 6 of 9 and was not re-evaluated; combined integrity and baseline verdicts remain blocked. The Observatory finding F-OBS-1 (3D node click Plotly call-stack error) is carried over unchanged. Grouped-CV figures were read from the archived summary, not recomputed. The connector registry is in memory. Browser checks were run in Edge only.
