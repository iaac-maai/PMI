"""AI track Phase A, corrective candidate C01: enforceable compute budget (finding P4).

Budget (ERRATA_C01 ER-C01-08): one wall clock of ``budget_s`` seconds measured from the run's
creation (first ledger entry) and covering ALL stages and the gaps between them, and a memory
ceiling of ``mem_bytes`` over the process tree (supervisor + stage child + any grandchildren).

Mechanism (Windows only; anything else fails closed):
- each stage runs as a child created SUSPENDED, assigned to a Windows Job Object (ctypes,
  kernel32) with JOB_OBJECT_LIMIT_JOB_MEMORY = mem_bytes - supervisor private bytes and
  KILL_ON_JOB_CLOSE, then resumed (ntdll.NtResumeProcess); grandchildren inherit the job;
- the job's memory-limit notification (I/O completion port) and a psutil tree-RSS sample are
  polled; on a memory event, on the wall-clock deadline or on any non-zero exit the whole job
  is terminated, the stage is recorded as failed and RUN_INCOMPLETE.json is written;
- the hash-chained ledger ``budget_ledger.jsonl`` is append-only: the deadline is computed from
  its first entry, so restarting the supervisor cannot reset the clock; an incomplete run can
  never resume.

The job limit counts committed (private) memory; the psutil RSS sample is secondary and can
miss short spikes. CPU only: children get CUDA_VISIBLE_DEVICES="".
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import provenance as P  # noqa: E402

LEDGER = "budget_ledger.jsonl"
INCOMPLETE = "RUN_INCOMPLETE.json"
GENESIS = "0" * 64


class BudgetError(RuntimeError):
    """Raised whenever a run may not (continue to) execute."""


# ----------------------------------------------------------------------------- ledger
class Ledger:
    def __init__(self, run_dir: str):
        self.path = os.path.join(run_dir, LEDGER)

    def entries(self) -> list:
        if not os.path.exists(self.path):
            raise BudgetError("budget ledger missing")
        out, prev = [], GENESIS
        with open(self.path, encoding="utf-8") as fh:
            for n, line in enumerate(fh):
                e = json.loads(line)
                h = e.pop("hash", None)
                if e.get("prev") != prev or e.get("seq") != n or h != P.sha256_obj(e):
                    raise BudgetError(f"budget ledger chain broken at entry {n}")
                e["hash"] = h
                out.append(e)
                prev = h
        if not out or out[0].get("event") != "run_init":
            raise BudgetError("budget ledger has no run_init entry")
        return out

    def append(self, event: str, **fields) -> dict:
        es = self.entries() if os.path.exists(self.path) else []
        e = {"seq": len(es), "prev": es[-1]["hash"] if es else GENESIS, "event": event,
             "t": time.time(), **fields}
        e["hash"] = P.sha256_obj(e)
        with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(P.compact(e) + "\n")
        return e

    def init(self, budget_s: float, mem_bytes: int, binding_sha: str, t0: float) -> dict:
        if os.path.exists(self.path):
            raise BudgetError("ledger already exists; a run directory is never reused")
        es = {"seq": 0, "prev": GENESIS, "event": "run_init", "t": t0, "budget_s": budget_s,
              "mem_bytes": mem_bytes, "binding_sha256": binding_sha}
        es["hash"] = P.sha256_obj(es)
        with open(self.path, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(P.compact(es) + "\n")
        return es

    def state(self) -> dict:
        es = self.entries()
        st = {"t0": es[0]["t"], "budget_s": es[0]["budget_s"], "mem_bytes": es[0]["mem_bytes"],
              "binding_sha256": es[0]["binding_sha256"], "done": [], "failed": [], "open": None,
              "head": es[-1]["hash"], "supervised": {}, "evidence": {}}
        for e in es[1:]:
            if e["event"] == "stage_start":
                if st["open"]:
                    st["failed"].append(st["open"])
                st["open"] = e["stage"]
            elif e["event"] == "stage_end":
                if e["stage"] != st["open"]:
                    raise BudgetError("stage_end without matching stage_start")
                st["open"] = None
                (st["done"] if e["status"] == "ok" else st["failed"]).append(e["stage"])
                st["supervised"][e["stage"]] = bool(e.get("supervised"))
                st["evidence"][e["stage"]] = e.get("evidence_sha256")
            elif e["event"] == "incomplete":
                st["failed"].append(e.get("stage") or "run")
        st["elapsed_s"] = time.time() - st["t0"]
        return st


def mark_incomplete(run_dir: str, reason: str, stage: str | None = None) -> None:
    """Persistent, cumulative failure marker; never removed by code."""
    path = os.path.join(run_dir, INCOMPLETE)
    prior = P.read_json(path)["reasons"] if os.path.exists(path) else []
    prior.append({"t": time.time(), "stage": stage, "reason": reason})
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"status": "incomplete", "publication": "blocked", "heldout_evaluation": "blocked",
                   "reasons": prior}, fh, indent=1)
    try:
        Ledger(run_dir).append("incomplete", stage=stage, reason=reason)
    except BudgetError:
        pass


def assert_runnable(run_dir: str, current: str | None = None) -> dict:
    """Fail closed unless the ledger is intact, nothing failed, nothing is open and time remains.
    ``current`` names the stage checking from inside its own (already opened) child process."""
    if os.path.exists(os.path.join(run_dir, INCOMPLETE)):
        raise BudgetError("run is marked incomplete; it can never resume")
    st = Ledger(run_dir).state()
    if st["failed"]:
        raise BudgetError(f"failed stages in ledger: {st['failed']}")
    if st["open"] and st["open"] != current:
        mark_incomplete(run_dir, f"stage {st['open']} started but never ended (crash or kill)", st["open"])
        raise BudgetError(f"stage {st['open']} has no end record; run marked incomplete")
    if st["elapsed_s"] >= st["budget_s"]:
        mark_incomplete(run_dir, f"wall-clock budget exhausted ({st['elapsed_s']:.1f} s)")
        raise BudgetError("wall-clock budget exhausted")
    return st


# ----------------------------------------------------------------------------- Windows job
def job_objects_available() -> bool:
    return os.name == "nt"


class _Job:
    """Minimal Windows Job Object wrapper (ctypes). Raises OSError on any API failure."""

    LIMIT_JOB_MEMORY = 0x200
    LIMIT_KILL_ON_JOB_CLOSE = 0x2000
    EXTENDED_INFO = 9
    ASSOC_PORT = 7
    MSG_JOB_MEMORY_LIMIT = 10
    MSG_PROCESS_MEMORY_LIMIT = 9

    def __init__(self, limit_bytes: int):
        import ctypes
        from ctypes import wintypes as wt
        self.ct, self.wt = ctypes, wt
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k = k
        k.CreateJobObjectW.restype = wt.HANDLE
        k.CreateIoCompletionPort.restype = wt.HANDLE
        k.CreateIoCompletionPort.argtypes = [wt.HANDLE, wt.HANDLE, ctypes.c_size_t, wt.DWORD]
        k.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k.QueryInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD,
                                                ctypes.c_void_p]
        k.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
        k.TerminateJobObject.argtypes = [wt.HANDLE, ctypes.c_uint]
        k.CloseHandle.argtypes = [wt.HANDLE]
        k.GetQueuedCompletionStatus.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD),
                                                ctypes.POINTER(ctypes.c_size_t),
                                                ctypes.POINTER(ctypes.c_void_p), wt.DWORD]

        class IO(ctypes.Structure):
            _fields_ = [(n, ctypes.c_ulonglong) for n in (
                "r_ops", "w_ops", "o_ops", "r_bytes", "w_bytes", "o_bytes")]

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD),
                        ("SchedulingClass", wt.DWORD)]

        class Ext(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("Io", IO), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        class Port(ctypes.Structure):
            _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", wt.HANDLE)]

        self.Ext = Ext
        self.h = k.CreateJobObjectW(None, None)
        if not self.h:
            raise OSError(ctypes.get_last_error(), "CreateJobObjectW failed")
        self.port = k.CreateIoCompletionPort(wt.HANDLE(-1), None, 0, 1)
        if not self.port:
            raise OSError(ctypes.get_last_error(), "CreateIoCompletionPort failed")
        assoc = Port(ctypes.c_void_p(1), self.port)
        if not k.SetInformationJobObject(self.h, self.ASSOC_PORT, ctypes.byref(assoc), ctypes.sizeof(assoc)):
            raise OSError(ctypes.get_last_error(), "associate completion port failed")
        info = Ext()
        info.Basic.LimitFlags = self.LIMIT_JOB_MEMORY | self.LIMIT_KILL_ON_JOB_CLOSE
        info.JobMemoryLimit = int(limit_bytes)
        if not k.SetInformationJobObject(self.h, self.EXTENDED_INFO, ctypes.byref(info), ctypes.sizeof(info)):
            raise OSError(ctypes.get_last_error(), "SetInformationJobObject failed")

    def assign_and_resume(self, proc: subprocess.Popen) -> None:
        handle = self.wt.HANDLE(int(proc._handle))
        if not self.k.AssignProcessToJobObject(self.h, handle):
            raise OSError(self.ct.get_last_error(), "AssignProcessToJobObject failed")
        nt = self.ct.WinDLL("ntdll")
        nt.NtResumeProcess.argtypes = [self.wt.HANDLE]
        if nt.NtResumeProcess(handle) != 0:
            raise OSError(0, "NtResumeProcess failed")

    def memory_event(self) -> bool:
        ct, wt = self.ct, self.wt
        msg, key, ov = wt.DWORD(), ct.c_size_t(), ct.c_void_p()
        hit = False
        while self.k.GetQueuedCompletionStatus(self.port, ct.byref(msg), ct.byref(key), ct.byref(ov), 0):
            if msg.value in (self.MSG_JOB_MEMORY_LIMIT, self.MSG_PROCESS_MEMORY_LIMIT):
                hit = True
        return hit

    def peak(self) -> int:
        info = self.Ext()
        self.k.QueryInformationJobObject(self.h, self.EXTENDED_INFO, self.ct.byref(info),
                                         self.ct.sizeof(info), None)
        return int(info.PeakJobMemoryUsed)

    def terminate(self) -> None:
        self.k.TerminateJobObject(self.h, 1)

    def close(self) -> None:
        self.k.CloseHandle(self.port)
        self.k.CloseHandle(self.h)


def _tree_rss(pid: int) -> int:
    import psutil
    try:
        root = psutil.Process(pid)
        procs = [root] + root.children(recursive=True)
    except psutil.Error:
        return 0
    total = 0
    for p in procs:
        try:
            total += p.memory_info().rss
        except psutil.Error:
            pass
    return total


def _self_private() -> int:
    import psutil
    mi = psutil.Process().memory_info()
    return int(getattr(mi, "private", 0) or mi.rss)


def supervise(cmd: list, run_dir: str, stage: str, poll_s: float = 0.05, evidence: str | None = None) -> dict:
    """Run one stage child under the run's remaining wall clock and memory ceiling."""
    if not job_objects_available():
        mark_incomplete(run_dir, "process-tree memory enforcement unavailable on this platform", stage)
        raise BudgetError("Windows Job Objects unavailable; budget cannot be enforced")
    st = assert_runnable(run_dir)
    led = Ledger(run_dir)
    sup_mem = _self_private()
    child_limit = st["mem_bytes"] - sup_mem
    deadline = st["t0"] + st["budget_s"]
    if child_limit <= 0:
        mark_incomplete(run_dir, "supervisor alone exceeds memory budget", stage)
        raise BudgetError("supervisor alone exceeds memory budget")
    led.append("stage_start", stage=stage, child_mem_limit=child_limit, supervisor_private=sup_mem,
               remaining_s=deadline - time.time(), cmd=[os.path.basename(c) for c in cmd])
    env = dict(os.environ, PYTHONHASHSEED="0", CUDA_VISIBLE_DEVICES="", PMI_AI_C01_DEADLINE=str(deadline))
    log = open(os.path.join(run_dir, f"stage_{stage}.log"), "ab")
    t_start, status, job, proc, peak_rss = time.time(), "ok", None, None, 0
    try:
        job = _Job(child_limit)
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env,
                                creationflags=0x00000004 | 0x00000200)  # SUSPENDED | NEW_PROCESS_GROUP
        try:
            job.assign_and_resume(proc)
        except OSError:
            proc.kill()
            raise
        while proc.poll() is None:
            peak_rss = max(peak_rss, _tree_rss(proc.pid))
            if job.memory_event() or sup_mem + peak_rss > st["mem_bytes"]:
                status = "memory_exceeded"
            elif time.time() >= deadline:
                status = "timeout"
            if status != "ok":
                job.terminate()
                proc.wait(30)
                break
            time.sleep(poll_s)
        if status == "ok" and job.memory_event():
            status = "memory_exceeded"
        if status == "ok" and proc.returncode != 0:
            status = f"exit_{proc.returncode}"
        if status == "ok" and time.time() > deadline:
            status = "timeout"
    except OSError as exc:
        status = f"enforcement_error: {exc}"
    finally:
        peak_job = job.peak() if job else None
        if job:
            job.terminate()
            job.close()
        log.close()
    ev_sha = None
    if evidence and os.path.exists(evidence) and status == "ok":
        ev_sha = P.sha256_raw(evidence)
    end = led.append("stage_end", stage=stage, status=status, supervised=True,
                     exit_code=None if proc is None else proc.returncode, wall_s=time.time() - t_start,
                     peak_job_commit_bytes=peak_job, peak_tree_rss_sampled=peak_rss,
                     evidence_sha256=ev_sha)
    if status != "ok":
        mark_incomplete(run_dir, f"stage {stage}: {status}", stage)
    return end


