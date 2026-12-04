"""Targeted native comparison controls under the installed environment."""

import re
import unittest

from native_compare import established, compare, detect_schema, InputError
from s4_evidence import record_s4
from test_compare_ifc import fixture, SLAB, OPENING


def ifc4(extra="", **kwargs):
    return fixture(extra, **kwargs).replace(b"FILE_SCHEMA(('IFC2X3'))", b"FILE_SCHEMA(('IFC4'))")


def profile(depth):
    return ifc4().replace(b"#13,0.5);", f"#13,{depth});".encode())


def stamp(version):
    return ifc4(f"""#20=IFCPROPERTYSINGLEVALUE('SpeckleVersionId',$,IFCLABEL('{version}'),$);
#21=IFCPROPERTYSET('0000000000000000000010',$,'PMI_Speckle_Source',$,(#20));
#22=IFCRELDEFINESBYPROPERTIES('0000000000000000000011',$,$,$,(#18),#21);""")


class NativeTests(unittest.TestCase):
    def report(self, before, after):
        return compare(before, after, "original.ifc", "revised.ifc")

    def test_native_scope_and_ifc2x3_dispatch(self):
        self.assertEqual(self.report(ifc4(), ifc4())["counts"], {"unchanged": 1})
        baseline = fixture()
        regular = established.compare(baseline, baseline, "original.ifc", "revised.ifc")
        observed = self.report(baseline, baseline)
        for key in ("analysis_scope", "counts", "rows", "meshes"):
            self.assertEqual(observed[key], regular[key])

    def test_wrong_schema_and_cross_project_fail_closed(self):
        with self.assertRaisesRegex(InputError, "same supported schema"):
            self.report(fixture(), ifc4())
        with self.assertRaisesRegex(InputError, "different IfcProject"):
            self.report(ifc4(), ifc4().replace(b"0000000000000000000001", b"0000000000000000000009"))
        with self.assertRaises(InputError):
            detect_schema(ifc4().replace(b"IFC4", b"IFC4X3"), "m.ifc")

    def test_duplicate_globalid_and_missing_geometry(self):
        duplicate = f"#20=IFCSLAB('{SLAB}',$,'duplicate',$,$,#4,#17,$,.FLOOR.);"
        with self.assertRaisesRegex(InputError, "DUPLICATE_GLOBAL_ID"):
            self.report(ifc4(), ifc4(duplicate))
        value = self.report(ifc4(), ifc4(slab_shape="$"))
        self.assertEqual(value["counts"], {"unresolved": 1})
        self.assertIn("geometry", value["rows"][0]["diagnostics"]["revised"])

    def test_known_provenance_fields_are_metadata(self):
        change = self.report(stamp("version-one"), stamp("version-two"))["rows"][0]
        self.assertEqual(change["category"], "metadata_only")
        self.assertEqual(set(change["changes"]), {"metadata"})

    def test_small_meaningful_body_change(self):
        change = self.report(profile("0.5"), profile("0.5002"))["rows"][0]
        self.assertEqual(change["category"], "modified")
        dim = next(row for row in change["changes"]["geometry"] if row["field"] == "geometry.body_axis_z_m")
        self.assertEqual(dim["difference"], .0002)

    def test_opening_changes_host_even_with_same_bbox(self):
        before = ifc4()
        after = ifc4(f"""#20=IFCCARTESIANPOINT((0.,0.,-0.1));
#21=IFCAXIS2PLACEMENT3D(#20,$,$);
#22=IFCLOCALPLACEMENT($,#21);
#23=IFCRECTANGLEPROFILEDEF(.AREA.,$,#11,1.,1.);
#24=IFCEXTRUDEDAREASOLID(#23,#2,#13,1.);
#25=IFCSHAPEREPRESENTATION(#3,'Body','SweptSolid',(#24));
#26=IFCPRODUCTDEFINITIONSHAPE($,$,(#25));
#27=IFCOPENINGELEMENT('{OPENING}',$,'Synthetic opening',$,$,#22,#26,$,.OPENING.);
#28=IFCRELVOIDSELEMENT('0000000000000000000013',$,$,$,#18,#27);""")
        added = self.report(before, after)
        removed = self.report(after, before)
        host, = (row for row in added["rows"] if row["global_id"] == SLAB)
        self.assertEqual(added["counts"], {"modified": 1, "added": 1})
        self.assertEqual(removed["counts"], {"modified": 1, "removed": 1})
        self.assertIn(OPENING, removed["meshes"]["original"])
        self.assertNotIn(OPENING, removed["meshes"]["revised"])
        self.assertEqual(host["original_values"]["geometry"]["mesh_volume_m3"], 8.0)
        self.assertEqual(host["revised_values"]["geometry"]["mesh_volume_m3"], 7.5)
        for axis in "xyz":
            name = f"body_axis_{axis}_m"
            self.assertEqual(host["original_values"]["geometry"][name], host["revised_values"]["geometry"][name])

    def test_step_reorder_and_renumber(self):
        original = ifc4()
        header, data = original.split(b"DATA;\n")
        content, footer = data.split(b"ENDSEC;", 1)
        changed = re.sub(rb"#(\d+)", lambda m: f"#{int(m.group(1))+100}".encode(),
                         b"\n".join(reversed(content.strip().splitlines())))
        revised = header + b"DATA;\n" + changed + b"\nENDSEC;" + footer
        self.assertEqual(self.report(original, revised)["counts"], {"unchanged": 1})

    def test_native_material_change(self):
        def material(name):
            return ifc4(f"""#20=IFCMATERIAL('{name}',$,'concrete');
#21=IFCRELASSOCIATESMATERIAL('0000000000000000000012',$,$,$,(#18),#20);""")
        result = self.report(material("C30"), material("C35"))["rows"][0]
        self.assertEqual(result["category"], "modified")
        self.assertEqual(set(result["changes"]), {"material"})

    def test_pinned_s4_identity_geometry_and_origin(self):
        comparison, source = record_s4()
        self.assertEqual(comparison["revision_association"], "registered_s4_byte_pair")
        self.assertEqual(comparison["counts"], {"modified": 8, "metadata_only": 1})
        self.assertEqual(comparison["channel_counts"]["geometry"], 8)
        self.assertEqual(len(comparison["meshes"]["original"]), 9)
        self.assertEqual(len(comparison["meshes"]["revised"]), 9)
        for version, volume, contacts, section in (("V1", 12.32, 16, "400x400"), ("V2", 13.51, 24, "500x500")):
            data = source["revisions"][version]
            self.assertAlmostEqual(data["computed_net_total_m3"], volume)
            self.assertEqual(data["registered_geometric_contact_rows"], contacts)
            self.assertEqual([x["authored_source_section"] for x in data["elements"] if x["ifc_class"] == "IfcColumn"],
                             [section] * 4)


if __name__ == "__main__":
    unittest.main()
