"""C01 P3: hand-calculated metrics with unequal project sizes and related variants; group bootstrap."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import evaluate as E  # noqa: E402

# Base group g1 has two related variants of unequal size; g2 one project.
PID = np.array(["g1-base", "g1-tight", "g1-tight", "g1-tight", "g2-base", "g2-base"])
GID = np.array(["g1", "g1", "g1", "g1", "g2", "g2"])
VAR = np.array(["base", "tight", "tight", "tight", "base", "base"])
Y = np.array([10.0, 0.0, 0.0, 30.0, 5.0, 5.0])
PRED = np.array([12.0, 1.0, 0.0, 20.0, 5.0, 9.0])  # abs = 2,1,0,10,0,4 ; e = 2,1,0,-10,0,4


class HandMetricTests(unittest.TestCase):
    def test_project_level_metrics_use_individual_projects(self):
        m = E.metrics(PRED, Y, PID, VAR, contention=np.array(["high"] * 4 + ["low"] * 2))
        self.assertAlmostEqual(m["MAE"], 17 / 6)
        self.assertAlmostEqual(m["macro_project_MAE"], (2 + 11 / 3 + 2) / 3)  # 23/9
        self.assertAlmostEqual(m["aggregate_error"], (2 + 9 + 4) / 3)
        self.assertEqual(m["n_projects"], 3)
        self.assertAlmostEqual(m["by_variant"]["base"], 2.0)
        self.assertAlmostEqual(m["by_variant"]["tight"], 11 / 3)
        self.assertAlmostEqual(m["by_contention"]["high"], 13 / 4)
        self.assertAlmostEqual(m["MAE_pos"], (2 + 10 + 0 + 4) / 4)
        self.assertAlmostEqual(m["MAE_zero"], 0.5)
        # The original candidate's group-level aggregation would give a different (wrong) value.
        self.assertNotAlmostEqual(E.metrics(PRED, Y, GID)["macro_project_MAE"], m["macro_project_MAE"])

    def test_variants_move_together_in_bootstrap(self):
        a = np.array([1.0, 5.0])
        b = np.array([2.0, 6.0])
        same_group = E.bootstrap(a, b, np.array(["g", "g"]), n=300)
        self.assertEqual(same_group["n_groups"], 1)
        self.assertAlmostEqual(same_group["r_ci"][0], same_group["r_ci"][1])
        self.assertAlmostEqual(same_group["r_ci"][0], 1 - 3 / 4)
        separate = E.bootstrap(a, b, np.array(["p1", "p2"]), n=300)
        self.assertLess(separate["r_ci"][0], separate["r_ci"][1])

    def test_bootstrap_weights_are_group_multiplicities(self):
        rng = np.random.default_rng(0)
        w = E.group_weights(rng, 5)
        self.assertEqual(int(w.sum()), 5)
        self.assertEqual(len(w), 5)

    def test_seed_summary_hand_values(self):
        s = E.seed_summary([{"MAE": 1.0}, {"MAE": 3.0}, {"MAE": 2.0}])
        self.assertAlmostEqual(s["MAE"]["mean"], 2.0)
        self.assertAlmostEqual(s["MAE"]["sd"], 1.0)
        self.assertEqual(s["MAE"]["n_seeds"], 3)
        self.assertIsNone(s["R2"]["mean"])

    def test_seed_abs_averages_postprocessed_errors(self):
        y = np.array([0.0, 4.0])
        got = E.seed_abs([np.array([-2.0, 4.0]), np.array([2.0, 0.0])], y)
        self.assertTrue(np.allclose(got, [1.0, 2.0]))

    def test_report_target_complete_sections(self):
        def part(shift):
            return {"y": Y, "pid": PID + shift, "gid": GID + shift, "var": VAR, "con": np.array(["mixed"] * 6),
                    "fam": np.array(["F"] * 6), "P": {"A5": [PRED, PRED + 1], "A6": [Y + 3, Y + 3]}}
        rep = E.report_target({"a": part("a"), "b": part("b")}, ["A5", "A6"], {"C2": "A6"}, 50, 1)
        self.assertEqual(set(rep["partitions"]), {"a", "b", "pooled"})
        self.assertIn("a_positive_wait", rep["comparisons"])
        pooled = rep["partitions"]["pooled"]["A5"]
        self.assertEqual(pooled["post_per_seed"][0]["n_projects"], 6)
        self.assertEqual(len(pooled["raw_per_seed"]), 2)
        self.assertEqual(rep["comparisons"]["pooled"]["C2"]["n_groups"], 4)
        self.assertIn("by_variant", pooled["post_per_seed"][0])

    def test_criteria_c7_tristate(self):
        c = {"r": 0.5, "d": 1.0, "r_ci": [0.2, 0.7]}
        pooled = {"C1": c, "C2": c, "C3": c}
        for status, expect in (("VERIFIED", True), ("UNVERIFIED", "UNVERIFIED"), ("INVALID", "INVALID")):
            res = E.criteria(pooled, {"t": pooled}, 0.0, status)
            self.assertEqual(res["C7"], expect)
            self.assertEqual(res["positive"], status == "VERIFIED")
        self.assertEqual(E.THRESH, {"C1": 0.10, "C2": 0.05, "C3": 0.05})

    def test_ci_scope_documented(self):
        self.assertIn("synthetic", E.CI_SCOPE)
        self.assertIn("not a statement about real projects", E.CI_SCOPE)


if __name__ == "__main__":
    unittest.main()
