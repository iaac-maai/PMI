"""AI track Phase A, corrective candidate C02: staged, bound and budgeted run orchestration (P2, P4, P6).

Stages, strictly in order, each in its own supervised child process:
  select     (1) training + (2) validation / model selection        -> selection.json, scaler.npz
  final_fit  (3) final fitting under the preregistered policy        -> final_fit.json, tabular/*, nn/*
  freeze     (4) frozen fitted artefacts (hashes + bindings)          -> FROZEN_MANIFEST.json
  evaluate   (5) held-out evaluation (TEST_OPENED, single use)        -> results.json
A run directory outputs/ai_track_c02/runs/<run_id>/ is created exclusively (never reused) and bound
to protocol, ERRATA_C01, implementation, environment, config, generator/splits and seeds.
Official mode needs the external review attestation and coordinator authorization (train.require_review),
Windows Job Object enforcement, and an empty official-run register (one official run per candidate).

Usage (nothing here was executed in official mode):
  python -B pipeline.py run --mode smoke  [--run-id ID]
  python -B pipeline.py run --mode official --run-id ID
  python -B pipeline.py status --run-dir DIR
"""
from __future__ import annotations

import argparse
from contextvars import ContextVar
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
import threading
import json
import os
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
if __name__ == '__main__':
    sys.modules['pipeline'] = sys.modules[__name__]

import provenance as P  # noqa: E402
import supervisor as SV  # noqa: E402
import stage_authority as A  # noqa: E402

STAGES = ("select", "final_fit", "freeze", "evaluate")
EVIDENCE = {"select": "stage_select.json", "final_fit": "stage_final_fit.json",
            "freeze": "stage_freeze.json", "evaluate": "stage_evaluate.json"}
BINDING = "RUN_BINDING.json"
MANIFEST = "FROZEN_MANIFEST.json"
TEST_OPENED = "TEST_OPENED"
RESULTS = "results.json"
RUN_COMPLETE = "RUN_COMPLETE.json"
OFFICIAL_REGISTER = A.REGISTER
RunRefused = A.Refused
_official_sessions = {}
_session_lock = threading.Lock()
_launch_owner = ContextVar('phase_a_official_launcher', default=None)
_final_owner = ContextVar('phase_a_official_finalizer', default=None)


def _out():
    import train as T
    return T.OUT


def init_run(mode: str, run_id: str | None = None, out_root: str | None = None, cfg: dict | None = None) -> str:
    """Create a fresh bound run directory. Refuses an existing directory."""
    import train as T
    out_root = out_root or _out()
    if mode not in ("smoke", "official"):
        raise RunRefused(f"unknown mode {mode}")
    run_id = run_id or time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    run_dir = A.path_for(out_root, run_id)
    if mode == "official":
        if cfg is not None and P.sha256_obj(cfg) != P.sha256_obj(T.FULL):
            raise RunRefused("official runs use the preregistered FULL configuration only")
        cfg = T.FULL
        officer = T.require_review(run_id)
        A.must(Path(out_root).resolve() == Path(T.OUT).resolve(), "Official registration requires the canonical root")
        A.must(SV.job_objects_available(), "Budget enforcement unavailable")
    cfg = cfg or T.SMOKE
    T.check_config(cfg, mode)
    t0 = time.time()
    binding = P.make_binding(cfg, mode, run_id, t0)
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    A.must(run_dir.resolve() == run_dir and not run_dir.exists(), "Run directory exists or is redirected")
    if mode == "official":
        register = Path(out_root) / OFFICIAL_REGISTER
        try:
            P.write_json_new(register, A.registration(binding, officer))
        except FileExistsError as exc:
            raise RunRefused("An official run already occupied the single-run register") from exc
    run_dir.mkdir()
    P.write_json_new(run_dir / BINDING, binding)
    init = SV.Ledger(run_dir).init(cfg["budget_s"], cfg["mem_bytes"], P.sha256_raw(run_dir / BINDING), t0)
    if mode == "official":
        _official_sessions[run_dir] = (init["hash"], A.check_registration(run_dir, binding))
    return str(run_dir)


def load_binding(run_dir: str) -> dict:
    path = os.path.join(run_dir, BINDING)
    if not os.path.exists(path):
        raise RunRefused("run binding missing")
    return P.read_json(path)


def preconditions(run_dir: str, stage: str) -> dict:
    """Binding matches live state; ledger intact, in budget; all earlier stages ended ok with evidence."""
    if stage not in STAGES:
        raise RunRefused(f"unknown stage {stage}")
    import train as T

    binding = load_binding(run_dir)
    A.must(binding.get("mode") in ("official", "smoke"), "Missing or unknown run mode")
    T.check_config(binding["config"], binding["mode"])
    probs = P.verify_binding(binding)
    if probs:
        raise RunRefused(f"binding mismatch: {probs}")
    try:
        st = SV.assert_runnable(run_dir, current=stage)
    except SV.BudgetError as exc:
        raise RunRefused(str(exc))
    if st["binding_sha256"] != P.sha256_raw(os.path.join(run_dir, BINDING)):
        raise RunRefused("binding file altered after run creation")
    A.must(st["budget_s"] == binding["config"]["budget_s"] and st["mem_bytes"] == binding["config"]["mem_bytes"],
           "Ledger budget differs from bound experiment")
    if binding["mode"] == "official":
        A.check_registration(run_dir, binding)
        _official_history(SV.Ledger(run_dir), st, binding)
    idx = STAGES.index(stage)
    if st["done"] != list(STAGES[:idx]):
        raise RunRefused(f"stage order violated: done={st['done']}, requested={stage}")
    for prev in STAGES[:idx]:
        ev = os.path.join(run_dir, EVIDENCE[prev])
        if not os.path.exists(ev) or st["evidence"].get(prev) != P.sha256_raw(ev):
            raise RunRefused(f"evidence of stage {prev} missing or altered")
        if binding["mode"] == "official" and not st["supervised"].get(prev):
            raise RunRefused(f"official stage {prev} was not run under the supervisor")
        receipt = P.read_json(ev)
        A.must(receipt.get("stage") == prev and receipt.get("implementation_fp") == binding["implementation_fp"],
               f"Stage {prev} receipt does not bind this implementation")
        if binding["mode"] == "official":
            A.must(receipt.get("run_id") == binding["run_id"] and receipt.get("protocol_fp") == binding["protocol_fp"]
                   and receipt.get("start_head") == st["starts"][prev]["hash"], "Official stage receipt mismatched")
        for name, sha in receipt["artifacts"].items():
            if not _artifact_matches(run_dir, name, sha):
                raise RunRefused(f"artifact {name} missing or altered")
    return binding


def _artifact_matches(run_dir, name, sha):
    base = Path(run_dir).resolve()
    rel = Path(name)
    if rel.is_absolute() or ".." in rel.parts or not re.fullmatch(r"[a-zA-Z0-9_./-]+", name):
        return False
    path = base / rel
    return path.is_file() and path.resolve() == path and P.sha256_raw(path) == sha


def _official_history(ledger, st, binding):
    entries = ledger.entries()
    reg = A.check_registration(Path(ledger.path).parent, binding)
    prior = entries[0]
    for index, event in enumerate(entries[1:]):
        stage = STAGES[index // 2] if index // 2 < len(STAGES) else None
        A.must(stage is not None and event.get("stage") == stage and event.get("supervised") is True
               and event.get("registration_sha256") == reg, "Invalid official stage ledger transition")
        A.must(event.get("event") == ("stage_start" if index % 2 == 0 else "stage_end")
               and prior["monotonic"] <= event["monotonic"] < entries[0]["monotonic"] + st["budget_s"],
               "Invalid official stage timing or ordering")
        if index % 2:
            A.must(event.get("status") == "ok" and event.get("exit_code") == 0
                   and type(event.get("wall_s")) in (float, int) and 0 <= event["wall_s"] < st["budget_s"]
                   and type(event.get("peak_job_commit_bytes")) is int
                   and 0 < event["peak_job_commit_bytes"] <= prior["child_mem_limit"]
                   and type(event.get("peak_tree_rss_sampled")) is int
                   and 0 <= event["peak_tree_rss_sampled"] <= st["mem_bytes"] - prior["supervisor_private"],
                   "Missing or contradictory resource-budget evidence")
        else:
            A.must(type(event.get("child_mem_limit")) is int and type(event.get("supervisor_private")) is int
                   and event["child_mem_limit"] > 0 and event["supervisor_private"] > 0
                   and event["child_mem_limit"] + event["supervisor_private"] == st["mem_bytes"]
                   and event.get("deadline_monotonic") == entries[0]["monotonic"] + st["budget_s"],
                   "Invalid official job limits")
        prior = event


def _execute(run_dir: str, stage: str) -> dict:
    """The CLI and direct callable share the same admission boundary."""
    with A.stage_context(run_dir, stage) as (binding, head):
        cfg = binding["config"]
        if stage == "select":
            import train as T
            arts = T.stage_select(run_dir, cfg)
        elif stage == "final_fit":
            import train as T
            arts = T.stage_final_fit(run_dir, cfg)
            ff = P.read_json(os.path.join(run_dir, "final_fit.json"))
            arts.update({f["artifact"]: f["sha256"] for f in ff["fits"]})
        elif stage == "freeze":
            arts = stage_freeze(run_dir, binding)
        else:
            arts = stage_evaluate(run_dir, binding)
        P.write_json_new(os.path.join(run_dir, EVIDENCE[stage]), {
            "stage": stage, "artifacts": arts, "implementation_fp": binding["implementation_fp"],
            "run_id": binding["run_id"], "protocol_fp": binding["protocol_fp"], "start_head": head,
        })
        return arts


def manifest_problems(run_dir: str, binding: dict) -> list:
    """Everything that must hold before held-out labels may be generated."""
    import train as T
    probs = []
    path = os.path.join(run_dir, MANIFEST)
    if not os.path.exists(path):
        return ["frozen manifest missing"]
    man = P.read_json(path)
    for k in ("protocol_fp", "errata_fp", "implementation_fp", "environment_fp", "config_fp", "generator_fp",
              "run_id", "mode", "seeds"):
        if man.get("binding", {}).get(k) != binding.get(k):
            probs.append(f"manifest {k} contradicts run binding")
    for name, sha in man.get("artifacts", {}).items():
        if not _artifact_matches(run_dir, name, sha):
            reason = "artifact altered" if (Path(run_dir) / name).is_file() else "artifact missing"
            probs.append(f"{reason}: {name}")
    sel_path, ff_path = os.path.join(run_dir, "selection.json"), os.path.join(run_dir, "final_fit.json")
    if not (os.path.exists(sel_path) and os.path.exists(ff_path)):
        return probs + ["train/validation evidence missing"]
    sel, ff = P.read_json(sel_path), P.read_json(ff_path)
    probs += T.selection_problems(sel)
    planned = {(t, a, s) for t, a, s in T.final_fit_plan(binding["config"])}
    done = {(f["target"], f["arm"], f["seed"]) for f in ff["fits"]}
    if planned != done or len(ff["fits"]) != len(planned):
        probs.append(f"final fits incomplete or unexpected: missing={sorted(map(str, planned - done))}")
    expected_files = {"selection.json", "scaler.npz", "final_fit.json"} | {
        T.artifact_name(target, arm, seed) for target, arm, seed in planned}
    if set(man.get("artifacts", {})) != expected_files:
        probs.append("frozen artifact inventory incomplete or unexpected")
    for f in ff["fits"]:
        if f["artifact"] != T.artifact_name(f["target"], f["arm"], f["seed"]):
            probs.append("non-canonical checkpoint path")
        if f["hp"] != sel["selected"].get(f["arm"]):
            probs.append(f"configuration of {f['target']}/{f['arm']} differs from y-selection")
        if man.get("artifacts", {}).get(f["artifact"]) != f["sha256"]:
            probs.append(f"artifact {f['artifact']} hash contradicts final_fit evidence")
    if ff.get("selection_sha256") != P.sha256_raw(sel_path):
        probs.append("final_fit was not based on the stored selection")
    if ff.get("scaler_sha256") != man.get("artifacts", {}).get("scaler.npz"):
        probs.append("scaler used in final fitting differs from frozen scaler")
    if not ff.get("scaler_reproduced_from_train_nodes"):
        probs.append("scaler not reproduced from training nodes")
    if man.get("strongest_non_graph") != ff.get("strongest_non_graph"):
        probs.append("strongest baseline contradicts final_fit evidence")
    st = SV.Ledger(run_dir).state()
    if st["done"][:3] != ["select", "final_fit", "freeze"]:
        probs.append("completed-run evidence incomplete (select, final_fit, freeze)")
    if st["elapsed_s"] >= st["budget_s"]:
        probs.append("budget exhausted")
    if binding["mode"] == "official":
        if (man.get("kind") != "PMI-AI-PhaseA-C02-frozen-manifest"
                or man.get("scope") != "hypothetical_fixture_only"):
            probs.append("wrong frozen manifest contract or scope")
        if man.get("fits") != ff["fits"] or man.get("selected_hyperparameters") != sel["selected"]:
            probs.append("frozen fit inventory or selection contradicts training evidence")
        if man.get("n_in") != ff["n_in"] or ff["n_in"] != sel["n_in"]:
            probs.append("input width differs across evidence")
        if ([(f["target"], f["arm"], f["seed"]) for f in ff["fits"]] != T.final_fit_plan(binding["config"])
                or any(f["seed"] is not None and type(f["seed"]) is not int for f in ff["fits"])):
            probs.append("official fit order or seed types differ from plan")
        cfg = binding["config"]
        if (sel.get("train_families") != cfg["families"]["train"] or sel.get("val_families") != cfg["families"]["val"]
                or sel.get("PYTHONHASHSEED") != "0"
                or any(sel.get(k) != ff.get(k) or not re.fullmatch(r"[a-f0-9]{64}", sel.get(k, ""))
                       for k in ("train_data_fp", "val_data_fp"))):
            probs.append("selection or fitting data provenance contradicts the registered partition")
        if (set(sel["selected"]) != set(T.TABULAR + T.NEURAL) or set(sel["tuning"]) != set(sel["selected"])
                or set(sel["grid_val_mae"]) != set(sel["selected"])):
            probs.append("selection arm coverage differs from the protocol")
        else:
            for arm, scores in sel["tuning"].items():
                grid = T.GRID["neural"] if arm in T.NEURAL else T.GRID.get(arm, [None])
                if [row[0] for row in scores] != list(map(str, grid)):
                    probs.append(f"selection grid differs for {arm}")
                    continue
                chosen = min(range(len(scores)), key=lambda index: scores[index][1])
                selected = grid[chosen]
                if isinstance(selected, tuple):
                    selected = list(selected)
                if selected != sel["selected"][arm] or scores[chosen][1] != sel["grid_val_mae"][arm]:
                    probs.append(f"selected configuration contradicts validation scores for {arm}")
        if (ff.get("early_stopping_partition") != "val" or man.get("strongest_chosen_on") != "val"
                or ff.get("scaler_reproduced_from_train_nodes") is not True
                or any(type(f.get("val_mae")) not in (int, float) or not isfinite(f["val_mae"]) or f["val_mae"] < 0
                       for f in ff["fits"])):
            probs.append("invalid validation, scaling, or final-fit score evidence")
        if man.get("heldout_labels_generated") is not False:
            probs.append("manifest does not record an unopened holdout")
        # Freeze was opened after the final-fit receipt and before evaluate.
        if man.get("budget", {}).get("ledger_head_before_freeze") != st["starts"]["freeze"]["hash"]:
            probs.append("frozen manifest does not bind the freeze launch ledger head")
        if (man.get("budget", {}).get("budget_s") != st["budget_s"]
                or man.get("budget", {}).get("stages_done") != list(STAGES[:2])):
            probs.append("frozen budget evidence mismatch")
    return probs


def stage_freeze(run_dir: str, binding: dict) -> dict:
    A.require_stage(run_dir, "freeze", binding=binding)
    import train as T
    sel = P.read_json(os.path.join(run_dir, "selection.json"))
    ff = P.read_json(os.path.join(run_dir, "final_fit.json"))
    probs = T.selection_problems(sel)
    if probs:
        raise RunRefused(f"model selection incomplete: {probs}")
    arts = {n: P.sha256_raw(os.path.join(run_dir, n)) for n in ("selection.json", "scaler.npz", "final_fit.json")}
    arts.update({f["artifact"]: P.sha256_raw(os.path.join(run_dir, f["artifact"])) for f in ff["fits"]})
    st = SV.Ledger(run_dir).state()
    man = {"kind": "PMI-AI-PhaseA-C02-frozen-manifest", "scope": "hypothetical_fixture_only",
           "binding": {k: binding[k] for k in ("protocol_fp", "errata_fp", "implementation_fp", "environment_fp",
                                               "config_fp", "generator_fp", "seeds", "run_id", "mode")},
           "selected_hyperparameters": sel["selected"], "strongest_non_graph": ff["strongest_non_graph"],
           "strongest_chosen_on": "val", "n_in": ff["n_in"], "fits": ff["fits"],
           "selection": {"selection_partition": sel["selection_partition"], "target": sel["target"]},
           "final_fit": {k: ff[k] for k in ("early_stopping_partition", "scaler_reproduced_from_train_nodes",
                                            "train_data_fp", "val_data_fp")},
           "artifacts": arts, "budget": {"elapsed_s_at_freeze": st["elapsed_s"], "budget_s": st["budget_s"],
                                         "ledger_head_before_freeze": st["head"], "stages_done": st["done"]},
           "heldout_labels_generated": False}
    P.write_json_new(os.path.join(run_dir, MANIFEST), man)
    return dict(arts, **{MANIFEST: P.sha256_raw(os.path.join(run_dir, MANIFEST))})


def evaluation_evidence(run_dir, binding, attestation_path=None):
    """Read and validate frozen evidence before consuming the single-use marker."""
    import leakage as L
    import train as T

    probs = manifest_problems(run_dir, binding)
    A.must(not probs, f"held-out evaluation refused: {probs}")
    official = binding["mode"] == "official"
    if official:
        A.must(attestation_path is None, "Official evaluation uses the registered attestation")
        A.check_registration(run_dir, binding)
    marker = Path(run_dir) / TEST_OPENED
    A.must(not marker.exists(), "held-out partitions were already evaluated once")
    raw = (Path(run_dir) / MANIFEST).read_bytes()
    manifest_sha = sha256(raw).hexdigest()
    freeze_receipt = P.read_json(Path(run_dir) / EVIDENCE["freeze"])
    A.must(freeze_receipt["artifacts"][MANIFEST] == manifest_sha, "Frozen manifest changed during evaluation admission")
    man = json.loads(raw)
    checklist = L.run_checks(man, test_marker_fresh=True)
    att = attestation_path or os.path.join(T.APPROVALS, L.C7_ATTESTATION_NAME)
    c7 = L.c7_status(att, checklist)
    if official:
        A.check_registration(run_dir, binding)
    A.must(not official or c7["status"] == "VERIFIED", "Official evaluation requires valid independent C7 evidence")
    return man, c7, manifest_sha


def stage_evaluate(run_dir: str, binding: dict, attestation_path: str | None = None) -> dict:
    A.require_stage(run_dir, "evaluate", binding=binding)
    import evaluate as E

    with A.heldout_context(run_dir, attestation_path) as (man, c7, manifest_sha):
        rep = E.evaluate_heldout(run_dir, man, binding["config"], c7["status"])
    rep["C7_detail"] = c7
    rep["manifest_sha256"] = manifest_sha
    rep["binding"] = man["binding"]
    rep["publication"] = "blocked until RUN_COMPLETE and external review"
    P.write_json_new(os.path.join(run_dir, RESULTS), rep)
    return {RESULTS: P.sha256_raw(os.path.join(run_dir, RESULTS))}


def run_stage_unsupervised(run_dir: str, stage: str) -> dict:
    """In-process stage for SMOKE tests only; recorded as unsupervised (never valid for official runs)."""
    if load_binding(run_dir)["mode"] == "official":
        raise RunRefused("official stages must run under the supervisor")
    led = SV.Ledger(run_dir)
    try:
        SV.assert_runnable(run_dir)
        led.append("stage_start", stage=stage, supervised=False)
    except SV.BudgetError as exc:
        raise RunRefused(str(exc))
    try:
        arts = _execute(run_dir, stage)
    except Exception as exc:
        led.append("stage_end", stage=stage, status=f"error: {type(exc).__name__}", supervised=False)
        SV.mark_incomplete(run_dir, f"stage {stage}: {exc}", stage)
        raise
    led.append("stage_end", stage=stage, status="ok", supervised=False,
               evidence_sha256=P.sha256_raw(os.path.join(run_dir, EVIDENCE[stage])))
    return arts


def require_owner_launch(cmd, run_dir, stage, session, evidence):
    expected = _launch_owner.get()
    key = (tuple(cmd), Path(run_dir).resolve(), stage, evidence)
    A.must(expected is not None and expected[0] == key
           and (session is None or session == expected[1]), "Official supervision lacks its live run owner")
    binding = preconditions(run_dir, stage)
    head, reg = expected[1]
    A.must(binding["mode"] == "official" and SV.Ledger(run_dir).state()["head"] == head
           and A.check_registration(run_dir, binding) == reg, "Official ledger or register changed")
    return reg


def run_supervised(run_dir: str, stages=STAGES) -> list:
    path = Path(run_dir).resolve()
    binding = load_binding(run_dir)
    official = binding["mode"] == "official"
    session = None
    if official:
        A.must(tuple(stages) == STAGES, "Official supervision requires one complete stage sequence")
        with _session_lock:
            session = _official_sessions.pop(path, None)
        A.must(session is not None, "Official run must be supervised by its live registering process")
    ends = []
    for stage in stages:
        interpreter = sys._base_executable if official else sys.executable
        cmd = [interpreter, "-B", os.path.join(HERE, "pipeline.py"), "stage", "--stage", stage,
               "--run-dir", str(path)]
        evidence = os.path.join(path, EVIDENCE[stage])
        if official:
            try:
                preconditions(path, stage)
                A.must(SV.Ledger(path).state()["head"] == session[0]
                       and A.check_registration(path, binding) == session[1], "Official ledger or register changed")
                token = _launch_owner.set(((tuple(cmd), path, stage, evidence), session))
                try:
                    end = SV.supervise_official(cmd, path, stage, session, evidence)
                finally:
                    _launch_owner.reset(token)
            except (Exception, SystemExit):
                SV.mark_incomplete(path, f"official supervision refused {stage}", stage)
                raise
            session = (end["hash"], session[1])
        else:
            end = SV.supervise(cmd, path, stage, evidence=evidence)
        ends.append(end)
        if end["status"] != "ok":
            break
    else:
        if stages[-1] == "evaluate":
            token = _final_owner.set((path, session) if official else None)
            try:
                finalize(path)
            finally:
                _final_owner.reset(token)
    return ends


def finalize(run_dir: str) -> None:
    binding = load_binding(run_dir)
    ledger = SV.Ledger(run_dir)
    st = ledger.state()
    if binding["mode"] == "official":
        session = (st["head"], A.check_registration(run_dir, binding))
        A.must(_final_owner.get() == (Path(run_dir).resolve(), session),
               "Official completion requires its live registering supervisor")
        _official_history(ledger, st, binding)
    if st["done"] == list(STAGES) and not st["failed"] and st["elapsed_s"] < st["budget_s"]:
        P.write_json_new(os.path.join(run_dir, RUN_COMPLETE), {
            "t": time.time(), "ledger_head": st["head"], "elapsed_s": st["elapsed_s"],
            "results_sha256": P.sha256_raw(os.path.join(run_dir, RESULTS)),
        })
    else:
        SV.mark_incomplete(run_dir, "run ended outside the budget or with failed stages")


def publication_status(run_dir: str) -> dict:
    reasons = []
    if os.path.exists(os.path.join(run_dir, SV.INCOMPLETE)):
        reasons.append("run incomplete")
    if not os.path.exists(os.path.join(run_dir, RUN_COMPLETE)):
        reasons.append("RUN_COMPLETE absent")
    try:
        st = SV.Ledger(run_dir).state()
        if st["failed"] or st["done"] != list(STAGES):
            reasons.append(f"ledger: done={st['done']} failed={st['failed']}")
    except SV.BudgetError as exc:
        reasons.append(str(exc))
    if not os.path.exists(os.path.join(run_dir, RESULTS)):
        reasons.append("results absent")
    try:
        binding = load_binding(run_dir)
        if binding["mode"] != "official":
            reasons.append("smoke run: never a protocol result (ER03)")
        else:
            A.check_registration(run_dir, binding)
            A.must(not P.verify_binding(binding), "Publication binding no longer matches")
            st = SV.Ledger(run_dir).state()
            _official_history(SV.Ledger(run_dir), st, binding)
            seal = P.read_json(Path(run_dir) / RUN_COMPLETE)
            A.must(seal["ledger_head"] == st["head"] and 0 <= seal["elapsed_s"] < st["budget_s"]
                   and seal["results_sha256"] == P.sha256_raw(Path(run_dir) / RESULTS), "Completed result differs")
            for stage in STAGES:
                path = Path(run_dir) / EVIDENCE[stage]
                A.must(P.sha256_raw(path) == st["evidence"][stage]
                       and all(_artifact_matches(run_dir, n, h) for n, h in P.read_json(path)["artifacts"].items()),
                       f"Publication evidence changed for {stage}")
    except (Exception, SystemExit) as exc:
        reasons.append(str(exc))
    return {"publishable": not reasons, "reasons": reasons,
            "note": "even when publishable, results need external review; scope hypothetical_fixture_only"}


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--mode", choices=("smoke", "official"), required=True)
    r.add_argument("--run-id")
    s = sub.add_parser("stage")
    s.add_argument("--stage", choices=STAGES, required=True)
    s.add_argument("--run-dir", required=True)
    t = sub.add_parser("status")
    t.add_argument("--run-dir", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "stage":
        _execute(a.run_dir, a.stage)
        return 0
    if a.cmd == "status":
        print(json.dumps(publication_status(a.run_dir), indent=1))
        return 0
    run_dir = init_run(a.mode, a.run_id)
    ends = run_supervised(run_dir)
    print(json.dumps({"run_dir": run_dir, "stages": [(e["stage"], e["status"]) for e in ends],
                      "publication": publication_status(run_dir)}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
