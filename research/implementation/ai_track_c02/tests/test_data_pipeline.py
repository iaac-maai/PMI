"""Generator determinism, split disjointness, leakage guards and independence from pmi_core."""
import ast
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)

import generator as G  # noqa: E402
import graph as GR  # noqa: E402
import simulator as S  # noqa: E402


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _imports(path):
    tree = ast.parse(_read(path))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
    return names


class GeneratorTests(unittest.TestCase):
    def test_determinism_by_seed(self):
        a = G.make_variants("F5_layered_sparse", 3, master_seed=1889)
        b = G.make_variants("F5_layered_sparse", 3, master_seed=1889)
        self.assertEqual([vars(p) for p in a], [vars(p) for p in b])
        c = G.make_variants("F5_layered_sparse", 3, master_seed=G.SMOKE_SEED)
        self.assertNotEqual(a[0].durations, c[0].durations)

    def test_all_families_valid(self):
        for fam in G.FAMILIES:
            for p in G.make_variants(fam, 0, master_seed=G.SMOKE_SEED):
                self.assertTrue(p.meta["hypothetical_fixture"])
                self.assertFalse(p.meta["real_project_eligible"])
                self.assertEqual(p.meta["label_origin"], "simulator")
                self.assertTrue(20 <= p.n <= 160, (fam, p.n))
                for row in p.demands:
                    self.assertTrue(all(d <= c for d, c in zip(row, p.capacities)))
                S.rpw_priority(p.durations, p.edges)  # acyclic

    def test_variants_share_structure(self):
        base, tight, unc = G.make_variants("F1_frame_low", 1, master_seed=G.SMOKE_SEED)
        self.assertEqual(base.edges, tight.edges)
        self.assertEqual(base.durations, unc.durations)
        self.assertEqual({base.group_id, tight.group_id, unc.group_id}, {base.group_id})


class SplitTests(unittest.TestCase):
    def test_family_disjoint_and_complete(self):
        seen = [f for fams in G.SPLITS.values() for f in fams]
        self.assertEqual(len(seen), len(set(seen)))
        self.assertEqual(set(seen), set(G.FAMILIES))

    def test_held_out_topology(self):
        fit_topos = {G.FAMILIES[f]["topology"] for s in ("train", "val") for f in G.SPLITS[s]}
        for f in G.SPLITS["test_B"]:
            self.assertNotIn(G.FAMILIES[f]["topology"], fit_topos)

    def test_groups_do_not_straddle_splits(self):
        where = {}
        for split in G.SPLITS:
            for p in G.generate_split(split, n_base=2, master_seed=G.SMOKE_SEED):
                where.setdefault(p.group_id, set()).add(split)
        self.assertTrue(all(len(v) == 1 for v in where.values()))


class LeakageTests(unittest.TestCase):
    def test_feature_names_clean(self):
        self.assertTrue(GR.assert_no_leakage())
        with self.assertRaises(ValueError):
            GR.assert_no_leakage(("log_duration", "resource_wait_wm"))
        with self.assertRaises(ValueError):
            GR.assert_no_leakage(("cpm_start_norm",))

    def test_features_independent_of_labels(self):
        p = G.make_variants("F2_frame_high", 0, master_seed=G.SMOKE_SEED)[0]
        lab = S.simulate_project(p)
        fake = {k: [v * 7 + 3 for v in lab[k]] for k in ("resource_wait_wm", "displacement_wm")}
        d1, d2 = GR.build_data(p, lab), GR.build_data(p, fake)
        self.assertTrue(bool((d1.x == d2.x).all()))
        self.assertTrue(bool((d1.edge_index_comp == d2.edge_index_comp).all()))
        self.assertFalse(bool((d1.y == d2.y).all()))
        self.assertEqual(d1.x.shape[1], len(GR.FEATURE_NAMES))

    def test_graph_module_does_not_import_simulator(self):
        self.assertNotIn("simulator", _imports(os.path.join(HERE, "graph.py")))

    def test_competition_edges_are_incomparable_and_symmetric(self):
        p = G.make_variants("F5_layered_sparse", 0, master_seed=G.SMOKE_SEED)[0]
        _x, comp, _prec = GR.features(p)
        reach = GR.cpm(p.durations, p.edges)["reach"]
        pairs = set(zip(comp[0].tolist(), comp[1].tolist()))
        for i, j in pairs:
            self.assertIn((j, i), pairs)
            self.assertFalse(reach[i, j] or reach[j, i])
            self.assertTrue(any(p.demands[i][r] and p.demands[j][r] for r in range(4)))


class IndependenceTests(unittest.TestCase):
    def test_no_pmi_core_in_generator_or_simulator(self):
        for name in ("generator.py", "simulator.py", "graph.py"):
            path = os.path.join(HERE, name)
            self.assertFalse(any(m.split(".")[0] == "pmi_core" for m in _imports(path)), name)
            self.assertNotIn("pmi_core", _read(path), name)


if __name__ == "__main__":
    unittest.main()
