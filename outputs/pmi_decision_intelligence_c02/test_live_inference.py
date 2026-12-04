"""Live-inference tests (unittest). Direct model tests need no server; API tests start an in-process loopback server on a free port.
Run from outputs/pmi_dec03_live_inference with the repository .venv:  ..\\..\\.venv\\Scripts\\python.exe -B -m unittest test_live_inference"""
import http.client, json, shutil, sys, tempfile, threading, unittest
import os
from pathlib import Path
os.environ.setdefault("PMI_DI2_MEMORY_DIR", tempfile.mkdtemp(prefix="pmi-test-memory-"))   # tests never touch the real project memory
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import numpy as np
import torch
from inference.duration_mlp import DurationModel, Unavailable, make_model

GOOD = {"AreaSite": 9000, "BuiltArea": 25000, "TowerNum": 2, "TowerHgt": 50, "TowerFlr": 16, "BasementNum": 1, "AreaBase": 2500, "UnitNum": 150, "AreaUnit": 1800}


class DirectModel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = DurationModel()

    def test_available_and_verified(self):
        self.assertTrue(self.m.available, self.m.error)
        self.assertEqual(self.m.c["architecture"], [9, 16, 8, 1])

    def test_reproduces_archived_heldout_predictions_and_metrics(self):
        r = self.m.reproduce()
        self.assertLess(r["max_abs_prediction_difference"], r["tolerance"]["prediction_abs"])
        for k, v in r["metric_differences"].items():
            self.assertLess(v, r["tolerance"]["metric_abs"], k)
        self.assertAlmostEqual(r["metrics_recomputed"]["MAE"], 2.686, places=3)
        self.assertAlmostEqual(r["metrics_recomputed"]["R2"], 0.866, places=3)

    def test_prediction_is_a_real_forward_pass(self):
        before = self.m.forward_passes
        res, err, _ = self.m.predict(GOOD, binding={"project_id": "p", "revision_id": "r"}, provenance={}, mode="manual")
        self.assertIsNone(err)
        self.assertTrue(res["executed"])
        self.assertEqual(self.m.forward_passes, before + 1)
        self.assertFalse(self.m.model.training)
        self.assertTrue(all(not p.requires_grad for p in self.m.model.parameters()))
        # independent recomputation with a fresh network built from the same verified weights
        ckpt = torch.load(self.m.artifacts / "model.pt", map_location="cpu", weights_only=True)
        net = make_model(9); net.load_state_dict(ckpt["state_dict"]); net.eval()
        x = (np.array([[GOOD[f] for f in self.m.features]], float) - self.m.mean) / self.m.scale
        with torch.no_grad():
            expected = float(net(torch.tensor(x, dtype=torch.float32)).item()) * self.m.t_scale + self.m.t_mean
        self.assertAlmostEqual(res["prediction"], expected, places=3)

    def test_weights_actually_matter(self):
        """A randomly initialised network must give a different answer: the output is not independent of the trained weights."""
        torch.manual_seed(0)
        rnd = make_model(9).eval()
        x = (np.array([[GOOD[f] for f in self.m.features]], float) - self.m.mean) / self.m.scale
        with torch.no_grad():
            other = float(rnd(torch.tensor(x, dtype=torch.float32)).item()) * self.m.t_scale + self.m.t_mean
        res, _, _ = self.m.predict(GOOD, binding={"project_id": "p", "revision_id": "r"}, provenance={}, mode="manual")
        self.assertGreater(abs(res["prediction"] - other), 1e-3)

    def test_changed_input_runs_again(self):
        b = {"project_id": "p", "revision_id": "r"}
        a, _, _ = self.m.predict(GOOD, binding=b, provenance={}, mode="manual")
        c, _, _ = self.m.predict({**GOOD, "TowerFlr": 20, "TowerHgt": 60}, binding=b, provenance={}, mode="manual")
        d, _, _ = self.m.predict(GOOD, binding=b, provenance={}, mode="manual")
        self.assertGreater(c["forward_pass_count"], a["forward_pass_count"])
        self.assertGreater(d["forward_pass_count"], c["forward_pass_count"])  # identical input still re-executes; nothing is cached
        self.assertNotEqual(a["input_sha256"], c["input_sha256"])
        self.assertEqual(a["prediction"], d["prediction"])                     # deterministic for identical input
        self.assertNotEqual(a["request_id"], d["request_id"])

    def test_missing_and_invalid_inputs_are_rejected_without_inference(self):
        before = self.m.forward_passes
        for bad, field in (({k: v for k, v in GOOD.items() if k != "UnitNum"}, "UnitNum"), ({**GOOD, "AreaSite": None}, "AreaSite"), ({**GOOD, "AreaSite": "x"}, "AreaSite"),
                           ({**GOOD, "AreaSite": -1}, "AreaSite"), ({**GOOD, "TowerNum": 2.5}, "TowerNum"), ({**GOOD, "AreaSite": float("nan")}, "AreaSite"),
                           ({**GOOD, "AreaSite": True}, "AreaSite"), ({**GOOD, "Extra": 1}, "Extra")):
            res, err, _ = self.m.predict(bad, binding={"project_id": "p", "revision_id": "r"}, provenance={}, mode="manual")
            self.assertIsNone(res); self.assertIn(field, err)
        self.assertEqual(self.m.forward_passes, before)

    def test_out_of_domain_is_withheld(self):
        before = self.m.forward_passes
        res, err, _ = self.m.predict({**GOOD, "TowerFlr": 80, "TowerHgt": 300}, binding={"project_id": "p", "revision_id": "r"}, provenance={}, mode="manual")
        self.assertIsNone(err); self.assertFalse(res["executed"]); self.assertIsNone(res["prediction"]); self.assertEqual(res["status"], "withheld_out_of_domain")
        self.assertEqual(self.m.forward_passes, before)

    def test_unit_is_unverified_and_research_only(self):
        res, _, _ = self.m.predict(GOOD, binding={"project_id": "p", "revision_id": "r"}, provenance={}, mode="manual")
        self.assertEqual(res["unit"]["status"], "UNVERIFIED"); self.assertIn("Not a construction programme", res["research_only"])
        self.assertIn("-0.278", json.dumps(res["metrics"]))

    def _copy(self):
        d = Path(tempfile.mkdtemp(prefix="pmi-art-")); shutil.copytree(self.m.artifacts, d / "a"); return d, d / "a"

    def test_model_unavailable_behaviour(self):
        d, a = self._copy()
        try:
            (a / "model.pt").unlink()
            m = DurationModel(artifacts=a); self.assertFalse(m.available); self.assertEqual(m.error["code"], "model_unavailable")
            with self.assertRaises(Unavailable): m.forward([[1] * 9])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_tampered_weights_are_refused(self):
        d, a = self._copy()
        try:
            data = bytearray((a / "model.pt").read_bytes()); data[-20] ^= 0xFF; (a / "model.pt").write_bytes(bytes(data))
            m = DurationModel(artifacts=a); self.assertFalse(m.available); self.assertEqual(m.error["code"], "model_unavailable")
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_preprocessing_unavailable_behaviour(self):
        d, a = self._copy()
        try:
            (a / "preprocessing.joblib").unlink()
            m = DurationModel(artifacts=a); self.assertFalse(m.available); self.assertEqual(m.error["code"], "preprocessing_unavailable")
        finally:
            shutil.rmtree(d, ignore_errors=True)


class Api(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import impact_server as srv
        from http.server import ThreadingHTTPServer
        cls.srv = srv
        cls.server = srv.service.IntegrationServer(("127.0.0.1", 0), srv.Handler)
        cls.server.assessments = srv.Assessments(); cls.server.ui_mode = "option-a"; cls.server.shutdown_token = ""
        cls.port = cls.server.server_port
        cls.t = threading.Thread(target=cls.server.serve_forever, daemon=True); cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def call(self, method, path, body=None, ctype="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        c.request(method, path, body=data, headers={"Content-Type": ctype} if data is not None else {})
        r = c.getresponse(); out = json.loads(r.read() or b"{}"); c.close(); return r.status, out

    def post(self, **kw):
        body = {"project_id": "P1", "revision_id": "V1", "mode": "manual", "inputs": GOOD}; body.update(kw)
        return self.call("POST", "/api/v1/prediction/duration", body)

    def test_valid_manual_prediction_response_contract(self):
        s, r = self.post()
        self.assertEqual(s, 200); self.assertTrue(r["executed"]); self.assertEqual(r["status"], "predicted")
        for k in ("binding", "model", "inputs", "input_sha256", "domain", "prediction", "unit", "prediction_utc", "metrics", "research_only", "request_id", "forward_pass_count"):
            self.assertIn(k, r)
        self.assertEqual(r["binding"], {"project_id": "P1", "revision_id": "V1"})
        self.assertTrue(all(i["provenance"] == "user_entered" for i in r["inputs"]))
        self.assertEqual(r["unit"]["status"], "UNVERIFIED"); self.assertEqual(len(r["model"]["weights_sha256"]), 64)

    def test_historical_demo_matches_archive(self):
        s, r = self.call("POST", "/api/v1/prediction/duration", {"project_id": "demo", "revision_id": "heldout", "mode": "historical_heldout", "sl_no": 5})
        self.assertEqual(s, 200); self.assertTrue(r["executed"])
        h = r["historical_comparison"]; self.assertLess(abs(h["recomputed_minus_archived"]), 1e-4); self.assertEqual(h["actual_ProjDura"], 30.0)
        self.assertIn("historical held-out", r["inputs"][0]["provenance"])

    def test_reproduction_endpoint(self):
        s, r = self.call("GET", "/api/v1/prediction/duration/reproduction")
        self.assertEqual(s, 200); self.assertTrue(r["executed"]); self.assertLess(r["max_abs_prediction_difference"], 1e-4)

    def test_validation_errors(self):
        s, r = self.post(inputs={k: v for k, v in GOOD.items() if k != "AreaUnit"})
        self.assertEqual((s, r["code"], r["executed"]), (422, "invalid_inputs", False)); self.assertIn("AreaUnit", r["fields"])
        self.assertEqual(self.post(inputs={**GOOD, "TowerNum": -1})[0], 422)
        self.assertEqual(self.post(project_id="bad/id")[0], 422)
        self.assertEqual(self.post(mode="nope")[0], 422)
        self.assertEqual(self.call("POST", "/api/v1/prediction/duration", b"{", "application/json")[0], 400)
        self.assertEqual(self.call("POST", "/api/v1/prediction/duration", {"project_id": "a"}, "text/plain")[0], 400)
        self.assertEqual(self.post(mode="historical_heldout", sl_no=999)[0], 422)

    # ---- r1: control flow for withheld / rejected / failing requests --------------------------------------------------------
    def assert_no_number(self, r):
        self.assertFalse(r["executed"]); self.assertIsNone(r["prediction"])
        self.assertNotIn("historical_comparison", r)
        self.assertNotIn("recomputed_minus_archived", json.dumps(r))

    def hist(self, sl, **kw):
        return self.post(mode="historical_heldout", sl_no=sl, **kw)

    def test_01_historical_example_AreaUnit_5164_is_rejected_with_422_not_a_crash(self):
        """The reported P0: Sl.no 12 (Pr16, AreaUnit 5164, training range 838-5050) used to raise TypeError and drop the connection."""
        s, r = self.hist(12)
        self.assertEqual((s, r["code"]), (422, "out_of_domain")); self.assert_no_number(r)
        self.assertTrue(r["withheld"]); self.assertEqual(r["domain"]["out_of_training_range"][0]["feature"], "AreaUnit")
        self.assertEqual(r["domain"]["out_of_training_range"][0]["value"], 5164.0)
        self.assertFalse(r["historical_row"]["live_eligible"])
        self.assertNotIn("archived_prediction", json.dumps(r))          # the archived value is never shown in place of a result
        self.assertNotIn("29.9", json.dumps(r))

    def test_02_historical_example_with_another_out_of_domain_descriptor(self):
        import prediction_api as pa
        rows = pa.MODEL.test_rows; saved = dict(rows[0])
        try:
            rows[0]["BuiltArea"] = 9_000_000.0                          # in-memory only; originals on disk are untouched
            s, r = self.hist(rows[0]["Sl.no"]); self.assertEqual((s, r["code"]), (422, "out_of_domain")); self.assert_no_number(r)
            self.assertEqual(r["domain"]["out_of_training_range"][0]["feature"], "BuiltArea")
        finally:
            rows[0].update(saved)

    def test_03_missing_descriptor_422_with_field(self):
        s, r = self.post(inputs={k: v for k, v in GOOD.items() if k != "TowerHgt"})
        self.assertEqual((s, r["code"]), (422, "invalid_inputs")); self.assert_no_number(r); self.assertIn("TowerHgt", r["fields"])

    def test_04_invalid_numeric_descriptor_422(self):
        for bad in ("abc", -5, 2.5 if False else True, [1], {"x": 1}):
            s, r = self.post(inputs={**GOOD, "UnitNum": bad}); self.assertEqual((s, r["code"]), (422, "invalid_inputs")); self.assert_no_number(r)
        s, r = self.post(inputs={**GOOD, "TowerNum": 2.5}); self.assertEqual(s, 422)

    def test_05_valid_in_domain_historical_example(self):
        s, c = self.call("GET", "/api/v1/prediction/duration/model"); demo = c["demo_default_sl_no"]
        self.assertEqual(demo, 5)                                        # documented rule: lowest in-range, warning-free held-out row
        s, r = self.hist(demo)
        self.assertEqual(s, 200); self.assertTrue(r["executed"]); self.assertIsInstance(r["prediction"], float)
        self.assertLess(abs(r["historical_comparison"]["recomputed_minus_archived"]), 1e-4)

    def test_05b_card_distinguishes_historical_from_live_eligibility(self):
        _, c = self.call("GET", "/api/v1/prediction/duration/model")
        flags = {x["sl_no"]: x["live_eligible"] for x in c["historical_heldout_rows"]}
        self.assertEqual([k for k, v in flags.items() if not v], [12]); self.assertEqual(len(flags), 10)
        self.assertIn("AreaUnit", c["historical_heldout_rows"][2]["domain_issues"][0])
        self.assertIn("historical evaluation eligibility", c["historical_eligibility_note"])
        _, rep = self.call("GET", "/api/v1/prediction/duration/reproduction")      # evaluation still scores all ten rows, incl. Sl.no 12
        self.assertEqual(len(rep["rows"]), 10)

    def test_06_valid_manual_descriptors(self):
        s, r = self.post(); self.assertEqual(s, 200); self.assertTrue(r["executed"]); self.assertIsInstance(r["prediction"], float)

    def test_07_withheld_prediction_with_historical_comparison_requested(self):
        s, r = self.hist(12, compare_historical=True)
        self.assertEqual((s, r["code"]), (422, "out_of_domain")); self.assert_no_number(r)

    def test_08_withheld_prediction_during_revision_comparison(self):
        """Original valid, revised out of range (what the UI's compare mode sends): the second call is rejected, the first stands, no difference exists."""
        s1, a = self.post(project_id="P9", revision_id="baseline:aaaa")
        s2, b = self.post(project_id="P9", revision_id="revised:bbbb", inputs={**GOOD, "AreaUnit": 5164})
        self.assertEqual((s1, s2, b["code"]), (200, 422, "out_of_domain")); self.assert_no_number(b)
        self.assertEqual(b["binding"], {"project_id": "P9", "revision_id": "revised:bbbb"})

    def test_09_unexpected_inference_exception_gives_structured_500(self):
        import prediction_api as pa
        real = pa.MODEL.forward
        def boom(rows): raise RuntimeError("simulated failure inside the network")
        pa.MODEL.forward = boom
        try:
            s, r = self.post()
            self.assertEqual((s, r["code"]), (500, "internal_error")); self.assert_no_number(r)
            self.assertNotIn("simulated", json.dumps(r))                  # no internal detail leaks to the client
            s, r = self.hist(5); self.assertEqual((s, r["code"]), (500, "internal_error"))
        finally:
            pa.MODEL.forward = real
        s, r = self.post(); self.assertEqual(s, 200)                      # and the service recovers

    def test_10_valid_prediction_immediately_after_rejected_requests(self):
        for first in (self.hist(12), self.post(inputs={**GOOD, "TowerNum": -1}), self.post(inputs={**GOOD, "BuiltArea": 5_000_000})):
            self.assertEqual(first[0], 422)
            s, r = self.post(); self.assertEqual(s, 200); self.assertTrue(r["executed"])
            s, r = self.hist(5); self.assertEqual(s, 200)

    def test_11_every_request_gets_a_structured_http_response(self):
        """http.client raises on an empty response, so reaching an assertion proves a response arrived."""
        bodies = [b"[]", b"null", b'"x"', b"{}", b'{"project_id":1}', b'{"project_id":"a","revision_id":"b","mode":"historical_heldout"}',
                  b'{"project_id":"a","revision_id":"b","mode":"historical_heldout","sl_no":"5"}', b'{"project_id":"a","revision_id":"b","mode":"historical_heldout","sl_no":5.5}',
                  b'{"project_id":"a","revision_id":"b","mode":"historical_heldout","sl_no":null}', b'{"project_id":"a","revision_id":"b","mode":"historical_heldout","sl_no":true}',
                  b'{"project_id":"a","revision_id":"b","inputs":null}', b'{"project_id":"a","revision_id":"b","inputs":[]}', b'{"project_id":"a","revision_id":"b","inputs":{"AreaSite":1e999}}',
                  b'{"project_id":"a","revision_id":"b","inputs":{"AreaSite":"1e3"}}', b"{" , b"\xff\xfe"]
        for raw in bodies:
            s, r = self.call("POST", "/api/v1/prediction/duration", raw)
            self.assertIn(s, (400, 422), (raw, s)); self.assertIn("code", r); self.assertFalse(r.get("executed", False))
        for method, path in (("GET", "/api/v1/prediction/duration/nothing"), ("POST", "/api/v1/prediction/duration/model")):
            self.assertEqual(self.call(method, path, {} if method == "POST" else None)[0] in (404, 400), True)
        for sl in range(0, 60):
            s, r = self.hist(sl); self.assertIn(s, (200, 422)); self.assertEqual(r["executed"], s == 200)

    def test_project_and_revision_isolation_and_no_silent_reuse(self):
        s1, a = self.post(project_id="P1", revision_id="V1")
        s2, b = self.post(project_id="P2", revision_id="V2", inputs={**GOOD, "TowerFlr": 24, "TowerHgt": 80})
        s3, c = self.post(project_id="P1", revision_id="V1")
        self.assertEqual((a["binding"], b["binding"], c["binding"]), ({"project_id": "P1", "revision_id": "V1"}, {"project_id": "P2", "revision_id": "V2"}, {"project_id": "P1", "revision_id": "V1"}))
        self.assertNotEqual(a["input_sha256"], b["input_sha256"]); self.assertNotEqual(a["prediction"], b["prediction"])
        self.assertEqual(a["prediction"], c["prediction"])
        self.assertEqual(len({a["request_id"], b["request_id"], c["request_id"]}), 3)
        self.assertLess(a["forward_pass_count"], b["forward_pass_count"]); self.assertLess(b["forward_pass_count"], c["forward_pass_count"])

    def test_model_card_register_does_not_claim_ifc_extraction(self):
        s, r = self.call("GET", "/api/v1/prediction/duration/model")
        self.assertEqual(s, 200); self.assertTrue(r["available"]); self.assertEqual(len(r["feature_register"]), 9)
        self.assertTrue(all(f["ifc_extractable"] is False for f in r["feature_register"]))
        self.assertEqual(r["model"]["architecture"], [9, 16, 8, 1])

    def test_model_unavailable_over_api(self):
        import prediction_api as pa
        saved = (pa.MODEL.model, pa.MODEL.error)
        pa.MODEL.model, pa.MODEL.error = None, {"code": "model_unavailable", "message": "test"}
        try:
            s, r = self.post(); self.assertEqual((s, r["code"], r["executed"]), (503, "model_unavailable", False))
            self.assertFalse(self.call("GET", "/api/v1/prediction/duration/model")[1]["available"])
        finally:
            pa.MODEL.model, pa.MODEL.error = saved

    def test_no_scheduling_route_and_wrong_host(self):
        self.assertEqual(self.call("POST", "/api/v1/prediction/schedule", {})[0] in (400, 404), True)
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.putrequest("GET", "/api/v1/prediction/duration/model", skip_host=True); c.putheader("Host", "localhost"); c.endheaders()
        self.assertNotEqual(c.getresponse().status, 200)


if __name__ == "__main__":
    unittest.main()
