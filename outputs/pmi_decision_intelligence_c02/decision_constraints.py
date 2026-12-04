"""THE single implementation of project-manager limits (hard / preference) and weight sensitivity in this candidate.

Codex's modules in decision_engine/ provide neither. Ownership is held here provisionally until Codex accepts it, takes it over or
replaces it (see CODEX_COORDINATION.md); nothing else in the candidate may implement a limit or a sensitivity sweep.

A card supplies facts: {"values": {cost, environment, time}, "resources": {name: amount}, "changes": [ids], "completion": "YYYY-MM-DD"|None}."""
from __future__ import annotations

from decimal import Decimal


class ConstraintError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def clean(raw, definitions, requirements):
    raw = raw or {}
    if not isinstance(raw, dict) or set(raw) - set(definitions):
        raise ConstraintError(422, "invalid_constraint", f"Constraints may only be: {sorted(definitions)}.")
    out = {}
    for key, spec in raw.items():
        if not isinstance(spec, dict) or set(spec) - {"value", "mode"} or spec.get("mode") not in ("hard", "preference"):
            raise ConstraintError(422, "invalid_constraint", f"{key}: give a value and mode 'hard' or 'preference'.")
        value, kind = spec.get("value"), definitions[key]["type"]
        if kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1e12:
                raise ConstraintError(422, "invalid_constraint", f"{key} needs a non-negative number.")
        elif kind == "date":
            if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
                raise ConstraintError(422, "invalid_constraint", f"{key} needs a date YYYY-MM-DD.")
        else:
            if not isinstance(value, list) or not value or set(value) - set(requirements):
                raise ConstraintError(422, "invalid_constraint", f"{key} may list only: {sorted(requirements)}.")
            value = sorted(set(value))
        out[key] = {"value": value, "mode": spec["mode"]}
    return out


def check(facts, constraints, definitions, requirements, labels):
    """labels: {objective: (name, unit)}. Returns one row per constraint: satisfied, violated or unresolved."""
    rows = []
    for key, spec in constraints.items():
        meta, limit = definitions[key], spec["value"]
        if meta["type"] == "date":
            if facts.get("completion") is None:
                state, text = "unresolved", "No calendar schedule exists, so a completion date cannot be checked."
            else:
                state = "satisfied" if facts["completion"] <= limit else "violated"
                text = f"Completes {facts['completion']}; required by {limit}."
        elif meta["type"] == "set":
            hit = sorted(set(facts["changes"]) & set(limit))
            state = "violated" if hit else "satisfied"
            text = ("Changes a locked requirement: " + ", ".join(requirements[h] for h in hit)) if hit else "Leaves every locked requirement unchanged."
        elif "objective" in meta:
            value = facts["values"][meta["objective"]]
            name, unit = labels[meta["objective"]]
            if value is None:
                state, text = "unresolved", f"{name} is unavailable, so the limit cannot be checked."
            else:
                state = "satisfied" if value <= limit else "violated"
                text = f"{value:,.0f} against a limit of {limit:,.0f} {unit}."
        else:
            need = facts["resources"].get(meta["resource"], 0)
            state = "satisfied" if need <= limit else "violated"
            text = f"Needs {need}, {limit:g} available."
        rows.append({"id": key, "label": meta["label"], "mode": spec["mode"], "state": state, "text": text})
    return rows


def sensitivity(rank, rows, objectives, steps=10):
    """rank(rows, {objective: Decimal weight}) -> engine result. Samples the weight triangle; every point is ranked by the engine."""
    points, share = [], {}
    a, b, c = objectives
    for i in range(steps + 1):
        for j in range(steps + 1 - i):
            raw = {a: i, b: j, c: steps - i - j}
            ranked = rank(rows, {k: Decimal(v) / Decimal(steps) for k, v in raw.items() if v})
            points.append({a: i / steps, b: j / steps, c: (steps - i - j) / steps, "leaders": ranked["selected"]})
            for leader in ranked["selected"]:
                share[leader] = share.get(leader, 0) + 1 / len(ranked["selected"])
    return {"points": points, "share": {k: round(v / len(points), 4) for k, v in sorted(share.items(), key=lambda kv: -kv[1])},
            "note": f"Share of sampled priority combinations (steps of {100 / steps:g}%) in which each alternative leads. It is not a probability."}
