"""Jury-plus tests: neural-network inference trace (numerical equivalence, dimensions, weight identity, binding, refusal policy)."""
import json, unittest
import numpy as np
import test_live_inference as base
from test_live_inference import GOOD

REV = {**GOOD, "BuiltArea": 27000, "TowerFlr": 18}


class Trace(base.Api):
    def tr(self, inputs=GOOD, **kw):
        return self.post(inputs=inputs, include_trace=True, **kw)

    def net(self):
        s, n = self.call("GET", "/api/v1/prediction/duration/network"); self.assertEqual(s, 200); return n

    def numpy_reference(self, net, inputs):
        """Independent float64 re-implementation from the weights served by the API (no torch)."""
        p = net["preprocessing"]; x = (np.array([inputs[f] for f in net["features"]], float) - p["scaler_mean"]) / p["scaler_scale"]
        stages = [x]
        for L in net["layers"]:
            z = np.array(L["weights"]) @ stages[-1] + np.array(L["bias"]); stages.append(np.maximum(z, 0) if L["activation"] == "ReLU" else z)
        return stages, float(stages[-1][0] * p["target_scale"] + p["target_mean"])

    def test_architecture_and_parameter_count_from_the_checkpoint(self):
        n = self.net()
        self.assertEqual([(L["in"], L["out"]) for L in n["layers"]], [(9, 16), (16, 8), (8, 1)])
        self.assertEqual([L["activation"] for L in n["layers"]], ["ReLU", "ReLU", "linear"])
        self.assertEqual(n["parameter_count"], 305); self.assertEqual(sum(len(L["weights"]) * len(L["weights"][0]) + len(L["bias"]) for L in n["layers"]), 305)
        self.assertEqual(len(n["layers"][0]["weights"]), 16); self.assertEqual(len(n["layers"][0]["weights"][0]), 9)

    def test_weights_identical_to_the_verified_checkpoint(self):
        import prediction_api as pa, torch
        n = self.net(); lin = [m for m in pa.MODEL.model if isinstance(m, torch.nn.Linear)]
        for L, m in zip(n["layers"], lin):
            self.assertEqual(L["weights"], m.weight.tolist()); self.assertEqual(L["bias"], m.bias.tolist())
        self.assertEqual(n["weights_sha256"], pa.MODEL.c["artifact_sha256"]["model.pt"])

    def test_trace_numerically_equivalent_to_independent_reference(self):
        n = self.net(); s, r = self.tr(); self.assertEqual(s, 200); t = r["trace"]
        stages, pred = self.numpy_reference(n, GOOD)
        self.assertLess(abs(pred - r["prediction"]), 1e-3)
        self.assertLess(np.abs(np.array(t["scaled_input"]) - stages[0]).max(), 1e-5)
        for k, L in enumerate(t["layers"]):
            self.assertLess(np.abs(np.array(L["post"]) - stages[k + 1]).max(), 1e-4, k)
            self.assertEqual((len(L["pre"]), len(L["post"])), ((16, 16), (8, 8), (1, 1))[k])
            if L["activation"] == "ReLU":
                self.assertTrue(np.allclose(np.maximum(0, L["pre"]), L["post"]))
        self.assertLess(abs(t["layers"][-1]["post"][0] * n["preprocessing"]["target_scale"] + n["preprocessing"]["target_mean"] - r["prediction"]), 1e-3)

    def test_trace_prediction_equals_plain_prediction(self):
        _, a = self.tr(); _, b = self.post(); self.assertEqual(a["prediction"], b["prediction"]); self.assertNotIn("trace", b)

    def test_trace_is_bound_to_request_model_project_revision_and_inputs(self):
        _, a = self.tr(GOOD, project_id="PX", revision_id="baseline:aaaa"); _, b = self.tr(REV, project_id="PX", revision_id="revised:bbbb")
        for r, rev in ((a, "baseline:aaaa"), (b, "revised:bbbb")):
            self.assertEqual(r["trace"]["bound_to"], {"request_id": r["request_id"], "project_id": "PX", "revision_id": rev, "input_sha256": r["input_sha256"], "weights_sha256": r["model"]["weights_sha256"]})
        self.assertNotEqual(a["trace"]["bound_to"]["input_sha256"], b["trace"]["bound_to"]["input_sha256"]); self.assertNotEqual(a["request_id"], b["request_id"])
        self.assertNotEqual(a["trace"]["layers"][0]["post"], b["trace"]["layers"][0]["post"])

    def test_identical_inputs_give_identical_traces(self):
        _, a = self.tr(); _, b = self.tr(); self.assertEqual(a["trace"]["layers"], b["trace"]["layers"]); self.assertEqual(a["input_sha256"], b["input_sha256"])

    def test_rejected_requests_never_carry_a_trace(self):
        for inputs in ({**GOOD, "BuiltArea": 9_000_000}, {k: v for k, v in GOOD.items() if k != "TowerHgt"}, {**GOOD, "UnitNum": -3}, {**GOOD, "AreaUnit": 5164}):
            s, r = self.tr(inputs); self.assertEqual(s, 422); self.assertNotIn("trace", r); self.assertNotIn("trace", json.dumps(r)); self.assertIsNone(r["prediction"])
        s, r = self.post(mode="historical_heldout", sl_no=12, include_trace=True); self.assertEqual(s, 422); self.assertNotIn("trace", json.dumps(r))

    def test_trace_only_when_explicitly_requested_as_true(self):
        for v in ("true", 1, None): _, r = self.post(include_trace=v); self.assertNotIn("trace", r)

    def test_trace_failure_inside_the_network_is_a_structured_500(self):
        import prediction_api as pa
        real = pa.MODEL.forward_trace
        pa.MODEL.forward_trace = lambda row: (_ for _ in ()).throw(RuntimeError("boom"))
        try: s, r = self.tr(); self.assertEqual((s, r["code"]), (500, "internal_error")); self.assertNotIn("trace", r)
        finally: pa.MODEL.forward_trace = real
        self.assertEqual(self.tr()[0], 200)

    def test_network_endpoint_is_readonly_and_503_when_unavailable(self):
        self.assertEqual(self.call("POST", "/api/v1/prediction/duration/network", {})[0] in (404, 400), True)
        import prediction_api as pa
        sm = pa.MODEL.model; pa.MODEL.model = None; pa.MODEL.error = {"code": "model_unavailable", "message": "x"}
        try: self.assertEqual(self.call("GET", "/api/v1/prediction/duration/network")[0], 503)
        finally: pa.MODEL.model = sm; pa.MODEL.error = None


if __name__ == "__main__":
    unittest.main()
