"""Compile qualified packages for the existing controlled computation engines."""

import csv
from hashlib import sha256
import io
import json
from math import isclose
import re
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo
from weakref import WeakKeyDictionary

from pmi_core.construction.dependencies import dependency_issues
from pmi_core.construction.engineering_addendum import document_digest
from pmi_core.construction.formed_area import production_area
from pmi_core.construction.joint_access import check_access, exposure_requirement
from pmi_core.construction.workforce import WorkforceError, validate_workforce
from pmi_core.estimation.engine import estimate_operation
from pmi_core.estimation.references import number
from pmi_core.schedule_result import schedule_result
from pmi_core.scheduling.calendar import display, parse_minute
from pmi_core.scheduling.cpm import calculate
from pmi_core.schemas.bim import stable_id


SCOPE = "hypothetical_fixture_only"
ACTUAL_S4 = frozenset({
    "f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109",
    "bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc",
})
EVENTS = {"form": "FORM", "rebar": "REBAR", "place": "POUR", "cure": "CURE", "strip": "STRIP"}
ROOT = Path(__file__).resolve().parents[2]
# Finding D: execution eligibility is bound to registered evidence, never to caller-supplied labels.
REGISTERED_SYNTHETIC_FIXTURES = {
    "51fcf5ce8b7c11d0f1852501b142d7ff6ddc4e38f6a456ab48ccd0bde0f6b029": frozenset({
        "06f5edf5d6e0d163599f5e94da926cea895c3cacb75b96ab1c2898d19e33a188",
        "9bbab4e6c548687232f3c7824b682b7ccbf0be551bf0c1a1d73b3ed39e2c8b6f",
    }),
}
REGISTERED_SYNTHETIC_EXPOSURE_SHA256 = "2cfc93257cb6cc773be2e0ea049bf5194b6360c547b90a26c7eb32af329340f4"
APPROVAL_REGISTERS = {  # SHA-256 after CRLF -> LF normalization (checkout-independent)
    "research/validation/engineering_approval_review/priority_approval_register.csv":
        "bcdfaf6daa7039f15a4e9902cb97c32bf736bba06e6c33fa09f2b81c22746e68",
    "research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv":
        "e2ea13098ca166a565a6f6de915fd56d9a4b3605604d9be3aded191f970c7153",
}
# Finding C: the only hold forms the executable graph represents; anything else is refused, not ignored.
SUPPORTED_HOLDS = {"inspection": ("FORM", "POUR"), "elapsed_time_placeholder": ("POUR", "RELEASE"),
                   "strip": ("RELEASE", "STRIP")}
# Finding A: resource kinds, units and capacity bases accepted per planning kind.
KIND_UNITS = {"labour_trade": {"person", "crew"}, "equipment": {"unit", "machine"},
              "reusable_asset": {"set", "piece", "panel"}, "supply_source": {"m3/h"}}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def registered_approvals(root=ROOT):
    """The 88 registered approval identities, digest-checked; every one must still be PENDING."""
    rows = []
    for relative, digest in APPROVAL_REGISTERS.items():
        data = (Path(root) / relative).read_bytes()
        require(sha256(data.replace(b"\r\n", b"\n")).hexdigest() == digest, f"Approval register differs: {relative}")
        rows.extend(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    ids = {row["approval_id"] for row in rows}
    require(len(rows) == len(ids) == 88 and all(row["status"] == "PENDING" for row in rows),
            "Registered approvals must be 88 unique PENDING identities.")
    return {row["approval_id"]: row for row in rows}


def _check_approval_binding(pending_approvals, qualification):
    registered = registered_approvals()
    require(isinstance(pending_approvals, (list, tuple)), "Approval evidence must contain the full pending register.")
    supplied = {}
    for row in pending_approvals:
        require(isinstance(row, dict) and isinstance(row.get("approval_id"), str) and row.get("status"),
                "Approval evidence lacks identity or status provenance.")
        require(row["approval_id"] not in supplied, f"Conflicting approval evidence for {row['approval_id']}.")
        supplied[row["approval_id"]] = row
    require(supplied == registered, "Supplied approvals differ from the registered PENDING approval evidence.")
    packages = qualification.get("packages", ())
    records = [row for package in packages for row in (package, *package.get("activities", ()))]
    _check_approval_references(records, registered)
    return list(registered.values())


def _check_approval_references(records, registered):
    referenced = {key for row in records for key in row.get("pending_approval_ids", ())}
    require(referenced <= set(registered), "Qualification references unregistered approvals.")


def verify_registered_qualification(source_sha256, qualification):
    """Check the complete registered qualification, including geometry and engineering fields."""
    require(source_sha256 not in ACTUAL_S4 and qualification.get("source_sha256") == source_sha256,
            "D13: source is outside the registered synthetic execution scope.")
    registered = REGISTERED_SYNTHETIC_FIXTURES.get(source_sha256, ())
    fingerprint = document_digest(qualification)
    require(fingerprint in registered, "Qualification differs from registered source-bound evidence.")
    return fingerprint


def publication_status(optimized):
    """Finding E: only an OPTIMAL, validated, complete-project proof is renderer-publishable."""
    status = optimized.get("status")
    objective = optimized.get("objective_minutes")
    proof_valid = (type(objective) is int and objective >= 0
                   and optimized.get("lower_bound_minutes") == objective
                   and optimized.get("project_makespan_minutes") == objective
                   and optimized.get("makespan_by_scope_minutes") == {"complete_project": objective}
                   and optimized.get("optimality_gap") == 0
                   and optimized.get("optimality_gap_minutes") == 0)
    if (optimized.get("validated") is True and optimized.get("schedule_scope") == "complete_project"
            and status == optimized.get("solver_status") == "OPTIMAL" and proof_valid):
        return {"renderer_publication": "ELIGIBLE", "proof_status": status}
    return {"renderer_publication": "REFUSED_NOT_OPTIMAL", "proof_status": status}


def indexed(rows, field):
    mapping = {row[field]: row for row in rows}
    require(len(mapping) == len(rows) and all(mapping), f"Missing or repeated {field}.")
    return mapping


def _value(declaration, name, *, allow_placeholder=False):
    require(declaration and declaration.get("state") == "PROVIDED"
            and (allow_placeholder or declaration.get("label") != "PLACEHOLDER"), f"Missing substantive {name}.")
    return number(declaration["value"], name, positive=True)


def _hold(holds, kind, gid):
    matches = [row for row in holds if row["hold_type"] == kind]
    require(len(matches) == 1, f"Expected exactly one {kind} declaration for {gid}.")
    return matches[0]


def _resource_demand(row, resources, key):
    evidence_ref = row.get("evidence_ref")
    demand = row.get("resources")
    require(isinstance(evidence_ref, str) and evidence_ref.strip()
            and isinstance(demand, dict), f"Missing resource or source declaration for {key}.")
    for rid, units in demand.items():
        require(rid in resources and type(units) is int and units > 0,
                f"Invalid declared resource demand on {key}.")
    return demand


def _require_crew_semantics(pool, resources, workforce, gid):
    """STRIP-F1: a crew-hour productivity needs a declared crew; a headcount is never a crew count."""
    try:
        limits = validate_workforce(workforce)
    except WorkforceError as error:
        raise ValueError(f"STRIP productivity for {gid} needs a declared crew composition: {error}") from error
    crew = limits["crews"].get(pool)
    require(crew is not None, f"STRIP productivity for {gid} needs a declared crew composition for {pool}.")
    require(resources.get(pool, {}).get("unit") == "crew"
            and resources[pool]["capacity"] == crew["available_crews"],
            f"Planning capacity of {pool} must equal its declared complete crews, not a headcount.")


def _activity_plan(key, label, kind, package, approvals, minutes, demand, evidence_ref, cost=None):
    task = {"id": key, "kind": kind, "duration_minutes": minutes, "resources": demand,
            "input_state": "hypothetical_fixture", "evidence_ref": evidence_ref,
            "pending_approval_ids": sorted(set(approvals))}
    if cost is not None:
        task["reference_cost_eur"] = cost
    return task, {"reference_id": label, "global_id": package["element_global_id"],
                  "element_id": stable_id(package["source_sha256"], package["element_global_id"]),
                  "package_id": package["id"]}


def _productive(activity, declaration, records, quantity, unit, *, selected_code=None, minimum=0, resources, workforce):
    code = declaration.get("catalogue_code")
    if selected_code is not None:
        require(code == selected_code, f"Concrete catalogue choice differs for {activity['id']}.")
    key = activity["work_item"], code
    require(key in records, f"Missing catalogue decomposition for {key}.")
    ref = records[key]
    require(ref["work_item"] == key[0] and ref["code"] == code and ref["currency"] == "EUR"
            and ref.get("bc3_sha256") and ref.get("approval_id")
            and ref.get("unresolved_equipment") in ("", "none", "resolved", "none stated", "none in decomposition"),
            f"Incomplete catalogue provenance or resource evidence for {key}.")
    demand = declaration["resources"]
    mapping = declaration.get("catalogue_resource_pools")
    rate_groups = (ref["labor_per_unit"], ref["equipment_per_unit"])
    require(not rate_groups[0].keys() & rate_groups[1].keys(), "Ambiguous catalogue resource identity.")
    raw_keys = {key for group in rate_groups for key, rate in group.items() if rate}
    require(isinstance(mapping, dict) and set(mapping) == raw_keys
            and set(mapping.values()) <= demand.keys(),
            f"Catalogue-to-pool mapping is incomplete or ambiguous for {key}.")
    # Finding A: a catalogue labour line may only map to a labour pool, a machine line to an equipment pool.
    for group, kind in ((ref["labor_per_unit"], "labour_trade"), (ref["equipment_per_unit"], "equipment")):
        for name in group:
            if name in raw_keys:
                require(resources[mapping[name]]["kind"] == kind,
                        f"Catalogue {kind} line {name!r} is mapped to a {resources[mapping[name]]['kind']} pool "
                        f"for {key}.")
    crew, trade_assignments = {}, set()
    for name in ref["labor_per_unit"].keys() & raw_keys:
        pool = mapping[name]
        if resources[pool]["unit"] == "person":
            workers, trade = 1, None
        else:
            composition = workforce["crews"][pool]["composition"]
            trade = declaration.get("catalogue_trade_ids", {}).get(name)
            workers = composition.get(trade)
            require(workers, f"Catalogue labour line {name!r} lacks a declared crew trade for {key}.")
            require(workforce["crews"][pool]["working_method"] == "trade_parallel",
                    f"Catalogue execution mode disagrees with crew working method for {key}.")
        require((pool, trade) not in trade_assignments, f"Duplicate labour assignment for {key}.")
        trade_assignments.add((pool, trade))
        crew[name] = demand[pool] * workers
    machines = {name: demand[mapping[name]] for name in ref["equipment_per_unit"] if name in raw_keys}
    require(len({mapping[name] for name in machines}) == len(machines),
            f"Duplicate equipment assignment for {key}.")
    requires_supply = activity["operation"] == "place"
    throughput = declaration.get("delivery")
    if requires_supply:
        require(isinstance(throughput, dict) and throughput.get("state") in {"FINITE", "UNCONSTRAINED"},
                f"Missing explicit concrete supply basis for {key}.")
        if throughput["state"] == "FINITE":
            pool = throughput.get("resource_id")
            rate = number(throughput.get("m3_per_hour"), "declared supply rate", positive=True)
            require(pool in demand and demand[pool] == rate and resources[pool]["kind"] == "supply_source",
                    "Finite supply throughput must equal demand on a declared supply pool.")
        else:
            require(set(throughput) == {"state"}, "Unexpected throughput on unconstrained supply.")
    else:
        require(throughput is None, "Concrete delivery only applies to placement.")
    result = estimate_operation(quantity, unit, ref, crew, machines, minimum,
                                execution_mode=declaration["execution_mode"],
                                concurrent_throughput={pool: rate}
                                if requires_supply and throughput["state"] == "FINITE" else None)
    require(result["productive_hours"] > 0, f"Missing productive duration for {key}.")
    crew_pools = {pool for pool in demand if resources[pool]["unit"] == "crew"}
    result["scheduled_crew_hours"] = {pool: result["productive_hours"] * demand[pool]
                                      for pool in sorted(crew_pools)}
    result["crew_attendance_person_hours"] = {
        pool: hours * sum(workforce["crews"][pool]["composition"].values())
        for pool, hours in result["scheduled_crew_hours"].items()
    }
    return result


def _compile_packages(qualification, inputs, references):
    """Join engineering and catalogue evidence to one qualified package graph."""
    require(qualification.get("source_sha256") not in ACTUAL_S4,
            "D13: actual S4 estimation remains unauthorized.")
    require(qualification.get("qualification_passed") and not qualification.get("source_issues")
            and not qualification.get("validation_issues") and not qualification.get("catalogue_issues")
            and qualification.get("approval_state") == "ALL_PENDING"
            and qualification.get("real_project_eligible") is False, "Package qualification is incomplete.")
    joints = qualification.get("joint_preparation", {"issues": [], "activities": [], "dependencies": []})
    require(not joints["issues"], "Joint requirements are incomplete.")
    physical = inputs.get("strip_productivity", {})
    uncovered = [row for row in qualification.get("blockers", [])
                 if row["code"] != "HOLD_DURATION_MISSING"
                 or not any(hold["hold_type"] == "strip" and hold["element_global_id"] in physical
                            and f".{hold['hold_id']}." in row["path"] for hold in qualification["holds"])]
    require(not uncovered, f"Mandatory engineering inputs remain incomplete: {uncovered}.")
    packages = indexed(qualification["packages"], "id")
    require(packages, "At least one qualified package is required.")
    spec = qualification.get("engineering_specification")
    require(spec and spec["catalogue_selection"]["state"] == "PROVIDED"
            and spec["catalogue_selection"]["value"] == inputs["concrete_catalogue"],
            "Concrete catalogue selection must match the qualified engineering specification.")
    refs, ref_digest = references
    require(isinstance(ref_digest, str) and re.fullmatch(r"[0-9a-f]{64}", ref_digest),
            "Missing catalogue reference digest.")
    resources = inputs["resources"]
    declarations = inputs["activities"]
    requirement_kinds = {"formwork_sets": "reusable_asset", "stop_end_sets": "reusable_asset",
                         "props": "reusable_asset", "crew": "labour_trade", "equipment": "equipment",
                         "concrete_delivery": "supply_source"}
    qualified_pools = indexed(qualification["resources"], "pool_id")
    require(set(resources) <= qualified_pools.keys(), "Undeclared engineering resource pool.")
    workforce = inputs.get("workforce")
    for rid, row in resources.items():
        pool = qualified_pools[rid]
        if row.get("unit") == "crew":
            _require_crew_semantics(rid, resources, workforce, rid)
            composition = workforce["crews"][rid]["composition"]
            matches_capacity = row["capacity"] * sum(composition.values()) <= pool["capacity"]["count"]
        else:
            matches_capacity = row["capacity"] == pool["capacity"]["count"]
        require(pool["capacity"]["state"] == "FINITE" and matches_capacity
                and row["kind"] == requirement_kinds[pool["category"]],
                f"Planning resource disagrees with qualified engineering pool {rid}.")
        require(row.get("unit") in KIND_UNITS[row["kind"]],
                f"Resource {rid} unit {row.get('unit')!r} is not a {row['kind']} capacity basis.")
    holds_by_element = {}
    package_elements = indexed(list(packages.values()), "element_global_id")
    for hold in indexed(qualification["holds"], "hold_id").values():
        gid = hold["element_global_id"]
        expected = SUPPORTED_HOLDS.get(hold["hold_type"])
        require(gid in package_elements and expected == (hold["after_event"], hold["before_event"]),
                f"Declared hold {hold['hold_id']} is not represented in the executable constraints.")
        holds_by_element.setdefault(gid, []).append(hold)
    activities, metadata, estimates, members, events = {}, {}, {}, {}, {}
    used = set()
    edges = {}

    def connect(left, right, rule, *, lag=0, basis="elapsed", relation="FS", declared=False, lag_calendar=None):
        left, right = events.get(left, left), events.get(right, right)
        require(relation == "FS" and basis in ("elapsed", "working"), "Unsupported or missing dependency basis.")
        require(lag_calendar is None or (basis == "working" and lag_calendar == "project"),
                "Combined CPM and CP-SAT handoff requires the project calendar for working lags.")
        lag = number(lag, "dependency lag")
        key = left, right
        require(key not in edges or not declared and
                (edges[key]["lag_minutes"], edges[key]["lag_basis"]) == (lag, basis),
                f"Duplicate or conflicting dependency {left} -> {right}.")
        edges.setdefault(key, {"predecessor_id": left, "successor_id": right, "relation": relation,
                               "lag_minutes": lag, "lag_basis": basis, "rule_id": rule,
                               **({"lag_calendar": lag_calendar} if lag_calendar is not None else {})})

    def add(package, key, label, kind, hours, approval_ids, *, quantity=None, unit=None,
            estimate=None, joint_requirements=None, evidence_ref=None):
        require(key not in activities, "Repeated activity identity.")
        record = declarations.get(key)
        require(isinstance(record, dict), f"Missing activity declaration for {key}.")
        used.add(key)
        demand = _resource_demand(record, resources, key)
        require((kind in ("productive", "inspection") and demand)
                or (kind in ("elapsed_hold", "milestone") and not demand), f"Invalid resource kind on {key}.")
        if joint_requirements is not None:
            require(demand == joint_requirements, f"Joint resource evidence differs on {key}.")
        if estimate is not None:
            hours = estimate["productive_hours"]
            approval_ids = [*approval_ids, estimate["reference"]["approval_id"]]
        task, context = _activity_plan(key, label, kind, package, approval_ids, hours * 60, demand,
                                       evidence_ref or record["evidence_ref"],
                                       estimate["reference_cost_eur"] if estimate else None)
        activities[key], metadata[key] = task, context
        members[package["id"]].append(key)
        if quantity is not None:
            estimates[key] = {**(estimate or {}), "quantity": quantity, "unit": unit,
                              "input_state": "hypothetical_fixture", "assumption_ref": task["evidence_ref"],
                              "quantity_ids": [task["evidence_ref"]]}

    for package in packages.values():
        gid, pid = package["element_global_id"], package["id"]
        require(package["source_sha256"] == qualification["source_sha256"]
                and package["construction_method"] == "cast_in_place"
                and package["specification_id"] == spec["specification_id"]
                and package["method_provenance"]["approval_state"] == "PENDING",
                f"Missing qualified method or specification for {gid}.")
        mine = indexed(package["activities"], "operation")
        require(mine.keys() == EVENTS.keys(), f"Unexpected work scope for {gid}.")
        members[pid] = []
        keys = {event: mine[op]["id"] for op, event in EVENTS.items()}
        keys.update({name: stable_id(pid, "production", name) for name in ("INSPECTION", "RELEASE")})
        events.update({f"{gid}:{event}": key for event, key in keys.items()})
        values = package["formwork"][inputs["formwork_scenario"]]
        area = _value(values["standard_formwork_m2"], "formwork area")
        ends = values["temporary_stop_end_m2"]
        require(ends["state"] == "PROVIDED", f"Missing stop-end area for {gid}.")
        stop_area = number(ends["value"], "stop-end area")
        bundled = [row for row in qualification["stop_end_bundles"] if row["element_global_id"] == gid]
        require(not stop_area or len(bundled) == 1, f"Missing bundled stop-end ownership for {gid}.")
        holds = holds_by_element.get(gid, [])
        strip = [row for row in holds if row["hold_type"] == "strip"]
        require(len(strip) <= 1, f"Conflicting STRIP declarations for {gid}.")
        direction = physical.get(gid)
        supplied_strip = [row for row in strip if row.get("duration_hours")
                          and row["duration_hours"]["state"] == "PROVIDED"]
        require(bool(supplied_strip) != bool(direction), f"Specify one STRIP basis for {gid}.")
        # STRIP-F2: FORM and STRIP consume one formed area, including the declared staged addition.
        formed = production_area(gid, area, stop_area, inputs.get("staged_formwork_additions"), direction or None)
        if direction:
            require(direction.get("unit") == "m2/crew_h", f"STRIP productivity lacks a matching unit for {gid}.")
            proof = direction.get("provenance", {})
            require(proof.get("approval_state") == "PENDING"
                    and proof.get("input_state") == "hypothetical_fixture" and proof.get("evidence_ref"),
                    f"Missing STRIP productivity provenance for {gid}.")
            pool = direction.get("crew_pool_id")
            demand = declarations.get(keys["STRIP"], {}).get("resources", {})
            require(pool in qualified_pools and qualified_pools[pool]["category"] == "crew"
                    and demand.get(pool) == 1,
                    f"STRIP productivity requires one declared crew on {gid}.")
            _require_crew_semantics(pool, resources, inputs.get("workforce"), gid)
            strip_hours = formed / number(direction["value"], "STRIP productivity", positive=True)
        else:
            strip_hours = _value(supplied_strip[0]["duration_hours"], "physical STRIP hours")
        work = {"form": formed, "strip": formed,
                "rebar": _value(package["reinforcement"]["total_kg"], "reinforcement quantity"),
                "place": number(package["geometry_volume_m3"], "qualified concrete volume", positive=True)}
        for operation, quantity in work.items():
            activity = mine[operation]
            key = activity["id"]
            declaration = declarations.get(key)
            require(isinstance(declaration, dict), f"Missing productive declaration for {key}.")
            _resource_demand(declaration, resources, key)
            minimum = strip_hours if operation == "strip" else 0
            estimate = _productive(activity, declaration, refs, quantity, activity["unit"], minimum=minimum,
                                   selected_code=inputs["concrete_catalogue"].get(package["family"])
                                   if operation == "place" else None, resources=resources, workforce=workforce)
            require(operation != "place" or inputs["concrete_catalogue"].get(package["family"]),
                    "Missing engineering-selected concrete catalogue code.")
            add(package, key, activity["work_item"], "productive", 0, activity["pending_approval_ids"],
                quantity=quantity, unit=activity["unit"], estimate=estimate)
        cure = _hold(holds, "elapsed_time_placeholder", gid)
        inspection = _hold(holds, "inspection", gid)
        require(inspection["hours_basis"] and inspection["hours_basis"]["value"] == "inspector_working_time"
                and inspection.get("criterion") and inspection["criterion"]["state"] == "PROVIDED",
                f"Missing inspection criterion or inspector working time for {gid}.")
        require((inspection["after_event"], inspection["before_event"]) == ("FORM", "POUR")
                and (cure["after_event"], cure["before_event"]) == ("POUR", "RELEASE"),
                f"Unrecognized inspection or release ordering for {gid}.")
        add(package, keys["INSPECTION"], "INSPECTION", "inspection",
            _value(inspection["duration_hours"], "inspection hours"), package["pending_approval_ids"])
        add(package, keys["CURE"], mine["cure"]["work_item"], "elapsed_hold",
            _value(cure["duration_hours"], "release hold hours", allow_placeholder=True), mine["cure"]["pending_approval_ids"])
        add(package, keys["RELEASE"], "RELEASE", "milestone", 0, package["pending_approval_ids"])
        for left, right in (("FORM", "INSPECTION"), ("REBAR", "INSPECTION"), ("INSPECTION", "POUR"),
                            ("POUR", "CURE"), ("CURE", "RELEASE"), ("RELEASE", "STRIP")):
            connect(keys[left], keys[right], "PRODUCTION-HOLD")
    require(set(physical) <= {row["element_global_id"] for row in packages.values()}, "Unknown STRIP applicability.")

    for row in qualification["dependencies"]:
        if row["state"] != "conditional":
            connect(row["predecessor_id"], row["successor_id"], row["rule_id"], relation=row["relation"])
    for row in qualification["dependency_events"]:
        connect(row["predecessor"], row["successor"], row["relationship_id"], lag=row["lag_minutes"],
                basis=row["lag_basis"], relation=row["relation"], declared=True, lag_calendar=row.get("lag_calendar"))
    for row in inputs.get("dependencies", []):
        connect(row["predecessor"], row["successor"], row["rule_id"], lag=row["lag_minutes"],
                basis=row["lag_basis"], relation=row["relation"], declared=True, lag_calendar=row.get("lag_calendar"))

    exposure = inputs.get("joint_surface_exposure")
    joint_edges = []
    for row in joints["activities"]:
        package, key = packages[row["package_id"]], row["id"]
        dependency = row.get("dependencies")
        require(isinstance(exposure, dict), "Physical access information missing for joint preparation.")
        interface = row["interface_id"]
        declaration = exposure.get(interface)
        after = (dependency or {}).get("after")
        check_access(interface, after, declaration)
        expected = exposure_requirement(declaration.get("face_category"), after["element_global_id"])
        require(declaration["event"] == expected["event"], f"Physical access contradicts the registered face category for {interface}.")
        check_access(interface, after, expected)
        before = dependency["before"]
        first = f"{after['element_global_id']}:{after['event']}"
        last = f"{before['element_global_id']}:{before['event']}"
        inspection_key = row["inspection_activity_id"]
        joint_edges.extend([(first, key, "FS"), (key, inspection_key, "FS"), (inspection_key, last, "FS")])
        quantity, unit = row["quantity"]["value"], row["quantity"]["unit"]
        require(unit == "m2", "Joint requires a measured area.")
        effort = row["effort"]
        demand = {entry["pool_id"]: entry["units"] for entry in row["resource_requirements"]}
        require(sum(units for rid, units in demand.items() if resources[rid]["unit"] == "crew") == 1,
                f"Joint preparation requires one declared crew for {key}.")
        hours = effort["value"] if effort["basis"] == "explicit_effort" else quantity / effort["value"]
        declaration = declarations.get(key)
        require(isinstance(declaration, dict), f"Missing joint declaration for {key}.")
        _resource_demand(declaration, resources, key)
        estimate = _productive({"id": key, "work_item": "JOINT-PREPARATION", "operation": "joint"},
                               declaration, refs, quantity, unit, minimum=hours, resources=resources, workforce=workforce)
        add(package, key, "JOINT-PREPARATION", "productive", hours, package["pending_approval_ids"],
            quantity=quantity, unit=unit, estimate=estimate, joint_requirements=demand,
            evidence_ref=row["provenance"]["evidence_ref"])
        inspection = row["inspection"]
        inspection_declaration = declarations.get(row["inspection_activity_id"], {})
        add(package, row["inspection_activity_id"], "JOINT-INSPECTION", "inspection",
            number(inspection_declaration.get("duration_hours"), "joint inspection hours", positive=True),
            package["pending_approval_ids"], evidence_ref=inspection["evidence_ref"])
    supplied_joint_edges = [(r["predecessor"], r["successor"], r["relation"]) for r in joints["dependencies"]]
    require(sorted(supplied_joint_edges) == sorted(joint_edges), "Executable joint dependencies contradict the registered bounds.")
    for left, right, relation in joint_edges:
        connect(left, right, "JOINT", relation=relation, declared=True)
    require(used == declarations.keys(), "Activity declarations include unknown identities.")
    require(not dependency_issues(activities, [{**row, "state": "proposed"} for row in edges.values()]),
            "Missing endpoint or cyclic dependency.")
    return {"activities": list(activities.values()), "metadata": metadata, "estimates": estimates,
            "dependencies": list(edges.values()), "reference_sha256": ref_digest, "events": events,
            "packages": [{"id": key, "family": package["family"], "activity_ids": members[key],
                          "global_ids": [package["element_global_id"]], "storey_id": package["pmi_storey_id"],
                          "requires_props": package["requires_props"]}
                         for key, package in packages.items()]}


class _PublicationReceipt:
    """An in-process capability issued after validation of a synthetic result."""


_publications = WeakKeyDictionary()


def verify_publication_registration(registration, source_sha, qualification, approvals, schedule):
    qualification_sha = verify_registered_qualification(source_sha, qualification)
    registered = _check_approval_binding(approvals, qualification)
    require(isinstance(registration, _PublicationReceipt)
            and _publications.get(registration) == (source_sha, qualification_sha, document_digest(schedule)),
            "Publication requires a live receipt matching the validated synthetic schedule.")
    require(schedule["pending_approvals"] == registered, "Schedule approval metadata differs from the register.")


def schedule_registered_synthetic(source, qualification, inputs, references, *, trusted_fixture_digests,
                                  pending_approvals, planning_python, time_limit=10, issue_publication_receipt=False):
    """Run only on a separately registered synthetic IFC while D13 remains active."""
    digest = sha256(Path(source).read_bytes()).hexdigest()
    require(digest not in ACTUAL_S4 and digest in REGISTERED_SYNTHETIC_FIXTURES
            and digest in trusted_fixture_digests and digest == qualification.get("source_sha256"),
            "D13: source is outside the registered synthetic execution scope.")
    require(Path(planning_python).resolve() == (ROOT / ".venv-planning/Scripts/python.exe").resolve(),
            "Use the installed PMI planning interpreter for registered execution.")
    approvals = _check_approval_binding(pending_approvals, qualification)
    qualification_sha = verify_registered_qualification(digest, qualification)
    exposure = inputs.get("joint_surface_exposure")
    require(document_digest(exposure) == REGISTERED_SYNTHETIC_EXPOSURE_SHA256,
            "Joint exposure differs from registered source-bound evidence.")
    compiled = _compile_packages(qualification, inputs, references)
    _check_approval_references(compiled["activities"], {row["approval_id"] for row in approvals})
    edges = compiled["dependencies"]
    resources = inputs["resources"]
    calendar = inputs["calendar"]
    tick = calendar["tick_minutes"]
    tasks = compiled["activities"]
    require(all(resources[rid]["kind"] != "reusable_asset"
                for task in tasks for rid in task["resources"]), "Reusable assets require interval reservations.")
    cpm_input = [{**task, **compiled["metadata"][task["id"]]} for task in tasks]
    reservations = inputs["reservations"]
    _check_reservations(compiled, qualification, reservations, resources)
    baseline = calculate(cpm_input, edges, calendar, start=inputs["project_start"], horizon=inputs["horizon_end"],
                         tick=tick, capacities={key: row["capacity"] for key, row in resources.items()},
                         deadlines=inputs.get("deadlines"))
    cost = sum(row.get("reference_cost_eur", 0) for row in tasks)
    problem = {"scope": SCOPE, "timezone": calendar["timezone"], "tick_minutes": tick,
               "project_start": inputs["project_start"], "horizon_end": inputs["horizon_end"],
               "project_calendar": calendar, "resources": resources, "activities": tasks,
               "dependencies": [{"predecessor": row["predecessor_id"], "successor": row["successor_id"],
                                  "relation": "FS", "lag_basis": row["lag_basis"], "lag_minutes": row["lag_minutes"],
                                  "rule_id": row["rule_id"], **({"lag_calendar": row["lag_calendar"]}
                                  if "lag_calendar" in row else {})} for row in edges],
               "reservations": reservations, "deadlines": [{"activity": key, "latest_finish": value}
                               for key, value in (inputs.get("deadlines") or {}).items()],
               "cost": {"currency": "EUR", "total_direct_reference_eur": cost}}
    optimized = _planning_worker(problem, approvals, planning_python, time_limit)
    report = {"estimation": compiled, "cpm": baseline, "cp_sat": optimized, "schedule": None,
              "source_sha256": digest, "scope": SCOPE, **publication_status(optimized)}
    if not optimized["validated"] or optimized["schedule_scope"] != "complete_project":
        return report
    require(isclose(sum(row.get("reference_cost_eur", 0) for row in optimized["activities"]), cost),
            "Optimization cost differs from the compiled estimate.")
    baseline.update(model_version_id=stable_id(digest, qualification["version"]), source_sha256=digest,
                    packages=compiled["packages"], dependencies=edges)
    schedule = schedule_result(optimized=optimized, baseline=baseline, engineering=compiled["estimates"],
                               activity_metadata=compiled["metadata"],
                               provenance={"reference_sha256": compiled["reference_sha256"],
                                           "qualification_sha256": qualification_sha,
                                           "scope": SCOPE})
    schedule["capacity_checks"] = optimized["capacity_checks"]
    require((schedule.get("proof") or {}).get("status") == optimized.get("status"),
            "Schedule proof status differs from the solver result.")
    if report["renderer_publication"] == "ELIGIBLE":
        zone = ZoneInfo(calendar["timezone"])
        anchor = parse_minute(inputs["project_start"], zone, tick)
        finishes = [parse_minute(row["finish"], zone) for row in optimized["activities"]]
        require(finishes and max(finishes) - anchor == optimized["objective_minutes"]
                and optimized["completion_local"] == display(max(finishes), zone),
                "Solver objective differs from the verified activity timestamps.")
        schedule["proof"]["objective_minutes"] = optimized["objective_minutes"]
        schedule["evidence"]["project_start"] = display(anchor, zone)
        report["schedule"] = schedule
        if issue_publication_receipt:
            receipt = _PublicationReceipt()
            _publications[receipt] = digest, qualification_sha, document_digest(schedule)
            report["publication_receipt"] = receipt
    else:
        report["internal_schedule"] = schedule
    return report


def _check_reservations(compiled, qualification, reservations, resources):
    events = compiled["events"]
    by_package = {p["global_ids"][0]: p for p in compiled["packages"]}
    bundled = {row["element_global_id"]: row["owner_pool_id"]
               for row in qualification["stop_end_bundles"]}
    coverage = {}
    for row in reservations:
        rid = row["resource_id"]
        require(rid in resources and resources[rid]["kind"] == "reusable_asset", "Unknown physical resource pool.")
        for gid in row["element_ids"]:
            require(gid in by_package, "Reservation has an unknown element.")
            start, strip = (events[f"{gid}:{event}"] for event in ("FORM", "STRIP"))
            required = {"kind": "activity_finish", "activity_id": strip}
            require(row["start_event"] == {"kind": "activity_start", "activity_id": start}
                    and required in row["release_condition"]["all_of"]
                    and {start, strip} <= set(row["covers_activities"]),
                    f"Physical reservation could release before STRIP for {gid}.")
            reserved = coverage.setdefault(gid, set())
            require(rid not in reserved, f"Repeated reservation for {gid} in {rid}.")
            reserved.add(rid)
            require(type(row.get("quantity")) is int and row["quantity"] >= 1, f"Invalid reservation quantity for {gid}.")
            if bundled.get(gid) == rid:
                require(row["quantity"] == 1 and row["element_ids"] == [gid],
                        f"Bundled stop-end owner {rid} must reserve exactly one set for {gid}.")
    pools = {row["pool_id"]: row["category"] for row in qualification["resources"]}
    for gid, package in by_package.items():
        selected = coverage.get(gid, set())
        formwork = {rid for rid in selected if pools[rid] == "formwork_sets"}
        require(formwork, f"Missing formwork reservation for {gid}.")
        if gid in bundled:
            require(formwork == {bundled[gid]} and all(pools[rid] != "stop_end_sets" for rid in selected),
                    f"Bundled stop-ends must be covered by their owning formwork set for {gid}.")
        if package["requires_props"]:
            require(any(pools[rid] == "props" for rid in selected), f"Missing prop reservation for {gid}.")


def _planning_worker(problem, pending_approvals, interpreter, time_limit):
    # The worker independently reads the pinned registers. The supplied rows are used for output validation.
    require({row["approval_id"]: row for row in pending_approvals} == registered_approvals(),
            "Planning approvals differ from registered evidence.")
    request = {"problem": problem, "time_limit": time_limit}
    command = [
        str(Path(interpreter).resolve()), "-B", "-c",
        "import json,sys; from pmi_core.optimization import ControlledRegistry, solve; "
        "from pmi_core.construction.production_handoff import registered_approvals; "
        "req=json.load(sys.stdin); registry=ControlledRegistry(tuple(registered_approvals().values())); "
        "json.dump(solve(req['problem'], registry=registry, time_limit=req['time_limit']), sys.stdout, allow_nan=False)",
    ]
    result = subprocess.run(command, input=json.dumps(request, allow_nan=False), capture_output=True,
                            encoding="utf-8", cwd=Path(__file__).resolve().parents[2], check=False)
    if result.returncode:
        raise RuntimeError(f"Planning worker failed: {result.stderr.strip()}")
    output = json.loads(result.stdout)
    require(output.get("pending_approvals") in (None, pending_approvals), "Solver returned contradictory approval evidence.")
    return output
