"""Project-memory tests: persistence, immutability, content addressing, duplicates, history, decisions, RACI, rule-based review tasks."""
import shutil, sqlite3, tempfile, unittest
from pathlib import Path

import project_memory as pm

M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
HAVE = all((M / f"PMI_Multistorey_V{i}.ifc").is_file() for i in (1, 2, 3))
V = {i: (M / f"PMI_Multistorey_V{i}.ifc").read_bytes() for i in (1, 2, 3)} if HAVE else {}


def fake_payload(a="aa", b="bb", identical=False, added=True):
    ctx = {"baseline_sha256": a, "revised_sha256": b, "baseline_graph_sha256": "g1", "revised_graph_sha256": "g2", "autonomous_generation_version": "gen-x", "impact_rule_version": "rule-x",
           "qualification_status": "untimed_impact_requires_engineering_review", "engineering_evidence_version": None, "engineering_approvals_pending": 88, "d13_active": True}
    data = {"identical_bytes": identical, "counts": {"total": 3}, "architectural_changes": [] if identical else [
        {"element_id": "E1", "ifc_class": "IfcColumn", "source_status": "added"}, {"element_id": "E2", "ifc_class": "IfcBeam", "source_status": "added"},
        {"element_id": "E3", "ifc_class": "IfcSlab", "source_status": "modified"}, {"element_id": "E4", "ifc_class": "IfcSlab", "source_status": "removed"}],
        "graph_changes": {"storeys": {"added": [{"name": "L04"}] if added else [], "removed": []}},
        "phases": [{"id": "p1", "revised_phase_id": "p1", "name": "Vertical structure - lift 4", "status": "NEW_PHASE", "element_ids": ["E1"], "affected_activity_ids": ["a1", "a2"]},
                   {"id": "p2", "revised_phase_id": "p2", "name": "Horizontal structure above lift 3", "status": "DIRECTLY_AFFECTED", "element_ids": ["E2"], "affected_activity_ids": ["a3"]},
                   {"id": "p3", "name": "Foundation", "status": "NO_IDENTIFIED_IMPACT", "element_ids": [], "affected_activity_ids": []}]}
    return {"context": ctx, "data": data}


def FE(pa, pb, na, nb, sa, sb):
    return fake_payload(sa, sb)


@unittest.skipUnless(HAVE, "Ahmed's multistorey IFCs not found on the Desktop")
class Memory(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pmi-mem-")); self.m = pm.Memory(self.tmp)
        self.p = self.m.create_project("Multistorey rehearsal", actor="Rehearsal user")["project_id"]

    def tearDown(self):
        self.m.close(); shutil.rmtree(self.tmp, ignore_errors=True)

    def submit_all(self):
        return [self.m.submit_revision(self.p, f"PMI_Multistorey_V{i}.ifc", V[i], source_application="Rhino connector" if i > 1 else "browser upload", author="Ahmed" if i > 1 else None)["revision"] for i in (1, 2, 3)]

    def test_revisions_are_stable_chained_and_fingerprinted(self):
        r1, r2, r3 = self.submit_all()
        self.assertEqual([r["revision_id"] for r in (r1, r2, r3)], ["REV-0001", "REV-0002", "REV-0003"])
        self.assertEqual((r1["parent_revision_id"], r2["parent_revision_id"], r3["parent_revision_id"]), (None, "REV-0001", "REV-0002"))
        import hashlib
        self.assertEqual(r3["ifc_sha256"], hashlib.sha256(V[3]).hexdigest())
        self.assertEqual((r1["author_kind"], r2["author_kind"], r2["source_application"]), ("unknown", "declared_not_authenticated", "Rhino connector"))
        for i, r in zip((1, 2, 3), (r1, r2, r3)):
            self.assertEqual(self.m.get_ifc(self.p, r["revision_id"]), V[i])      # recovery of every previous model, byte for byte

    def test_inventory_is_read_from_the_ifc(self):
        self.submit_all()
        inv3 = self.m.cards(self.p)["revisions"][2]["inventory"]; inv1 = self.m.cards(self.p)["revisions"][0]["inventory"]
        self.assertEqual(inv3["element_total"] - inv1["element_total"], 30); self.assertEqual(len(inv3["storeys"]) - len(inv1["storeys"]), 1)
        self.assertEqual(sum(inv3["element_counts"].values()), inv3["element_total"])

    def test_duplicate_submission_and_reversion(self):
        r1, r2, r3 = self.submit_all()
        d = self.m.submit_revision(self.p, "again.ifc", V[3]); self.assertTrue(d["duplicate"]); self.assertFalse(d["created"]); self.assertEqual(d["revision"]["revision_id"], "REV-0003")
        self.assertEqual(len(self.m.revisions(self.p)), 3)
        back = self.m.submit_revision(self.p, "PMI_Multistorey_V1_again.ifc", V[1]); self.assertTrue(back["created"]); self.assertEqual(back["reversion_of"], "REV-0001")
        self.assertEqual(back["revision"]["parent_revision_id"], "REV-0003")
        files = list((self.tmp / "ifc").rglob("*.ifc")); self.assertEqual(len(files), 3)       # content-addressed: three distinct payloads, no copies

    def test_content_store_never_overwrites_or_accepts_corruption(self):
        r1 = self.submit_all()[0]
        f = self.m._ifc_path(r1["ifc_sha256"]); f.write_bytes(b"tampered")
        with self.assertRaises(pm.MemoryError_) as c: self.m.get_ifc(self.p, "REV-0001")
        self.assertEqual(c.exception.code, "store_corrupt"); self.assertEqual(f.read_bytes(), b"tampered")      # not silently rewritten
        extra = self.m.submit_revision(self.p, "x.ifc", V[1] + b"\n")   # different bytes get their own address; the tampered file is untouched
        self.assertTrue(extra["created"]); self.assertEqual(f.read_bytes(), b"tampered")

    def test_rows_are_append_only(self):
        self.submit_all(); self.m.record_decision(self.p, "REV-0002", "revision_review", "request_changes", "needs engineering review", actor="PM")
        cid = self.m.compare(self.p, "REV-0001", "REV-0002", FE)["comparison_id"]
        for sql in ("UPDATE revisions SET filename='x'", "DELETE FROM revisions", "UPDATE artifacts SET kind='x'", "DELETE FROM artifacts", "UPDATE comparisons SET rev_a='x'", "DELETE FROM comparisons",
                    "UPDATE decisions SET rationale='x'", "DELETE FROM decisions", "DELETE FROM projects"):
            with self.assertRaises(sqlite3.IntegrityError, msg=sql): self.m.db.execute(sql)
        self.assertTrue(cid)

    def test_persistence_across_restart(self):
        self.submit_all(); cid = self.m.compare(self.p, "REV-0001", "REV-0003", FE)["comparison_id"]
        self.m.record_decision(self.p, "REV-0003", "client_scope", "approve_scope_change", "client wants the extra storey", actor="Client rep")
        self.m.set_raci(self.p, "stage", "5", "Contractor", "R"); self.m.set_active(self.p, "REV-0002")
        before = self.m.cards(self.p); self.m.close()
        m2 = pm.Memory(self.tmp); self.m = m2
        after = m2.cards(self.p); self.assertEqual(before, after)
        self.assertEqual(m2.get_comparison(self.p, cid)["payload"]["data"]["counts"], {"total": 3});self.assertEqual(m2.pointers(self.p)["active_viewed"], "REV-0002")
        self.assertEqual(m2.get_ifc(self.p, "REV-0001"), V[1]); self.assertTrue(m2.verify_chain(self.p)["valid"]); self.assertEqual(len(m2.raci_matrix(self.p)), 1)
        self.assertEqual([p["project_id"] for p in m2.list_projects()], [self.p])

    def test_four_distinct_revision_pointers_and_no_automatic_approval(self):
        self.submit_all(); p = self.m.pointers(self.p)
        self.assertEqual((p["original_baseline"], p["latest_submitted"], p["active_viewed"], p["latest_formally_accepted"]), ("REV-0001", "REV-0003", "REV-0001", None))
        self.m.set_active(self.p, "REV-0002"); self.assertEqual(self.m.pointers(self.p)["active_viewed"], "REV-0002")
        self.assertEqual({c["review_status"] for c in self.m.cards(self.p)["revisions"]}, {"unreviewed"})
        self.m.record_decision(self.p, "REV-0002", "revision_review", "accept_revision", "reviewed by the project manager", actor="PM")
        self.assertEqual(self.m.pointers(self.p)["latest_formally_accepted"], "REV-0002")
        self.assertEqual(self.m.pointers(self.p)["latest_submitted"], "REV-0003")

    def test_compare_any_two_revisions_stored_and_not_regenerated(self):
        self.submit_all(); calls = []
        def engine(*a): calls.append(a); return FE(*a)
        c1 = self.m.compare(self.p, "REV-0002", "REV-0003", engine); c2 = self.m.compare(self.p, "REV-0002", "REV-0003", engine)
        self.assertEqual(len(calls), 1); self.assertTrue(c2["reused"]); self.assertEqual(c1["comparison_id"], c2["comparison_id"])
        fp_old = c1["engine_fingerprint"]; self.m.engine = "newrules" + "0" * 57          # the engine changes later...
        again = self.m.get_comparison(self.p, c1["comparison_id"]); self.assertEqual(again["engine_fingerprint"], fp_old); self.assertEqual(again["payload_sha256"], c1["payload_sha256"])   # ...history keeps its own fingerprint
        c3 = self.m.compare(self.p, "REV-0002", "REV-0003", engine, force_new=True); self.assertEqual(len(calls), 2); self.assertEqual(c3["engine_fingerprint"], self.m.engine); self.assertNotEqual(c3["comparison_id"], c1["comparison_id"])
        self.assertEqual(len(self.m.comparisons(self.p)), 2)
        same = self.m.compare(self.p, "REV-0001", "REV-0001", lambda pa, pb, na, nb, sa, sb: fake_payload(sa, sb, identical=True)); self.assertTrue(same["summary"]["identical_bytes"])   # identical-file control
        kinds = {a["kind"] for a in self.m.artifacts(self.p, "REV-0003", with_payload=False)}; self.assertTrue({"inventory", "construction_graph_ref", "engineering_refs"} <= kinds)

    def test_decision_history_is_a_verifiable_hash_chain(self):
        self.submit_all()
        for i in range(3): self.m.record_decision(self.p, "REV-0003", "client_scope", "defer_scope_change", f"deferred {i}", evidence={"n": i}, actor="Client rep")
        self.assertEqual(self.m.verify_chain(self.p), {"valid": True, "entries": 3})
        self.m.db.execute("DROP TRIGGER decisions_no_update"); self.m.db.execute("UPDATE decisions SET rationale='rewritten' WHERE decision_id=2")
        v = self.m.verify_chain(self.p); self.assertFalse(v["valid"]); self.assertEqual(v["broken_at_decision_id"], 2)
        with self.assertRaises(pm.MemoryError_): self.m.record_decision(self.p, "REV-0003", "client_scope", "accept_revision", "wrong vocabulary")
        with self.assertRaises(pm.MemoryError_): self.m.record_decision(self.p, "REV-0003", "client_scope", "defer_scope_change", "")
        self.assertEqual(self.m.decisions(self.p)[0]["actor_kind"], "declared_not_authenticated")
        self.assertTrue(pm.QUALIFICATION["d13_active"]); self.assertFalse(hasattr(self.m, "approve_engineering"))

    def test_raci_validation_and_history(self):
        m, p = self.m, self.p
        self.assertEqual(m.set_raci(p, "stage", "4", "Structural engineer", "R")["status"], "incomplete_draft")
        r = m.set_raci(p, "stage", "4", "Architect", "A"); self.assertEqual((r["status"], r["problems"]), ("complete", []))
        r = m.set_raci(p, "stage", "4", "Project manager", "A"); self.assertEqual(r["status"], "incomplete_draft"); self.assertIn("2 Accountable", r["problems"][0])
        r = m.set_raci(p, "stage", "4", "Project manager", ""); self.assertEqual(r["status"], "complete")
        self.assertEqual(len(m.raci_history(p)), 4)
        with self.assertRaises(pm.MemoryError_): m.set_raci(p, "stage", "4", "Wizard", "R")
        with self.assertRaises(pm.MemoryError_): m.set_raci(p, "stage", "4", "Client", "X")
        self.assertEqual({c.split()[0] for c in pm.ROLES}, {"Client", "Architect", "Structural", "MEP", "Quantity", "Contractor", "Project", "BIM", "Facilities"})

    def test_rule_based_review_tasks(self):
        self.submit_all(); c = self.m.compare(self.p, "REV-0001", "REV-0003", FE)
        tasks = pm.propose_tasks(c["payload"]); rules = {t["rule_id"] for t in tasks}
        self.assertEqual(rules, {"RR-01", "RR-02", "RR-03", "RR-04", "RR-05", "RR-06"})
        self.assertTrue(all(t["explanation"].startswith("Rule RR-") and "not trained AI" in t["explanation"] for t in tasks))
        made = self.m.create_tasks(self.p, c["comparison_id"], tasks); self.assertEqual(len(made), len(tasks)); self.assertEqual(self.m.create_tasks(self.p, c["comparison_id"], tasks), [])   # idempotent
        t = self.m.task(made[0]); self.assertEqual((t["trigger_revision_id"], t["compared_to_revision_id"], t["status"], t["assignee"]), ("REV-0003", "REV-0001", "proposed", None)); self.assertTrue(t["element_gids"])
        with self.assertRaises(pm.MemoryError_): self.m.task_event(made[0], "assign", actor="PM")                  # no automatic or empty assignment
        t = self.m.task_event(made[0], "assign", actor="PM", assignee="Dr Example"); self.assertEqual((t["status"], t["assignee"]), ("assigned", "Dr Example"))
        self.m.task_event(made[0], "comment", actor="Architect", body="needs a site check"); t = self.m.task_event(made[0], "status", actor="PM", to_status="in_review")
        self.assertEqual([e["kind"] for e in t["events"]], ["created", "assign", "comment", "status"]); self.assertEqual(t["status"], "in_review")
        with self.assertRaises(sqlite3.IntegrityError): self.m.db.execute("UPDATE task_events SET body='x'")
        self.assertEqual(pm.propose_tasks(fake_payload(identical=True)), [])                                      # identical files: no tasks
        self.assertFalse([t for t in tasks if "support" in t["explanation"].lower() and "verified structural support" not in t["explanation"].lower() and "contact" in t["explanation"].lower()])

    def test_prediction_artifact_keeps_inputs_outputs_and_fingerprints(self):
        self.submit_all(); res = {"request_id": "abc", "prediction": 29.9, "inputs": [{"feature": "AreaSite", "value": 1}], "input_sha256": "x", "model": {"weights_sha256": "w"}, "binding": {"project_id": "p", "revision_id": "r"}}
        self.m.record_prediction(self.p, "REV-0002", res); a = self.m.artifacts(self.p, "REV-0002", "prediction")[0]["payload"]
        self.assertEqual((a["prediction"], a["model"]["weights_sha256"]), (29.9, "w")); self.assertIn("not distributed across RIBA stages", a["note"])

    def test_real_engine_v1_to_v3_and_tasks(self):
        import impact_server as srv
        def engine(pa, pb, na, nb, sa, sb):
            response, _ = srv.compute([pa, pb], [na, nb], [sa, sb], "b" * 32, "c" * 32); return response
        self.submit_all(); c = self.m.compare(self.p, "REV-0001", "REV-0003", engine)
        s = c["summary"]; self.assertEqual((s["architectural_change_count"], s["storeys_added"], len(s["new_phases"])), (31, ["L04"], 2))   # 30 added elements + 1 other recorded change
        tasks = pm.propose_tasks(c["payload"]); self.assertTrue({"RR-01", "RR-02", "RR-05", "RR-06"} <= {t["rule_id"] for t in tasks})
        rr2 = next(t for t in tasks if t["rule_id"] == "RR-02"); self.assertEqual(len(rr2["element_gids"]), 30)
        self.assertEqual(self.m.compare(self.p, "REV-0001", "REV-0003", engine)["reused"], True)
        v = self.m.compare(self.p, "REV-0001", "REV-0002", engine); self.assertIsNotNone(v["summary"])


if __name__ == "__main__":
    unittest.main()
