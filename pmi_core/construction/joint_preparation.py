"""Isolated readiness contract for explicitly declared construction-joint preparation."""

import math
from copy import deepcopy

from pmi_core.construction import engineering_input as engineering
from pmi_core.construction.resource_lifecycle import chain_edges, element_event, find_cycles
from pmi_core.schemas.bim import stable_id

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

def package_joint_preparation(records, contract, packages, *, required_interface_ids=()):
    """Attach untimed preparation and inspection requirements to the declared owner package."""
    candidates, edges, issues = [], [], []
    owners = {p["element_global_id"]: p for p in packages}
    pools = {p.pool_id: p for p in contract.resources}
    seen_ids, seen_surfaces = set(), set()
    if not isinstance(records, list):
        return {"issues": [vars(engineering.Issue("INVALID_TYPE", "joint_preparation", "Expected a list."))],
                "activities": [], "dependencies": []}
    for record in records:
        context = engineering._Ctx()
        extra = {"owner_element_global_id", "surface_ref", "resource_requirements", "field_provenance"}
        if not isinstance(record, dict):
            issues.extend(assess_joint_preparation([record], contract.elements))
            continue
        source = {k: v for k, v in record.items() if k not in extra}
        identity = record.get("interface_id")
        path = f"joint_preparation.{identity}"
        issue = lambda code, field, message: context.add(code, f"{path}.{field}", message)
        owner = record.get("owner_element_global_id")
        surface = record.get("surface_ref")
        resources = record.get("resource_requirements")
        issues_before = assess_joint_preparation([source], contract.elements)
        for diagnostic in issues_before:
            context.add(diagnostic.code, diagnostic.path.replace("joint_preparation[0]", path), diagnostic.message)
        if isinstance(identity, str) and identity:
            if identity in seen_ids:
                issue("DUPLICATE_ID", "interface_id", "Use one preparation activity per interface.")
            seen_ids.add(identity)
        if not isinstance(surface, str) or not surface.strip():
            issue("JOINT_SURFACE_REFERENCE_REQUIRED", "surface_ref", "Bind the work to a unique physical surface.")
        elif isinstance(source.get("element_global_ids"), list) and all(
            isinstance(x, str) for x in source["element_global_ids"]
        ):
            key = (surface, tuple(sorted(source["element_global_ids"])))
            if key in seen_surfaces:
                issue("DUPLICATE_JOINT_SURFACE", "surface_ref", "Reciprocal elements share one preparation activity.")
            seen_surfaces.add(key)
        dependency = record.get("dependencies")
        before = dependency.get("before") if isinstance(dependency, dict) else None
        if (not isinstance(owner, str) or owner not in owners
                or not isinstance(before, dict) or owner != before.get("element_global_id")):
            issue("JOINT_OWNER_REQUIRED", "owner_element_global_id", "Declare the successor element package as owner.")
        context.issues.extend(validate_joint_resources(resources, pools, f"{path}.resource_requirements"))
        issues.extend(context.issues)
        activity = {"interface_id": identity, "surface_ref": surface, "element_global_ids": source.get("element_global_ids"),
                    "orientation": source.get("orientation"), "quantity": deepcopy(source.get("quantity")),
                    "owner_element_global_id": owner, "method": source.get("method"),
                    "effort": deepcopy(source.get("effort")), "inspection": deepcopy(source.get("inspection")),
                    "resource_requirements": deepcopy(resources), "provenance": deepcopy(source.get("provenance")),
                    "dependencies": deepcopy(source.get("dependencies")),
                    "field_provenance": deepcopy(record.get("field_provenance", {})),
                    "status": "blocked" if context.issues else "qualified_candidate",
                    "approval_state": "PENDING", "schedulable": False}
        candidates.append(activity)
        if context.issues:
            continue
        package = owners[owner]
        prep = stable_id(package["id"], "joint-preparation", identity)
        inspect = stable_id(package["id"], "joint-inspection", identity)
        activity.update(id=prep, inspection_activity_id=inspect, package_id=package["id"])
        after, before = (dependency[key] for key in ("after", "before"))
        edges.extend(((element_event(after["element_global_id"], after["event"]), prep), (prep, inspect),
                      (inspect, element_event(before["element_global_id"], before["event"]))))
    for identity in sorted(set(required_interface_ids) - seen_ids):
        issues.append(engineering.Issue("JOINT_DECLARATION_MISSING", f"joint_preparation.{identity}",
                                        "Required interface has no declaration."))
    underlying = [edge for gid in sorted(contract.elements) for edge in chain_edges(gid)]
    underlying.extend((row["predecessor"], row["successor"]) for row in engineering.dependency_edges(contract))
    for cycle in find_cycles(underlying + edges):
        issues.append(engineering.Issue("JOINT_DEPENDENCY_CYCLE", "joint_preparation", " -> ".join(cycle)))
    # Reject the joint graph as a unit when a contradictory or incomplete declaration remains.
    return {"activities": candidates, "dependencies": [] if issues else [
                {"predecessor": a, "successor": b, "relation": "FS"} for a, b in edges],
            "issues": [vars(item) for item in issues]}


def validate_joint_resources(resources, pools, path):
    context = engineering._Ctx()
    has_crew, seen_pools = False, set()
    if not isinstance(resources, list) or not resources:
        return [engineering.Issue("JOINT_RESOURCES_REQUIRED", path, "Declare a crew and applicable equipment.")]
    for i, raw in enumerate(resources):
        key = f"{path}[{i}]"
        if engineering._obj(context, raw, key, required=("pool_id", "units")) is None:
            continue
        pid, units = raw.get("pool_id"), raw.get("units")
        pool = pools.get(pid) if isinstance(pid, str) else None
        if (pool is None or pool.category not in ("crew", "equipment") or pid in seen_pools
                or pool.capacity.state not in ("FINITE", "UNCONSTRAINED")):
            context.add("JOINT_RESOURCE_POOL_INVALID", key, "Use a unique declared crew or equipment pool.")
            continue
        seen_pools.add(pid)
        if type(units) is not int or units <= 0 or (pool.capacity.state == "FINITE" and units > pool.capacity.count):
            context.add("JOINT_RESOURCE_DEMAND_INVALID", key, "Require positive whole units within the pool.")
            continue
        has_crew |= pool.category == "crew"
    if not has_crew:
        context.add("JOINT_CREW_REQUIRED", path, "Supply at least one crew pool.")
    return context.issues
