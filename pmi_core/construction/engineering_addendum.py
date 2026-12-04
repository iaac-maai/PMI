"""Apply an evidence-bound engineering addendum as a separate, non-executable layer."""

from copy import deepcopy
from hashlib import sha256
import json

from pmi_core.construction import catalogue_registry as catalogue
from pmi_core.construction import engineering_input as core
from pmi_core.construction import joint_preparation as joint
from pmi_core.construction import workforce as crews

VERSION = "pmi-s4-engineering-addendum-response/1"
# /2 is a strict superset of /1: every /1 document is valid as /2 after changing contract_version.
VERSION_2 = "pmi-s4-engineering-addendum-response/2"
SUPPORTED = (VERSION, VERSION_2)
OPERATING_FIELDS = {VERSION: ("curing_conditions", "release_criterion", "supply", "staged_supply"),
                    VERSION_2: ("curing_conditions", "release_criterion", "supply", "staged_supply",
                                "restart_policy")}
RESTART_KEYS = ("max_segments", "min_segment_minutes", "restart_overhead_minutes", "retention_during_gap",
                "same_mode_on_restart", "voluntary_pause", "cold_joint_authorization_ref")
ELEMENT_FIELDS = {"specification_id", "inspection", "strip"}
JOINT_FIELDS = {"quantity", "method", "effort", "inspection", "dependencies", "resource_requirements",
                "owner_element_global_id"}


def document_digest(document):
    data = json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256(data.encode("utf-8")).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _object(raw, required, optional=()):
    _require(isinstance(raw, dict) and set(required) <= raw.keys() <= set(required) | set(optional),
             f"Invalid addendum fields; expected {', '.join(required)}")
    return raw


def _provenance(raw):
    context = core._Ctx()
    core._provenance(context, raw, "provenance")
    _require(not context.issues, "Addendum provenance must identify a dated hypothetical PENDING declaration")


def _typed(value, path, check):
    context = core._Ctx()
    check(context, value, path)
    _require(not context.issues, f"Invalid value: {path}")


def _declared(value, provenance):
    return {"state": "PROVIDED", "value": deepcopy(value), "label": "HYPOTHETICAL",
            "provenance": deepcopy(provenance)}


def apply_addendum(base, addendum):
    """Project validated declarations over detached candidates and return an ordered change ledger."""
    _require(isinstance(addendum, dict) and addendum.get("contract_version") in SUPPORTED,
             "Unsupported addendum version")
    contract = addendum["contract_version"]
    _object(addendum, ("contract_version", "workbook_sha256", "bindings", "element_declarations"),
            ("shared_specification", "links", "joints", "operating_inputs", "joint_rules", "link_rules")
            + (("workforce",) if contract == VERSION_2 else ()))
    _require(addendum["workbook_sha256"] == base["workbook_sha256"], "Workbook digest mismatch")
    bindings = addendum["bindings"]
    candidates = base["candidates"]
    _require(isinstance(bindings, dict) and bindings and bindings.keys() <= candidates.keys(),
             "Unknown or missing version binding")
    updated = {}
    for version, binding in sorted(bindings.items()):
        _object(binding, ("source_sha256", "candidate_sha256"))
        row = candidates[version]
        configuration = row["configuration"]
        _require(set(configuration["versions"]) == {version}, "Candidate is not bound to exactly one version")
        _require(binding["source_sha256"] == configuration["versions"][version]["source_sha256"],
                 f"IFC source mismatch: {version}")
        _require(binding["candidate_sha256"] == document_digest(configuration), f"Candidate digest mismatch: {version}")
        updated[version] = deepcopy(row)
        updated[version]["intake"].setdefault("accepted_addendum_inputs", {})
    ledger = {}

    def write(version, path, target, key, value, *, placeholder=False):
        if value is None:
            return
        address = (version, path)
        old = target.get(key)
        if address in ledger:
            _require(ledger[address]["after"] == value, f"Conflicting declarations: {version}.{path}")
            return
        replaceable = old is None or (isinstance(old, dict) and (
            old.get("state") == "MISSING" or (placeholder and old.get("label") == "PLACEHOLDER")))
        _require(replaceable or old == value, f"Conflicts with existing declaration: {version}.{path}")
        if old != value:
            target[key] = deepcopy(value)
            ledger[address] = {"version": version, "path": path, "before": deepcopy(old), "after": deepcopy(value)}

    workforce = addendum.get("workforce") or {}
    _require(isinstance(workforce, dict) and workforce.keys() <= updated.keys(), "Unknown workforce version")
    for version, declaration in sorted(workforce.items()):
        if declaration is None:
            continue
        try:
            crews.validate_workforce(declaration)
        except crews.WorkforceError as error:
            raise ValueError(f"Invalid workforce for {version}: {error}") from error
        pools = {p["pool_id"]: p["category"] for p in updated[version]["configuration"]["versions"][version]["resources"]}
        _require(all(pools.get(crew_id) == "crew" for crew_id in declaration["crews"]),
                 f"Workforce crews must be declared crew pools of {version}")
        write(version, "workforce", updated[version]["intake"]["accepted_addendum_inputs"], "workforce", declaration)

    shared = addendum.get("shared_specification")
    if shared is not None:
        _object(shared, ("versions", "value", "provenance"))
        _provenance(shared["provenance"])
        _check_catalogue(shared["value"])
        for version in _versions(shared["versions"], updated):
            write(version, "concrete_specification", updated[version]["configuration"],
                  "concrete_specification", shared["value"])
            if shared["value"] is not None:
                write(version, "shared_specification_provenance",
                      updated[version]["intake"]["accepted_addendum_inputs"],
                      "shared_specification_provenance", shared["provenance"])
    rules = addendum["element_declarations"]
    _require(isinstance(rules, list), "Expected element_declarations list")
    for rule in rules:
        _object(rule, ("versions", "selector", "fields", "provenance"))
        _provenance(rule["provenance"])
        _object(rule["fields"], (), ELEMENT_FIELDS)
        for version in _versions(rule["versions"], updated):
            row = updated[version]
            section = row["configuration"]["versions"][version]
            for gid in _select(section["elements"], rule["selector"]):
                _element_fields(version, row, section, gid, rule, write, contract)

    for kind in ("links", "joints", "operating_inputs"):
        by_version = addendum.get(kind, {})
        _require(isinstance(by_version, dict) and by_version.keys() <= updated.keys(), f"Unknown {kind} version")
        for version, records in sorted(by_version.items()):
            _apply_intake(kind, version, updated[version]["intake"], records, write, contract)
    for kind in ("links", "joints"):
        rules = addendum.get("link_rules" if kind == "links" else "joint_rules", [])
        for version, records in _expand_rules(kind, rules, updated).items():
            _apply_intake(kind, version, updated[version]["intake"], records, write)

    for version, candidate in sorted(updated.items()):
        assessment = core.assess(candidate["configuration"])
        if not assessment.validation.ok:
            raise ValueError(f"Invalid projected core for {version}: {assessment.validation.issues}")
        model = assessment.validation.model.versions[version]
        productivity = candidate["intake"]["accepted_addendum_inputs"].get("strip_productivity", {})
        _require(not any(hold.hold_type == "strip" and hold.element_global_id in productivity
                         and hold.duration_hours is not None and hold.duration_hours.state == "PROVIDED"
                         for hold in model.holds), "Conflicting STRIP hours and productivity")
        _check_declared_joints(candidate["intake"], model)
        candidate["assessment"] = assessment.to_dict()
        candidate["execution_authorized"] = False
    return {"contract_version": "pmi-s4-addendum-change-report/1", "response_contract": contract,
            "addendum_sha256": document_digest(addendum),
            "workbook_sha256": base["workbook_sha256"], "real_project_eligible": False,
            "execution_authorized": False, "candidates": updated,
            "changes": [ledger[key] for key in sorted(ledger)]}


def _versions(values, candidates):
    _require(isinstance(values, list) and values and all(isinstance(v, str) and v in candidates for v in values),
             "Invalid version applicability")
    _require(len(values) == len(set(values)), "Duplicate version applicability")
    return sorted(values)


def _select(elements, selector):
    _require(isinstance(selector, dict) and len(selector) == 1, "Use either global_ids or family")
    if "family" in selector:
        family = selector["family"]
        _require(family in core.FAMILIES, "Unknown family selector")
        ids = [gid for gid, e in elements.items() if e["family"] == family]
    else:
        ids = selector.get("global_ids")
    _require(isinstance(ids, list) and ids and all(isinstance(g, str) and g in elements for g in ids),
             "Unknown or empty element applicability")
    _require(len(ids) == len(set(ids)), "Duplicate element applicability")
    _require(ids, "Element selector has no applicable records")
    return sorted(ids)


def _expand_rules(kind, rules, candidates):
    _require(isinstance(rules, list), f"Expected common {kind} rule list")
    result = {}
    for rule in rules:
        _object(rule, ("targets", "fields", "provenance"), ("orientation",) if kind == "joints" else ())
        targets = rule["targets"]
        _require(isinstance(targets, dict) and targets and targets.keys() <= candidates.keys(),
                 "Common rules must explicitly name qualified versions")
        _provenance(rule["provenance"])
        if kind == "joints":
            _require(rule.get("orientation") in ("horizontal", "vertical"), "Common joint rule needs an orientation")
        else:
            _object(rule["fields"], ("lag_minutes", "lag_basis"))
        for version, identities in sorted(targets.items()):
            _require(isinstance(identities, list) and identities, f"Empty common rule scope for {version}")
            intake = candidates[version]["intake"]
            if kind == "joints":
                known = {row["interface_id"]: row for row in intake.get("joint_preparation", {}).get("interfaces", [])}
                _require(all(isinstance(x, str) and x in known and known[x]["orientation"] == rule["orientation"]
                             for x in identities), f"Unknown joint or orientation conflict for {version}")
                selectors = [{"interface_id": x, "fields": rule["fields"]} for x in sorted(identities)]
            else:
                keys = ("predecessor_global_id", "predecessor_event", "successor_global_id", "successor_event")
                for selector in identities:
                    _object(selector, keys)
                    _require(all(isinstance(x, str) for x in selector.values()), "Invalid common link endpoint")
                selectors = [{**x, **rule["fields"]} for x in sorted(identities, key=lambda row: tuple(row[k] for k in keys))]
            _require(len({document_digest(x) for x in selectors}) == len(selectors),
                     f"Duplicate common {kind} applicability for {version}")
            result.setdefault(version, []).extend({**x, "provenance": rule["provenance"]} for x in selectors)
    return result


def _element_fields(version, row, section, gid, rule, write, contract=VERSION):
    fields = rule["fields"]
    prov = rule["provenance"]
    element = section["elements"][gid]
    sid = fields.get("specification_id")
    if sid is not None:
        _typed(sid, "specification_id", core._declared_text)
        write(version, f"elements.{gid}.specification_id", element, "specification_id", sid)
        write(version, f"element_evidence.{gid}.specification_id",
              row["intake"]["accepted_addendum_inputs"].setdefault("element_evidence", {}).setdefault(gid, {}),
              "specification_id", prov)

    for kind in ("inspection", "strip"):
        declaration = fields.get(kind)
        if declaration is None:
            continue
        allowed = ("hours_basis", "duration", "criterion") if kind == "inspection" else ("duration", "productivity")
        _object(declaration, (), allowed)
        holds = [h for h in section.get("holds", ()) if h["element_global_id"] == gid and h["hold_type"] == kind]
        _require(len(holds) == 1, f"Expected one {kind} hold for {gid}")
        hold = holds[0]
        path = f"holds.{hold['hold_id']}"
        for field in ("hours_basis", "criterion"):
            if declaration.get(field) is not None:
                write(version, f"{path}.{field}", hold, field, _declared(declaration[field], prov))
        if declaration.get("duration") is not None:
            hours = _measure(declaration["duration"], "h")
            write(version, f"{path}.duration_hours", hold, "duration_hours",
                  _declared(hours, prov), placeholder=True)
        if declaration.get("productivity") is not None:
            _require(declaration.get("duration") is None, "Declare either STRIP hours or productivity")
            v2 = contract == VERSION_2
            productivity = _object(declaration["productivity"], ("value", "unit"),
                                   ("area_basis", "crew_pool_id") + (("catalogue_basis",) if v2 else ()))
            bases = ("standard_and_bundled", "standard_bundled_and_staged") if v2 else ("standard_and_bundled",)
            _require(productivity.get("area_basis") in (None, *bases), "Unrecognized STRIP measurement basis")
            if productivity.get("crew_pool_id") is not None:
                pool_id = productivity["crew_pool_id"]
                _require(isinstance(pool_id, str) and any(
                    pool["pool_id"] == pool_id and pool["category"] == "crew" for pool in section.get("resources", [])),
                    "Unknown STRIP crew pool for this version")
            _measure({key: productivity[key] for key in ("value", "unit")}, "m2/crew_h")
            if productivity.get("catalogue_basis") is not None:
                _check_strip_derivation(productivity, row["intake"]["accepted_addendum_inputs"].get("workforce"))
            target = row["intake"]["accepted_addendum_inputs"].setdefault("strip_productivity", {})
            write(version, f"strip_productivity.{gid}", target, gid,
                  {**declaration["productivity"], "provenance": prov})


def _measure(raw, unit):
    _object(raw, ("value", "unit"))
    _require(raw["unit"] == unit, f"Expected {unit}")
    _typed(raw["value"], "value", core._declared_positive)
    return raw["value"]


def _check_catalogue(value):
    """C-F1: a selected or candidate catalogue code must exist and apply; correspondence stays unassumed."""
    if not isinstance(value, dict):
        return
    try:
        selection = value.get("catalogue_selection")
        if isinstance(selection, dict) and selection.get("state") == "PROVIDED":
            catalogue.check_concrete_selection(selection.get("value"))
        for row in value.get("candidates") or []:
            if isinstance(row, dict):
                catalogue.check_use(row.get("code"), "concrete_placement", family=row.get("family"))
    except catalogue.CatalogueError as error:
        raise ValueError(f"Catalogue applicability refused: {error}") from error


def _check_strip_derivation(productivity, workforce):
    """STRIP-F1: a catalogue-derived productivity must reproduce from the preserved coefficients,
    the declared crew composition and the declared working method."""
    basis = _object(productivity["catalogue_basis"], ("code", "coefficients"))
    try:
        item = catalogue.check_use(basis["code"], "formwork_stripping", unit="m2")
    except catalogue.CatalogueError as error:
        raise ValueError(f"Catalogue applicability refused: {error}") from error
    published = {line["child"]: line["yield_per_unit"] for line in item["decomposition"]}
    _require(basis["coefficients"] == published, "STRIP coefficients differ from the catalogue decomposition")
    _require(workforce is not None and productivity.get("crew_pool_id") in workforce.get("crews", {}),
             "STRIP catalogue derivation needs a declared crew composition")
    reference = {"code": basis["code"], "unit": "m2", "source_sha256": catalogue.SOURCE_SHA256,
                 "labour_lines": [{"resource_code": k, "person_hours_per_unit": v, "unit": "m2"}
                                  for k, v in sorted(published.items())]}
    derived = crews.crew_productivity(crews.catalogue_labour_basis(reference), workforce, productivity["crew_pool_id"])
    _require(abs(derived["value"] - productivity["value"]) <= 1e-6 * derived["value"],
             f"STRIP productivity {productivity['value']} differs from the declared derivation {derived['exact']}")


def _restart_policy(value):
    """O-F1 (/2 only): an explicit restart policy; never inferred from concrete supply."""
    state = value.get("state") if isinstance(value, dict) else None
    _require(state in ("NOT_PERMITTED", "PERMITTED"), "Restart policy state must be NOT_PERMITTED or PERMITTED")
    if state == "NOT_PERMITTED":
        _object(value, ("state",), ("evidence_note",))
        return
    _object(value, ("state",) + RESTART_KEYS, ("evidence_note",))
    _require(type(value["max_segments"]) is int and value["max_segments"] >= 2
             and type(value["min_segment_minutes"]) in (int, float) and value["min_segment_minutes"] > 0
             and type(value["restart_overhead_minutes"]) in (int, float) and value["restart_overhead_minutes"] >= 0
             and value["retention_during_gap"] in ("release", "retain") and value["same_mode_on_restart"] is True
             and type(value["voluntary_pause"]) is bool
             and isinstance(value["cold_joint_authorization_ref"], str) and value["cold_joint_authorization_ref"].strip(),
             "Invalid restart policy")


def _apply_intake(kind, version, intake, records, write, contract=VERSION):
    if kind == "operating_inputs":
        values = _object(records, (), OPERATING_FIELDS[contract])
        for key, value in sorted(values.items()):
            if value is None:
                continue
            _object(value, ("value", "provenance"))
            _provenance(value["provenance"])
            if key == "restart_policy":
                _restart_policy(value["value"])
            elif key == "supply":
                supply = _object(value["value"], ("state",), ("throughput",))
                _require(supply["state"] in ("MISSING", "FINITE", "UNCONSTRAINED"), "Invalid supply state")
                if supply["state"] == "FINITE":
                    _measure(supply.get("throughput"), "m3/h")
                else:
                    _require(supply.get("throughput") is None, "Supply throughput is only valid for FINITE")
            else:
                _require(isinstance(value["value"], (str, dict)) and bool(value["value"]),
                         "Expected an explicit operating declaration")
            write(version, f"operating_inputs.{key}", intake["accepted_addendum_inputs"], key, value)
        return

    _require(isinstance(records, list), f"Expected {kind} declaration list")
    if kind == "links":
        identities = ("predecessor_global_id", "predecessor_event", "successor_global_id", "successor_event")
        known = {tuple(row[k] for k in identities): row for row in intake.get("dependency_candidates", [])}
        seen = set()
        for item in records:
            _object(item, (*identities, "lag_minutes", "lag_basis", "provenance"))
            _provenance(item["provenance"])
            key = tuple(item[k] for k in identities)
            _require(all(isinstance(x, str) for x in key) and key in known, "Unknown version-specific dependency")
            _require(key not in seen, "Duplicate dependency declaration")
            seen.add(key)
            lag, basis = item["lag_minutes"], item["lag_basis"]
            context = core._Ctx()
            if lag is not None:
                core._number(context, lag, "lag_minutes", non_negative=True)
            _require(not context.issues and (basis is None or basis in ("elapsed", "working")),
                     "Invalid dependency lag")
            target = "confirmed_declaration" if lag is not None and basis is not None else "partial_declaration"
            other = "partial_declaration" if target == "confirmed_declaration" else "confirmed_declaration"
            recorded = known[key].get(other)
            _require(recorded is None or all(recorded[field] is None or item[field] is None
                                             or recorded[field] == item[field] for field in ("lag_minutes", "lag_basis")),
                     "Conflicting partial and confirmed dependency declaration")
            write(version, f"links.{':'.join(key)}.{target}", known[key], target, item)
    else:
        known = {row["interface_id"]: row for row in intake.get("joint_preparation", {}).get("interfaces", [])}
        for item in records:
            _object(item, ("interface_id", "fields", "provenance"))
            _provenance(item["provenance"])
            identity = item["interface_id"]
            _require(isinstance(identity, str) and identity in known, "Unknown version-specific joint")
            _object(item["fields"], (), JOINT_FIELDS)
            target = known[identity]
            for field, value in sorted(item["fields"].items()):
                if value is not None:
                    write(version, f"joints.{identity}.{field}", target, field, value)
                    write(version, f"joints.{identity}.field_provenance.{field}",
                          target.setdefault("field_provenance", {}), field, item["provenance"])

def _check_declared_joints(intake, version):
    pools = {pool.pool_id: pool for pool in version.resources}
    for row in intake.get("joint_preparation", {}).get("interfaces", []):
        provided = row.get("field_provenance", {})
        if not provided:
            continue
        path = f"joint_preparation.{row['interface_id']}"
        context = core._Ctx()
        for field, validate in (("effort", joint._effort), ("inspection", joint._inspection)):
            if field in provided:
                validate(context, row[field], f"{path}.{field}")
        if "quantity" in provided:
            joint._measure(context, row["quantity"], f"{path}.quantity", "m2")
        if "method" in provided:
            core._text(context, row["method"], f"{path}.method")
        if "dependencies" in provided:
            joint._dependencies(context, row["dependencies"], f"{path}.dependencies", row["element_global_ids"])
        if "owner_element_global_id" in provided:
            owner = row["owner_element_global_id"]
            _require(isinstance(owner, str) and owner in row["element_global_ids"], "Invalid joint owner")
            dependency = row.get("dependencies")
            if isinstance(dependency, dict) and isinstance(dependency.get("before"), dict):
                _require(owner == dependency["before"].get("element_global_id"), "Joint owner differs from successor")
        if "resource_requirements" in provided:
            context.issues.extend(joint.validate_joint_resources(
                row["resource_requirements"], pools, f"{path}.resource_requirements"))
        _require(not context.issues, f"Invalid joint declaration: {context.issues}")
