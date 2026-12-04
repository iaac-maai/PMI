"""Validate native worker job envelopes. This module has no executor."""
from dataclasses import dataclass
import re


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}",value) is not None


@dataclass(frozen=True)
class NativeJob:
    project_id: str
    revision_id: str
    source_sha256: str
    engine_sha256: str
    lease_id: str
    kind: str = "verify_synthetic_bytes"
    scope: str = "hypothetical_fixture_only"
    real_project_eligible: bool = False

    def __post_init__(self):
        if not self.project_id or not self.revision_id or not self.lease_id:
            raise ValueError("Missing job binding")
        if not digest(self.source_sha256) or not digest(self.engine_sha256):
            raise ValueError("Missing or invalid fingerprint")
        if (self.kind != "verify_synthetic_bytes" or self.scope != "hypothetical_fixture_only"
                or self.real_project_eligible is not False):
            raise ValueError("Unsupported native job scope")

    def verify_receipt(self, receipt):
        keys = ("project_id","revision_id","source_sha256","engine_sha256","lease_id","scope","kind")
        return (
            all(receipt.get(key) == getattr(self,key) for key in keys)
            and receipt.get("real_project_eligible") is False
            and digest(receipt.get("artifact_sha256"))
        )
