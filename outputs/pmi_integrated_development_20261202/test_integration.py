import http.client
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from threading import Thread
import unittest
from unittest.mock import patch

from contracts import APIError, S4, upload_context
from service import Handler, IntegrationServer, OPTION_A, api_payload


class ContractTests(unittest.TestCase):
    def test_project_boundary(self):
        bound, data = api_payload("/api/v1/projects/s4/V1/readiness")
        self.assertEqual(bound["source_model_sha256"], S4["V1"])
        self.assertFalse(data["schedule_eligible"])
        self.assertFalse(data["publication_eligible"])
        for path in ("/api/v1/projects/s4/V1/planning", "/api/v1/projects/r0-reference/5-minute/engineering",
                     "/api/v1/projects/s4/V3/dependencies"):
            with self.subTest(path=path), self.assertRaises(APIError):
                api_payload(path)

    def test_mixed_project_never_links_engineering(self):
        original, revised = S4["V1"], "a" * 64
        report = {"original": {"sha256": original}, "revised": {"sha256": revised}}
        pair = upload_context(report, original, revised)
        self.assertFalse(pair["can_link_registered_engineering"])
        self.assertTrue(pair["original"]["project"].startswith("upload-"))
        with self.assertRaises(APIError):
            upload_context(report, original, S4["V2"])

    def test_registered_comparison_carries_both_revisions(self):
        before, after = S4.values()
        pair = upload_context({"original": {"sha256": before}, "revised": {"sha256": after}}, before, after)
        self.assertTrue(pair["can_link_registered_engineering"])
        self.assertEqual([pair[side]["revision"] for side in ("original", "revised")], ["V1", "V2"])

    def test_scientific_status_and_r0_labels(self):
        bound, research = api_payload("/api/v1/research")
        self.assertEqual(bound["revision"], "C02")
        self.assertFalse(research["official_run_authorized"])
        with patch("service.planning_status", return_value={"ready": False, "message": "offline"}):
            bound, outcome = api_payload("/api/v1/projects/r0-reference/5-minute/planning")
        self.assertFalse(bound["service_ready"])
        self.assertEqual(outcome["message"], "offline")

    def test_artifacts_match_registered_projects_and_revision(self):
        prefix = "/api/v1/projects/s4/V2/"
        bound, evidence = api_payload(prefix + "engineering")
        self.assertEqual((bound["source_model_sha256"], evidence["source_sha256"]), (S4["V2"],) * 2)
        self.assertEqual(len(evidence["elements"]), 9)
        target = evidence["elements"][0]
        self.assertEqual(api_payload(prefix + "elements/" + target["global_id"])[1], target)
        self.assertEqual(len(api_payload(prefix + "geometry")[1]["meshes"]), 9)
        self.assertEqual(len(api_payload(prefix + "dependencies")[1]["cross_element_dependencies"]), 20)
        self.assertEqual(api_payload(prefix + "dependencies")[1]["executable_cross_element_dependencies"], [])


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = IntegrationServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(target=self.server.serve_forever)
        self.thread.start()
        self.addCleanup(self.close_server)

    def close_server(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            reply = connection.getresponse()
            return reply.status, reply.read()
        finally:
            connection.close()

    def test_ui_routes_and_shutdown_refusal(self):
        for path in ("/", "/app.js", "/style.css", "/ai-design.png", "/health"):
            self.assertEqual(self.request("GET", path)[0], 200, path)
        self.assertEqual(self.request("POST", "/shutdown")[0], 404)

    def test_http_project_contract(self):
        status, body = self.request("GET", "/api/v1/projects/s4/V2/readiness")
        context = json.loads(body)["context"]
        self.assertEqual((status, context["project"], context["revision"], context["source_model_sha256"]),
                         (200, "s4", "V2", S4["V2"]))
        self.assertEqual(self.request("GET", "/api/v1/projects/s4/V2/planning")[0], 404)

    def test_worker_binding_and_temporary_cleanup(self):
        seen = []

        def fake_run(args, **kwargs):
            body_a, body_b = [Path(p).read_bytes() for p in args[4:6]]
            seen.append(kwargs["cwd"])
            self.assertEqual((body_a, body_b), (b"alpha", b"beta"))
            report = {"original": {"sha256": sha256(body_a).hexdigest()},
                      "revised": {"sha256": sha256(body_b).hexdigest()}}
            return subprocess.CompletedProcess(args, 0, json.dumps(report).encode())

        headers = {"Content-Type": "application/octet-stream", "X-Original-Name": "a.ifc", "X-Revised-Name": "b.ifc"}
        with patch("service.subprocess.run", side_effect=fake_run):
            status, body = self.request("POST", "/api/v1/compare", b"\x00\x00\x00\x05alphabeta", headers)
        self.assertEqual(status, 200, body)
        self.assertFalse(json.loads(body)["contexts"]["can_link_registered_engineering"])
        self.assertFalse(seen[0].exists())

    def test_bad_wire_payload(self):
        headers = {"Content-Type":"application/octet-stream", "X-Original-Name":"a.ifc", "X-Revised-Name":"b.ifc"}
        self.assertEqual(self.request("POST", "/analyze", b"\x00\x00\x00\x00ab", headers)[0], 413)

    @unittest.skipUnless((OPTION_A / "index.html").is_file(), "Claude's Option A assets are unavailable")
    def test_option_a_static_allowlist(self):
        self.server.ui_mode = "option-a"
        for path in ("/", "/css/tokens.css", "/js/model.js"):
            self.assertEqual(self.request("GET", path)[0], 200, path)
        for path in ("/serve.py", "/js/%2e%2e/serve.py", "/docs/ownership.md"):
            self.assertEqual(self.request("GET", path)[0], 404, path)
