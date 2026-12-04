from dataclasses import replace
import unittest

from prediction_contract import Feature, Request, Result


class PredictionContract(unittest.TestCase):
    def setUp(self):
        self.request = Request("mlp", "a" * 64, "b" * 64, "whole_project_duration", "manual/1",
                               (Feature("area", "m2", "user_assumed", 124),))

    def test_withheld_result_carries_no_value(self):
        result = Result(self.request, "unavailable", None, None, "outside domain", "known-scope")
        self.assertIsNone(result.value)
        with self.assertRaises(ValueError):
            replace(result, value=1)
        with self.assertRaises(ValueError):
            replace(result, reason=None)

    def test_unknown_units_remain_null_and_calibration_is_explicit(self):
        result = Result(self.request, "available", 12.5, None, None, "known-scope")
        self.assertIsNone(result.unit)
        with self.assertRaises(ValueError):
            replace(result, uncertainty_interval=(10.0, 15.0))
        accepted = replace(result, uncertainty_interval=(10.0, 15.0), calibration_sha256="c" * 64)
        self.assertEqual(accepted.uncertainty_interval, (10.0, 15.0))
        with self.assertRaises(ValueError):
            replace(result, official_engine_eligible=True)


if __name__ == "__main__":
    unittest.main()
