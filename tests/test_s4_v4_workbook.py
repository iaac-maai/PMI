"""Validate the v4 adapter's read-only projection and formula subset."""

import hashlib
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from pmi_core.construction.workbook_v4 import QuantityFormulas, WORKBOOK_SHA256, adapt_v4

WORKBOOK = (Path(__file__).resolve().parents[1] / "research/teammateB_handover"
            / "speckle_structural_test_01/workbooks/v4/PMI_S4_Hypothetical_Engineering_Config_v4.xlsx")


class WorkbookTests(unittest.TestCase):
    def test_v4_quantities_and_readiness_preserve_provenance_and_missing_values(self):
        report = adapt_v4(WORKBOOK)
        self.assertEqual(report["quantity_issues"], [])
        self.assertEqual(set(report["candidates"]), {"V1", "V2"})
        self.assertFalse(report["execution_authorized"])
        storeys = []
        for version, (kg, area, surface_count) in zip(("V1", "V2"),
                                                     ((990.09717159, 79.28, 16), (1007.143202, 84.31, 24))):
            row = report["candidates"][version]
            self.assertFalse(row["execution_authorized"])
            self.assertFalse(row["assessment"]["ready"])
            self.assertEqual(row["assessment"]["validation_issues"], [])
            self.assertEqual(len(row["assessment"]["blockers"]), 41)
            values = row["configuration"]["versions"]
            self.assertEqual(set(values), {version})
            source = values[version]
            storeys.append({s["storey_global_id"] for s in source["storeys"]})
            self.assertEqual(source["support_relationships"], [])
            self.assertEqual(len(source["contact_evidence"]), surface_count)
            self.assertTrue(all(c["geometric_contact_only"] for c in source["contact_evidence"]))
            elements = source["elements"].values()
            self.assertAlmostEqual(sum(e["reinforcement"]["total_kg"]["value"] for e in elements), kg, places=6)
            self.assertAlmostEqual(sum(e["formwork"]["F-B"]["standard_formwork_m2"]["value"] for e in elements), area)
            self.assertTrue(all("specification_id" not in e for e in elements))
            pool = {p["pool_id"]: p["capacity"] for p in source["resources"]}
            self.assertEqual(pool["BEAM-FORMS"]["count"], 2)
            self.assertEqual(pool["PROPS"]["state"], "MISSING")
        self.assertEqual([len(v) for v in storeys], [2, 2])
        self.assertFalse(storeys[0] & storeys[1])
        self.assertEqual(hashlib.sha256(WORKBOOK.read_bytes()).hexdigest(), WORKBOOK_SHA256)

    def test_unregistered_workbook_refused_before_opening(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        path = Path(folder) / "other.xlsx"
        path.write_bytes(b"unregistered")
        with self.assertRaisesRegex(ValueError, "WORKBOOK_SHA_MISMATCH"):
            adapt_v4(path)

    def test_quantity_subset_refuses_unknown_functions_and_cycles(self):
        workbook = Workbook()
        form = workbook.create_sheet("Formwork_Options")
        workbook.create_sheet("Rebar_BOQ")
        workbook.create_sheet("Rebar_Params")["B2"] = 2
        form["C2"], form["D2"] = 4, 3
        form["G2"] = "=MIN(C2,D2)^2+Rebar_Params!$B$2"
        form["G3"] = '=INDIRECT("C2")'
        form["G4"] = "=G4"
        form["G5"] = None
        quantity = QuantityFormulas(workbook)
        self.assertEqual(quantity.number("Formwork_Options", "G2"), 11)
        for cell, issue in (("G3", "Unsupported"), ("G4", "Cyclic"), ("G5", "invalid numeric quantity")):
            with self.subTest(cell=cell), self.assertRaisesRegex(ValueError, issue):
                quantity.number("Formwork_Options", cell)
