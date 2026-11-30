"""S4 v5 checks use pinned evidence and an isolated untimed lifecycle graph."""

import unittest
from collections import Counter
from dataclasses import replace
from pathlib import Path

from fixtures_engineering.lifecycle_frames import frame_graph
from pmi_core.construction import engineering_input, resource_lifecycle as lifecycle
from pmi_core.construction.workbook_v5 import adapt_v5

DELIVERY = (Path(__file__).resolve().parents[1] / "research/teammateB_handover"
            / "speckle_structural_test_01/workbooks/v5")


class V5WorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = adapt_v5(DELIVERY / "PMI_S4_Hypothetical_Engineering_Config_v5.xlsx",
                              DELIVERY / "Teammate_B_Decision_Log_v7.xlsx")

    def test_independent_totals_cover_every_face_and_bar_group(self):
        for version, values in {"V1": (74, 16, 12.320, 79.28, 0.72, 0, 80, 990.09717159),
                                "V2": (94, 24, 13.510, 84.31, 0.72, 0.72, 85.75, 1007.143202)}.items():
            with self.subTest(version=version):
                result = self.report["quantities"][version]
                keys = ("face_count", "contact_patch_count", "concrete_m3", "fb_base_m2",
                        "column_panel_m2", "temporary_stop_end_m2", "fb_staged_m2", "reinforcement_kg")
                for key, expected in zip(keys, values):
                    self.assertAlmostEqual(result[key], expected, places=7)

    def test_release_and_unresolved_strip_stay_distinct(self):
        for version, candidate in self.report["candidates"].items():
            doc = candidate["configuration"]
            self.assertTrue(engineering_input.validate(doc).ok)
            self.assertFalse(candidate["execution_authorized"])
            self.assertFalse(candidate["assessment"]["ready"])
            self.assertEqual(sum(candidate["blocker_counts"].values()), 28)
            source = doc["versions"][version]
            holds = {row["hold_id"]: row for row in source["holds"]}
            self.assertEqual(holds["B01-release"]["duration_hours"]["value"], 168)
            self.assertEqual(holds["B01-cure"]["duration_hours"]["value"], 24)
            self.assertEqual(holds["B01-strip"]["duration_hours"]["state"], "MISSING")
            self.assertEqual(candidate["intake"]["joint_preparation"]["method"], None)
            self.assertFalse(any("dependency" in row for row in source["support_relationships"]))

    def test_only_v2_declares_column_strip_to_slab_form(self):
        for version, candidate in self.report["candidates"].items():
            roles = Counter(e["role"] for e in candidate["intake"]["dependency_candidates"])
            self.assertEqual(roles, {"support": 12, "resource_retention": 4,
                                     **({"stop_end_removal": 4} if version == "V2" else {})})
            for event in candidate["intake"]["dependency_candidates"]:
                self.assertIsNone(event["lag_minutes"])
                self.assertIsNone(event["lag_basis"])
                if event["role"] == "stop_end_removal":
                    self.assertEqual((event["predecessor_event"], event["successor_event"]), ("STRIP", "FORM"))
                    self.assertEqual(event["proposed_lag"]["lag_minutes"], 0)
                    self.assertEqual(event["proposed_lag"]["lag_basis"], "elapsed")
                    self.assertFalse(event["proposed_lag"]["execution_authorized"])
                    self.assertEqual(event["proposed_lag"]["status"], "PENDING_ENGINEERING_CONFIRMATION")

    def test_v5_uses_unique_abstract_sets_and_version_specific_bundles(self):
        for version, candidate in self.report["candidates"].items():
            source = candidate["configuration"]["versions"][version]
            prop = next(p["capacity"] for p in source["resources"] if p["pool_id"] == "PROPS")
            needed = {guid for guid, e in source["elements"].items() if e["requires_props"]["value"]}
            self.assertEqual(prop["state"], "SYNTHETIC_SET_PER_ELEMENT")
            self.assertEqual(set(prop["element_sets"]), needed)
            self.assertEqual(len(set(prop["element_sets"].values())), 5)
            self.assertIsNone(candidate["intake"]["prop_abstraction"]["physical_capacity"])
            self.assertEqual(len(source["stop_end_bundles"]), 4 if version == "V2" else 0)
            self.assertFalse(any(b["path"].endswith((".PROPS", ".stop_end_sets"))
                                 for b in candidate["assessment"]["blockers"]))

    def test_synthetic_retention_and_v2_stop_end_gate(self):
        for version in ("V1", "V2"):
            for beam_sets in (2, 4):
                with self.subTest(version=version, beam_sets=beam_sets):
                    graph = frame_graph(beam_sets=beam_sets)
                    refs = tuple(lifecycle.Reservation(f"B{i}-props", "BEAM-PROPS", 1, f"B{i}:FORM", f"B{i}:STRIP")
                                 for i in range(1, 5))
                    extra = tuple((f"C{i}:STRIP", "S1:FORM") for i in range(1, 5)) if version == "V2" else ()
                    graph = replace(graph, edges=graph.edges + extra,
                                    pools=graph.pools + (lifecycle.ResourcePool("BEAM-PROPS", 4),
                                                         lifecycle.ResourcePool("SLAB-PROPS", 1)),
                                    reservations=graph.reservations + refs + (
                                        lifecycle.Reservation("S1-props", "SLAB-PROPS", 1, "S1:FORM", "S1:STRIP"),))
                    result = lifecycle.analyze(graph)
                    self.assertEqual(result.status, "FEASIBLE" if beam_sets == 4 else "INFEASIBLE")
                    if result.witness_order:
                        order = result.witness_order
                        for i in range(1, 5):
                            self.assertLess(order.index(f"B{i}:RELEASE"), order.index("S1:FORM"))
                            self.assertLess(order.index("S1:STRIP"), order.index(f"B{i}:STRIP"))
                            if extra:
                                self.assertLess(order.index(f"C{i}:STRIP"), order.index("S1:FORM"))
