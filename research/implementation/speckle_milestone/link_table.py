"""M4-A link table: IFC GlobalId -> activities, Speckle and viewer identifiers.

Standard library only. Builds an offline (always ``local_only``) link table from a
fresh milestone bundle (``viewer.json`` and ``ifc_identities.json``) and validates
link tables against that bundle. Contract: ``docs/contracts/m4_link_table_contract.md``.

The evidence-record schema used for ``speckle_identity_verified`` and
``viewer_selection_verified`` rows is PROPOSED, pending M3/M4 live results. The
validator checks the structure and consistency of evidence records only; it
cannot prove that a recorded artifact is genuine.
"""
import argparse
from collections import namedtuple
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

CONTRACT_VERSION = "pmi-m4-link-table/1"
SCOPE = "hypothetical_fixture_only"
EVIDENCE_SCHEMA_STATUS = "PROPOSED_pending_M3_M4_live_results"
SUPPORTED_VIEWER_CONTRACTS = ("pmi-ifc4d-viewer/1",)

LOCAL_ONLY = "local_only"
IDENTITY_VERIFIED = "speckle_identity_verified"
SELECTION_VERIFIED = "viewer_selection_verified"
LINK_STATUSES = (LOCAL_ONLY, IDENTITY_VERIFIED, SELECTION_VERIFIED)

TABLE_FIELDS = ("contract_version", "scope", "real_project_eligible", "evidence_schema_status",
                "provenance", "rows")
PROVENANCE_FIELDS = ("viewer_json_sha256", "ifc_identities_json_sha256", "source_ifc_sha256",
                     "viewer_contract_version")
ROW_FIELDS = ("global_id", "activity_ids", "speckle_application_id", "viewer_object_id",
              "link_status", "evidence")

IDENTITY_KIND = "speckle_identity"
SELECTION_KIND = "viewer_selection"
COMMON_EVIDENCE_FIELDS = ("kind", "recorded_at", "speckle_project_id", "speckle_model_id",
                          "speckle_version_id", "source_ifc_sha256", "artifact_sha256")
EVIDENCE_FIELDS = {
    IDENTITY_KIND: COMMON_EVIDENCE_FIELDS + ("speckle_application_id",),
    SELECTION_KIND: COMMON_EVIDENCE_FIELDS + ("viewer_object_id", "directions"),
}
SELECTION_DIRECTIONS = ["activity_to_element", "element_to_activity"]
REQUIRED_KINDS = {
    LOCAL_ONLY: (),
    IDENTITY_VERIFIED: (IDENTITY_KIND,),
    SELECTION_VERIFIED: (IDENTITY_KIND, SELECTION_KIND),
}

GUID = re.compile(r"[0-3][0-9A-Za-z_$]{21}")
SHA256 = re.compile(r"[0-9a-f]{64}")
SPECKLE_IDENTIFIER = re.compile(r"[a-zA-Z0-9_-]{1,100}")
OPAQUE_ID = re.compile(r"[^\s\x00-\x1f\x7f]{1,256}")

Bundle = namedtuple("Bundle", "viewer identities viewer_sha256 identities_sha256")
Bundle.__doc__ = ("Loaded bundle inputs: parsed viewer.json and ifc_identities.json plus the "
                  "SHA-256 of their exact bytes.")


class LinkTableError(ValueError):
    """Raised when a bundle cannot support a link table."""


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _read_json(path):
    try:
        data = path.read_bytes()
    except OSError as error:
        raise LinkTableError(f"bundle file not readable: {path.name} ({type(error).__name__})") from None
    try:
        return data, json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise LinkTableError(f"bundle file is not valid JSON: {path.name}") from None


def load_bundle(bundle_dir):
    """Read and check ``viewer.json`` / ``ifc_identities.json``; return a :class:`Bundle`."""
    bundle_dir = Path(bundle_dir)
    viewer_bytes, viewer = _read_json(bundle_dir / "viewer.json")
    identities_bytes, identities = _read_json(bundle_dir / "ifc_identities.json")
    bundle = Bundle(viewer, identities, _sha256(viewer_bytes), _sha256(identities_bytes))
    check_bundle(bundle)
    provenance_path = bundle_dir / "provenance.json"
    if provenance_path.exists():
        _, provenance = _read_json(provenance_path)
        if not isinstance(provenance, dict):
            raise LinkTableError("provenance.json must be a JSON object")
        if "viewer_sha256" in provenance and provenance["viewer_sha256"] != bundle.viewer_sha256:
            raise LinkTableError("provenance.json viewer_sha256 does not match viewer.json bytes")
        if ("source_ifc_sha256" in provenance
                and provenance["source_ifc_sha256"] != identities["source_ifc_sha256"]):
            raise LinkTableError("provenance.json source_ifc_sha256 does not match ifc_identities.json")
    return bundle


def check_bundle(bundle):
    """Raise :class:`LinkTableError` unless the bundle inputs are mutually consistent."""
    viewer, identities = bundle.viewer, bundle.identities
    if not isinstance(identities, dict) or not isinstance(viewer, dict):
        raise LinkTableError("viewer.json and ifc_identities.json must be JSON objects")
    source = identities.get("source_ifc_sha256")
    if not isinstance(source, str) or not SHA256.fullmatch(source):
        raise LinkTableError("ifc_identities.json source_ifc_sha256 must be a lowercase SHA-256 hex digest")
    ids = identities.get("global_ids")
    if not isinstance(ids, list) or not ids:
        raise LinkTableError("ifc_identities.json global_ids must be a non-empty list")
    for guid in ids:
        if not isinstance(guid, str) or not GUID.fullmatch(guid):
            raise LinkTableError(f"ifc_identities.json contains a malformed GlobalId: {guid!r}")
    if len(set(ids)) != len(ids):
        raise LinkTableError("ifc_identities.json contains a duplicate GlobalId")
    if viewer.get("contract_version") not in SUPPORTED_VIEWER_CONTRACTS:
        raise LinkTableError(f"viewer.json contract_version {viewer.get('contract_version')!r} is not supported")
    status = viewer.get("status")
    if not isinstance(status, dict):
        raise LinkTableError("viewer.json status must be an object")
    if status.get("RealProjectEligible") is not False:
        raise LinkTableError("viewer.json status RealProjectEligible must be false")
    if status.get("InputState") != "hypothetical_fixture":
        raise LinkTableError("viewer.json status InputState must be hypothetical_fixture")
    if status.get("SourceIfcSha256") != source:
        raise LinkTableError("viewer.json status SourceIfcSha256 does not match ifc_identities.json")
    activities = viewer.get("activities_by_id")
    mapping = viewer.get("activity_ids_by_element_global_id")
    if not isinstance(activities, dict) or not isinstance(mapping, dict):
        raise LinkTableError("viewer.json needs activities_by_id and activity_ids_by_element_global_id objects")
    expected = set(ids)
    for guid in sorted(set(mapping) - expected):
        raise LinkTableError(f"viewer mapping GlobalId {guid!r} is not in ifc_identities.json")
    for guid in sorted(expected - set(mapping)):
        raise LinkTableError(f"GlobalId {guid!r} is missing from viewer activity_ids_by_element_global_id")
    for guid in sorted(mapping):
        listed = mapping[guid]
        if (not isinstance(listed, list) or not all(isinstance(a, str) for a in listed)
                or len(set(listed)) != len(listed)):
            raise LinkTableError(f"viewer mapping for {guid!r} must be a list of unique activity ids")
        for activity_id in listed:
            if activity_id not in activities:
                raise LinkTableError(f"viewer mapping activity {activity_id!r} is not in activities_by_id")


def build_link_table(bundle_dir):
    """Build the offline link table. Every row is ``local_only``; no IDs are invented."""
    bundle = load_bundle(bundle_dir)
    mapping = bundle.viewer["activity_ids_by_element_global_id"]
    rows = [{
        "global_id": guid,
        "activity_ids": sorted(mapping[guid]),
        "speckle_application_id": None,
        "viewer_object_id": None,
        "link_status": LOCAL_ONLY,
        "evidence": [],
    } for guid in sorted(bundle.identities["global_ids"])]
    return {
        "contract_version": CONTRACT_VERSION,
        "scope": SCOPE,
        "real_project_eligible": False,
        "evidence_schema_status": EVIDENCE_SCHEMA_STATUS,
        "provenance": {
            "viewer_json_sha256": bundle.viewer_sha256,
            "ifc_identities_json_sha256": bundle.identities_sha256,
            "source_ifc_sha256": bundle.identities["source_ifc_sha256"],
            "viewer_contract_version": bundle.viewer["contract_version"],
        },
        "rows": rows,
    }


def dumps_link_table(table):
    """Canonical, deterministic UTF-8 JSON bytes (sorted keys, LF, trailing newline)."""
    return (json.dumps(table, indent=2, sort_keys=True, ensure_ascii=True) + "\n").encode("utf-8")


def _fields_error(where, value, fields):
    if not isinstance(value, dict):
        return f"{where} must be a JSON object"
    if set(value) != set(fields):
        missing = sorted(set(fields) - set(value))
        extra = sorted(set(value) - set(fields))
        return f"{where} fields mismatch (missing {missing}, unexpected {extra})"
    return None


def _opaque_id_ok(value):
    return isinstance(value, str) and OPAQUE_ID.fullmatch(value) is not None


def _timestamp_ok(value):
    if not isinstance(value, str):
        return False
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return False
    return parsed.tzinfo is not None and parsed.utcoffset() is not None


def _check_record(where, record, row, source):
    error = _fields_error(where, record, EVIDENCE_FIELDS[record["kind"]])
    if error:
        return [error]
    errors = []
    if not _timestamp_ok(record["recorded_at"]):
        errors.append(f"{where} recorded_at must be an ISO 8601 timestamp with a timezone offset")
    for name in ("speckle_project_id", "speckle_model_id", "speckle_version_id"):
        if not isinstance(record[name], str) or not SPECKLE_IDENTIFIER.fullmatch(record[name]):
            errors.append(f"{where} {name} is not a valid pinned Speckle identifier")
    if record["source_ifc_sha256"] != source:
        errors.append(f"{where} source_ifc_sha256 does not match the bundle source IFC")
    if not isinstance(record["artifact_sha256"], str) or not SHA256.fullmatch(record["artifact_sha256"]):
        errors.append(f"{where} artifact_sha256 must be a lowercase SHA-256 hex digest")
    if record["kind"] == IDENTITY_KIND and record["speckle_application_id"] != row["speckle_application_id"]:
        errors.append(f"{where} speckle_application_id does not match the row")
    if record["kind"] == SELECTION_KIND:
        if record["viewer_object_id"] != row["viewer_object_id"]:
            errors.append(f"{where} viewer_object_id does not match the row")
        if (not isinstance(record["directions"], list)
                or sorted(map(str, record["directions"])) != SELECTION_DIRECTIONS
                or len(record["directions"]) != len(SELECTION_DIRECTIONS)):
            errors.append(f"{where} directions must contain exactly {SELECTION_DIRECTIONS}")
    return errors


def _check_status(where, row, source):
    status = row["link_status"]
    evidence = row["evidence"]
    if not isinstance(evidence, list):
        return [f"{where} evidence must be a list"]
    if status == LOCAL_ONLY:
        errors = []
        if row["speckle_application_id"] is not None or row["viewer_object_id"] is not None:
            errors.append(f"{where} local_only rows must have null speckle_application_id and viewer_object_id")
        if evidence:
            errors.append(f"{where} local_only rows must have empty evidence")
        return errors
    errors = []
    if not _opaque_id_ok(row["speckle_application_id"]):
        errors.append(f"{where} {status} requires a non-empty speckle_application_id without whitespace")
    if status == IDENTITY_VERIFIED and row["viewer_object_id"] is not None:
        errors.append(f"{where} speckle_identity_verified rows must have null viewer_object_id "
                      "(no selection proof)")
    if status == SELECTION_VERIFIED and not _opaque_id_ok(row["viewer_object_id"]):
        errors.append(f"{where} viewer_selection_verified requires a non-empty viewer_object_id without whitespace")
    by_kind = {}
    for index, record in enumerate(evidence):
        record_where = f"{where} evidence[{index}]"
        kind = record.get("kind") if isinstance(record, dict) else None
        if not isinstance(kind, str) or kind not in EVIDENCE_FIELDS:
            errors.append(f"{record_where} has unknown evidence kind {kind!r}")
            continue
        if kind not in REQUIRED_KINDS[status]:
            errors.append(f"{record_where} kind {kind} is not allowed for link_status {status}")
            continue
        if kind in by_kind:
            errors.append(f"{where} has more than one {kind} evidence record")
            continue
        by_kind[kind] = record
        errors.extend(_check_record(record_where, record, row, source))
    for kind in REQUIRED_KINDS[status]:
        if kind not in by_kind:
            errors.append(f"{where} {status} requires a {kind} evidence record")
    if len(by_kind) == 2 and all(isinstance(r, dict) for r in by_kind.values()):
        # Compare by equality (values may be malformed, unhashable JSON types).
        pins = [[r.get(n) for n in ("speckle_project_id", "speckle_model_id", "speckle_version_id")]
                for r in by_kind.values()]
        if pins[0] != pins[1]:
            errors.append(f"{where} evidence records must reference the same Speckle project/model/version")
    return errors


def validate_link_table(table, source):
    """Return a list of error strings (empty means valid).

    ``source`` is a bundle directory (path) or a loaded :class:`Bundle`.
    """
    try:
        if isinstance(source, Bundle):
            check_bundle(source)
            bundle = source
        else:
            bundle = load_bundle(source)
    except LinkTableError as error:
        return [f"bundle: {error}"]
    if not isinstance(table, dict):
        return ["table must be a JSON object"]
    error = _fields_error("table", table, TABLE_FIELDS)
    if error:
        return [error]
    errors = []
    if table["contract_version"] != CONTRACT_VERSION:
        errors.append(f"contract_version must be {CONTRACT_VERSION!r}")
    if table["scope"] != SCOPE:
        errors.append(f"scope must be {SCOPE!r}")
    if table["real_project_eligible"] is not False:
        errors.append("real_project_eligible must be the boolean false")
    if table["evidence_schema_status"] != EVIDENCE_SCHEMA_STATUS:
        errors.append(f"evidence_schema_status must be {EVIDENCE_SCHEMA_STATUS!r}")
    source_sha = bundle.identities["source_ifc_sha256"]
    provenance = table["provenance"]
    error = _fields_error("provenance", provenance, PROVENANCE_FIELDS)
    if error:
        errors.append(error)
    else:
        expected = {
            "viewer_json_sha256": bundle.viewer_sha256,
            "ifc_identities_json_sha256": bundle.identities_sha256,
            "source_ifc_sha256": source_sha,
            "viewer_contract_version": bundle.viewer["contract_version"],
        }
        for name, value in expected.items():
            if provenance[name] != value:
                errors.append(f"provenance {name} does not match the bundle")

    rows = table["rows"]
    if not isinstance(rows, list):
        return errors + ["rows must be a list"]
    expected_ids = set(bundle.identities["global_ids"])
    activities = bundle.viewer["activities_by_id"]
    mapping = bundle.viewer["activity_ids_by_element_global_id"]
    seen = set()
    seen_ids = {"speckle_application_id": {}, "viewer_object_id": {}}
    order = []
    for index, row in enumerate(rows):
        where = f"rows[{index}]"
        error = _fields_error(where, row, ROW_FIELDS)
        if error:
            errors.append(error)
            continue
        guid = row["global_id"]
        if not isinstance(guid, str) or not GUID.fullmatch(guid):
            errors.append(f"{where} global_id {guid!r} is malformed")
            continue
        where = f"rows[{index}] ({guid})"
        order.append(guid)
        if guid in seen:
            errors.append(f"{where} duplicate global_id row")
            continue
        seen.add(guid)
        if guid not in expected_ids:
            errors.append(f"{where} global_id is not in ifc_identities.json")
        listed = row["activity_ids"]
        if not isinstance(listed, list) or not all(isinstance(a, str) for a in listed):
            errors.append(f"{where} activity_ids must be a list of strings")
        else:
            for activity_id in listed:
                if activity_id not in activities:
                    errors.append(f"{where} activity {activity_id!r} is not in viewer activities_by_id")
            if listed != sorted(set(listed)):
                errors.append(f"{where} activity_ids must be sorted and unique")
            if guid in mapping and sorted(set(listed)) != sorted(mapping[guid]):
                errors.append(f"{where} activity_ids do not match the viewer mapping")
        if not isinstance(row["link_status"], str) or row["link_status"] not in LINK_STATUSES:
            errors.append(f"{where} has unknown link_status {row['link_status']!r}")
        else:
            errors.extend(_check_status(where, row, source_sha))
        for name, owners in seen_ids.items():
            value = row[name]
            if not isinstance(value, str):
                # null is allowed; other types are rejected by the status checks, not tracked here.
                continue
            if value in owners:
                errors.append(f"{where} duplicate {name} (also used by {owners[value]})")
            else:
                owners[value] = guid
    for guid in sorted(expected_ids - seen):
        errors.append(f"GlobalId {guid} from ifc_identities.json is missing from rows")
    if order != sorted(order):
        errors.append("rows must be sorted by global_id")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build and validate an offline M4-A link table.")
    parser.add_argument("--bundle", required=True, type=Path, help="Fresh milestone bundle directory.")
    parser.add_argument("--output", required=True, type=Path,
                        help="New JSON file to write; must not exist; its parent must exist.")
    args = parser.parse_args(argv)
    output = args.output
    if output.exists():
        print(f"link table refused: output already exists: {output}", file=sys.stderr)
        return 1
    if not output.parent.is_dir():
        print(f"link table refused: output directory does not exist: {output.parent}", file=sys.stderr)
        return 1
    try:
        table = build_link_table(args.bundle)
    except LinkTableError as error:
        print(f"link table refused: {error}", file=sys.stderr)
        return 1
    errors = validate_link_table(table, args.bundle)
    if errors:
        for error in errors:
            print(f"link table invalid: {error}", file=sys.stderr)
        return 1
    try:
        with open(output, "xb") as handle:
            handle.write(dumps_link_table(table))
    except FileExistsError:
        print(f"link table refused: output already exists: {output}", file=sys.stderr)
        return 1
    statuses = sorted({row["link_status"] for row in table["rows"]})
    print(f"link table written: {output} ({len(table['rows'])} rows, link_status {statuses}, "
          f"scope {SCOPE}, real_project_eligible false)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
