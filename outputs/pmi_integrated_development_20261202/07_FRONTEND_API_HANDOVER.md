# For Claude | December 2 service contract

Claude's Option A assets appeared under `outputs/dec03_uiux_option_a/` during integration. The additive server reads those files without modifying them. Claude owns the presentation-layer files. Codex owns `service.py`, `launch_demo.py`, `contracts.py` and integration tests. The preserved REV3 app and previous port 8780/8781 launcher remain available. The new launcher accepts `--ui rev3` for the older interface.

Run from the development root:

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\pmi_integrated_development_20261202\launch_demo.py
```

The candidate opens **http://127.0.0.1:8782/** and authenticates or starts the exact R0 viewer on **8765**. The separate controlled fallback remains a separate operator choice. Use same-origin requests. Keep existing Plotly linkage, exact case-sensitive GlobalIds, unresolved evidence rows and the upload gate. Both existing frontends still label inputs IFC2X3 in the initial prompt. The API supports native IFC4 and IFC2X3 and reports detected schemas. Claude owns that label correction. See the [earlier reusable viewer handoff](../dec03_ifc_upload_demo/rev3/FRONTEND_INTEGRATION_HANDOFF.md).

| Method and route | Response |
|---|---|
| GET `/health` | Startup identity `pmi-integrated-jury-v1`. |
| GET `/api/v1/projects` | Explicit registered namespaces with version and source pins. `s4`, `external-ifc2x3`, `r0-reference`. |
| POST `/api/v1/compare` or `/analyze` | Browser-compatible result with file summaries, counts, rows and both mesh maps. Added `contexts.original`, `contexts.revised` and `can_link_registered_engineering`. Mesh coordinates are world metres and faces are zero-based triples. |
| GET `/api/v1/projects/s4/{V1,V2}/geometry` | Recorded mesh map for one registered revision. |
| GET `/api/v1/projects/s4/{V1,V2}/comparison` | Recorded V1/V2 pair evidence without meshes. Each side carries its context. |
| GET `/api/v1/projects/s4/{V1,V2}/engineering` | Revision-bound quantities, activities, source references, dependencies and pending inputs. |
| GET `/api/v1/projects/s4/{V1,V2}/elements/{GlobalId}` | One source-bound engineering row in the requested revision. |
| GET `/api/v1/projects/s4/{V1,V2}/dependencies` | Disposable graph and ordering evidence, separate from the current executable state. |
| GET `/api/v1/projects/s4/{V1,V2}/readiness` | Qualification state and reasons. No schedule payload. |
| GET `/api/v1/projects/r0-reference/5-minute/planning` | Authenticated R0 URL if the readiness probe accepts it. |
| GET `/api/v1/research` | C02, O4 scratch evidence, deferred smoke and pending official results. No results payload. |

JSON resources use `{context,data}`. Context records project, revision, source digest, evidence version, service readiness, qualification and limitations. Discovery and research have null model fingerprints because neither is a model revision. Successful compare preserves the prior result shape and adds paired contexts. Known pair IDs derive from independently rehashed upload bytes. Other pairs receive a deterministic pair identifier displayed as architecture-only. The registered engineering link is present only for the S4 byte pair. Unrelated or mixed-schema models must never inherit fixed-project evidence.

Upload binary framing is four unsigned big-endian bytes of original length followed by both IFC byte streams. Use `Content-Type: application/octet-stream` and URL-encoded `X-Original-Name` / `X-Revised-Name`. Per-file limit 12 MiB. A malformed request returns 400 or 413, rejected model 422, busy 429, timeout 408 and missing evidence 503. Unknown cross-project routes return 404. Show status and retry rather than continuing with stale results. Frontend export may omit meshes while preserving report and paired contexts.

The normalized [API envelope schema](api_schema.json), [readiness example](example_readiness.json) and [full comparison export](ifc/evidence/s4_native_comparison.json) are ready to consume. Option A's Model and Planning tabs already use the live service, and the browser rehearsal verified both. Engineering continues to render the existing labelled static summary and the AI tab continues its existing research design. Their versioned endpoints are ready for Claude's binding.

**Jury UI issue for Claude.** After a successful S4 IFC4 upload on Edge at 1500 × 1050, C04's button (`0FdNrAFPL18BaX$wvtF$nG`) resolved and was visible. Playwright's pointer click scrolled it underneath the sticky Element header, which intercepted input. Focus the row button and press Enter. That selected the row and highlighted its mesh in the actual rehearsal. Review scroll padding or the sticky header's hit area in the owning frontend. The browser test intentionally uses the keyboard route when serving Option A. [Rehearsal receipt](option_a_final/receipt.json)
