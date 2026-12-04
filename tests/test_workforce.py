"""STRIP-F1: workforce, crew and productivity semantics (hypothetical declarations only)."""

import csv
from copy import deepcopy
from pathlib import Path
import unittest

from pmi_core.construction import workforce as wf

ROOT = Path(__file__).resolve().parents[1]
BCCA = ROOT / "data/processed/candidates/stage4_0b/bcca2023/bcca2023_decompositions.csv"
PROV = {"declared_by": "unit test", "declared_on": "2026-11-30", "evidence_ref": "synthetic",
        "input_state": "hypothetical_fixture", "approval_state": "PENDING"}


def declaration(**crew):
    row = {"composition": {"TO00400": 2, "TP00100": 1}, "available_crews": 1,
           "working_method": "trade_parallel", "provenance": PROV}
    row.update(crew)
    return {"contract_version": wf.VERSION,
            "workers": {"TO00400": {"count": 2, "provenance": PROV}, "TP00100": {"count": 1, "provenance": PROV}},
            "crews": {"HYP-FORM": row}}


def catalogue_basis():
    """Read 05HED00001 directly from the registered BCCA extraction (independent of the module)."""
    with BCCA.open(encoding="utf-8") as stream:
        rows = [r for r in csv.DictReader(stream) if r["parent"] == "05HED00001"]
    return {"code": "05HED00001", "unit": "m2", "source_sha256": rows[0]["source_sha256"],
            "labour_lines": [{"resource_code": r["child"], "person_hours_per_unit": float(r["yield_per_unit"]),
                              "unit": "m2"} for r in rows]}


class WorkforceTests(unittest.TestCase):
    def assertCode(self, code, func, *args):
        with self.assertRaises(wf.WorkforceError) as caught:
            func(*args)
        self.assertEqual(caught.exception.code, code)

    def test_headcount_of_three_is_not_three_crews(self):
        self.assertCode("HEADCOUNT_NOT_CREW_COUNT", wf.validate_workforce, declaration(available_crews=3))

    def test_missing_composition_method_or_count_refuses(self):
        for field, code in (("composition", "CREW_COMPOSITION_MISSING"), ("working_method", "WORKING_METHOD_MISSING"),
                            ("available_crews", "CREW_COUNT_MISSING")):
            data = declaration()
            del data["crews"]["HYP-FORM"][field]
            self.assertCode(code, wf.validate_workforce, data)
        empty = declaration()
        empty["crews"] = {}
        self.assertCode("CREW_COMPOSITION_MISSING", wf.validate_workforce, empty)

    def test_insufficient_trade_workforce(self):
        self.assertCode("TRADE_WORKFORCE_INSUFFICIENT", wf.validate_workforce,
                        declaration(composition={"TO00400": 3, "TP00100": 1}))
        self.assertCode("TRADE_UNDECLARED", wf.validate_workforce,
                        declaration(composition={"TO00400": 2, "TP00999": 1}))

    def test_two_crews_cannot_share_the_same_workers(self):
        data = declaration()
        data["crews"]["SECOND"] = deepcopy(data["crews"]["HYP-FORM"])
        self.assertCode("WORKER_DOUBLE_ALLOCATION", wf.validate_workforce, data)

    def test_concurrent_allocations_exceeding_workers(self):
        data = declaration()
        wf.check_concurrent_allocation([{"crew_id": "HYP-FORM", "start": 0, "end": 60, "crews": 1},
                                        {"crew_id": "HYP-FORM", "start": 60, "end": 90, "crews": 1}], data)
        self.assertCode("WORKER_DOUBLE_ALLOCATION", wf.check_concurrent_allocation,
                        [{"crew_id": "HYP-FORM", "start": 0, "end": 60, "crews": 1},
                         {"crew_id": "HYP-FORM", "start": 30, "end": 90, "crews": 1}], data)

    def test_valid_declaration_reports_one_complete_crew(self):
        result = wf.validate_workforce(declaration())
        self.assertEqual(result["crews"]["HYP-FORM"],
                         {"available_crews": 1, "complete_crews_from_workers": 1, "workers_per_crew": 3})

    def test_catalogue_coefficients_are_preserved(self):
        basis = wf.catalogue_labour_basis(catalogue_basis())
        self.assertEqual(basis["coefficients"], {"TO00400": {"person_hours_per_unit": 0.03, "unit": "person_h/m2"},
                                                 "TP00100": {"person_hours_per_unit": 0.15, "unit": "person_h/m2"}})
        self.assertEqual(basis["source_sha256"],
                         "bee06981c4447c6b07a3434a6a4d934de11a7498687b0bf3462ba2ce36b7817d")
        result = wf.crew_productivity(basis, declaration(), "HYP-FORM")
        self.assertEqual(result["catalogue_coefficients"], basis["coefficients"])

    def test_person_hour_versus_crew_hour_conversion(self):
        basis = wf.catalogue_labour_basis(catalogue_basis())
        self.assertAlmostEqual(wf.person_hours(10, basis), 1.8)  # 10 m2 x (0.03 + 0.15) person-h/m2
        parallel = wf.crew_productivity(basis, declaration(), "HYP-FORM")
        self.assertEqual((parallel["exact"], parallel["unit"]), ("20/3", "m2/crew_h"))  # min(2/0.03, 1/0.15)
        pooled = wf.crew_productivity(basis, declaration(working_method="interchangeable"), "HYP-FORM")
        self.assertEqual(pooled["exact"], "50/3")  # 3 / 0.18
        self.assertCode("TRADE_WORKFORCE_INSUFFICIENT", wf.crew_productivity, basis,
                        _with_workers(declaration(composition={"TO00400": 2}), {"TO00400": 2}), "HYP-FORM")

    def test_unpending_provenance_refuses(self):
        data = declaration()
        data["crews"]["HYP-FORM"]["provenance"] = {**PROV, "approval_state": "APPROVED"}
        self.assertCode("WORKFORCE_PROVENANCE_MISSING", wf.validate_workforce, data)


def _with_workers(data, counts):
    data["workers"] = {t: {"count": n, "provenance": PROV} for t, n in counts.items()}
    return data


if __name__ == "__main__":
    unittest.main()
