"""Decision Intelligence adapter.

Every cost, carbon and time figure, the feasibility gate, Pareto dominance and weighted scoring come from the unmodified modules in
decision_engine/ (author: Codex; see decision_engine/PROVENANCE.json). This file only: loads the labelled synthetic scenario, applies
the project manager's declared limits as predicates (not provided by those modules), samples weights for a sensitivity view,
describes unavailable objectives, and words results. It never estimates a value that the modules did not return."""
from __future__ import annotations

import json
import sys
from decimal import Decimal, ROUND_HALF_EVEN
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE_DIR = HERE / "decision_engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.append(str(ENGINE_DIR))

import carbon_calculation as carbon  # noqa: E402
import cost_calculation as cost  # noqa: E402
import duration_calculation as duration  # noqa: E402
from objectives import Alternative, Objective, Receipt, Status, compare  # noqa: E402
from quantities import Input, State  # noqa: E402
from synthetic_alternatives import SyntheticAlternative, evaluate as engine_evaluate  # noqa: E402

D = lambda x: Decimal(str(x))  # noqa: E731
SCENARIO_PATH = HERE / "scenarios" / "synthetic_demo_v1.json"
OBJECTIVES = ("cost", "environment", "time")
UNITS = {"cost": "XXX", "environment": "kgCO2e", "time": "working_hour"}
UNIT_LABEL = {"cost": "synthetic cost units", "environment": "kgCO2e (synthetic)", "time": "working hours (synthetic bound)"}
OBJECTIVE_LABEL = {"cost": "Cost", "environment": "Embodied carbon", "time": "Working-hour bound"}
POLICIES = {"cost": "Most cost-efficient", "environment": "Most environmentally efficient", "time": "Fastest", "balanced": "Balanced", "custom": "Custom priorities"}
CONSTRAINTS = {
    "max_budget": {"label": "Maximum budget", "type": "number", "objective": "cost"},
    "max_carbon": {"label": "Maximum carbon allowance", "type": "number", "objective": "environment"},
    "max_working_hours": {"label": "Maximum working-hour bound", "type": "number", "objective": "time"},
    "completion_date": {"label": "Preferred completion date", "type": "date"},
    "max_workers": {"label": "Available workforce (workers)", "type": "number", "resource": "crew"},
    "max_formwork_sets": {"label": "Available formwork sets", "type": "number", "resource": "formset"},
    "max_cranes": {"label": "Available cranes", "type": "number", "resource": "crane"},
    "locked": {"label": "Requirements that cannot change", "type": "set"},
}
# What stands between an uploaded/registered revision and a calculated objective. Sources: the cost, environmental and time data
# contracts in outputs/pmi_decision_intelligence_specification and decision_engine/NANDINI_ENGINEERING_INPUT_REQUEST.txt.
UNAVAILABLE = {
    "cost": {"reason": "No qualified quantity basis, rate or price receipt exists for this revision.",
             "required": ["Approved measurement convention and quantity takeoff", "Licensed rate lines (TCQ / BEDEC / BCCA or quotation) with edition, location, date and currency",
                          "Operation inclusions for labour, equipment, formwork, reinforcement and temporary works", "Mapping of catalogue lines to work packages"],
             "responsible": "Engineering evidence owner (Nandini) with a quantity surveyor",
             "items": ["Total construction cost", "Additional cost caused by the revision", "Labour cost", "Equipment cost", "Formwork cost", "Reinforcement cost", "Resource allocation"]},
    "environment": {"reason": "No verified emission factor, product mapping or assessment boundary has been approved.",
                    "required": ["EPD or database rows with edition, indicator, declared unit and validity", "Material mapping for concrete, reinforcement and formwork",
                                 "Declared lifecycle modules (A1-A3, A4, A5) and functional basis", "Transport, waste and formwork-reuse evidence where claimed"],
                    "responsible": "Environmental evidence owner (Nandini) with an LCA reviewer",
                    "items": ["Embodied carbon (kgCO2e)", "Material consumption", "Construction waste", "Transport impacts", "Formwork reuse", "Assessment boundary"]},
    "time": {"reason": "No approved productivity, crew, calendar or method basis exists, and D13 keeps timed scheduling of these models unauthorized.",
             "required": ["Effort per work unit and crew composition per operation", "Equipment capacity and temporary-works availability", "Working calendar, curing and striking times",
                          "Engineering release and a separately authorized scheduling run (D13)"],
             "responsible": "Planning engineer with the engineering reviewer",
             "items": ["Construction duration", "Completion date", "Critical path", "Activity displacement", "Resource conflicts", "Programme change caused by the revision"]},
}
EVIDENCE_CLASSES = [
    {"class": "Deterministic calculation", "status": "Synthetic scenario only", "note": "Quantities times declared inputs. For real revisions only IFC geometry differences are computed."},
    {"class": "Optimization result", "status": "Synthetic scenario only", "note": "Finite comparison of listed alternatives. No solver generates alternatives."},
    {"class": "Engineering-reviewed evidence", "status": "None available", "note": "88 engineering approvals are pending."},
    {"class": "Experimental neural network", "status": "Not connected to any objective", "note": "The live MLP predicts a whole-project duration descriptor with unverified unit; it is not used here."},
]


class DecisionError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value):
    return sha256(canon(value).encode()).hexdigest()


def engine_provenance():
    record = json.loads((ENGINE_DIR / "PROVENANCE.json").read_text("utf-8"))
    current = {name: sha256((ENGINE_DIR / name).read_bytes()).hexdigest() for name in record["files"]}
    return {"author": record["author"], "status": record["status"], "source_archive_sha256": record["source_archive_sha256"], "files": current,
            "unmodified": current == record["files"]}


def load_scenario():
    data = SCENARIO_PATH.read_bytes()
    scenario = json.loads(data)
    scenario["sha256"] = sha256(data).hexdigest()
    return scenario


# ---- synthetic calculation (all arithmetic by the engine modules) ---------------------------------------------------------------------
def _input(value, unit, source):
    return Input(D(value), unit, source)


def _quantity_unit(name):
    return {"rebar": "kg", "formwork": "m2", "labour": "labour.hour", "crane": "crane.hour", "transport": "t", "waste": "m3"}.get(name, "m3")


def calculate(scenario, alt):
    """Returns the engine Result per objective plus the line items shown in the breakdowns."""
    source = f"synthetic:{scenario['scenario_id']}/{alt['id']}"
    quantities, rates = alt["quantities"], {**scenario["rates"], **alt.get("rate_overrides", {})}
    cost_lines, cost_rows = [], []
    for name in ("concrete", "concrete_alt", "concrete_recycled", "precast", "rebar", "formwork", "labour", "crane"):
        if name not in quantities:
            continue
        unit = _quantity_unit(name)
        cost_lines.append(cost.CostLine(name, _input(quantities[name], unit, source), _input(rates[name], f"{scenario['currency']}/{unit}", source)))
        cost_rows.append({"item": name, "quantity": quantities[name], "unit": unit, "rate": rates[name], "value": float(D(quantities[name]) * D(rates[name]))})
    carbon_lines, carbon_rows, missing = [], [], None
    modules = {"transport": "A4", "waste": "A5"}
    for name, amount in quantities.items():
        if name in ("labour", "crane"):
            continue
        unit, module = _quantity_unit(name), modules.get(name, "A1-A3")
        if name not in scenario["factors"]:
            missing = name
            factor = Input(None, f"kgCO2e/{unit}", f"synthetic:no factor for {name}", State.MISSING)
            declared = D(1)
        else:
            factor = _input(scenario["factors"][name][0], f"kgCO2e/{unit}", source)
            declared = D(scenario["factors"][name][1])
            carbon_rows.append({"item": name, "module": module, "quantity": amount, "unit": unit, "value": float(D(amount) / declared * factor.value)})
        carbon_lines.append(carbon.CarbonLine(name, module, _input(amount, unit, source), factor, declared))
    resources = [duration.Resource(rid, _input(effort, f"{rid}.hour", source), _input(capacity, f"{rid}.unit", source)) for rid, (effort, capacity) in alt["resources"].items()]
    results = {
        "cost": cost.calculate(cost_lines, scenario["currency"], scenario["bases"]["cost"]),
        "environment": carbon.calculate(carbon_lines, scenario["modules"], scenario["bases"]["environment"]),
        "time": duration.calculate(resources, _input(alt["process_floor"], "working_hour", source), scenario["bases"]["time"]),
    }
    rows = {"cost": cost_rows, "environment": carbon_rows if missing is None else [],
            "time": [{"item": rid, "effort_hours": e, "count": c, "value": float(D(e) / D(c))} for rid, (e, c) in alt["resources"].items()] + [{"item": "process floor", "value": alt["process_floor"]}]}
    return results, rows


def values_of(results):
    return {k: (None if r.value is None else float(r.value)) for k, r in results.items()}


# ---- project manager's limits ---------------------------------------------------------------------------------------------------------
def clean_constraints(raw, requirements):
    raw = raw or {}
    if not isinstance(raw, dict) or set(raw) - set(CONSTRAINTS):
        raise DecisionError(422, "invalid_constraint", f"Constraints may only be: {sorted(CONSTRAINTS)}.")
    out = {}
    for key, spec in raw.items():
        if not isinstance(spec, dict) or set(spec) - {"value", "mode"} or spec.get("mode") not in ("hard", "preference"):
            raise DecisionError(422, "invalid_constraint", f"{key}: give a value and mode 'hard' or 'preference'.")
        value, kind = spec.get("value"), CONSTRAINTS[key]["type"]
        if kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1e12:
                raise DecisionError(422, "invalid_constraint", f"{key} needs a non-negative number.")
        elif kind == "date":
            if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
                raise DecisionError(422, "invalid_constraint", f"{key} needs a date YYYY-MM-DD.")
        else:
            if not isinstance(value, list) or not value or set(value) - set(requirements):
                raise DecisionError(422, "invalid_constraint", f"{key} may list only: {sorted(requirements)}.")
            value = sorted(set(value))
        out[key] = {"value": value, "mode": spec["mode"]}
    return out


def check_constraints(scenario, alt, values, constraints):
    rows = []
    for key, spec in constraints.items():
        meta, limit = CONSTRAINTS[key], spec["value"]
        if key == "completion_date":
            state, text = "unresolved", "No calendar schedule exists, so a completion date cannot be checked."
        elif key == "locked":
            hit = sorted(set(alt["changes"]) & set(limit))
            state = "violated" if hit else "satisfied"
            text = ("Changes a locked requirement: " + ", ".join(scenario["requirements"][h] for h in hit)) if hit else "Leaves every locked requirement unchanged."
        elif "objective" in meta:
            value = values[meta["objective"]]
            if value is None:
                state, text = "unresolved", f"{OBJECTIVE_LABEL[meta['objective']]} is unavailable, so the limit cannot be checked."
            else:
                state = "satisfied" if value <= limit else "violated"
                text = f"{value:,.0f} against a limit of {limit:,.0f} {UNIT_LABEL[meta['objective']]}."
        else:
            need = alt["resources"].get(meta["resource"], [0, 0])[1]
            state = "satisfied" if need <= limit else "violated"
            text = f"Needs {need}, {limit:g} available."
        rows.append({"id": key, "label": meta["label"], "mode": spec["mode"], "state": state, "text": text})
    return rows


# ---- priorities ------------------------------------------------------------------------------------------------------------------------
def weights_for(policy, sliders):
    """Returns {objective: Decimal weight summing exactly to 1} over the evaluated dimensions."""
    if policy not in POLICIES:
        raise DecisionError(422, "invalid_policy", f"policy must be one of {sorted(POLICIES)}.")
    if policy in OBJECTIVES:
        return {policy: D(1)}
    if policy == "balanced":
        raw = {k: D(1) for k in OBJECTIVES}
    else:
        sliders = sliders or {}
        if set(sliders) != set(OBJECTIVES) or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100 for v in sliders.values()):
            raise DecisionError(422, "invalid_weights", "weights needs cost, environment and time, each between 0 and 100.")
        raw = {k: D(sliders[k]) for k in OBJECTIVES if sliders[k] > 0}
        if not raw:
            raise DecisionError(422, "invalid_weights", "At least one priority must be above zero.")
    total, keys, out = sum(raw.values()), list(raw), {}
    for key in keys[:-1]:
        out[key] = (raw[key] / total).quantize(Decimal("0.0001"), rounding=ROUND_HALF_EVEN)
    out[keys[-1]] = D(1) - sum(out.values(), D(0))
    return out


def _engine_rows(scenario, rows):
    return [SyntheticAlternative(r["id"], scenario["sha256"], r["feasibility"], {Objective(k): v for k, v in r["results"].items()}) for r in rows]


def _criteria(scenario, keys):
    return {Objective(k): (scenario["bases"][k], UNITS[k]) for k in keys}


def _rank(scenario, rows, weights):
    anchors = {Objective(k): (D(scenario["anchors"][k][0]), D(scenario["anchors"][k][1])) for k in weights}
    criteria = _criteria(scenario, weights)
    if len(weights) == 1:
        return engine_evaluate(_engine_rows(scenario, rows), criteria)
    return engine_evaluate(_engine_rows(scenario, rows), criteria, {Objective(k): v for k, v in weights.items()}, anchors)


def sensitivity(scenario, rows, steps=10):
    """Which alternative leads across the whole weight triangle, each point ranked by the engine."""
    points = []
    for i in range(steps + 1):
        for j in range(steps + 1 - i):
            raw = {"cost": i, "environment": j, "time": steps - i - j}
            weights = {k: D(v) / D(steps) for k, v in raw.items() if v}
            ranked = _rank(scenario, rows, weights)
            points.append({"cost": i / steps, "environment": j / steps, "time": (steps - i - j) / steps, "leaders": ranked["selected"]})
    share = {}
    for point in points:
        for leader in point["leaders"]:
            share[leader] = share.get(leader, 0) + 1 / len(point["leaders"])
    return {"points": points, "share": {k: round(v / len(points), 4) for k, v in sorted(share.items(), key=lambda kv: -kv[1])},
            "note": "Share of sampled priority combinations (steps of 10%) in which each alternative leads. It is not a probability."}


def _percent(value, reference):
    if value is None or reference in (None, 0):
        return None
    return round((value - reference) / reference * 100, 1)


def _explain(scenario, alt, values, reference, checks, status, weights):
    better, worse, unknown = [], [], []
    for key in OBJECTIVES:
        v, ref = values[key], reference[key]
        if v is None:
            unknown.append(f"{OBJECTIVE_LABEL[key]} is unavailable: {alt['unavailable_reasons'].get(key, 'no input')}.")
            continue
        pct = _percent(v, ref)
        if alt["role"] != "option" or pct is None or pct == 0:
            continue
        (better if v < ref else worse).append(f"{OBJECTIVE_LABEL[key]} {abs(pct):g}% {'lower' if v < ref else 'higher'} than the reference method ({v:,.0f} against {ref:,.0f} {UNIT_LABEL[key]}).")
    violated = [c for c in checks if c["state"] != "satisfied" and c["mode"] == "hard"]
    if status == "not_feasible":
        verdict = "Refused by the engineering gate. " + alt.get("feasibility_reason", "")
    elif status == "excluded_by_limit":
        verdict = "Excluded by a hard limit: " + " ".join(f"{c['label']}: {c['text']}" for c in violated)
    elif status == "unavailable_objective":
        verdict = "Left out of this ranking because an objective needed by the chosen priorities is unavailable."
    elif status == "dominated":
        verdict = "Another eligible alternative is at least as good on all three objectives and better on one."
    elif status == "leads":
        verdict = f"Leads under the current priorities ({', '.join(f'{OBJECTIVE_LABEL[k].lower()} {float(w) * 100:.0f}%' for k, w in weights.items())}). A different priority can change this."
    elif status == "context":
        verdict = "Shown for context: its architectural scope differs, so it is not ranked. Its percentages show the effect of the scope change, not a better way of building the revised design."
    else:
        verdict = "Eligible. Another alternative scores better under the current priorities."
    trade = "Trade-off: it gains on some objectives and loses on others." if better and worse else ""
    return {"why_generated": alt["why"], "what_changed": [f"{k}: {v}" for k, v in alt["variables"].items()], "better": better, "worse": worse, "trade_off": trade,
            "verdict": verdict.strip(), "approvals": alt["approvals"] + ["All results: not an engineering approval"],
            "evidence": f"Synthetic inputs of scenario {scenario['scenario_id']} v{scenario['version']} (file sha256 {scenario['sha256'][:12]}…).",
            "uncertainty": unknown + ["Inputs are invented; no uncertainty range is declared.", "The time figure is a resource-capacity bound, not a schedule: no dates, sequence or critical path."]}


def evaluate_synthetic(policy, sliders=None, constraints=None):
    scenario = load_scenario()
    constraints = clean_constraints(constraints, scenario["requirements"])
    weights = weights_for(policy, sliders)
    cards, rows_by_id = [], {}
    for alt in scenario["alternatives"]:
        results, items = calculate(scenario, alt)
        values = values_of(results)
        alt = {**alt, "unavailable_reasons": {k: r.reason for k, r in results.items() if r.value is None}}
        rows_by_id[alt["id"]] = {"id": alt["id"], "feasibility": alt["feasibility"], "results": results}
        checks = check_constraints(scenario, alt, values, constraints)
        cards.append({"alt": alt, "values": values, "checks": checks, "items": items, "result_status": {k: r.status.value for k, r in results.items()}})
    reference = next(c for c in cards if c["alt"]["role"] == "reference")["values"]
    candidates = [c for c in cards if c["alt"]["role"] != "original_scope"]
    blocked = {c["alt"]["id"] for c in candidates if any(x["mode"] == "hard" and x["state"] != "satisfied" for x in c["checks"])}
    pool = [rows_by_id[c["alt"]["id"]] for c in candidates if c["alt"]["id"] not in blocked]
    # non-dominated set first (all three objectives), then the priority ranking
    three = engine_evaluate(_engine_rows(scenario, pool), _criteria(scenario, OBJECTIVES))
    ranked = _rank(scenario, pool, weights)
    eligible = set(ranked["hypothetical_vectors"])
    selected = ranked["selected"]
    scores = {k: float(v) for k, v in ranked["weighted_scores"].items()}
    if len(weights) == 1:
        key = next(iter(weights))
        order = sorted(eligible, key=lambda i: (float(ranked["hypothetical_vectors"][i][Objective(key)]), i))
    else:
        order = sorted(eligible, key=lambda i: (scores[i], i))
    out = []
    for card in cards:
        alt, ident = card["alt"], card["alt"]["id"]
        if alt["role"] == "original_scope":
            status = "context"
        elif alt["feasibility"] != "feasible":
            status = "not_feasible"
        elif ident in blocked:
            status = "excluded_by_limit"
        elif ident not in eligible:
            status = "unavailable_objective"
        elif ident in selected:
            status = "leads"
        elif ident in three["hypothetical_vectors"] and ident not in three["pareto"]:
            status = "dominated"
        else:
            status = "eligible"
        out.append({"id": ident, "title": alt["title"], "role": alt["role"], "status": status, "rank": order.index(ident) + 1 if ident in order else None,
                    "values": card["values"], "delta_percent": {k: (_percent(card["values"][k], reference[k]) if alt["role"] != "reference" else None) for k in OBJECTIVES},
                    "score": scores.get(ident), "pareto": ident in three["pareto"], "dominated_by": [o for o, targets in three["dominates"].items() if ident in targets],
                    "checks": card["checks"], "breakdown": card["items"], "variables": alt["variables"], "changes": alt["changes"],
                    "unavailable": alt["unavailable_reasons"], "feasibility": alt["feasibility"],
                    "selectable": status in ("leads", "eligible", "dominated"),
                    "explanation": _explain(scenario, alt, card["values"], reference, card["checks"], status, weights),
                    "geometry": None, "schedule": None})
    return {
        "kind": "synthetic", "hypothetical": True, "label": scenario["label"], "story": scenario["story"], "scenario_id": scenario["scenario_id"], "scenario_sha256": scenario["sha256"],
        "policy": policy, "weights": {k: float(v) for k, v in weights.items()}, "constraints": constraints, "evaluated_dimensions": list(weights),
        "anchors": scenario["anchors"], "anchor_note": scenario["anchor_note"], "units": UNIT_LABEL, "currency_note": scenario["currency_note"], "bases": scenario["bases"],
        "requirements": scenario["requirements"], "alternatives": out, "pareto": three["pareto"], "leaders": selected,
        "sensitivity": sensitivity(scenario, pool) if three["hypothetical_vectors"] else None,
        "recommendation": None if not selected else {"alternatives": selected, "text": f"Under '{POLICIES[policy]}' the leading hypothetical alternative{'s are' if len(selected) > 1 else ' is'} {', '.join(selected)}. This is not a universal optimum and not a recommendation to build."},
        "no_recommendation_reason": None if selected else "No alternative satisfies the engineering gate, the hard limits and has every objective these priorities need.",
        "engine": engine_provenance(), "scope": "hypothetical_fixture_only", "real_project_eligible": False,
    }


# ---- real revisions: nothing is calculated; the engine records why -------------------------------------------------------------------
def evaluate_revision(project_id, revisions, proposals, policy, sliders=None, constraints=None):
    """revisions = (original, revised) records. Every objective is missing, so the engine excludes every candidate."""
    original, revised = revisions
    weights = weights_for(policy, sliders)
    constraints = clean_constraints(constraints, load_scenario()["requirements"])
    candidates = [{"id": "AS-REVISED", "title": f"Revised design as submitted ({revised['revision_id']})", "revision_id": revised["revision_id"], "sha": revised["ifc_sha256"],
                   "variables": {"Architectural revision": revised["filename"]}, "description": "The registered revision itself.", "requires_professional_review": True, "proposed_by": None}]
    for p in proposals:
        candidates.append({"id": p["proposal_id"], "title": p["title"], "revision_id": p["revision_id"], "sha": p["revision_sha256"] or revised["ifc_sha256"],
                           "variables": p["variables"], "description": p["description"], "requires_professional_review": p["requires_professional_review"], "proposed_by": p["role"]})
    alternatives = [Alternative(c["id"], project_id, c["sha"], "unresolved", None,
                                tuple(Receipt(Objective(k), c["sha"], "not declared", "not declared", Status.MISSING, None, reason=UNAVAILABLE[k]["reason"]) for k in OBJECTIVES))
                    for c in candidates]
    gate = compare(alternatives, project_id, {Objective(k): ("not declared", "not declared") for k in weights}) if alternatives else {"excluded": {}, "selected": []}
    cards = [{"id": c["id"], "title": c["title"], "role": "revision" if c["id"] == "AS-REVISED" else "proposal", "status": "unresolved", "rank": None, "score": None, "pareto": False,
              "values": {k: None for k in OBJECTIVES}, "delta_percent": {k: None for k in OBJECTIVES}, "feasibility": "unresolved", "selectable": True,
              "geometry": {"revision_id": c["revision_id"]} if c["revision_id"] else None, "schedule": None, "variables": c["variables"], "changes": [], "checks": [], "breakdown": {},
              "unavailable": {k: UNAVAILABLE[k]["reason"] for k in OBJECTIVES}, "engine_exclusion": gate["excluded"].get(c["id"], []),
              "explanation": {"why_generated": c["description"], "what_changed": [f"{k}: {v}" for k, v in c["variables"].items()], "better": [], "worse": [], "trade_off": "",
                              "verdict": "Not ranked: engineering feasibility is unresolved and no objective has qualified inputs.",
                              "approvals": (["Professional review of the architectural or technical change"] if c["requires_professional_review"] else []) + ["88 engineering approvals remain pending"],
                              "evidence": "Registered IFC bytes only. No cost, carbon or time evidence.", "uncertainty": [f"{OBJECTIVE_LABEL[k]}: {UNAVAILABLE[k]['reason']}" for k in OBJECTIVES]}}
             for c in candidates]
    return {"kind": "revision", "hypothetical": False, "label": "Registered project revisions. No objective can be calculated yet.", "project_id": project_id,
            "pair": [original["revision_id"], revised["revision_id"]], "pair_sha256": [original["ifc_sha256"], revised["ifc_sha256"]],
            "policy": policy, "weights": {k: float(v) for k, v in weights.items()}, "constraints": constraints, "evaluated_dimensions": list(weights),
            "alternatives": cards, "pareto": [], "leaders": gate["selected"], "sensitivity": None, "recommendation": None,
            "no_recommendation_reason": "No recommendation: engineering feasibility is unresolved and cost, carbon and time have no qualified inputs. The priorities are recorded but cannot be applied.",
            "unavailable": UNAVAILABLE,
            "generation_blocked": {"text": "PMI does not generate alternative responses for a real revision yet. Professionals can register proposals by hand.",
                                   "required": sorted({r for u in UNAVAILABLE.values() for r in u["required"]})},
            "engine": engine_provenance(), "scope": "hypothetical_fixture_only", "real_project_eligible": False}
