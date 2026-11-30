"""Executable engineering input contract (T12, research-only, hypothetical_fixture_only).

This module defines, validates and assesses the engineering inputs that the PMI pipeline needs
before a controlled multi-storey run could ever be authorized. It estimates nothing, schedules
nothing and costs nothing (D13), and it never approves anything: every approval stays PENDING.

Rules enforced here (see docs/contracts/engineering_input_contract.md):
- Versions (V1, V2) are separate documents sections, joined only by element GlobalId, never by storey.
- The construction method is an explicit per-element input. A material name such as "C30/37" is a
  strength designation and never supplies, changes or implies the method.
- An unresolved value stays MISSING and is reported as a blocker. Nothing is defaulted or filled.
- Resource capacity has three distinct states: MISSING, an integer count (zero included) and
  UNCONSTRAINED. A synthetic prop-set-per-element abstraction is an explicit opt-in only.
- Support is declared by an engineer. Geometric contact, storey order and elevation never create it.
- Every provided value carries provenance and approval_state == "PENDING".

The module imports only the standard library and pmi_core.construction.resource_lifecycle.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pmi_core.construction.resource_lifecycle import EVENT_NAMES, chain_edges, element_event, find_cycles

CONTRACT_VERSION = "pmi-engineering-input/1"
REPORT_VERSION = "pmi-engineering-input-report/1"
SCOPE = "hypothetical_fixture_only"
INPUT_STATE = "hypothetical_fixture"

TOP_LEVEL_FIELDS = ("contract_version", "scope", "real_project_eligible", "input_state", "project_id",
                    "calendar", "concrete_specification", "sequence_mode", "formwork_scenarios", "versions")
TOP_LEVEL_REQUIRED = ("contract_version", "scope", "real_project_eligible", "input_state", "project_id",
                      "versions")
VERSION_LABELS = ("V1", "V2")
FAMILIES = ("COL", "BEAM", "SLAB")
CONSTRUCTION_METHODS = ("cast_in_place", "precast", "composite")
SEQUENCE_MODES = ("staged_pours", "monolithic_beam_slab")
PACKAGE_SEQUENCES = ("cage_first", "formwork_first")
BOUNDARIES = ("supported_by_relationships", "ground_assumed_not_modelled")
SCENARIO_IDS = ("F-A", "F-B")
EVENTS = ("FORM", "REBAR", "INSPECTION", "POUR", "CURE", "RELEASE", "STRIP")
DEPENDENCY_PREDECESSORS = ("POUR", "RELEASE", "STRIP")
DEPENDENCY_SUCCESSORS = ("FORM",)
LAG_BASES = ("elapsed", "working")
HOLD_TYPES = ("elapsed_time_placeholder", "strength_based_release", "inspection", "strip", "resource_release")
HOURS_BASES = ("inspector_working_time", "elapsed_hold")
CAPACITY_STATES = ("MISSING", "FINITE", "UNCONSTRAINED", "SYNTHETIC_SET_PER_ELEMENT")
RESOURCE_CATEGORIES = ("formwork_sets", "stop_end_sets", "props", "crew", "equipment", "concrete_delivery")
LABELS = ("HYPOTHETICAL", "PLACEHOLDER", "SYNTHETIC_FIXTURE", "CANDIDATE_ONLY")
DECLARED_STATES = ("MISSING", "PROVIDED")
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
CONCRETE_REQUIRED_FIELDS = ("design_code_designation", "consistency", "max_aggregate_mm", "exposure_classes",
                            "strength_correspondence_basis", "curing_method")
HA25_CODES = ("05HHP00003", "05HHJ00003", "05HHL00003")
NAME_CONFLICT = re.compile(r"precast|prefab|masonry|block|steel|timber|aerated", re.I)
GLOBAL_ID = re.compile(r"^[0-3][0-9A-Za-z_$]{21}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CLOCK = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
BCCA_CODE = re.compile(r"^05HH[PJL]\d{5}$")
APPROVAL_ID = re.compile(r"^AP-[A-Z0-9][A-Z0-9-]*$")
INPUT_IDS = {
    "METHOD_MISSING": "UI06", "METHOD_UNSUPPORTED": "UI06", "CONCRETE_FIELD_MISSING": "UI08",
    "ELEMENT_SPECIFICATION_MISSING": "UI08",
    "CATALOGUE_NOT_SELECTED": "UI08", "CONCRETE_SPECIFICATION_MISSING": "UI08",
    "CALENDAR_MISSING": "UI15", "CALENDAR_HOLIDAYS_NOT_DECLARED": "UI15",
    "FORMWORK_SCENARIO_MISSING": "UI10", "FORMWORK_QUANTITY_MISSING": "UI11",
    "REINFORCEMENT_MISSING": "UI09", "STRENGTH_CRITERION_MISSING": "UI13", "HOLD_MISSING": "UI12",
    "HOLD_DURATION_MISSING": "UI12", "INSPECTION_BASIS_MISSING": "UI17",
    "RESOURCE_CAPACITY_MISSING": "UI14", "RESOURCE_CAPACITY_ZERO_WITH_DEMAND": "UI14",
}


@dataclass(frozen=True)
class Issue:
    code: str
    path: str
    message: str


@dataclass(frozen=True)
class Blocker:
    code: str
    path: str
    message: str
    input_id: str | None = None


@dataclass(frozen=True)
class Provenance:
    declared_by: str
    declared_on: str
    evidence_ref: str
    input_state: str
    approval_state: str
    approval_ids: tuple = ()


@dataclass(frozen=True)
class Declared:
    state: str  # MISSING | PROVIDED | INVALID
    value: object = None
    label: str | None = None
    provenance: Provenance | None = None
    reason: str | None = None


@dataclass(frozen=True)
class Capacity:
    state: str
    count: int | None = None
    label: str | None = None
    provenance: Provenance | None = None
    synthetic_option: bool = False
    element_sets: tuple = ()


@dataclass(frozen=True)
class ResourcePoolInput:
    pool_id: str
    category: str
    capacity: Capacity


@dataclass(frozen=True)
class Calendar:
    timezone: str
    start_date: str
    working_days: tuple
    working_windows: tuple
    holidays: tuple | None
    hypothetical: bool
    provenance: Provenance | None

    @property
    def working_minutes_per_day(self):
        return sum(_minutes(w["end"]) - _minutes(w["start"]) for w in self.working_windows)


@dataclass(frozen=True)
class Candidate:
    code: str
    designation: str
    family: str | None
    status: str
    equivalence_to_strength_designation: str
    provenance: Provenance | None


@dataclass(frozen=True)
class ConcreteSpecification:
    specification_id: str
    strength_designation: str
    design_code_designation: Declared
    consistency: Declared
    max_aggregate_mm: Declared
    exposure_classes: Declared
    strength_correspondence_basis: Declared
    curing_method: Declared
    catalogue_selection: Declared
    candidates: tuple


@dataclass(frozen=True)
class FormworkScenario:
    scenario_id: str
    primary: bool
    description: str


@dataclass(frozen=True)
class FormworkQuantity:
    standard_formwork_m2: Declared
    temporary_stop_end_m2: Declared


@dataclass(frozen=True)
class Reinforcement:
    total_kg: Declared
    boq_ref: str | None
    items: tuple
    synthetic_fixture: bool


@dataclass(frozen=True)
class ElementInput:
    global_id: str
    storey_global_id: str
    family: str
    material_name: str
    construction_method: Declared
    specification_id: str | None
    support_boundary: Declared
    package_sequence: Declared
    requires_props: Declared
    formwork: dict
    reinforcement: Reinforcement | None


@dataclass(frozen=True)
class Storey:
    storey_global_id: str
    name: str
    elevation_m: float


@dataclass(frozen=True)
class Dependency:
    predecessor_event: str
    successor_event: str
    relation: str
    lag_minutes: float
    lag_basis: str


@dataclass(frozen=True)
class SupportRelationship:
    relationship_id: str
    supporting_global_id: str
    supported_global_id: str
    support_basis: str
    dependency: Dependency | None
    contact_evidence_ref: tuple
    provenance: Provenance | None


@dataclass(frozen=True)
class ContactEvidence:
    element_a: str
    element_b: str
    plane: str
    area_m2: float
    geometric_contact_only: bool
    status: str


@dataclass(frozen=True)
class Hold:
    hold_id: str
    hold_type: str
    element_global_id: str
    after_event: str
    before_event: str
    duration_hours: Declared | None
    criterion: Declared | None
    hours_basis: Declared | None
    resource_pool_id: str | None


@dataclass(frozen=True)
class StopEndBundle:
    element_global_id: str
    owner_pool_id: str
    provenance: Provenance | None


@dataclass(frozen=True)
class VersionInput:
    label: str
    source_sha256: str
    storeys: tuple
    elements: dict
    support_relationships: tuple
    contact_evidence: tuple
    holds: tuple
    resources: tuple
    stop_end_bundles: tuple = ()


@dataclass(frozen=True)
class EngineeringInput:
    project_id: str
    calendar: Calendar | None
    concrete_specification: ConcreteSpecification | None
    sequence_mode: Declared
    formwork_scenarios: tuple
    versions: dict


@dataclass(frozen=True)
class MethodRouting:
    candidate: bool
    method: str | None
    routing_rule_id: str | None
    evidence_rule_id: str
    strength_designation: str
    pending_approval_ids: tuple
    blockers: tuple


@dataclass
class ValidationResult:
    model: EngineeringInput | None
    issues: list

    @property
    def ok(self):
        return not self.issues


@dataclass
class Assessment:
    validation: ValidationResult
    blockers: list

    @property
    def ready(self):
        return self.validation.ok and not self.blockers

    def to_dict(self):
        register = [{"code": b.code, "path": b.path, "input_id": b.input_id, "message": b.message,
                     "version": _version_of(b.path)} for b in self.blockers]
        return {"report_version": REPORT_VERSION, "scope": SCOPE, "real_project_eligible": False,
                "approval_state": "ALL_PENDING", "ready": self.ready,
                "validation_issues": [vars(i) for i in self.validation.issues],
                "blockers": [vars(b) for b in self.blockers], "missing_input_register": register}


class StoreyJoinRefused(ValueError):
    """Versions are never joined by storey (storey GlobalIds differ between V1 and V2)."""


# ---------------------------------------------------------------- parsing helpers

_ABSENT = object()


class _Ctx:
    def __init__(self):
        self.issues = []

    def add(self, code, path, message):
        self.issues.append(Issue(code, path, message))


def _join(path, key):
    return f"{path}.{key}" if path else str(key)


def _minutes(clock):
    hours, minutes = clock.split(":")
    return int(hours) * 60 + int(minutes)


def _version_of(path):
    match = re.match(r"^versions\.(V\d+)\.", path)
    return match.group(1) if match else None


def _obj(ctx, raw, path, required=(), optional=()):
    if not isinstance(raw, dict):
        ctx.add("INVALID_TYPE", path, "Expected an object.")
        return None
    allowed = set(required) | set(optional)
    for key in sorted(raw, key=str):
        if key not in allowed:
            ctx.add("UNKNOWN_FIELD", _join(path, key), "Field is not part of the contract.")
    for key in required:
        if key not in raw:
            ctx.add("MISSING_FIELD", _join(path, key), "Required field is absent.")
    return raw


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _number(ctx, value, path, *, positive=False, non_negative=False, integer=False):
    if not _is_number(value) or (integer and not isinstance(value, int)):
        ctx.add("INVALID_TYPE", path, "Expected a whole number." if integer else "Expected a number.")
        return False
    if not math.isfinite(value):
        ctx.add("INVALID_VALUE", path, "Number must be finite.")
        return False
    if (positive and value <= 0) or (non_negative and value < 0):
        ctx.add("INVALID_VALUE", path, "Number must be > 0." if positive else "Number must be >= 0.")
        return False
    return True


def _text(ctx, value, path, code="INVALID_VALUE"):
    if not isinstance(value, str) or not value.strip():
        ctx.add(code, path, "Expected a non-empty string.")
        return False
    return True


def _enum(ctx, value, path, allowed):
    if not isinstance(value, str) or value not in allowed:
        ctx.add("INVALID_VALUE", path, f"Expected one of {list(allowed)}.")
        return False
    return True


def _iso_date(ctx, value, path):
    try:
        if not isinstance(value, str) or not DATE.match(value):
            raise ValueError
        date.fromisoformat(value)
    except ValueError:
        ctx.add("INVALID_VALUE", path, "Expected an ISO date YYYY-MM-DD.")
        return False
    return True


def _provenance(ctx, raw, path):
    if raw is _ABSENT or raw is None:
        ctx.add("MISSING_PROVENANCE", path, "Provenance is required for a provided value.")
        return None
    keys = ("declared_by", "declared_on", "evidence_ref", "input_state", "approval_state")
    if _obj(ctx, raw, path, optional=keys + ("approval_ids",)) is None:
        return None
    for key in keys:
        if key not in raw:
            ctx.add("MISSING_PROVENANCE", _join(path, key), "Provenance field is absent.")
    for key in ("declared_by", "evidence_ref"):
        if key in raw:
            _text(ctx, raw[key], _join(path, key), "MISSING_PROVENANCE")
    if "declared_on" in raw:
        _iso_date(ctx, raw["declared_on"], _join(path, "declared_on"))
    if "input_state" in raw and raw["input_state"] != INPUT_STATE:
        ctx.add("NOT_HYPOTHETICAL", _join(path, "input_state"), f"input_state must be {INPUT_STATE}.")
    if "approval_state" in raw and raw["approval_state"] != "PENDING":
        ctx.add("NOT_PENDING", _join(path, "approval_state"), "approval_state must be PENDING.")
    ids = raw.get("approval_ids", [])
    if not isinstance(ids, list) or any(not isinstance(i, str) or not APPROVAL_ID.match(i) for i in ids):
        ctx.add("INVALID_VALUE", _join(path, "approval_ids"), "approval_ids must be a list of AP-... identifiers.")
        ids = []
    return Provenance(*(raw.get(k) for k in keys), approval_ids=tuple(ids))


def _declared(ctx, raw, path, check=None):
    """Parse the MISSING/PROVIDED wrapper. An absent field is MISSING, never a default."""
    if raw is _ABSENT:
        return Declared("MISSING", reason="ABSENT")
    if _obj(ctx, raw, path, required=("state",), optional=("value", "label", "provenance", "reason")) is None:
        return Declared("INVALID")
    state = raw.get("state")
    if state == "MISSING":
        if "value" in raw or "label" in raw:
            ctx.add("MISSING_WITH_VALUE", path, "A MISSING field must not carry a value or label.")
        provenance = _provenance(ctx, raw["provenance"], _join(path, "provenance")) if "provenance" in raw else None
        return Declared("MISSING", provenance=provenance, reason=raw.get("reason"))
    if state != "PROVIDED":
        ctx.add("INVALID_VALUE", _join(path, "state"), f"Expected one of {list(DECLARED_STATES)}.")
        return Declared("INVALID")
    label = raw.get("label")
    if "label" in raw:
        _enum(ctx, label, _join(path, "label"), LABELS)
    provenance = _provenance(ctx, raw.get("provenance", _ABSENT), _join(path, "provenance"))
    value = raw.get("value")
    if value is None:
        ctx.add("PROVIDED_WITHOUT_VALUE", _join(path, "value"), "A PROVIDED field needs a value.")
    elif check:
        check(ctx, value, _join(path, "value"))
    return Declared("PROVIDED", value, label, provenance)


def _declared_enum(allowed):
    return lambda ctx, value, path: _enum(ctx, value, path, allowed)


def _declared_positive(ctx, value, path):
    _number(ctx, value, path, positive=True)


def _declared_non_negative(ctx, value, path):
    _number(ctx, value, path, non_negative=True)


def _declared_text(ctx, value, path):
    _text(ctx, value, path)


def _declared_bool(ctx, value, path):
    if not isinstance(value, bool):
        ctx.add("INVALID_TYPE", path, "Expected true or false.")


def _declared_exposure(ctx, value, path):
    if not isinstance(value, list) or not value or any(not isinstance(v, str) or not v.strip() for v in value):
        ctx.add("INVALID_VALUE", path, "Expected a non-empty list of exposure classes.")


def _declared_selection(ctx, value, path):
    if not isinstance(value, dict) or not value:
        ctx.add("INVALID_VALUE", path, "Expected a mapping of family to BCCA code.")
        return
    for family, code in sorted(value.items(), key=lambda kv: str(kv[0])):
        if family not in FAMILIES or not isinstance(code, str) or not BCCA_CODE.match(code):
            ctx.add("INVALID_VALUE", _join(path, family), "Expected a COL/BEAM/SLAB key and a 05HH[PJL]nnnnn code.")
        elif code in HA25_CODES:
            ctx.add("HA25_SUBSTITUTION_REFUSED", _join(path, family), "HA-25 codes must not be substituted.")


def _declared_criterion(ctx, value, path):
    if not isinstance(value, (dict, str)) or not value:
        ctx.add("INVALID_VALUE", path, "Expected a non-empty criterion.")


# ---------------------------------------------------------------- section parsers

def _parse_calendar(ctx, raw, path):
    if _obj(ctx, raw, path, required=("timezone", "start_date", "working_days", "working_windows",
                                      "hypothetical", "provenance"), optional=("holidays",)) is None:
        return None
    zone = raw.get("timezone")
    if isinstance(zone, str):
        try:
            ZoneInfo(zone)
        except (ZoneInfoNotFoundError, ValueError):
            ctx.add("UNKNOWN_TIMEZONE", _join(path, "timezone"), "Unknown IANA timezone.")
    else:
        ctx.add("INVALID_TYPE", _join(path, "timezone"), "Expected a string.")
    start_ok = "start_date" in raw and _iso_date(ctx, raw["start_date"], _join(path, "start_date"))
    days = raw.get("working_days")
    if not isinstance(days, list) or not days or not all(isinstance(d, str) and d in WEEKDAYS for d in days) \
            or len(set(days)) != len(days):
        ctx.add("INVALID_VALUE", _join(path, "working_days"), f"Expected unique days from {list(WEEKDAYS)}.")
        days = []
    windows = raw.get("working_windows")
    parsed = []
    if not isinstance(windows, list) or not windows:
        ctx.add("INVALID_VALUE", _join(path, "working_windows"), "Expected a non-empty list of windows.")
        windows = []
    for i, window in enumerate(windows):
        wpath = _join(path, f"working_windows[{i}]")
        if _obj(ctx, window, wpath, required=("start", "end")) is None:
            continue
        if not all(isinstance(window.get(k), str) and CLOCK.match(window[k]) for k in ("start", "end") if k in window):
            ctx.add("INVALID_VALUE", wpath, "Expected HH:MM clock times.")
        elif "start" in window and "end" in window:
            parsed.append({"start": window["start"], "end": window["end"]})
    ordered = sorted(parsed, key=lambda w: _minutes(w["start"]))
    for w in ordered:
        if _minutes(w["end"]) <= _minutes(w["start"]):
            ctx.add("INVALID_WINDOW", _join(path, "working_windows"), "A window must end after it starts.")
    for left, right in zip(ordered, ordered[1:]):
        if _minutes(right["start"]) < _minutes(left["end"]):
            ctx.add("INVALID_WINDOW", _join(path, "working_windows"), "Working windows must not overlap.")
    holidays = None
    if "holidays" in raw:
        holidays = raw["holidays"]
        if not isinstance(holidays, list) or not all(_iso_date(ctx, h, _join(path, "holidays")) for h in holidays):
            ctx.add("INVALID_VALUE", _join(path, "holidays"), "Expected a list of ISO dates (may be empty).")
            holidays = None
        else:
            holidays = tuple(holidays)
    if raw.get("hypothetical") is not True:
        ctx.add("NOT_HYPOTHETICAL", _join(path, "hypothetical"), "The calendar must be declared hypothetical.")
    if start_ok and days:
        start = date.fromisoformat(raw["start_date"])
        if WEEKDAYS[start.weekday()] not in days or (holidays and raw["start_date"] in holidays):
            ctx.add("START_NOT_WORKING_DAY", _join(path, "start_date"), "The start date is not a working day.")
    provenance = _provenance(ctx, raw.get("provenance", _ABSENT), _join(path, "provenance")) if "provenance" in raw else None
    return Calendar(raw.get("timezone"), raw.get("start_date"), tuple(days), tuple(ordered), holidays,
                    raw.get("hypothetical") is True, provenance)


def _parse_candidate(ctx, raw, path):
    keys = ("code", "designation", "family", "status", "equivalence_to_strength_designation", "provenance")
    if _obj(ctx, raw, path, required=("code", "designation", "status", "equivalence_to_strength_designation",
                                      "provenance"), optional=("family",)) is None:
        return None
    code, designation = raw.get("code"), raw.get("designation")
    if not isinstance(code, str) or not BCCA_CODE.match(code):
        ctx.add("INVALID_VALUE", _join(path, "code"), "Expected a 05HH[PJL]nnnnn BCCA code.")
    if code in HA25_CODES or (isinstance(designation, str) and designation.upper().startswith("HA-25")):
        ctx.add("HA25_SUBSTITUTION_REFUSED", path, "HA-25 must not be used or substituted for the C30/37 specification.")
    _text(ctx, designation, _join(path, "designation"))
    if "family" in raw:
        _enum(ctx, raw["family"], _join(path, "family"), FAMILIES)
    if raw.get("status") != "CANDIDATE_ONLY":
        ctx.add("INVALID_VALUE", _join(path, "status"), "A catalogue candidate must stay CANDIDATE_ONLY.")
    equivalence = raw.get("equivalence_to_strength_designation")
    if equivalence == "ASSUMED":
        ctx.add("EQUIVALENCE_ASSUMED", _join(path, "equivalence_to_strength_designation"),
                "Equivalence between a catalogue item and the strength designation is never assumed.")
    elif equivalence != "NOT_ASSUMED":
        ctx.add("INVALID_VALUE", _join(path, "equivalence_to_strength_designation"), "Expected NOT_ASSUMED.")
    provenance = _provenance(ctx, raw.get("provenance", _ABSENT), _join(path, "provenance")) if "provenance" in raw else None
    return Candidate(code, designation, raw.get("family"), raw.get("status"), equivalence, provenance)


def _parse_concrete(ctx, raw, path):
    names = CONCRETE_REQUIRED_FIELDS + ("catalogue_selection",)
    if _obj(ctx, raw, path, required=("specification_id", "strength_designation"),
            optional=names + ("candidates",)) is None:
        return None
    _text(ctx, raw.get("specification_id"), _join(path, "specification_id"))
    _text(ctx, raw.get("strength_designation"), _join(path, "strength_designation"))
    checks = {"design_code_designation": _declared_text, "consistency": _declared_text,
              "max_aggregate_mm": _declared_positive, "exposure_classes": _declared_exposure,
              "strength_correspondence_basis": _declared_text, "curing_method": _declared_text,
              "catalogue_selection": _declared_selection}
    fields = {n: _declared(ctx, raw.get(n, _ABSENT), _join(path, n), checks[n]) for n in names}
    candidates = raw.get("candidates", [])
    if not isinstance(candidates, list):
        ctx.add("INVALID_TYPE", _join(path, "candidates"), "Expected a list.")
        candidates = []
    parsed = tuple(c for i, row in enumerate(candidates)
                   if (c := _parse_candidate(ctx, row, _join(path, f"candidates[{i}]"))) is not None)
    return ConcreteSpecification(raw.get("specification_id"), raw.get("strength_designation"),
                                 candidates=parsed, **fields)


def _parse_scenarios(ctx, raw, path):
    if raw is _ABSENT:
        return ()
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list.")
        return ()
    scenarios, seen = [], set()
    for i, row in enumerate(raw):
        rpath = _join(path, f"[{i}]")
        if _obj(ctx, row, rpath, required=("scenario_id", "primary"), optional=("description",)) is None:
            continue
        if _enum(ctx, row.get("scenario_id"), _join(rpath, "scenario_id"), SCENARIO_IDS):
            if row["scenario_id"] in seen:
                ctx.add("DUPLICATE_ID", _join(rpath, "scenario_id"), "Duplicate scenario.")
            seen.add(row["scenario_id"])
        if not isinstance(row.get("primary"), bool):
            ctx.add("INVALID_TYPE", _join(rpath, "primary"), "Expected true or false.")
        scenarios.append(FormworkScenario(row.get("scenario_id"), row.get("primary") is True, row.get("description", "")))
    if scenarios and sum(s.primary for s in scenarios) != 1:
        ctx.add("FORMWORK_PRIMARY_COUNT", path, "Exactly one formwork scenario must be primary.")
    return tuple(scenarios)


def _parse_formwork(ctx, raw, path, scenario_ids):
    if raw is _ABSENT:
        return {}
    if not isinstance(raw, dict):
        ctx.add("INVALID_TYPE", path, "Expected an object keyed by scenario.")
        return {}
    out = {}
    for sid in sorted(raw, key=str):
        spath = _join(path, sid)
        if not _enum(ctx, sid, spath, SCENARIO_IDS) or (scenario_ids and sid not in scenario_ids):
            if sid in SCENARIO_IDS:
                ctx.add("INVALID_VALUE", spath, "Scenario is not declared in formwork_scenarios.")
            continue
        if _obj(ctx, raw[sid], spath, optional=("standard_formwork_m2", "temporary_stop_end_m2")) is None:
            continue
        out[sid] = FormworkQuantity(*(
            _declared(ctx, raw[sid].get(n, _ABSENT), _join(spath, n), _declared_non_negative)
            for n in ("standard_formwork_m2", "temporary_stop_end_m2")))
    return out


def _parse_reinforcement(ctx, raw, path):
    if raw is _ABSENT:
        return None
    if _obj(ctx, raw, path, optional=("total_kg", "boq_ref", "items", "synthetic_fixture")) is None:
        return None
    total = _declared(ctx, raw.get("total_kg", _ABSENT), _join(path, "total_kg"), _declared_positive)
    boq = raw.get("boq_ref")
    if boq is not None:
        _text(ctx, boq, _join(path, "boq_ref"))
    items = raw.get("items", [])
    masses = []
    if not isinstance(items, list):
        ctx.add("INVALID_TYPE", _join(path, "items"), "Expected a list.")
        items = []
    for i, item in enumerate(items):
        ipath = _join(path, f"items[{i}]")
        if _obj(ctx, item, ipath, required=("mark", "mass_kg")) is not None:
            _text(ctx, item.get("mark"), _join(ipath, "mark"))
            if _number(ctx, item.get("mass_kg"), _join(ipath, "mass_kg"), positive=True):
                masses.append(item["mass_kg"])
    if total.state == "PROVIDED" and _is_number(total.value) and masses and len(masses) == len(items) \
            and abs(sum(masses) - total.value) > 1e-6:
        ctx.add("REINFORCEMENT_SUM_MISMATCH", path, "Item masses do not sum to total_kg.")
    synthetic = raw.get("synthetic_fixture", False)
    if not isinstance(synthetic, bool):
        ctx.add("INVALID_TYPE", _join(path, "synthetic_fixture"), "Expected true or false.")
    return Reinforcement(total, boq, tuple(items), synthetic is True)


def _parse_element(ctx, gid, raw, path, storey_ids, scenario_ids):
    if not GLOBAL_ID.match(str(gid)):
        ctx.add("INVALID_GLOBAL_ID", path, "Expected a 22-character IFC GlobalId.")
    names = ("construction_method", "support_boundary", "package_sequence", "requires_props",
             "formwork", "reinforcement", "specification_id")
    if _obj(ctx, raw, path, required=("storey_global_id", "family", "material_name"), optional=names) is None:
        return None
    if raw.get("storey_global_id") not in storey_ids:
        ctx.add("UNKNOWN_STOREY", _join(path, "storey_global_id"), "Storey is not declared for this version.")
    _enum(ctx, raw.get("family"), _join(path, "family"), FAMILIES)
    _text(ctx, raw.get("material_name"), _join(path, "material_name"))
    spec_id = raw.get("specification_id")
    if spec_id is not None:
        _text(ctx, spec_id, _join(path, "specification_id"))
    declared = lambda n, check: _declared(ctx, raw.get(n, _ABSENT), _join(path, n), check)
    method = declared("construction_method", _declared_enum(CONSTRUCTION_METHODS))
    if method.value == "cast_in_place" and isinstance(raw.get("material_name"), str) \
            and NAME_CONFLICT.search(raw["material_name"]):
        ctx.add("METHOD_NAME_CONFLICT", _join(path, "construction_method"),
                "Declared cast_in_place conflicts with the material name.")
    return ElementInput(
        gid, raw.get("storey_global_id"), raw.get("family"), raw.get("material_name"), method, spec_id,
        declared("support_boundary", _declared_enum(BOUNDARIES)),
        declared("package_sequence", _declared_enum(PACKAGE_SEQUENCES)),
        declared("requires_props", _declared_bool),
        _parse_formwork(ctx, raw.get("formwork", _ABSENT), _join(path, "formwork"), scenario_ids),
        _parse_reinforcement(ctx, raw.get("reinforcement", _ABSENT), _join(path, "reinforcement")))


def _parse_capacity(ctx, raw, path, category):
    keys = ("state", "count", "label", "provenance", "reason", "synthetic_option", "element_sets")
    if _obj(ctx, raw, path, required=("state",), optional=keys) is None:
        return Capacity("INVALID")
    state = raw["state"]
    if not _enum(ctx, state, _join(path, "state"), CAPACITY_STATES):
        return Capacity("INVALID")
    count = raw.get("count")
    if "label" in raw:
        _enum(ctx, raw["label"], _join(path, "label"), LABELS)
    if state == "MISSING":
        for key in ("count", "synthetic_option", "element_sets"):
            if key in raw:
                ctx.add("CAPACITY_STATE_CONFLICT", _join(path, key), "A MISSING capacity carries no value.")
        return Capacity("MISSING")
    provenance = _provenance(ctx, raw.get("provenance", _ABSENT), _join(path, "provenance"))
    if state == "FINITE":
        if count is None:
            ctx.add("CAPACITY_STATE_CONFLICT", _join(path, "count"), "A FINITE capacity needs an integer count.")
        else:
            _number(ctx, count, _join(path, "count"), non_negative=True, integer=True)
        return Capacity("FINITE", count, raw.get("label"), provenance)
    if "count" in raw:
        ctx.add("CAPACITY_STATE_CONFLICT", _join(path, "count"), f"A {state} capacity carries no count.")
    if state == "UNCONSTRAINED":
        return Capacity("UNCONSTRAINED", None, raw.get("label"), provenance)
    sets = raw.get("element_sets", {})
    if category != "props" or raw.get("synthetic_option") is not True or raw.get("label") != "SYNTHETIC_FIXTURE":
        ctx.add("CAPACITY_STATE_CONFLICT", path, "The prop-set abstraction is an opt-in synthetic option for the "
                "props pool only (synthetic_option true, label SYNTHETIC_FIXTURE).")
    if not isinstance(sets, dict) or any(not isinstance(v, str) or not v.strip() for v in sets.values()):
        ctx.add("INVALID_VALUE", _join(path, "element_sets"), "Expected a mapping of element GlobalId to set id.")
        sets = {}
    return Capacity("SYNTHETIC_SET_PER_ELEMENT", None, raw.get("label"), provenance,
                    raw.get("synthetic_option") is True, tuple(sorted(sets.items())))


def _parse_resources(ctx, raw, path):
    if raw is _ABSENT:
        return ()
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list.")
        return ()
    pools, seen = [], set()
    for i, row in enumerate(raw):
        rpath = _join(path, f"[{i}]")
        if _obj(ctx, row, rpath, required=("pool_id", "category", "capacity")) is None:
            continue
        if _text(ctx, row.get("pool_id"), _join(rpath, "pool_id")):
            if row["pool_id"] in seen:
                ctx.add("DUPLICATE_ID", _join(rpath, "pool_id"), "Duplicate pool identifier.")
            seen.add(row["pool_id"])
        _enum(ctx, row.get("category"), _join(rpath, "category"), RESOURCE_CATEGORIES)
        pools.append(ResourcePoolInput(row.get("pool_id"), row.get("category"),
                                       _parse_capacity(ctx, row.get("capacity"), _join(rpath, "capacity"), row.get("category"))))
    return tuple(pools)


def _parse_holds(ctx, raw, path, element_ids, pool_ids):
    if raw is _ABSENT:
        return ()
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list.")
        return ()
    holds, seen = [], set()
    optional = ("duration_hours", "criterion", "hours_basis", "resource_pool_id")
    for i, row in enumerate(raw):
        hpath = _join(path, f"[{i}]")
        if _obj(ctx, row, hpath, required=("hold_id", "hold_type", "element_global_id", "after_event", "before_event"),
                optional=optional) is None:
            continue
        if _text(ctx, row.get("hold_id"), _join(hpath, "hold_id")):
            if row["hold_id"] in seen:
                ctx.add("DUPLICATE_ID", _join(hpath, "hold_id"), "Duplicate hold identifier.")
            seen.add(row["hold_id"])
        kind = row.get("hold_type")
        _enum(ctx, kind, _join(hpath, "hold_type"), HOLD_TYPES)
        if row.get("element_global_id") not in element_ids:
            ctx.add("UNKNOWN_ELEMENT", _join(hpath, "element_global_id"), "Hold refers to an unknown element.")
        for key in ("after_event", "before_event"):
            _enum(ctx, row.get(key), _join(hpath, key), EVENTS)
        duration = criterion = basis = None
        if "duration_hours" in row:
            check = _declared_positive if kind == "elapsed_time_placeholder" else _declared_non_negative
            duration = _declared(ctx, row["duration_hours"], _join(hpath, "duration_hours"), check)
        if "criterion" in row:
            criterion = _declared(ctx, row["criterion"], _join(hpath, "criterion"), _declared_criterion)
        if "hours_basis" in row:
            basis = _declared(ctx, row["hours_basis"], _join(hpath, "hours_basis"), _declared_enum(HOURS_BASES))
        pool = row.get("resource_pool_id")
        if kind == "elapsed_time_placeholder":
            if duration is not None and duration.state == "PROVIDED" and duration.label != "PLACEHOLDER":
                ctx.add("PLACEHOLDER_NOT_LABELLED", _join(hpath, "duration_hours"),
                        "Elapsed-time holds are arbitrary placeholders and must be labelled PLACEHOLDER.")
            if criterion is not None:
                ctx.add("HOLD_TYPE_MISMATCH", _join(hpath, "criterion"), "An elapsed-time hold has no strength criterion.")
        elif kind == "strength_based_release":
            if duration is not None:
                ctx.add("HOLD_TYPE_MISMATCH", _join(hpath, "duration_hours"),
                        "A strength-based release is not an elapsed time; give a criterion, not hours.")
        elif kind == "resource_release":
            if pool is None:
                ctx.add("MISSING_FIELD", _join(hpath, "resource_pool_id"), "A resource_release hold needs a pool.")
        if kind != "resource_release" and pool is not None:
            ctx.add("HOLD_TYPE_MISMATCH", _join(hpath, "resource_pool_id"), "Only resource_release holds name a pool.")
        if pool is not None and pool not in pool_ids:
            ctx.add("UNKNOWN_POOL", _join(hpath, "resource_pool_id"), "Hold refers to an unknown resource pool.")
        if basis is not None and kind != "inspection":
            ctx.add("HOLD_TYPE_MISMATCH", _join(hpath, "hours_basis"), "Only inspection holds state an hours basis.")
        holds.append(Hold(row.get("hold_id"), kind, row.get("element_global_id"), row.get("after_event"),
                          row.get("before_event"), duration, criterion, basis, pool))
    return tuple(holds)


def _parse_dependency(ctx, raw, path):
    keys = ("predecessor_event", "successor_event", "relation", "lag_minutes", "lag_basis")
    if _obj(ctx, raw, path, required=keys) is None:
        return None
    _enum(ctx, raw.get("predecessor_event"), _join(path, "predecessor_event"), DEPENDENCY_PREDECESSORS)
    _enum(ctx, raw.get("successor_event"), _join(path, "successor_event"), DEPENDENCY_SUCCESSORS)
    if "relation" in raw and raw["relation"] != "FS":
        ctx.add("UNSUPPORTED_RELATION", _join(path, "relation"), "Only finish-to-start (FS) is representable.")
    if "lag_minutes" in raw:
        _number(ctx, raw["lag_minutes"], _join(path, "lag_minutes"), non_negative=True)
    if "lag_basis" in raw:
        _enum(ctx, raw["lag_basis"], _join(path, "lag_basis"), LAG_BASES)
    return Dependency(*(raw.get(k) for k in keys))


def _parse_support(ctx, raw, path, element_ids):
    if raw is _ABSENT:
        return ()
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list.")
        return ()
    rows, seen_ids, seen_pairs = [], set(), set()
    for i, row in enumerate(raw):
        rpath = _join(path, f"[{i}]")
        if _obj(ctx, row, rpath, required=("relationship_id", "supporting_global_id", "supported_global_id",
                                            "support_basis", "provenance"),
                optional=("dependency", "contact_evidence_ref")) is None:
            continue
        if _text(ctx, row.get("relationship_id"), _join(rpath, "relationship_id")):
            if row["relationship_id"] in seen_ids:
                ctx.add("DUPLICATE_ID", _join(rpath, "relationship_id"), "Duplicate relationship identifier.")
            seen_ids.add(row["relationship_id"])
        for key in ("supporting_global_id", "supported_global_id"):
            if row.get(key) not in element_ids:
                ctx.add("UNKNOWN_ELEMENT", _join(rpath, key), "Relationship refers to an unknown element.")
        if row.get("supporting_global_id") == row.get("supported_global_id"):
            ctx.add("INVALID_VALUE", rpath, "An element cannot support itself.")
        _text(ctx, row.get("support_basis"), _join(rpath, "support_basis"))
        refs = row.get("contact_evidence_ref", [])
        if not isinstance(refs, list) or any(not isinstance(r, str) for r in refs):
            ctx.add("INVALID_VALUE", _join(rpath, "contact_evidence_ref"), "Expected a list of strings.")
            refs = []
        dependency = _parse_dependency(ctx, row["dependency"], _join(rpath, "dependency")) if "dependency" in row else None
        pair = (row.get("supporting_global_id"), row.get("supported_global_id"),
                dependency.predecessor_event if dependency else None, dependency.successor_event if dependency else None)
        if pair in seen_pairs:
            ctx.add("DUPLICATE_ID", rpath, "Duplicate relationship (same elements and events).")
        seen_pairs.add(pair)
        rows.append(SupportRelationship(row.get("relationship_id"), row.get("supporting_global_id"),
                                        row.get("supported_global_id"), row.get("support_basis"), dependency,
                                        tuple(refs), _provenance(ctx, row.get("provenance", _ABSENT), _join(rpath, "provenance"))))
    return tuple(rows)


def _parse_contacts(ctx, raw, path, element_ids):
    if raw is _ABSENT:
        return ()
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list.")
        return ()
    rows = []
    for i, row in enumerate(raw):
        cpath = _join(path, f"[{i}]")
        keys = ("element_a", "element_b", "plane", "area_m2", "geometric_contact_only", "status")
        if _obj(ctx, row, cpath, required=keys) is None:
            continue
        for key in ("element_a", "element_b"):
            if row.get(key) not in element_ids:
                ctx.add("UNKNOWN_ELEMENT", _join(cpath, key), "Contact refers to an unknown element.")
        _text(ctx, row.get("plane"), _join(cpath, "plane"))
        _number(ctx, row.get("area_m2"), _join(cpath, "area_m2"), non_negative=True)
        if row.get("geometric_contact_only") is not True or row.get("status") != "NOT_A_SUPPORT_LINK":
            ctx.add("CONTACT_IS_NOT_SUPPORT", cpath,
                    "A contact row is geometric evidence only: geometric_contact_only true, status NOT_A_SUPPORT_LINK.")
        rows.append(ContactEvidence(*(row.get(k) for k in keys)))
    return tuple(rows)


def _parse_storeys(ctx, raw, path):
    if not isinstance(raw, list) or not raw:
        ctx.add("INVALID_VALUE", path, "Expected a non-empty list of storeys.")
        return ()
    storeys, seen = [], set()
    for i, row in enumerate(raw):
        spath = _join(path, f"[{i}]")
        if _obj(ctx, row, spath, required=("storey_global_id", "name", "elevation_m")) is None:
            continue
        gid = row.get("storey_global_id")
        if not isinstance(gid, str) or not GLOBAL_ID.match(gid):
            ctx.add("INVALID_GLOBAL_ID", _join(spath, "storey_global_id"), "Expected a 22-character IFC GlobalId.")
        if gid in seen:
            ctx.add("DUPLICATE_ID", _join(spath, "storey_global_id"), "Duplicate storey GlobalId.")
        seen.add(gid)
        _text(ctx, row.get("name"), _join(spath, "name"))
        _number(ctx, row.get("elevation_m"), _join(spath, "elevation_m"))
        storeys.append(Storey(gid, row.get("name"), row.get("elevation_m")))
    return tuple(storeys)


def _version_cycles(elements, relationships):
    edges = [edge for gid in sorted(elements) for edge in chain_edges(gid)]
    edges += list(_dependency_pairs(relationships))
    return find_cycles(edges)


def _dependency_pairs(relationships):
    for rel in relationships:
        if rel.dependency and rel.dependency.predecessor_event in EVENT_NAMES \
                and rel.dependency.successor_event in EVENT_NAMES:
            yield (element_event(rel.supporting_global_id, rel.dependency.predecessor_event),
                   element_event(rel.supported_global_id, rel.dependency.successor_event))


def _parse_stop_end_bundles(ctx, raw, path, elements, resources):
    if not isinstance(raw, list):
        ctx.add("INVALID_TYPE", path, "Expected a list of stop-end bundle declarations.")
        return ()
    formwork_pools = {pool.pool_id for pool in resources if pool.category == "formwork_sets"}
    bundles = {}
    for i, row in enumerate(raw):
        rpath = f"{path}[{i}]"
        if _obj(ctx, row, rpath, required=("element_global_id", "owner_pool_id", "provenance")) is None:
            continue
        gid, owner = row.get("element_global_id"), row.get("owner_pool_id")
        provenance = _provenance(ctx, row.get("provenance", _ABSENT), _join(rpath, "provenance"))
        if not isinstance(gid, str) or gid not in elements:
            ctx.add("UNKNOWN_ELEMENT", _join(rpath, "element_global_id"), "Bundle refers to an unknown element.")
            continue
        if not isinstance(owner, str) or owner not in formwork_pools:
            ctx.add("INVALID_BUNDLE_OWNER", _join(rpath, "owner_pool_id"), "Owner must be a declared formwork pool.")
            continue
        if gid in bundles:
            ctx.add("DUPLICATE_STOP_END_OWNER", rpath, "An element can have only one stop-end owner.")
            continue
        quantities = (row.temporary_stop_end_m2 for row in elements[gid].formwork.values())
        if not any(q.state == "PROVIDED" and _is_number(q.value) and q.value > 0 for q in quantities):
            ctx.add("STOP_END_QUANTITY_REQUIRED", rpath, "Bundle must carry a separately declared positive stop-end area.")
            continue
        bundles[gid] = StopEndBundle(gid, owner, provenance)
    return tuple(bundles.values())


def _parse_version(ctx, label, raw, path, scenario_ids, spec_id):
    if _obj(ctx, raw, path, required=("source_sha256", "storeys", "elements"),
            optional=("support_relationships", "contact_evidence", "holds", "resources", "stop_end_bundles")) is None:
        return None
    sha = raw.get("source_sha256")
    if "source_sha256" in raw and (not isinstance(sha, str) or not SHA256.match(sha)):
        ctx.add("INVALID_VALUE", _join(path, "source_sha256"), "Expected a lower-case SHA-256 hex digest.")
    storeys = _parse_storeys(ctx, raw.get("storeys"), _join(path, "storeys")) if "storeys" in raw else ()
    storey_ids = {s.storey_global_id for s in storeys}
    elements = {}
    raw_elements = raw.get("elements")
    if "elements" in raw and (not isinstance(raw_elements, dict) or not raw_elements):
        ctx.add("INVALID_VALUE", _join(path, "elements"), "Expected a non-empty object keyed by element GlobalId.")
        raw_elements = {}
    for gid in sorted(raw_elements or {}, key=str):
        element = _parse_element(ctx, gid, raw_elements[gid], _join(_join(path, "elements"), gid), storey_ids, scenario_ids)
        if element is not None:
            elements[gid] = element
            if spec_id is not None and element.specification_id is not None and element.specification_id != spec_id:
                ctx.add("UNKNOWN_SPECIFICATION", _join(_join(_join(path, "elements"), gid), "specification_id"),
                        "Element refers to an undeclared concrete specification.")
    ids = set(elements)
    resources = _parse_resources(ctx, raw.get("resources", _ABSENT), _join(path, "resources"))
    holds = _parse_holds(ctx, raw.get("holds", _ABSENT), _join(path, "holds"), ids, {p.pool_id for p in resources})
    relationships = _parse_support(ctx, raw.get("support_relationships", _ABSENT), _join(path, "support_relationships"), ids)
    contacts = _parse_contacts(ctx, raw.get("contact_evidence", _ABSENT), _join(path, "contact_evidence"), ids)
    supported = {r.supported_global_id for r in relationships}
    for gid, element in sorted(elements.items()):
        boundary = element.support_boundary
        epath = _join(_join(path, "elements"), gid)
        if boundary.state == "PROVIDED" and boundary.value == "ground_assumed_not_modelled" and gid in supported:
            ctx.add("SUPPORT_BOUNDARY_CONFLICT", _join(epath, "support_boundary"),
                    "An element declared as bearing on assumed ground is also the supported side of a relationship.")
        if boundary.state == "PROVIDED" and boundary.value == "supported_by_relationships" and gid not in supported:
            ctx.add("SUPPORT_BOUNDARY_CONFLICT", _join(epath, "support_boundary"),
                    "Declared supported_by_relationships but no relationship supports this element.")
    for cycle in _version_cycles(ids, relationships):
        ctx.add("DEPENDENCY_CYCLE", _join(path, "support_relationships"), " -> ".join(cycle))
    for pool in resources:
        if pool.capacity.state == "SYNTHETIC_SET_PER_ELEMENT":
            needed = {g for g, e in elements.items() if e.requires_props.state != "PROVIDED" or e.requires_props.value}
            given = dict(pool.capacity.element_sets)
            if set(given) != needed or len(set(given.values())) != len(given):
                ctx.add("PROP_SET_COVERAGE_INCOMPLETE", _join(_join(path, "resources"), pool.pool_id),
                        "The prop-set abstraction must give every prop-requiring element its own set and nothing else.")
    props = [p for p in resources if p.category == "props"]
    if len(props) > 1 and any(p.capacity.state == "SYNTHETIC_SET_PER_ELEMENT" for p in props):
        ctx.add("DUPLICATE_PROP_COVERAGE", _join(path, "resources"),
                "One opt-in per-element prop pool must own all abstract set allocations.")
    bundles = _parse_stop_end_bundles(ctx, raw.get("stop_end_bundles", []),
                                     _join(path, "stop_end_bundles"), elements, resources)
    return VersionInput(label, sha, storeys, elements, relationships, contacts, holds, resources, bundles)


# ---------------------------------------------------------------- public API

def validate(document):
    """Parse and validate. Returns the typed model (even when partly invalid) and every issue found."""
    ctx = _Ctx()
    if _obj(ctx, document, "", required=TOP_LEVEL_REQUIRED,
            optional=tuple(f for f in TOP_LEVEL_FIELDS if f not in TOP_LEVEL_REQUIRED)) is None:
        return ValidationResult(None, ctx.issues)
    if document.get("contract_version") != CONTRACT_VERSION:
        ctx.add("INVALID_VALUE", "contract_version", f"Expected {CONTRACT_VERSION}.")
    if document.get("scope") != SCOPE:
        ctx.add("NOT_HYPOTHETICAL", "scope", f"scope must be {SCOPE}.")
    if document.get("real_project_eligible") is not False:
        ctx.add("NOT_HYPOTHETICAL", "real_project_eligible", "real_project_eligible must be the boolean false.")
    if document.get("input_state") != INPUT_STATE:
        ctx.add("NOT_HYPOTHETICAL", "input_state", f"input_state must be {INPUT_STATE}.")
    if "project_id" in document:
        _text(ctx, document["project_id"], "project_id")
    calendar = _parse_calendar(ctx, document["calendar"], "calendar") if "calendar" in document else None
    spec = _parse_concrete(ctx, document["concrete_specification"], "concrete_specification") \
        if "concrete_specification" in document else None
    sequence = _declared(ctx, document.get("sequence_mode", _ABSENT), "sequence_mode", _declared_enum(SEQUENCE_MODES))
    scenarios = _parse_scenarios(ctx, document.get("formwork_scenarios", _ABSENT), "formwork_scenarios")
    scenario_ids = {s.scenario_id for s in scenarios}
    versions, raw_versions = {}, document.get("versions")
    if not isinstance(raw_versions, dict) or not raw_versions:
        ctx.add("INVALID_VALUE", "versions", "Expected an object with V1 and/or V2.")
        raw_versions = {}
    for label in sorted(raw_versions, key=str):
        if label not in VERSION_LABELS:
            ctx.add("INVALID_VALUE", _join("versions", label), f"Version label must be one of {list(VERSION_LABELS)}.")
            continue
        version = _parse_version(ctx, label, raw_versions[label], _join("versions", label), scenario_ids,
                                 spec.specification_id if spec else None)
        if version is not None:
            versions[label] = version
    shas = [v.source_sha256 for v in versions.values()]
    if len(set(shas)) != len(shas):
        ctx.add("DUPLICATE_SOURCE_SHA", "versions", "Each version must bind its own source file hash.")
    if spec is not None:
        for label, version in versions.items():
            for gid, element in version.elements.items():
                if element.material_name != spec.strength_designation:
                    ctx.add("STRENGTH_MISMATCH", f"versions.{label}.elements.{gid}.material_name",
                            "The material name must equal the specification strength designation verbatim.")
    model = EngineeringInput(document.get("project_id"), calendar, spec, sequence, scenarios, versions)
    return ValidationResult(model, ctx.issues)


def route_construction_method(element):
    """CR05/CR06 routing from the explicit method only; the material name is never consulted."""
    method = element.construction_method
    strength = element.material_name
    path = f"elements.{element.global_id}.construction_method"
    if method.state == "MISSING":
        blocker = Blocker("METHOD_MISSING", path, "The construction method is an explicit input and is MISSING.", "UI06")
        return MethodRouting(False, None, None, "CR06", strength, (), (blocker,))
    if method.state == "PROVIDED" and method.value == "cast_in_place" and element.family in FAMILIES:
        return MethodRouting(True, "cast_in_place", "CR05", "CR06", strength, ("AP-CR05", "AP-CR06"), ())
    if method.state == "PROVIDED" and method.value in ("precast", "composite"):
        blocker = Blocker("METHOD_UNSUPPORTED", path,
                          f"Method {method.value!r} has no catalogue route; it is not silently re-routed.", "UI06")
        return MethodRouting(False, method.value, None, "CR06", strength, (), (blocker,))
    return MethodRouting(False, None, None, "CR06", strength, (), ())  # invalid input: reported as an issue


def dependency_edges(version):
    """Only the dependencies an engineer declared. Contact, storey order and elevation add nothing."""
    return [{"predecessor": element_event(r.supporting_global_id, r.dependency.predecessor_event),
             "successor": element_event(r.supported_global_id, r.dependency.successor_event),
             "relation": r.dependency.relation, "lag_minutes": r.dependency.lag_minutes,
             "lag_basis": r.dependency.lag_basis, "relationship_id": r.relationship_id}
            for r in version.support_relationships if r.dependency is not None]


def compare_storeys(model):
    """Report storeys by name for display only. Nothing downstream may join on this."""
    labels = sorted(model.versions)
    if not labels:
        return []
    rows = []
    for storey in model.versions[labels[0]].storeys:
        ids, members = {}, {}
        for label in labels:
            match = next((s for s in model.versions[label].storeys if s.name == storey.name), None)
            ids[label] = match.storey_global_id if match else None
            members[label] = sorted(g for g, e in model.versions[label].elements.items()
                                    if match and e.storey_global_id == match.storey_global_id)
        rows.append({"name": storey.name, "storey_global_ids": ids,
                     "global_ids_equal": len({v for v in ids.values()}) == 1 and None not in ids.values(),
                     "element_global_ids": members})
    return rows


def join_versions(model, key="global_id"):
    """Join V1 and V2 by element GlobalId only. Any storey key is refused."""
    if key != "global_id":
        raise StoreyJoinRefused(f"Versions are joined by element GlobalId only, not by {key!r}.")
    joined = {}
    for label, version in sorted(model.versions.items()):
        for gid, element in version.elements.items():
            joined.setdefault(gid, {})[label] = element
    return joined


def readiness(model):
    """Return every unresolved input as a blocker. Nothing is defaulted, inferred or filled."""
    found = []

    def add(code, path, message):
        found.append(Blocker(code, path, message, INPUT_IDS.get(code)))

    if model.calendar is None:
        add("CALENDAR_MISSING", "calendar", "No calendar is declared.")
    elif model.calendar.holidays is None:
        add("CALENDAR_HOLIDAYS_NOT_DECLARED", "calendar.holidays", "Holidays are undeclared (an empty list is a declaration).")
    if model.sequence_mode.state == "MISSING":
        add("SEQUENCE_MODE_MISSING", "sequence_mode", "The sequence mode is not declared.")
    elif model.sequence_mode.value == "monolithic_beam_slab":
        add("SEQUENCE_MODE_NOT_SUPPORTED", "sequence_mode", "Monolithic pours cannot be represented by the FS-only core.")
    spec = model.concrete_specification
    families = {e.family for v in model.versions.values() for e in v.elements.values()}
    if spec is None:
        add("CONCRETE_SPECIFICATION_MISSING", "concrete_specification", "No concrete specification is declared.")
    else:
        for name in CONCRETE_REQUIRED_FIELDS:
            if getattr(spec, name).state == "MISSING":
                add("CONCRETE_FIELD_MISSING", f"concrete_specification.{name}", f"{name} is MISSING and stays MISSING.")
        selection = spec.catalogue_selection
        if selection.state == "MISSING" or (selection.state == "PROVIDED" and isinstance(selection.value, dict)
                                            and not families <= set(selection.value)):
            add("CATALOGUE_NOT_SELECTED", "concrete_specification.catalogue_selection",
                "No catalogue code is selected for every family; a candidate is not a selection.")
    primary = next((s.scenario_id for s in model.formwork_scenarios if s.primary), None)
    if not model.formwork_scenarios:
        add("FORMWORK_SCENARIO_MISSING", "formwork_scenarios", "No formwork scenario is declared.")
    for label, version in sorted(model.versions.items()):
        base = f"versions.{label}"
        _readiness_version(add, base, version, primary)
    return sorted(found, key=lambda b: (b.path, b.code))


def _readiness_version(add, base, version, primary):
    stop_end_demand = props_demand = False
    bundled_stop_ends = {b.element_global_id for b in version.stop_end_bundles}
    for gid, element in sorted(version.elements.items()):
        path = f"{base}.elements.{gid}"
        if element.specification_id is None:
            add("ELEMENT_SPECIFICATION_MISSING", f"{path}.specification_id",
                "The element needs an explicit specification ID.")
        routing = route_construction_method(element)
        for blocker in routing.blockers:
            add(blocker.code, f"{path}.construction_method", blocker.message)
        if element.support_boundary.state == "MISSING":
            add("SUPPORT_BOUNDARY_MISSING", f"{path}.support_boundary",
                "Support is declared, never inferred from contact, storey or elevation; the boundary is MISSING.")
        if element.package_sequence.state == "MISSING":
            add("PACKAGE_SEQUENCE_MISSING", f"{path}.package_sequence", "The in-package sequence is MISSING.")
        if element.requires_props.state == "MISSING":
            add("PROPS_REQUIREMENT_MISSING", f"{path}.requires_props", "Whether props are needed is MISSING.")
        props_demand |= element.requires_props.state != "PROVIDED" or bool(element.requires_props.value)
        if primary is not None:
            quantity = element.formwork.get(primary)
            if quantity is None:
                add("FORMWORK_QUANTITY_MISSING", f"{path}.formwork.{primary}", "No quantities for the primary scenario.")
            else:
                for name in ("standard_formwork_m2", "temporary_stop_end_m2"):
                    value = getattr(quantity, name)
                    if value.state == "MISSING":
                        add("FORMWORK_QUANTITY_MISSING", f"{path}.formwork.{primary}.{name}", f"{name} is MISSING.")
                    elif value.state == "PROVIDED" and name == "temporary_stop_end_m2" and _is_number(value.value) \
                            and value.value > 0 and gid not in bundled_stop_ends:
                        stop_end_demand = True
        if element.reinforcement is None or element.reinforcement.total_kg.state == "MISSING" \
                or element.reinforcement.boq_ref is None:
            add("REINFORCEMENT_MISSING", f"{path}.reinforcement", "Reinforcement BOQ total is MISSING.")
        mine = [h for h in version.holds if h.element_global_id == gid]
        if not any(h.hold_type == "inspection" for h in mine):
            add("HOLD_MISSING", f"{path}.holds.inspection", "No inspection hold is declared.")
        if not any(h.hold_type in ("elapsed_time_placeholder", "strength_based_release")
                   and h.before_event == "RELEASE" for h in mine):
            add("HOLD_MISSING", f"{path}.holds.release_gate", "No hold gates the RELEASE event.")
    for hold in version.holds:
        hpath = f"{base}.holds.{hold.hold_id}"
        if hold.hold_type != "strength_based_release" and (hold.duration_hours is None or hold.duration_hours.state == "MISSING"):
            add("HOLD_DURATION_MISSING", f"{hpath}.duration_hours", "The hold duration is MISSING.")
        if hold.hold_type == "strength_based_release" and (hold.criterion is None or hold.criterion.state == "MISSING"):
            add("STRENGTH_CRITERION_MISSING", f"{hpath}.criterion", "The strength criterion is MISSING.")
        if hold.hold_type == "inspection" and (hold.hours_basis is None or hold.hours_basis.state == "MISSING"):
            add("INSPECTION_BASIS_MISSING", f"{hpath}.hours_basis", "Inspector working time or elapsed hold is not stated.")
    demand = {"formwork_sets": bool(version.elements), "crew": True, "equipment": True, "concrete_delivery": True,
              "props": props_demand, "stop_end_sets": stop_end_demand}
    required = ["formwork_sets", "crew", "equipment", "concrete_delivery"]
    required += [c for c in ("props", "stop_end_sets") if demand[c]]
    for category in required:
        pools = [p for p in version.resources if p.category == category]
        if not pools:
            add("RESOURCE_CAPACITY_MISSING", f"{base}.resources.{category}", f"No {category} pool is declared (MISSING).")
        for pool in pools:
            capacity = pool.capacity
            if capacity.state == "MISSING":
                add("RESOURCE_CAPACITY_MISSING", f"{base}.resources.{pool.pool_id}", f"Capacity of {pool.pool_id} is MISSING.")
            elif capacity.state == "FINITE" and capacity.count == 0 and demand[category]:
                add("RESOURCE_CAPACITY_ZERO_WITH_DEMAND", f"{base}.resources.{pool.pool_id}",
                    f"{pool.pool_id} has an explicit capacity of zero while the model needs it.")


def assess(document):
    """Validate, then list every blocker. The document is never modified and nothing is filled in."""
    validation = validate(document)
    blockers = readiness(validation.model) if validation.model is not None else []
    return Assessment(validation, blockers)
