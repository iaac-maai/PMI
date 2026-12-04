"""AI track Phase A, corrective candidate C01: staged, bound and budgeted run orchestration (P2, P4, P6).

Stages, strictly in order, each in its own supervised child process:
  select     (1) training + (2) validation / model selection        -> selection.json, scaler.npz
  final_fit  (3) final fitting under the preregistered policy        -> final_fit.json, tabular/*, nn/*
  freeze     (4) frozen fitted artefacts (hashes + bindings)          -> FROZEN_MANIFEST.json
  evaluate   (5) held-out evaluation (TEST_OPENED, single use)        -> results.json
A run directory outputs/ai_track_c01/runs/<run_id>/ is created exclusively (never reused) and bound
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
import json
import os
import sys
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import provenance as P  # noqa: E402
import supervisor as SV  # noqa: E402

STAGES = ("select", "final_fit", "freeze", "evaluate")
EVIDENCE = {"select": "stage_select.json", "final_fit": "stage_final_fit.json",
            "freeze": "stage_freeze.json", "evaluate": "stage_evaluate.json"}
BINDING = "RUN_BINDING.json"
MANIFEST = "FROZEN_MANIFEST.json"
TEST_OPENED = "TEST_OPENED"
RESULTS = "results.json"
RUN_COMPLETE = "RUN_COMPLETE.json"
OFFICIAL_REGISTER = "official_runs.jsonl"


class RunRefused(RuntimeError):
    pass


def _out():
    import train as T
    return T.OUT


def init_run(mode: str, run_id: str | None = None, out_root: str | None = None, cfg: dict | None = None) -> str:
    """Create a fresh bound run directory. Refuses an existing directory."""
    import train as T
    out_root = out_root or _out()
    if mode not in ("smoke", "official"):
        raise RunRefused(f"unknown mode {mode}")
    if mode == "official":
        if cfg is not None and P.sha256_obj(cfg) != P.sha256_obj(T.FULL):
            raise RunRefused("official runs use the preregistered FULL configuration only")
        cfg = T.FULL
        T.require_review()
        if not SV.job_objects_available():
            raise RunRefused("budget enforcement unavailable: official run refused")
        reg = os.path.join(out_root, OFFICIAL_REGISTER)
        if os.path.exists(reg) and open(reg, encoding="utf-8").read().strip():
            raise RunRefused("an official run was already started for this experiment; restart refused")
    cfg = cfg or T.SMOKE
    T.check_config(cfg, mode)
    run_id = run_id or time.strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8]
    run_dir = os.path.join(out_root, "runs", run_id)
    os.makedirs(os.path.join(out_root, "runs"), exist_ok=True)
    try:
        os.mkdir(run_dir)
    except FileExistsError:
        raise RunRefused(f"run directory exists; never reused: {run_dir}")
    t0 = time.time()
    binding = P.make_binding(cfg, mode, run_id, t0)
    P.write_json_new(os.path.join(run_dir, BINDING), binding)
    SV.Ledger(run_dir).init(cfg["budget_s"], cfg["mem_bytes"], P.sha256_raw(os.path.join(run_dir, BINDING)), t0)
    if mode == "official":
        with open(os.path.join(out_root, OFFICIAL_REGISTER), "a", encoding="utf-8") as fh:
            fh.write(P.compact({"run_id": run_id, "t0": t0, "implementation_fp": binding["implementation_fp"]}) + "\n")
    return run_dir


def load_binding(run_dir: str) -> dict:
    path = os.path.join(run_dir, BINDING)
    if not os.path.exists(path):
        raise RunRefused("run binding missing")
    return P.read_json(path)


def preconditions(run_dir: str, stage: str) -> dict:
    """Binding matches live state; ledger intact, in budget; all earlier stages ended ok with evidence."""
    if stage not in STAGES:
        raise RunRefused(f"unknown stage {stage}")
    binding = load_binding(run_dir)
    probs = P.verify_binding(binding)
    if probs:
        raise RunRefused(f"binding mismatch: {probs}")
    try:
        st = SV.assert_runnable(run_dir, current=stage)
    except SV.BudgetError as exc:
        raise RunRefused(str(exc))
    if st["binding_sha256"] != P.sha256_raw(os.path.join(run_dir, BINDING)):
        raise RunRefused("binding file altered after run creation")
    idx = STAGES.index(stage)
    if st["done"] != list(STAGES[:idx]):
        raise RunRefused(f"stage order violated: done={st['done']}, requested={stage}")
    for prev in STAGES[:idx]:
        ev = os.path.join(run_dir, EVIDENCE[prev])
        if not os.path.exists(ev) or st["evidence"].get(prev) != P.sha256_raw(ev):
            raise RunRefused(f"evidence of stage {prev} missing or altered")
        if binding["mode"] == "official" and not st["supervised"].get(prev):
            raise RunRefused(f"official stage {prev} was not run under the supervisor")
        for name, sha in P.read_json(ev)["artifacts"].items():
            path = os.path.join(run_dir, name)
            if not os.path.exists(path) or P.sha256_raw(path) != sha:
                raise RunRefused(f"artifact {name} missing or altered")
    return binding


def _execute(run_dir: str, stage: str) -> dict:
    """Body of a stage (runs inside the child process)."""
    binding = preconditions(run_dir, stage)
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
    P.write_json_new(os.path.join(run_dir, EVIDENCE[stage]), {"stage": stage, "artifacts": arts,
                                                              "implementation_fp": binding["implementation_fp"]})
    return arts


def manifest_problems(run_dir: str, binding: dict) -> list:
    """Everything that must hold before held-out labels may be generated."""
    import train as T
    probs = []
    path = os.path.join(run_dir, MANIFEST)
    if not os.path.exists(path):
        return ["frozen manifest missing"]
    man = P.read_json(path)
    for k in ("protocol_fp", "errata_fp", "implementation_fp", "environment_fp", "config_fp", "generator_fp"):
        if man.get("binding", {}).get(k) != binding.get(k):
            probs.append(f"manifest {k} contradicts run binding")
    for name, sha in man.get("artifacts", {}).items():
        p = os.path.join(run_dir, name)
        if not os.path.exists(p):
            probs.append(f"artifact missing: {name}")
        elif P.sha256_raw(p) != sha:
            probs.append(f"artifact altered: {name}")
    sel_path, ff_path = os.path.join(run_dir, "selection.json"), os.path.join(run_dir, "final_fit.json")
    if not (os.path.exists(sel_path) and os.path.exists(ff_path)):
        return probs + ["train/validation evidence missing"]
    sel, ff = P.read_json(sel_path), P.read_json(ff_path)
    probs += T.selection_problems(sel)
    planned = {(t, a, s) for t, a, s in T.final_fit_plan(binding["config"])}
    done = {(f["target"], f["arm"], f["seed"]) for f in ff["fits"]}
    if planned != done:
        probs.append(f"final fits incomplete or unexpected: missing={sorted(map(str, planned - done))}")
    for f in ff["fits"]:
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
    return probs


def stage_freeze(run_dir: str, binding: dict) -> dict:
    import train as T
    sel = P.read_json(os.path.join(run_dir, "selection.json"))
    ff = P.read_json(os.path.join(run_dir, "final_fit.json"))
    probs = T.selection_problems(sel)
    if probs:
        raise RunRefused(f"model selection incomplete: {probs}")
    arts = {n: P.sha256_raw(os.path.join(run_dir, n)) for n in ("selection.json", "scaler.npz", "final_fit.json")}
    arts.update({f["artifact"]: P.sha256_raw(os.path.join(run_dir, f["artifact"])) for f in ff["fits"]})
    st = SV.Ledger(run_dir).state()
    man = {"kind": "PMI-AI-PhaseA-C01-frozen-manifest", "scope": "hypothetical_fixture_only",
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


def stage_evaluate(run_dir: str, binding: dict, attestation_path: str | None = None) -> dict:
    import evaluate as E
    import leakage as L
    import train as T
    probs = manifest_problems(run_dir, binding)
    if probs:
        raise RunRefused(f"held-out evaluation refused: {probs}")
    marker = os.path.join(run_dir, TEST_OPENED)
    if binding["mode"] == "official":
        for other in os.listdir(os.path.dirname(run_dir)):
            if os.path.exists(os.path.join(os.path.dirname(run_dir), other, TEST_OPENED)):
                raise RunRefused("held-out partitions were already opened by another run")
    man = P.read_json(os.path.join(run_dir, MANIFEST))
    checklist = L.run_checks(man, test_marker_fresh=not os.path.exists(marker))
    try:
        with open(marker, "x", encoding="utf-8") as fh:
            fh.write(P.compact({"t": time.time(), "manifest_sha256": P.sha256_raw(os.path.join(run_dir, MANIFEST))}))
    except FileExistsError:
        raise RunRefused("held-out partitions were already evaluated once")
    att = attestation_path or os.path.join(T.APPROVALS, L.C7_ATTESTATION_NAME)
    c7 = L.c7_status(att, checklist)
    rep = E.evaluate_heldout(run_dir, man, binding["config"], c7["status"])
    rep["C7_detail"] = c7
    rep["manifest_sha256"] = P.sha256_raw(os.path.join(run_dir, MANIFEST))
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


def run_supervised(run_dir: str, stages=STAGES) -> list:
    ends = []
    for stage in stages:
        cmd = [sys.executable, "-B", os.path.join(HERE, "pipeline.py"), "stage", "--stage", stage,
               "--run-dir", run_dir]
        end = SV.supervise(cmd, run_dir, stage, evidence=os.path.join(run_dir, EVIDENCE[stage]))
        ends.append(end)
        if end["status"] != "ok":
            break
    else:
        if stages[-1] == "evaluate":
            finalize(run_dir)
    return ends


def finalize(run_dir: str) -> None:
    st = SV.Ledger(run_dir).state()
    if st["done"] == list(STAGES) and not st["failed"] and st["elapsed_s"] < st["budget_s"]:
        P.write_json_new(os.path.join(run_dir, RUN_COMPLETE), {"t": time.time(), "ledger_head": st["head"],
                                                              "elapsed_s": st["elapsed_s"]})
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
        if load_binding(run_dir)["mode"] != "official":
            reasons.append("smoke run: never a protocol result (ER03)")
    except RunRefused as exc:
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
