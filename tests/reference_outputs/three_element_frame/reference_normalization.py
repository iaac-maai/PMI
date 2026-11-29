"""Verify, normalize and compare the frozen Speckle-milestone 3-element reference outputs.

This module is test infrastructure only. It never modifies a bundle: it reads the 27 files of one
``research.implementation.speckle_milestone.application`` output folder, verifies them, and produces
normalized bytes that can be compared with ``reference_hashes.json``.

Normalization is deliberately narrow and is always preceded by verification:

R1  Evidence identity. Evidence ids are ``uuid5`` values of a locator that contains the random
    temporary bundle folder. Before relabelling, every id is recomputed from its record (the scheme
    mirrors ``pmi_core.schemas.bim.stable_id`` and ``pmi_core.validation.bim.Evidence``), ids must be
    unique, every reference (``*evidence_ids``, ``input_ids``) must resolve exactly once, no record may be
    orphaned, ``evidence.csv`` must equal ``import.json`` evidence, and every raw byte occurrence must
    sit at an accounted position. Only then is each id replaced by ``<evidence:Ennn>`` (position in the
    ``import.json`` evidence list) and the bundle URI by ``<bundle>/source.ifc``.
R2  Solver runtime diagnostics: ``schedule.json`` ``proof.*runtime_seconds`` values are replaced by a
    removal token after checking they are finite, non-negative and exist only under ``proof``.
R3  Derived digests. Each digest is first recomputed from the bytes of its referent. Only a value that
    equals the referent digest is replaced by ``<verified:referent>``; a wrong value is reported and kept,
    so the file hash fails as well. Any 64-hex string in an R3 file that is not a registered site fails.

Nothing else is ever rewritten. CP-SAT dates are only masked to *classify* a mismatch (never to pass).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = Path(__file__).resolve().with_name("reference_hashes.json")
SOURCE_SHA = "d06a3a78649e0e401be7faeaf148321a317dcfb8aa11ba13211a38fc2680b467"

EXPECTED_FILES = (
    "construction/activities.csv", "construction/catalogue_options.csv", "construction/classifications.csv",
    "construction/construction.json", "construction/dependencies.csv", "construction/diagnostics.csv",
    "construction/elements.csv", "construction/evidence.csv", "construction/geometry.csv",
    "construction/graph_issues.csv", "construction/import.json", "construction/materials.csv",
    "construction/packages.csv", "construction/quantities.csv", "construction/quantity_requirements.csv",
    "construction/readiness.csv", "construction/report.html", "construction/spatial.csv",
    "engineering_handover.json", "ifc_identities.json", "manifest.json", "provenance.json",
    "round_trip.json", "schedule.json", "scheduled.ifc", "source.ifc", "viewer.json",
)

RULES = {
    "R1": "Evidence identity: verified evidence ids relabelled <evidence:Ennn> by position in import.json "
          "evidence; the temporary bundle file URI replaced by <bundle>/source.ifc.",
    "R2": "Solver runtime diagnostics: schedule.json proof.*runtime_seconds values replaced by <removed:R2>.",
    "R3": "Derived digests: values verified equal to sha256(referent bytes) replaced by <verified:referent>.",
}

# Which rules apply to which file is fixed policy, not inferred from content.
FILE_RULES = {
    "construction/import.json": ("R1",), "construction/construction.json": ("R1",),
    "construction/evidence.csv": ("R1",), "construction/classifications.csv": ("R1",),
    "construction/elements.csv": ("R1",), "construction/materials.csv": ("R1",),
    "construction/quantities.csv": ("R1",), "construction/quantity_requirements.csv": ("R1",),
    "construction/spatial.csv": ("R1",),
    "schedule.json": ("R2", "R3"), "provenance.json": ("R3",), "round_trip.json": ("R3",),
    "viewer.json": ("R3",), "scheduled.ifc": ("R3",),
}

# R1 positions. JSON: key names whose list values are evidence references, anywhere in the file.
R1_JSON_REFERENCE_KEYS = {
    "construction/import.json": {"evidence_ids"},
    "construction/construction.json": {"evidence_ids", "element_evidence_ids", "material_evidence_ids"},
}
R1_CSV_REFERENCE_COLUMNS = {
    "construction/evidence.csv": {"input_ids"},
    "construction/classifications.csv": {"element_evidence_ids", "material_evidence_ids"},
    "construction/elements.csv": {"evidence_ids"}, "construction/materials.csv": {"evidence_ids"},
    "construction/quantities.csv": {"evidence_ids"},
    "construction/quantity_requirements.csv": {"evidence_ids"}, "construction/spatial.csv": {"evidence_ids"},
}
# CSV tables that mirror an import.json / construction.json collection (cross-file consistency).
R1_CSV_MIRRORS = {
    "construction/elements.csv": ("construction/import.json", "elements", "id", ("evidence_ids",)),
    "construction/spatial.csv": ("construction/import.json", "spatial_elements", "id", ("evidence_ids",)),
    "construction/materials.csv": ("construction/import.json", "materials", "id", ("evidence_ids",)),
    "construction/quantities.csv": ("construction/import.json", "quantities", "id", ("evidence_ids",)),
    "construction/classifications.csv": ("construction/construction.json", "classifications", "element_id",
                                         ("element_evidence_ids", "material_evidence_ids")),
    "construction/quantity_requirements.csv": ("construction/construction.json", "quantity_requirements",
                                               None, ("evidence_ids",)),
}
EVIDENCE_FIELDS = ("id", "kind", "locator", "version", "input_ids", "sha256", "formula")

# R3 sites: (file, JSON path or "ifc:ScheduleSha256", referent, normalize?). A referent starting with
# "repo:" is a repository file; the others are bundle files.
R3_SITES = (
    ("provenance.json", ("source_ifc_sha256",), "source.ifc", False),
    ("provenance.json", ("manifest_sha256",), "manifest.json", False),
    ("provenance.json", ("handover_sha256",), "engineering_handover.json", False),
    ("provenance.json", ("approval_sha256", "research/validation/engineering_approval_review/"
                         "priority_approval_register.csv"),
     "repo:research/validation/engineering_approval_review/priority_approval_register.csv", False),
    ("provenance.json", ("approval_sha256", "research/validation/stage5_4a_independent_verification/"
                         "engineering_approval_addendum.csv"),
     "repo:research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv", False),
    ("provenance.json", ("canonical_bim_sha256",), "construction/import.json", True),
    ("provenance.json", ("construction_sha256",), "construction/construction.json", True),
    ("provenance.json", ("schedule_sha256",), "schedule.json", True),
    ("provenance.json", ("ifc4d_sha256",), "scheduled.ifc", True),
    ("provenance.json", ("viewer_sha256",), "viewer.json", True),
    ("provenance.json", ("round_trip_sha256",), "round_trip.json", True),
    ("schedule.json", ("source_ifc_sha256",), "source.ifc", False),
    ("schedule.json", ("evidence", "source_ifc_sha256"), "source.ifc", False),
    ("schedule.json", ("evidence", "manifest_sha256"), "manifest.json", False),
    ("schedule.json", ("evidence", "handover_sha256"), "engineering_handover.json", False),
    ("schedule.json", ("evidence", "approval_sha256", "research/validation/engineering_approval_review/"
                       "priority_approval_register.csv"),
     "repo:research/validation/engineering_approval_review/priority_approval_register.csv", False),
    ("schedule.json", ("evidence", "approval_sha256", "research/validation/stage5_4a_independent_verification/"
                       "engineering_approval_addendum.csv"),
     "repo:research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv", False),
    ("schedule.json", ("evidence", "canonical_bim_sha256"), "construction/import.json", True),
    ("schedule.json", ("evidence", "construction_sha256"), "construction/construction.json", True),
    ("round_trip.json", ("output_ifc_sha256",), "scheduled.ifc", True),
    ("round_trip.json", ("provenance", "ScheduleSha256"), "schedule.json", True),
    ("round_trip.json", ("provenance", "SourceIfcSha256"), "source.ifc", False),
    ("viewer.json", ("model", "sha256"), "scheduled.ifc", True),
    ("viewer.json", ("status", "ScheduleSha256"), "schedule.json", True),
    ("viewer.json", ("status", "SourceIfcSha256"), "source.ifc", False),
    ("scheduled.ifc", "ifc:ScheduleSha256", "schedule.json", True),
    ("scheduled.ifc", "ifc:SourceIfcSha256", "source.ifc", False),
)

HEX64 = re.compile(rb"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
RUNTIME_KEY = re.compile(r"runtime_seconds$")
RUNTIME_BYTES = re.compile(rb'("(?:[a-z_]*_)?runtime_seconds": )(-?[0-9][0-9.eE+-]*)')
IFC_PROPERTY = r"IFCPROPERTYSINGLEVALUE\('{name}',\$,IFCTEXT\('([0-9a-f]{{64}})'\),\$\)"
IFC_TASKTIME = re.compile(rb"^#(\d+)=IFCTASKTIME\(\$,\.PREDICTED\.,\$,\$,\$,'([^']*)','([^']*)'", re.M)
IFC_TASKTIME_MASK = re.compile(rb"(=IFCTASKTIME\(\$,\.PREDICTED\.,\$,\$,\$,)'[^']*','[^']*'")
IFC_TASK = re.compile(rb"^#\d+=IFCTASK\('[^']*',\$,'[^']*','(?:[^']|'')*',\$,'([^']*)',.*,#(\d+),\.CONSTRUCTION\.\);",
                      re.M)
CPSAT_MASKED_FILES = ("schedule.json", "viewer.json", "scheduled.ifc")
VALID_ALTERNATIVE = "CPSAT_DATE_DRIFT_VALID_ALTERNATIVE"
DRIFT_REGRESSION = "CPSAT_DATE_DRIFT_REGRESSION"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stable_id(*parts: str) -> str:
    """Independent re-statement of the pmi_core evidence id scheme (used only to verify ids)."""
    return str(uuid5(NAMESPACE_URL, "".join(f"{len(part)}:{part}" for part in ("pmi", *parts))))


def read_bundle(folder) -> dict[str, bytes]:
    folder = Path(folder)
    return {path.relative_to(folder).as_posix(): path.read_bytes()
            for path in sorted(folder.rglob("*")) if path.is_file()}


def _json(data: bytes):
    return json.loads(data.decode("utf-8"))


def _csv(data: bytes):
    text = data.decode("utf-8")
    if text.startswith("﻿"):
        text = text[1:]
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return rows[0], [dict(zip(rows[0], row)) for row in rows[1:]]


def _cell_list(value: str):
    loaded = json.loads(value) if value else []
    if not isinstance(loaded, list) or not all(isinstance(item, str) for item in loaded):
        raise ValueError(f"expected a JSON list of strings, got {value!r}")
    return loaded


def _get(data, path):
    for key in path:
        data = data[key]
    return data


class Problems(list):
    def add(self, code: str, message: str):
        self.append(f"{code}: {message}")


# --------------------------------------------------------------------------------------------- R1
def _evidence_plan(files, problems):
    """Verify evidence and return (id -> token map, bundle uri) or (None, None) when unverifiable."""
    try:
        bim = _json(files["construction/import.json"])
        construction = _json(files["construction/construction.json"])
    except (KeyError, ValueError) as error:
        problems.add("R1_EVIDENCE_UNREADABLE", f"import/construction JSON: {error}")
        return None, None
    model_version = bim.get("model_version", {})
    uri = model_version.get("source_uri")
    if not isinstance(uri, str) or not re.fullmatch(r"file:///[^#<>\"]+/bundle/source\.ifc", uri):
        problems.add("R1_SOURCE_URI_UNEXPECTED", f"model_version.source_uri {uri!r} is not a bundle file URI")
        return None, None
    version_id = model_version.get("id")
    records = bim.get("evidence")
    if not isinstance(records, list) or not records:
        problems.add("R1_EVIDENCE_MISSING", "import.json has no evidence list")
        return None, None
    ids = [record.get("id") for record in records]
    duplicates = sorted({item for item in ids if ids.count(item) > 1})
    if duplicates:
        problems.add("R1_DUPLICATE_EVIDENCE_ID", f"{duplicates}")
    known = set(ids)
    root_id = stable_id(version_id, "source", uri)
    for index, record in enumerate(records):
        rid, kind, locator, inputs = (record.get(key) for key in ("id", "kind", "locator", "input_ids"))
        if not isinstance(inputs, list):
            problems.add("R1_EVIDENCE_RECORD_INVALID", f"evidence[{index}] input_ids is not a list")
            continue
        for item in inputs:
            if item not in known:
                problems.add("R1_DANGLING_EVIDENCE_REFERENCE",
                             f"construction/import.json evidence[{index}].input_ids -> {item}")
        if kind == "source" and locator == uri:
            expected = root_id
            if inputs or record.get("sha256") != SOURCE_SHA:
                problems.add("R1_EVIDENCE_RECORD_INVALID", f"source root evidence[{index}] inputs/sha256 differ")
        elif kind == "source" and isinstance(locator, str) and re.fullmatch(re.escape(uri) + r"#step-\d+", locator):
            expected = stable_id(root_id, locator.rsplit("#step-", 1)[1])
            if inputs != [root_id]:
                problems.add("R1_EVIDENCE_RECORD_INVALID", f"entity evidence[{index}] does not cite the source root")
        elif kind == "derivation" and isinstance(locator, str) and locator.startswith("pmi:"):
            expected = stable_id(locator[4:], "derivation", *inputs)
        else:
            problems.add("R1_EVIDENCE_RECORD_INVALID", f"evidence[{index}] kind/locator {kind!r} {locator!r}")
            continue
        if rid != expected:
            problems.add("R1_EVIDENCE_ID_UNVERIFIABLE",
                         f"evidence[{index}] id {rid} != recomputed {expected} from its locator/inputs")
    if root_id not in known:
        problems.add("R1_EVIDENCE_MISSING", "the source-root evidence record is missing")
    if sum(1 for record in records if record.get("locator") == uri) != 1:
        problems.add("R1_EVIDENCE_RECORD_INVALID", "expected exactly one source-root evidence record")

    referenced = {item for record in records if isinstance(record.get("input_ids"), list)
                  for item in record["input_ids"]}

    def walk(rel, node, keys, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in keys:
                    if not isinstance(value, list):
                        problems.add("R1_EVIDENCE_RECORD_INVALID", f"{rel} {path}/{key} is not a list")
                        continue
                    for item in value:
                        referenced.add(item)
                        if item not in known:
                            problems.add("R1_DANGLING_EVIDENCE_REFERENCE", f"{rel} {path}/{key} -> {item}")
                else:
                    walk(rel, value, keys, f"{path}/{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(rel, value, keys, f"{path}[{index}]")

    walk("construction/import.json", bim, R1_JSON_REFERENCE_KEYS["construction/import.json"], "")
    walk("construction/construction.json", construction,
         R1_JSON_REFERENCE_KEYS["construction/construction.json"], "")
    for rel, columns in R1_CSV_REFERENCE_COLUMNS.items():
        try:
            _, rows = _csv(files[rel])
            for number, row in enumerate(rows, 2):
                for column in columns:
                    for item in _cell_list(row[column]):
                        referenced.add(item)
                        if item not in known:
                            problems.add("R1_DANGLING_EVIDENCE_REFERENCE", f"{rel} line {number} {column} -> {item}")
        except (KeyError, ValueError) as error:
            problems.add("R1_EVIDENCE_RECORD_INVALID", f"{rel}: {error}")
    orphans = [item for item in ids if item not in referenced]
    if orphans:
        problems.add("R1_ORPHAN_EVIDENCE", f"{len(orphans)} unreferenced evidence record(s): {orphans}")

    # evidence.csv must reproduce import.json evidence row by row.
    try:
        header, rows = _csv(files["construction/evidence.csv"])
        expected_rows = [{key: ("" if record.get(key) is None else
                                json.dumps(record[key]) if key == "input_ids" else str(record[key]))
                          for key in EVIDENCE_FIELDS} for record in records]
        if tuple(header) != EVIDENCE_FIELDS or rows != expected_rows:
            problems.add("R1_EVIDENCE_CSV_INCONSISTENT", "construction/evidence.csv differs from import.json evidence")
    except (KeyError, ValueError) as error:
        problems.add("R1_EVIDENCE_CSV_INCONSISTENT", f"construction/evidence.csv: {error}")
    # CSV mirrors must carry the same references as their JSON collections.
    for rel, (source, collection, key, columns) in R1_CSV_MIRRORS.items():
        try:
            _, rows = _csv(files[rel])
            items = (bim if source.endswith("import.json") else construction)[collection]
            if len(rows) != len(items):
                raise ValueError(f"{len(rows)} rows vs {len(items)} {collection}")
            for row, item in zip(rows, items):
                if key is not None and row[key] != item[key]:
                    raise ValueError(f"row order differs at {row[key]}")
                for column in columns:
                    if _cell_list(row[column]) != item[column]:
                        raise ValueError(f"{column} differs for {row.get(key or 'activity_id')}")
        except (KeyError, ValueError) as error:
            problems.add("R1_EVIDENCE_CSV_INCONSISTENT", f"{rel} vs {source} {collection}: {error}")

    tokens = {item: f"<evidence:E{index:03d}>" for index, item in enumerate(ids, 1)}
    return tokens, uri


def _evidence_positions(rel, data, tokens, uri):
    """Count structural occurrences of each evidence id and of the URI in one R1 file."""
    counts, uri_count = {}, 0

    def is_uri(value):
        return isinstance(value, str) and (value == uri or value.startswith(uri + "#"))

    def count(items):
        for item in items:
            counts[item] = counts.get(item, 0) + 1

    if rel.endswith(".json"):
        keys = R1_JSON_REFERENCE_KEYS[rel]

        def walk(node):
            nonlocal uri_count
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in keys:
                        count(value)
                    elif key == "source_uri" and is_uri(value):
                        uri_count += 1
                    else:
                        walk(value)
            elif isinstance(node, list):
                for value in node:
                    walk(value)

        document = _json(data)
        records = document.pop("evidence", []) if rel.endswith("import.json") else []
        walk(document)
        for record in records:
            count([record["id"], *record["input_ids"]])
            uri_count += is_uri(record["locator"])
    else:
        _, rows = _csv(data)
        columns = R1_CSV_REFERENCE_COLUMNS[rel] | ({"id"} if rel.endswith("evidence.csv") else set())
        for row in rows:
            for column in columns:
                count([row[column]] if column == "id" else _cell_list(row[column]))
            if rel.endswith("evidence.csv"):
                uri_count += is_uri(row["locator"])
    return counts, uri_count


def _apply_r1(rel, data, tokens, uri, problems):
    try:
        counts, uri_count = _evidence_positions(rel, data, tokens, uri)
    except (KeyError, ValueError, TypeError) as error:
        problems.add("R1_EVIDENCE_RECORD_INVALID", f"{rel}: {error}")
        return data
    for item, token in tokens.items():
        raw = data.count(item.encode())
        if raw != counts.get(item, 0):
            problems.add("R1_UNEXPECTED_EVIDENCE_REFERENCE",
                         f"{rel}: {item} occurs {raw} times but {counts.get(item, 0)} at evidence positions")
            return data
    raw_uri = data.count(uri.encode())
    if raw_uri != uri_count:
        problems.add("R1_UNEXPECTED_EVIDENCE_REFERENCE",
                     f"{rel}: bundle URI occurs {raw_uri} times but {uri_count} at locator/source_uri positions")
        return data
    out = data.replace(uri.encode(), b"<bundle>/source.ifc")
    for item, token in tokens.items():
        out = out.replace(item.encode(), token.encode())
    return out


# --------------------------------------------------------------------------------------------- R2
def _apply_r2(data, problems):
    document = _json(data)
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if RUNTIME_KEY.search(key):
                    found.append((path + (key,), value))
                walk(value, path + (key,))
        elif isinstance(node, list):
            for value in node:
                walk(value, path + ("[]",))

    walk(document, ())
    for path, value in found:
        if (len(path) != 2 or path[0] != "proof" or type(value) not in (int, float)
                or not math.isfinite(value) or value < 0):
            problems.add("R2_RUNTIME_FIELD_UNEXPECTED", f"schedule.json {'/'.join(path)} = {value!r}")
            return data
    matches = RUNTIME_BYTES.findall(data)
    if len(matches) != len(found) or not found:
        problems.add("R2_RUNTIME_FIELD_UNEXPECTED", f"{len(matches)} byte matches vs {len(found)} proof fields")
        return data
    return RUNTIME_BYTES.sub(rb'\1"<removed:R2>"', data)


# --------------------------------------------------------------------------------------------- R3
def _site_value(rel, path, files):
    data = files[rel]
    if isinstance(path, str):
        name = path.split(":", 1)[1]
        found = re.findall(IFC_PROPERTY.format(name=name).encode(), data)
        if len(found) != 1:
            raise KeyError(f"{len(found)} IFC {name} properties")
        return found[0].decode()
    return _get(_json(data), path)


def _referent_digest(referent, files):
    if referent.startswith("repo:"):
        return sha256((ROOT / referent[5:]).read_bytes())
    return sha256(files[referent])


def _verify_r3(files, problems):
    """Return {file: {hex: token}} replacements for verified, normalizable digest sites."""
    replacements, sites_by_file = {}, {}
    for rel, path, referent, normalize in R3_SITES:
        label = path if isinstance(path, str) else "/".join(path)
        try:
            value = _site_value(rel, path, files)
            actual = _referent_digest(referent, files)
        except (KeyError, TypeError, ValueError, OSError) as error:
            problems.add("R3_DIGEST_SITE_MISSING", f"{rel} {label}: {error}")
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
            problems.add("R3_DIGEST_INVALID", f"{rel} {label} = {value!r} is not a 64-hex digest")
            continue
        sites_by_file.setdefault(rel, []).append(value)
        if value != actual:
            problems.add("R3_DIGEST_MISMATCH",
                         f"{rel} {label} = {value} but sha256({referent.removeprefix('repo:')}) = {actual}")
            continue
        if normalize:
            replacements.setdefault(rel, {})[value] = f"<verified:{referent}>"
    for rel in {site[0] for site in R3_SITES}:
        if rel not in files:
            continue
        registered = sites_by_file.get(rel, [])
        for match in set(HEX64.findall(files[rel])):
            value = match.decode()
            if files[rel].count(match) != registered.count(value):
                problems.add("R3_UNREGISTERED_DIGEST",
                             f"{rel}: {value} occurs {files[rel].count(match)} times, "
                             f"{registered.count(value)} registered digest site(s)")
                replacements.get(rel, {}).pop(value, None)
    return replacements


# --------------------------------------------------------------------------------------- pipeline
def normalize_bundle(files: dict[str, bytes]):
    """Verify a bundle and return (normalized bytes per file, applied rules per file, problems)."""
    problems = Problems()
    missing = sorted(set(EXPECTED_FILES) - files.keys())
    extra = sorted(files.keys() - set(EXPECTED_FILES))
    if missing:
        problems.add("FILE_MISSING", f"{missing}")
    if extra:
        problems.add("FILE_UNEXPECTED", f"{extra}")
    if missing:
        return {}, {}, problems
    tokens, uri = _evidence_plan(files, problems)
    if tokens:
        for rel, data in files.items():
            if "R1" in FILE_RULES.get(rel, ()):
                continue
            hits = [item for item in tokens if item.encode() in data]
            if hits or uri.encode() in data:
                problems.add("R1_UNEXPECTED_EVIDENCE_REFERENCE",
                             f"{rel} (not an R1 file) cites {len(hits)} evidence id(s) or the bundle URI")
    replacements = _verify_r3(files, problems)
    normalized, applied = {}, {}
    for rel in EXPECTED_FILES:
        data, rules = files[rel], FILE_RULES.get(rel, ())
        try:
            if "R1" in rules and tokens:
                data = _apply_r1(rel, data, tokens, uri, problems)
            if "R2" in rules:
                data = _apply_r2(data, problems)
        except (ValueError, KeyError, TypeError) as error:
            problems.add("NORMALIZATION_FAILED", f"{rel}: {error}")
        if "R3" in rules:
            for value, token in replacements.get(rel, {}).items():
                data = data.replace(value.encode(), token.encode())
        normalized[rel], applied[rel] = data, list(rules)
    return normalized, applied, problems


def cpsat_masked(rel: str, data: bytes) -> bytes:
    """Mask CP-SAT dates (classification only; never used to accept a run)."""
    if rel == "scheduled.ifc":
        return IFC_TASKTIME_MASK.sub(rb"\1'<cpsat>','<cpsat>'", data)
    document = _json(data)
    if rel == "schedule.json":
        for row in document["activities"]:
            row["optimized"].update(start="<cpsat>", finish="<cpsat>", segments="<cpsat>")
        for row in document["resource_occupancy"]:
            row.update(start="<cpsat>", finish="<cpsat>")
    elif rel == "viewer.json":
        for row in document["activities_by_id"].values():
            row["cp_sat"].update(start="<cpsat>", finish="<cpsat>", segments="<cpsat>")
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def key_values(files: dict[str, bytes]) -> dict:
    schedule = _json(files["schedule.json"])
    handover = _json(files["engineering_handover.json"])
    identities = _json(files["ifc_identities.json"])
    round_trip = _json(files["round_trip.json"])
    proof = schedule["proof"]
    return {
        "status": proof["status"], "solver_status": proof["solver_status"],
        "schedule_scope": proof["schedule_scope"],
        "cpsat_makespan_minutes": proof["project_makespan_minutes"],
        "cpsat_lower_bound_minutes": proof["lower_bound_minutes"],
        "optimality_gap_minutes": proof["optimality_gap_minutes"],
        "cpm_makespan_minutes": schedule["cpm"]["makespan_minutes"],
        "activities": len(schedule["activities"]), "dependencies": len(schedule["dependencies"]),
        "elements": len(identities["global_ids"]), "element_global_ids": identities["global_ids"],
        "placed_concrete_m3": sorted(round(row["placed_concrete_m3"], 6) for row in schedule["element_quantities"]),
        "cpm_critical_activities": len(schedule["cpm"]["critical_activity_ids"]),
        "cpm_critical_flags": sum(1 for row in schedule["activities"] if row["baseline"]["cpm_critical"]),
        "cost_total_direct_reference_eur": schedule["cost"]["total_direct_reference_eur"],
        "cost_currency": schedule["cost"]["currency"],
        "pending_approvals": len(schedule["pending_approvals"]),
        "approvals_all_pending": all(row["status"] == "PENDING" for row in schedule["pending_approvals"]),
        "real_project_eligible": schedule["real_project_eligible"],
        "handover_scope": handover["scope"],
        "round_trip_status": round_trip["status"],
        "round_trip_original_instances_verified": round_trip["original_instances_verified"],
    }


# ----------------------------------------------------------------------------------- CP-SAT drift
def validate_cpsat_alternative(files: dict[str, bytes], frozen: dict) -> list[str]:
    """Return the reasons an alternative CP-SAT schedule is invalid (empty list = valid alternative)."""
    reasons = []
    schedule, manifest = _json(files["schedule.json"]), _json(files["manifest.json"])
    settings, proof = manifest["scheduling"], schedule["proof"]
    calendar = settings["calendar"]
    zone = ZoneInfo(calendar["timezone"])
    start = datetime.fromisoformat(settings["start"]).replace(tzinfo=zone)
    horizon = datetime.fromisoformat(settings["horizon"]).replace(tzinfo=zone)
    tick = timedelta(minutes=settings["tick"])
    if proof["status"] != "OPTIMAL" or proof["solver_status"] != "OPTIMAL":
        reasons.append(f"status {proof['status']}/{proof['solver_status']} is not OPTIMAL")
    makespan = proof["project_makespan_minutes"]
    if not (makespan == proof["lower_bound_minutes"] == frozen["cpsat_makespan_minutes"]
            == frozen["cpsat_lower_bound_minutes"]):
        reasons.append(f"makespan {makespan} / bound {proof['lower_bound_minutes']} differ from frozen "
                       f"{frozen['cpsat_makespan_minutes']}")
    if calendar.get("date_exceptions"):
        reasons.append("calendar date_exceptions are present and are not modelled by this validator")
    windows = {}
    for window in calendar["working_windows"]:
        windows.setdefault(window["weekday"], []).append(
            (datetime.strptime(window["start"], "%H:%M").time(), datetime.strptime(window["end"], "%H:%M").time()))

    def working_overlap(a, b):
        """Working minutes of the calendar inside [a, b)."""
        total, day = 0, a.astimezone(zone).date()
        while datetime.combine(day, datetime.min.time(), zone) < b:
            for low, high in windows.get(day.isoweekday(), []):
                lo = max(a, datetime.combine(day, low, zone))
                hi = min(b, datetime.combine(day, high, zone))
                if hi > lo:
                    total += (hi - lo) // timedelta(minutes=1)
            day += timedelta(days=1)
        return total

    times, finish_max = {}, None
    for row in schedule["activities"]:
        key, block, kind = row["activity_id"], row["optimized"], row["kind"]
        try:
            begin, end = datetime.fromisoformat(block["start"]), datetime.fromisoformat(block["finish"])
            segments = [(datetime.fromisoformat(a), datetime.fromisoformat(b)) for a, b in block["segments"]]
        except (TypeError, ValueError) as error:
            reasons.append(f"{key}: unreadable CP-SAT dates ({error})")
            continue
        times[key] = (begin, end, segments)
        finish_max = end if finish_max is None else max(finish_max, end)
        label = f"{row['reference_id']} {key}"
        if begin < start or end > horizon:
            reasons.append(f"{label}: outside project start/horizon")
        if any((moment - start) % tick for moment in (begin, end)):
            reasons.append(f"{label}: not aligned to the {settings['tick']}-minute tick")
        if (end - begin) // timedelta(minutes=1) != block["elapsed_minutes"]:
            reasons.append(f"{label}: elapsed duration changed")
        if not segments or segments[0][0] != begin or segments[-1][1] != end or any(
                b <= a for a, b in segments) or any(segments[i][1] > segments[i + 1][0]
                                                    for i in range(len(segments) - 1)):
            reasons.append(f"{label}: segments do not cover start..finish consistently")
            continue
        if kind == "elapsed_hold":
            if block["working_minutes"] != 0 or len(segments) != 1:
                reasons.append(f"{label}: elapsed hold shape changed")
        else:
            worked = sum((b - a) // timedelta(minutes=1) for a, b in segments)
            if worked != block["working_minutes"]:
                reasons.append(f"{label}: working duration {worked} != {block['working_minutes']}")
            if any(working_overlap(a, b) != (b - a) // timedelta(minutes=1) for a, b in segments):
                reasons.append(f"{label}: a segment lies outside the working calendar")
            if any(working_overlap(segments[i][1], segments[i + 1][0]) for i in range(len(segments) - 1)):
                reasons.append(f"{label}: interrupted during working time")
    if finish_max is not None and (finish_max - start) // timedelta(minutes=1) != makespan:
        reasons.append(f"latest CP-SAT finish gives {(finish_max - start) // timedelta(minutes=1)} min, "
                       f"proof says {makespan}")
    for edge in schedule["dependencies"]:
        left, right = edge["predecessor_id"], edge["successor_id"]
        if edge["relation"] != "FS" or edge["lag_basis"] != "elapsed":
            reasons.append(f"dependency {left}->{right}: unsupported {edge['relation']}/{edge['lag_basis']}")
        elif left in times and right in times and (
                times[right][0] < times[left][1] + timedelta(minutes=edge["lag_minutes"])):
            reasons.append(f"dependency {edge['rule_id']} {left}->{right} violated: successor starts "
                           f"{times[right][0].isoformat()} before predecessor finish {times[left][1].isoformat()}"
                           f" + lag {edge['lag_minutes']}")
    capacity = {key: row["capacity"] for key, row in schedule["resource_input"].items()}
    events = {}
    for row in schedule["resource_occupancy"]:
        holder = times.get(row["holder_id"])
        if holder is None:
            reasons.append(f"occupancy holder {row['holder_id']} is not an activity")
            continue
        if (datetime.fromisoformat(row["start"]), datetime.fromisoformat(row["finish"])) != holder[:2]:
            reasons.append(f"occupancy {row['resource_id']} of {row['holder_id']} differs from its activity dates")
        if row["resource_id"] not in capacity:
            reasons.append(f"occupancy resource {row['resource_id']} has no capacity")
            continue
        for a, b in holder[2]:
            events.setdefault(row["resource_id"], []).extend([(a, row["demand"]), (b, -row["demand"])])
    for resource, items in events.items():
        level = 0
        for moment, delta in sorted(items, key=lambda item: (item[0], item[1])):
            level += delta
            if level > capacity[resource]:
                reasons.append(f"resource {resource} capacity {capacity[resource]} exceeded ({level}) "
                               f"at {moment.isoformat()}")
                break
    viewer = _json(files["viewer.json"])["activities_by_id"]
    for row in schedule["activities"]:
        if viewer.get(row["activity_id"], {}).get("cp_sat") != row["optimized"]:
            reasons.append(f"viewer.json cp_sat dates differ from schedule.json for {row['activity_id']}")
    ifc = files["scheduled.ifc"]
    task_times = {number.decode(): (a.decode(), b.decode()) for number, a, b in IFC_TASKTIME.findall(ifc)}
    links = {key.decode(): number.decode() for key, number in IFC_TASK.findall(ifc)}
    for key, (begin, end, _) in times.items():
        recorded = task_times.get(links.get(key, ""))
        if recorded is None or tuple(map(datetime.fromisoformat, recorded)) != (begin, end):
            reasons.append(f"scheduled.ifc IfcTaskTime differs from schedule.json for {key}")
    return reasons


# --------------------------------------------------------------------------------------- compare
class Report:
    def __init__(self, classification, failures):
        self.classification, self.failures = classification, failures

    @property
    def ok(self):
        return self.classification == "MATCH"

    def message(self):
        return "\n".join([f"classification={self.classification}", *self.failures])


def load_reference(path=REFERENCE) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def compare(files: dict[str, bytes], reference: dict) -> Report:
    normalized, applied, problems = normalize_bundle(files)
    failures = list(problems)
    if not normalized:
        return Report("MISMATCH", failures)
    mismatched = []
    for entry in reference["files"]:
        rel = entry["path"]
        if applied[rel] != entry["rules"] or (entry["mode"] == "byte_exact") != (not entry["rules"]):
            failures.append(f"RULE_SET_CHANGED: {rel} rules {applied[rel]} vs frozen {entry['rules']}")
        actual = sha256(files[rel] if entry["mode"] == "byte_exact" else normalized[rel])
        if actual != entry["sha256"]:
            mismatched.append(rel)
            failures.append(f"HASH_MISMATCH: {rel} ({entry['mode']}) sha256 {actual} != frozen {entry['sha256']}")
    frozen = reference["frozen_key_values"]
    try:
        values = key_values(files)
    except (KeyError, TypeError, ValueError) as error:
        values = {}
        failures.append(f"KEY_VALUE_UNREADABLE: {error}")
    for key, expected in frozen.items():
        if values.get(key) != expected:
            failures.append(f"KEY_VALUE_MISMATCH: {key} = {values.get(key)!r} != frozen {expected!r}")
    if not failures:
        return Report("MATCH", [])
    drift_candidate = (mismatched and set(mismatched) <= set(CPSAT_MASKED_FILES)
                       and all(item.startswith("HASH_MISMATCH") for item in failures))
    if drift_candidate:
        masked = {entry["path"]: entry.get("cpsat_dates_masked_sha256") for entry in reference["files"]}
        try:
            drift_candidate = all(sha256(cpsat_masked(rel, normalized[rel])) == masked[rel] for rel in mismatched)
        except (KeyError, TypeError, ValueError):
            drift_candidate = False
    if drift_candidate:
        try:
            reasons = validate_cpsat_alternative(files, frozen)
        except (KeyError, TypeError, ValueError) as error:
            reasons = [f"validator could not read the schedule: {error}"]
        if reasons:
            return Report(DRIFT_REGRESSION, [f"{DRIFT_REGRESSION}: only CP-SAT dates differ and the "
                                             "alternative is invalid", *reasons, *failures])
        return Report(VALID_ALTERNATIVE, [f"{VALID_ALTERNATIVE}: only CP-SAT dates differ; the alternative "
                                          "satisfies status, makespan, durations, dependencies, calendar and "
                                          "resource capacity checks; lead review required", *failures])
    return Report("MISMATCH", failures)


# ----------------------------------------------------------------------------------------- freeze
def freeze(folders, metadata: dict) -> dict:
    """Build a reference from several fresh runs; refuses if they disagree after normalization."""
    bundles = [read_bundle(folder) for folder in folders]
    results = [normalize_bundle(files) for files in bundles]
    for folder, (_, _, problems) in zip(folders, results):
        if problems:
            raise ValueError(f"{folder} fails verification: {list(problems)}")
    values = [key_values(files) for files in bundles]
    if any(value != values[0] for value in values):
        raise ValueError("Frozen key values differ between runs.")
    entries = []
    for rel in EXPECTED_FILES:
        rules = results[0][1][rel]
        source = [files[rel] for files in bundles] if not rules else [result[0][rel] for result in results]
        digests = {sha256(data) for data in source}
        if len(digests) != 1:
            raise ValueError(f"Runs disagree for {rel} after normalization: refusing to widen normalization.")
        entry = {"path": rel, "mode": "normalized" if rules else "byte_exact", "sha256": digests.pop(),
                 "rules": rules}
        if rel in CPSAT_MASKED_FILES:
            masked = {sha256(cpsat_masked(rel, result[0][rel])) for result in results}
            if len(masked) != 1:
                raise ValueError(f"Runs disagree for masked {rel}.")
            entry["cpsat_dates_masked_sha256"] = masked.pop()
        entries.append(entry)
    return {**metadata, "normalization_rules": RULES, "frozen_key_values": values[0], "files": entries}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("compare", help="compare one output folder with reference_hashes.json")
    check.add_argument("folder", type=Path)
    check.add_argument("--reference", type=Path, default=REFERENCE)
    build = sub.add_parser("freeze", help="build a candidate reference from fresh runs (lead approval needed)")
    build.add_argument("folders", type=Path, nargs="+")
    build.add_argument("--metadata", type=Path, required=True, help="JSON file with the metadata block")
    build.add_argument("--output", type=Path, required=True, help="where to write the candidate reference")
    args = parser.parse_args(argv)
    if args.command == "compare":
        report = compare(read_bundle(args.folder), load_reference(args.reference))
        print(report.message())
        return 0 if report.ok else 1
    if args.output.exists():
        parser.error("refusing to overwrite an existing reference; choose a new output path")
    metadata = json.loads(args.metadata.read_text(encoding="utf-8"))
    reference = freeze(args.folders, metadata)
    args.output.write_text(json.dumps(reference, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{args.output}: {len(reference['files'])} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
