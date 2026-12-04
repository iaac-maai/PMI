# December 2 | Transfer to Claude Code

The coordinator assigned autonomous construction phase generation and its frontend integration to Claude Code. Codex has stopped intensive implementation and is reserved for critical troubleshooting and technical review. Branch `development/pmi-autonomous`, HEAD `5e6efccf5e4bf75ccb822b405a26b6743c093f5c`. Index empty.

The [integrated jury release](../FINAL_HANDOVER.md), its 65 targeted test results, [launcher](../launch_demo.py), [rehearsal](../option_a_final/receipt.json) and [offline ZIP](../PMI_December_3_Integrated_Offline.zip) are preserved. Launcher SHA-256 `79724b6803a935c2ba7c604beea263f335f924dbd8c4e250e7a25f1bfa337bb8`. ZIP SHA-256 `582593665910ac8a1a491c63e4d9b0c169765a5fbbda31993ee64371a9a257c5`.

## Latest service contracts

The jury release still runs on **8782** using the original launcher. The separate Phase II backend runs on **8783**. Both verify R0 on **8765**. The Phase II `launch.py --check-only` check passed with the existing authenticated R0, and the owned Phase II service shut down gracefully. An all-services cold start was not exercised because the pre-existing R0 was left running.

| Route | Contract and evidence |
|---|---|
| `POST /analyze` and `POST /api/v1/compare` | Native IFC2X3 or IFC4, same supported schema on each side. Body is four unsigned big-endian bytes of original length, then original and revised bytes. Use `application/octet-stream` and URI-encoded `X-Original-Name` / `X-Revised-Name`. Returns rows, meshes, counts, timing and paired source-bound contexts. |
| `GET /api/v1/projects/s4/{V1,V2}/{engineering,dependencies,readiness,geometry,comparison}` | Existing revision-bound components. Element lookup is `.../elements/{GlobalId}`. Use exact case-sensitive GlobalIds. Only the exact registered S4 pair can link the engineering evidence. |
| `GET /api/v2/projects/s4/{V1,V2}/workspace` | `pmi-phase-ii-snapshot/1` with `context`, `snapshot_sha256`, and `data.engineering`, `data.dependency_preview`, `data.readiness`. Optional `X-PMI-Source-Sha256` refuses stale pins with 412. `.../elements/{GlobalId}` binds element and revision. |
| `GET /api/v2/projects/s4/{V1,V2}/{qualification,impact}` | Qualification matrix and pair impact implementations are present. They still need focused route and calculation regressions. |
| `GET /api/v2/research` and `GET /api/v2/binding.mjs` | Current C02 status and optional client. Official results and authorization remain pending. The client cancels and drops stale requests after revision changes. Actual browser calls verified V2 context, element identity and research status. Claude still owns binding these responses to the panels. |
| `GET /planning-status` | Authenticated R0 URL is supplied only after validating the registered origin, exact schedule digest, 88 pending approvals, three meshes/packages, 21 activities and the 14,850-minute objective and bound. The 20,295-minute controlled fallback remains separate. |

[Phase II service](service_v2.py) SHA-256 `472ca04827dd530cafb8e9bbd06920789b2b4ea6279600cb199a986e1522a90c`. [Binding helper](binding.mjs) SHA-256 `3ee381a351878e45462e4d0d642ced8623d959f2870a0471903567a1a1b7f65d`. The client abort suppression was added in the server after the browser rehearsal to handle an expected disconnect. That final change has not been rerun in a browser.

## Reusable modules and integration boundaries

| Layer | Reuse |
|---|---|
| IFC and identity | [Isolated IFC4/IFC2X3 worker](../ifc/native_compare.py), protected `pmi_core/adapters/ifc.py` read-only, `pmi_core/bim/geometry_qualified.py` for validated IFC4 geometry/contact qualification. Keep authored column changes, computational beam trims and slab metadata distinct. |
| Engineering inputs | [Normalized evidence and builder](../03_ENGINEERING_CONTRACT.md), [engineering evidence JSON](../engineering/evidence.json), `pmi_core/construction/engineering_input.py`, `engineering_addendum.py` and `workbook_v5.py`. Use the source fingerprint and exact revision at every join. |
| Untimed activity generation | `pmi_core/construction/multistorey.py::qualify_multistorey` yields quantity-bound activity packages, resource/readiness records and unresolved inputs. `pmi_core/construction/dependencies.py::package_dependencies` handles local package ordering. [Existing planning contract](../05_PLANNING_INTEGRATION.md) |
| Dependency translation | [Isolated translator](../engineering/dependency.py), [typed preview](../engineering/dependency_preview.json), [review and promotion gates](../04_DEPENDENCY_CORRECTION_CANDIDATE.md). It derives 36 exact directed links, 24 vertical supersessions and 16/16 transitive horizontal bounds. The production graph remains 0/16. Joint preparation and inspection are symbolic obligations and emit zero executable edges. |
| Controlled generic planning | [Synthetic integration runner](synthetic_integration.py) checked typed-link equivalence on the independent seven-element fixture, then ran its two existing registered tests through estimation, CPM, CP-SAT, IFC4D and linked browser handoff. Both passed. It did not replace the registered input or schedule S4. [Receipt](synthetic_receipt.json) |

## Ownership and unfinished work

Claude owns the new autonomous phase-generation candidate and its frontend integration. Existing Option A files under `outputs/dec03_uiux_option_a/` remain Claude-owned. Codex did not edit them. This checkpoint makes the backend contract and client available from the shared checkout. The Stage 5.4c recovery [procedure](../01_INTEGRITY_RECOVERY.md) remains with the coordinator and authorized verifier. Fresh provenance reproduced 6/9. Combined integrity remains blocked. [Fresh read-only receipt](integrity_receipt.json)

The [actual Phase II browser receipt](rehearsal/receipt.json) records landing navigation, real IFC4 upload, pointer and keyboard selection, Fit Model, all four workspaces, stale-response rejection, API element identity, authenticated R0 at 0 active / 21 completed and an injected unavailable response. Claude's Engineering and AI panels still need final API binding. Qualification and impact files exist but need independent verification and targeted regressions. The Phase II reviewer packet, updated presentation and replacement offline ZIP were not produced before the transfer. Keep the existing jury release for use.

No Codex tests or temporary listeners are intentionally left running. Existing Claude and user processes were left alone. No promotion, S4 estimate, S4 scheduling, protected write, commit or push occurred. Scientific training remains paused, O6 and deferred smoke remain unauthorized, D13 is active and all 88 engineering approvals are pending.
