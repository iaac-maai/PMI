"""C01 P7 equivalence with the original candidate, P5 documented limits, P6 run dirs, supervised chain."""
import hashlib
import importlib.util
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG = os.path.join(os.path.dirname(HERE), "ai_track")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))

import numpy as np  # noqa: E402

import c01_fixture as FX  # noqa: E402
import generator as G  # noqa: E402
import graph as GR  # noqa: E402
import pipeline as PL  # noqa: E402
import provenance as P  # noqa: E402
import simulator as S  # noqa: E402
import supervisor as SV  # noqa: E402

ORIGINAL_INVENTORY_FP = "e4587fa739cba19a2a0d8239f5a5d0e2235b99fb351ef91188f9bf91fcd45684"
UNCHANGED = ("generator.py", "simulator.py", "graph.py", "models.py", "baselines.py", "PROTOCOL.md",
             "PROTOCOL.sha256", "PROTOCOL_ERRATA.md", "tests/test_data_pipeline.py",
             "tests/test_models_and_gates.py", "tests/test_simulator.py")


def _load_original(name):
    spec = importlib.util.spec_from_file_location(f"orig_ai_track_{name}", os.path.join(ORIG, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # dataclasses resolve the module by name
    spec.loader.exec_module(mod)
    return mod


@unittest.skipUnless(os.path.isdir(ORIG), "original candidate folder not present")
class EquivalenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.og, cls.os_, cls.ogr = (_load_original(n) for n in ("generator", "simulator", "graph"))

    def test_original_folder_unchanged(self):
        self.assertEqual(P.implementation_fp(ORIG), ORIGINAL_INVENTORY_FP)
        self.assertEqual(P.protocol_fp(ORIG), P.ORIGINAL_PROTOCOL_FP)
        self.assertFalse(os.path.exists(os.path.join(ORIG, "REVIEW_APPROVED")))

    def test_unchanged_files_byte_identical(self):
        for rel in UNCHANGED:
            with open(os.path.join(ORIG, rel), "rb") as a, open(os.path.join(HERE, rel), "rb") as b:
                self.assertEqual(hashlib.sha256(a.read()).digest(), hashlib.sha256(b.read()).digest(), rel)

    def test_generator_simulator_graph_outputs_equal(self):
        for fam in G.FAMILIES:
            for idx, seed in ((0, G.SMOKE_SEED), (1, G.SMOKE_SEED), (2, 4242)):
                new, old = G.make_variants(fam, idx, seed), self.og.make_variants(fam, idx, seed)
                self.assertEqual([vars(p) for p in new], [vars(p) for p in old], (fam, idx))
                for pn, po in zip(new, old):
                    sn, so = S.simulate_project(pn), self.os_.simulate_project(po)
                    self.assertEqual(json.dumps(sn, sort_keys=True), json.dumps(so, sort_keys=True))
                    for an, ao in zip(GR.features(pn), self.ogr.features(po)):
                        self.assertEqual(an.dtype, ao.dtype)
                        self.assertTrue(np.array_equal(an, ao))
        self.assertEqual(GR.FEATURE_NAMES, self.ogr.FEATURE_NAMES)
        self.assertEqual(G.SPLITS, self.og.SPLITS)


class DocumentedLimitTests(unittest.TestCase):
    """P5: documented, not changed. No activity-index or dispatch features are added."""

    def test_symmetric_activities_identical_features_different_labels(self):
        p = G.Project("sym", "sym", "doc", "doc", "doc", "base", [120, 120],
                      [[1, 0, 0, 0], [1, 0, 0, 0]], [1, 1, 1, 1], [])
        X, comp, _prec = GR.features(p)
        lab = S.simulate_project(p)
        self.assertTrue(np.array_equal(X[0], X[1]))
        self.assertEqual(sorted(map(tuple, comp.T.tolist())), [(0, 1), (1, 0)])
        self.assertEqual(lab["resource_wait_wm"], [0, 120])  # index tie-break decides

    def test_no_index_or_dispatch_features_added(self):
        self.assertEqual(len(GR.FEATURE_NAMES), 28)
        for n in GR.FEATURE_NAMES:
            self.assertFalse({"index", "dispatch", "order", "id"} & set(n.split("_")), n)


class RunDirectoryTests(unittest.TestCase):
    def test_default_output_root_is_c01(self):
        self.assertTrue(FX.T.OUT.replace("\\", "/").endswith("outputs/ai_track_c01"))


@unittest.skipUnless(SV.job_objects_available(), "Windows Job Objects required")
class SupervisedChainTests(unittest.TestCase):
    def test_tiny_supervised_chain_completes_and_is_bound(self):
        """Four supervised child stages on the tiny smoke-seed config (no official data)."""
        rd = PL.init_run("smoke", "supervised", FX.TMP, FX.tiny_cfg())
        ends = PL.run_supervised(rd)
        self.assertEqual([(e["stage"], e["status"]) for e in ends],
                         [(s, "ok") for s in PL.STAGES], open(os.path.join(rd, "stage_select.log"), "rb").read()[-2000:])
        st = SV.Ledger(rd).state()
        self.assertEqual(st["done"], list(PL.STAGES))
        self.assertTrue(all(st["supervised"].values()))
        self.assertTrue(os.path.exists(os.path.join(rd, PL.RUN_COMPLETE)))
        self.assertEqual(PL.publication_status(rd)["reasons"], ["smoke run: never a protocol result (ER03)"])
        rep = P.read_json(os.path.join(rd, PL.RESULTS))
        self.assertEqual(rep["binding"]["implementation_fp"], P.implementation_fp())
        self.assertEqual(rep["criteria"]["C7"], "UNVERIFIED")


if __name__ == "__main__":
    unittest.main()
