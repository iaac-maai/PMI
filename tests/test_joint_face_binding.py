"""J-F1: every S4 interface binds to one registered contact row and two reciprocal registered faces."""

import csv
from copy import deepcopy
from pathlib import Path
import unittest

from pmi_core.construction.joint_face_binding import bind_interfaces
from pmi_core.construction.workbook_v5 import adapt_v5

ROOT = Path(__file__).resolve().parents[1]
DELIVERY = ROOT / "research/teammateB_handover/speckle_structural_test_01/workbooks/v5"
S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC"


class JointFaceBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = adapt_v5(DELIVERY / "PMI_S4_Hypothetical_Engineering_Config_v5.xlsx",
                              DELIVERY / "Teammate_B_Decision_Log_v7.xlsx")
        cls.contacts = (S4 / "nandini/S4_Contact_Surface_Register.csv").read_bytes()
        cls.faces = (S4 / "nandini/S4_Face_Register.csv").read_bytes()
        with (S4 / "reports/S4_Identity_Crosswalk.csv").open(encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        cls.names = {v: {r["ifc_global_id_computational"]: r["pmi_element_id"] for r in rows if r["version_label"] == v}
                     for v in ("V1", "V2")}

    def bind(self, version, candidate=None):
        return bind_interfaces(version, candidate or self.report["candidates"][version], self.names[version],
                               self.contacts, self.faces)

    def test_all_interfaces_bind_uniquely(self):
        for version, count in (("V1", 16), ("V2", 24)):
            with self.subTest(version=version):
                rows = self.bind(version)
                self.assertEqual(len(rows), count)
                faces = [e["face_id"] for r in rows for e in r["elements"]]
                self.assertEqual(len(faces), len(set(faces)))
                self.assertTrue(all(r["engineering_status"] == "UNCONFIRMED_PENDING" for r in rows))

    def test_v2_cap_faces_are_distinguished(self):
        rows = {r["interface_id"]: r for r in self.bind("V2")}
        expected = {"V2:J13": ("X = -0.2", "V2-C01-F01", "V2-S01-F05"),
                    "V2:J14": ("Y = -0.2", "V2-C01-F03", "V2-S01-F07")}
        for identity, (plane, column_face, slab_face) in expected.items():
            row = rows[identity]
            self.assertEqual(row["plane"], plane)
            self.assertEqual({e["pmi_id"]: e["face_id"] for e in row["elements"]},
                             {"C01": column_face, "S01": slab_face})
        cap = [r for r in rows.values() if r["orientation"] == "vertical"
               and {e["pmi_id"][0] for e in r["elements"]} == {"C", "S"}]
        self.assertEqual(len(cap), 8)
        self.assertEqual(len({r["plane"] + r["elements"][0]["pmi_id"] for r in cap}), 8)

    def test_missing_or_contradictory_plane_refuses(self):
        candidate = deepcopy(self.report["candidates"]["V2"])
        candidate["intake"]["joint_preparation"]["interfaces"][12]["provenance"]["evidence_ref"] = "Joint_Treatment!A2:E7"
        with self.assertRaisesRegex(ValueError, "no contact plane"):
            self.bind("V2", candidate)
        candidate = deepcopy(self.report["candidates"]["V2"])
        candidate["intake"]["joint_preparation"]["interfaces"][12]["provenance"]["evidence_ref"] = \
            "Joint_Treatment!A2:E7; Contact_Inputs Y = -0.2"
        with self.assertRaisesRegex(ValueError, "contact_evidence"):
            self.bind("V2", candidate)

    def test_unregistered_register_bytes_refuse(self):
        with self.assertRaisesRegex(ValueError, "Unregistered"):
            bind_interfaces("V1", self.report["candidates"]["V1"], self.names["V1"], self.contacts + b"\n", self.faces)


if __name__ == "__main__":
    unittest.main()
