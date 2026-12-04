import glob
import hashlib
import json
import os
import sys
import tempfile
import unittest

import ifcopenshell
import ifcopenshell.geom

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "fixtures")
sys.path.insert(0, FIX)
import make_fixtures as mk  # noqa: E402

MANIFEST = json.load(open(os.path.join(FIX, "manifest.json"), encoding="utf-8"))
BY_FILE = {f["file"]: f for f in MANIFEST["fixtures"]}
REPO = os.path.dirname(os.path.dirname(ROOT))
S4_GLOB = os.path.join(REPO, "research", "teammateA_handover", "latest_speckle_transfer", "15_S4_Computational_IFC*", "ifc", "*.ifc")
SUPPORTED = ("IfcColumn", "IfcBeam", "IfcSlab", "IfcFooting", "IfcWall")


def _shape_ok(el):
    try:
        s = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), el)
        return len(s.geometry.faces) > 0
    except Exception:
        return False


class FixtureTests(unittest.TestCase):
    def path(self, name):
        return os.path.join(FIX, name)

    def test_manifest_statement(self):
        self.assertEqual(MANIFEST["scope"], "hypothetical_fixture_only")
        self.assertFalse(MANIFEST["real_project_eligible"])
        self.assertIn("SYNTHETIC", MANIFEST["statement"])
        for fx in MANIFEST["fixtures"]:
            self.assertTrue(fx["synthetic"] and fx["independent_of_s4"])

    def test_sha256_matches_manifest(self):
        for name, fx in BY_FILE.items():
            self.assertEqual(hashlib.sha256(open(self.path(name), "rb").read()).hexdigest(), fx["sha256"], name)

    def test_open_and_counts(self):
        for name, fx in BY_FILE.items():
            f = ifcopenshell.open(self.path(name))
            self.assertEqual(f.schema, fx["schema"])
            self.assertEqual(f.schema, "IFC4")
            for cls, n in fx["counts_per_class"].items():
                self.assertEqual(len(f.by_type(cls, include_subtypes=False)), n, (name, cls))
            self.assertEqual(len(f.by_type("IfcProject")), 1)
            self.assertEqual(len(f.by_type("IfcSite")), 1)
            self.assertEqual(len(f.by_type("IfcBuilding")), 1)
            sts = sorted((s.Name, s.Elevation) for s in f.by_type("IfcBuildingStorey"))
            exp = sorted((s["name"], s["elevation_m"]) for s in fx["storeys"])
            self.assertEqual(sts, exp)

    def test_geometry_processes(self):
        for name in BY_FILE:
            f = ifcopenshell.open(self.path(name))
            for cls in SUPPORTED + ("IfcStair", "IfcWindow"):
                for el in f.by_type(cls, include_subtypes=False):
                    if el.Name == "E-Column-NoRep":
                        self.assertIsNone(el.Representation)
                        self.assertFalse(_shape_ok(el))
                    else:
                        self.assertTrue(_shape_ok(el), (name, el.Name))

    def test_small_frame_properties(self):
        f = ifcopenshell.open(self.path("small_frame.ifc"))
        self.assertEqual(len(f.by_type("IfcFooting")), 0)
        self.assertEqual(len(f.by_type("IfcBuildingStorey")), 1)
        self.assertEqual(len(f.by_type("IfcColumn")), 3)
        self.assertEqual(len(f.by_type("IfcBeam")), 2)
        self.assertEqual(len(f.by_type("IfcSlab")), 1)

    def test_multistorey_properties(self):
        f = ifcopenshell.open(self.path("multistorey_core.ifc"))
        self.assertEqual(len(f.by_type("IfcBuildingStorey")), 3)
        self.assertIn("Level 99", [s.Name for s in f.by_type("IfcBuildingStorey")])
        self.assertTrue(f.by_type("IfcFooting"))
        self.assertEqual(len(f.by_type("IfcWall")), 3)
        els = sorted(s.Elevation for s in f.by_type("IfcBuildingStorey"))
        self.assertEqual(els, [0.0, 3.2, 6.0])
        self.assertIn("Roof-Slab", [s.Name for s in f.by_type("IfcSlab")])

    def test_edge_case_properties(self):
        import ifcopenshell.util.element as ue
        f = ifcopenshell.open(self.path("edge_cases.ifc"))
        byname = {e.Name: e for e in f.by_type("IfcProduct") if getattr(e, "Name", None)}
        steel = ue.get_material(byname["E-Steel-Beam"])
        self.assertEqual(steel.Category, "steel")
        self.assertTrue(f.by_type("IfcStair") and f.by_type("IfcWindow"))
        self.assertIsNone(byname["E-Column-NoRep"].Representation)
        self.assertIsNone(ue.get_container(byname["E-Column-NoStorey"]))
        self.assertIsNotNone(ue.get_container(byname["E-Wall"]))

    def test_materials_and_quantities(self):
        import ifcopenshell.util.element as ue
        for name in ("small_frame.ifc", "multistorey_core.ifc"):
            f = ifcopenshell.open(self.path(name))
            for cls in SUPPORTED:
                for el in f.by_type(cls, include_subtypes=False):
                    self.assertEqual(ue.get_material(el).Name, "Concrete C30/37")
            n = 0
            for el in f.by_type("IfcElement"):
                for q in ue.get_psets(el, qtos_only=True).values():
                    self.assertGreater(q["NetVolume"], 0)
                    n += 1
            self.assertGreater(n, 0)

    def test_globalids_unique_and_not_in_s4(self):
        seen = {}
        for name in BY_FILE:
            for e in ifcopenshell.open(self.path(name)).by_type("IfcRoot"):
                self.assertNotIn(e.GlobalId, seen, "duplicate across fixtures/within file")
                seen[e.GlobalId] = name
        s4 = sorted(glob.glob(S4_GLOB))
        if not s4:
            self.skipTest("S4 IFC files not found; GlobalId disjointness not checked")
        s4_ids = set()
        for p in s4:
            s4_ids |= {e.GlobalId for e in ifcopenshell.open(p).by_type("IfcRoot")}
        self.assertTrue(s4_ids)
        self.assertFalse(set(seen) & s4_ids, "fixture GlobalIds overlap S4")

    def test_regeneration_is_byte_stable(self):
        with tempfile.TemporaryDirectory() as d:
            mf = mk.main(d)
            for fx in mf["fixtures"]:
                self.assertEqual(fx["sha256"], BY_FILE[fx["file"]]["sha256"], fx["file"])

    def test_small_frame_revised(self):
        with tempfile.TemporaryDirectory() as d:
            p = mk.small_frame_revised(os.path.join(d, "r.ifc"))
            f = ifcopenshell.open(p)
            base = ifcopenshell.open(self.path("small_frame.ifc"))
            self.assertEqual(sorted(c.Name for c in f.by_type("IfcColumn")), ["C1", "C2"])
            self.assertEqual(sorted(c.Name for c in f.by_type("IfcBeam")), ["B1", "B2", "B3"])
            gid = {e.Name: e.GlobalId for e in base.by_type("IfcColumn")}
            self.assertEqual({e.Name: e.GlobalId for e in f.by_type("IfcColumn")}["C1"], gid["C1"])
            for el in f.by_type("IfcElement"):
                self.assertTrue(_shape_ok(el), el.Name)

    def test_multistorey_extra_storey(self):
        with tempfile.TemporaryDirectory() as d:
            p = mk.multistorey_core_extra_storey(os.path.join(d, "m.ifc"))
            f = ifcopenshell.open(p)
            self.assertEqual(sorted(s.Elevation for s in f.by_type("IfcBuildingStorey")), [0.0, 3.2, 6.0, 8.8])
            self.assertEqual(len(f.by_type("IfcColumn")), 24)
            for el in f.by_type("IfcElement"):
                self.assertTrue(_shape_ok(el), el.Name)

    def _bbox(self, el):
        import numpy as np
        s = ifcopenshell.geom.create_shape(ifcopenshell.geom.settings(), el)
        v = np.array(s.geometry.verts).reshape(-1, 3)
        return v.min(0), v.max(0)

    def test_units_are_metres_and_dimensions_sane(self):
        import ifcopenshell.util.unit as uu
        for name in BY_FILE:
            f = ifcopenshell.open(self.path(name))
            self.assertEqual(uu.calculate_unit_scale(f), 1.0, name)
            ln = [u for u in f.by_type("IfcSIUnit") if u.UnitType == "LENGTHUNIT"]
            self.assertTrue(ln and all(u.Name == "METRE" and u.Prefix is None for u in ln), name)
        f = ifcopenshell.open(self.path("small_frame.ifc"))
        col = [c for c in f.by_type("IfcColumn") if c.Name == "C1"][0]
        lo, hi = self._bbox(col)
        self.assertTrue(0.29 < hi[0] - lo[0] < 0.51 and 0.29 < hi[1] - lo[1] < 0.51)
        self.assertAlmostEqual(hi[2] - lo[2], 2.9 - 0.18 - 0.40, places=6)
        f = ifcopenshell.open(self.path("multistorey_core.ifc"))
        zs = [self._bbox(e) for e in f.by_type("IfcElement")]
        self.assertAlmostEqual(min(b[0][2] for b in zs), -0.6, places=6)
        self.assertAlmostEqual(max(b[1][2] for b in zs), 8.8, places=6)
        self.assertAlmostEqual(max(b[1][0] for b in zs) - min(b[0][0] for b in zs), 8.0 + 1.6, places=6)

    def test_face_to_face_contacts(self):
        T = 1e-6
        f = ifcopenshell.open(self.path("multistorey_core.ifc"))
        bb = {e.Name: self._bbox(e) for e in f.by_type("IfcElement")}

        def touch_z(lower, upper):
            a, b = bb[lower], bb[upper]
            ov = min(a[1][0], b[1][0]) - max(a[0][0], b[0][0]) > T and min(a[1][1], b[1][1]) - max(a[0][1], b[0][1]) > T
            return abs(a[1][2] - b[0][2]) < T and ov
        self.assertTrue(touch_z("F-pad-00", "C-L1-00"))
        self.assertTrue(touch_z("F-strip-core", "Core-W-south"))
        self.assertTrue(touch_z("C-L1-00", "B-L1-x0"))
        self.assertTrue(touch_z("B-L1-x0", "Slab-L1"))
        self.assertTrue(touch_z("Slab-L1", "C-L2-00"))       # upper column stands on lower slab top
        self.assertTrue(touch_z("Slab-L2", "C-L3-00"))
        self.assertTrue(touch_z("B-L3-x0", "Roof-Slab"))
        g = ifcopenshell.open(self.path("small_frame.ifc"))
        bs = {e.Name: self._bbox(e) for e in g.by_type("IfcElement")}
        self.assertAlmostEqual(bs["C1"][1][2], bs["B1"][0][2], places=6)
        self.assertAlmostEqual(bs["B1"][1][2], bs["S1"][0][2], places=6)
        h = ifcopenshell.open(self.path("edge_cases.ifc"))
        be = {e.Name: self._bbox(e) for e in h.by_type("IfcElement") if e.Representation}
        self.assertAlmostEqual(be["E-Wall"][1][2], be["E-Slab"][0][2], places=6)


if __name__ == "__main__":
    unittest.main()
