"""C01 P1 (secondary target y2) and P2 (stage separation, bindings, negative controls, C7).

All runs are tiny smoke-seed runs in a temporary directory. No official data, no held-out families.
"""
import ast
import inspect
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))

import numpy as np  # noqa: E402

import baselines as B  # noqa: E402
import c01_fixture as FX  # noqa: E402
import generator as G  # noqa: E402
import leakage as L  # noqa: E402
import pipeline as PL  # noqa: E402
import provenance as P  # noqa: E402
import simulator as S  # noqa: E402
import supervisor as SV  # noqa: E402
import train as T  # noqa: E402


def _evaluate(rd):
    return PL.run_stage_unsupervised(rd, "evaluate")


def _rewrite_json(path, fn):
    doc = P.read_json(path)
    fn(doc)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh)


class Y2Tests(unittest.TestCase):
    """P1 / ER01."""

    def test_arm_coverage(self):
        plan = T.final_fit_plan(T.FULL)
        self.assertEqual({a for t, a, _s in plan if t == "y2"}, {"A0z", "A3", "A4", "A5", "A6", "A7"})
        self.assertEqual({a for t, a, _s in plan if t == "y"}, set(T.TABULAR + T.NEURAL))

    def test_seed_coverage_full_plan(self):
        plan = T.final_fit_plan(T.FULL)
        for t, arms in (("y", ("A3",) + T.NEURAL), ("y2", ("A3", "A4", "A5", "A6", "A7"))):
            for a in arms:
                self.assertEqual(sorted(s for tt, aa, s in plan if (tt, aa) == (t, a)), [0, 1, 2], (t, a))
        self.assertEqual(len(plan), 22 + 16)

    def test_configuration_reuse_and_no_y2_tuning(self):
        rd = FX.frozen_run()
        sel = P.read_json(os.path.join(rd, "selection.json"))
        ff = P.read_json(os.path.join(rd, "final_fit.json"))
        self.assertEqual(sel["target"], "y")
        self.assertNotIn("y2", json.dumps(sel["tuning"]))
        y2 = [f for f in ff["fits"] if f["target"] == "y2"]
        self.assertEqual({(f["arm"], f["seed"]) for f in y2},
                         {(a, s) for t, a, s in T.final_fit_plan(FX.tiny_cfg()) if t == "y2"})
        for f in ff["fits"]:
            self.assertEqual(f["hp"], sel["selected"][f["arm"]])

    def test_target_separation(self):
        p = G.make_variants("F2_frame_high", 0, master_seed=G.SMOKE_SEED)[1]
        lab = S.simulate_project(p)
        d = FX.T.GR.build_data(p, lab)
        y, y2 = d.y.numpy(), d.y2.numpy()
        self.assertTrue(np.array_equal(y, np.asarray(lab["resource_wait_wm"], np.float32)))
        self.assertTrue(np.array_equal(y2, np.asarray(lab["displacement_wm"], np.float32)))
        self.assertTrue(np.array_equal(y2 - y, np.asarray(lab["propagated_wm"], np.float32)))
        self.assertFalse(np.array_equal(y, y2))  # propagated delay is non-zero somewhere here
        self.assertTrue(any(h > 0 for h in lab["hold_extension_cal"]))
        self.assertEqual(set(T.TARGETS), {"y", "y2"})
        for diag in T.DIAGNOSTICS:
            self.assertNotIn(diag, T.TARGETS)
            self.assertFalse(hasattr(d, diag) and getattr(d, diag) is not None)
        self.assertTrue(np.array_equal(B.stack([d], "y2")[1], y2.astype(float)))


class StageSeparationTests(unittest.TestCase):
    """P2: ordering, frozen artefacts, evaluator never fits, negative controls."""

    def test_evaluator_never_fits(self):
        rd = FX.copy_run("nofit")

        def boom(*_a, **_k):
            raise AssertionError("fit called during held-out evaluation")
        from sklearn.ensemble import HistGradientBoostingRegressor
        from sklearn.linear_model import Ridge
        with mock.patch.object(T, "fit_nn", boom), mock.patch.object(T, "fit_tabular", boom), \
                mock.patch.object(B.Scaler, "fit", boom), mock.patch.object(B.LoadHeuristic, "fit", boom), \
                mock.patch.object(B.MeanBaseline, "fit", boom), mock.patch.object(Ridge, "fit", boom), \
                mock.patch.object(HistGradientBoostingRegressor, "fit", boom), \
                mock.patch("torch.optim.Adam", boom):
            _evaluate(rd)
        rep = P.read_json(os.path.join(rd, PL.RESULTS))
        self.assertEqual(set(rep["targets"]), {"y", "y2"})
        self.assertTrue(os.path.exists(os.path.join(rd, PL.TEST_OPENED)))

    def test_heldout_never_generated_before_freeze(self):
        for fn in (T.stage_select, T.stage_final_fit, PL.stage_freeze):
            src = inspect.getsource(fn)
            self.assertNotIn('["heldout"]', src)
            self.assertNotIn("evaluate_heldout", src)
            self.assertNotIn("test_A", src)
        man = P.read_json(os.path.join(FX.frozen_run(), PL.MANIFEST))
        self.assertFalse(man["heldout_labels_generated"])
        self.assertFalse(os.path.exists(os.path.join(FX.frozen_run(), PL.TEST_OPENED)))

    def test_stage_order_enforced(self):
        rd = PL.init_run("smoke", "order", FX.TMP, FX.tiny_cfg())
        with self.assertRaises(PL.RunRefused):
            PL.run_stage_unsupervised(rd, "final_fit")

    def test_second_evaluation_refused(self):
        rd = FX.copy_run("twice")
        _evaluate(rd)
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)

    def test_neg_modified_code(self):
        tmp = tempfile.mkdtemp()
        for f in os.listdir(HERE):
            if f.endswith((".py", ".md", ".sha256")):
                shutil.copy(os.path.join(HERE, f), tmp)
        b = P.make_binding(FX.tiny_cfg(), "smoke", "x", 0.0, tmp)
        self.assertEqual(P.verify_binding(b, tmp), [])
        with open(os.path.join(tmp, "evaluate.py"), "a", encoding="utf-8") as fh:
            fh.write("\n# modified\n")
        self.assertIn("implementation_fp differs from live files", P.verify_binding(b, tmp))
        rd = FX.copy_run("modcode")
        _rewrite_json(os.path.join(rd, PL.BINDING), lambda d: d.update(implementation_fp="0" * 64))
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)

    def test_neg_modified_errata_or_protocol(self):
        b = P.make_binding(FX.tiny_cfg(), "smoke", "x", 0.0)
        self.assertEqual(P.verify_binding(dict(b, errata_fp="1" * 64)), ["errata_fp differs from live ERRATA_C01.md"])
        self.assertIn("protocol_fp differs from live files", P.verify_binding(dict(b, protocol_fp="2" * 64)))

    def test_neg_missing_artifact(self):
        rd = FX.copy_run("missing")
        os.remove(os.path.join(rd, "nn", "y_A5_seed1.pt"))
        self.assertIn("artifact missing: nn/y_A5_seed1.pt",
                      PL.manifest_problems(rd, PL.load_binding(rd)))
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)
        self.assertFalse(os.path.exists(os.path.join(rd, PL.TEST_OPENED)))

    def test_neg_mismatched_scaler(self):
        rd = FX.copy_run("scaler")
        z = np.load(os.path.join(rd, "scaler.npz"))
        np.savez(os.path.join(rd, "scaler.npz"), mu=z["mu"] + 1.0, sd=z["sd"])
        self.assertIn("artifact altered: scaler.npz", PL.manifest_problems(rd, PL.load_binding(rd)))
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)
        self.assertFalse(os.path.exists(os.path.join(rd, PL.TEST_OPENED)))

    def test_neg_incomplete_model_selection(self):
        sel = P.read_json(os.path.join(FX.frozen_run(), "selection.json"))
        self.assertEqual(T.selection_problems(sel), [])
        broken = json.loads(json.dumps(sel))
        del broken["selected"]["A6"]
        broken["tuning"]["A2"] = broken["tuning"]["A2"][:2]
        self.assertEqual(T.selection_problems(broken),
                         ["selection incomplete for A2", "selection incomplete for A6"])
        rd = FX.copy_run("incsel")
        _rewrite_json(os.path.join(rd, "selection.json"), lambda d: d["selected"].pop("A6"))
        probs = PL.manifest_problems(rd, PL.load_binding(rd))
        self.assertIn("selection incomplete for A6", probs)
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)

    def test_neg_contradictory_configuration(self):
        rd = FX.copy_run("contra")
        _rewrite_json(os.path.join(rd, "final_fit.json"),
                      lambda d: d["fits"][-1].update(hp=[999, 0.5]))
        probs = PL.manifest_problems(rd, PL.load_binding(rd))
        self.assertTrue(any("differs from y-selection" in p for p in probs))

    def test_neg_evaluation_after_incomplete_run(self):
        rd = FX.copy_run("incomplete")
        SV.mark_incomplete(rd, "test: simulated over-budget stage", "final_fit")
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)
        self.assertFalse(os.path.exists(os.path.join(rd, PL.TEST_OPENED)))
        self.assertFalse(PL.publication_status(rd)["publishable"])

    def test_neg_tampered_ledger(self):
        rd = FX.copy_run("ledger")
        path = os.path.join(rd, SV.LEDGER)
        lines = open(path, encoding="utf-8").read().splitlines()
        lines[0] = lines[0].replace('"budget_s":600', '"budget_s":6000')
        open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        with self.assertRaises(PL.RunRefused):
            _evaluate(rd)

    def test_neg_missing_attestation_c7_unverified(self):
        rd = FX.copy_run("c7")
        _evaluate(rd)
        rep = P.read_json(os.path.join(rd, PL.RESULTS))
        self.assertEqual(rep["criteria"]["C7"], "UNVERIFIED")
        self.assertFalse(rep["criteria"]["positive"])
        self.assertEqual([c["item"] for c in rep["C7_detail"]["checklist"]], list(range(1, 13)))
        self.assertTrue(all(c["automated"] == "PASS" for c in rep["C7_detail"]["checklist"]))
        self.assertFalse(PL.publication_status(rd)["publishable"])  # unsupervised smoke: no RUN_COMPLETE


class AttestationTests(unittest.TestCase):
    def setUp(self):
        self.live = {"implementation_fp": P.implementation_fp(), "protocol_fp": P.protocol_fp(),
                     "errata_fp": P.errata_fp()}

    def _doc(self, **kw):
        d = dict(kind=L.C7_KIND, items_attested=list(range(1, 13)), reviewer="R",
                 reviewer_role="independent_methodological_reviewer", **self.live)
        d.update(kw)
        return d

    def test_bound_attestation_verifies(self):
        self.assertEqual(L.verify_attestation_obj(self._doc(), self.live)[0], "VERIFIED")

    def test_unbound_or_partial_attestation_invalid(self):
        self.assertEqual(L.verify_attestation_obj(self._doc(implementation_fp="0" * 64), self.live)[0], "INVALID")
        self.assertEqual(L.verify_attestation_obj(self._doc(items_attested=[1, 2]), self.live)[0], "INVALID")
        self.assertEqual(L.verify_attestation_obj(self._doc(reviewer_role="implementer"), self.live)[0], "INVALID")

    def test_absent_attestation_is_unverified(self):
        st = L.c7_status(os.path.join(tempfile.mkdtemp(), L.C7_ATTESTATION_NAME), L.run_checks(None, None))
        self.assertEqual(st["status"], "UNVERIFIED")

    def test_code_never_writes_approval_or_attestation_files(self):
        for f in os.listdir(HERE):
            if not f.endswith(".py"):
                continue
            src = open(os.path.join(HERE, f), encoding="utf-8").read()
            self.assertNotIn("REVIEW_APPROVED", src, f)
            for node in ast.walk(ast.parse(src)):
                if isinstance(node, ast.Call):
                    seg = ast.get_source_segment(src, node) or ""
                    name = seg.split("(")[0]
                    if name.endswith(("open", "write_json_new", "dump", "savez", "save", "write")):
                        for tok in ("ATTEST", "AUTHORIZ", "APPROVAL"):
                            self.assertNotIn(tok, seg.upper().split("(", 1)[1] if "(" in seg else "", (f, seg))
        self.assertFalse(os.path.exists(T.APPROVALS))


class GateTests(unittest.TestCase):
    def test_official_refused_without_external_approvals(self):
        with self.assertRaises(SystemExit) as cm:
            PL.init_run("official", "nope", tempfile.mkdtemp())
        self.assertIn("REFUSED", str(cm.exception))

    def test_official_restart_refused_by_register(self):
        root = tempfile.mkdtemp()
        with open(os.path.join(root, PL.OFFICIAL_REGISTER), "w", encoding="utf-8") as fh:
            fh.write('{"run_id":"earlier"}\n')
        with mock.patch.object(T, "require_review", return_value=True):
            with self.assertRaises(PL.RunRefused):
                PL.init_run("official", "again", root)
        self.assertFalse(os.path.exists(os.path.join(root, "runs", "again")))

    def test_smoke_cannot_touch_official_seed_or_heldout(self):
        cfg = FX.tiny_cfg()
        with self.assertRaises(ValueError):
            T.check_config(dict(cfg, seed=G.MASTER_SEED), "smoke")
        with self.assertRaises(ValueError):
            T.check_config(dict(cfg, heldout={"x": ["F10_hub_fan"]}), "smoke")
        with self.assertRaises(ValueError):
            T.check_config(cfg, "official")
        T.check_config(T.FULL, "official")

    def test_fresh_run_dir_never_reused(self):
        root = tempfile.mkdtemp()
        PL.init_run("smoke", "same", root, FX.tiny_cfg())
        with self.assertRaises(PL.RunRefused):
            PL.init_run("smoke", "same", root, FX.tiny_cfg())

    def test_unsupervised_stage_refused_in_official_binding(self):
        rd = FX.copy_run("offbind")
        _rewrite_json(os.path.join(rd, PL.BINDING), lambda d: d.update(mode="official"))
        with self.assertRaises(PL.RunRefused):
            PL.run_stage_unsupervised(rd, "evaluate")


if __name__ == "__main__":
    unittest.main()
