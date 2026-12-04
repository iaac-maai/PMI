"""Stage 1 tests (unittest). Run from repo root:
.venv\\Scripts\\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p "test_understanding*.py"
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import ifcopenshell
import ifcopenshell.api

HERE = os.path.dirname(os.path.abspath(__file__))
CAND = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(CAND, "..", ".."))
sys.path.insert(0, CAND)
from engine.ifc_understanding import understand  # noqa: E402

S4_DIR = os.path.join(REPO, "research", "teammateA_handover", "latest_speckle_transfer",
                      "15_S4_Computational_IFC_R2", "ifc")
S4_V1 = os.path.join(S4_DIR, "S4_V1_computational_IFC4.ifc")
S4_V2 = os.path.join(S4_DIR, "S4_V2_computational_IFC4.ifc")
WORKER = os.path.join(CAND, "engine", "understand_worker.py")
FIXTURES = os.path.join(CAND, "fixtures")


def dumps(d):
    return json.dumps(d, sort_keys=True, separators=(",", ":"))


def build_ifc(path, specs, mm=False, storey_names=("Level 00",)):
    """specs: dicts {cls,name,x,y,z (base corner),dx,dy,dz,material,storey,no_rep}.
    TEST_ONLY synthetic model; a rectangular extrusion per element."""
    f = ifcopenshell.api.run("project.create_file", version="IFC4")
    proj = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="T")
    if mm:
        ifcopenshell.api.run("unit.assign_unit", f)  # api default: millimetres
    else:
        ifcopenshell.api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "METERS"})
    ctx = ifcopenshell.api.run("context.add_context", f, context_type="Model")
    body = ifcopenshell.api.run("context.add_context", f, context_type="Model", context_identifier="Body",
                                target_view="MODEL_VIEW", parent=ctx)
    site = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcSite", name="S")
    bld = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuilding", name="B")
    ifcopenshell.api.run("aggregate.assign_object", f, products=[site], relating_object=proj)
    ifcopenshell.api.run("aggregate.assign_object", f, products=[bld], relating_object=site)
    storeys = {}
    for i, n in enumerate(storey_names):
        st = ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcBuildingStorey", name=n)
        st.Elevation = float(i)
        ifcopenshell.api.run("aggregate.assign_object", f, products=[st], relating_object=bld)
        storeys[n] = st
    mats = {}
    k = 1000.0 if mm else 1.0
    for s in specs:
        el = ifcopenshell.api.run("root.create_entity", f, ifc_class=s["cls"], name=s["name"])
        el.Tag = s["name"]
        if not s.get("no_rep"):
            prof = f.create_entity("IfcRectangleProfileDef", ProfileType="AREA",
                                   XDim=s["dx"] * k, YDim=s["dy"] * k)
            rep = ifcopenshell.api.run("geometry.add_profile_representation", f, context=body,
                                       profile=prof, depth=s["dz"])  # api depth is SI metres
            ifcopenshell.api.run("geometry.assign_representation", f, product=el, representation=rep)
        m = np.eye(4)
        m[:3, 3] = [s["x"] + s["dx"] / 2, s["y"] + s["dy"] / 2, s["z"]]  # api placement is SI metres
        ifcopenshell.api.run("geometry.edit_object_placement", f, product=el, matrix=m)
        mname = s.get("material", "Concrete C30/37")
        if mname:
            if mname not in mats:
                mats[mname] = ifcopenshell.api.run("material.add_material", f, name=mname)
            ifcopenshell.api.run("material.assign_material", f, products=[el], material=mats[mname])
        ifcopenshell.api.run("spatial.assign_container", f, products=[el],
                             relating_structure=storeys[s.get("storey", storey_names[0])])
    f.write(path)
    return path


class S4Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (os.path.isfile(S4_V1) and os.path.isfile(S4_V2)):
            raise unittest.SkipTest("S4 IFC pair not present")
        cls.v1 = understand(S4_V1)
        cls.v2 = understand(S4_V2)

    def test_hashes_and_schema(self):
        self.assertEqual(self.v1["model"]["sha256"][:8], "f142bef8")
        self.assertEqual(self.v2["model"]["sha256"][:8], "bb97ad70")
        self.assertEqual(self.v1["schema_version"], "pmi-ifc-understanding/1")
        self.assertEqual(self.v1["model"]["schema"], "IFC4")
        self.assertEqual(self.v1["model"]["unit"], "m")

    def test_nine_elements_and_meshes(self):
        for u in (self.v1, self.v2):
            classes = sorted(e["ifc_class"] for e in u["elements"])
            self.assertEqual(classes, ["IfcBeam"] * 4 + ["IfcColumn"] * 4 + ["IfcSlab"])
            self.assertEqual(u["unsupported"], [])
            meshes = [e for e in u["elements"] if e["geometry"]["mesh"]]
            self.assertEqual(len(meshes), 9)
            for e in u["elements"]:
                self.assertEqual(e["geometry"]["status"], "ok")
                self.assertEqual(e["material"]["category"], "concrete")
                self.assertGreater(e["geometry"]["triangles"], 0)

    def test_volumes_match_authored(self):
        for u in (self.v1, self.v2):
            for e in u["elements"]:
                q = e["quantities"]
                self.assertIsNotNone(q["net_volume_m3_authored"])
                self.assertAlmostEqual(q["volume_m3_geometry"], q["net_volume_m3_authored"], places=3)
                self.assertTrue(q["authored_source"].endswith(".NetVolume"))

    def test_levels_and_foundation(self):
        for u in (self.v1, self.v2):
            self.assertFalse(u["foundation_present"])
            self.assertEqual(len(u["levels"]["decks"]), 2)
            self.assertEqual(len(u["levels"]["lifts"]), 1)
            self.assertEqual(len(u["levels"]["lifts"][0]["element_ids"]), 4)
            self.assertEqual(sorted(s["name"] for s in u["storeys"]), ["Level 00", "Level 01"])

    def test_support_structure_vertical_contacts_only(self):
        for u in (self.v1, self.v2):
            name = {e["global_id"]: e["name"] for e in u["elements"]}
            pairs = sorted((name[s["supporting"]], name[s["supported"]]) for s in u["support_candidates"])
            self.assertEqual(pairs, sorted([(n, "S01") for n in
                                            ("B01", "B02", "B03", "B04", "C01", "C02", "C03", "C04")]))
            for s in u["support_candidates"]:
                self.assertIs(s["verified"], False)
                self.assertEqual(s["basis"], "vertical_contact")
            # column-beam relations are lateral (horizontal) contacts, never vertical
            kinds = {(name[c["a"]][0], name[c["b"]][0], c["kind"]) for c in u["contacts"]}
            self.assertIn(("B", "C", "horizontal_contact"), {(min(a, b), max(a, b), k) for a, b, k in kinds})
            self.assertGreater(len(u["contacts"]), 8)
            for c in u["contacts"]:
                self.assertGreater(c["area_m2"], 1e-4)

    def test_v2_interpenetration_reported_not_hidden(self):
        self.assertTrue(any("interpenetration" in d for d in self.v2["diagnostics"]))

    def test_determinism_in_process_and_worker(self):
        a = dumps(understand(S4_V1))
        b = dumps(understand(S4_V1))
        self.assertEqual(a, b)
        runs = [subprocess.run([sys.executable, "-I", "-B", WORKER, S4_V1, "--name", "n"],
                               capture_output=True, check=True).stdout for _ in range(2)]
        self.assertEqual(runs[0], runs[1])
        self.assertEqual(json.loads(runs[0])["model"]["name"], "n")
        self.assertNotIn(REPO.replace("\\", "\\\\").encode(), runs[0])


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, n="m.ifc"):
        return os.path.join(self.tmp.name, n)

    def test_footing_column_stack_and_foundation(self):
        specs = [
            dict(cls="IfcFooting", name="F1", x=-1, y=-1, z=-0.5, dx=2, dy=2, dz=0.5),
            dict(cls="IfcColumn", name="C1", x=-0.2, y=-0.2, z=0.0, dx=0.4, dy=0.4, dz=3.0),
            dict(cls="IfcColumn", name="C2", x=-0.2, y=-0.2, z=3.0, dx=0.4, dy=0.4, dz=3.0),
        ]
        u = understand(build_ifc(self.path(), specs))
        self.assertTrue(u["foundation_present"])
        names = {e["global_id"]: e["name"] for e in u["elements"]}
        pairs = sorted((names[s["supporting"]], names[s["supported"]]) for s in u["support_candidates"])
        self.assertEqual(pairs, [("F1", "C1")])
        stacks = [[names[g] for g in c["element_ids"]] for c in u["continuity"] if c["kind"] == "column_stack"]
        self.assertEqual(stacks, [["C1", "C2"]])
        self.assertEqual(len(u["levels"]["lifts"]), 2)
        self.assertEqual(u["elements"][0]["name"], "F1")  # sorted by z_base

    def test_steel_beam_and_unknown_material_unsupported(self):
        specs = [
            dict(cls="IfcColumn", name="C1", x=0, y=0, z=0, dx=.4, dy=.4, dz=3),
            dict(cls="IfcBeam", name="SB", x=.4, y=0, z=2.6, dx=4, dy=.3, dz=.4, material="Steel S355"),
            dict(cls="IfcBeam", name="NB", x=.4, y=1, z=2.6, dx=4, dy=.3, dz=.4, material=None),
            dict(cls="IfcMember", name="M1", x=0, y=3, z=0, dx=.1, dy=.1, dz=1),
        ]
        u = understand(build_ifc(self.path(), specs))
        self.assertEqual([e["name"] for e in u["elements"]], ["C1"])
        un = {x["name"]: x for x in u["unsupported"]}
        self.assertIn("steel", un["SB"]["reason"])
        self.assertIn("no material", un["NB"]["reason"])
        self.assertIn("IfcMember", un["M1"]["reason"])
        self.assertEqual(u["support_candidates"], [])

    def test_missing_representation_is_isolated(self):
        specs = [
            dict(cls="IfcColumn", name="C1", x=0, y=0, z=0, dx=.4, dy=.4, dz=3),
            dict(cls="IfcColumn", name="C2", x=2, y=0, z=0, dx=.4, dy=.4, dz=3, no_rep=True),
        ]
        u = understand(build_ifc(self.path(), specs))
        by = {e["name"]: e for e in u["elements"]}
        self.assertEqual(by["C2"]["geometry"]["status"], "failed")
        self.assertIsNone(by["C2"]["geometry"]["mesh"])
        self.assertIn("no geometric representation", by["C2"]["geometry"]["error"])
        self.assertEqual(by["C1"]["geometry"]["status"], "ok")
        self.assertTrue(any("geometry failed" in d for d in u["diagnostics"]))
        self.assertTrue(any(x["name"] == "C2" for x in u["unsupported"]))
        self.assertEqual(len(u["levels"]["lifts"]), 1)
        self.assertEqual(u["levels"]["lifts"][0]["element_ids"], [by["C1"]["global_id"]])

    def test_millimetre_units_yield_metres(self):
        specs = [dict(cls="IfcColumn", name="C1", x=1, y=2, z=0, dx=.4, dy=.4, dz=3)]
        u = understand(build_ifc(self.path(), specs, mm=True))
        e = u["elements"][0]
        self.assertAlmostEqual(e["dims_m"]["z"], 3.0, places=5)
        self.assertAlmostEqual(e["bbox"]["min"][0], 1.0, places=5)
        self.assertAlmostEqual(e["quantities"]["volume_m3_geometry"], 0.48, places=5)

    def test_level_clustering_tolerance_and_single_deck(self):
        specs = [
            dict(cls="IfcSlab", name="S1", x=0, y=0, z=3.00, dx=5, dy=5, dz=.2),
            dict(cls="IfcSlab", name="S2", x=6, y=0, z=3.03, dx=5, dy=5, dz=.2),
            dict(cls="IfcSlab", name="S3", x=0, y=6, z=6.0, dx=5, dy=5, dz=.2),
        ]
        u = understand(build_ifc(self.path(), specs))
        self.assertEqual([len(d["element_ids"]) for d in u["levels"]["decks"]], [2, 1])
        self.assertEqual(u["levels"]["tolerance_m"], 0.05)

    def test_storey_names_are_labels_only(self):
        specs = [dict(cls="IfcColumn", name="C1", x=0, y=0, z=0, dx=.4, dy=.4, dz=3, storey="Roof"),
                 dict(cls="IfcColumn", name="C2", x=3, y=0, z=0, dx=.4, dy=.4, dz=3, storey="Basement")]
        u = understand(build_ifc(self.path(), specs, storey_names=("Roof", "Basement")))
        self.assertEqual(len(u["levels"]["lifts"]), 1)  # same geometry => one lift whatever the labels
        self.assertEqual({e["storey_name"] for e in u["elements"]}, {"Roof", "Basement"})

    def test_ids_are_uuid5_of_model_hash(self):
        specs = [dict(cls="IfcColumn", name="C1", x=0, y=0, z=0, dx=.4, dy=.4, dz=3)]
        p = build_ifc(self.path(), specs)
        u = understand(p)
        import uuid
        gid = u["elements"][0]["global_id"]
        with open(p, "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        self.assertEqual(u["levels"]["lifts"][0]["id"],
                         str(uuid.uuid5(uuid.NAMESPACE_URL, f"pmi/{sha}/lift/{gid}")))


class RegisteredFixtureTests(unittest.TestCase):
    """Run on Agent E's fixtures when present; never required."""

    def test_fixtures_if_present(self):
        found = [os.path.join(FIXTURES, n) for n in ("small_frame.ifc", "multistorey_core.ifc", "edge_cases.ifc")
                 if os.path.isfile(os.path.join(FIXTURES, n))]
        if not found:
            self.skipTest("fixtures not present")
        for p in found:
            with self.subTest(p=os.path.basename(p)):
                a, b = understand(p), understand(p)
                self.assertEqual(dumps(a), dumps(b))
                self.assertEqual(a["schema_version"], "pmi-ifc-understanding/1")
                for c in a["support_candidates"]:
                    self.assertIs(c["verified"], False)


if __name__ == "__main__":
    unittest.main()
