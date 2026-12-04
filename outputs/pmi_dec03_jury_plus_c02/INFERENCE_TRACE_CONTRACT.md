# Inference trace contract

- Request: `POST /api/v1/prediction/duration` with `include_trace: true` (strictly boolean true). Any other value returns no trace.
- A trace is returned only for an accepted (HTTP 200, executed, numeric) request. 422/400/404/503/500 responses never carry a trace.
- One `forward_trace` pass produces both the prediction and the per-layer pre/post activations (float32, same pass), so the trace cannot disagree with the prediction.
- `trace.bound_to = {request_id, project_id, revision_id, input_sha256, weights_sha256}`. The UI refuses a trace not bound to its own response or to the loaded weights.
- `GET /api/v1/prediction/network` returns the actual weights and biases (9→16→8→1, ReLU, 305 parameters) and `weights_sha256` `67eecf4e…95632c`; read-only; 503 if the model is unavailable.
- R1 policy is unchanged: 200 only for an executed numeric prediction; 422 `invalid_inputs` / `out_of_domain` otherwise; archived values are never substituted.
