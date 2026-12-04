# Construction Impact API v1

The service listens at `127.0.0.1:8784`. Requests must use the exact local origin. Existing `/api/v1/compare`, `/api/v1/construction/*`, engineering and controlled R0 readiness routes are delegated to their preserved implementations. Impact routes accept and serve only untimed hypothetical assessment evidence.

## Generate

`POST /api/v1/impact/assess` accepts `application/octet-stream`. The body is a four-byte unsigned big-endian baseline length, then baseline IFC bytes, then revised IFC bytes. Each file is limited to 12 MiB. Headers `X-Original-Name` and `X-Revised-Name` carry URL-encoded valid IFC filenames. The optional JSON `{"registered":"s4"}` requests the byte-verified registration pair.

`X-PMI-Workspace` identifies a browser upload workspace. The browser sends `X-PMI-Upload-Sequence`, a monotonic integer shared by the compare request and its follow-up assess request. A newer upload replaces access to the prior assessment. The server issues a distinct workspace when the caller omits one. Both request paths validate fingerprints and the isolated analysis runs on the uploaded bytes. Tests can pass the same bytes twice and get a zero-impact result with separate pre-existing readiness warnings.

The response is `{context, data}`. `context` records workspace and assessment IDs, both model and graph hashes, project and revision IDs, autonomous generation, impact rules and exact-bound engineering evidence versions, qualification and D13 status. The immediate response includes `data.generations.baseline` and `.revised`, each with the generated graph, element assignments and uploaded meshes. Evidence export omits the mesh payloads.

## Retrieve and export

`GET /api/v1/impact/{assessment_id}/{resource}?a={baseline_sha256}&b={revised_sha256}&project={project_id}` requires the matching `X-PMI-Workspace` header. Resources are `phases`, `activities`, `dependencies`, `interfaces`, `paths`, `risks`, `readiness`, `mitigation` and `export`. Resources retain their full context envelope. Unknown workspaces and superseded tokens return 404. Mismatched pairs and stale epochs return 409. Compute contention returns 429. Unauthorized timed routes return 404.

`data.impacts[].source_record_id` resolves to the exact trigger in `data.source_records`. An impact carries its class and rule, elements, activities, phases, original and revised values where applicable, qualification, review action, missing evidence and a path when available. Resolve compact edge rows against `data.path_edge_records[path.revision][edge.id]` for the complete original dependency evidence. `activities`, `paths` and `mitigation` resources carry their referenced source records. `export` includes phase classifications, graph changes, readiness, risk categories, catalogs, and rule-based review actions.

`data.graph_sources` identifies the three S4 graph inputs individually. `joint_coverage` separates endpoint reachability, direct bounds, operation identity, pair-level paths, ambiguity and interface-specific chains. `autonomous_validation_evidence` binds Claude's archived predicates when both the registered model hash and actual generated output hash match. An engineering match is evidence of matching declared endpoints and retains pending status.

## Impact semantics

Removed and new phases are displayed first in the status precedence, followed by direct, engineering reassessment, downstream, unresolved, then no identified impact. The full status list is preserved. No identified impact indicates the analysis has identified no qualifying revision effect; any incomplete graph coverage remains visible separately. Identical bytes produce zero new impacts while readiness preserves existing unresolved obligations.

Propagation follows declared candidate edge classes for specific architectural or engineering triggers, with a ten-edge search limit. Quantity changes on their own do not seed propagation. Hazard categories report identified, potential, review required, not assessed or no identified impact. The system leaves programme, cost and environmental predictions unassessed. Mitigation records document review actions, missing inputs and responsible disciplines, with approvals pending.

[Future qualified interfaces](FUTURE_QUALIFIED_INTERFACES.md)
