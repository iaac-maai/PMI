"""Decision Intelligence developer tests (not independent acceptance). Disposable stores only.

    python -B -m unittest test_decision
"""
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path

os.environ["PMI_DI2_MEMORY_DIR"] = tempfile.mkdtemp(prefix="pmi-di-api-")

import decision_core as core  # noqa: E402
import decision_store as store  # noqa: E402
import project_memory as pm  # noqa: E402
from objectives import Alternative, Objective, Receipt, Status, compare  # noqa: E402
from quantities import Result  # noqa: E402
from synthetic_alternatives import SyntheticAlternative, evaluate  # noqa: E402

SHA = "a" * 64


def spec_row(name, vector, feasibility="feasible"):
    outputs = {}
    for objective, value in zip(Objective, vector):
        outputs[objective] = Result(None if value is None else Decimal(value), "u", "b", core.State.MISSING if value is None else core.State.HYPOTHETICAL, ("synthetic:oracle",), "missing" if value is None else None)
    return SyntheticAlternative(name, SHA, feasibility, outputs)


class SpecificationOracle(unittest.TestCase):
    """The numerical oracle from the Decision Intelligence specification, against the vendored engine."""
    ROWS = [spec_row(n, v) for n, v in (("A", ("0.10", "0.60", "0.60")), ("B", ("0.60", "0.10", "0.60")), ("C", ("0.60", "0.60", "0.10")), ("D", ("0.30", "0.30", "0.30")), ("E", ("0.70", "0.70", "0.70")))] \
        + [spec_row("F", ("0.01", "0.01", "0.01"), "infeasible")]
    CRITERIA = {o: ("b", "u") for o in Objective}
    ANCHORS = {o: (Decimal(0), Decimal(1)) for o in Objective}

    def weights(self, c, e, t):
        return dict(zip(Objective, map(Decimal, (c, e, t))))

    def test_frontier_excludes_dominated_and_infeasible(self):
        result = evaluate(self.ROWS, self.CRITERIA)
        self.assertEqual(result["pareto"], ["A", "B", "C", "D"])
        self.assertNotIn("F", result["hypothetical_vectors"])

    def test_balanced_and_cost_heavy_leaders(self):
        third = core.weights_for("balanced", None)
        self.assertEqual(sum(third.values()), Decimal(1))
        self.assertEqual(evaluate(self.ROWS, self.CRITERIA, {Objective(k): v for k, v in third.items()}, self.ANCHORS)["selected"], ["D"])
        heavy = evaluate(self.ROWS, self.CRITERIA, self.weights("0.8", "0.1", "0.1"), self.ANCHORS)
        self.assertEqual((heavy["selected"], heavy["weighted_scores"]["A"]), (["A"], Decimal("0.200")))

    def test_ties_are_both_reported_and_missing_is_excluded_not_zero(self):
        tie = evaluate(self.ROWS + [spec_row("D2", ("0.30", "0.30", "0.30"))], self.CRITERIA, self.weights("0.3333", "0.3333", "0.3334"), self.ANCHORS)
        self.assertEqual(sorted(tie["selected"]), ["D", "D2"])
        missing = evaluate([spec_row("C", ("0.60", None, "0.10")), spec_row("D", ("0.30", "0.30", "0.30"))], self.CRITERIA)
        self.assertEqual(missing["pareto"], ["D"])
        self.assertIn("environment:missing", missing["excluded"]["C"])


class Adapter(unittest.TestCase):
    def cards(self, **kw):
        result = core.evaluate_synthetic(kw.pop("policy", "balanced"), **kw)
        return result, {a["id"]: a for a in result["alternatives"]}

    def test_engine_files_match_recorded_provenance(self):
        self.assertTrue(core.engine_provenance()["unmodified"])

    def test_single_priorities_have_different_leaders(self):
        leaders = {p: core.evaluate_synthetic(p)["leaders"] for p in ("cost", "environment", "time")}
        self.assertEqual(leaders, {"cost": ["SYN-B"], "environment": ["SYN-C"], "time": ["SYN-D"]})

    def test_gates_and_unavailable(self):
        result, cards = self.cards(policy="environment")
        self.assertEqual(cards["SYN-F"]["status"], "not_feasible")
        self.assertFalse(cards["SYN-F"]["selectable"])
        self.assertLess(cards["SYN-F"]["values"]["cost"], cards["SYN-REF"]["values"]["cost"])
        self.assertIsNone(cards["SYN-G"]["values"]["environment"])
        self.assertEqual(cards["SYN-G"]["status"], "unavailable_objective")
        self.assertEqual(cards["SYN-ORIG"]["status"], "context")
        for ident in ("SYN-F", "SYN-G", "SYN-ORIG"):
            self.assertNotIn(ident, result["pareto"] + result["leaders"])

    def test_dominated_alternative_names_its_dominator(self):
        _, cards = self.cards()
        self.assertEqual(cards["SYN-A"]["status"], "dominated")
        self.assertIn("SYN-D", cards["SYN-A"]["dominated_by"])

    def test_hard_limit_excludes_and_preference_only_reports(self):
        limit = {"max_working_hours": {"value": 550, "mode": "hard"}, "locked": {"value": ["construction_method"], "mode": "hard"}}
        result, cards = self.cards(policy="cost", constraints=limit)
        self.assertEqual([cards[i]["status"] for i in ("SYN-B", "SYN-D")], ["excluded_by_limit"] * 2)
        self.assertEqual(result["leaders"], ["SYN-REF"])
        soft = {k: {**v, "mode": "preference"} for k, v in limit.items()}
        result, cards = self.cards(policy="cost", constraints=soft)
        self.assertEqual(result["leaders"], ["SYN-B"])
        self.assertIn("violated", [c["state"] for c in cards["SYN-B"]["checks"]])

    def test_hard_completion_date_gives_no_recommendation(self):
        result, _ = self.cards(constraints={"completion_date": {"value": "2027-06-01", "mode": "hard"}})
        self.assertEqual((result["leaders"], result["recommendation"]), ([], None))
        self.assertTrue(result["no_recommendation_reason"])

    def test_weights_are_normalised_exactly(self):
        weights = core.weights_for("custom", {"cost": 1, "environment": 1, "time": 1})
        self.assertEqual(sum(weights.values()), Decimal(1))
        self.assertEqual(list(core.weights_for("custom", {"cost": 50, "environment": 0, "time": 50})), ["cost", "time"])
        for bad in ({"cost": 0, "environment": 0, "time": 0}, {"cost": 1}, {"cost": -1, "environment": 1, "time": 1}, {"cost": True, "environment": 1, "time": 1}):
            with self.assertRaises(core.DecisionError):
                core.weights_for("custom", bad)

    def test_invalid_constraints_are_refused(self):
        for bad in ({"max_budget": {"value": -1, "mode": "hard"}}, {"max_budget": {"value": 1, "mode": "soft"}}, {"locked": {"value": ["roof"], "mode": "hard"}}, {"other": {"value": 1, "mode": "hard"}}):
            with self.assertRaises(core.DecisionError, msg=bad):
                core.evaluate_synthetic("cost", constraints=bad)

    def test_nothing_claims_geometry_or_schedule(self):
        result = core.evaluate_synthetic("balanced")
        self.assertTrue(all(a["geometry"] is None and a["schedule"] is None for a in result["alternatives"]))
        self.assertEqual((result["hypothetical"], result["real_project_eligible"], result["scope"]), (True, False, "hypothetical_fixture_only"))
        self.assertNotIn("EUR", json.dumps(result))

    def test_unbound_trust_cannot_be_self_declared(self):
        row = Alternative("X", "p", SHA, "feasible", "made-up", tuple(Receipt(o, SHA, "b", "u", Status.QUALIFIED, Decimal(1), SHA, "made-up") for o in Objective))
        result = compare([row], "p", {o: ("b", "u") for o in Objective})
        self.assertEqual((result["selected"], "engineering_feasibility" in result["excluded"]["X"]), ([], True))


class Workflow(unittest.TestCase):
    def setUp(self):
        self.mem = pm.Memory(Path(tempfile.mkdtemp(prefix="pmi-di-store-")))
        self.pid = self.mem.create_project("decision test")["project_id"]

    def tearDown(self):
        for c in getattr(self.mem, "_conns", []):
            c.close()

    def snap(self, **kw):
        return store.create_snapshot(self.mem, self.pid, {"kind": "synthetic", "policy": "balanced", **kw}, "project_manager")[0]

    def act(self, snapshot, alternative, action, role="project_manager", **kw):
        body = {"snapshot_id": snapshot["snapshot_id"], "alternative_id": alternative, "action": action, "rationale": "because of the test", **kw}
        return store.act(self.mem, self.pid, body, role)

    def status(self, snapshot, alternative):
        return next(t["status"] for t in store.threads(self.mem, self.pid) if (t["snapshot_id"], t["alternative_id"]) == (snapshot["snapshot_id"], alternative))

    def refused(self, code, call):
        with self.assertRaises(pm.MemoryError_) as ctx:
            call()
        self.assertEqual(ctx.exception.code, code)

    def test_full_loop_is_recorded_and_chained(self):
        s = self.snap()
        self.act(s, "SYN-D", "select", acknowledged_limitations=True, actor="Pat")
        self.act(s, "SYN-D", "assign_verification", assignee="Sam", rationale="")
        self.act(s, "SYN-D", "professional_accept", "professional")
        self.act(s, "SYN-D", "submit_to_client", rationale="")
        self.act(s, "SYN-D", "client_request_changes", "client")
        self.assertEqual(self.status(s, "SYN-D"), "client_changes_requested")
        events = store._events(self.mem, self.pid)
        self.assertTrue(store.chain_valid(events))
        self.assertEqual(len(events), 5)
        first = events[0]["data"]
        self.assertTrue(first["rejected_alternatives"] and first["acknowledged_limitations"])
        self.assertEqual(first["content_sha256"], s["content_sha256"])
        self.assertTrue(any("HYPOTHETICAL" in r["summary"] for r in store.activity(self.mem, self.pid)))

    def test_roles_and_order_are_enforced(self):
        s = self.snap()
        self.refused("role_not_permitted", lambda: self.act(s, "SYN-D", "select", "client", acknowledged_limitations=True))
        self.refused("invalid_transition", lambda: self.act(s, "SYN-D", "submit_to_client"))
        self.refused("limitations_not_acknowledged", lambda: self.act(s, "SYN-D", "select"))
        self.refused("not_selectable", lambda: self.act(s, "SYN-F", "select", acknowledged_limitations=True))
        self.refused("invalid_action", lambda: self.act(s, "SYN-D", "approve_engineering"))
        self.refused("role_not_permitted", lambda: store.create_snapshot(self.mem, self.pid, {"kind": "synthetic"}, "client"))
        self.assertEqual(store._events(self.mem, self.pid), [])

    def test_stale_snapshot_and_supersession(self):
        old = self.snap()
        self.act(old, "SYN-B", "select", acknowledged_limitations=True)
        new = self.snap(policy="environment")
        self.refused("stale_snapshot", lambda: self.act(old, "SYN-C", "select", acknowledged_limitations=True))
        self.act(new, "SYN-C", "select", acknowledged_limitations=True)
        self.assertEqual((self.status(old, "SYN-B"), self.status(new, "SYN-C")), ("superseded", "selected"))
        self.assertEqual(store.snapshot(self.mem, self.pid, old["snapshot_id"])["result"]["policy"], "balanced")

    def test_idempotent_writes_and_preview_writes_nothing(self):
        store.evaluate(self.mem, self.pid, {"kind": "synthetic", "policy": "cost"})
        self.assertEqual(store.snapshots(self.mem, self.pid), [])
        a = self.snap(client_token="t1")
        b, created = store.create_snapshot(self.mem, self.pid, {"kind": "synthetic", "policy": "balanced", "client_token": "t1"}, "project_manager")
        self.assertEqual((created, b["snapshot_id"], len(store.snapshots(self.mem, self.pid))), (False, a["snapshot_id"], 1))
        self.act(a, "SYN-D", "select", acknowledged_limitations=True, client_token="e1")
        self.assertFalse(self.act(a, "SYN-D", "select", acknowledged_limitations=True, client_token="e1")["recorded"])
        self.assertEqual(len(store._events(self.mem, self.pid)), 1)

    def test_reused_key_with_different_payload_is_rejected(self):
        s = self.snap(client_token="k1")
        self.refused("idempotency_conflict", lambda: store.create_snapshot(self.mem, self.pid, {"kind": "synthetic", "policy": "cost", "client_token": "k1"}, "project_manager"))
        self.act(s, "SYN-D", "select", acknowledged_limitations=True, client_token="k2")
        self.refused("idempotency_conflict", lambda: self.act(s, "SYN-C", "select", acknowledged_limitations=True, client_token="k2"))
        self.assertEqual((len(store.snapshots(self.mem, self.pid)), len(store._events(self.mem, self.pid))), (1, 1))

    def test_decisions_survive_a_restart(self):
        s = self.snap()
        self.act(s, "SYN-D", "select", acknowledged_limitations=True)
        reopened = pm.Memory(self.mem.root)
        self.assertEqual(store.snapshot(reopened, self.pid, s["snapshot_id"])["content_sha256"], s["content_sha256"])
        self.assertEqual([t["status"] for t in store.threads(reopened, self.pid)], ["selected"])
        self.assertTrue(store.chain_valid(store._events(reopened, self.pid)))
        for c in getattr(reopened, "_conns", []):
            c.close()

    def test_records_cannot_be_altered(self):
        s = self.snap()
        self.act(s, "SYN-D", "select", acknowledged_limitations=True)
        for table in store.TABLES:
            if table == "decision_proposals":
                continue
            with self.assertRaises(Exception, msg=table):
                self.mem.db.execute(f"DELETE FROM {table}")

    def test_client_view_only_after_submission_and_without_rates(self):
        s = self.snap(constraints={"max_budget": {"value": 190000, "mode": "preference"}})
        self.act(s, "SYN-D", "select", acknowledged_limitations=True)
        self.assertEqual(store.client_view(self.mem, self.pid), [])
        self.act(s, "SYN-D", "assign_verification", assignee="Sam")
        self.act(s, "SYN-D", "professional_accept", "professional")
        self.act(s, "SYN-D", "submit_to_client")
        shown = json.dumps(store.client_view(self.mem, self.pid))
        self.assertIn("SYN-D", shown)
        for hidden in ('"rate"', "breakdown", "max_budget", "rate_overrides", "alternative_values"):
            self.assertNotIn(hidden, shown)

    def test_projects_are_isolated(self):
        s = self.snap()
        other = self.mem.create_project("other")["project_id"]
        self.refused("unknown_snapshot", lambda: store.snapshot(self.mem, other, s["snapshot_id"]))
        self.assertEqual((store.snapshots(self.mem, other), store.threads(self.mem, other)), ([], []))


class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import impact_server
        import memory_api
        from http.server import ThreadingHTTPServer
        cls.memory_api = memory_api
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), impact_server.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        cls.pid = cls.call("POST", "/api/v1/memory/projects", {"name": "http"}, "project_manager")[1]["project_id"]

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    @classmethod
    def call(cls, method, path, body=None, role="project_manager"):
        headers = {"X-PMI-Demo-Role": role}
        data = None
        if body is not None:
            data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
        try:
            with urllib.request.urlopen(urllib.request.Request(cls.base + path, data=data, headers=headers, method=method), timeout=60) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if r.headers.get("Content-Type", "").startswith("application/json") else raw)
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read() or b"{}")

    def test_routes_roles_and_assets(self):
        d = f"/api/v1/decision/projects/{self.pid}"
        self.assertTrue(self.call("GET", "/api/v1/decision/meta")[1]["engine"]["unmodified"])
        self.assertEqual(self.call("GET", d + "/context")[1]["consequences"], None)
        self.assertEqual(self.call("POST", d + "/preview", {"kind": "synthetic", "policy": "cost"})[1]["leaders"], ["SYN-B"])
        status, snap = self.call("POST", d + "/snapshots", {"kind": "synthetic", "policy": "balanced"})
        self.assertEqual(status, 201)
        for path in ("/context", "/snapshots", "/snapshots/" + snap["snapshot_id"], "/decisions", "/proposals"):
            self.assertEqual(self.call("GET", d + path, role="client")[0], 403, path)
        self.assertEqual(self.call("GET", d + "/client", role="client")[1]["proposals"], [])
        self.assertEqual(self.call("POST", d + "/preview", {"kind": "synthetic"}, role="client")[0], 403)
        self.assertEqual(self.call("POST", d + "/preview", {"kind": "revision", "a": "REV-0001", "b": "REV-0002"})[0], 404)
        self.assertEqual(self.call("GET", "/api/v1/decision/projects/" + "0" * 32 + "/context")[0], 404)
        activity = self.call("GET", f"/api/v1/memory/projects/{self.pid}/activity")[1]["activity"]
        self.assertIn("decision_intelligence", [row["kind"] for row in activity])
        for asset in ("/js/decision.js", "/css/decision.css"):
            self.assertEqual(self.call("GET", asset)[0], 200, asset)


class RealRevisions(unittest.TestCase):
    """Two registered Ahmed revisions: nothing is calculated, everything says why. Skipped if the files are absent."""
    FILES = [Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables") / f"PMI_Multistorey_V{i}.ifc" for i in (1, 2, 3)]

    @unittest.skipUnless(all(p.exists() for p in FILES), "Ahmed's IFC files are not on this machine")
    def test_unavailable_states_proposals_and_stale_evidence(self):
        mem = pm.Memory(Path(tempfile.mkdtemp(prefix="pmi-di-real-")))
        pid = mem.create_project("real")["project_id"]
        mem.submit_revision(pid, self.FILES[0].name, self.FILES[0].read_bytes())
        mem.submit_revision(pid, self.FILES[1].name, self.FILES[1].read_bytes())
        proposal, _ = store.add_proposal(mem, pid, {"title": "Pour level by level", "description": "Sequence the added storey separately.", "variables": {"Construction sequencing": "by level"},
                                                    "revised_revision_id": "REV-0002"}, "professional")
        body = {"kind": "revision", "a": "REV-0001", "b": "REV-0002", "policy": "balanced"}
        snap = store.create_snapshot(mem, pid, body, "project_manager")[0]
        result = snap["result"]
        self.assertEqual([a["id"] for a in result["alternatives"]], ["AS-REVISED", proposal["proposal_id"]])
        self.assertEqual((result["leaders"], result["pareto"], result["recommendation"]), ([], [], None))
        for card in result["alternatives"]:
            self.assertEqual(card["values"], {"cost": None, "environment": None, "time": None})
            self.assertIn("engineering_feasibility", card["engine_exclusion"])
        for unavailable in result["unavailable"].values():
            self.assertTrue(unavailable["reason"] and unavailable["required"] and unavailable["responsible"])
        store.act(mem, pid, {"snapshot_id": snap["snapshot_id"], "alternative_id": "AS-REVISED", "action": "select", "rationale": "go on", "acknowledged_limitations": True}, "project_manager")
        mem.submit_revision(pid, self.FILES[2].name, self.FILES[2].read_bytes())
        with self.assertRaises(pm.MemoryError_) as ctx:
            store.act(mem, pid, {"snapshot_id": snap["snapshot_id"], "alternative_id": "AS-REVISED", "action": "assign_verification", "assignee": "Sam"}, "project_manager")
        self.assertEqual(ctx.exception.code, "stale_evidence")
        for c in getattr(mem, "_conns", []):
            c.close()


if __name__ == "__main__":
    unittest.main()
