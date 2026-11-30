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

    def test_legacy_cr05_package_semantics_match_with_normalized_ids(self):
        from pmi_core.adapters.ifc import import_ifc
        from pmi_core.construction.engine import build_construction
        from pmi_core.construction.library import load_library

        designation = "Cast-in-place concrete"
        model = ifcopenshell.open(str(self.source))
        model.by_type("IfcMaterial")[0].Name = designation
        model.write(str(self.source))
        self.register["source_sha256"] = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.document["concrete_specification"]["strength_designation"] = designation
        for element in self.register["elements"].values():
            element["material_name"] = designation

        imported = import_ifc(self.source, project_id="synthetic-t12-oracle")
        self.assertTrue(imported.is_valid, imported.issues)
        legacy = build_construction(imported, load_library(),
                                    sequences={e.id: "cage_first" for e in imported.elements})
        proposed = self.qualify()
        self.assertEqual(proposed["source_issues"], [])
        self.assertEqual(len(legacy["packages"]), len(proposed["packages"]))
        proposed_activities = [a for pkg in proposed["packages"] for a in pkg["activities"]]
        self.assertEqual({pkg["evidence_rule_id"] for pkg in proposed["packages"]}, {"CR05"})
        fields = ("work_item", "kind", "schedulable")
        def activities(rows):
            return sorted(tuple(a[k] for k in fields) + (tuple(a["required_input_ids"]),) for a in rows)
        def edges(rows, nodes):
            index = {a["id"]: a["work_item"] for a in nodes}
            return sorted((index[e["predecessor_id"]], index[e["successor_id"]],
                           e["rule_id"], e["relation"], e["state"], e["option"] or "") for e in rows)
        self.assertEqual(activities(legacy["activities"]), activities(proposed_activities))
        self.assertEqual(edges(legacy["dependencies"], legacy["activities"]),
                         edges(proposed["dependencies"], proposed_activities))

    def test_legacy_three_family_package_activity_equivalence(self):
        from pmi_core.adapters.ifc import import_ifc
        from pmi_core.construction.engine import build_construction
        from pmi_core.construction.library import load_library
        from research.implementation.stage5_2.create_frame import create_frame

        path = self.source.with_name("three-family.ifc")
        create_frame(path)
        ifc = ifcopenshell.open(str(path))
        ifc.by_type("IfcBuildingStorey")[0].Elevation = 0.0
        ifc.write(str(path))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        storeys, elements = multistorey.read_source(path, digest)
        doc = b.valid_document()
        doc["concrete_specification"]["strength_designation"] = "Cast-in-place concrete"
        prior = doc["versions"]["V1"]["elements"]
        representative = {"COL": b.C1, "BEAM": b.B1, "SLAB": b.S1}
        contract = {}
        sequences = {}
        for gid, raw in elements.items():
            family = raw["family"]
            item = dict(prior[representative[family]])
            item.update({key: raw[key] for key in ("family", "storey_global_id", "material_name")})
            item["support_boundary"] = b.missing("No engineering support declaration in this oracle fixture")
            contract[gid] = item
            sequences[gid] = item["package_sequence"]["value"]
        doc["versions"] = {"V1": {"source_sha256": digest, "storeys": list(storeys.values()), "elements": contract}}

        legacy_model = import_ifc(path, project_id="synthetic-three-family")
        legacy = build_construction(legacy_model, load_library(),
                                    sequences={e.id: sequences[e.global_id] for e in legacy_model.elements})
        result = multistorey.qualify_multistorey(path, doc, "V1")
        self.assertTrue(result["qualification_passed"], result["source_issues"])
        self.assertEqual(sorted(r["family"] for r in legacy["packages"]), ["BEAM", "COL", "SLAB"])
        self.assertEqual(sorted(r["family"] for r in result["packages"]), ["BEAM", "COL", "SLAB"])
        proposed = [a for p in result["packages"] for a in p["activities"]]

        def activity_signature(rows):
            return sorted((a["work_item"], a["kind"], a["schedulable"], tuple(a["required_input_ids"])) for a in rows)

        def link_signature(snapshot, rows):
            ids = {a["id"]: a["work_item"] for a in rows}
            return sorted((ids[e["predecessor_id"]], ids[e["successor_id"]],
                           e["rule_id"], e["relation"], e["state"]) for e in snapshot["dependencies"])

        self.assertEqual(activity_signature(legacy["activities"]), activity_signature(proposed))
        self.assertEqual(link_signature(legacy, legacy["activities"]), link_signature(result, proposed))

        def canonical_metadata(rows):
            keys = ("work_item", "dependency_rule_ids", "control_ids", "pending_approval_ids")
            return sorted(tuple(tuple(row[k]) if isinstance(row[k], list) else row[k] for k in keys) for row in rows)

        def canonical_catalogue(rows):
            import json
            return sorted(json.dumps({k: v for k, v in row.items() if k != "activity_id"}, sort_keys=True)
                          for row in rows)

        self.assertEqual(canonical_metadata(legacy["activities"]), canonical_metadata(proposed))
        self.assertEqual(canonical_catalogue(legacy["catalogue_options"]),
                         canonical_catalogue(result["catalogue_options"]))
        self.assertEqual(sorted((row["work_item"], str(row["basis"]), str(row["unit"]))
                                for row in legacy["quantity_requirements"]),
                         sorted((row["work_item"], str(row["quantity_basis"]), str(row["unit"]))
                                for row in proposed))
        self.assertEqual(sorted(round(row["geometry_volume_m3"], 6) for row in result["packages"]), [0.48, 0.8, 2.4])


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
