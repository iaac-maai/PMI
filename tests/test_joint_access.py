"""JA-F1: five-source interface cross-check (R2 evidence) and joint physical-access refusal."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from pmi_core.bim.geometry_qualified import qualify_ifc_model
from pmi_core.construction import joint_access as ja
from pmi_core.construction.s4_v5_quantities import _category
from pmi_core.construction.workbook_v5 import adapt_v5

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "research/teammateB_handover/speckle_structural_test_01/workbooks/v5"
R2 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2"
R2_ZIP_SHA = "66ddf316bf8ef2fbfdd105b2cecdd8c2f925d6ef2f3751849e49771adb3888dd"


def r2_sources():
    """Load the R2 registers, face-contact JSON, crosswalk and registered-IFC contact surfaces."""
    contacts = (R2 / "nandini/S4_Contact_Surface_Register.csv").read_bytes()
    faces = (R2 / "nandini/S4_Face_Register.csv").read_bytes()
    face_contact = json.loads((R2 / "nandini/S4_Face_Contact_Register.json").read_text(encoding="utf-8"))
    with (R2 / "reports/S4_Identity_Crosswalk.csv").open(encoding="utf-8-sig") as stream:
        cross = list(csv.DictReader(stream))
    categories = {}
    for row in csv.DictReader(faces.decode("utf-8-sig").splitlines()):
        if row["kind"] == "CONTACT":
            categories[(row["version"], row["face_id"])] = _category(row["version"], row["element"], row["orientation"],
                                                                     row["neighbour"], row["kind"])
    sources = {}
    for version in ("V1", "V2"):
        names = {r["ifc_global_id_computational"]: r["pmi_element_id"] for r in cross if r["version_label"] == version}
        ifc = R2 / f"ifc/S4_{version}_computational_IFC4.ifc"
        records = qualify_ifc_model(ifc, include_pairs=True)["pairs"]["contact_surface_records"]
        sources[version] = (names, records)
    return contacts, faces, face_contact, categories, sources


class JointAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = adapt_v5(DELIVERY / "PMI_S4_Hypothetical_Engineering_Config_v5.xlsx",
                              DELIVERY / "Teammate_B_Decision_Log_v7.xlsx")
        cls.zip_ok = sha256((R2 / "PMI_S4_Computational_IFC_20261130_R2.zip").read_bytes()).hexdigest() == R2_ZIP_SHA
        cls.contacts, cls.faces, cls.face_contact, cls.categories, cls.sources = r2_sources()
        cls.rows = {}
        for version in ("V1", "V2"):
            names, records = cls.sources[version]
            cls.rows[version] = ja.cross_check(version, cls.report["candidates"][version], names, cls.contacts,
                                               cls.faces, cls.face_contact, records, cls.categories)

    def test_r2_archive_is_the_registered_delivery(self):
        self.assertTrue(self.zip_ok)

    def test_all_40_interfaces_agree_across_seven_sources(self):
        self.assertEqual((len(self.rows["V1"]), len(self.rows["V2"])), (16, 24))
        lateral = [r for r in self.rows["V2"] if r["orientation"] == "vertical"
                   and {e["pmi_id"][0] for e in r["elements"]} == {"C", "S"}]
        self.assertEqual(sorted((r["elements"][0]["pmi_id"], r["plane"]) for r in lateral), [
            ("C01", "X = -0.2"), ("C01", "Y = -0.2"), ("C02", "X = 6.2"), ("C02", "Y = -0.2"),
            ("C03", "X = 6.2"), ("C03", "Y = 6.2"), ("C04", "X = -0.2"), ("C04", "Y = 6.2")])
        self.assertAlmostEqual(sum(r["contact_area_m2"] for r in lateral), 0.72, places=9)
        self.assertTrue(all(r["plane"].startswith("Z") is False for r in lateral))

    def test_release_bound_on_covered_faces_gives_24_affected_records(self):
        """V1: 8 beam-column; V2: 8 beam-column + 8 lateral cap. Horizontal joints are unaffected."""
        affected = {}
        for version, rows in self.rows.items():
            declarations = {}
            for row in rows:
                cats = row["face_categories"]
                earlier = next(e for e in row["elements"] if cats[e["face_id"]] in ja.FORMED_CATEGORIES
                               or cats[e["face_id"]] in ja.OPEN_CATEGORIES)
                later = next(e for e in row["elements"] if e is not earlier)
                declarations[row["interface_id"]] = {"dependencies": {
                    "after": {"element_global_id": earlier["global_id"], "event": "RELEASE"},
                    "before": {"element_global_id": later["global_id"], "event": "POUR"}}}
            affected[version] = ja.access_register(rows, declarations)
        self.assertEqual((len(affected["V1"]), len(affected["V2"])), (8, 16))
        self.assertTrue(all(r["orientation"] == "vertical" and r["proposed_earlier_bound"].endswith("STRIP (completed)")
                            for rows in affected.values() for r in rows))

    def test_access_rule_refuses_covered_surface_and_spares_open_tops(self):
        covered = ja.exposure_requirement("ADD-COL-PANEL", "col")
        with self.assertRaisesRegex(ValueError, "stays covered"):
            ja.check_access("X:J01", {"element_global_id": "col", "event": "RELEASE"}, covered)
        ja.check_access("X:J01", {"element_global_id": "col", "event": "STRIP"}, covered)
        ja.check_access("X:J02", {"element_global_id": "beam", "event": "RELEASE"},
                        ja.exposure_requirement("NF-JOINT-H-LOWER", "beam"))
        with self.assertRaisesRegex(ValueError, "missing"):
            ja.check_access("X:J03", {"element_global_id": "col", "event": "STRIP"}, None)
        with self.assertRaisesRegex(ValueError, "Contradictory"):
            ja.check_access("X:J04", {"element_global_id": "other", "event": "STRIP"}, covered)
        with self.assertRaisesRegex(ValueError, "undetermined"):
            ja.exposure_requirement("NF-UNKNOWN", "col")


if __name__ == "__main__":
    unittest.main()
