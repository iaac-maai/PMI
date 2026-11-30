"""Offline S4 identity evidence and conformance checks for the existing renderer."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from pmi_core.adapters.s4_conformance import schedule_issues, with_capacity_display

CROSSWALK_SHA256 = "dc9b60ee949ee8044f821e0e78921dee5d71f804399fa1a1527daf8b129280b4"
IDENTIFIERS = ("ifc_global_id_computational", "pmi_element_id", "speckle_application_id")


def offline_identity(crosswalk_bytes, bindings, *, expected_sha256=CROSSWALK_SHA256):
    """Validate an exact, version-bound crosswalk against qualified source element sets."""
    digest = sha256(crosswalk_bytes).hexdigest()
    if digest != expected_sha256:
        raise ValueError("S4 identity crosswalk digest mismatch")
    grouped = {version: [] for version in bindings}
    for row in csv.DictReader(StringIO(crosswalk_bytes.decode("utf-8-sig"))):
        version = row.get("version_label")
        if version not in grouped or row.get("computational_ifc_sha256") != bindings[version]["source_sha256"]:
            raise ValueError("Crosswalk version or IFC source mismatch")
        if any(not row.get(key) for key in IDENTIFIERS):
            raise ValueError("Crosswalk row has a missing identifier")
        grouped[version].append({key: row[key] for key in IDENTIFIERS})
    output = {}
    for version, rows in sorted(grouped.items()):
        for field in IDENTIFIERS:
            if len({row[field] for row in rows}) != len(rows):
                raise ValueError(f"Duplicate {field} in {version}")
        if {row[IDENTIFIERS[0]] for row in rows} != set(bindings[version]["element_global_ids"]):
            raise ValueError(f"Crosswalk coverage differs from registered IFC: {version}")
        output[version] = {"source_ifc_sha256": bindings[version]["source_sha256"],
                           "rows": sorted(rows, key=lambda row: row[IDENTIFIERS[0]])}
    return {"contract_version": "pmi-m4-link-table/2-offline-evidence", "crosswalk_sha256": digest,
            "versions": output, "offline_identity": "offline_crosswalk_digest_verified",
            "pmi_renderer_selection": "not_run", "official_speckle_viewer": "not_run",
            "real_project_eligible": False}


def renderer_handoff(version, schedule, manifest, viewer, identity, approval_ids, adapted):
    """Accept a time- and identity-consistent local payload from an existing S4 adapter."""
    binding = identity["versions"][version]
    source = binding["source_ifc_sha256"]
    gids = {row[IDENTIFIERS[0]] for row in binding["rows"]}
    issues = schedule_issues(schedule, manifest, source_sha256=source,
                             approval_ids=approval_ids, known_global_ids=gids)
    if viewer.get("contract_version") != "pmi-ifc4d-viewer/1":
        issues.append("VIEWER_CONTRACT_MISMATCH")
    status = viewer.get("status")
    if (status is None and adapted.get("fixture") is not True) or (status is not None and (
            not isinstance(status, dict) or status.get("SourceIfcSha256") != source
            or status.get("RealProjectEligible") is not False)):
        issues.append("VIEWER_SOURCE_OR_SCOPE_MISMATCH")
    activity_ids = {row.get("activity_id") for row in schedule.get("activities", ())}
    by_activity = viewer.get("activities_by_id", {})
    by_element = viewer.get("activity_ids_by_element_global_id", {})
    if (not isinstance(by_activity, dict) or not isinstance(by_element, dict)
            or set(by_activity) - activity_ids or set(by_element) - gids
            or any(not isinstance(row, dict) or set(row.get("element_global_ids") or ()) - gids
                   for row in by_activity.values())
            or any(not isinstance(ids, list) or set(ids) - activity_ids for ids in by_element.values())):
        issues.append("VIEWER_IDENTITY_MISMATCH")
    summary = adapted.get("summary") or {}
    if (adapted.get("status") != "AVAILABLE" or summary.get("source_ifc_sha256") != source
            or adapted.get("version") != version):
        issues.append("S4_ADAPTER_PAYLOAD_MISMATCH")
    return {"status": "REJECTED" if issues else "CONFORMANT", "issues": issues,
            "viewer_payload": None if issues else with_capacity_display(adapted, schedule),
            "official_speckle_viewer": "not_run"}

def load_renderer_bundle(version, folder, crosswalk_path, identity, approval_ids, adapter):
    """Read the producer bundle, run Ahmed's adapter, and validate the returned local payload."""
    folder, crosswalk_path = Path(folder), Path(crosswalk_path)
    files = {key: folder / f"{key}.json" for key in ("schedule", "manifest", "viewer")}
    before = {key: file.read_bytes() for key, file in files.items()}
    crosswalk = crosswalk_path.read_bytes()
    if sha256(crosswalk).hexdigest() != identity["crosswalk_sha256"]:
        return {"status": "REJECTED", "issues": ["CROSSWALK_CHANGED"], "viewer_payload": None}
    documents = {key: json.loads(value) for key, value in before.items()}
    adapted = adapter.adapt(version, folder, adapter.load_identity(crosswalk_path))
    if any(file.read_bytes() != before[key] for key, file in files.items()) or crosswalk_path.read_bytes() != crosswalk:
        return {"status": "REJECTED", "issues": ["VIEWER_BUNDLE_CHANGED"], "viewer_payload": None}
    return renderer_handoff(version, documents["schedule"], documents["manifest"], documents["viewer"],
                            identity, approval_ids, adapted)
