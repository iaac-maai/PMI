"""Run authority for Phase A C02. Scientific routines share a process-local stage context."""
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import json
import os
import re
import sys
import time

import provenance as P

REGISTER = "official_runs.jsonl"
_active = ContextVar("active_phase_a_stage", default=None)


class Refused(RuntimeError):
    """The requested operation has no valid stage authority."""


def must(condition, reason):
    if not condition:
        raise Refused(reason)


def path_for(root, run_id):
    must(isinstance(run_id, str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", run_id),
         "Invalid run identity")
    return Path(root).resolve() / "runs" / run_id


def check_registration(run_dir, binding):
    import train as T

    expected = path_for(T.OUT, binding["run_id"])
    must(Path(run_dir).absolute() == expected and expected.resolve() == expected,
         "Official run must use its canonical run path")
    path = Path(T.OUT) / REGISTER
    must(path.is_file() and not path.is_symlink(), "Official run registration missing")
    record = P.read_json(path)
    must(record == registration(binding, T.require_review(binding["run_id"])),
         "Official run registration stale, altered, or contradictory")
    return P.sha256_raw(path)


def registration(binding, approval_hashes):
    return {"kind": "PMI-AI-PhaseA-C02-single-run", "run_id": binding["run_id"],
            "binding_sha256": P.sha256_obj(binding), "authorization_files": approval_hashes}


def receive(run_dir, binding, stage, ledger, registration_sha):
    """Read the one-use launch frame from the inherited pipe and prove kernel job membership."""
    import psutil
    from supervisor import supervised_job

    entry = ledger.entries()[-1]
    must(entry.get("event") == "stage_start" and entry.get("stage") == stage
         and entry.get("supervised") is True and entry.get("child_pid") == os.getpid()
         and entry.get("registration_sha256") == registration_sha, "Official stage lacks a live launch record")
    must(not sys.stdin.isatty(), "Official stage requires its inherited launch pipe")
    try:
        frame = json.loads(sys.stdin.readline(4096))
    except (ValueError, OSError) as exc:
        raise Refused("Official launch receipt unreadable") from exc
    must(isinstance(frame, dict) and frame == {
        "stage": stage, "head": entry["hash"], "run_id": binding["run_id"],
        "binding_sha256": P.sha256_obj(binding), "registration_sha256": registration_sha,
        "token": frame.get("token"),
    }, "Launch receipt does not bind this run and stage")
    must(isinstance(frame["token"], str) and P.sha256_obj(frame["token"]) == entry.get("launch_token_sha256"),
         "Launch receipt token mismatch")
    parent = psutil.Process()
    must(parent.ppid() == entry.get("supervisor_pid"), "Launcher is not the bound parent")
    try:
        must(psutil.Process(parent.ppid()).create_time() == entry.get("supervisor_started"),
             "Bound supervisor is no longer live")
    except psutil.Error as exc:
        raise Refused("Bound supervisor unavailable") from exc
    must(supervised_job(entry.get("job_name"), entry.get("child_mem_limit")),
         "No matching live Windows Job Object with the registered limits")
    must(time.monotonic() < entry.get("deadline_monotonic", 0), "Official stage exceeded its deadline")
    return entry["hash"]


@contextmanager
def stage_context(run_dir, stage):
    import pipeline as PL
    import supervisor as SV

    must(_active.get() is None, "A stage context is already open")
    try:
        binding = PL.preconditions(run_dir, stage)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Refused("Malformed or unreadable stage inputs") from exc
    ledger = SV.Ledger(run_dir)
    st = ledger.state()
    must(st["open"] == stage, "Stage lacks a matching open ledger transition")
    must(not (Path(run_dir) / PL.EVIDENCE[stage]).exists(), "Stage receipt already exists")
    if binding["mode"] == "official":
        head = receive(run_dir, binding, stage, ledger, check_registration(run_dir, binding))
    else:
        head = st["head"]
    token = _active.set((Path(run_dir).resolve(), binding, stage, head, False))
    try:
        yield binding, head
    finally:
        _active.reset(token)


def require_stage(run_dir, stage, *, cfg=None, binding=None):
    state = _active.get()
    must(state is not None and state[0] == Path(run_dir).resolve() and state[2] == stage,
         f"Stage {stage} requires the admitted execution context")
    if cfg is not None:
        must(P.sha256_obj(cfg) == state[1]["config_fp"], "Stage configuration differs from admitted run")
    if binding is not None:
        must(P.sha256_obj(binding) == P.sha256_obj(state[1]), "Stage binding differs from admitted run")
    return state


@contextmanager
def heldout_context(run_dir, attestation_path=None):
    import pipeline as PL
    from supervisor import Ledger

    state = require_stage(run_dir, "evaluate")
    run = Path(run_dir)
    binding = state[1]
    must(not state[4], "Held-out access is already active")
    try:
        man, c7, manifest_sha = PL.evaluation_evidence(run, binding, attestation_path)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        raise Refused("Malformed or unreadable held-out evaluation evidence") from exc
    must(Ledger(run).state()["head"] == state[3], "Evaluation ledger moved during admission")
    if binding["mode"] == "official":
        must(time.monotonic() < Ledger(run).entries()[0]["monotonic"] + binding["config"]["budget_s"],
             "Official evaluation admission exceeded wall-clock budget")
    try:
        P.write_json_new(run / PL.TEST_OPENED, {
            "t": time.time(), "run_id": binding["run_id"], "implementation_fp": binding["implementation_fp"],
            "protocol_fp": binding["protocol_fp"], "start_head": state[3], "manifest_sha256": manifest_sha,
        })
    except FileExistsError as exc:
        raise Refused("Held-out partitions were already opened") from exc
    token = _active.set((*state[:4], True))
    try:
        yield man, c7, manifest_sha
    finally:
        _active.reset(token)


def require_heldout(run_dir, cfg=None):
    state = require_stage(run_dir, "evaluate", cfg=cfg)
    must(state[4], "Held-out access requires the consumed evaluation permit")


def require_official_fit(cfg):
    state = _active.get()
    must(state is not None and state[1]["mode"] == "official" and state[2] in ("select", "final_fit")
         and P.sha256_obj(cfg) == state[1]["config_fp"], "Official fitting requires the admitted training stage")


def require_official_data(family, seed):
    """Constrain deterministic official-seed project generation to the admitted partition."""
    state = _active.get()
    must(state is not None and state[1]["mode"] == "official", "Official data requires an admitted official stage")
    cfg, stage, opened = state[1]["config"], state[2], state[4]
    families = cfg["families"].values() if stage in ("select", "final_fit") else cfg["heldout"].values()
    must(seed == cfg["seed"] and (stage in ("select", "final_fit") or (stage == "evaluate" and opened))
         and any(family in group for group in families), "Official family is outside the authorized partition")

