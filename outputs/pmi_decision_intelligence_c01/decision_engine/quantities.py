"""Shared numeric and evidence checks for synthetic calculation receipts."""
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class State(StrEnum):
    HYPOTHETICAL = "hypothetical"
    MISSING = "missing"
    UNRESOLVED = "unresolved"


@dataclass(frozen=True)
class Input:
    value: Decimal | None
    unit: str
    source: str
    state: State = State.HYPOTHETICAL

    def __post_init__(self):
        if not isinstance(self.state, State) or not self.unit:
            raise ValueError("Invalid input state or unit")
        if self.state is State.HYPOTHETICAL:
            if not self.source.startswith("synthetic:"):
                raise ValueError("Synthetic engine requires an explicitly synthetic source")
            if not isinstance(self.value, Decimal) or not self.value.is_finite() or self.value < 0:
                raise ValueError("Expected a finite nonnegative synthetic input")
        elif self.value is not None:
            raise ValueError("Unavailable input must be null")


@dataclass(frozen=True)
class Result:
    value: Decimal | None
    unit: str
    basis: str
    status: State
    sources: tuple[str, ...]
    reason: str | None = None
    scope: str = "hypothetical_fixture_only"
    real_project_eligible: bool = False


def check_inputs(inputs, expected):
    for item, unit in zip(inputs, expected, strict=True):
        if item.unit != unit:
            return State.UNRESOLVED, f"incompatible unit: {item.unit} versus {unit}"
    for item in inputs:
        if item.state is not State.HYPOTHETICAL:
            return item.state, f"unavailable input: {item.source}"
    return State.HYPOTHETICAL, None


def result(value, unit, basis, state, inputs, reason=None):
    if not basis:
        raise ValueError("Explicit calculation basis required")
    return Result(value, unit, basis, state, tuple(item.source for item in inputs), reason)
