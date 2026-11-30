"""T12 qualification uses two isolated IFC storeys and untimed fixture events."""

import hashlib
import tempfile
import unittest
from pathlib import Path

import ifcopenshell
import ifcopenshell.guid

import geometry_fixtures
from fixtures_engineering import builders as b
from pmi_core.construction import multistorey
from pmi_core.construction.resource_lifecycle import Reservation


class MultistoreyTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.source = Path(folder) / "synthetic.ifc"
        guids = (b.C1, b.C2)
        geometry_fixtures.write_columns_ifc(
            self.source, [{"profile": "rect", "guid": gid, "location": (2.0 * i, 0, 3.5 * i)}
                          for i, gid in enumerate(guids)])
        model = ifcopenshell.open(str(self.source))
        document = b.valid_document()
        data = document["versions"]["V1"]
        del document["versions"]["V2"]
        material = model.create_entity("IfcMaterial", Name="C30/37")
        for gid, storey in zip(guids, data["storeys"]):
            ifc_storey = model.create_entity("IfcBuildingStorey", GlobalId=storey["storey_global_id"],
                                             Name=storey["name"], Elevation=storey["elevation_m"])
            column = model.by_guid(gid)
            model.create_entity("IfcRelContainedInSpatialStructure", GlobalId=ifcopenshell.guid.new(),
                                RelatedElements=[column], RelatingStructure=ifc_storey)
            model.create_entity("IfcRelAssociatesMaterial", GlobalId=ifcopenshell.guid.new(),
                                RelatedObjects=[column], RelatingMaterial=material)
            data["elements"][gid]["storey_global_id"] = storey["storey_global_id"]
        model.write(str(self.source))
        data["source_sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        data["elements"] = {gid: data["elements"][gid] for gid in guids}
        data["holds"] = [h for h in data["holds"] if h["element_global_id"] in guids]
        data["support_relationships"] = []
        self.register = data
        self.document = document

    def qualify(self, **kwargs):
        return multistorey.qualify_multistorey(self.source, self.document, "V1", **kwargs)

    def test_packages_use_explicit_method_and_version_bound_storey_ids(self):
        result = self.qualify()
        self.assertEqual(result["source_issues"], [])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(len(result["storeys"]), 2)
        self.assertEqual(len(result["packages"]), 2)
        package = result["packages"][0]
        self.assertEqual((package["evidence_rule_id"], package["routing_rule_id"]), ("CR06", "CR05"))
        self.assertEqual(package["strength_designation"], "C30/37")
        self.assertEqual(package["approval_state"], "PENDING")
        self.assertEqual(package["formwork"]["F-B"]["standard_formwork_m2"]["value"], 10)
        self.assertEqual(package["reinforcement"]["total_kg"]["provenance"]["approval_state"], "PENDING")
        self.assertEqual(package["method_provenance"]["input_state"], "hypothetical_fixture")
        before = {s["pmi_storey_id"] for s in result["storeys"]}
        self.source.write_bytes(self.source.read_bytes() + b"\n")
        self.register["source_sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        after = {s["pmi_storey_id"] for s in self.qualify()["storeys"]}
        self.assertEqual(len(after), 2)
        self.assertFalse(before & after)

    def test_storey_and_source_mismatches_stop_package_candidates(self):
        self.register["elements"][b.C2]["storey_global_id"] = self.register["storeys"][0]["storey_global_id"]
        result = self.qualify()
        self.assertEqual(result["source_issues"], [f"STOREY_CONTAINMENT_CONFLICT {b.C2}"])
        self.assertEqual(result["packages"], [])
        self.register["source_sha256"] = "0" * 64
        self.assertEqual(self.qualify()["source_issues"], ["SOURCE_SHA_MISMATCH"])

    def test_catalogue_compatibility_rejects_mismatched_selected_designation(self):
        spec = b.ready_document()["concrete_specification"]
        self.document["concrete_specification"] = spec
        self.assertEqual(self.qualify()["catalogue_issues"], [])
        spec["design_code_designation"] = b.provided("HA-30/B/20/XC2")
        result = self.qualify()
        self.assertEqual(result["catalogue_issues"], ["CATALOGUE_GRADE_MISMATCH COL 05HHP00103"])
        self.assertFalse(result["qualification_passed"])
        self.assertEqual(result["packages"], [])

    def test_declared_support_and_reservations_preserve_release_strip_and_provenance(self):
        self.register["elements"][b.C2]["support_boundary"] = b.provided("supported_by_relationships")
        self.register["support_relationships"] = [
            {"relationship_id": "synthetic-link", "supporting_global_id": b.C1,
             "supported_global_id": b.C2, "support_basis": "isolated synthetic control",
             "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM",
                            "relation": "FS", "lag_minutes": 0, "lag_basis": "elapsed"},
             "provenance": b.prov()}]
        self.register["resources"] = [
            {"pool_id": "FORMS", "category": "formwork_sets", "capacity": b.capacity(2)}]
        reservation = Reservation("synthetic-form", "FORMS", 1, f"{b.C1}:FORM", f"{b.C1}:STRIP")
        report = self.qualify(reservations=[reservation], retention_edges=[(f"{b.C2}:STRIP", f"{b.C1}:STRIP")])
        self.assertEqual(report["source_issues"], [])
        self.assertEqual(len(report["dependency_events"]), 1)
        self.assertEqual(report["dependency_events"][0]["predecessor"], f"{b.C1}:RELEASE")
        self.assertEqual(report["support_relationships"][0]["provenance"]["approval_state"], "PENDING")
        lifecycle = report["resource_lifecycle"]
        self.assertEqual(lifecycle["status"], "FEASIBLE")
        self.assertLess(lifecycle["witness_order"].index(f"{b.C2}:STRIP"),
                        lifecycle["witness_order"].index(f"{b.C1}:STRIP"))
