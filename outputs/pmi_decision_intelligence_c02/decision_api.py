"""HTTP routes for Decision Intelligence: /api/v1/decision/*. Loopback only; demonstration roles (X-PMI-Demo-Role, self-declared)."""
from __future__ import annotations

import sys
import traceback
from urllib.parse import parse_qs, urlsplit

import assessment_api
import decision_core as core
import decision_store as store
import memory_api
import project_memory as pm

BASE = "/api/v1/decision"
INTERNAL = ("professional", "project_manager")


def _internal(role):
    if role not in INTERNAL:
        raise pm.MemoryError_(403, "role_not_permitted", "The client demonstration role sees submitted proposals only (/client). " + memory_api.DEMO_NOTICE)


def handle(handler, method, server_mod):
    split = urlsplit(handler.path)
    parts = [p for p in split.path.removeprefix(BASE).split("/") if p]
    query = {k: v[0] for k, v in parse_qs(split.query).items()}
    mem = memory_api.memory()
    try:
        role = memory_api._role(handler)
        send = handler.send_json
        if method == "GET" and parts == ["meta"]:
            scenario = core.load_scenario()
            return send(200, {"objectives": core.OBJECTIVE_LABEL, "units": core.UNIT_LABEL, "policies": core.POLICIES, "constraints": core.CONSTRAINTS, "requirements": scenario["requirements"],
                              "scenario": {"id": scenario["scenario_id"], "label": scenario["label"], "sha256": scenario["sha256"]}, "engine": core.engine_provenance(),
                              "actions": {k: {"role": v[0], "from": [x for x in v[1]], "to": v[2], "rationale_required": v[3]} for k, v in store.ACTIONS.items()},
                              "variables": list(store.VARIABLES), "demo_notice": memory_api.DEMO_NOTICE})
        if parts[:1] == ["assessment"]:
            _internal(role)
            if assessment_api.handle(handler, method, parts[1:], mem, role):
                return None
        if len(parts) >= 3 and parts[0] == "projects":
            pid, rest = parts[1], parts[2:]
            mem.project(pid)
            if method == "GET" and rest == ["client"]:
                return send(200, {"proposals": store.client_view(mem, pid), "demo_notice": memory_api.DEMO_NOTICE})
            if method == "POST" and rest == ["decisions"]:
                result = store.act(mem, pid, memory_api._json(handler), role)
                if role == "client":
                    result = {"recorded": result["recorded"], "proposals": store.client_view(mem, pid)}
                return send(200, result)
            _internal(role)
            if method == "GET" and rest == ["context"]:
                return send(200, store.context(mem, pid, query.get("a"), query.get("b")))
            if method == "POST" and rest == ["preview"]:
                return send(200, store.evaluate(mem, pid, memory_api._json(handler)))
            if method == "GET" and rest == ["snapshots"]:
                return send(200, {"snapshots": store.snapshots(mem, pid)})
            if method == "POST" and rest == ["snapshots"]:
                snapshot, created = store.create_snapshot(mem, pid, memory_api._json(handler), role)
                return send(201 if created else 200, snapshot)
            if method == "GET" and len(rest) == 2 and rest[0] == "snapshots":
                return send(200, store.snapshot(mem, pid, rest[1]))
            if method == "GET" and rest == ["decisions"]:
                threads = store.threads(mem, pid, role)
                return send(200, {"threads": threads, "chain_valid": store.chain_valid(store._events(mem, pid)), "note": store.RECORD_NOTE})
            if method == "GET" and rest == ["proposals"]:
                return send(200, {"proposals": store.proposals(mem, pid)})
            if method == "POST" and rest == ["proposals"]:
                proposal, created = store.add_proposal(mem, pid, memory_api._json(handler), role)
                return send(201 if created else 200, proposal)
        raise pm.MemoryError_(404, "unknown_route", "Unknown decision route.")
    except pm.MemoryError_ as exc:
        return memory_api._fail(handler, exc)
    except assessment_api.ge.EvidenceError as exc:
        return memory_api._fail(handler, pm.MemoryError_(503, "evidence_unavailable", str(exc)))
    except Exception:  # noqa: BLE001 - structured 500, never a dropped connection
        traceback.print_exc(file=sys.stderr)
        return memory_api._fail(handler, pm.MemoryError_(500, "internal_error", "The decision service hit an unexpected internal error."))
