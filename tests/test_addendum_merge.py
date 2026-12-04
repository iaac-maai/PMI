"""Deterministic, auditable merge of addendum responses (synthetic documents only)."""

from copy import deepcopy
import unittest

from pmi_core.construction.addendum_merge import merge_responses
from pmi_core.construction.engineering_addendum import VERSION, VERSION_2

PROV_A = {"declared_by": "A", "declared_on": "2026-11-30", "evidence_ref": "first",
          "input_state": "hypothetical_fixture", "approval_state": "PENDING"}
PROV_B = {**PROV_A, "declared_by": "B", "evidence_ref": "second"}
BIND = {"V1": {"source_sha256": "a" * 64, "candidate_sha256": "b" * 64}}


def doc(contract=VERSION, **parts):
    return {"contract_version": contract, "workbook_sha256": "c" * 64, "bindings": deepcopy(BIND),
            "element_declarations": [], **parts}


def joint(interface, provenance, **fields):
    return {"interface_id": interface, "fields": fields, "provenance": provenance}


DEP_OLD = {"after": {"element_global_id": "col", "event": "RELEASE"}, "before": {"element_global_id": "beam", "event": "POUR"}}
DEP_NEW = {"after": {"element_global_id": "col", "event": "STRIP"}, "before": {"element_global_id": "beam", "event": "FORM"}}


class MergeTests(unittest.TestCase):
    def first(self):
        return doc(joints={"V1": [joint("V1:J01", PROV_A, owner_element_global_id="beam", method="m", dependencies=DEP_OLD),
                                  joint("V1:J02", PROV_A, owner_element_global_id="slab", dependencies=DEP_OLD)]})

    def second(self):
        return doc(VERSION_2, joints={"V1": [joint("V1:J01", PROV_B, owner_element_global_id="beam", dependencies=DEP_NEW)]})

    def test_undeclared_conflict_refuses(self):
        with self.assertRaisesRegex(ValueError, "no declared supersession"):
            merge_responses([("D2", self.first()), ("R1", self.second())])

    def test_declared_supersession_replaces_only_that_field_and_keeps_provenance(self):
        merged, ledger = merge_responses([("D2", self.first()), ("R1", self.second())],
                                         {"R1": {"joints/V1/V1:J01/dependencies"}})
        self.assertEqual(merged["contract_version"], VERSION_2)
        rows = [r for r in merged["joints"]["V1"] if r["interface_id"] == "V1:J01"]
        by_prov = {r["provenance"]["declared_by"]: r["fields"] for r in rows}
        self.assertEqual(by_prov["B"], {"dependencies": DEP_NEW})
        self.assertEqual(by_prov["A"], {"method": "m", "owner_element_global_id": "beam"})  # unrelated fields kept
        j02 = next(r for r in merged["joints"]["V1"] if r["interface_id"] == "V1:J02")
        self.assertEqual(j02["fields"]["dependencies"], DEP_OLD)  # not superseded, untouched
        actions = {(e["address"], e["action"]) for e in ledger["entries"]}
        self.assertIn(("joints/V1/V1:J01/dependencies", "superseded"), actions)
        self.assertIn(("joints/V1/V1:J01/owner_element_global_id", "repeat_identical"), actions)
        sup = next(e for e in ledger["entries"] if e["action"] == "superseded")
        self.assertEqual((sup["before"], sup["after"]), (DEP_OLD, DEP_NEW))

    def test_merge_is_deterministic(self):
        args = ([("D2", self.first()), ("R1", self.second())], {"R1": {"joints/V1/V1:J01/dependencies"}})
        self.assertEqual(merge_responses(*args)[1]["merged_sha256"], merge_responses(*args)[1]["merged_sha256"])

    def test_unused_supersession_and_binding_mismatch_refuse(self):
        with self.assertRaisesRegex(ValueError, "not exercised"):
            merge_responses([("D2", self.first()), ("R1", self.second())],
                            {"R1": {"joints/V1/V1:J01/dependencies", "joints/V1/V1:J02/dependencies"}})
        other = self.second()
        other["bindings"]["V1"]["candidate_sha256"] = "d" * 64
        with self.assertRaisesRegex(ValueError, "bindings differ"):
            merge_responses([("D2", self.first()), ("R1", other)], {"R1": {"joints/V1/V1:J01/dependencies"}})

    def test_link_rules_expand_and_conflicting_lags_refuse(self):
        key = {"predecessor_global_id": "p", "predecessor_event": "RELEASE", "successor_global_id": "s",
               "successor_event": "FORM"}
        a = doc(link_rules=[{"targets": {"V1": [key]}, "fields": {"lag_minutes": 0, "lag_basis": "elapsed"},
                             "provenance": PROV_A}])
        b = doc(VERSION_2, links={"V1": [{**key, "lag_minutes": 30, "lag_basis": "elapsed", "provenance": PROV_B}]})
        merged, _ = merge_responses([("A", a)])
        self.assertEqual(merged["links"]["V1"][0]["lag_minutes"], 0)
        with self.assertRaisesRegex(ValueError, "Conflicting declarations for links/V1/"):
            merge_responses([("A", a), ("B", b)])


if __name__ == "__main__":
    unittest.main()
