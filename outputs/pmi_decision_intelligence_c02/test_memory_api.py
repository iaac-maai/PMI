"""Project-memory HTTP tests (in-process loopback server, temporary memory directory)."""
import os, tempfile
os.environ["PMI_DI2_MEMORY_DIR"] = tempfile.mkdtemp(prefix="pmi-api-memory-")
import http.client, json, threading, time, unittest
from pathlib import Path

M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
HAVE = all((M / f"PMI_Multistorey_V{i}.ifc").is_file() for i in (1, 2, 3))
V = {i: (M / f"PMI_Multistorey_V{i}.ifc").read_bytes() for i in (1, 2, 3)} if HAVE else {}


@unittest.skipUnless(HAVE, "multistorey IFCs not found")
class MemoryApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import impact_server as srv, memory_api, connector
        cls.srv, cls.memory_api, cls.connector = srv, memory_api, connector
        cls.server = srv.service.IntegrationServer(("127.0.0.1", 0), srv.Handler)
        cls.server.assessments = srv.Assessments(); cls.server.ui_mode = "option-a"; cls.server.shutdown_token = ""
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.pid = None

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def call(self, method, path, body=None, role=None, headers=None, raw=False):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        h = dict(headers or {})
        if role: h["X-PMI-Demo-Role"] = role
        if isinstance(body, (bytes, bytearray)): data, h["Content-Type"] = bytes(body), "application/octet-stream"
        elif body is not None: data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        else: data = None
        c.request(method, path, body=data, headers=h); r = c.getresponse(); out = r.read(); c.close()
        return r.status, (out if raw else json.loads(out or b"{}"))

    def restart(self):
        """Simulate a server restart: drop the in-process memory handle and the connector registry; everything must come back from disk."""
        self.memory_api.memory().close(); self.memory_api._memory = None; self.connector.STORE = self.connector.Store()

    def upload(self, pid, i, **h):
        hdr = {"X-File-Name": f"PMI_Multistorey_V{i}.ifc", **h}
        return self.call("POST", f"/api/v1/memory/projects/{pid}/revisions", V[i], headers=hdr)

    def test_00_end_to_end_unified_workflow_with_restart(self):
        s, p = self.call("POST", "/api/v1/memory/projects", {"name": "Multistorey rehearsal", "actor": "Rehearsal"}); self.assertEqual(s, 201); pid = p["project_id"]
        self.assertEqual(self.upload(pid, 1, **{"X-Source-Application": "browser upload"})[0], 201)
        s, r2 = self.upload(pid, 2, **{"X-Source-Application": "Rhino connector", "X-Author": "Ahmed"}); self.assertEqual(s, 201)
        s, r3 = self.upload(pid, 3, **{"X-Source-Application": "Rhino connector"}); self.assertEqual((s, r3["revision"]["revision_id"]), (201, "REV-0003"))
        s, dup = self.upload(pid, 3); self.assertEqual((s, dup["duplicate"]), (200, True))
        s, cards = self.call("GET", f"/api/v1/memory/projects/{pid}"); self.assertEqual(len(cards["revisions"]), 3)
        self.assertEqual(cards["pointers"]["latest_submitted"], "REV-0003"); self.assertEqual(cards["pointers"]["original_baseline"], "REV-0001"); self.assertIsNone(cards["pointers"]["latest_formally_accepted"])
        # V1 versus V3, and V2 versus V3 (not only against the original baseline)
        s, c13 = self.call("POST", f"/api/v1/memory/projects/{pid}/comparisons", {"a": "REV-0001", "b": "REV-0003"}); self.assertEqual(s, 200, c13)
        self.assertEqual((c13["summary"]["storeys_added"], len(c13["summary"]["new_phases"]), c13["reused"]), (["L04"], 2, False))
        s, again = self.call("POST", f"/api/v1/memory/projects/{pid}/comparisons", {"a": "REV-0001", "b": "REV-0003"}); self.assertTrue(again["reused"]); self.assertEqual(again["comparison_id"], c13["comparison_id"])
        s, c23 = self.call("POST", f"/api/v1/memory/projects/{pid}/comparisons", {"a": "REV-0002", "b": "REV-0003"}); self.assertEqual(s, 200)
        s, tasks = self.call("POST", f"/api/v1/memory/projects/{pid}/comparisons/{c13['comparison_id']}/tasks", {}); self.assertEqual(s, 200)
        self.assertGreater(tasks["created"], 5); self.assertIn("not trained AI", tasks["note"])
        tid = tasks["task_ids"][0]
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/tasks/{tid}/events", {"kind": "assign", "assignee": "Dr Example", "actor": "PM"}, role="project_manager")[0], 200)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/tasks/{tid}/events", {"kind": "status", "to_status": "in_review"}, role="client")[0], 403)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/tasks/{tid}/events", {"kind": "comment", "body": "please confirm the slab edge", "actor": "Client rep"}, role="client")[0], 200)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/tasks/{tid}/events", {"kind": "status", "to_status": "in_review", "actor": "PM"}, role="project_manager")[0], 200)
        # separate decision scopes
        d = {"revision_id": "REV-0003", "rationale": "client wants the additional storey", "actor": "Client rep"}
        s, e = self.call("POST", f"/api/v1/memory/projects/{pid}/decisions", {**d, "scope": "client_scope", "decision": "approve_scope_change"}, role="client"); self.assertEqual(s, 201)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/decisions", {**d, "scope": "client_scope", "decision": "approve_scope_change"}, role="project_manager")[0], 403)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/decisions", {**d, "scope": "revision_review", "decision": "accept_revision"}, role="client")[0], 403)
        s, ptr = self.call("GET", f"/api/v1/memory/projects/{pid}"); self.assertIsNone(ptr["pointers"]["latest_formally_accepted"])       # a client decision never accepts a revision
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/decisions", {**d, "scope": "revision_review", "decision": "accept_revision", "rationale": "reviewed by project manager", "actor": "PM"}, role="project_manager")[0], 201)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/raci", {"level": "stage", "item_key": "5", "role": "Contractor", "letter": "R"}, role="project_manager")[0], 200)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/raci", {"level": "stage", "item_key": "5", "role": "Contractor", "letter": "R"}, role="client")[0], 403)
        self.assertEqual(self.call("GET", "/api/v1/memory/projects", role="wizard")[0], 400)
        fp = c13["engine_fingerprint"]; sha = c13["payload_sha256"]
        # --- restart ---
        self.restart()
        s, after = self.call("GET", f"/api/v1/memory/projects/{pid}"); self.assertEqual(s, 200)
        self.assertEqual([r["ifc_sha256"] for r in after["revisions"]], [r["ifc_sha256"] for r in cards["revisions"]])
        self.assertEqual(after["pointers"]["latest_formally_accepted"], "REV-0003")
        s, full = self.call("GET", f"/api/v1/memory/projects/{pid}/comparisons/{c13['comparison_id']}")
        self.assertEqual((full["engine_fingerprint"], full["payload_sha256"]), (fp, sha)); self.assertEqual(full["response"]["context"]["baseline_sha256"], cards["revisions"][0]["ifc_sha256"])
        s, ifc = self.call("GET", f"/api/v1/memory/projects/{pid}/revisions/REV-0001/ifc", raw=True); self.assertEqual(ifc, V[1])
        s, dec = self.call("GET", f"/api/v1/memory/projects/{pid}/decisions"); self.assertTrue(dec["chain"]["valid"]); self.assertEqual(dec["chain"]["entries"], 2)
        s, raci = self.call("GET", f"/api/v1/memory/projects/{pid}/raci"); self.assertEqual(len(raci["matrix"]), 1)
        s, tk = self.call("GET", f"/api/v1/memory/projects/{pid}/tasks"); self.assertEqual({t["task_id"]: t["status"] for t in tk["tasks"]}[tid], "in_review")
        self.assertEqual(self.call("GET", f"/api/v1/memory/projects/{pid}/nothing")[0], 404)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/revisions", b"not ifc", headers={"X-File-Name": "x.ifc"})[0], 422)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{'0' * 32}/revisions", V[1], headers={"X-File-Name": "x.ifc"})[0], 404)

    def test_03_lifecycle_register_persists_and_never_rewrites_revisions(self):
        s, p = self.call("POST", "/api/v1/memory/projects", {"name": "life"}); pid = p["project_id"]
        self.upload(pid, 1, **{"X-Riba-Stage": "2"}); s, r3 = self.upload(pid, 3, **{"X-Riba-Stage": "2"})
        s, g = self.call("GET", f"/api/v1/memory/projects/{pid}/lifecycle"); self.assertEqual((s, g["declared"], g["statuses"]["2"]), (200, False, "not_started"))
        s, l = self.call("POST", f"/api/v1/memory/projects/{pid}/lifecycle", {"scenario": "stage2_demo", "actor": "PM"}, role="project_manager")
        self.assertEqual((s, l["focal_stage"], l["statuses"]["0"], l["statuses"]["2"], l["statuses"]["5"]), (200, 2, "completed", "in_progress", "not_started"))
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/lifecycle", {"statuses": {"3": "in_progress"}, "focal_stage": 3}, role="client")[0], 403)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/lifecycle", {"statuses": {"3": "finished"}}, role="project_manager")[0], 422)
        s, l = self.call("POST", f"/api/v1/memory/projects/{pid}/lifecycle", {"statuses": {"2": "on_hold", "3": "in_progress"}, "focal_stage": 3}, role="project_manager")   # overlapping stages allowed
        self.assertEqual((l["focal_stage"], l["statuses"]["2"], l["statuses"]["3"]), (3, "on_hold", "in_progress"))
        self.restart()
        s, l2 = self.call("GET", f"/api/v1/memory/projects/{pid}/lifecycle"); self.assertEqual((l2["focal_stage"], l2["statuses"]["3"], l2["history_entries"]), (3, "in_progress", 2))
        s, d = self.call("GET", f"/api/v1/memory/projects/{pid}"); self.assertEqual([r["riba_stage"] for r in d["revisions"]], ["2", "2"])   # introduction stage untouched
        s, h = self.call("GET", f"/api/v1/memory/projects/{pid}/lifecycle/history"); self.assertEqual(len(h["history"]), 2)

    def test_04_programme_baseline_proposals_validation_and_restart(self):
        s, p = self.call("POST", "/api/v1/memory/projects", {"name": "prog"}); pid = p["project_id"]
        self.upload(pid, 1, **{"X-Riba-Stage": "2"}); s, r3 = self.upload(pid, 3, **{"X-Riba-Stage": "2"}); rid = r3["revision"]["revision_id"]
        P = f"/api/v1/memory/projects/{pid}/programme"
        s, g = self.call("GET", P); self.assertEqual((s, g["declared"], g["original_baseline"]), (200, False, None))
        base = {str(i): {} for i in range(8)}
        base["2"] = {"planned_start": "2027-03-22", "planned_finish": "2027-06-18", "deadline_type": "fixed", "responsible_role": "Architect", "milestones": [{"name": "Concept sign-off", "date": "2027-06-01"}]}
        base["3"] = {"planned_start": "2027-06-07", "planned_finish": "2027-09-24", "depends_on": ["2"]}          # overlaps stage 2 (allowed)
        base["7"] = {"planned_start": "2029-04-02", "open_ended": True}
        s, r = self.call("POST", P, {"stages": base, "actor": "PM"}, role="project_manager"); self.assertEqual(s, 200, r)
        self.assertTrue(any("starts before" in w for w in r["warnings"]))
        self.assertIsNone(r["current_baseline"]["stages"]["0"]["planned_start"])                                   # unknown dates stay null
        bad = lambda st: self.call("POST", P, {"stages": st}, role="project_manager")[0]
        self.assertEqual(bad({"1": {"planned_start": "2027-05-01", "planned_finish": "2027-04-01"}}), 422)       # finish before start
        self.assertEqual(bad({"1": {"planned_start": "2027-02-30"}}), 422)                                       # impossible date
        self.assertEqual(bad({"7": {"open_ended": True, "planned_finish": "2030-01-01"}}), 422)                  # open-ended with finish
        self.assertEqual(bad({"1": {"depends_on": ["2"]}, "2": {"depends_on": ["1"]}}), 422)                      # cycle
        self.assertEqual(bad({"1": {"responsible_role": "Wizard"}}), 422)
        self.assertEqual(self.call("POST", P, {"stages": base}, role="client")[0], 403)
        # proposal needs a reason and a real difference; never moves the baseline
        prop = {**base, "3": {**base["3"], "planned_finish": "2027-11-05"}}
        self.assertEqual(self.call("POST", P + "/proposals", {"revision_id": rid, "stages": prop}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", P + "/proposals", {"revision_id": rid, "stages": base, "reason": "x"}, role="project_manager")[0], 422)
        s, r = self.call("POST", P + "/proposals", {"revision_id": rid, "stages": prop, "reason": "additional storey needs more coordination time", "actor": "PM"}, role="project_manager"); self.assertEqual(s, 201, r)
        seq = r["created_seq"]; self.assertEqual(r["current_baseline"]["stages"]["3"]["planned_finish"], "2027-09-24")
        self.assertEqual([c["field"] for c in r["proposals"][0]["changes"]], ["planned_finish"]); self.assertFalse(r["proposals"][0]["adopted"])
        self.assertEqual(self.call("POST", P + "/adopt", {"proposal_seq": seq, "reason": "ok"}, role="client")[0], 403)
        self.assertEqual(self.call("POST", P + "/adopt", {"proposal_seq": seq}, role="project_manager")[0], 422)        # explicit reason required
        s, r = self.call("POST", P + "/adopt", {"proposal_seq": seq, "reason": "agreed with the client team"}, role="project_manager"); self.assertEqual(s, 200)
        self.assertTrue(r["proposals"][0]["adopted"]); self.assertEqual(r["original_baseline"]["stages"]["3"]["planned_finish"], "2027-09-24")   # original preserved
        s, d = self.call("POST", P, {"load_demo": True}, role="project_manager"); self.assertTrue(d["current_baseline"]["is_demo"]); self.assertEqual(d["baseline_versions"], 2)
        self.assertIn("DEMONSTRATION", d["current_baseline"]["stages"]["2"]["provenance"]); self.assertFalse(d["original_baseline"]["is_demo"])
        self.restart()
        s, a = self.call("GET", P); self.assertEqual((a["baseline_versions"], len(a["proposals"]), len(a["adoptions"])), (2, 1, 1))
        self.assertEqual(a["original_baseline"]["stages"]["7"]["open_ended"], True)

    def test_01_prediction_recording_only_from_server_results(self):
        import test_live_inference as t
        s, p = self.call("POST", "/api/v1/memory/projects", {"name": "pred"}); pid = p["project_id"]; self.upload(pid, 1)
        s, r = self.call("POST", "/api/v1/prediction/duration", {"project_id": "x", "revision_id": "y", "inputs": t.GOOD, "include_trace": True}); self.assertEqual(s, 200)
        s, rec = self.call("POST", f"/api/v1/memory/projects/{pid}/predictions", {"revision_id": "REV-0001", "request_id": r["request_id"]}); self.assertEqual(s, 201)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/predictions", {"revision_id": "REV-0001", "request_id": "invented"})[0], 404)
        self.assertEqual(self.call("POST", f"/api/v1/memory/projects/{pid}/predictions", {"revision_id": "REV-0001", "request_id": r["request_id"]}, role="client")[0], 403)

    def test_02_connector_uses_persistent_memory_and_survives_restart(self):
        s, p = self.call("POST", "/api/v1/connector/projects", {"name": "Rhino session", "external_id": "rhino-1"}); self.assertEqual(s, 201); key = p["project_key"]
        s, _ = self.call("POST", f"/api/v1/connector/projects/{key}/baseline", V[1], headers={"X-File-Name": "PMI_Multistorey_V1.ifc", "X-Source-Application": "Rhino connector"}); self.assertEqual(s, 201)
        s, sub = self.call("POST", f"/api/v1/connector/projects/{key}/revisions", V[3], headers={"X-File-Name": "PMI_Multistorey_V3.ifc", "X-Source-Application": "Rhino connector"}); self.assertEqual(s, 202)
        for _ in range(240):
            s, op = self.call("GET", f"/api/v1/connector/operations/{sub['operation_id']}")
            if op["status"] in ("succeeded", "failed"): break
            time.sleep(1)
        self.assertEqual(op["status"], "succeeded", op); self.assertIn("memory_comparison_id", op["result"])
        s, dup = self.call("POST", f"/api/v1/connector/projects/{key}/revisions", V[3], headers={"X-File-Name": "PMI_Multistorey_V3.ifc"}); self.assertEqual((s, dup["status"]), (200, "duplicate"))
        self.restart()                                                                       # the old registry was in memory only; this one must come back from disk
        s, got = self.call("GET", f"/api/v1/connector/projects/{key}"); self.assertEqual(s, 200)
        self.assertEqual((got["baseline"]["file_name"], [r["revision_id"] for r in got["revisions"]], got["active_revision_id"]), ("PMI_Multistorey_V1.ifc", ["REV-0001"], "REV-0001"))
        s, act = self.call("GET", f"/api/v1/connector/projects/{key}/active"); self.assertEqual(s, 200); self.assertEqual(act["revised"]["sha256"], got["revisions"][0]["sha256"])
        s, ifc = self.call("GET", f"/api/v1/connector/projects/{key}/models/REV-0001", raw=True); self.assertEqual(ifc, V[3])
        s, mem = self.call("GET", f"/api/v1/memory/projects/{key}"); self.assertEqual(len(mem["revisions"]), 2); self.assertEqual(len(mem["comparisons"]), 1)


if __name__ == "__main__":
    unittest.main()
