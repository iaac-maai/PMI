"""Change-request workflow, stage records, revision binding and the client decision contract (in-process loopback server, temporary memory)."""
import os, tempfile
os.environ.setdefault("PMI_DI2_MEMORY_DIR", tempfile.mkdtemp(prefix="pmi-cr-memory-"))
import http.client, json, re, sqlite3, threading, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
HAVE = all((M / f"PMI_Multistorey_V{i}.ifc").is_file() for i in (1, 2, 3))
V = {i: (M / f"PMI_Multistorey_V{i}.ifc").read_bytes() for i in (1, 2, 3)} if HAVE else {}
BASE = "/api/v1/memory/projects"


class DecisionContract(unittest.TestCase):
    """The reported defect: the client UI offered decision values the backend rejects."""

    def test_ui_offers_no_hardcoded_decision_value_the_backend_rejects(self):
        import project_memory as pm
        allowed = {d for values in pm.DECISION_SCOPES.values() for d in values}
        for name in ("client.js", "memory.js", "requests.js", "pm.js"):
            path = HERE / "ui" / "js" / name
            if not path.is_file():
                continue
            text = path.read_text("utf-8")
            for found in re.findall(r"""["'](approve_scope_change|decline_scope_change|defer_scope_change|request_changes|defer|accept_revision|reject_revision)["']""", text):
                self.assertIn(found, allowed, f"{name} offers '{found}'")
            self.assertNotRegex(text, r"""["']approve_scope_change["'],\s*["']request_changes["'],\s*["']defer["']""")


@unittest.skipUnless(HAVE, "multistorey IFCs not found")
class ChangeRequests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import impact_server as srv, memory_api, connector
        cls.srv, cls.memory_api, cls.connector = srv, memory_api, connector
        cls.server = srv.service.IntegrationServer(("127.0.0.1", 0), srv.Handler)
        cls.server.assessments = srv.Assessments(); cls.server.ui_mode = "option-a"; cls.server.shutdown_token = ""
        cls.port = cls.server.server_port
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close()

    def call(self, method, path, body=None, role=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=300)
        h = dict(headers or {})
        if role: h["X-PMI-Demo-Role"] = role
        if isinstance(body, (bytes, bytearray)): data, h["Content-Type"] = bytes(body), "application/octet-stream"
        elif body is not None: data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        else: data = None
        c.request(method, path, body=data, headers=h); r = c.getresponse(); out = r.read(); c.close()
        return r.status, json.loads(out or b"{}")

    def restart(self):
        self.memory_api.memory().close(); self.memory_api._memory = None; self.connector.STORE = self.connector.Store()

    def project(self, *versions, stage="2"):
        s, p = self.call("POST", BASE, {"name": "cr", "actor": "PM"}, role="project_manager"); self.assertEqual(s, 201)
        pid = p["project_id"]
        for i in versions:
            self.upload(pid, i, **{"X-Riba-Stage": stage})
        return pid

    def upload(self, pid, i, role="professional", **headers):
        return self.call("POST", f"{BASE}/{pid}/revisions", V[i], role=role, headers={"X-File-Name": f"PMI_Multistorey_V{i}.ifc", **headers})

    def submit(self, pid, role="client", **over):
        body = {"revision_id": "REV-0001", "target_kind": "storey", "storey_name": "L01", "description": "not happy with first floor",
                "rationale": "the first floor does not meet the brief", "actor": "client", **over}
        return self.call("POST", f"{BASE}/{pid}/change-requests", body, role=role)

    def act(self, pid, rid, action, role, **body):
        body.setdefault("actor", role)
        return self.call("POST", f"{BASE}/{pid}/change-requests/{rid}/events", {"action": action, **body}, role=role)

    def test_decision_validation_is_still_strict_and_names_the_allowed_values(self):
        pid = self.project(1)
        d = {"revision_id": "REV-0001", "scope": "client_scope", "decision": "request_changes", "rationale": "not happy with first floor", "actor": "client"}
        s, e = self.call("POST", f"{BASE}/{pid}/decisions", d, role="client")
        self.assertEqual((s, e["code"]), (422, "invalid_decision"))
        for value in ("approve_scope_change", "decline_scope_change", "defer_scope_change"):
            self.assertIn(value, e["error"])
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/decisions", {**d, "decision": "defer_scope_change"}, role="client")[0], 201)

    def test_full_workflow_roles_persistence_and_revision_binding(self):
        pid = self.project(1)
        self.call("POST", f"{BASE}/{pid}/lifecycle", {"statuses": {"0": "completed", "1": "completed", "2": "in_progress"}, "focal_stage": 2}, role="project_manager")
        s, r = self.submit(pid); self.assertEqual(s, 201, r)
        rid = r["request_id"]
        self.assertEqual((r["status"], r["riba_stage"], r["revision_id"], r["storey_name"], r["actor"]), ("awaiting_pm_review", "2", "REV-0001", "L01", "client"))
        self.assertEqual(len(r["ifc_sha256"]), 64)
        self.assertEqual([e["to_status"] for e in r["history"]], ["submitted", "awaiting_pm_review"])
        # nothing downstream is possible before the project manager authorizes
        self.assertEqual(self.act(pid, rid, "start", "professional")[0], 409)
        self.assertEqual(self.act(pid, rid, "assign", "project_manager", assignee="A. Engineer")[0], 409)
        self.assertEqual(self.act(pid, rid, "authorize", "client", rationale="please")[0], 403)
        self.assertEqual(self.act(pid, rid, "authorize", "professional", rationale="please")[0], 403)
        self.assertEqual(self.act(pid, rid, "authorize", "project_manager")[0], 422)                      # rationale required
        s, r = self.act(pid, rid, "authorize", "project_manager", rationale="worth a professional look", priority="high", target_date="2026-12-18")
        self.assertEqual((s, r["status"], r["priority"], r["target_date"]), (200, "authorized_for_review", "high", "2026-12-18"))
        self.assertEqual(self.act(pid, rid, "assign", "project_manager")[0], 422)                          # nobody is assigned automatically
        self.assertEqual(self.act(pid, rid, "assign", "project_manager", assignee="A. Engineer", assignee_role="Wizard")[0], 422)
        s, r = self.act(pid, rid, "assign", "project_manager", assignee="A. Engineer", assignee_role="Architect")
        self.assertEqual((s, r["status"], r["assignee"], r["assignee_role"]), (200, "assigned", "A. Engineer", "Architect"))
        self.assertEqual(self.act(pid, rid, "acknowledge", "professional")[1]["acknowledged"], True)
        self.assertEqual(self.act(pid, rid, "start", "professional")[1]["status"], "in_progress")
        self.assertEqual(self.act(pid, rid, "respond", "professional", rationale="looking at the L01 grid")[1]["status"], "in_progress")
        # incorrect revision binding
        s, e = self.act(pid, rid, "link_revision", "professional", revision_id="REV-0001")
        self.assertEqual((s, e["code"]), (422, "invalid_revision_binding"))
        self.assertEqual(self.act(pid, rid, "link_revision", "professional", revision_id="REV-0099")[0], 404)
        self.assertEqual(self.upload(pid, 3, **{"X-Change-Request": "CR-9999-000000"})[0], 404)
        s, up = self.upload(pid, 3, **{"X-Change-Request": rid, "X-Revision-Rationale": "adds storey L04; does not alter L01", "X-Author": "A. Engineer"})
        self.assertEqual((s, up["revision"]["revision_id"]), (201, "REV-0002"))
        self.assertEqual(up["revision"]["riba_stage"], "2")                                                 # defaults to the declared current stage
        self.assertEqual(up["revision"]["parent_revision_id"], "REV-0001")
        s, r = self.act(pid, rid, "link_revision", "professional", revision_id="REV-0002")
        self.assertEqual((s, r["status"], r["revised_revision_id"]), (200, "revised_model_submitted", "REV-0002"))
        self.assertEqual(self.act(pid, rid, "close", "project_manager", rationale="done")[0], 409)
        self.assertEqual(self.act(pid, rid, "request_review", "professional")[1]["status"], "awaiting_review")
        self.assertEqual(self.act(pid, rid, "client_feedback", "client", rationale="L01 is unchanged")[1]["status"], "awaiting_review")
        self.assertEqual(self.act(pid, rid, "close", "client", rationale="ok")[0], 403)
        self.assertEqual(self.act(pid, rid, "client_decision", "client", rationale="proceed", decision="request_changes")[0], 422)
        s, d = self.act(pid, rid, "client_decision", "client", rationale="defer until L01 is addressed", decision="defer_scope_change")
        self.assertEqual((s, d["status"]), (200, "awaiting_review"))
        s, reg = self.call("GET", f"{BASE}/{pid}/decisions", role="client")
        self.assertEqual([(x["decision"], x["revision_id"], x["subject"]) for x in reg["decisions"]], [("defer_scope_change", "REV-0002", rid)])
        s, cards = self.call("GET", f"{BASE}/{pid}")
        card = cards["revisions"][1]
        self.assertEqual((card["change_request_id"], card["rationale"], card["author"]), (rid, "adds storey L04; does not alter L01", "A. Engineer"))
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/comparisons", {"a": "REV-0001", "b": "REV-0002"}, role="professional")[0], 200)
        self.restart()
        s, after = self.call("GET", f"{BASE}/{pid}/change-requests/{rid}", role="client")
        self.assertEqual((s, after["status"], after["revised_revision_id"], after["chain_valid"]), (200, "awaiting_review", "REV-0002", True))
        self.assertEqual(self.act(pid, rid, "close", "project_manager", rationale="reviewed with client")[1]["status"], "closed")
        self.assertEqual(self.act(pid, rid, "respond", "professional", rationale="late")[0], 409)         # terminal
        # lifecycle completion records are untouched by the revision
        s, lc = self.call("GET", f"{BASE}/{pid}/lifecycle")
        self.assertEqual([lc["statuses"][str(i)] for i in range(4)], ["completed", "completed", "in_progress", "not_started"])
        # Project Memory can recover every kind of record
        s, act = self.call("GET", f"{BASE}/{pid}/activity")
        self.assertTrue({"revision", "change_request", "lifecycle"} <= {x["kind"] for x in act["activity"]})
        self.assertEqual([x["ts"] for x in act["activity"]], sorted(x["ts"] for x in act["activity"]))
        # D13 / approvals unchanged
        self.assertEqual((after["qualification"]["d13_active"], after["qualification"]["engineering_approvals_pending"]), (True, 88))
        # history is append-only at the database level
        db = sqlite3.connect(self.memory_api.memory()._path)
        for sql in ("UPDATE change_request_events SET rationale='x'", "DELETE FROM change_request_events", "UPDATE change_requests SET description='x'", "DELETE FROM revision_context"):
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute(sql)
        db.close()

    def test_rejection_clarification_withdrawal_duplicates_and_isolation(self):
        pid, other = self.project(1), self.project(1)
        a = self.submit(pid)[1]["request_id"]
        s, dup = self.submit(pid)
        self.assertEqual((s, dup["code"]), (409, "duplicate_request"))
        s, same = self.submit(pid, description="move the stair", client_token="t-1")
        self.assertEqual(s, 201)
        s, again = self.submit(pid, description="move the stair", client_token="t-1")                    # retried network call
        self.assertEqual((s, again["request_id"]), (200, same["request_id"]))
        self.assertEqual(self.act(pid, a, "reject", "project_manager")[0], 422)
        self.assertEqual(self.act(pid, a, "reject", "project_manager", rationale="outside the brief")[1]["status"], "rejected")
        self.assertEqual(self.act(pid, a, "authorize", "project_manager", rationale="again")[0], 409)
        b = same["request_id"]
        self.assertEqual(self.act(pid, b, "request_clarification", "project_manager", rationale="which stair?")[1]["status"], "clarification_requested")
        self.assertEqual(self.act(pid, b, "authorize", "project_manager", rationale="x y z")[0], 409)
        self.assertEqual(self.act(pid, b, "provide_clarification", "client", rationale="the east stair")[1]["status"], "awaiting_pm_review")
        self.assertEqual(self.act(pid, b, "withdraw", "project_manager", rationale="not mine")[0], 403)
        self.assertEqual(self.act(pid, b, "withdraw", "client", rationale="changed my mind")[1]["status"], "withdrawn")
        self.assertEqual(self.act(pid, b, "approve", "project_manager", rationale="x y z")[0], 422)       # no engineering-approval action exists
        # clarification raised by the professional returns to the professional's own state
        c = self.submit(pid, description="widen the L01 beams")[1]["request_id"]
        self.act(pid, c, "authorize", "project_manager", rationale="ok to review"); self.act(pid, c, "assign", "project_manager", assignee="B"); self.act(pid, c, "start", "professional")
        self.act(pid, c, "request_clarification", "professional", rationale="how wide?")
        self.assertEqual(self.act(pid, c, "provide_clarification", "client", rationale="400 mm")[1]["status"], "in_progress")
        # cross-project isolation
        self.assertEqual(self.call("GET", f"{BASE}/{other}/change-requests")[1]["requests"], [])
        self.assertEqual(self.call("GET", f"{BASE}/{other}/change-requests/{c}")[0], 404)
        self.assertEqual(self.act(other, c, "respond", "professional", rationale="cross")[0], 404)
        # invalid submissions
        self.assertEqual(self.submit(pid, role="professional", description="new one")[0], 403)
        self.assertEqual(self.submit(pid, revision_id="REV-0042", description="new two")[0], 404)
        self.assertEqual(self.submit(pid, storey_name="L99", description="new three")[0], 422)
        self.assertEqual(self.submit(pid, target_kind="element", element_gid="not-in-model", description="new four")[0], 422)
        self.assertEqual(self.submit(pid, description="")[0], 422)
        self.assertEqual(self.submit(pid, rationale="", description="new five")[0], 422)
        self.assertEqual(self.submit(pid, extra_field="x", description="new six")[0], 422)

    def test_element_target_must_exist_in_that_revision(self):
        import ifcopenshell
        pid = self.project(1)
        path = M / "PMI_Multistorey_V1.ifc"
        column = ifcopenshell.open(str(path)).by_type("IfcColumn")[0]
        s, r = self.submit(pid, target_kind="element", element_gid=column.GlobalId, storey_name=None)
        self.assertEqual((s, r["element_gid"]), (201, column.GlobalId))
        self.assertTrue(r["element_label"])

    def test_stage_records_are_project_manager_only_and_never_automatic(self):
        pid = self.project(1, 3)
        url = f"{BASE}/{pid}/stages/2"
        rec = {"planned_start": "2020-01-06", "planned_finish": "2020-02-07", "deadline_type": "fixed", "responsible_role": "Architect", "accountable_role": "Project manager",
               "actual_start": "2020-01-13", "actual_finish": None, "completion_rationale": ""}
        self.assertEqual(self.call("POST", url, {"fields": rec, "status": "in_progress"}, role="professional")[0], 403)
        self.assertEqual(self.call("POST", url, {"fields": rec, "status": "in_progress"}, role="client")[0], 403)
        s, r = self.call("POST", url, {"fields": rec, "status": "in_progress", "actor": "PM"}, role="project_manager"); self.assertEqual(s, 200, r)
        s, lc = self.call("GET", f"{BASE}/{pid}/lifecycle")
        self.assertEqual((lc["statuses"]["2"], lc["statuses"]["1"], lc["focal_stage"]), ("in_progress", "not_started", None))   # passed deadline completes nothing
        self.call("POST", f"{BASE}/{pid}/lifecycle", {"focal_stage": 4}, role="project_manager")
        s, lc = self.call("GET", f"{BASE}/{pid}/lifecycle")
        self.assertEqual([lc["statuses"][str(i)] for i in range(4)], ["not_started", "not_started", "in_progress", "not_started"])
        s, e = self.call("POST", url, {"status": "completed"}, role="project_manager")
        self.assertEqual((s, e["code"]), (422, "completion_rationale_required"))
        self.assertEqual(self.call("POST", url, {"fields": {"planned_start": "2027-02-30"}}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", url, {"fields": {"actual_start": "2020-03-02", "actual_finish": "2020-01-01"}}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", url, {"status": "finished"}, role="project_manager")[0], 422)
        s, done = self.call("POST", url, {"fields": {"actual_finish": "2020-03-02", "completion_rationale": "signed off at design meeting"}, "status": "completed"}, role="project_manager")
        st = done["current_baseline"]["stages"]["2"]
        self.assertEqual((st["planned_start"], st["accountable_role"], st["actual_finish"], st["completion_rationale"]), ("2020-01-06", "Project manager", "2020-03-02", "signed off at design meeting"))
        self.assertEqual(done["original_baseline"]["stages"]["2"]["actual_finish"], None)                    # earlier record preserved
        self.assertEqual(self.call("POST", url, {"fields": {"planned_finish": "2019-01-01"}}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", url, {"fields": {"percent_complete": 50}}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/stages/9", {"fields": {}}, role="project_manager")[0], 422)
        self.restart()
        s, h = self.call("GET", f"{BASE}/{pid}/programme/history")
        self.assertEqual((s, len(h["history"])), (200, 2))
        s, lh = self.call("GET", f"{BASE}/{pid}/lifecycle/history"); self.assertGreaterEqual(len(lh["history"]), 3)

    def test_raci_links_to_change_requests(self):
        pid = self.project(1)
        rid = self.submit(pid)[1]["request_id"]
        s, row = self.call("POST", f"{BASE}/{pid}/raci", {"level": "change_request", "item_key": rid, "role": "Architect", "letter": "R"}, role="project_manager")
        self.assertEqual((s, row["cells"]), (200, {"Architect": "R"}))
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/raci", {"level": "stage", "item_key": "9", "role": "Architect", "letter": "R"}, role="project_manager")[0], 422)
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/raci", {"level": "review_task", "item_key": "nope", "role": "Architect", "letter": "R"}, role="project_manager")[0], 404)
        self.assertEqual(self.call("POST", f"{BASE}/{pid}/raci", {"level": "change_request", "item_key": "CR-0000-000000", "role": "Architect", "letter": "R"}, role="project_manager")[0], 404)


if __name__ == "__main__":
    unittest.main()
