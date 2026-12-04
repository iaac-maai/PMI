"""STRIP-F2: formed-area reconciliation against the verified v5 quantities and Ahmed's face register.

Quantities only. No duration, cost or schedule is computed for S4 (D13).
"""

import csv
from collections import defaultdict
from hashlib import sha256
from math import fsum
from pathlib import Path
import unittest

from pmi_core.construction import formed_area
from pmi_core.construction.workbook_v5 import adapt_v5

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "research/teammateB_handover/speckle_structural_test_01/workbooks/v5"
FACES = ROOT / ("research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/"
                "nandini/S4_Face_Register.csv")
FACE_SHA = "4fecf1774a155c44d65375e9419bd57bb7ba2eb2d7f688d1402eeb361e7153d1"
CROSSWALK = FACES.parents[1] / "reports/S4_Identity_Crosswalk.csv"


def register_contributions():
    """Independent per-element areas from the registered face register (not the workbook code)."""
    data = FACES.read_bytes()
    assert sha256(data).hexdigest() == FACE_SHA
    out = defaultdict(lambda: {"standard": 0.0, "panel": 0.0, "stop": 0.0})
    for row in csv.DictReader(data.decode("utf-8-sig").splitlines()):
        name, area, side = row["element"], float(row["area_m2"]), row["orientation"]
        key = (row["version"], name)
        if row["kind"] == "EXTERNAL":
            top, column_base = side == "+Z", name.startswith("C") and side == "-Z"
            if not top and not column_base:
                out[key]["standard"] += area
        elif row["kind"] == "CONTACT" and name.startswith("C") and side[-1] in "XY":
            out[key]["panel" if row["neighbour"].startswith("B") else "stop"] += area
    return out


class FormedAreaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = adapt_v5(DELIVERY / "PMI_S4_Hypothetical_Engineering_Config_v5.xlsx",
                              DELIVERY / "Teammate_B_Decision_Log_v7.xlsx")
        with CROSSWALK.open(encoding="utf-8-sig") as stream:
            cls.names = {(r["version_label"], r["ifc_global_id_computational"]): r["pmi_element_id"]
                         for r in csv.DictReader(stream)}

    def rows(self, version):
        return formed_area.element_basis(self.report["candidates"][version], version)

    def test_version_totals_match_verified_staged_formwork(self):
        for version, expected in {"V1": (79.28, 0.72, 0.0, 80.00), "V2": (84.31, 0.72, 0.72, 85.75)}.items():
            with self.subTest(version=version):
                sums = formed_area.reconcile(self.rows(version), self.report["quantities"][version])
                got = (sums["standard_m2"], sums["staged_addition_m2"], sums["stop_end_m2"], sums["formed_m2"])
                for value, target in zip(got, expected):
                    self.assertAlmostEqual(value, target, places=6)

    def test_each_element_matches_the_face_register(self):
        faces = register_contributions()
        for version in ("V1", "V2"):
            for gid, row in self.rows(version).items():
                name = self.names[(version, gid)]
                with self.subTest(version=version, element=name):
                    reg = faces[(version, name)]
                    self.assertAlmostEqual(row["standard_m2"], reg["standard"], places=6)
                    self.assertAlmostEqual(row["staged_addition_m2"], reg["panel"], places=6)
                    self.assertAlmostEqual(row["stop_end_m2"], reg["stop"], places=6)
                    expected_panel = 0.18 if name.startswith("C") else 0.0
                    self.assertAlmostEqual(row["staged_addition_m2"], expected_panel, places=9)

    def test_stop_end_has_one_owner_and_is_counted_once(self):
        v2 = self.rows("V2")
        owners = {gid: r["stop_end_owner_pool"] for gid, r in v2.items() if r["stop_end_m2"]}
        self.assertEqual(len(owners), 4)
        self.assertEqual(set(owners.values()), {"COLUMN-FORMS"})
        self.assertTrue(all(r["stop_end_m2"] == 0 and r["stop_end_owner_pool"] is None
                            for r in self.rows("V1").values()))
        self.assertAlmostEqual(fsum(r["formed_m2"] for r in v2.values()),
                               fsum(r["standard_m2"] + r["staged_addition_m2"] + r["stop_end_m2"]
                                    for r in v2.values()), places=12)

    def test_missing_component_refuses(self):
        candidate = self.report["candidates"]["V1"]
        gid = next(iter(candidate["intake"]["column_panels_by_global_id"]))
        broken = {**candidate, "intake": {**candidate["intake"], "column_panels_by_global_id": {
            k: v for k, v in candidate["intake"]["column_panels_by_global_id"].items() if k != gid}}}
        with self.assertRaisesRegex(ValueError, "staged addition"):
            formed_area.element_basis(broken, "V1")

    def test_production_area_requires_declared_addition_and_matching_basis(self):
        additions = {"g": {"value": 0.18, "unit": "m2", "evidence_ref": "synthetic"}}
        self.assertAlmostEqual(formed_area.production_area("g", 5.0, 0.18, additions), 5.36)
        with self.assertRaisesRegex(ValueError, "staged formwork addition"):
            formed_area.production_area("g", 5.0, 0.0, {})
        with self.assertRaisesRegex(ValueError, "area basis"):
            formed_area.production_area("g", 5.0, 0.0, additions, {"area_basis": "standard_and_bundled"})
        zero = {"g": {"value": 0, "unit": "m2", "evidence_ref": "synthetic"}}
        self.assertEqual(formed_area.production_area("g", 5.0, 0.0, zero, {"area_basis": "standard_and_bundled"}), 5.0)


if __name__ == "__main__":
    unittest.main()
