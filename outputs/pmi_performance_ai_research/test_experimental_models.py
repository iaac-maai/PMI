import unittest

import torch

from experimental_models import (
    EarlyStopping, GraphRegressor, TemporalRegressor, assert_disjoint_families, batch_graphs, batch_sizes,
    linear_trend, mlp, persistence, ridge_baseline, seed_experiment, temporal_prefix,
)


class Models(unittest.TestCase):
    def setUp(self):
        seed_experiment(14)

    def test_tabular_variants_have_same_shape(self):
        for variant in ("original", "batch_norm", "layer_norm", "dropout", "weight_decay"):
            self.assertEqual(mlp(variant)(torch.ones(8, 9)).shape, (8, 1))
        self.assertEqual(batch_sizes(32), [8, 16, 32])
        monitor = EarlyStopping(patience=2)
        self.assertEqual([monitor.observe_validation(x) for x in (2, 1, 1, 1.01)], [False, False, False, True])

    def test_typed_graph_batch_matches_individual_processing(self):
        edge = torch.tensor([[0, 1, 2], [1, 2, 0]])
        types = torch.tensor([0, 1, 2])
        graphs = [(torch.rand(3, 5), edge, types), (torch.rand(3, 5), edge, types)]
        net = GraphRegressor(5).eval()
        batch = batch_graphs(graphs)
        with torch.no_grad():
            expected = torch.cat([net(batch_graphs([graph])) for graph in graphs])
            actual = net(batch)
            self.assertTrue(torch.allclose(actual, expected, atol=1e-6))
            self.assertFalse(torch.allclose(actual, net(batch, use_edges=False)))
            if torch.cuda.is_available():
                cuda = net.to("cuda")(batch.to("cuda")).cpu()
                self.assertTrue(torch.allclose(actual, cuda, atol=2e-6))

    def test_temporal_padding_and_missing_values_are_masked(self):
        values = torch.rand(2, 5, 3)
        observed = torch.ones_like(values, dtype=torch.bool)
        observed[1, 0, 0] = False
        lengths = torch.tensor([5, 2], dtype=torch.long)
        changed = values.clone()
        changed[1, 2:] = 999
        changed[1, 0, 0] = float("nan")
        for cell, norm in (("lstm", False), ("gru", False), ("lstm", True)):
            net = TemporalRegressor(3, cell=cell, layer_norm=norm).eval()
            with torch.no_grad():
                self.assertTrue(torch.allclose(net(values, lengths, observed), net(changed, lengths, observed)))

    def test_group_cutoff_and_simple_baselines(self):
        assert_disjoint_families(["A", "A"], ["B"], ["C"])
        with self.assertRaises(ValueError):
            assert_disjoint_families(["A"], ["A"])
        self.assertEqual(persistence([2, None, 3, None]), 3)
        self.assertAlmostEqual(linear_trend([0, 1, 2], [1, None, 5], 3), 7)
        with self.assertRaises(ValueError):
            linear_trend([0, 3], [1, 2], 3)

    def test_asof_prefix_excludes_late_features_and_ridge_uses_training_stats(self):
        self.assertEqual(temporal_prefix([1, 2, 4], [1, 5, 4], ["available", "late", "future"], 3), [(1, "available")])
        fit = ridge_baseline([[0], [1], [2]], [1, 3, 5])
        self.assertAlmostEqual(fit([[1]])[0], 3)
        self.assertGreater(fit([[2]])[0], fit([[0]])[0])


if __name__ == "__main__":
    unittest.main()
