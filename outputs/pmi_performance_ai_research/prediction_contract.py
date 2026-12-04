"""Versioned read-only result contract for Decision Intelligence research consumers."""
from dataclasses import dataclass
from math import isfinite
import re
from typing import Literal


VERSION = "pmi.predict/1"
MAX_FEATURES = 512
HYPOTHETICAL_SCOPE = "hypothetical_fixture_only"


@dataclass(frozen=True)
class Feature:
    key: str
    unit: str | None
    origin: str
    value: int | float | None


@dataclass(frozen=True)
class Request:
    model_id: str
    model_sha256: str
    preprocessing_sha256: str
    target: str
    input_schema: str
    features: tuple[Feature, ...]
    project_id: str | None = None
    revision_sha256: str | None = None
    as_of_utc: str | None = None


@dataclass(frozen=True)
class Result:
    request: Request
    status: Literal["available", "unavailable"]
    value: float | None
    unit: str | None
    reason: str | None
    supported_domain: str
    evidence: Literal["experimental", "independently_validated"] = "experimental"
    uncertainty_interval: tuple[float, float] | None = None
    calibration_sha256: str | None = None
    version: str = VERSION
    scope: str = HYPOTHETICAL_SCOPE
    official_engine_eligible: bool = False

    def __post_init__(self):
        hashes = (self.request.model_sha256, self.request.preprocessing_sha256)
        if self.request.revision_sha256:
            hashes += (self.request.revision_sha256,)
        if any(not re.fullmatch(r"[a-f0-9]{64}", digest) for digest in hashes):
            raise ValueError("unbound source, model or preprocessing resource")
        if self.status not in ("available", "unavailable") or self.evidence not in ("experimental", "independently_validated"):
            raise ValueError("unsupported status or evidence class")
        if self.version != VERSION or self.scope != HYPOTHETICAL_SCOPE or self.official_engine_eligible:
            raise ValueError("research API scope or version mismatch")
        names = {feature.key for feature in self.request.features}
        if not (0 < len(names) == len(self.request.features) <= MAX_FEATURES):
            raise ValueError("invalid feature count or duplicate feature")
        if any(feature.value is not None and (isinstance(feature.value, bool) or not isfinite(feature.value))
               for feature in self.request.features):
            raise ValueError("feature value must be finite or missing")
        if self.status == "unavailable" and (not self.reason or self.value is not None or self.uncertainty_interval is not None):
            raise ValueError("unavailable predictions carry a reason and no numeric prediction")
        if self.status == "available" and (self.value is None or not isfinite(self.value) or self.reason):
            raise ValueError("available predictions require a finite value")
        if self.uncertainty_interval is not None:
            low, high = self.uncertainty_interval
            if not (self.calibration_sha256 and re.fullmatch(r"[a-f0-9]{64}", self.calibration_sha256)
                    and isfinite(low) and isfinite(high) and low <= self.value <= high):
                raise ValueError("uncertainty requires matching calibration and a valid interval")
