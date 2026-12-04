"""Hand-computed simulator cases. Calendar: Mon-Fri 08:00-12:00 and 13:00-17:00; t=0 is Monday 00:00."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import simulator as S  # noqa: E402

MON8, MON12, MON13, MON17 = 480, 720, 780, 1020
TUE8 = 1440 + 480


def run(durations, demands, caps, edges):
    return S.simulate(durations, demands, caps, edges)


class CalendarTests(unittest.TestCase):
    def setUp(self):
        self.c = S.Calendar()

    def test_week_total(self):
        self.assertEqual(self.c.per_week, 2400)

    def test_worked_and_inverse(self):
        self.assertEqual(self.c.worked(MON8), 0)
        self.assertEqual(self.c.worked(MON13), 240)
        self.assertEqual(self.c.worked(TUE8), 480)
        self.assertEqual(self.c.inverse(240), MON12)
        self.assertEqual(self.c.inverse(2400), 4 * 1440 + 1020)

    def test_next_working(self):
        self.assertEqual(self.c.next_working(0), MON8)
        self.assertEqual(self.c.next_working(MON12), MON13)
        self.assertEqual(self.c.next_working(4 * 1440 + 1020), 10080 + 480)  # Fri 17:00 -> Mon 08:00
        self.assertEqual(self.c.next_working(MON8 + 5), MON8 + 5)

    def test_finish_spans_lunch(self):
        self.assertEqual(self.c.finish(MON8 + 180, 120), MON13 + 60)


class DispatchTests(unittest.TestCase):
    def test_two_activities_one_resource(self):
        out = run([120, 120], [[1, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1], [])
        self.assertEqual(out["constrained"]["start_cal"], [MON8, MON8 + 120])  # tie -> lower id first
        self.assertEqual(out["resource_wait_wm"], [0, 120])
        self.assertEqual(out["displacement_wm"], [0, 120])
        self.assertEqual(out["propagated_wm"], [0, 0])

    def test_zero_wait_unconstrained(self):
        out = run([120, 120], [[1, 0, 0, 0], [1, 0, 0, 0]], [2, 1, 1, 1], [])
        self.assertEqual(out["resource_wait_wm"], [0, 0])
        self.assertEqual(out["displacement_wm"], [0, 0])

    def test_nonworking_gap_not_counted(self):
        # A occupies the crew all Monday (480 wm, ends Mon 17:00); B starts Tue 08:00.
        out = run([480, 60], [[1, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1], [])
        self.assertEqual(out["constrained"]["start_cal"][1], TUE8)
        self.assertEqual(out["resource_wait_wm"][1], 480)
        self.assertEqual(out["nonworking_in_wait_cal"][1], (TUE8 - MON8) - 480)  # lunch + night

    def test_hold_not_counted_as_resource_wait(self):
        # A -> B with 1440 cal-min hold, no contention: B waits only for the hold.
        out = run([120, 60], [[0, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1], [(0, 1, 1440)])
        self.assertEqual(out["constrained"]["start_cal"][1], MON8 + 120 + 1440)
        self.assertEqual(out["resource_wait_wm"][1], 0)
        self.assertEqual(out["hold_extension_cal"][1], 1440)

    def test_hold_then_resource_wait(self):
        # C (2400 wm, crew R0) runs Mon 08:00 - Fri 17:00. A(120) -> B(60, R0) hold 1440.
        # B released Tue 10:00 (W=600), starts next Mon 08:00 (W=2400): wait 1800.
        out = run([120, 60, 2400], [[0, 0, 0, 0], [1, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1],
                  [(0, 1, 1440)])
        self.assertEqual(out["constrained"]["start_cal"][1], 10080 + 480)
        self.assertEqual(out["resource_wait_wm"][1], 1800)
        self.assertEqual(out["displacement_wm"][1], 1800)
        self.assertEqual(out["hold_extension_cal"][1], 1440)

    def test_dependency_wait_not_counted(self):
        # C (240, R0) outranks A (120, R0); A waits 240; B (no resource) follows A: propagated only.
        out = run([120, 60, 240], [[1, 0, 0, 0], [0, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1],
                  [(0, 1, 0)])
        self.assertEqual(out["constrained"]["start_cal"], [MON13, MON13 + 120, MON8])
        self.assertEqual(out["resource_wait_wm"], [240, 0, 0])
        self.assertEqual(out["propagated_wm"][1], 240)
        self.assertEqual(out["displacement_wm"][1], 240)

    def test_demand_above_capacity_rejected(self):
        with self.assertRaises(ValueError):
            run([60], [[2, 0, 0, 0]], [1, 1, 1, 1], [])

    def test_decomposition_identity_on_generated(self):
        import generator as G
        for p in G.make_variants("F2_frame_high", 0, master_seed=G.SMOKE_SEED):
            out = S.simulate_project(p)
            for w, pr, d in zip(out["resource_wait_wm"], out["propagated_wm"], out["displacement_wm"]):
                self.assertGreaterEqual(w, 0)
                self.assertGreaterEqual(pr, 0)
                self.assertEqual(w + pr, d)
            if p.variant == "unconstrained":
                self.assertEqual(sum(out["resource_wait_wm"]), 0)
            for r in range(4):  # capacity never exceeded at any start instant
                con = out["constrained"]
                for t in set(con["start_cal"]):
                    used = sum(p.demands[i][r] for i in range(p.n)
                               if con["start_cal"][i] <= t < con["finish_cal"][i])
                    self.assertLessEqual(used, p.capacities[r])


if __name__ == "__main__":
    unittest.main()
