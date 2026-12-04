"""Compatibility contract for research inputs and operational qualification."""
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
import re
from typing import Callable


class Origin(StrEnum):
    SYNTHETIC = "synthetic"
    SOURCE_DERIVED = "source_derived"
    USER_ASSUMED = "user_assumed"
    MEASURED_IFC_DERIVED = "measured_or_ifc_derived"


class State(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    REVIEWED = "reviewed"
    QUALIFIED = "qualified"
    WITHDRAWN = "withdrawn"


class Mode(StrEnum):
    RESEARCH = "research"
    QUALIFIED = "qualified"


@dataclass(frozen=True)
class Provenance:
    origin: Origin
    reference: str
    sha256: str | None = None
    redistribution_allowed: bool = False


@dataclass(frozen=True)
class Input:
    input_id: str
    value: Decimal | None
    unit: str
    basis: str
    scope: str
    provenance: Provenance
    qualification: State
    receipt_id: str | None = None


@dataclass(frozen=True)
class Resolution:
    status: str
    value: Decimal | None
    reason: str | None = None


def resolve(record: Input, *, unit: str, basis: str, scope: str, mode: Mode,
            authorize_receipt: Callable[[Input], bool] | None = None) -> Resolution:
    if record.qualification == State.WITHDRAWN:
        return Resolution("unavailable", None, "withdrawn")
    if record.value is None:
        return Resolution("missing", None, "no value recorded")
    if not isinstance(record.value, Decimal) or not record.value.is_finite() or record.value < 0:
        return Resolution("unresolved", None, "invalid deterministic input")
    if (record.unit, record.basis, record.scope) != (unit, basis, scope):
        return Resolution("unresolved", None, "unit, basis or scope mismatch")
    if record.provenance.origin in {Origin.SOURCE_DERIVED, Origin.MEASURED_IFC_DERIVED}:
        digest = record.provenance.sha256 or ""
        if not record.provenance.reference or not re.fullmatch(r"[a-f0-9]{64}", digest):
            return Resolution("unresolved", None, "source evidence not bound")
    if mode == Mode.RESEARCH:
        return Resolution("hypothetical", record.value)
    if record.provenance.origin in {Origin.SYNTHETIC, Origin.USER_ASSUMED}:
        return Resolution("unavailable", None, "origin is research-only")
    if record.qualification != State.QUALIFIED or not record.receipt_id or authorize_receipt is None:
        return Resolution("unavailable", None, "verified qualification required")
    if not authorize_receipt(record):
        return Resolution("unavailable", None, "receipt rejected")
    return Resolution("qualified", record.value)


def migrate_legacy_state(state: str, source: str, origin: Origin | None = None) -> tuple[Origin, State]:
    """Translate metadata only. For an ambiguous marker, recover reviewed evidence first."""
    placeholder = source.startswith("synthetic:preliminary-scenario:")
    if placeholder and origin is None:
        raise ValueError("unresolved legacy placeholder requires independent provenance")
    if placeholder and origin == Origin.SYNTHETIC:
        raise ValueError("temporary marker does not establish synthetic provenance")
    if state == "source_unqualified":
        if origin not in (None, Origin.SOURCE_DERIVED):
            raise ValueError("legacy source record disagrees with provenance")
        return Origin.SOURCE_DERIVED, State.SUBMITTED
    if origin is None:
        origin = Origin.SYNTHETIC if source.startswith("synthetic:") else Origin.USER_ASSUMED
    if state == "hypothetical":
        return origin, State.DRAFT
    if state == "qualified":
        # A legacy flag has no transferable, independently verified receipt.
        return origin, State.REVIEWED
    return origin, State(state)
