# PMI Intelligence Observatory · source and data provenance

Audit date 2 December 2026. Open [index.html](index.html) directly in a modern browser. Plotly.js 4.1.1 and the evidence snapshot are embedded. The dashboard can open offline. Use the camera icon in each Plotly toolbar to export a PNG. Drag the 3D BIM graph to rotate, use the toolbar to zoom, click a node for details, and use **Show one hop** to isolate its visible neighbours. The elevation view is a fallback for systems without WebGL.

## Audit scope and evidence

The local workspace supplied the V1–V3 artifacts in its sibling `PMI_Multistorey` directory. The read-only local research copies were under `C:/Users/ahmed/OneDrive/Desktop/researchstudio`. The primary evidence came from `PMI ai`, `PMI_R0_Rehearsal_812ab88`, and `PMI_Grasshopper_Design_Intelligence`. Other PMI copies, including `PMI-main/PMI-main`, were checked for candidate sources and model files. The audit makes no claim about unseen branches, private remote artifacts, or which local snapshot is current upstream. [SHA-256 inventory](evidence-sha256.json)

| Family | Classification | Evidence and limits |
|---|---|---|
| Total project duration MLP | Trained | `PMI ai/models/duration_v1/` contains `model.pt`, `preprocessing.joblib`, `baselines.joblib`, loss logs, predictions and metrics. The experiment records architecture 9 → 16 → 8 → 1, seed 42, 2,000 logged epochs, and best validation epoch 1,957. Saved artifact bytes were fingerprinted. |
| Duration Ridge and mean | Fitted baselines | Serialized baseline bundle, per-row predictions and metrics accompany the MLP artifacts. |
| Grouped duration validation | Trained fold runs | `PMI ai/data/processed/duration_validation*/` holds one grouped five-fold pass plus three repeated grouped five-fold passes. All 20 saved fold directories and the primary run were fingerprinted. These are runs of the duration model family. |
| GNN and separate cost regression | Exploratory or reported in team chat | Trained GNN or cost-model checkpoints, predictions and evaluations were unavailable in the audited copies. The duration MLP excluded cost features. |
| LLM | Pretrained integration or proposal, depending on prototype | PMI-specific training or fine-tuning artifacts were unavailable. |
| CPM / CP-SAT / GH4 | Deterministic algorithms | Saved rehearsal exports provide schedule results. The GH4 toolkit supplies objective directions, exact Pareto enumeration, adapter code and tests. |

## Research views

1. **BIM contact graph.** Each revision uses its inventory CSV, contacts CSV, and `Validation_Summary.json`. Node positions are net-solid bounding-box midpoints. Edges are positive-area face contacts and say nothing about work sequence. The build reconciles counts, listed IFC GlobalIds, total volumes, contact areas and the 30 additional V3 GlobalIds. V1/V2/V3 respectively have 102/102/132 elements and 225/225/300 contacts. This is verified graph topology for exploring potential GNN inputs. Embeddings, learned edge weights and message passing are unavailable.
2. **Training curves.** The 21 saved `loss_history.csv` files provide fit and validation MSE in scaled-target space. Minimum logged validation MSE is marked. The primary run's minimum epoch and log length were cross-checked against its experiment record. The dashboard loads no Python model, checkpoint or serialized estimator.
3. **Regression diagnostics.** The held-out 10 rows come from the primary `test_predictions.csv`. The 40 and 120 prediction events come from the single and repeated grouped-validation out-of-fold exports over the same 40 development rows. Grouping by project identifier keeps repeated identities together within the applicable split. Repeated predictions are not additional independent projects. The builder recomputes held-out MAE/RMSE/R² and the means of each fold metric from the CSVs and compares them with saved reports. The held-out MLP recorded MAE 2.686, RMSE 3.609 and R² 0.866. Repeated CV produced mean fold MAE 6.485 and R² −0.278 for MLP versus MAE 6.254 and R² −0.182 for Ridge. These exploratory results concern total project `ProjDura`; the unit is unverified. Separate generalization, cost, activity-duration and IFC change-delay metrics are unavailable.
4. **Dataset Sankey.** The raw Mendeley file, clean/split files, quality JSON and experiment metadata give 50 raw → 50 clean → 40 development + 10 held-out → 32 fit + 8 inner validation. Raw and split SHA-256 values were checked against saved metadata. Zero exact duplicates were removed. The repeated Pr29 identity still warrants source verification. The dataset source license is unverified. Cambridge/Ghent/planning files, Stage 2 inventory and verification material represent separate source and feasibility work. They are outside the displayed training flow. The HTML embeds prediction row numbers and values, with project names and raw input features omitted.
5. **Scheduling.** The Stage 5.4B rehearsal folder supplies `r0_5_schedule.json` and `r0_15_schedule.json`, with 21 activities and 28 dependency links each and explicit controlled-fixture status. CPM and CP-SAT both report 14,850 minutes for R0/5 and 14,880 minutes for R0/15. The dashboard displays saved critical flags, directed precedence, lag metadata and saved timelines. CP-SAT bars preserve recorded segments when supplied. Timelines default to Europe/Madrid, with a UTC option. The saved instant and elapsed bar duration are retained across both displays. The 3D dependency view separates saved CPM critical flags into two levels and places activities by dependency depth. Horizontal lanes spread overlapping nodes. The layout expresses precedence and criticality. Original/holiday exports were observed; their versioned schemas were left outside the two-run R0 comparison. Multistorey V1–V3 scheduling results are unavailable.
6. **Pareto and Grasshopper.** The audit found the earlier `PMI ai/grasshopper/pmi_geometry.json` Rhino visualisation export, GH3 documentation with operator-reported viewport checks, and GH4 code and fixture validation documentation. A native GH4 run export was unavailable. The dashboard instead evaluates an explicitly illustrative two-objective comparison of actual V1–V3 volumes and above-ground storeys. It minimizes concrete and maximizes storeys. V2 is dominated by V1 in this comparison. GH4 feasibility, cost, carbon, duration and validated native-run claims are outside the available evidence. The Pareto import can plot an existing GH4 scenario table after normalization.

The regression section defaults to a 3D diagnostic for the selected estimator. The axes show observed value, predicted value, and signed residual (prediction minus observation). The 2D fit and residual histogram are still available.

The 3D duration comparison uses the same prediction rows as Regression Diagnostics. Observed and predicted values are displayed on the horizontal axes, and the vertical axis separates the MLP, Ridge and fitted mean baseline. Hover shows each prediction event and its signed residual. Dashed lines mark equality on each estimator level.

## Import interface

Each JSON file must contain a short nonempty `source` string. Select an artifact type and download its template in the dashboard. Template values are examples. Imports are marked unverified, kept in memory, and cleared on reset or reload.

| Artifact | Required fields |
|---|---|
| Training history | `rows` of `[epoch, fitScaledMSE, validationScaledMSE]` with increasing positive epochs. |
| Prediction rows | `rows` of `[rowID, observedProjDura, mlpPrediction, ridgePrediction, meanPrediction, repeat, fold]`. Set repeat and fold to zero for a held-out split. Imported metrics are computed over supplied rows. |
| Dataset flow | `nodes` as label strings and `links` of `[sourceIndex, targetIndex, count]`. Indices are zero-based and links must be acyclic. |
| Controlled schedule | `schedule` with `project_id`, `real_project_eligible:false`, `activities` and `dependencies`. Activity keys include `activity_id`, optional `reference_id`, and optional `baseline` and `optimized` records with ISO timestamps. Dependency edges use `predecessor_id` and `successor_id`. Optional `cpm` and `proof` objects supply existing metrics. |
| Pareto | `objectives` of `[metricName, "min" or "max"]` and `scenarios` of `{id, values}`. For GH4, take feasible `ScenarioTable` rows, copy scenario IDs and order each values array to match the supplied objectives. The dashboard derives dominance over all listed objectives using strict improvement on at least one. |

## Reproduce

The portable deliverable is `index.html`. The readable sources are `dashboard.template.html`, `dashboard.js` and `build.py`. From this folder, run `python -B build.py "<researchstudio directory>" "<PMI_Multistorey directory>" "<Plotly.js distribution file>"` with Python 3 and the original local copies. The build only reads sources and writes the HTML and hash inventory here. It uses no training code, model inference, scheduler, Grasshopper runtime or network. [Plotly license](PLOTLY-LICENSE.txt)

V2 preserves the source evidence fingerprints and adds Revision_Register.csv. V1 → V2 has 3 direct dimension revisions and 27 interface geometry revisions. V1 → V3 adds 30 IFC elements and reclassifies the retained L03-S slab from ROOF to FLOOR.
