"""HTTP routes for persistent project memory: /api/v1/memory/*. Loopback only (the Handler checks), structured errors, no scheduling route.

ACCESS CONTROL IS A DEMONSTRATION ONLY. The server enforces a role-to-action table keyed on the X-PMI-Demo-Role header, but the header is
self-declared: there is no authentication, so this is NOT secure access control. Actors are recorded as "declared, not authenticated".
There is deliberately no route that approves an engineering item or changes D13; client scope decisions are a separate decision scope."""
from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
import traceback
from pathlib import Path
from urllib.parse import unquote, urlsplit

import change_requests as cr
import project_memory as pm

BASE = "/api/v1/memory"
ROOT = Path(os.environ["PMI_DI2_MEMORY_DIR"]) if os.environ.get("PMI_DI2_MEMORY_DIR") else pm.DEFAULT_ROOT
_lock = threading.Lock()
_memory = None


def memory():
    global _memory
    with _lock:
        if _memory is None:
            _memory = pm.Memory(ROOT)
        return _memory


ROLES = {"professional": "Professional workspace", "project_manager": "Project manager workspace", "client": "Client workspace"}
# action -> roles allowed. Demonstration table; the header is self-declared.
ALLOW = {
    "read": set(ROLES), "set_active": set(ROLES), "comment": set(ROLES),
    "create_project": {"professional", "project_manager"}, "submit_revision": {"professional", "project_manager"}, "compare": {"professional", "project_manager"},
    "propose_tasks": {"professional", "project_manager"}, "raci_edit": {"professional", "project_manager"}, "task_status": {"professional", "project_manager"},
    "decision:revision_review": {"professional", "project_manager"}, "decision:review_task": {"professional", "project_manager"}, "decision:client_scope": {"client"},
    "record_prediction": {"professional", "project_manager"}, "lifecycle_edit": {"project_manager"}, "programme_edit": {"project_manager"},
}
DEMO_NOTICE = "Role switching is a demonstration of interface modes. The X-PMI-Demo-Role header is self-declared; this is not authentication or secure access control."
ID = re.compile(r"[A-Za-z0-9_.\-]{1,64}\Z")


def _role(handler):
    role = handler.headers.get("X-PMI-Demo-Role", "professional")
    if role not in ROLES:
        raise pm.MemoryError_(400, "invalid_demo_role", f"X-PMI-Demo-Role must be one of {sorted(ROLES)}.")
    return role


def _need(handler, action):
    role = _role(handler)
    if role not in ALLOW[action]:
        raise pm.MemoryError_(403, "role_not_permitted", f"The {role} demonstration role may not perform '{action}'. {DEMO_NOTICE}")
    return role


def _json(handler, limit=65536):
    try:
        size = int(handler.headers.get("Content-Length", "0"))
        if handler.headers.get("Content-Type") != "application/json" or not 2 <= size <= limit:
            raise ValueError
        body = json.loads(handler.rfile.read(size))
        if not isinstance(body, dict):
            raise ValueError
        return body
    except ValueError:
        raise pm.MemoryError_(400, "invalid_json", f"Send a JSON object with Content-Type: application/json (at most {limit} bytes).") from None


def _raw(handler, max_file):
    try:
        size = int(handler.headers.get("Content-Length", ""))
    except ValueError:
        size = 0
    if handler.headers.get("Content-Type") != "application/octet-stream":
        raise pm.MemoryError_(400, "invalid_content_type", "Content-Type must be application/octet-stream with the raw IFC bytes as the body.")
    if not 1 <= size <= max_file:
        raise pm.MemoryError_(413, "invalid_size", "The IFC body must be 1 byte to 12 MiB.")
    data = handler.rfile.read(size)
    if len(data) != size:
        raise pm.MemoryError_(400, "incomplete_upload", "Incomplete upload.")
    return data


def _text(handler, name, default="", limit=80):
    return unquote(handler.headers.get(name, default))[:limit]


def _fail(handler, exc):
    handler._drain()
    return handler.send_json(exc.status, {"error": str(exc), "code": exc.code, "demo_notice": DEMO_NOTICE, "qualification": pm.QUALIFICATION})


# last accepted prediction results keyed by request_id (filled by prediction_api); a prediction can be recorded into project memory only from here,
# so a client cannot post an invented number.
def handle(handler, method, server_mod):
    parts = [p for p in urlsplit(handler.path).path.removeprefix(BASE).split("/") if p]
    mem = memory()
    try:
        if method == "GET" and parts == ["roles"]:
            return handler.send_json(200, {"roles": ROLES, "allow": {k: sorted(v) for k, v in ALLOW.items()}, "notice": DEMO_NOTICE, "raci_roles": pm.ROLES, "riba_stages": pm.RIBA,
                                           "decision_scopes": {k: list(v) for k, v in pm.DECISION_SCOPES.items()}, "qualification": pm.QUALIFICATION,
                                           "change_requests": {"statuses": list(cr.STATUSES), "priorities": list(cr.PRIORITIES), "targets": list(cr.TARGETS), "submit_roles": list(cr.SUBMIT_ROLES)}})
        if method == "GET" and parts == ["projects"]:
            _need(handler, "read")
            return handler.send_json(200, {"projects": mem.list_projects(), "qualification": pm.QUALIFICATION, "demo_notice": DEMO_NOTICE})
        if method == "POST" and parts == ["projects"]:
            _need(handler, "create_project")
            b = _json(handler)
            meta = b.get("metadata") if isinstance(b.get("metadata"), dict) else {}
            return handler.send_json(201, mem.create_project(b.get("name"), str(b.get("description") or ""), meta, b.get("actor")))
        if len(parts) >= 2 and parts[0] == "projects":
            pid, rest = parts[1], parts[2:]
            mem.project(pid)
            if method == "GET" and not rest:
                _need(handler, "read")
                return handler.send_json(200, {"project": mem.project(pid), **mem.cards(pid), "comparisons": mem.comparisons(pid), "tasks": [{k: t[k] for k in ("task_id", "rule_id", "riba_stage", "title", "suggested_role", "status", "assignee", "trigger_revision_id", "comparison_id")} for t in mem.tasks(pid)],
                                               "decision_count": len(mem.decisions(pid)), "demo_notice": DEMO_NOTICE})
            if method == "POST" and rest == ["revisions"]:
                _need(handler, "submit_revision")
                name = _text(handler, "X-File-Name", limit=200)
                data = _raw(handler, server_mod.MAX_FILE)
                request_id = _text(handler, "X-Change-Request") or None
                if request_id and cr.get(mem, pid, request_id)["status"] in cr.TERMINAL:
                    raise pm.MemoryError_(409, "invalid_transition", "That change request is closed, rejected or withdrawn.")
                focal = mem.get_lifecycle(pid)["focal_stage"]
                stage = _text(handler, "X-Riba-Stage", "5" if focal is None else str(focal), 2)
                r = mem.submit_revision(pid, name, data, parent=_text(handler, "X-Parent-Revision") or None, author=_text(handler, "X-Author") or None,
                                        source_application=_text(handler, "X-Source-Application", "browser upload", 60), riba_stage=stage, label=_text(handler, "X-Revision-Label"),
                                        change_request_id=request_id, rationale=_text(handler, "X-Revision-Rationale", limit=500))
                if request_id and r["duplicate"]:
                    raise pm.MemoryError_(409, "duplicate_revision", "Those bytes are identical to the latest revision: no revised model was registered.")
                return handler.send_json(201 if r["created"] else 200, r | {"pointers": mem.pointers(pid)})
            if method == "GET" and len(rest) == 3 and rest[0] == "revisions" and rest[2] == "ifc":
                _need(handler, "read")
                return handler.send(200, mem.get_ifc(pid, rest[1]), "application/octet-stream")
            if method == "POST" and rest == ["active"]:
                _need(handler, "set_active")
                return handler.send_json(200, mem.set_active(pid, str(_json(handler).get("revision_id"))))
            if method == "POST" and rest == ["comparisons"]:
                _need(handler, "compare")
                b = _json(handler)
                a, c = str(b.get("a")), str(b.get("b"))
                service = server_mod.service
                deadline = time.monotonic() + 150
                while not service.ANALYSIS.acquire(blocking=False):
                    if time.monotonic() > deadline:
                        raise pm.MemoryError_(429, "service_busy", "Another analysis kept the service busy for 150 s.")
                    time.sleep(0.25)
                try:
                    def engine(pa, pb, na, nb, sa, sb):
                        return server_mod.compute([pa, pb], [na, nb], [sa, sb], os.urandom(16).hex(), os.urandom(16).hex())[0]
                    cmp_ = mem.compare(pid, a, c, engine, force_new=b.get("force_new") is True)
                except (server_mod.APIError, ValueError) as exc:
                    raise pm.MemoryError_(422, "analysis_rejected", f"The comparison could not be assessed. {exc}") from exc
                finally:
                    service.ANALYSIS.release()
                return handler.send_json(200, {k: cmp_[k] for k in ("comparison_id", "rev_a", "rev_b", "created_utc", "engine_fingerprint", "payload_sha256", "summary", "reused")} | {"qualification": pm.QUALIFICATION})
            if method == "GET" and rest == ["comparisons"]:
                _need(handler, "read")
                return handler.send_json(200, {"comparisons": mem.comparisons(pid)})
            if method == "GET" and len(rest) == 2 and rest[0] == "comparisons":
                _need(handler, "read")
                c = mem.get_comparison(pid, rest[1])
                return handler.send_json(200, {k: c[k] for k in ("comparison_id", "rev_a", "rev_b", "created_utc", "engine_fingerprint", "payload_sha256", "summary")} | {"response": c["payload"],
                                               "note": "Stored exactly as computed by the engine whose fingerprint is shown; never regenerated on read."})
            if method == "POST" and len(rest) == 3 and rest[0] == "comparisons" and rest[2] == "tasks":
                _need(handler, "propose_tasks")
                c = mem.get_comparison(pid, rest[1])
                made = mem.create_tasks(pid, rest[1], pm.propose_tasks(c["payload"]))
                return handler.send_json(200, {"created": len(made), "task_ids": made, "tasks": [mem.task(t) for t in made][:100], "note": "Rule-based proposals (deterministic rule table, not trained AI). No person is assigned and nothing is approved."})
            if method == "GET" and rest == ["tasks"]:
                _need(handler, "read")
                return handler.send_json(200, {"tasks": mem.tasks(pid)})
            if method == "POST" and len(rest) == 3 and rest[0] == "tasks" and rest[2] == "events":
                b = _json(handler)
                kind = b.get("kind")
                _need(handler, "comment" if kind == "comment" else "task_status")
                if mem.task(rest[1])["project_id"] != pid:
                    raise pm.MemoryError_(404, "unknown_task", "No such review task in this project.")
                return handler.send_json(200, mem.task_event(rest[1], kind, b.get("actor"), b.get("body"), b.get("to_status"), b.get("assignee")))
            if method == "GET" and rest == ["change-requests"]:
                role = _need(handler, "read")
                return handler.send_json(200, {"requests": cr.list_all(mem, pid, role), "demo_notice": DEMO_NOTICE, "qualification": pm.QUALIFICATION})
            if method == "POST" and rest == ["change-requests"]:
                role = _role(handler)
                request, created = cr.submit(mem, pid, _json(handler), role)
                return handler.send_json(201 if created else 200, request)
            if method == "GET" and len(rest) == 2 and rest[0] == "change-requests":
                role = _need(handler, "read")
                return handler.send_json(200, cr.get(mem, pid, rest[1], role))
            if method == "POST" and len(rest) == 3 and rest[0] == "change-requests" and rest[2] == "events":
                role = _role(handler)
                return handler.send_json(200, cr.act(mem, pid, rest[1], _json(handler), role))
            if method == "GET" and rest == ["activity"]:
                _need(handler, "read")
                import decision_store
                return handler.send_json(200, {"activity": sorted(cr.activity(mem, pid) + decision_store.activity(mem, pid), key=lambda row: row["ts"]), "demo_notice": DEMO_NOTICE})
            if method == "GET" and rest == ["programme", "history"]:
                _need(handler, "read")
                return handler.send_json(200, {"history": mem.programme_history(pid)})
            if method == "POST" and len(rest) == 2 and rest[0] == "stages":
                _need(handler, "programme_edit")
                b = _json(handler)
                return handler.send_json(200, mem.save_stage(pid, rest[1], b.get("fields"), b.get("status"), b.get("note"), b.get("actor")))
            if method == "GET" and rest == ["programme"]:
                _need(handler, "read")
                return handler.send_json(200, mem.get_programme(pid))
            if method == "POST" and rest == ["programme"]:
                _need(handler, "programme_edit")
                b = _json(handler, 262144)
                if b.get("load_demo") is True:
                    return handler.send_json(200, mem.load_demo_programme(pid, b.get("actor")))
                return handler.send_json(200, mem.set_programme(pid, b.get("stages"), b.get("actor"), b.get("note")))
            if method == "POST" and rest == ["programme", "proposals"]:
                _need(handler, "programme_edit")
                b = _json(handler, 262144)
                return handler.send_json(201, mem.propose_programme(pid, str(b.get("revision_id") or ""), b.get("stages"), b.get("reason"), b.get("actor")))
            if method == "POST" and rest == ["programme", "adopt"]:
                _need(handler, "programme_edit")
                b = _json(handler)
                return handler.send_json(200, mem.adopt_proposal(pid, int(b.get("proposal_seq") or 0), b.get("reason"), b.get("actor")))
            if method == "GET" and rest == ["lifecycle"]:
                _need(handler, "read")
                return handler.send_json(200, {**mem.get_lifecycle(pid), "scenarios": {k: v["label"] for k, v in mem.SCENARIOS.items()}, "statuses_allowed": list(mem.STAGE_STATUSES)})
            if method == "POST" and rest == ["lifecycle"]:
                _need(handler, "lifecycle_edit")
                b = _json(handler)
                return handler.send_json(200, mem.set_lifecycle(pid, b.get("statuses"), b["focal_stage"] if "focal_stage" in b else "keep", b.get("scenario"), b.get("note"), b.get("actor")))
            if method == "GET" and rest == ["lifecycle", "history"]:
                _need(handler, "read")
                return handler.send_json(200, {"history": mem.lifecycle_history(pid)})
            if method == "GET" and rest == ["raci"]:
                _need(handler, "read")
                return handler.send_json(200, {"matrix": mem.raci_matrix(pid), "roles": pm.ROLES, "template": "Configurable demonstration template: PROPOSED, not contractual.", "history_entries": len(mem.raci_history(pid))})
            if method == "POST" and rest == ["raci"]:
                _need(handler, "raci_edit")
                b = _json(handler)
                if b.get("level") == "change_request":
                    cr.get(mem, pid, str(b.get("item_key") or ""))
                return handler.send_json(200, mem.set_raci(pid, b.get("level"), str(b.get("item_key") or ""), b.get("role"), b.get("letter", ""), b.get("actor")))
            if method == "GET" and rest == ["raci", "history"]:
                _need(handler, "read")
                return handler.send_json(200, {"history": mem.raci_history(pid)})
            if method == "GET" and rest == ["decisions"]:
                _need(handler, "read")
                return handler.send_json(200, {"decisions": mem.decisions(pid), "chain": mem.verify_chain(pid), "qualification": pm.QUALIFICATION})
            if method == "POST" and rest == ["decisions"]:
                b = _json(handler)
                _need(handler, f"decision:{b.get('scope')}" if f"decision:{b.get('scope')}" in ALLOW else "decision:revision_review")
                return handler.send_json(201, mem.record_decision(pid, b.get("revision_id"), b.get("scope"), b.get("decision"), b.get("rationale"), b.get("evidence") if isinstance(b.get("evidence"), dict) else {}, b.get("actor"), b.get("subject")))
            if method == "POST" and rest == ["predictions"]:
                _need(handler, "record_prediction")
                b = _json(handler)
                import prediction_api
                result = prediction_api.recent(str(b.get("request_id")))
                if result is None:
                    raise pm.MemoryError_(404, "unknown_prediction", "No accepted prediction with that request_id exists in this server run; only server-produced predictions can be recorded.")
                rid = str(b.get("revision_id"))
                mem.revision(pid, rid)
                return handler.send_json(201, {"artifact_id": mem.record_prediction(pid, rid, result), "request_id": result["request_id"]})
        raise pm.MemoryError_(404, "unknown_route", "Unknown project-memory route. Timed planning is unavailable.")
    except pm.MemoryError_ as exc:
        return _fail(handler, exc)
    except Exception:  # noqa: BLE001 - structured 500, never a dropped connection
        traceback.print_exc(file=sys.stderr)
        return _fail(handler, pm.MemoryError_(500, "internal_error", "The project-memory service hit an unexpected internal error."))
