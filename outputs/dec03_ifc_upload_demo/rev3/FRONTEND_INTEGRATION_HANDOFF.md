# For Claude | PMI frontend and service handoff

1 December 2026. Development branch `development/pmi-autonomous`, HEAD `5e6efccf5e4bf75ccb822b405a26b6743c093f5c`. User assignment makes Claude the UI/UX and creative frontend lead. Codex is handing off the presentation layer and retaining startup, service readiness, authenticated R0 connectivity, IFC analysis contracts, integration and functional regression.

## File ownership

| Area | Owner and working boundary |
|---|---|
| Current REV3 reference | Snapshot under `outputs/dec03_ifc_upload_demo/rev3/`. Preserve `index.html`, `app.js`, `style.css` and the existing candidates. A separate frontend candidate is proposed so the launcher can still serve the known reference. Claude owns the candidate HTML, JavaScript, CSS, visual assets and presentation-layer tests. Confirm the candidate path and asset list before integration. Codex has frozen its frontend edits. |
| Service integration | Codex owns `rev3/start.py`, `rev3/services.py`, `rev3/workspace_server.py`, service and functional integration tests and their documentation. Coordinate additions to the static route map or changes to API contracts with Codex. The current static map serves the three REV3 files directly. |
| IFC upload and result contract | Codex owns the isolated `server.py` and `compare_ifc.py` in the parent folder. Keep the existing comparator and engineering gate for the jury route. Frontend contracts below are already used by the preserved browser rehearsal. |
| Authenticated planning and research | Frozen R0 module and resources are read-only. Embed or open the authenticated planning viewer as a separate loopback service. The AI workspace displays research design and approved evidence only. Frozen C02, launcher revision 2 and protected S4 components stay outside this frontend work. |
| Presentation, portable evidence and defects | Codex maintains versioned outputs. Preserve the existing [REV3 architecture deck](PMI_December_3_Jury_REV3_Architecture.pptx) and [portable ZIP](PMI_December_3_REV3_Offline_Architecture.zip). Ahmed retains responsibility for S1/S5's removal defect. [Impact assessment](ahmed_intake/IMPACT.md) |

Reference SHA-256 values:

| File | SHA-256 |
|---|---|
| `rev3/index.html` | `47095fb1dfa9ed1276b7b8e7476fb08f6a0152d800c2577fd5ee8bc9b801d024` |
| `rev3/app.js` | `619cadcf6afd317de1c5a5b577bcba8a30cfd85723108166a01ad6c03889a69b` |
| `rev3/style.css` | `fcdfde57efaeec64c817100fe2522e888a05d18e8f5fd5bc5d1e34ebe957c0df` |
| `compare_ifc.py` | `0af6331ec28868d6f06900add9997a1dd1085e563aa4b3596da646f34a57170f` |

## Launcher and route contracts

Run from the repository root in an approved live rehearsal window:

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\dec03_ifc_upload_demo\rev3\start.py
```

The launcher verifies the registered IFC and schedule bytes, uses or starts authenticated five-minute R0 on **8765**, checks its readiness and opens Model Intelligence on **8780** or **8781**. Open the printed address. Keep all Model Intelligence API and asset requests relative so both ports work. The server binds to IPv4 loopback and checks exact local Host and same-origin requests. A detached browser frontend on another port needs an explicitly reviewed integration route.

| Endpoint | Contract |
|---|---|
| `GET /health` | HTTP 200 and `{"service":"pmi-model-intelligence-rev3"}`. Used by the supervisor. |
| `GET /planning-status` | HTTP 200 with `{ready,message,url?}`. Show the returned message. Embed or link `http://127.0.0.1:8765/` only on a positive verified reply with that URL. Treat network or invalid replies as unavailable and expose a retry. |
| Planning service on port 8765, `GET /data.json` | Supervisor validates the registered five-minute origin string, schedule digest, exact proof, 88 pending approvals, three meshes/packages and 21 activities. Registered objective and bound are both 14,850 elapsed minutes. Use the existing viewer at `/` to retain its data and behavior. The separately launched controlled fallback remains a different fixture. |
| `GET /plotly.js` | Installed local Plotly 7.1.0 browser bundle. No external CDN is needed. |
| `GET /ai-design.png` | Existing research-design diagram. Explain the analysis design and pending official results. |
| `POST /analyze` | Same-origin IFC upload and comparison. See below. |

The startup supervisor owns its shutdown endpoint. Frontend code should use Clear and Reset for interaction state.

## Upload and result data

`POST /analyze` uses `application/octet-stream`. Set `X-Original-Name` and `X-Revised-Name` to `encodeURIComponent(file.name)`. Construct a Blob of four bytes of unsigned big-endian original file length, followed by the original IFC bytes, then the revised IFC bytes. Each file must be a nonempty `.ifc` up to 12 MiB. The route accepts IFC2X3 and processes one analysis at a time. It returns 400 for bad request/filenames, 413 for limits, 422 for rejected IFC/worker failure, 429 when busy and 408 when the worker times out. Errors are JSON with an `error` message. Abort stale fetches and suppress stale results after Clear. The worker may finish after a client abort, so retain the busy response and retry behavior.

- `original` and `revised` contain file name, byte count, detected schema, SHA-256, parser diagnostics, classes, element count, triangle count, geometry failure count and timings. `counts` and `channel_counts` are sparse maps. Absent keys count as zero.
- `rows` contains exact, case-sensitive `global_id`, IFC class, category, old and new names, values per side, changed field groups, diagnostic channels, confidence and potential engineering review. IDs can contain dollar signs and case-distinct values. Use text content or escaped selectors. Categories are `modified`, `unresolved`, `added`, `removed`, `metadata_only` and `unchanged`. A modified row can still have partial diagnostics.
- `changes` maps each channel to rows with `field`, `original` and `revised`, plus optional `difference` and `percent`. Keep authored quantities, computed geometry and material associations separate. `evidence_sources` and `limitations` supply labels and caveats.
- `meshes.original` and `meshes.revised` map the exact GlobalId to world-space metre vertex triplets and zero-based triangle index triplets. Missing mesh entries are expected for unresolved geometry. A removed row stays accessible through the original-side mesh and evidence. Export can omit the mesh payload while preserving rows, diagnostics and timing.
- Preserve `scope: hypothetical_fixture_only`, `real_project_eligible: false` and the engineering qualification gate. No upload is routed into scheduling. The existing [primary JSON](../rehearsal_final/primary_comparison.json) and [negative JSON](../rehearsal_final/negative_comparison.json) are stable recorded evidence. They omit meshes because the UI export omits them.

## Reusable viewer behavior

The reference `app.js` contains `traces` (Plotly `mesh3d` per element, GlobalId in trace metadata), `framing` (bounded scene axes and camera), `draw` (filtering and orbit/pan/zoom), `choose` (table and mesh selection), `detail` (authored/computed evidence) and `checkPlanning` (status and frame). Reuse trace metadata for picking and retain the pointer-distance check that distinguishes selection from orbit. The selection and category colour key includes a separate selected colour. The unresolved table category stays usable without geometry. Fit Model reframes the currently visible set. Use the previous confirmed behavioral endpoints before adding new renderer dependencies.

## Integration verification

Five startup and readiness tests passed on this handoff. The read-only probe confirmed authenticated R0 on 8765 without regenerating geometry. REV3's prior lightweight navigation and framing checks passed with mocked state. Live dual-server startup and the new visual candidate's geometry and browser rehearsal remain to be verified in the coordinated execution window.

For functional acceptance, run one positive IFC V1/V3 upload and one byte-identical negative, validate both directions of table/mesh selection, an unresolved row, Clear and reupload, operation with R0 stopped and restored, available Model/Planning/AI navigation, and the separately labelled offline route. The manual preserved comparison was 14 modified, 251 unchanged and three unresolved in 15.32 seconds. There were 12 geometry changes and 265 successful geometries per version.

D13 remains active, all 88 approvals are pending and working-tree provenance remains 6/9. Combined baseline verification and integrity remain blocked. Scientific training stays paused.
