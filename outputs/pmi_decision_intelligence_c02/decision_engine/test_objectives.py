from decimal import Decimal as D
import unittest
from objectives import Alternative, Objective as O, Receipt, Status as S, compare as compare_with_grants


def compare(rows, project, criteria, weights=None, anchors=None):
    grants = {r.qualification_ref:(row.project,row.id,r) for row in rows
              for r in row.receipts if r.qualification_ref}
    feasible = {row.feasibility_ref:(row.project,row.id,row.revision_sha256) for row in rows
                if row.feasibility == "feasible"}
    return compare_with_grants(rows,project,criteria,weights,anchors,grants=grants,feasible_bindings=feasible)


class Objectives(unittest.TestCase):
    def make(self, id, pair, state="feasible"):
        return Alternative(id, "synthetic-project", "a"*64, state, f"synthetic-feasibility:{id}",
            tuple(Receipt(key, "a"*64, "common-synthetic-basis", "index", S.QUALIFIED,
                          D(value), "b"*64, f"synthetic-oracle:test-only:{id}:{key}")
                  for key, value in zip(O, pair)))

    def test_pareto_hard_exclusion_and_ties(self):
        rows = [self.make("a", ("1","3","2")), self.make("b", ("3","1","2")),
                self.make("tie", ("1","3","2")), self.make("dominated", ("3","3","2")),
                self.make("fail", ("0","0","0"), "infeasible")]
        criteria = {key: ("common-synthetic-basis","index") for key in O}
        result = compare(rows, "synthetic-project", criteria)
        self.assertEqual(result["pareto"], ["a","b","tie"])
        self.assertEqual(result["excluded"]["fail"], ["engineering_feasibility"])
        self.assertFalse(result["real_project_eligible"])
        result = compare(rows, "synthetic-project", criteria,
                         dict(zip(O, map(D, ("0.8","0.1","0.1")))),
                         {key: (D(0),D(4)) for key in O})
        self.assertEqual(result["selected"], ["a","tie"])

    def test_missing_stays_null(self):
        item = self.make("a", ("1","3","2"))
        missing = Receipt(O.COST,"a"*64,"common-synthetic-basis","index",S.MISSING,None,reason="no rate")
        row = Alternative(item.id,item.project,item.revision_sha256,item.feasibility,item.feasibility_ref,
                          (missing, *item.receipts[1:]))
        self.assertEqual(compare([row],item.project,{O.COST:("common-synthetic-basis","index")})["excluded"],
                         {"a":["cost:missing"]})
        self.assertEqual(compare([row],item.project,{O.TIME:("common-synthetic-basis","index")})["selected"],["a"])

    def test_qualification_requires_provenance(self):
        with self.assertRaises(ValueError):
            Receipt(O.TIME,"a"*64,"basis","minutes",S.QUALIFIED,D(0))
        with self.assertRaises(ValueError):
            Receipt(O.COST,"a"*64,"basis","EUR",S.UNRESOLVED,D(0),reason="missing")

    def test_incompatible_scope(self):
        item = self.make("a", ("1","3","2"))
        self.assertEqual(compare([item],item.project,{O.COST:("different","index")})["excluded"],
                         {"a":["cost:incompatible_binding"]})

    def test_self_asserted_receipt_and_feasibility_are_denied(self):
        item=self.make("a",("1","3","2"))
        criteria={O.COST:("common-synthetic-basis","index")}
        result=compare_with_grants([item],item.project,criteria)
        self.assertEqual(result["excluded"],{"a":["engineering_feasibility"]})
        result=compare_with_grants([item],item.project,criteria,
            feasible_bindings={item.feasibility_ref:(item.project,item.id,item.revision_sha256)})
        self.assertEqual(result["excluded"],{"a":["cost:untrusted_qualification"]})
