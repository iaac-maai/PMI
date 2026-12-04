"""Generic disposable scenario contracts. No S4 price, EPD or scheduling data."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


def nonnegative(value):
    if not isinstance(value, Decimal) or not value.is_finite() or value < 0:
        raise ValueError("Provide a finite nonnegative Decimal.")
    return value


@dataclass(frozen=True)
class Provenance:
    source: str
    observed_on: date
    geography: str
    quality: str

    def __post_init__(self):
        if not all(value.strip() for value in (self.source, self.geography, self.quality)):
            raise ValueError("Supply source, geography and data quality.")


@dataclass(frozen=True)
class RateLine:
    subject: str
    quantity: Decimal
    quantity_unit: str
    unit_rate: Decimal
    rate_unit: str
    currency: str
    covers: frozenset[str]
    evidence: Provenance


@dataclass(frozen=True)
class CarbonLine:
    subject: str
    quantity: Decimal
    quantity_unit: str
    declared_unit: str
    kg_co2e_per_unit: Decimal
    boundary: str
    transport_assumption: str
    epd: Provenance


def cost(lines, *, currency, geography):
    total = Decimal(0)
    seen = set()
    for row in lines:
        if row.quantity_unit != row.rate_unit or row.currency != currency or row.evidence.geography != geography:
            raise ValueError("Cost line unit, currency or geographic scope differs.")
        if not row.subject or not row.covers or not row.quantity_unit:
            raise ValueError("Declare the costed occurrence, dimensional unit and included resources.")
        items = {(row.subject, component) for component in row.covers}
        if items & seen:
            raise ValueError("Composite and itemized costs cover the same resource.")
        seen |= items
        total += nonnegative(row.quantity) * nonnegative(row.unit_rate)
    if not seen:
        raise ValueError("Cost inputs are missing.")
    return total


def carbon(lines, *, boundary, geography):
    total = Decimal(0)
    seen = set()
    for row in lines:
        if not row.subject or row.subject in seen:
            raise ValueError("Provide one unique material occurrence per environmental result.")
        if (row.boundary != boundary or not boundary or row.quantity_unit != row.declared_unit
                or not row.quantity_unit or row.epd.geography != geography or not row.transport_assumption):
            raise ValueError("EPD declared unit, geography, boundary or transport basis differs.")
        seen.add(row.subject)
        total += nonnegative(row.quantity) * nonnegative(row.kg_co2e_per_unit)
    if not seen:
        raise ValueError("Environmental inputs are missing.")
    return total


@dataclass(frozen=True)
class Scenario:
    name: str
    qualified_feasible: bool
    cost: Decimal | None
    carbon: Decimal | None
    duration_minutes: Decimal | None


def rank(rows, objective, *, weights=None, scales=None):
    index = {"A": 0, "B": 1, "C": 2, "D": None}
    if objective not in index:
        raise ValueError("Unknown scenario objective.")
    if objective == "D":
        if weights is None or scales is None or len(weights) != 3 or len(scales) != 3:
            raise ValueError("Provide three explicit weights and normalization scales.")
        if sum(map(nonnegative, weights)) <= 0 or any(nonnegative(v) <= 0 for v in scales):
            raise ValueError("Balanced ranking requires positive total weight and positive scales.")
    scores = []
    for row in rows:
        if row.qualified_feasible is not True:
            continue
        values = (row.cost, row.carbon, row.duration_minutes)
        if objective == "D":
            if any(value is None for value in values):
                continue
            score = sum(nonnegative(value) * weight / scale
                        for value, weight, scale in zip(values, weights, scales, strict=True))
        else:
            value = values[index[objective]]
            if value is None:
                continue
            score = nonnegative(value)
        scores.append((score, row.name))
    return sorted(scores)
