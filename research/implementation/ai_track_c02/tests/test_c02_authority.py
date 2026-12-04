"""C02 authority controls. All fitting and held-out labels are substituted or unreachable."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from io import StringIO
from pathlib import Path
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import evaluate as E
import generator as G
import leakage as L
import pipeline as PL
import provenance as P
import stage_authority as A
import supervisor as SV
import train as T


def frozen_fixture(run, binding, *, receipt):
    """Build stage metadata and inert checkpoint bytes without generation or fitting."""
    cfg = binding["config"]
    led = SV.Ledger(run)
    artifacts = {}
    selected, tuning, scores = {}, {}, {}
    for arm in T.TABULAR + T.NEURAL:
        grid = T.GRID["neural"] if arm in T.NEURAL else T.GRID.get(arm, [None])
        selected[arm] = list(grid[0]) if isinstance(grid[0], tuple) else grid[0]
        tuning[arm] = [[str(hp), float(i + 1)] for i, hp in enumerate(grid)]
        scores[arm] = 1.0
    sel = dict(selected=selected, tuning=tuning, grid_val_mae=scores, selection_partition="val", target="y",
               protocol=P.PROTOCOL_ID, scope=binding["scope"], n_train_nodes=100, n_val_nodes=80,
               train_families=cfg["families"]["train"], val_families=cfg["families"]["val"],
               train_data_fp="1" * 64, val_data_fp="2" * 64, n_in=8, PYTHONHASHSEED="0")
    fit = dict(selection_sha256=None, scaler_sha256=None, scaler_reproduced_from_train_nodes=True,
               early_stopping_partition="val", train_data_fp=sel["train_data_fp"], val_data_fp=sel["val_data_fp"],
               n_in=8, strongest_non_graph="A0z", val_mae_y={a:1.0 for a in T.TABULAR + T.NEURAL}, fits=[])
    for stage in PL.STAGES[:3]:
        start = receipt(stage, None)
        if stage == "select":
            P.write_json_new(run / "selection.json", sel)
            (run / "scaler.npz").write_bytes(b"TEST_ONLY scaler")
            changed = {"selection.json":P.sha256_raw(run / "selection.json"), "scaler.npz":P.sha256_raw(run / "scaler.npz")}
        elif stage == "final_fit":
            fit.update(selection_sha256=artifacts["selection.json"], scaler_sha256=artifacts["scaler.npz"])
            changed = {}
            for target, arm, seed in T.final_fit_plan(cfg):
                name = T.artifact_name(target, arm, seed)
                path = run / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(("TEST_ONLY " + name).encode())
                changed[name] = P.sha256_raw(path)
                fit["fits"].append(dict(target=target, arm=arm, seed=seed, hp=selected[arm], artifact=name,
                                        sha256=changed[name], val_mae=1.0))
            P.write_json_new(run / "final_fit.json", fit)
            changed["final_fit.json"] = P.sha256_raw(run / "final_fit.json")
        else:
            man = dict(kind="PMI-AI-PhaseA-C02-frozen-manifest", scope=binding["scope"],
                       binding={k: binding[k] for k in ("protocol_fp", "errata_fp", "implementation_fp",
                           "environment_fp", "config_fp", "generator_fp", "seeds", "run_id", "mode")},
                       fits=fit["fits"], selected_hyperparameters=selected, strongest_non_graph="A0z",
                       n_in=8, strongest_chosen_on="val", artifacts=dict(artifacts), heldout_labels_generated=False,
                       selection={"selection_partition":"val", "target":"y"},
                       final_fit={k: fit[k] for k in ("early_stopping_partition", "scaler_reproduced_from_train_nodes",
                                                    "train_data_fp", "val_data_fp")},
                       budget={"ledger_head_before_freeze":start["hash"], "budget_s":cfg["budget_s"],
                               "stages_done":["select","final_fit"],"elapsed_s_at_freeze":led.state()["elapsed_s"]})
            P.write_json_new(run / PL.MANIFEST, man)
            changed = {**artifacts, PL.MANIFEST:P.sha256_raw(run / PL.MANIFEST)}
        artifacts.update(changed)
        evidence = run / PL.EVIDENCE[stage]
        P.write_json_new(evidence, dict(stage=stage, artifacts=changed, run_id=binding["run_id"],
                                        protocol_fp=binding["protocol_fp"], implementation_fp=binding["implementation_fp"],
                                        start_head=start["hash"]))
        receipt(stage, evidence)


class OfficialAuthorityTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory(prefix="c02-review-control-"))
        self.out = Path(temp) / "outputs"
        self.path = self.out / "runs" / "test-only"
        self.permits = {"test-only papers": "3" * 64}
        self.enterContext(mock.patch.object(T, "OUT", str(self.out)))
        self.enterContext(mock.patch.object(T, "require_review", return_value=self.permits))

    def make_binding(self, register=True):
        self.path.mkdir(parents=True)
        binding = P.make_binding(T.FULL, "official", self.path.name, time.time())
        P.write_json_new(self.path / PL.BINDING, binding)
        SV.Ledger(self.path).init(T.FULL["budget_s"], T.FULL["mem_bytes"], P.sha256_raw(self.path / PL.BINDING),
                                  binding["created_epoch"])
        if register:
            P.write_json_new(self.out / PL.OFFICIAL_REGISTER, A.registration(binding, self.permits))
        return binding

    def receipt(self, stage, evidence, *, start_override=None, end_override=None):
        led = SV.Ledger(self.path)
        reg = P.sha256_raw(self.out / PL.OFFICIAL_REGISTER)
        fields = dict(stage=stage, supervised=True, registration_sha256=reg)
        if evidence is None:
            rows = dict(fields, supervisor_private=64, child_mem_limit=T.FULL["mem_bytes"] - 64,
                        deadline_monotonic=led.state()["deadline_monotonic"], child_pid=os.getpid())
            return led.append("stage_start", **dict(rows, **(start_override or {})))
        rows = dict(fields, status="ok", evidence_sha256=P.sha256_raw(evidence),
                    peak_job_commit_bytes=200, peak_tree_rss_sampled=24, wall_s=.1, exit_code=0)
        return led.append("stage_end", **dict(rows, **(end_override or {})))

    def assert_no_evaluation(self, action):
        with mock.patch.object(E, "evaluate_heldout") as downstream, mock.patch.object(T, "build") as build:
            with self.assertRaises((A.Refused, SystemExit)):
                action()
            downstream.assert_not_called()
            build.assert_not_called()
        self.assertFalse((self.path / PL.TEST_OPENED).exists())
        self.assertFalse((self.path / PL.RESULTS).exists())

    def test_direct_command_preserved_c01_failure_is_refused(self):
        self.make_binding(register=False)
        with mock.patch.object(T, "stage_select") as fit, mock.patch.object(G, "make_variants") as generate:
            with self.assertRaisesRegex(A.Refused, "registration missing"):
                PL.main(["stage", "--stage", "select", "--run-dir", str(self.path)])
            fit.assert_not_called()
            generate.assert_not_called()
        self.assertEqual({p.name for p in self.path.iterdir()}, {PL.BINDING, SV.LEDGER})

    def test_registered_run_still_needs_open_stage_and_live_owner(self):
        self.make_binding()
        with mock.patch.object(T, "stage_select") as fit:
            with self.assertRaisesRegex(A.Refused, "open ledger transition"):
                PL._execute(self.path, "select")
            with self.assertRaisesRegex(A.Refused, "live registering process"):
                PL.run_supervised(self.path)
            with self.assertRaisesRegex(A.Refused, "live run owner"):
                SV.supervise([sys.executable, "-c", "raise AssertionError"], self.path, "select")
            fit.assert_not_called()

    def test_direct_stage_and_data_callables_refuse(self):
        binding = self.make_binding()
        with mock.patch.object(T, "_trainval") as data:
            for fn in (T.stage_select, T.stage_final_fit):
                with self.assertRaisesRegex(A.Refused, "admitted execution context"):
                    fn(self.path, T.FULL)
            data.assert_not_called()
        for call in (lambda: PL.stage_freeze(self.path, binding), lambda: PL.stage_evaluate(self.path, binding),
                     lambda: E.evaluate_heldout(self.path, {}, T.FULL, "VERIFIED"),
                     lambda: T.fit_nn("A5", 32, .001, 0, [], [], T.FULL),
                     lambda: G.generate_split("test_A"),
                     lambda: G.make_variants(G.SPLITS["train"][0], 0)):
            with self.assertRaises(A.Refused):
                call()
        self.assertFalse((self.path / PL.TEST_OPENED).exists())

    def test_stale_registration_refuses_before_launch(self):
        self.make_binding()
        register = self.out / PL.OFFICIAL_REGISTER
        reg = P.read_json(register)
        register.write_text(json.dumps(dict(reg, run_id="different")), encoding="utf-8")
        with self.assertRaisesRegex(A.Refused, "registration stale"):
            PL._execute(self.path, "select")

    def test_official_out_of_order_refuses(self):
        self.make_binding()
        with mock.patch.object(T, "stage_final_fit") as fit:
            with self.assertRaisesRegex(A.Refused, "stage order"):
                PL._execute(self.path, "final_fit")
            fit.assert_not_called()

    def test_ledger_flag_alone_is_not_supervision(self):
        self.make_binding()
        self.receipt("select", None)
        with mock.patch.object(T, "stage_select") as fit, mock.patch.object(sys, "stdin", StringIO("{}\n")):
            with self.assertRaisesRegex(A.Refused, "launch receipt|Launch receipt"):
                PL._execute(self.path, "select")
            fit.assert_not_called()

    def test_single_registration_claim_is_atomic(self):
        ids = ["test-race-one", "test-race-two"]

        def register(run_id):
            try:
                return PL.init_run("official", run_id)
            except A.Refused:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(register, ids))
        self.assertEqual(sum(result is not None for result in outcomes), 1)
        self.assertEqual(len(list((self.out / "runs").iterdir())), 1)
        record = P.read_json(self.out / PL.OFFICIAL_REGISTER)
        self.assertEqual(record["run_id"], Path(next(r for r in outcomes if r)).name)

    def test_invalid_c7_refuses_before_heldout_marker_and_generation(self):
        binding = self.make_binding()
        frozen_fixture(self.path, binding, receipt=self.receipt)
        self.receipt("evaluate", None)
        with mock.patch.object(A, "receive", side_effect=lambda *a: SV.Ledger(self.path).state()["head"]), \
             mock.patch.object(L, "c7_status", return_value={"status":"INVALID"}):
            self.assert_no_evaluation(lambda: PL._execute(self.path, "evaluate"))

    def test_checkpoint_tamper_refuses_before_evaluation(self):
        binding = self.make_binding()
        frozen_fixture(self.path, binding, receipt=self.receipt)
        self.receipt("evaluate", None)
        checkpoint = T.artifact_name(*T.final_fit_plan(T.FULL)[0])
        (self.path / checkpoint).write_bytes(b"tampered")
        self.assert_no_evaluation(lambda: PL._execute(self.path, "evaluate"))

    def test_malformed_registration_refuses(self):
        self.make_binding()
        (self.out / PL.OFFICIAL_REGISTER).write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(A.Refused, "Malformed"):
            PL._execute(self.path, "select")
        self.assertFalse((self.path / PL.EVIDENCE["select"]).exists())

    def test_marker_replay_refuses_without_receipt(self):
        binding = self.make_binding()
        frozen_fixture(self.path, binding, receipt=self.receipt)
        self.receipt("evaluate", None)
        marker = self.path / PL.TEST_OPENED
        marker.write_bytes(b"TEST_ONLY prior marker")
        with (
            mock.patch.object(A, "receive", side_effect=lambda *a: SV.Ledger(self.path).state()["head"]),
            mock.patch.object(E, "evaluate_heldout") as downstream,
        ):
            with self.assertRaisesRegex(A.Refused, "already evaluated"):
                PL._execute(self.path, "evaluate")
            downstream.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"TEST_ONLY prior marker")
        self.assertFalse((self.path / PL.RESULTS).exists())

    def test_finalization_requires_live_supervisor(self):
        self.make_binding()
        with self.assertRaisesRegex(A.Refused, "live registering supervisor"):
            PL.finalize(self.path)
        self.assertFalse((self.path / PL.RUN_COMPLETE).exists())

    def test_incomplete_arm_inventory_refuses(self):
        binding = self.make_binding()
        frozen_fixture(self.path, binding, receipt=self.receipt)
        path = self.path / PL.MANIFEST
        man = P.read_json(path)
        man["fits"].pop()
        path.write_text(json.dumps(man), encoding="utf-8")
        self.assertTrue(any("fit inventory" in p for p in PL.manifest_problems(self.path, binding)))

    def test_incomplete_budget_evidence_refuses(self):
        binding = self.make_binding()

        def receipt(stage, evidence):
            return self.receipt(stage, evidence, end_override={"peak_job_commit_bytes":None}
                                if stage == "freeze" and evidence is not None else None)

        frozen_fixture(self.path, binding, receipt=receipt)
        self.receipt("evaluate", None)
        self.assert_no_evaluation(lambda: PL._execute(self.path, "evaluate"))

    def test_valid_evidence_consumed_once_with_generation_stubbed(self):
        binding = self.make_binding()
        frozen_fixture(self.path, binding, receipt=self.receipt)
        self.receipt("evaluate", None)
        with mock.patch.object(A, "receive", side_effect=lambda *a: SV.Ledger(self.path).state()["head"]), \
             mock.patch.object(L, "c7_status", return_value={"status":"VERIFIED"}), \
             mock.patch.object(E, "evaluate_heldout", return_value={"test_only":True}) as evaluate:
            self.assertEqual(set(PL._execute(self.path, "evaluate")), {PL.RESULTS})
            self.assertEqual(evaluate.call_count, 1)
            with self.assertRaisesRegex(A.Refused, "receipt already exists|already evaluated"):
                PL._execute(self.path, "evaluate")
            self.assertEqual(evaluate.call_count, 1)
        marker = P.read_json(self.path / PL.TEST_OPENED)
        self.assertEqual(marker["manifest_sha256"], P.sha256_raw(self.path / PL.MANIFEST))
        self.assertEqual(marker["run_id"], binding["run_id"])

    def test_module_entry_rejects_missing_authorization_without_artifacts(self):
        self.make_binding()
        result = subprocess.run(
            [sys.executable, "-B", str(HERE / "pipeline.py"), "stage", "--stage", "select", "--run-dir", str(self.path)],
            capture_output=True, text=True, timeout=30)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Official run must use its canonical run path", result.stderr)
        self.assertEqual({p.name for p in self.path.iterdir()}, {PL.BINDING, SV.LEDGER})


@unittest.skipUnless(SV.job_objects_available(), "Windows Job Objects required")
class LiveJobTests(unittest.TestCase):
    def test_named_job_check_uses_real_child_membership_limits_and_pipe(self):
        name = "PMI-C02-test-" + secrets.token_hex(16)
        limit = 256 * 1024**2
        job = SV._Job(limit, name)
        self.addCleanup(job.close)
        self.assertFalse(SV.supervised_job(name, limit))  # parent is outside the job
        code = ("import sys; sys.path.insert(0, sys.argv[1]); "
                "import supervisor as S; "
                "n = sys.stdin.readline().strip(); "
                "assert S.supervised_job(n, int(sys.argv[2])); "
                "assert not S.supervised_job(n, int(sys.argv[2]) + 1)")
        proc = subprocess.Popen([sys._base_executable, "-B", "-c", code, str(HERE), str(limit)],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                creationflags=0x00000004 | 0x00000200)
        try:
            def send(child):
                child.stdin.write((name + "\n").encode())
                child.stdin.flush()

            job.assign_and_resume(proc, send)
            _out, err = proc.communicate(timeout=15)
            self.assertEqual(proc.returncode, 0, err)
        finally:
            if proc.poll() is None:
                job.terminate()
                proc.wait(10)
