"""Deterministic, auditable field-level merge of engineering addendum responses.

Several responses bound to the same base candidates (for example DRAFT2, then supplement R1 and R2)
are merged into ONE response document before import, because the importer binds each document to
the base candidate digests. The rules are:

* Every response must carry identical ``workbook_sha256`` and ``bindings``.
* Responses are applied in the given order. A later response may change a field already declared by
  an earlier one **only** when that exact field address is listed in ``supersessions`` for that
  response. Any other differing value refuses: nothing is silently resolved.
* Identical repeated values are idempotent. Unrelated fields of earlier responses are preserved.
* Each joint field keeps its own declaring provenance, so a superseded ``dependencies`` field carries
  the later provenance while ``method`` and ``owner`` keep theirs. Joint records therefore become
  one record per (interface, provenance) group; the importer applies them field by field.
* The output contract is ``/2`` (a strict superset of ``/1``) and a ledger records every field's
  source document, every supersession (before and after) and every idempotent repeat.
"""

from copy import deepcopy
from hashlib import sha256
import json

from pmi_core.construction.engineering_addendum import VERSION, VERSION_2

LINK_KEYS = ("predecessor_global_id", "predecessor_event", "successor_global_id", "successor_event")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _digest(document):
    return sha256(json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _link_records(document):
    """Expand link declarations and link rules into per-identity records."""
    out = []
    for version, rows in sorted((document.get("links") or {}).items()):
        for row in rows:
            out.append((version, tuple(row[k] for k in LINK_KEYS),
                        {"lag_minutes": row["lag_minutes"], "lag_basis": row["lag_basis"]}, row["provenance"]))
    for rule in document.get("link_rules") or []:
        for version, targets in sorted(rule["targets"].items()):
            for row in targets:
                out.append((version, tuple(row[k] for k in LINK_KEYS), dict(rule["fields"]), rule["provenance"]))
    return out


def merge_responses(documents, supersessions=None):
    """Merge ``[(label, document)]`` in order. ``supersessions``: {label: set of field addresses}.

    Field addresses: ``joints/<V>/<interface_id>/<field>``, ``links/<V>/<p_gid>|<p_ev>|<s_gid>|<s_ev>``,
    ``operating/<V>/<key>``, ``workforce/<V>``, ``shared_specification``, ``elements/<rule digest>``.
    Returns (merged /2 document, ledger).
    """
    supersessions = {k: set(v) for k, v in (supersessions or {}).items()}
    _require(documents, "No responses to merge")
    first = documents[0][1]
    for label, doc in documents:
        _require(doc.get("contract_version") in (VERSION, VERSION_2), f"{label}: unsupported contract")
        _require(doc.get("workbook_sha256") == first.get("workbook_sha256")
                 and doc.get("bindings") == first.get("bindings"), f"{label}: bindings differ from {documents[0][0]}")
    state, ledger, used = {}, [], {label: set() for label, _ in documents}

    def put(label, address, value, provenance):
        record = {"value": deepcopy(value), "provenance": deepcopy(provenance), "source": label}
        if address not in state:
            state[address] = record
            ledger.append({"address": address, "action": "declared", "source": label})
            return
        old = state[address]
        if old["value"] == value:
            ledger.append({"address": address, "action": "repeat_identical", "source": label,
                           "kept_source": old["source"]})
            return
        _require(address in supersessions.get(label, ()),
                 f"Conflicting declarations for {address}: {old['source']} vs {label} (no declared supersession)")
        used[label].add(address)
        ledger.append({"address": address, "action": "superseded", "source": label, "superseded_source": old["source"],
                       "before": deepcopy(old["value"]), "after": deepcopy(value)})
        state[address] = record

    for label, doc in documents:
        for version, rows in sorted((doc.get("joints") or {}).items()):
            for row in rows:
                for field, value in sorted(row["fields"].items()):
                    if value is not None:
                        put(label, f"joints/{version}/{row['interface_id']}/{field}", value, row["provenance"])
        _require(not doc.get("joint_rules"), f"{label}: joint_rules must be expanded before merging")
        for version, key, fields, provenance in _link_records(doc):
            put(label, f"links/{version}/{'|'.join(key)}", fields, provenance)
        for version, values in sorted((doc.get("operating_inputs") or {}).items()):
            for key, value in sorted(values.items()):
                if value is not None:
                    put(label, f"operating/{version}/{key}", value["value"], value["provenance"])
        for version, value in sorted((doc.get("workforce") or {}).items()):
            if value is not None:
                put(label, f"workforce/{version}", value, None)
        if doc.get("shared_specification") is not None:
            spec = doc["shared_specification"]
            put(label, "shared_specification", {"versions": spec["versions"], "value": spec["value"]},
                spec["provenance"])
        for rule in doc.get("element_declarations") or []:
            put(label, f"elements/{_digest({k: rule[k] for k in ('versions', 'selector', 'fields')})}",
                {k: rule[k] for k in ("versions", "selector", "fields")}, rule["provenance"])

    for label, wanted in supersessions.items():
        unused = wanted - used.get(label, set())
        _require(not unused, f"{label}: declared supersessions not exercised: {sorted(unused)[:3]}")

    merged = {"contract_version": VERSION_2, "workbook_sha256": first["workbook_sha256"],
              "bindings": deepcopy(first["bindings"]), "shared_specification": None, "element_declarations": [],
              "links": {}, "joints": {}, "operating_inputs": {}, "workforce": {}}
    joint_groups = {}
    for address, record in sorted(state.items()):
        kind, *rest = address.split("/")
        if kind == "joints":
            version, interface, field = rest
            group = (version, interface, json.dumps(record["provenance"], sort_keys=True))
            joint_groups.setdefault(group, {"interface_id": interface, "fields": {},
                                            "provenance": record["provenance"]})["fields"][field] = record["value"]
        elif kind == "links":
            version, key = rest
            identity = dict(zip(LINK_KEYS, key.split("|")))
            merged["links"].setdefault(version, []).append({**identity, **record["value"],
                                                            "provenance": record["provenance"]})
        elif kind == "operating":
            version, key = rest
            merged["operating_inputs"].setdefault(version, {})[key] = {"value": record["value"],
                                                                      "provenance": record["provenance"]}
        elif kind == "workforce":
            merged["workforce"][rest[0]] = record["value"]
        elif kind == "shared_specification":
            merged["shared_specification"] = {**record["value"], "provenance": record["provenance"]}
        elif kind == "elements":
            merged["element_declarations"].append({**record["value"], "provenance": record["provenance"]})
    for (version, _, _), row in sorted(joint_groups.items()):
        merged["joints"].setdefault(version, []).append(row)
    return merged, {"merged_sha256": _digest(merged), "sources": [label for label, _ in documents],
                    "source_sha256": {label: _digest(doc) for label, doc in documents},
                    "supersessions": sorted((r["address"] for r in ledger if r["action"] == "superseded")),
                    "entries": ledger}
