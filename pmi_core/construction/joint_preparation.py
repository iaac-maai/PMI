"""Isolated readiness contract for explicitly declared construction-joint preparation."""

import math

from pmi_core.construction import engineering_input as engineering

SCHEMA_VERSION = "pmi-joint-preparation/1"
EFFORT_UNITS = {"productivity": "m2/crew_h", "explicit_effort": "crew_h"}
BEFORE_EVENTS = ("FORM", "POUR")
AFTER_EVENTS = ("POUR", "RELEASE", "STRIP")


def assess_joint_preparation(records, element_ids, *, required_interface_ids=()):
    """Return issues for joint declarations. The checker derives no effort or dependency."""
    if not isinstance(records, list):
        return [engineering.Issue("INVALID_TYPE", "joint_preparation", "Expected a list.")]
    context = engineering._Ctx()
    seen = set()
    for index, record in enumerate(records):
        path = f"joint_preparation[{index}]"
        fields = ("interface_id", "element_global_ids", "orientation", "quantity", "requirement_source",
                  "method", "effort", "inspection", "dependencies", "provenance")
        if engineering._obj(context, record, path, required=fields) is None:
            continue
        identity = record.get("interface_id")
        if engineering._text(context, identity, f"{path}.interface_id"):
            if identity in seen:
                context.add("DUPLICATE_ID", f"{path}.interface_id", "Use one declaration per interface.")
            seen.add(identity)
        members = record.get("element_global_ids")
        if (not isinstance(members, list) or len(members) != 2
                or not all(isinstance(gid, str) and gid in element_ids for gid in members)
                or members[0] == members[1]):
            context.add("INVALID_INTERFACE", f"{path}.element_global_ids",
                        "Declare exactly two distinct elements in this version.")
            members = []
        engineering._enum(context, record.get("orientation"), f"{path}.orientation", ("horizontal", "vertical"))
        engineering._enum(context, record.get("requirement_source"), f"{path}.requirement_source",
                          ("engineering_declaration",))
        _measure(context, record.get("quantity"), f"{path}.quantity", "m2")
        engineering._text(context, record.get("method"), f"{path}.method", "JOINT_METHOD_MISSING")
        _effort(context, record.get("effort"), f"{path}.effort")
        _inspection(context, record.get("inspection"), f"{path}.inspection")
        _dependencies(context, record.get("dependencies"), f"{path}.dependencies", members)
        engineering._provenance(context, record.get("provenance"), f"{path}.provenance")
    for identity in sorted(set(required_interface_ids) - seen):
        context.add("JOINT_DECLARATION_MISSING", f"joint_preparation.{identity}", "Required interface has no declaration.")
    return context.issues


def _measure(context, raw, path, unit, optional=()):
    if engineering._obj(context, raw, path, required=("value", "unit"), optional=optional) is None:
        return
    value = raw.get("value")
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        context.add("INVALID_JOINT_MEASURE", f"{path}.value", "Supply a positive finite measure.")
    engineering._enum(context, raw.get("unit"), f"{path}.unit", (unit,))


def _effort(context, raw, path):
    basis = raw.get("basis") if isinstance(raw, dict) else None
    if not isinstance(basis, str) or basis not in EFFORT_UNITS:
        context.add("JOINT_EFFORT_MISSING", path, "Declare positive explicit effort or productivity with its unit.")
        return
    _measure(context, raw, path, EFFORT_UNITS[basis], optional=("basis",))


def _inspection(context, raw, path):
    if engineering._obj(context, raw, path, required=("condition", "evidence_ref")) is None:
        return
    for field in ("condition", "evidence_ref"):
        engineering._text(context, raw.get(field), f"{path}.{field}", "JOINT_INSPECTION_MISSING")


def _dependencies(context, raw, path, members):
    if engineering._obj(context, raw, path, required=("after", "before")) is None:
        return
    endpoints = []
    for role, options in (("after", AFTER_EVENTS), ("before", BEFORE_EVENTS)):
        endpoint = raw.get(role)
        base = f"{path}.{role}"
        if engineering._obj(context, endpoint, base, required=("element_global_id", "event")) is None:
            continue
        gid = endpoint.get("element_global_id")
        endpoints.append(gid)
        if gid not in members:
            context.add("UNKNOWN_ELEMENT", f"{base}.element_global_id", "Use an element on this interface.")
        engineering._enum(context, endpoint.get("event"), f"{base}.event", options)
    if len(endpoints) == 2 and endpoints[0] == endpoints[1]:
        context.add("JOINT_DEPENDENCY_SELF", path, "The two sides must have distinct dependencies.")
