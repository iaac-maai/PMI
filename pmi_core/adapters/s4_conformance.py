"""Check the PMI-side boundary before handing hypothetical output to Ahmed's S4 adapter."""

from copy import deepcopy
from datetime import datetime
from math import isfinite
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _offset_timestamp(value):
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value).utcoffset() is not None
    except ValueError:
        return False


def schedule_issues(schedule, manifest, *, source_sha256, approval_ids, known_global_ids):
    """Require the source, approval, time and summary evidence the S4 handoff needs."""
    issues = []
    if (schedule.get("contract_version") != "pmi-schedule/1"
            or schedule.get("real_project_eligible") is not False):
        issues.append("SCHEDULE_CONTRACT_OR_SCOPE_INVALID")
    if schedule.get("source_ifc_sha256") != source_sha256:
        issues.append("SOURCE_HASH_MISMATCH")
    proof = schedule.get("proof") or {}
    if (schedule.get("internal_timestamp_validated") is not True or proof.get("status") != "OPTIMAL"
            or proof.get("schedule_scope") != "complete_project"):
        issues.append("SCHEDULE_PROOF_INVALID")
    approvals = schedule.get("pending_approvals") or []
    ids = [row.get("approval_id") for row in approvals]
    if (len(approval_ids) != 88 or len(ids) != 88 or set(ids) != set(approval_ids)
            or any(row.get("status") != "PENDING" for row in approvals)):
        issues.append("PENDING_APPROVAL_REGISTER_MISMATCH")
    timezone = ((manifest.get("scheduling") or {}).get("calendar") or {}).get("timezone")
    try:
        ZoneInfo(timezone)
    except (TypeError, ValueError, ZoneInfoNotFoundError):
        issues.append("CALENDAR_TIMEZONE_MISSING_OR_INVALID")

    package_ids = set()
    for row in schedule.get("work_packages") or []:
        package_ids.add(row.get("id"))
        if set(row.get("global_ids") or []) - set(known_global_ids):
            issues.append(f"UNKNOWN_PACKAGE_GLOBAL_ID {row.get('id')}")
    for row in schedule.get("activities") or []:
        aid = row.get("activity_id")
        gid = row.get("ifc_global_id")
        if gid is not None and gid not in known_global_ids:
            issues.append(f"UNKNOWN_ACTIVITY_GLOBAL_ID {aid}")
        if row.get("work_package_id") is not None and row["work_package_id"] not in package_ids:
            issues.append(f"UNKNOWN_WORK_PACKAGE {aid}")
        for variant in ("baseline", "optimized"):
            times = row.get(variant)
            if times is not None and not all(_offset_timestamp(times.get(k)) for k in ("start", "finish")):
                issues.append(f"TIMESTAMP_WITHOUT_VALID_OFFSET {aid} {variant}")

    cost = schedule.get("cost") or {}
    total = cost.get("total_direct_reference_eur")
    if type(total) not in (int, float) or not isfinite(total) or total < 0 or cost.get("currency") != "EUR":
        issues.append("DIRECT_REFERENCE_COST_TOTAL_MISSING_OR_INVALID")
    if not isinstance(schedule.get("capacity_checks"), list):
        issues.append("CAPACITY_CHECKS_MISSING")
    return issues


def with_capacity_display(adapted, schedule):
    """Pass audited capacity data through to a compatible S4 summary without mutating it."""
    rows = schedule.get("capacity_checks")
    summary = adapted.get("summary")
    if (adapted.get("status") != "AVAILABLE" or not isinstance(summary, dict) or not isinstance(rows, list)
            or not summary.get("source_ifc_sha256")
            or summary["source_ifc_sha256"] != schedule.get("source_ifc_sha256")):
        return adapted
    resource_input = deepcopy(summary.get("resource_input") or {})
    if not isinstance(resource_input, dict):
        resource_input = {}
    for check in rows:
        if not isinstance(check, dict) or check.get("status") != "PASS":
            continue
        rid, periods = check.get("resource_id"), check.get("capacity_periods")
        if not isinstance(rid, str) or not isinstance(periods, list) or not periods:
            continue
        capacities = [p.get("capacity") if isinstance(p, dict) else None for p in periods]
        if not all(type(c) in (int, float) and isfinite(c) and c >= 0 for c in capacities):
            continue
        if all(c == capacities[0] for c in capacities):
            item = resource_input.setdefault(rid, {})
            if isinstance(item, dict) and item.get("capacity") is None:
                item["capacity"] = capacities[0]
    return {**adapted, "summary": {**summary, "resource_input": resource_input,
                                  "capacity_checks": deepcopy(rows)}}
