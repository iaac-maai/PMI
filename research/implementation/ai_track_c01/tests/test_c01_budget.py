"""C01 P4: enforceable budget with tiny synthetic child processes and reduced limits (never the experiment)."""
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))

import supervisor as SV  # noqa: E402

MB = 1024 ** 2
PY = sys.executable


def _run_dir(budget_s, extra_mem=400 * MB):
    d = tempfile.mkdtemp(prefix="pmi_ai_c01_budget_")
    SV.Ledger(d).init(budget_s, SV._self_private() + extra_mem, "test", time.time())
    return d


@unittest.skipUnless(SV.job_objects_available(), "Windows Job Objects required")
class SupervisorTests(unittest.TestCase):
    def test_ok_child_recorded(self):
        d = _run_dir(20)
        end = SV.supervise([PY, "-c", "print('ok')"], d, "tiny")
        self.assertEqual(end["status"], "ok")
        self.assertTrue(end["supervised"])
        self.assertGreater(end["peak_job_commit_bytes"], 0)
        self.assertFalse(os.path.exists(os.path.join(d, SV.INCOMPLETE)))

    def test_wall_clock_2s_terminates_and_fails_closed(self):
        d = _run_dir(2)
        t = time.time()
        end = SV.supervise([PY, "-c", "import time; time.sleep(30)"], d, "slow")
        self.assertLess(time.time() - t, 10)
        self.assertEqual(end["status"], "timeout")
        self.assertTrue(os.path.exists(os.path.join(d, SV.INCOMPLETE)))
        with self.assertRaises(SV.BudgetError):
            SV.supervise([PY, "-c", "print(1)"], d, "after")

    def test_memory_50mb_enforced(self):
        d = _run_dir(30, extra_mem=50 * MB)
        code = "b = bytearray(300 * 1024 * 1024); import time; time.sleep(5)"
        end = SV.supervise([PY, "-c", code], d, "hog")
        self.assertEqual(end["status"], "memory_exceeded")
        self.assertTrue(os.path.exists(os.path.join(d, SV.INCOMPLETE)))
        self.assertIn("memory_exceeded", open(os.path.join(d, SV.INCOMPLETE), encoding="utf-8").read())

    def test_grandchild_killed_with_tree(self):
        import psutil
        d = _run_dir(2)
        pidfile = os.path.join(d, "grandchild.pid")
        code = ("import subprocess, sys, time\n"
                f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
                f"open(r'{pidfile}', 'w').write(str(p.pid))\n"
                "time.sleep(60)\n")
        end = SV.supervise([PY, "-c", code], d, "tree")
        self.assertEqual(end["status"], "timeout")
        gpid = int(open(pidfile).read())
        for _ in range(50):
            if not psutil.pid_exists(gpid) or psutil.Process(gpid).status() == psutil.STATUS_ZOMBIE:
                break
            time.sleep(0.1)
        self.assertFalse(psutil.pid_exists(gpid))

    def test_restart_cannot_reset_clock(self):
        d = _run_dir(1.5)
        self.assertEqual(SV.supervise([PY, "-c", "print(1)"], d, "first")["status"], "ok")
        time.sleep(1.6)
        with self.assertRaises(SV.BudgetError):  # a new supervisor call on the same ledger
            SV.supervise([PY, "-c", "print(1)"], d, "second")
        with self.assertRaises(SV.BudgetError):  # the ledger cannot be re-initialised
            SV.Ledger(d).init(100, 10 ** 9, "x", time.time())
        self.assertTrue(os.path.exists(os.path.join(d, SV.INCOMPLETE)))


class LedgerTests(unittest.TestCase):
    def test_open_stage_after_crash_marks_incomplete(self):
        d = _run_dir(60)
        SV.Ledger(d).append("stage_start", stage="select")
        with self.assertRaises(SV.BudgetError):
            SV.assert_runnable(d)
        self.assertTrue(os.path.exists(os.path.join(d, SV.INCOMPLETE)))
        with self.assertRaises(SV.BudgetError):
            SV.assert_runnable(d)

    def test_chain_tamper_detected(self):
        d = _run_dir(60)
        SV.Ledger(d).append("stage_start", stage="select")
        SV.Ledger(d).append("stage_end", stage="select", status="ok")
        path = os.path.join(d, SV.LEDGER)
        lines = open(path, encoding="utf-8").read().splitlines()
        open(path, "w", encoding="utf-8").write("\n".join(lines[:1] + lines[2:]) + "\n")
        with self.assertRaises(SV.BudgetError):
            SV.Ledger(d).entries()

    def test_deleted_ledger_refused(self):
        d = _run_dir(60)
        os.remove(os.path.join(d, SV.LEDGER))
        with self.assertRaises(SV.BudgetError):
            SV.assert_runnable(d)

    def test_failed_stage_blocks_everything(self):
        d = _run_dir(60)
        SV.Ledger(d).append("stage_start", stage="select")
        SV.Ledger(d).append("stage_end", stage="select", status="timeout")
        with self.assertRaises(SV.BudgetError):
            SV.assert_runnable(d)


if __name__ == "__main__":
    unittest.main()
