"""Client change requests: a persistent workflow in the same Project Memory database, separate from engineering approvals.

A request is immutable once submitted; everything that happens to it is an appended, hash-chained event, and its current state is
the fold of those events. Authorizing a request only permits a professional to review it. No action here approves an engineering
item, clears D13 or accepts a revision."""
from __future__ import annotations

import tempfile
from hashlib import sha256
from pathlib import Path
from secrets import token_hex

import project_memory as pm

Error = pm.MemoryError_

STATUSES = ("submitted", "awaiting_pm_review", "clarification_requested", "authorized_for_review", "assigned", "in_progress",
            "revised_model_submitted", "awaiting_review", "closed", "rejected", "withdrawn")
TERMINAL = ("closed", "rejected", "withdrawn")
OPEN = tuple(s for s in STATUSES if s not in TERMINAL)
PRIORITIES = ("low", "normal", "high", "urgent")
TARGETS = ("whole_model", "storey", "element")
SUBMIT_ROLES = ("client", "project_manager")
SUBMIT_FIELDS = ("revision_id", "target_kind", "element_gid", "storey_name", "description", "rationale", "actor", "client_token")
EVENT_FIELDS = ("action", "actor", "rationale", "assignee", "assignee_role", "priority", "target_date", "revision_id", "decision")

# action -> (roles, statuses it is valid from, resulting status or None for "no change", rationale required)
ACTIONS = {
    "authorize": (("project_manager",), ("awaiting_pm_review",), "authorized_for_review", True),
    "reject": (("project_manager",), ("awaiting_pm_review", "clarification_requested", "authorized_for_review"), "rejected", True),
    "request_clarification": (("project_manager", "professional"), ("awaiting_pm_review", "assigned", "in_progress"), "clarification_requested", True),
    "provide_clarification": (("client", "project_manager"), ("clarification_requested",), "<resume>", True),
    "withdraw": (("client",), ("awaiting_pm_review", "clarification_requested", "authorized_for_review", "assigned"), "withdrawn", True),
    "assign": (("project_manager",), ("authorized_for_review", "assigned", "in_progress"), "assigned", False),
    "set_priority": (("project_manager",), OPEN, None, False),
    "acknowledge": (("professional",), ("assigned",), None, False),
    "start": (("professional",), ("assigned",), "in_progress", False),
    "respond": (("professional",), ("assigned", "in_progress", "revised_model_submitted", "awaiting_review"), None, True),
    "link_revision": (("professional",), ("in_progress",), "revised_model_submitted", False),
    "request_review": (("professional",), ("revised_model_submitted",), "awaiting_review", False),
    "client_feedback": (("client",), ("awaiting_review",), None, True),
    "return_for_rework": (("project_manager",), ("revised_model_submitted", "awaiting_review"), "in_progress", True),
    "close": (("project_manager",), ("awaiting_review",), "closed", True),
    # the client's further decision on the proposal; also appended to the project decision register, bound to this request
    "client_decision": (("client",), ("awaiting_review", "closed"), None, True),
}
# A professional asking for clarification must have been assigned; a project manager asks before authorizing.
CLARIFY_FROM = {"project_manager": ("awaiting_pm_review",), "professional": ("assigned", "in_progress")}


def valid_actions(status, role):
    out = []
    for name, (roles, froms, _, _) in ACTIONS.items():
        if role in roles and status in froms and (name != "request_clarification" or status in CLARIFY_FROM[role]):
            out.append(name)
    return out


def _text(value, name, low, high):
    text = (value or "").strip() if isinstance(value, (str, type(None))) else None
    if text is None or not low <= len(text) <= high:
        raise Error(422, f"invalid_{name}", f"{name} must be text of {low} to {high} characters.")
    return text


def _unknown(body, allowed):
    extra = sorted(set(body) - set(allowed))
    if extra:
        raise Error(422, "unknown_field", f"Unknown field(s): {extra}. Accepted: {list(allowed)}.")


def _check_target(mem, project_id, revision_id, kind, element_gid, storey_name):
    """The element or storey must exist in the exact stored IFC of that revision."""
    if kind == "whole_model":
        return None, None, None
    import ifcopenshell
    with tempfile.TemporaryDirectory(prefix="pmi-cr-") as folder:
        path = Path(folder) / "m.ifc"
        path.write_bytes(mem.get_ifc(project_id, revision_id))
        model = ifcopenshell.open(str(path))
    if kind == "storey":
        if storey_name not in {s.Name for s in model.by_type("IfcBuildingStorey")}:
            raise Error(422, "unknown_storey", f"Revision {revision_id} has no storey named {str(storey_name)[:40]!r}.")
        return None, None, storey_name
    try:
        element = model.by_guid(str(element_gid))
    except Exception:  # noqa: BLE001 - ifcopenshell raises RuntimeError for an unknown GlobalId
        element = None
    if element is None or not element.is_a("IfcElement"):
        raise Error(422, "unknown_element", f"Revision {revision_id} contains no element with that GlobalId.")
    label = f"{element.Name or element.is_a()} ({element.is_a()})"
    return str(element_gid), label[:120], None


def _append(mem, request_id, project_id, role, actor, action, from_status, to_status, rationale="", data=None):
    """Caller holds mem.lock."""
    who, kind = mem._actor(actor)
    row = mem.db.execute("SELECT entry_hash FROM change_request_events WHERE request_id=? ORDER BY event_id DESC LIMIT 1", (request_id,)).fetchone()
    prev = row["entry_hash"] if row else "0" * 64
    body = {"request_id": request_id, "project_id": project_id, "ts": pm.utc(), "actor": who, "actor_kind": kind, "role": role, "action": action,
            "from_status": from_status, "to_status": to_status, "rationale": rationale, "data": data or {}, "prev_hash": prev}
    digest = sha256(pm.canon(body).encode()).hexdigest()
    mem.db.execute("INSERT INTO change_request_events(request_id,project_id,ts,actor,actor_kind,role,action,from_status,to_status,rationale,data_json,prev_hash,entry_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (request_id, project_id, body["ts"], who, kind, role, action, from_status, to_status, rationale, pm.canon(data or {}), prev, digest))


def history(mem, request_id):
    out = []
    for r in mem.db.execute("SELECT * FROM change_request_events WHERE request_id=? ORDER BY event_id", (request_id,)):
        d = dict(r)
        d["data"] = pm.unjson(d.pop("data_json"))
        out.append(d)
    return out


def _chain_valid(events):
    prev = "0" * 64
    for e in events:
        body = {k: e[k] for k in ("request_id", "project_id", "ts", "actor", "actor_kind", "role", "action", "from_status", "to_status", "rationale", "data", "prev_hash")}
        if e["prev_hash"] != prev or sha256(pm.canon(body).encode()).hexdigest() != e["entry_hash"]:
            return False
        prev = e["entry_hash"]
    return True


def get(mem, project_id, request_id, role=None):
    row = mem.db.execute("SELECT * FROM change_requests WHERE project_id=? AND request_id=?", (project_id, request_id)).fetchone()
    if row is None:
        raise Error(404, "unknown_change_request", "No such change request in this project.")
    events = history(mem, request_id)
    state = {"status": None, "assignee": None, "assignee_role": None, "priority": None, "target_date": None, "revised_revision_id": None, "acknowledged": False, "resume_status": None}
    for e in events:
        if e["to_status"]:
            state["status"] = e["to_status"]
        data = e["data"]
        for key in ("priority", "target_date"):
            if data.get(key):
                state[key] = data[key]
        if e["action"] == "assign":
            state.update(assignee=data["assignee"], assignee_role=data.get("assignee_role"), acknowledged=False)
        elif e["action"] == "acknowledge":
            state["acknowledged"] = True
        elif e["action"] == "link_revision":
            state["revised_revision_id"] = data["revision_id"]
        elif e["action"] == "request_clarification":
            state["resume_status"] = e["from_status"]
    out = dict(row) | state | {"history": events, "chain_valid": _chain_valid(events), "updated_utc": events[-1]["ts"], "qualification": pm.QUALIFICATION}
    out.pop("client_token", None)
    if role:
        out["valid_actions"] = valid_actions(state["status"], role)
    return out


def list_all(mem, project_id, role=None):
    mem.project(project_id)
    return [get(mem, project_id, r["request_id"], role) for r in mem.db.execute("SELECT request_id FROM change_requests WHERE project_id=? ORDER BY seq", (project_id,))]


def submit(mem, project_id, body, role):
    """Returns (request, created). A repeated client_token returns the original request; an identical open request is refused."""
    mem.project(project_id)
    if role not in SUBMIT_ROLES:
        raise Error(403, "role_not_permitted", f"The {role} demonstration role may not submit a client change request.")
    _unknown(body, SUBMIT_FIELDS)
    description = _text(body.get("description"), "description", 3, 2000)
    rationale = _text(body.get("rationale"), "rationale", 3, 2000)
    token = _text(body.get("client_token"), "client_token", 0, 80) or None
    kind = body.get("target_kind") or "whole_model"
    if kind not in TARGETS:
        raise Error(422, "invalid_target_kind", f"target_kind must be one of {list(TARGETS)}.")
    revision = mem.revision(project_id, str(body.get("revision_id") or ""))
    rid = revision["revision_id"]
    gid, label, storey = _check_target(mem, project_id, rid, kind, body.get("element_gid"), body.get("storey_name"))
    with mem.lock:
        if token:
            row = mem.db.execute("SELECT request_id FROM change_requests WHERE project_id=? AND client_token=?", (project_id, token)).fetchone()
            if row:
                return get(mem, project_id, row["request_id"], role), False
        wanted = (rid, kind, gid, storey, " ".join(description.lower().split()))
        for other in list_all(mem, project_id):
            if other["status"] in OPEN and wanted == (other["revision_id"], other["target_kind"], other["element_gid"], other["storey_name"], " ".join(other["description"].lower().split())):
                raise Error(409, "duplicate_request", f"This request is already open as {other['request_id']} ({other['status'].replace('_', ' ')}). Nothing new was recorded.")
        seq = mem.db.execute("SELECT COUNT(*) FROM change_requests WHERE project_id=?", (project_id,)).fetchone()[0] + 1
        request_id = f"CR-{seq:04d}-{token_hex(3)}"
        who, actor_kind = mem._actor(body.get("actor"))
        lifecycle = mem.get_lifecycle(project_id)
        stage = None if lifecycle["focal_stage"] is None else str(lifecycle["focal_stage"])
        mem.db.execute("INSERT INTO change_requests VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (request_id, project_id, seq, pm.utc(), rid, revision["ifc_sha256"], kind, gid, label, storey, description, rationale, who, actor_kind, role, stage, token))
        _append(mem, request_id, project_id, role, body.get("actor"), "submit", None, "submitted", rationale)
        _append(mem, request_id, project_id, "system", "pmi-workflow", "queue", "submitted", "awaiting_pm_review", "Queued for the project manager.")
    return get(mem, project_id, request_id, role), True


def _descends(mem, project_id, revision_id, ancestor):
    seen = set()
    while revision_id and revision_id not in seen:
        seen.add(revision_id)
        revision_id = mem.revision(project_id, revision_id)["parent_revision_id"]
        if revision_id == ancestor:
            return True
    return False


def check_binding(mem, request, revision_id):
    """A revised proposal must be a genuinely new, later descendant of the revision the request is about."""
    project_id = request["project_id"]
    revision, base = mem.revision(project_id, revision_id), mem.revision(project_id, request["revision_id"])
    problem = None
    if revision["seq"] <= base["seq"]:
        problem = "it is not later than the revision the request is about"
    elif revision["ifc_sha256"] == base["ifc_sha256"]:
        problem = "its IFC bytes are identical to the revision the request is about"
    elif not _descends(mem, project_id, revision_id, base["revision_id"]):
        problem = "it does not descend from the revision the request is about"
    elif revision["submitted_utc"] < request["ts"]:
        problem = "it was registered before the request was submitted"
    else:
        context = mem.revision_context(project_id, revision_id)
        if context.get("change_request_id") not in (None, request["request_id"]):
            problem = f"it was registered for another request ({context['change_request_id']})"
    if problem:
        raise Error(422, "invalid_revision_binding", f"{revision_id} cannot answer {request['request_id']}: {problem}.")


def act(mem, project_id, request_id, body, role):
    _unknown(body, EVENT_FIELDS)
    action = body.get("action")
    if action not in ACTIONS:
        raise Error(422, "invalid_action", f"action must be one of {sorted(ACTIONS)}. There is no engineering-approval action.")
    roles, froms, to, needs_rationale = ACTIONS[action]
    with mem.lock:
        request = get(mem, project_id, request_id)
        if role not in roles:
            raise Error(403, "role_not_permitted", f"The {role} demonstration role may not perform '{action}'.")
        status = request["status"]
        if action not in valid_actions(status, role):
            raise Error(409, "invalid_transition", f"'{action}' is not valid while the request is '{status.replace('_', ' ')}'.")
        rationale = _text(body.get("rationale"), "rationale", 3 if needs_rationale else 0, 2000)
        data = {}
        priority, target = body.get("priority") or None, body.get("target_date") or None
        if priority or target:
            if role != "project_manager":
                raise Error(403, "role_not_permitted", "Only the project manager sets priority and target response date.")
            if priority and priority not in PRIORITIES:
                raise Error(422, "invalid_priority", f"priority must be one of {list(PRIORITIES)}.")
            data.update({k: v for k, v in (("priority", priority), ("target_date", mem._date(target, "target_date"))) if v})
        if action == "set_priority" and not data:
            raise Error(422, "nothing_to_set", "Give a priority, a target date, or both.")
        if action == "assign":
            data["assignee"] = _text(body.get("assignee"), "assignee", 1, 80)
            role_name = body.get("assignee_role") or None
            if role_name and (role_name not in pm.ROLES or role_name == "Client"):
                raise Error(422, "invalid_assignee_role", f"assignee_role must be one of {[x for x in pm.ROLES if x != 'Client']}.")
            data["assignee_role"] = role_name
        if action == "link_revision":
            revision_id = str(body.get("revision_id") or "")
            check_binding(mem, request, revision_id)
            data["revision_id"] = revision_id
        if action == "client_decision":
            record = mem.record_decision(project_id, request["revised_revision_id"], "client_scope", body.get("decision"), rationale,
                                         evidence={"change_request_id": request_id}, actor=body.get("actor"), subject=request_id)
            data.update(decision=record["decision"], revision_id=request["revised_revision_id"])
        if to == "<resume>":
            to = request["resume_status"] or "awaiting_pm_review"
        _append(mem, request_id, project_id, role, body.get("actor"), action, status, to, rationale, data)
    return get(mem, project_id, request_id, role)


def activity(mem, project_id):
    """Every project record in one time-ordered list, read from the same append-only tables the screens use."""
    mem.project(project_id)
    rows = []

    def add(kind, ts, actor, summary, rationale="", ref=None):
        rows.append({"kind": kind, "ts": ts, "actor": actor, "summary": summary, "rationale": rationale or "", "ref": ref})

    for r in mem.revisions(project_id):
        context = mem.revision_context(project_id, r["revision_id"])
        extra = f" for {context['change_request_id']}" if context.get("change_request_id") else ""
        add("revision", r["submitted_utc"], r["author"], f"{r['revision_id']} registered ({r['filename']}) at Stage {r['riba_stage']}{extra}", context.get("rationale"), r["revision_id"])
    for r in mem.db.execute("SELECT * FROM change_request_events WHERE project_id=? ORDER BY event_id", (project_id,)):
        move = f" → {r['to_status'].replace('_', ' ')}" if r["to_status"] else ""
        add("change_request", r["ts"], r["actor"], f"{r['request_id']}: {r['action'].replace('_', ' ')}{move}", r["rationale"], r["request_id"])
    for r in mem.decisions(project_id):
        about = f", {r['subject']}" if str(r["subject"] or "").startswith("CR-") else ""
        add("decision", r["ts"], r["actor"], f"{r['scope'].replace('_', ' ')}: {r['decision'].replace('_', ' ')} ({r['revision_id'] or 'no revision'}{about})", r["rationale"], r["revision_id"])
    previous = {str(i): "not_started" for i in range(8)}
    focal = None
    for r in mem.lifecycle_history(project_id):
        statuses = pm.unjson(r["statuses_json"])
        changes = [f"Stage {k} {previous[k].replace('_', ' ')} → {v.replace('_', ' ')}" for k, v in sorted(statuses.items()) if previous[k] != v]
        if r["focal_stage"] != focal:
            changes.append(f"current stage → {r['focal_stage'] if r['focal_stage'] is not None else 'none'}")
        previous, focal = statuses, r["focal_stage"]
        add("lifecycle", r["ts"], r["actor"], "; ".join(changes) or "stage status re-recorded", r["note"])
    for r in mem.programme_history(project_id):
        label = {"baseline": "programme recorded", "proposal": "revised dates proposed", "adoption": "proposal adopted"}[r["kind"]]
        add("programme", r["ts"], r["actor"], label + (" (demonstration dates)" if r["is_demo"] else ""), r["reason"], r["revision_id"])
    for r in mem.raci_history(project_id):
        add("raci", r["ts"], r["actor"], f"RACI {r['level'].replace('_', ' ')} {r['item_key']}: {r['role']} {r['old_letter'] or '—'} → {r['new_letter'] or '—'}", "", r["item_key"])
    for r in mem.db.execute("SELECT e.* FROM task_events e JOIN review_tasks t ON t.task_id=e.task_id WHERE t.project_id=? ORDER BY e.event_id", (project_id,)):
        add("review_task", r["ts"], r["actor"], f"review task {r['task_id'][:8]}: {r['kind']}{' → ' + r['to_status'] if r['to_status'] else ''}", r["body"], r["task_id"])
    return sorted(rows, key=lambda row: row["ts"])
