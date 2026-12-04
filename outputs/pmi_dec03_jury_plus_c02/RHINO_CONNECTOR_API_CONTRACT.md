# Rhino connector API contract (v1)

For Ahmed's standalone Rhino-side connector. Status: **implemented and tested in `outputs/pmi_dec03_live_inference/` only** (15 of 15 negative checks, plus an end-to-end run of V1 as baseline then V2 and V3 as successive revisions). The frozen release `outputs/pmi_dec03_final_integrated/` and its external dependencies are untouched. This is developer evidence, not independent acceptance.

## What the connector does and does not do
- It reuses the application backend. Each submitted revision is analysed by the same `compute()` pipeline the browser upload runs: native IFC comparison, autonomous construction-graph generation for both models, and the untimed impact assessment. Results sit in the normal per-workspace assessment store.
- A revision becomes the **active project revision** when its analysis succeeds. The browser then loads it through the normal upload form (see "Browser workspace").
- **No scheduling, estimation or approval route exists.** D13 is active, all 88 engineering approvals are pending, outputs are `hypothetical_fixture_only` and `real_project_eligible: false`. Every response carries a `qualification` block saying so. A connector submission can never enable timed scheduling.
- Uploaded (non-registered) models receive the same engineering qualification as browser uploads: untimed impact requiring engineering review.

## Base URL and port
- `http://127.0.0.1:<port>`; default **8797** (the candidate), configurable with `--port N` (server and launcher) or the environment variable `PMI_LIVE_PORT`. The frozen release uses 8784 and is not involved.
- Loopback only, no authentication. The `Host` header must be exactly `127.0.0.1:<port>` (**not** `localhost`); an `Origin` header, if present, must be `http://127.0.0.1:<port>`. Otherwise the server answers 404 ("Local route not found"). HTTP clients that send no `Origin` (Python `urllib`/`requests`, .NET `HttpClient`) work unchanged.
- Start: `cd outputs\pmi_dec03_live_inference; ..\..\.venv\Scripts\python.exe -B impact_server.py --port 8797` (API only plus browser UI), or the launcher `launch_impact.py --port 8797`.

## Endpoints (prefix `/api/v1/connector`)
| Method and path | Purpose | Success |
|---|---|---|
| `GET /info` | Service identity, limits, qualification | 200 |
| `POST /projects` | **Project registration** | 201 |
| `GET /projects/{project_key}` | Project state, revisions, links | 200 |
| `POST /projects/{project_key}/baseline` | **Baseline registration** | 201 |
| `POST /projects/{project_key}/revisions` | **Revised model submission** (starts an operation) | 202 |
| `GET /operations/{operation_id}` | **Operation status** and result | 200 |
| `GET /projects/{project_key}/active` | Active revision and model URLs | 200 |
| `GET /projects/{project_key}/models/{baseline\|REV-nnnn}` | Stored IFC bytes | 200 |

The existing application resources stay available for the finished analysis (see "Reading results").

### Required headers
- JSON requests: `Content-Type: application/json`.
- IFC uploads: `Content-Type: application/octet-stream` and `X-File-Name: <URL-encoded plain filename ending in .ifc>` (no path separators, at most 200 characters). Optional `X-Revision-Label` (URL-encoded, at most 80 characters).
- `Content-Length` is required (no chunked uploads).

### Upload encoding
The request body **is the raw IFC file bytes** (STEP text, IFC2X3 or IFC4), 1 byte to **12 MiB**, and must contain the `ISO-10303-21` header. (The browser's older `/api/v1/compare` framing with a four-byte length prefix is unchanged and not needed by the connector.)

### Project registration
`POST /projects` body `{"name": "<1-120 chars>", "external_id": "<optional, at most 120 chars>"}` returns 201:
```json
{"project_key": "8f7c…(32 hex)", "name": "Rhino connector project", "external_id": "rhino-doc-001",
 "workspace_id": "…(32 hex)", "created_utc": "2026-12-02T12:00:00Z", "baseline": null, "revisions": [], "active_revision_id": null,
 "links": {"base_url": "http://127.0.0.1:8797", "project": ".../api/v1/connector/projects/8f7c…", "browser_workspace": "http://127.0.0.1:8797/?connector=8f7c…"},
 "qualification": {"scope": "hypothetical_fixture_only", "real_project_eligible": false, "d13_active": true, "engineering_approvals_pending": 88, "timed_scheduling": "unavailable", "estimation": "unavailable", "approval_state": "none; analysis is untimed and requires engineering review"}}
```
`project_key` is the connector's stable project identity. Each project has its own `workspace_id` (project isolation: workspaces, stored models and assessments are never shared between projects).

### Baseline registration
`POST /projects/{project_key}/baseline` with the IFC bytes returns 201 with the project object; `baseline` holds `file_name`, `sha256`, `bytes`, `registered_utc`. The baseline is fixed once any revision is submitted (409 `baseline_locked`); register a new project to change it.

### Revised model submission
`POST /projects/{project_key}/revisions` with the IFC bytes returns **202**:
```json
{"operation_id": "8ebafee6836f6de1b9cf4a82", "revision_id": "REV-0001", "status": "queued",
 "poll_url": "/api/v1/connector/operations/8ebafee6836f6de1b9cf4a82", "sha256": "…", "links": {…}, "qualification": {…}}
```
Every revision is compared against the registered **baseline** (V1 to V2, V1 to V3, …), numbered `REV-0001`, `REV-0002`, …. Only one revision may be in progress per project (409 `revision_in_progress`). Typical analysis time for the multistorey models is tens of seconds.

### Operation status
`GET /operations/{operation_id}`: `status` is `queued`, `running`, `succeeded` or `failed`; timestamps `submitted_utc`, `started_utc`, `finished_utc`. Poll every 1-2 s. On success:
```json
{"status": "succeeded", "operation_id": "…", "project_key": "…", "revision_id": "REV-0002",
 "result": {"workspace_id": "…", "assessment_id": "…", "project_id": "upload-<derived from this pair>",
   "baseline_revision": "original", "revised_revision": "revised",
   "baseline_sha256": "…", "revised_sha256": "…", "baseline_graph_sha256": "…", "revised_graph_sha256": "…",
   "autonomous_generation_version": "…", "impact_rule_version": "…",
   "generation": {"baseline": {"phases": 7, "activities": 918}, "revised": {"phases": 9, "activities": 1188}},
   "counts": {"unique_affected_activities": 329, "attribution_records": 13446, "direct": 956, "potential": 4021, "engineering_reassessment": 8469, "unresolved": 0, "new_phases": 2, "removed_phases": 0, "total": 13446, "affected_phases": 4},
   "qualification_status": "untimed_impact_requires_engineering_review", "qualification": {…},
   "resources": {"phases": "/api/v1/impact/<assessment_id>/phases?a=…&b=…&project=…", "activities": "…", "dependencies": "…", "interfaces": "…", "readiness": "…", "export": "…"},
   "resources_require_header": {"X-PMI-Workspace": "<workspace_id>"}}}
```
On failure: `"error": {"code": "...", "http_status": 422, "message": "..."}` (see error table).

### Identifiers
- `project_key`: connector project. `workspace_id`: isolation key of that project's assessments.
- `revision_id`: `REV-nnnn` per project, plus the file `sha256`.
- **Generation identifiers:** `assessment_id` (one per completed analysis), `baseline_graph_sha256` and `revised_graph_sha256` (hashes of the generated construction graphs), `autonomous_generation_version`. `project_id` is derived by the application from the compared pair and **changes with each revision**; use `project_key` as the stable key.
- A revision must be comparable with the baseline: the application's existing rules require the same supported IFC schema and, for uploaded models, a shared IFC project identity (`IfcProject` GlobalId). Otherwise the operation fails with 422 `analysis_rejected` and the revision does not become active. Tested: a V1 (IFC4) baseline with a different-schema model failed with "Choose two IFC files with the same supported schema." The GlobalId rule is inherited from the existing server and was not separately exercised here.

### Reading results
Use the existing endpoint with the header `X-PMI-Workspace: <workspace_id>`: `GET /api/v1/impact/{assessment_id}/{resource}?a={baseline_sha256}&b={revised_sha256}&project={project_id}` for `phases`, `activities`, `dependencies`, `interfaces`, `paths`, `risks`, `readiness`, `mitigation`, `export` (the full URLs are in `result.resources`). A newer revision supersedes the earlier assessment in the workspace (earlier `assessment_id` then returns 404 or 409).

### Browser workspace
`http://127.0.0.1:<port>/?connector=<project_key>` (also in `links.browser_workspace`). The page waits (up to 80 s) for the first active revision, fetches the stored baseline and active revision, verifies their SHA-256 values, places them in the normal Original/Revised IFC inputs and submits the normal "Analyze revisions" form. The result is therefore generated by the ordinary application workflow, not injected. Reload the URL after a new revision to show it.

## Error codes
Every connector error is JSON `{"error": "<message>", "code": "<code>", "context": {…}}`.
| HTTP | `code` | Meaning |
|---|---|---|
| 400 | `invalid_project_key` / `invalid_json` / `invalid_content_type` / `invalid_file_name` / `incomplete_upload` | Malformed request |
| 404 | `unknown_project` / `unknown_operation` / `unknown_model` / `no_active_revision` / `unknown_route` | Not found (also any request with a wrong `Host` or `Origin`, without a code) |
| 409 | `baseline_missing` / `baseline_locked` / `revision_in_progress` | Wrong state |
| 413 | `invalid_size` | Body empty or over 12 MiB |
| 422 | `invalid_name` / `invalid_external_id` / `not_ifc_step` | Invalid field or not an IFC file |
| 429 | `project_limit` (20) / `revision_limit` (25 per project) / `service_busy` (operation) | Limits; one analysis runs at a time |
Operation failures (`status: "failed"`): `analysis_rejected` (422 or 409: the models could not be assessed, for example different IFC projects), `analysis_timeout` (408), `workspace_unavailable` (503), `analysis_error`, `service_busy` (429).

## Exact working Python example
`rhino_connector_example.py` in this directory (standard library only):
```
cd outputs\pmi_dec03_live_inference
..\..\.venv\Scripts\python.exe -B rhino_connector_example.py --port 8797 ^
  --baseline "C:\Users\Chloe\Desktop\PMI_Multistorey_Deliverables\PMI_Multistorey_V1.ifc" ^
  --revision "C:\Users\Chloe\Desktop\PMI_Multistorey_Deliverables\PMI_Multistorey_V2.ifc" ^
  --revision "C:\Users\Chloe\Desktop\PMI_Multistorey_Deliverables\PMI_Multistorey_V3.ifc"
```
Core of the three calls:
```python
import json, urllib.parse, urllib.request
base = "http://127.0.0.1:8797"
def call(method, path, body=None, headers=None):
    req = urllib.request.Request(base + path, data=body, method=method, headers=headers or {})
    with urllib.request.urlopen(req, timeout=300) as r: return r.status, json.loads(r.read())
_, project = call("POST", "/api/v1/connector/projects", json.dumps({"name": "Rhino doc"}).encode(), {"Content-Type": "application/json"})
key = project["project_key"]
hdr = lambda name: {"Content-Type": "application/octet-stream", "X-File-Name": urllib.parse.quote(name)}
call("POST", f"/api/v1/connector/projects/{key}/baseline", open("V1.ifc", "rb").read(), hdr("V1.ifc"))
_, op = call("POST", f"/api/v1/connector/projects/{key}/revisions", open("V2.ifc", "rb").read(), hdr("V2.ifc"))
# poll op["poll_url"] until status is "succeeded" or "failed"
```
Observed on the multistorey models (not a validation result): REV-0001 (V1 to V2) 918 and 918 activities; REV-0002 (V1 to V3) 918 and 1,188 activities, 2 new phases.

## Limits and notes
- The project registry and operation list are **in memory**: they are lost when the server restarts. Stored IFC copies stay in `connector_state/` (runtime folder, not part of the release fingerprint); re-register after a restart.
- The server analyses one model pair at a time; the browser retries on 429.
- Not provided by this adapter: authentication (loopback only), speckle or geometry streaming, partial/mesh submission, scheduling, cost or estimation, deletion of projects.
- Rhino must export IFC (IFC2X3 or IFC4) for the baseline and each revision; the connector contract does not convert Rhino geometry.
