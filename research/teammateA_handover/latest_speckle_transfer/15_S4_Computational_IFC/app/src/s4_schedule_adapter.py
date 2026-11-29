"""S4 scheduling-output adapter (read-only consumer of Agent 1's PMI engine output files).

Consumes, per version, a folder <root>/<V1|V2>/ containing files written by the existing PMI engine:
  schedule.json   REQUIRED  contract "pmi-schedule/1"      (Agent 1: schedule_result.py @72d1f5d)
  viewer.json     optional  contract "pmi-ifc4d-viewer/1"  (Agent 1: viewer_data.py @72d1f5d)
  manifest.json   optional  the run manifest; only scheduling.calendar.timezone is read (display only)
  SYNTHETIC_TEST_FIXTURE   marker file: the folder is an automated-test fixture, never PMI engine output

This module never computes dates, durations, costs or completion. It only validates, re-keys
(IFC GlobalId -> PMI element ID through the S4 identity crosswalk) and passes engine values through.
Missing values stay None (displayed as "not available"), never 0.
"""
import csv
import json
from datetime import datetime
from pathlib import Path

NOT_AVAILABLE_MESSAGE = "Schedule data not available — awaiting authorized PMI engine output."
SCHEDULE_CONTRACT = "pmi-schedule/1"
VIEWER_CONTRACT = "pmi-ifc4d-viewer/1"
VERSIONS = ("V1", "V2")


def load_identity(crosswalk_csv):
    """{version: {"by_gid": {gid: pmi}, "app_id": {pmi: application_id}, "expected_sha256": set}}"""
    out = {v: {"by_gid": {}, "app_id": {}, "expected_sha256": set()} for v in VERSIONS}
    with Path(crosswalk_csv).open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v = out[r["version_label"]]
            v["by_gid"][r["ifc_global_id_computational"]] = r["pmi_element_id"]
            v["app_id"][r["pmi_element_id"]] = r["speckle_application_id"]
            v["expected_sha256"].add(r["computational_ifc_sha256"])
    return out


def _dt(value):
    if not isinstance(value, str):
        return None
    d = datetime.fromisoformat(value)
    if d.tzinfo is None:
        raise ValueError(f"timestamp without UTC offset: {value}")
    return d


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def empty(version, status="NOT_AVAILABLE", message=NOT_AVAILABLE_MESSAGE, **extra):
    return {"version": version, "status": status, "message": message, "fixture": False, "activities": [], "packages": [],
            "element_activities": {}, "element_packages": {}, "summary": None, "warnings": [], **extra}


def adapt(version, folder, identity):
    folder = Path(folder)
    sched_p = folder / "schedule.json"
    if not sched_p.exists():
        return empty(version)
    fixture = (folder / "SYNTHETIC_TEST_FIXTURE").exists()
    ident = identity[version]
    try:
        s = json.loads(sched_p.read_text(encoding="utf-8"))
        viewer = json.loads((folder / "viewer.json").read_text(encoding="utf-8")) if (folder / "viewer.json").exists() else None
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8")) if (folder / "manifest.json").exists() else None
    except (OSError, ValueError) as e:
        return empty(version, "REJECTED", f"Unreadable schedule files: {type(e).__name__}", fixture=fixture)

    reasons = []
    if s.get("contract_version") != SCHEDULE_CONTRACT:
        reasons.append(f"contract_version must be {SCHEDULE_CONTRACT}")
    if viewer is not None and viewer.get("contract_version") != VIEWER_CONTRACT:
        reasons.append(f"viewer.json contract_version must be {VIEWER_CONTRACT}")
    if s.get("real_project_eligible") is not False:
        reasons.append("real_project_eligible must be false")
    if s.get("source_ifc_sha256") not in ident["expected_sha256"]:
        reasons.append("source_ifc_sha256 is not the registered S4 computational IFC for this version")
    proof = s.get("proof") or {}
    if s.get("internal_timestamp_validated") is not True or proof.get("status") != "OPTIMAL" or proof.get("schedule_scope") != "complete_project":
        reasons.append("schedule is not a validated OPTIMAL complete_project result")
    approvals = s.get("pending_approvals") or []
    if any(a.get("status") != "PENDING" for a in approvals):
        reasons.append("an approval row is not PENDING (approvals cannot be granted through this interface)")
    if reasons:
        return empty(version, "REJECTED", "Schedule rejected: " + "; ".join(reasons), fixture=fixture,
                     source_ifc_sha256=s.get("source_ifc_sha256"))

    warnings = []
    by_gid = ident["by_gid"]
    pk_rows = []
    for p in s.get("work_packages") or []:
        gids = p.get("global_ids") or []
        unknown = [g for g in gids if g not in by_gid]
        if unknown:
            warnings.append(f"package {p.get('id')}: {len(unknown)} GlobalId(s) not in the S4 crosswalk; link dropped")
        pk_rows.append({"id": p.get("id"), "family": p.get("family"), "global_ids": gids,
                        "element_ids": sorted(by_gid[g] for g in gids if g in by_gid), "activity_ids": p.get("activity_ids") or []})
    pk_by_id = {p["id"]: p for p in pk_rows}
    v_acts = (viewer or {}).get("activities_by_id") or {}
    critical = set((s.get("cpm") or {}).get("critical_activity_ids") or [])
    acts = []
    try:
        for a in s.get("activities") or []:
            aid = a["activity_id"]
            gids = []
            if a.get("ifc_global_id"):
                gids.append(a["ifc_global_id"])
            gids += [g for g in (v_acts.get(aid, {}).get("element_global_ids") or []) if g not in gids]
            link = "activity_global_id" if gids else None
            if not gids and a.get("work_package_id") in pk_by_id:
                gids = list(pk_by_id[a["work_package_id"]]["global_ids"])
                link = "work_package_global_ids"
            unknown = [g for g in gids if g not in by_gid]
            if unknown:
                warnings.append(f"activity {aid}: {len(unknown)} GlobalId(s) not in the S4 crosswalk; link dropped")
            opt, base = a.get("optimized") or {}, a.get("baseline") or {}
            for t in (opt.get("start"), opt.get("finish"), base.get("start"), base.get("finish")):
                _dt(t)
            acts.append({"id": aid, "label": a.get("reference_id"), "kind": a.get("kind"), "package_id": a.get("work_package_id"),
                         "global_ids": gids, "element_ids": sorted({by_gid[g] for g in gids if g in by_gid}), "element_link": link,
                         "start": opt.get("start"), "finish": opt.get("finish"),
                         "baseline_start": base.get("start"), "baseline_finish": base.get("finish"),
                         "working_minutes": _num(opt.get("working_minutes")), "elapsed_minutes": _num(opt.get("elapsed_minutes")),
                         "cpm_critical": aid in critical if critical else base.get("cpm_critical"),
                         "direct_reference_cost_eur": _num(a.get("direct_reference_cost_eur")),
                         "approval_ids": a.get("approval_ids") or [], "input_state": a.get("input_state")})
    except (KeyError, ValueError, TypeError) as e:
        return empty(version, "REJECTED", f"Schedule rejected: malformed activity data ({type(e).__name__}: {e})"[:300], fixture=fixture)

    el_acts, el_pk = {}, {}
    for a in acts:
        for e in a["element_ids"]:
            el_acts.setdefault(e, []).append(a["id"])
    for p in pk_rows:
        for e in p["element_ids"]:
            el_pk.setdefault(e, []).append(p["id"])
    starts = [a["start"] for a in acts if a["start"]]
    finishes = [a["finish"] for a in acts if a["finish"]]
    cost = s.get("cost") or {}
    tz = (((manifest or {}).get("scheduling") or {}).get("calendar") or {}).get("timezone")
    summary = {
        "contract_version": s.get("contract_version"), "project_id": s.get("project_id"), "model_version_id": s.get("model_version_id"),
        "proof_status": proof.get("status"), "schedule_scope": proof.get("schedule_scope"),
        "cp_sat_makespan_minutes": _num(proof.get("project_makespan_minutes")),
        "cpm_makespan_minutes": _num((s.get("cpm") or {}).get("makespan_minutes")),
        "lower_bound_minutes": _num(proof.get("lower_bound_minutes")), "optimality_gap": _num(proof.get("optimality_gap")),
        "first_activity_start": min(starts, key=_dt) if starts else None,
        "last_activity_finish": max(finishes, key=_dt) if finishes else None,
        "activity_count": len(acts), "critical_activity_ids": sorted(critical),
        "cost_scope": cost.get("scope"), "cost_currency": cost.get("currency"),
        "cost_total_direct_reference": _num(cost.get("total_direct_reference_eur")),
        "resource_input": s.get("resource_input") or None, "resource_occupancy": s.get("resource_occupancy") or None,
        "pending_approvals": len(approvals), "all_approvals_pending": all(a.get("status") == "PENDING" for a in approvals),
        "timezone": tz, "timezone_source": "manifest.scheduling.calendar.timezone" if tz else None,
        "source_ifc_sha256": s.get("source_ifc_sha256"), "real_project_eligible": s.get("real_project_eligible")}
    return {"version": version, "status": "AVAILABLE", "message": None, "fixture": fixture,
            "activities": acts, "packages": pk_rows, "element_activities": el_acts, "element_packages": el_pk,
            "summary": summary, "warnings": warnings}


def compare(a, b):
    """V1 vs V2 differences of engine-provided values only; None where either side is missing."""
    keys = ("cp_sat_makespan_minutes", "cpm_makespan_minutes", "activity_count", "cost_total_direct_reference")
    sa, sb = (a.get("summary") or {}), (b.get("summary") or {})
    rows = []
    for k in keys:
        x, y = sa.get(k), sb.get(k)
        rows.append({"metric": k, "V1": x, "V2": y,
                     "difference": (y - x) if isinstance(x, (int, float)) and isinstance(y, (int, float)) else None})
    for k in ("first_activity_start", "last_activity_finish", "cost_currency", "timezone"):
        rows.append({"metric": k, "V1": sa.get(k), "V2": sb.get(k), "difference": None})
    return rows
