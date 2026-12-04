"""Architectural impact acceptance controls using actual synthetic IFC STEP files."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.guid

HERE = Path(__file__).resolve().parent
AUTONOMOUS = HERE.parent / "pmi_autonomous_construction_20261202"
sys.path[:0] = [str(AUTONOMOUS), str(HERE.parent / "pmi_integrated_development_20261202" / "ifc")]

from engine.generator import generate_from_ifc
from impact import DIRECT, NO_IMPACT, assess
from matching import opening_hosts
from native_compare import compare
from test_native_compare import OPENING, SLAB, ifc4


FIXTURE = AUTONOMOUS / "fixtures" / "small_frame.ifc"


def product(model, name):
    return next(row for row in model.by_type("IfcElement") if row.Name == name)


def solid(element):
    return element.Representation.Representations[0].Items[0]


def opening_fixture(x=0.0, width=1.0):
    return ifc4(f"""#20=IFCCARTESIANPOINT(({x},0.,-0.1));
#21=IFCAXIS2PLACEMENT3D(#20,$,$);
#22=IFCLOCALPLACEMENT($,#21);
#23=IFCRECTANGLEPROFILEDEF(.AREA.,$,#11,{width},1.);
#24=IFCEXTRUDEDAREASOLID(#23,#2,#13,1.);
#25=IFCSHAPEREPRESENTATION(#3,'Body','SweptSolid',(#24));
#26=IFCPRODUCTDEFINITIONSHAPE($,$,(#25));
#27=IFCOPENINGELEMENT('{OPENING}',$,'Synthetic opening',$,$,#22,#26,$,.OPENING.);
#28=IFCRELVOIDSELEMENT('0000000000000000000013',$,$,$,#18,#27);""")


class ArchitectureIFCTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame_bytes = FIXTURE.read_bytes()
        cls.frame_graph = generate_from_ifc(FIXTURE)["data"]

    def new_frame(self):
        return ifcopenshell.file.from_string(self.frame_bytes.decode("utf-8"))

    def run_assessment(self, original, revised, baseline=None):
        with TemporaryDirectory(prefix="pmi-impact-architecture-") as directory:
            root = Path(directory)
            a, b = root / "baseline.ifc", root / "revised.ifc"
            a.write_bytes(original)
            b.write_bytes(revised)
            baseline = generate_from_ifc(a)["data"] if baseline is None else baseline
            revised_graph = generate_from_ifc(b)["data"]
        report = compare(original, revised, a.name, b.name)
        hosts = {"original": opening_hosts(original), "revised": opening_hosts(revised)}
        return assess(report, baseline, revised_graph, opening_hosts_by_revision=hosts), revised_graph, report

    def frame_assessment(self, model):
        return self.run_assessment(self.frame_bytes, model.to_string().encode(), self.frame_graph)

    def verify_dimension(self, name, ifc_class, axis, read_value, original_size, revised_size):
        model = self.new_frame()
        element = product(model, name)
        self.assertEqual(element.is_a(), ifc_class)
        representation, field = read_value(solid(element))
        setattr(representation, field, revised_size)
        output, _, _ = self.frame_assessment(model)
        direct = [row for row in output["impacts"] if row["classification"] == DIRECT and row["category"] == "dimensional"]
        dimension, = direct
        self.assertEqual(dimension["element_ids"], [element.GlobalId])
        self.assertTrue(dimension["phase_ids"])
        change, = (row for row in output["architectural_changes"] if row["element_id"] == element.GlobalId)
        self.assertIn("quantity", change["categories"])
        measured, = (row for row in change["evidence"]["changes"]["geometry"] if row["field"] == f"geometry.body_axis_{axis}_m")
        self.assertAlmostEqual(measured["original"], original_size)
        self.assertAlmostEqual(measured["revised"], revised_size)
        phase = next(row for row in output["phases"] if row["id"] in dimension["phase_ids"])
        self.assertIn(element.GlobalId, phase["direct_element_ids"])
        self.assertEqual(phase["schedule_risk"], "NOT_ASSESSED")
        self.assertFalse(output["readiness"]["timed_schedule_eligible"])

    def test_column_enlargement(self):
        self.verify_dimension("C2", "IfcColumn", "x", lambda body: (body.SweptArea, "XDim"), .30, .50)

    def test_beam_enlargement(self):
        self.verify_dimension("B1", "IfcBeam", "y", lambda body: (body.SweptArea, "XDim"), .25, .35)

    def test_slab_thickness_increase(self):
        self.verify_dimension("S1", "IfcSlab", "z", lambda body: (body, "Depth"), .18, .24)

    def test_material_association_change_without_geometry_change(self):
        model = self.new_frame()
        column = product(model, "C1")
        revised_material = ifcopenshell.api.run("material.add_material", model, name="Concrete C35/45", category="concrete")
        ifcopenshell.api.run("material.assign_material", model, products=[column], material=revised_material)
        output, _, _ = self.frame_assessment(model)
        change, = output["architectural_changes"]
        self.assertEqual(change["element_id"], column.GlobalId)
        self.assertEqual(change["categories"], ["material"])
        self.assertEqual(change["before"]["material"]["Name"], "Concrete C30/37")
        self.assertEqual(change["after"]["material"]["Name"], "Concrete C35/45")
        impact, = (row for row in output["impacts"] if row["category"] == "material" and row["classification"] == DIRECT)
        self.assertEqual(impact["element_ids"], [column.GlobalId])
        self.assertTrue(impact["phase_ids"])

    def test_export_metadata_only_keeps_phases_unaffected(self):
        model = self.new_frame()
        column = product(model, "C1")
        metadata = ifcopenshell.api.run("pset.add_pset", model, product=column, name="Pset_ExportMetadata")
        ifcopenshell.api.run("pset.edit_pset", model, pset=metadata, properties={"ExportVersion": "Revision stamp"})
        output, _, _ = self.frame_assessment(model)
        change, = output["architectural_changes"]
        self.assertEqual(change["element_id"], column.GlobalId)
        self.assertEqual(change["categories"], ["metadata_only"])
        self.assertEqual(output["impacts"], [])
        self.assertTrue(output["phases"])
        self.assertTrue(all(phase["status"] == NO_IMPACT for phase in output["phases"]))

    def test_opening_add_move_resize_remove_and_repeat(self):
        closed, initial = ifc4(), opening_fixture()
        cases = (
            ("add", closed, initial, [], [SLAB], 8.0, 7.5),
            ("move", initial, opening_fixture(x=.5), [SLAB], [SLAB], 7.5, 7.5),
            ("resize", initial, opening_fixture(width=.5), [SLAB], [SLAB], 7.5, 7.75),
            ("remove", initial, closed, [SLAB], [], 7.5, 8.0),
        )
        for case, before, after, before_hosts, after_hosts, old_volume, new_volume in cases:
            with self.subTest(case=case):
                result, _, comparison = self.run_assessment(before, after)
                host = next(row for row in result["architectural_changes"] if row["element_id"] == SLAB)
                self.assertIn("opening", host["categories"])
                event, = host["evidence"]["opening"]
                self.assertEqual((event["opening_id"], event["before_hosts"], event["after_hosts"]),
                                 (OPENING, before_hosts, after_hosts))
                for key, volume in (("before", old_volume), ("after", new_volume)):
                    self.assertAlmostEqual(host[key]["geometry"]["mesh_volume_m3"], volume)
                for role, hosts in (("original", before_hosts), ("revised", after_hosts)):
                    self.assertEqual(OPENING in comparison["meshes"][role], bool(hosts))
        result, _, _ = self.run_assessment(initial, initial)
        self.assertEqual(result["architectural_changes"], [])
        self.assertEqual(result["impacts"], [])

    def test_missing_representation_stays_unresolved(self):
        model = self.new_frame()
        column = product(model, "C1")
        column.Representation = None
        output, graph, _ = self.frame_assessment(model)
        change, = (row for row in output["architectural_changes"] if row["element_id"] == column.GlobalId)
        self.assertIn("unresolved", change["categories"])
        self.assertIn("No IFC representation", change["evidence"]["diagnostics"]["revised"]["geometry"])
        self.assertFalse(any(column.GlobalId in row["element_ids"] for row in graph["activities"]))
        self.assertTrue(any(row["category"] == "unresolved" and row["classification"] == "UNRESOLVED"
                            and row["element_ids"] == [column.GlobalId] for row in output["impacts"]))

    def test_regenerated_guid_without_geometric_change_remains_unresolved(self):
        model = self.new_frame()
        column = product(model, "C1")
        original_guid = column.GlobalId
        column.GlobalId = ifcopenshell.guid.compress("0a001b001ccc04d0ab0c11aaa1111222")
        output, _, comparison = self.frame_assessment(model)
        changes = {row["element_id"]: row for row in output["architectural_changes"]}
        for guid, presence, other in ((original_guid, "removed", column.GlobalId),
                                       (column.GlobalId, "added", original_guid)):
            self.assertIn(presence, changes[guid]["categories"])
            self.assertIn("unresolved", changes[guid]["categories"])
            self.assertEqual(changes[guid]["evidence"]["possible_shared_identity"], [other])
        self.assertIn(original_guid, comparison["meshes"]["original"])
        self.assertNotIn(original_guid, comparison["meshes"]["revised"])


if __name__ == "__main__":
    unittest.main()
