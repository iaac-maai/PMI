"""Isolated controls for bundled sets, concrete supply and joint readiness."""

import copy
import unittest

from fixtures_engineering import builders as b
from pmi_core.construction import engineering_input as engineering
from pmi_core.construction import multistorey, resource_lifecycle as lifecycle
from pmi_core.construction.joint_preparation import assess_joint_preparation


class BundleControls(unittest.TestCase):
    def setup_bundle(self):
        doc = b.valid_document()
        version = doc["versions"]["V1"]
        version["elements"][b.C1]["formwork"]["F-B"]["temporary_stop_end_m2"] = b.provided(0.18)
        owner = next(p["pool_id"] for p in version["resources"] if p["category"] == "formwork_sets")
        version["stop_end_bundles"] = [
            {"element_global_id": b.C1, "owner_pool_id": owner, "provenance": b.prov()}]
        return doc, version, owner

    def test_bundled_area_is_traced_with_one_owner_reservation(self):
        doc, version, owner = self.setup_bundle()
        result = engineering.assess(doc)
        self.assertTrue(result.validation.ok, result.validation.issues)
        self.assertFalse(any("STOP-END" in item.path or "stop_end_sets" in item.path for item in result.blockers
                             if item.path.startswith("versions.V1")))
        typed = result.validation.model.versions["V1"]
        auto = multistorey._lifecycle(typed, (), ())
        self.assertEqual([(r.pool_id, r.units, r.acquire_event, r.release_event) for r in auto.reservations],
                         [(owner, 1, f"{b.C1}:FORM", f"{b.C1}:STRIP")])
        explicit = lifecycle.Reservation("user-supplied", owner, 1, f"{b.C1}:FORM", f"{b.C1}:STRIP")
        self.assertEqual(multistorey._lifecycle(typed, (explicit,), ()).reservations, (explicit,))
        self.assertEqual(version["elements"][b.C1]["formwork"]["F-B"]["temporary_stop_end_m2"]["value"], 0.18)

    def test_duplicate_owner_and_missing_owner_are_refused(self):
        doc, version, _ = self.setup_bundle()
        version["stop_end_bundles"].append(copy.deepcopy(version["stop_end_bundles"][0]))
        self.assertIn("DUPLICATE_STOP_END_OWNER", {issue.code for issue in engineering.validate(doc).issues})
        version["stop_end_bundles"][0]["owner_pool_id"] = "MISSING-POOL"
        self.assertIn("INVALID_BUNDLE_OWNER", {issue.code for issue in engineering.validate(doc).issues})

    def test_independent_reservation_for_bundled_element_is_refused(self):
        doc, version, owner = self.setup_bundle()
        version["resources"].append({"pool_id": "SEPARATE-STOP", "category": "stop_end_sets",
                                     "capacity": b.capacity(1)})
        typed = engineering.validate(doc).model.versions["V1"]
        own = lifecycle.Reservation("column", owner, 1, f"{b.C1}:FORM", f"{b.C1}:STRIP")
        duplicate = lifecycle.Reservation("extra", "SEPARATE-STOP", 1, f"{b.C1}:FORM", f"{b.C1}:STRIP")
        with self.assertRaisesRegex(ValueError, "exactly one owner"):
            multistorey._lifecycle(typed, (own, duplicate), ())
        # Another element without a declaration still needs its own capacity.
        version["resources"] = [p for p in version["resources"] if p["category"] != "stop_end_sets"]
        version["elements"][b.C2]["formwork"]["F-B"]["temporary_stop_end_m2"] = b.provided(0.5)
        self.assertTrue(any(item.path == "versions.V1.resources.stop_end_sets"
                            for item in engineering.assess(doc).blockers))

    def test_named_abstract_prop_sets_are_acquired_and_released_separately(self):
        doc = b.valid_document()
        v = doc["versions"]["V1"]
        props = next(p for p in v["resources"] if p["category"] == "props")
        props["capacity"] = {"state": "SYNTHETIC_SET_PER_ELEMENT", "label": "SYNTHETIC_FIXTURE",
                             "synthetic_option": True, "element_sets": {b.B1: "beam-set", b.S1: "slab-set"},
                             "provenance": b.prov()}
        parsed = engineering.validate(doc)
        self.assertTrue(parsed.ok)
        graph = multistorey._lifecycle(parsed.model.versions["V1"], (), ((f"{b.S1}:STRIP", f"{b.B1}:STRIP"),))
        prop_ids = {p.pool_id for p in graph.pools if p.pool_id.startswith(props["pool_id"] + "/")}
        self.assertEqual(len(prop_ids), 2)
        self.assertEqual({(r.acquire_event, r.release_event) for r in graph.reservations},
                         {(f"{b.B1}:FORM", f"{b.B1}:STRIP"), (f"{b.S1}:FORM", f"{b.S1}:STRIP")})
        self.assertEqual(lifecycle.analyze(graph).status, "FEASIBLE")

    def test_concrete_supply_capacity_is_explicit_and_does_not_supplant_crew(self):
        doc = b.ready_document()
        v = doc["versions"]["V1"]
        supply = next(p for p in v["resources"] if p["category"] == "concrete_delivery")
        supply["capacity"] = {"state": "MISSING"}
        assess = engineering.assess(doc)
        self.assertTrue(any(bk.path.endswith(f'.{supply["pool_id"]}') for bk in assess.blockers))
        supply["capacity"] = {"state": "UNCONSTRAINED", "provenance": b.prov()}
        self.assertTrue(engineering.assess(doc).ready)
        v["resources"] = [p for p in v["resources"] if p["category"] != "crew"]
        self.assertTrue(any(bk.path == "versions.V1.resources.crew" for bk in engineering.assess(doc).blockers))
        supply["capacity"]["count"] = 0
        self.assertIn("CAPACITY_STATE_CONFLICT", {issue.code for issue in engineering.validate(doc).issues})


def joint():
    return {
        "interface_id": "synthetic-interface", "element_global_ids": [b.C1, b.B1], "orientation": "vertical",
        "quantity": {"value": 0.5, "unit": "m2"}, "requirement_source": "engineering_declaration",
        "method": "synthetic test procedure",
        "effort": {"basis": "productivity", "value": 2, "unit": "m2/crew_h"},
        "inspection": {"condition": "synthetic check", "evidence_ref": "synthetic fixture"},
        "dependencies": {"after": {"element_global_id": b.C1, "event": "STRIP"},
                         "before": {"element_global_id": b.B1, "event": "POUR"}},
        "provenance": b.prov(),
    }


class JointControls(unittest.TestCase):
    def test_positive_effort_and_explicit_dependencies_in_both_geometries(self):
        for orientation in ("vertical", "horizontal"):
            doc = joint()
            doc["orientation"] = orientation
            self.assertEqual(assess_joint_preparation([doc], {b.C1, b.B1}), [])
            doc["effort"] = {"basis": "explicit_effort", "value": 1, "unit": "crew_h"}
            self.assertEqual(assess_joint_preparation([doc], {b.C1, b.B1}), [])

    def test_geometry_only_and_zero_effort_are_blocked(self):
        doc = joint()
        doc["requirement_source"] = "geometric_contact"
        doc["method"] = None
        doc["effort"]["value"] = 0
        doc["inspection"]["condition"] = None
        doc["dependencies"]["after"]["element_global_id"] = b.B1
        self.assertEqual({r.code for r in assess_joint_preparation([doc], {b.C1, b.B1})},
                         {"INVALID_VALUE", "JOINT_METHOD_MISSING", "INVALID_JOINT_MEASURE",
                          "JOINT_INSPECTION_MISSING", "JOINT_DEPENDENCY_SELF"})

    def test_required_joint_cannot_be_silently_dropped(self):
        issues = assess_joint_preparation([], {b.C1, b.B1}, required_interface_ids={"v2-cap"})
        self.assertEqual([(row.code, row.path) for row in issues],
                         [("JOINT_DECLARATION_MISSING", "joint_preparation.v2-cap")])
