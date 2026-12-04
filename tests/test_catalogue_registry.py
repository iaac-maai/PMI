"""C-F1: fail-closed BCCA existence and applicability."""

from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from pmi_core.construction import catalogue_registry as cat


class CatalogueRegistryTests(unittest.TestCase):
    def assertCode(self, code, func, *args, **kwargs):
        with self.assertRaises(cat.CatalogueError) as caught:
            func(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def test_fabricated_code_refused(self):
        self.assertCode("CATALOGUE_CODE_UNKNOWN", cat.lookup, "05HHP99999")
        self.assertCode("CATALOGUE_CODE_UNKNOWN", cat.check_concrete_selection, {"COL": "05HHP99999"})
        self.assertCode("CATALOGUE_CODE_UNKNOWN", cat.lookup, "05HHP#")

    def test_known_item_is_not_an_engineering_correspondence(self):
        evidence = cat.check_concrete_selection({"COL": "05HHP00103", "BEAM": "05HHJ00103", "SLAB": "05HHL00103"})
        self.assertEqual(evidence["COL"]["catalogue_designation"], "HA-30/P/20/XC2")
        self.assertTrue(all(e["engineering_correspondence"] == "NOT_ASSUMED" and e["approval_state"] == "PENDING"
                            for e in evidence.values()))

    def test_wrong_operation_scope_unit_or_family(self):
        self.assertCode("CATALOGUE_SCOPE_MISMATCH", cat.check_use, "05HED00001", "formwork_installation")
        self.assertCode("CATALOGUE_SCOPE_MISMATCH", cat.check_use, "05HEM00001", "formwork_stripping")
        self.assertCode("CATALOGUE_UNIT_MISMATCH", cat.check_use, "05HED00001", "formwork_stripping", unit="m3")
        self.assertCode("CATALOGUE_FAMILY_MISMATCH", cat.check_concrete_selection, {"BEAM": "05HHP00103"})
        self.assertCode("CATALOGUE_SCOPE_MISMATCH", cat.check_concrete_selection, {"COL": "05HED00001"})
        item = cat.check_use("05HED00001", "formwork_stripping", unit="m2")
        self.assertEqual({(l["child"], l["yield_per_unit"]) for l in item["decomposition"]},
                         {("TO00400", 0.03), ("TP00100", 0.15)})

    def test_missing_or_altered_source_evidence_refused(self):
        with TemporaryDirectory() as folder:
            for name in cat.FILES_SHA256_LF:
                shutil.copyfile(cat.FOLDER / name, Path(folder) / name)
            path = Path(folder) / "bcca2023_concepts.csv"
            path.write_bytes(path.read_bytes() + b"x")
            self.assertCode("CATALOGUE_SOURCE_UNREGISTERED", cat.lookup, "05HED00001", folder=Path(folder))
        with TemporaryDirectory() as folder, self.assertRaises(FileNotFoundError):
            cat.lookup("05HED00001", folder=Path(folder))


if __name__ == "__main__":
    unittest.main()
