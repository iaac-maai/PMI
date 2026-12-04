"""Model matching, edge shuffling, metrics/bootstrap arithmetic and the review gate."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402
import torch  # noqa: E402

import evaluate as E  # noqa: E402
import generator as G  # noqa: E402
import graph as GR  # noqa: E402
import models as M  # noqa: E402
import train as T  # noqa: E402


class ModelTests(unittest.TestCase):
    def test_controls_have_identical_parameter_count(self):
        counts = {m: M.n_params(M.ActivitySAGE(28, 32, edge_mode=m)) for m in M.EDGE_MODES}
        self.assertEqual(len(set(counts.values())), 1)

    def test_no_edge_mode_ignores_edges(self):
        torch.manual_seed(0)
        m = M.ActivitySAGE(28, 16, edge_mode="none").eval()
        x = torch.randn(5, 28)
        e1 = torch.tensor([[0, 1], [1, 2]])
        e2 = torch.tensor([[3, 4], [4, 0]])
        self.assertTrue(torch.allclose(m(x, e1, e1), m(x, e2, e2)))

    def test_shuffle_preserves_degrees(self):
        e = torch.tensor([[0, 0, 1, 2, 3], [1, 2, 3, 3, 4]])
        s = M.shuffle_edges(e, 5)
        self.assertTrue(torch.equal(s[0], e[0]))
        self.assertEqual(sorted(s[1].tolist()), sorted(e[1].tolist()))
        self.assertTrue(torch.equal(s, M.shuffle_edges(e, 5)))

    def test_forward_on_generated_graph(self):
        p = G.make_variants("F10_hub_fan", 0, master_seed=G.SMOKE_SEED)[0]
        d = GR.build_data(p)
        out = M.ActivitySAGE(d.x.shape[1], 16)(d.x, d.edge_index, d.edge_index_comp)
        self.assertEqual(tuple(out.shape), (p.n,))


class MetricTests(unittest.TestCase):
    def test_metrics_hand_values(self):
        y = np.array([0.0, 0.0, 10.0, 20.0])
        p = np.array([-2.0, 0.0, 12.0, 14.0])
        g = np.array(["a", "a", "b", "b"])
        m = E.metrics(p, y, g)
        self.assertAlmostEqual(m["MAE"], 2.5)
        self.assertAlmostEqual(m["MAE_zero"], 1.0)
        self.assertAlmostEqual(m["MAE_pos"], 4.0)
        self.assertAlmostEqual(m["aggregate_error"], (2 + 4) / 2)
        self.assertAlmostEqual(m["neg_frac"], 0.25)

    def test_bootstrap_point_values(self):
        a = np.array([1.0, 1.0, 2.0, 2.0])
        b = np.array([2.0, 2.0, 4.0, 4.0])
        g = np.array(["a", "a", "b", "b"])
        r = E.bootstrap(a, b, g, n=200)
        self.assertAlmostEqual(r["r"], 0.5)
        self.assertAlmostEqual(r["d"], 1.5)
        self.assertAlmostEqual(r["r_ci"][0], 0.5)

    def test_undefined_relative_reported_absolute(self):
        z = np.zeros(4)
        r = E.bootstrap(z, z, np.array(["a", "a", "b", "b"]), n=20)
        self.assertIsNone(r["r"])
        self.assertEqual(r["d"], 0.0)


class GateTests(unittest.TestCase):
    def test_review_file_absent(self):
        self.assertFalse(os.path.exists(os.path.join(HERE, "REVIEW_APPROVED")))

    def test_full_training_refused_without_review(self):
        with self.assertRaises(SystemExit) as cm:
            T.main(["--full"])
        self.assertIn("REFUSED", str(cm.exception))

    def test_full_evaluation_refused_without_review(self):
        with self.assertRaises(SystemExit) as cm:
            E.main(["--full"])
        self.assertIn("REFUSED", str(cm.exception))

    def test_protocol_hash_matches(self):
        self.assertTrue(T.protocol_ok())


if __name__ == "__main__":
    unittest.main()
