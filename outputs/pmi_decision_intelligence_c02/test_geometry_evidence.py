"""Geometry evidence against Ahmed's own exported figures (README / Validation_Summary.json) and hand calculations."""
import unittest

import geometry_evidence as ge


class Totals(unittest.TestCase):
    EXPECTED = {"V1": (102, 202.902, 224.25, 225, 106.38), "V2": (102, 213.481625, 236.4875, 225, 106.3625), "V3": (132, 264.056, 292.52, 300, 141.84)}

    def test_totals_match_ahmeds_validation_summary(self):
        for version, (elements, net, gross, contacts, area) in self.EXPECTED.items():
            m = ge.load(version)
            self.assertEqual(m["total"]["elements"], elements, version)
            self.assertAlmostEqual(m["total"]["net_m3"], net, 3, version)
            self.assertAlmostEqual(m["total"]["gross_m3"], gross, 3, version)
            self.assertEqual(m["contacts"]["count"], contacts, version)
            self.assertAlmostEqual(m["contacts"]["area_m2"], area, 3, version)
            self.assertTrue(m["contacts"]["match_ifc_relations"], version)

    def test_storey_and_component_totals_add_up(self):
        m = ge.load("V3")
        for key in ("net_m3", "formable_exposed_m2"):
            self.assertAlmostEqual(sum(s["total"][key] for s in m["by_storey"]), m["total"][key], 2)
            self.assertAlmostEqual(sum(c[key] for c in m["by_component"].values()), m["total"][key], 2)

    def test_footing_surfaces_by_hand(self):
        # 1.8 x 1.8 x 0.5 pad: four sides = 4 x 1.8 x 0.5 = 3.6 m2; the column sits on top, so no side contact.
        footing = next(r for r in ge.load("V1")["elements"] if r["key"] == "F-11")
        self.assertAlmostEqual(footing["formable_gross_m2"], 3.6, 4)
        self.assertAlmostEqual(footing["formable_exposed_m2"], 3.6, 4)
        self.assertAlmostEqual(footing["contact_m2"], 0.16, 4)

    def test_exposed_never_exceeds_gross(self):
        for version in ge.MODELS:
            for r in ge.load(version)["elements"]:
                self.assertLessEqual(r["formable_exposed_m2"], r["formable_gross_m2"] + 1e-6, r["key"])


class Revisions(unittest.TestCase):
    def test_v1_to_v2_dimension_revision(self):
        d = ge.difference("V1", "V2")
        self.assertEqual((len(d["added"]), len(d["removed"])), (0, 0))
        self.assertAlmostEqual(d["change"]["net_m3"], 213.481625 - 202.902, 3)
        geometry = [m for m in d["modified"] if set(m["changed"]) & {"size_m", "low", "high", "net_m3"}]
        self.assertEqual(len(geometry), 30)  # 3 direct dimension revisions + 27 interface-driven
        self.assertTrue({"L02-C-22", "L02-BX-12", "L02-S"} <= {m["key"] for m in geometry})

    def test_v1_to_v3_extension(self):
        d = ge.difference("V1", "V3")
        self.assertEqual((len(d["added"]), len(d["removed"])), (30, 0))
        self.assertIn("L03-S", {m["key"] for m in d["modified"] if "type" in m["changed"]})

    def test_wrong_bytes_are_refused(self):
        original = ge.MODELS["V1"]["sha256"]
        ge.MODELS["V1"]["sha256"] = "0" * 64
        ge.load.cache_clear()
        try:
            with self.assertRaises(ge.EvidenceError):
                ge.load("V1")
        finally:
            ge.MODELS["V1"]["sha256"] = original
            ge.load.cache_clear()


if __name__ == "__main__":
    unittest.main()
