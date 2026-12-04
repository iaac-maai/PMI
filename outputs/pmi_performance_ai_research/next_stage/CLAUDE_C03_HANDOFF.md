# C03 computational handoff

The integration reference is `pmi.compute/1` for jobs and caching, and `pmi.predict/1` for prediction results. Both keep C03's computation provider model-independent. This handoff is saved in the shared workspace. The active C03 candidate was inspected read-only and was not edited.

| Module | Reuse decision |
|---|---|
| `../optimization.py` | `CacheKey`, `JobQueue` and `evaluate_alternatives` can be used unchanged for isolated local execution. Wrap the queue. Its raw Future exposes shared work and its cache has no project policy of its own. |
| `interfaces.py` | `Context`, `operation_key` and `ProjectJobs` can be used unchanged as a local reference with a server-provided context check. Delivery needs authorization binding, byte serialization, receipt retention, multi-process and restart review, and explicit error mapping. |
| `../prediction_contract.py` | Reuse immutable Feature, Request and Result envelope unchanged in research. Request authorization, supported domains, feature availability, input schema and uncertainty calibration are provider policy. Use null and a reason if unavailable. |
| `spatial.py` | Research-only. Its indexed contact and adjacency reuse passed exact box-fixture recomputation. Verify mixed geometry, global placements, precision, material semantics, activities and project isolation independently before any general IFC integration. |
| `inference_backend` | Reuse the conservative decision function for a measured provider context. The prior calibration is synthetic. Measure the actual model, workload, transfers, queue delay and resource pressure before enabling CUDA dispatch for the live service. |
| Training and model experiments | No production integration. The GraphSAGE and temporal work is synthetic function and performance verification. |

## Caching

`operation_key(operation, context, ordered_source_sha256, config, units=..., engine=..., schema=..., model_sha256=..., preprocessing_sha256=...)` returns a typed key. `config` is canonical JSON with no NaN or Infinity. `engine` must identify a reviewed build and policy, including geometry tolerance, extraction semantics and output schema. Bind each source with a verified digest. Preserve the order of baseline and revision. A model hash and preprocessing hash must be supplied together. Context project and authorization epoch namespace the cache. Validate caller and current revision epoch before submit and again before result delivery. A host should rotate the authorization epoch when entitlements change.

Use separate operations for geometry, deterministic alternatives and ranking. Alternative evaluation keys bind ordered IFC hashes, canonical qualified inputs, approved assumptions and feasibility constraints that actually change computation. Changing weights alone reuses only the deterministic alternative outputs for the same scope. Stakeholder weights, normalization anchors, objective coverage and presentation policy belong in the ranking key. Stage-level business data, recipient context and generated IDs must not leak into a shared result. Pin response bytes with their SHA-256.

## Jobs

`ProjectJobs(check_context, workers=2, pending=4, max_receipts=128)` is a bounded in-memory provider. The host supplies an authenticated principal and current active project/revision context. `submit` may coalesce work within the same cache namespace and returns an opaque observer ID. `inspect` exposes queued, running, ready, failed or cancelled. Ready has immutable bytes and SHA-256. Permission checks run at every read. Unknown or foreign observer IDs return the same lookup error. Revision switches make old handles inaccessible even when computations finish. `cancel` detaches one observer without killing work shared by others. `forget` retires the handle. Application code must enforce size limits, timeout policy, idempotency receipts, explicit TTL and cancellation semantics before networking. No service is running from this package.

## Prediction

Expose only provider-approved predictions. Use an explicit model ID and SHA-256, feature schema, ordered features and origins, preprocessing SHA-256, target, unit, domain, revision SHA-256, project and optional cutoff. Withhold on missing data, ambiguity or unsupported scope. A numeric prediction requires a supported input profile. Any interval requires independent calibration evidence. Never convert inferred results into construction schedules, qualified costs or automatic recommendations. The IFC fixture probe deliberately returns unavailable because its declared geometry cannot establish the registered MLP descriptors.

The host should retain reasons and fingerprints when recording a result. Network routes and persistent job execution remain proposals. D13 and the 88 pending engineering approvals are enforced outside the reference implementation.
