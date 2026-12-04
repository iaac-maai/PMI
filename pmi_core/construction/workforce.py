"""Unit-consistent workforce and crew semantics (STRIP-F1).

Workers, trades, crews and productivity are separate quantities:

* ``workers``: individual headcount per trade (catalogue resource code, e.g. TO00400), in persons.
* ``crews``: a named composition of workers per trade plus the number of complete crews that may
  work at the same time. The number of crews is declared; it is never taken from a headcount.
* catalogue coefficients: person-hours per measured unit per trade, preserved unchanged.
* crew productivity: measured units per crew-hour, derived only from a declared composition and a
  declared working method.

A headcount pool (v5 ``HYP-FORM`` capacity 3 = "Capacity = headcount") therefore never doubles as a
count of crews. Missing declarations refuse; nothing is defaulted.
"""

from fractions import Fraction
from math import isfinite

VERSION = "pmi-workforce/1"
METHODS = ("trade_parallel", "interchangeable")
_PROVENANCE_KEYS = ("declared_by", "declared_on", "evidence_ref", "input_state", "approval_state")


class WorkforceError(ValueError):
    """A workforce declaration that cannot be used without guessing."""

    def __init__(self, code, message):
        super().__init__(f"{code}: {message}")
        self.code = code


def _require(condition, code, message):
    if not condition:
        raise WorkforceError(code, message)


def _count(value):
    return type(value) is int and value > 0


def _provenance(raw, path):
    _require(isinstance(raw, dict) and all(isinstance(raw.get(k), str) and raw[k].strip() for k in _PROVENANCE_KEYS),
             "WORKFORCE_PROVENANCE_MISSING", f"{path} needs declared_by, declared_on, evidence_ref, input_state "
             "and approval_state")
    _require(raw["input_state"] == "hypothetical_fixture" and raw["approval_state"] == "PENDING",
             "WORKFORCE_PROVENANCE_MISSING", f"{path} must stay hypothetical_fixture and PENDING")


def validate_workforce(declaration):
    """Validate a ``pmi-workforce/1`` declaration and return it with derived crew limits.

    Shape::

        {"contract_version": "pmi-workforce/1",
         "workers": {"TO00400": {"count": 2, "trade": "OF. 1a ENCOFRADOR", "provenance": {...}}, ...},
         "crews": {"HYP-FORM": {"composition": {"TO00400": 2, "TP00100": 1}, "available_crews": 1,
                                "working_method": "trade_parallel", "provenance": {...}}}}
    """
    _require(isinstance(declaration, dict) and declaration.get("contract_version") == VERSION,
             "WORKFORCE_CONTRACT", f"Expected contract_version {VERSION}")
    workers, crews = declaration.get("workers"), declaration.get("crews")
    _require(isinstance(workers, dict) and workers, "WORKERS_MISSING", "Declare worker headcount per trade")
    _require(isinstance(crews, dict) and crews, "CREW_COMPOSITION_MISSING", "Declare at least one crew")
    for trade, row in sorted(workers.items()):
        _require(isinstance(row, dict) and _count(row.get("count")), "WORKERS_MISSING",
                 f"Worker count for {trade} must be a positive integer")
        _provenance(row.get("provenance"), f"workers.{trade}.provenance")
    demand = {trade: 0 for trade in workers}
    limits = {}
    for crew_id, crew in sorted(crews.items()):
        _require(isinstance(crew, dict), "CREW_COMPOSITION_MISSING", f"Crew {crew_id} is undeclared")
        composition = crew.get("composition")
        _require(isinstance(composition, dict) and composition
                 and all(_count(n) for n in composition.values()),
                 "CREW_COMPOSITION_MISSING", f"Crew {crew_id} needs a positive worker count per trade")
        unknown = sorted(set(composition) - set(workers))
        _require(not unknown, "TRADE_UNDECLARED", f"Crew {crew_id} uses undeclared trades {unknown}")
        _require(crew.get("working_method") in METHODS, "WORKING_METHOD_MISSING",
                 f"Crew {crew_id} needs working_method in {list(METHODS)}")
        available = crew.get("available_crews")
        _require(_count(available), "CREW_COUNT_MISSING",
                 f"Crew {crew_id} needs a declared positive integer available_crews")
        complete = min(workers[t]["count"] // n for t, n in composition.items())
        _require(complete > 0, "TRADE_WORKFORCE_INSUFFICIENT",
                 f"Crew {crew_id} cannot be formed from the declared workers")
        _require(available <= complete, "HEADCOUNT_NOT_CREW_COUNT",
                 f"Crew {crew_id}: {available} crews declared but the workers form only {complete} complete crew(s)")
        _provenance(crew.get("provenance"), f"crews.{crew_id}.provenance")
        for trade, n in composition.items():
            demand[trade] += n * available
        limits[crew_id] = {"available_crews": available, "complete_crews_from_workers": complete,
                           "workers_per_crew": sum(composition.values())}
    over = sorted(t for t, need in demand.items() if need > workers[t]["count"])
    _require(not over, "WORKER_DOUBLE_ALLOCATION",
             f"Simultaneously available crews need more workers than declared for {over}")
    return {"contract_version": VERSION, "crews": limits,
            "worker_demand_at_full_crew_availability": demand}


def catalogue_labour_basis(reference):
    """Return the catalogue's own person-hour coefficients per trade, unchanged and attributed."""
    lines = reference.get("labour_lines")
    _require(isinstance(lines, list) and lines, "CATALOGUE_LABOUR_MISSING", "No catalogue labour lines")
    coefficients = {}
    for line in lines:
        code, rate, unit = line.get("resource_code"), line.get("person_hours_per_unit"), line.get("unit")
        _require(isinstance(code, str) and type(rate) in (int, float) and isfinite(rate) and rate > 0,
                 "CATALOGUE_LABOUR_MISSING", f"Invalid catalogue labour line {line!r}")
        _require(code not in coefficients, "CATALOGUE_LABOUR_MISSING", f"Repeated trade {code}")
        coefficients[code] = {"person_hours_per_unit": rate, "unit": f"person_h/{unit}" if unit else None}
    _require(isinstance(reference.get("code"), str) and isinstance(reference.get("source_sha256"), str),
             "CATALOGUE_LABOUR_MISSING", "Catalogue code and source digest are required")
    return {"code": reference["code"], "source_sha256": reference["source_sha256"],
            "measured_unit": reference.get("unit"), "coefficients": coefficients}


def crew_productivity(basis, workforce, crew_id):
    """Derive units per crew-hour from preserved coefficients, a declared composition and method.

    trade_parallel: trades are not interchangeable and work at once; the slowest trade governs,
    P = min(n_t / c_t). interchangeable: any member can do any part, P = sum(n_t) / sum(c_t).
    The result keeps the coefficients and the derivation; it is not a duration.
    """
    validate_workforce(workforce)
    crew = workforce["crews"].get(crew_id)
    _require(crew is not None, "CREW_COMPOSITION_MISSING", f"Crew {crew_id} is undeclared")
    composition, method = crew["composition"], crew["working_method"]
    coefficients = {t: Fraction(str(row["person_hours_per_unit"])) for t, row in basis["coefficients"].items()}
    missing = sorted(set(coefficients) - set(composition))
    _require(not missing, "TRADE_WORKFORCE_INSUFFICIENT",
             f"Crew {crew_id} has no workers for catalogue trades {missing}")
    if method == "trade_parallel":
        rate = min(Fraction(composition[t]) / c for t, c in coefficients.items())
    else:
        rate = Fraction(sum(composition.values())) / sum(coefficients.values())
    unit = basis.get("measured_unit") or "unit"
    return {"value": float(rate), "exact": f"{rate.numerator}/{rate.denominator}",
            "unit": f"{unit}/crew_h", "crew_id": crew_id, "composition": dict(composition),
            "working_method": method, "catalogue_code": basis["code"],
            "catalogue_coefficients": basis["coefficients"],
            "person_hours_per_unit": float(sum(coefficients.values()))}


def person_hours(quantity, basis):
    """Total person-hours for a quantity from the preserved coefficients (no crew assumption)."""
    total = sum(Fraction(str(row["person_hours_per_unit"])) for row in basis["coefficients"].values())
    return float(Fraction(str(quantity)) * total)


def check_concurrent_allocation(allocations, workforce):
    """Refuse overlapping crew allocations that need more workers of a trade than declared.

    ``allocations``: [{"crew_id", "start", "end", "crews": int}] with numeric half-open times.
    """
    validate_workforce(workforce)
    workers = {t: row["count"] for t, row in workforce["workers"].items()}
    events = []
    for row in allocations:
        crew = workforce["crews"].get(row.get("crew_id"))
        _require(crew is not None, "CREW_COMPOSITION_MISSING", f"Unknown crew {row.get('crew_id')}")
        _require(_count(row.get("crews")) and row["end"] > row["start"], "INVALID_ALLOCATION", f"{row!r}")
        for trade, n in crew["composition"].items():
            events.append((row["start"], 1, trade, n * row["crews"]))
            events.append((row["end"], 0, trade, -n * row["crews"]))
    load = {t: 0 for t in workers}
    for time, _, trade, delta in sorted(events):
        load[trade] += delta
        _require(load[trade] <= workers[trade], "WORKER_DOUBLE_ALLOCATION",
                 f"{load[trade]} {trade} workers needed at t={time}; {workers[trade]} declared")
    return True
