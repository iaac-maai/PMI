"""Versioned project and revision context for the isolated PMI jury API."""

from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
S4 = {
    "V1": "f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109",
    "V2": "bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc",
}
EXTERNAL = {
    "V1": "b347a2c8aa8fff6db896a4417a9c50c22ac0ccd7c5cfc22b99b8d29336c606ed",
    "V3": "4bc0bf9e8dcd89f923810797a2ff0b2c4d6c2d5be1138b35fb77773d748f4561",
}
R0 = {"5-minute": "8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c"}
REGISTRY = {"s4": S4, "external-ifc2x3": EXTERNAL, "r0-reference": R0}
HEX = re.compile(r"[0-9a-f]{64}\Z")
GUID = re.compile(r"[0-3][0-9A-Za-z_$]{21}\Z")
LIMIT = "D13 is active. Candidate scope is hypothetical. All 88 engineering approvals are pending."


class APIError(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def context(project=None, revision=None, digest=None, *, status="not_applicable", ready=True, limits=()):
    return {
        "project": project, "revision": revision, "source_model_sha256": digest,
        "evidence_version": "pmi-integrated-evidence/1",
        "qualification_status": status, "service_ready": ready,
        "scope": "hypothetical_fixture_only", "real_project_eligible": False,
        "limitations": [LIMIT, *limits],
    }


def registered_context(project, revision, **kwargs):
    try:
        digest = REGISTRY[project][revision]
    except KeyError:
        raise APIError(404, "Unknown project or revision.") from None
    status = "geometry_and_untimed_evidence" if project == "s4" else (
        "authenticated_controlled_reference" if project == "r0-reference" else "architecture_only")
    return context(project, revision, digest, status=status, **kwargs)


def project_inventory():
    return [{"project": project, "revisions": [registered_context(project, version) for version in versions]}
            for project, versions in REGISTRY.items()]


def upload_context(report, original_sha, revised_sha):
    sides = {"original": original_sha, "revised": revised_sha}
    for role, digest in sides.items():
        if not HEX.fullmatch(digest) or report.get(role, {}).get("sha256") != digest:
            raise APIError(422, "Comparison output did not bind the uploaded bytes.")
    for project, versions in REGISTRY.items():
        if project == "r0-reference":
            continue
        by_hash = {digest: revision for revision, digest in versions.items()}
        if all(digest in by_hash for digest in sides.values()):
            binding = {role: registered_context(project, by_hash[digest]) for role, digest in sides.items()}
            break
    else:
        token = sha256((original_sha + revised_sha).encode("ascii")).hexdigest()
        binding = {role: context("upload-" + token, role, digest, status="architecture_only")
                   for role, digest in sides.items()}
    return {"original": binding["original"], "revised": binding["revised"],
            "can_link_registered_engineering": binding["revised"]["project"] == "s4"}


def read_json(path):
    try:
        return json.loads(path.read_bytes())
    except (OSError, ValueError):
        raise APIError(503, "This evidence file is unavailable.") from None


def s4_evidence(kind, revision):
    expected = S4[revision]
    files = {"engineering": ("evidence.json", "pmi-s4-engineering-evidence-v1"),
             "dependencies": ("dependency_preview.json", "pmi-s4-dependency-preview-v1")}
    filename, schema = files[kind]
    document = read_json(HERE / "engineering" / filename)
    row = document.get("versions", {}).get(revision, {})
    if (document.get("schema_version") != schema or document.get("project_id") != "s4"
            or document.get("scope") != "hypothetical_fixture_only"
            or document.get("real_project_eligible") is not False or row.get("source_sha256") != expected):
        raise APIError(503, "The evidence source fingerprint or schema does not match the requested revision.")
    return row


def s4_comparison(revision, *, geometry):
    document = read_json(HERE / "ifc" / "evidence" / "s4_native_comparison.json")
    pair = upload_context(document, S4["V1"], S4["V2"])
    role = "original" if revision == "V1" else "revised"
    if geometry:
        meshes = document.get("meshes", {}).get(role)
        if not isinstance(meshes, dict):
            raise APIError(503, "This revision has no recorded meshes.")
        return {"side": role, "vertices_unit": "m", "meshes": meshes,
                "source": "recorded_native_ifc4_comparison"}
    return {"contexts": pair, **{key: value for key, value in document.items() if key != "meshes"},
            "source": "recorded_native_ifc4_comparison"}


def phase_a_status():
    return {
        "implementation": "C02",
        "official_results": "pending",
        "official_run_authorized": False,
        "research_scope": "synthetic GraphSAGE experiment and controlled readiness",
        "runtime_review": "independent controls complete with limitations",
        "o4_scratch_unittest": {"passed": 101, "skipped": 0, "scope": "scratch mirror"},
        "deferred_launcher_smoke": "not executed",
        "source": "docs/verification/2026-12-01_1730_claude_checkpoint.md",
    }
