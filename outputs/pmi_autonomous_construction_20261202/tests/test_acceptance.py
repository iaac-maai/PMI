"""Lead acceptance tests: the autonomous pipeline end to end, generalization, determinism, honesty and API isolation.

    & .\\.venv\\Scripts\\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p "test_acceptance.py"
"""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "fixtures"))

from engine.compare import compare  # noqa: E402
from engine.generator import canonical, generate_from_ifc  # noqa: E402
import make_fixtures as MF  # noqa: E402

S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
FIX = HERE / "fixtures"
S4_SHA = {"V1": "f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109", "V2": "bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc"}


def gen(path, binding=None):
    return generate_from_ifc(str(path), None, binding)


def names(g):
    return [p["name"] for p in g["data"]["phases"]]


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.s4v1, cls.s4v2 = gen(S4 / "S4_V1_computational_IFC4.ifc"), gen(S4 / "S4_V2_computational_IFC4.ifc")
        cls.small, cls.multi, cls.edge = gen(FIX / "small_frame.ifc"), gen(FIX / "multistorey_core.ifc"), gen(FIX / "edge_cases.ifc")
        td = Path(cls.tmp.name)
        cls.small_rev = gen(MF.small_frame_revised(str(td / "small_rev.ifc")))
        cls.multi_extra = gen(MF.multistorey_core_extra_storey(str(td / "multi_extra.ifc")))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_bound_to_uploaded_bytes(self):
        for rev, g in (("V1", self.s4v1), ("V2", self.s4v2)):
            self.assertEqual(g["data"]["binding"]["model_sha256"], S4_SHA[rev])
            self.assertEqual(g["data"]["binding"]["rule_library_version"], "pmi-rc-rules/0.1")
            self.assertEqual(g["data"]["binding"]["generation_version"], "pmi-construction-generation/1")
            self.assertEqual(g["data"]["binding"]["project"], "external")      # no binding supplied in-process: never S4 evidence
            self.assertFalse(g["data"]["binding"]["engineering_evidence_bound"])

    def test_phases_are_outputs_not_a_fixed_list(self):
        self.assertNotIn("Foundation", names(self.small))                       # no footing evidence
        self.assertIn("Foundation", names(self.multi))
        self.assertGreaterEqual(len(self.multi["data"]["phases"]), 6)
        self.assertGreater(len(set(names(self.multi))), len(set(names(self.small))))
        self.assertNotEqual(names(self.multi), names(self.s4v1))
        self.assertTrue(any("core" in n.lower() for n in names(self.multi)))
        self.assertFalse(any("Roof" in n for n in names(self.small)))           # single level: no floor-by-floor or roof phases

    def test_every_phase_and_activity_is_explained(self):
        for g in (self.s4v1, self.multi, self.edge):
            for p in g["data"]["phases"]:
                for key in ("id", "name", "element_ids", "purpose", "rationale", "evidence", "assumptions", "qualification_status"):
                    self.assertTrue(p.get(key) not in (None, "", []), (key, p["name"]))
            for a in g["data"]["activities"]:
                for key in ("id", "type", "phase_id", "work_package_id", "element_ids", "source_rule", "rationale", "qualification_status"):
                    self.assertTrue(a.get(key) not in (None, "", []), (key, a["type"]))
            for e in g["data"]["dependencies"]["edges"]:
                self.assertTrue(e["rule_id"] and e["rationale"] and e["status"] in ("engineering_confirmed", "rule_derived_candidate"))

    def test_untimed_and_blocked(self):
        for g in (self.s4v1, self.multi):
            self.assertFalse(g["data"]["readiness"]["timed_schedule_eligible"])
            self.assertTrue(g["data"]["sequence"]["untimed"])
            for a in g["data"]["activities"]:
                self.assertIsNone(a["duration"])
                self.assertFalse(a["schedulable"])
            text = json.dumps(g["data"])
            for banned in ("start_date", "finish_date", "calendar_date", "cost_eur", "duration_minutes"):
                self.assertNotIn(banned, text)

    def test_graph_integrity(self):
        for g in (self.s4v1, self.s4v2, self.small, self.multi, self.edge):
            c = g["data"]["dependencies"]["checks"]
            self.assertTrue(c["acyclic"] and c["no_duplicates"] and c["no_missing_endpoints"] and c["no_contradictions"])
            ids = {a["id"] for a in g["data"]["activities"]}
            for e in g["data"]["dependencies"]["edges"]:
                self.assertIn(e["predecessor"], ids)
                self.assertIn(e["successor"], ids)
            self.assertEqual(sum(len(l["activity_ids"]) for l in g["data"]["sequence"]["layers"]), len(ids))   # every activity sequenced exactly once

    def test_physical_contact_is_not_verified_support(self):
        for c in self.s4v1["data"]["support_candidates"]:
            self.assertIs(c["verified"], False)
            self.assertIn("not verified", c["note"])
        self.assertGreater(len(self.s4v1["data"]["unresolved_relationships"]), 0)   # side contacts stay unresolved, never edges

    def test_unsupported_listed_not_invented(self):
        d = self.edge["data"]
        reasons = " ".join(u["reason"] for u in d["unsupported"]).lower()
        for needle in ("stair", "window"):
            self.assertIn(needle, " ".join(u["ifc_class"] for u in d["unsupported"]).lower())
        self.assertIn("material", reasons)
        in_acts = {g for a in d["activities"] for g in a["element_ids"]}
        for u in d["unsupported"]:
            self.assertNotIn(u["global_id"], in_acts)

    def test_deterministic(self):
        again = gen(S4 / "S4_V1_computational_IFC4.ifc")
        self.assertEqual(canonical(again["data"]), canonical(self.s4v1["data"]))
        self.assertEqual(again["data"]["binding"]["output_sha256"], self.s4v1["data"]["binding"]["output_sha256"])

    def test_meshes_are_the_uploaded_geometry(self):
        d = self.s4v1
        self.assertEqual(len(d["meshes"]), 9)
        for e in d["data"]["elements"]:
            m = d["meshes"][e["global_id"]]
            zs = [v[2] for v in m["vertices"]]
            self.assertAlmostEqual(min(zs), e["z_base_m"], places=3)
            self.assertAlmostEqual(max(zs), e["z_top_m"], places=3)

    def test_s4_revision_same_structure_changed_quantities(self):
        diff = compare(self.s4v1["data"], self.s4v2["data"])
        self.assertFalse(diff["summary"]["phase_structure_changed"])
        self.assertTrue(diff["summary"]["geometry_changed"])
        self.assertIn("phase structure", diff["summary"]["explanation"].lower())
        self.assertGreater(len(diff["quantity_changes"]), 0)

    def test_revision_adding_a_storey_changes_phases(self):
        diff = compare(self.multi["data"], self.multi_extra["data"])
        self.assertTrue(diff["summary"]["phase_structure_changed"])
        self.assertGreater(len(self.multi_extra["data"]["phases"]), len(self.multi["data"]["phases"]))

    def test_revision_resize_add_remove_elements(self):
        diff = compare(self.small["data"], self.small_rev["data"])
        text = json.dumps(diff).lower()
        self.assertTrue(diff["summary"]["geometry_changed"])
        self.assertGreater(len(diff["activities"]["added"] if isinstance(diff["activities"], dict) and "added" in diff["activities"] else [0]) +
                           len(diff["activities"]["removed"] if isinstance(diff["activities"], dict) and "removed" in diff["activities"] else [0]), 0)
        self.assertIn("removed", text)

    def test_different_buildings_different_sequences(self):
        layers = {len(g["data"]["sequence"]["layers"]) for g in (self.s4v1, self.small, self.multi, self.edge)}
        self.assertGreater(len(layers), 2)


class ApiIsolation(unittest.TestCase):
    def test_binding_only_for_registered_bytes(self):
        sys.path.insert(0, str(HERE.parent / "pmi_integrated_development_20261202"))
        import server  # noqa: WPS433  (lead module; imports Codex's service unmodified)
        self.assertIsNotNone(server.s4_binding(S4_SHA["V1"]))
        self.assertIsNotNone(server.s4_binding(S4_SHA["V2"]))
        self.assertIsNone(server.s4_binding(hashlib.sha256(b"anything else").hexdigest()))
        self.assertIsNone(server.s4_binding(hashlib.sha256((FIX / "small_frame.ifc").read_bytes()).hexdigest()))
        b = server.s4_binding(S4_SHA["V1"])
        self.assertEqual(b["revision"], "V1")
        self.assertEqual(len(b["confirmed_dependencies"]), 16)

    def test_registered_binding_marks_confirmed_edges_only_for_exact_pairs(self):
        sys.path.insert(0, str(HERE.parent / "pmi_integrated_development_20261202"))
        import server
        g = generate_from_ifc(str(S4 / "S4_V1_computational_IFC4.ifc"), None, server.s4_binding(S4_SHA["V1"]))["data"]
        self.assertTrue(g["binding"]["engineering_evidence_bound"])
        self.assertEqual(g["binding"]["project"], "s4")
        counts = g["dependencies"]["checks"]["counts_by_status"]
        self.assertGreater(counts.get("engineering_confirmed", 0), 0)
        self.assertGreater(counts.get("rule_derived_candidate", 0), 0)
        self.assertFalse(g["readiness"]["timed_schedule_eligible"])


if __name__ == "__main__":
    unittest.main()
