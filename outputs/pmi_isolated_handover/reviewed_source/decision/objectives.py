"""Offline receipt validation and finite ranking. Performs no engineering calculations."""
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
import re


class Status(StrEnum):
    QUALIFIED = "qualified"
    HYPOTHETICAL = "hypothetical"
    MISSING = "missing"
    UNRESOLVED = "unresolved"


class Objective(StrEnum):
    COST = "cost"
    ENVIRONMENT = "environment"
    TIME = "time"


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


@dataclass(frozen=True)
class Receipt:
    objective: Objective
    revision_sha256: str
    basis: str
    unit: str
    status: Status
    value: Decimal | None
    source_sha256: str | None = None
    qualification_ref: str | None = None
    reason: str | None = None

    def __post_init__(self):
        if not isinstance(self.objective, Objective) or not isinstance(self.status, Status):
            raise ValueError("Invalid objective or receipt status")
        if not valid_digest(self.revision_sha256) or not self.basis or not self.unit:
            raise ValueError("Missing revision or objective basis")
        if self.status in {Status.MISSING, Status.UNRESOLVED}:
            if self.value is not None or not self.reason:
                raise ValueError("Unavailable receipts need a reason and a null value")
        elif not isinstance(self.value, Decimal) or not self.value.is_finite():
            raise ValueError("Expected finite decimal")
        if self.status is Status.QUALIFIED and (
            not valid_digest(self.source_sha256) or not self.qualification_ref
        ):
            raise ValueError("Qualified receipts require source fingerprint and independent qualification reference")


@dataclass(frozen=True)
class Alternative:
    id: str
    project: str
    revision_sha256: str
    feasibility: str
    feasibility_ref: str | None
    receipts: tuple[Receipt, ...]


def compare(alternatives, project, criteria, weights=None, anchors=None, *, grants=None, feasible_bindings=None):
    """Compare externally established receipts. Criteria maps objective to (basis, unit)."""
    alternatives = tuple(alternatives)
    grants = {} if grants is None else grants
    feasible_bindings = {} if feasible_bindings is None else feasible_bindings
    if not criteria or any(not isinstance(key, Objective) for key in criteria):
        raise ValueError("Choose valid objective dimensions")
    if len({item.id for item in alternatives}) != len(alternatives):
        raise ValueError("Duplicate alternative ID")
    if weights is not None:
        if set(weights) != set(criteria) or not anchors or set(anchors) != set(criteria):
            raise ValueError("Every requested objective needs an explicit weight and anchors")
        if any(not isinstance(w, Decimal) or not w.is_finite() or w < 0 for w in weights.values()):
            raise ValueError("Weights must be finite nonnegative decimals")
        if sum(weights.values()) != 1:
            raise ValueError("Weights must sum to one")
        for low, high in anchors.values():
            if not all(isinstance(v, Decimal) and v.is_finite() for v in (low, high)) or low >= high:
                raise ValueError("Anchors must be finite decimals with nonzero range")
    included, excluded = {}, {}
    for item in alternatives:
        if item.project != project or not valid_digest(item.revision_sha256):
            excluded[item.id] = ["project_or_revision_binding"]
            continue
        if item.feasibility != "feasible" or not item.feasibility_ref or (
            feasible_bindings.get(item.feasibility_ref) != (item.project, item.id, item.revision_sha256)
        ):
            excluded[item.id] = ["engineering_feasibility"]
            continue
        rows = {r.objective: r for r in item.receipts}
        if len(rows) != len(item.receipts):
            excluded[item.id] = ["duplicate_objective"]
            continue
        reasons = []
        for key, basis in criteria.items():
            row = rows.get(key)
            if row is None:
                reasons.append(f"{key}:missing_receipt")
            elif row.status is not Status.QUALIFIED:
                reasons.append(f"{key}:{row.status}")
            elif (row.basis, row.unit) != basis or row.revision_sha256 != item.revision_sha256:
                reasons.append(f"{key}:incompatible_binding")
            elif grants.get(row.qualification_ref) != (project, item.id, row):
                reasons.append(f"{key}:untrusted_qualification")
        if reasons:
            excluded[item.id] = reasons
        else:
            included[item.id] = {key: rows[key].value for key in criteria}
    dominates = {}
    for candidate, scores in included.items():
        dominates[candidate] = [
            other for other, values in included.items()
            if all(scores[key] <= values[key] for key in criteria)
            and any(scores[key] < values[key] for key in criteria)
        ]
    front = sorted(set(included) - {target for targets in dominates.values() for target in targets})
    scores = {}
    if weights is not None:
        scores = {
            label: sum(weights[key] * (values[key] - anchors[key][0])
                       / (anchors[key][1] - anchors[key][0]) for key in criteria)
            for label, values in included.items()
        }
    selected = sorted(k for k, v in scores.items() if v == min(scores.values())) if scores else []
    if weights is None and len(criteria) == 1:
        selected = front
    return {"qualified_vectors": included, "excluded": excluded, "pareto": front,
            "dominates": dominates, "weighted_scores": scores, "selected": selected,
            "scope": "hypothetical_fixture_only", "real_project_eligible": False}
