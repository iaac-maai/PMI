from dataclasses import replace
from datetime import date
from decimal import Decimal as D
import unittest

from scenarios import CarbonLine, Provenance, RateLine, Scenario, carbon, cost, rank


source = Provenance("Disposable synthetic unit test", date(2026, 12, 2), "Synthetic", "synthetic")


class GenericScenarioTests(unittest.TestCase):
    def test_cost_unit_and_coverage(self):
        line = RateLine("specimen", D(2), "m3", D(4), "m3", "EUR", frozenset({"material", "crew"}), source)
        self.assertEqual(cost([line], currency="EUR", geography="Synthetic"), D(8))
        with self.assertRaisesRegex(ValueError, "same resource"):
            cost([line, replace(line, covers=frozenset({"crew"}))], currency="EUR", geography="Synthetic")
        with self.assertRaises(ValueError):
            cost([replace(line, rate_unit="crew_h")], currency="EUR", geography="Synthetic")

    def test_environmental_boundary(self):
        line = CarbonLine("specimen", D(2), "kg", "kg", D(3), "A1-A3", "transport outside scope", source)
        self.assertEqual(carbon([line], boundary="A1-A3", geography="Synthetic"), D(6))
        with self.assertRaises(ValueError):
            carbon([line, replace(line, subject="other", boundary="A4")], boundary="A1-A3", geography="Synthetic")

    def test_all_objectives_and_hard_feasibility_gate(self):
        rows = [Scenario("blocked", False, D(0), D(0), D(0)),
                Scenario("fast", True, D(8), D(2), D(1)), Scenario("cheap", True, D(2), D(3), D(2))]
        self.assertEqual(rank(rows, "A")[0][1], "cheap")
        self.assertEqual(rank(rows, "B")[0][1], "fast")
        self.assertEqual(rank(rows, "C")[0][1], "fast")
        self.assertEqual(rank(rows, "D", weights=(D(1),)*3, scales=(D(2),)*3)[0][1], "cheap")

    def test_missing_and_invalid_values(self):
        partial = Scenario("incomplete", True, None, D(3), None)
        self.assertEqual(rank([partial], "A"), [])
        with self.assertRaises(ValueError):
            rank([partial], "D", weights=(D(1),)*3, scales=(D(0),)*3)
