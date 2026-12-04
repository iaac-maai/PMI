"""Decision Intelligence records in Project Memory: immutable comparison snapshots, professional proposals and a hash-chained,
append-only decision workflow. Same SQLite database as the rest of Project Memory; nothing is ever updated or deleted.

No action here is an engineering approval, an R0 run or a schedule. Roles are self-declared demonstration roles."""
from __future__ import annotations

from hashlib import sha256
from secrets import token_hex

import change_requests as cr
import decision_core as core
import project_memory as pm

Error = pm.MemoryError_
TABLES = {
    "decision_snapshots": "snapshot_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, seq INTEGER NOT NULL, ts TEXT NOT NULL, actor TEXT, actor_kind TEXT, role TEXT, kind TEXT NOT NULL, context_key TEXT NOT NULL, context_sha256 TEXT NOT NULL, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, client_token TEXT, request_sha256 TEXT",
    "decision_proposals": "proposal_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT, actor_kind TEXT, role TEXT, content_json TEXT NOT NULL, content_sha256 TEXT NOT NULL, client_token TEXT, request_sha256 TEXT",
    "decision_events": "event_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, snapshot_id TEXT NOT NULL, alternative_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT, actor_kind TEXT, role TEXT, action TEXT NOT NULL, from_status TEXT, to_status TEXT, rationale TEXT, data_json TEXT NOT NULL, prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL, client_token TEXT, request_sha256 TEXT",
}
# action -> (role, statuses it is valid from, resulting status, rationale required). None = no decision thread yet.
ACTIONS = {
    "select": ("project_manager", (None, "rejected", "withdrawn", "superseded"), "selected", True),
    "reject_alternative": ("project_manager", (None, "selected", "professional_accepted", "professional_rejected", "client_changes_requested"), "rejected", True),
    "assign_verification": ("project_manager", ("selected", "professional_rejected"), "awaiting_professional", False),
    "professional_accept": ("professional", ("awaiting_professional",), "professional_accepted", True),
    "professional_reject": ("professional", ("awaiting_professional",), "professional_rejected", True),
    "submit_to_client": ("project_manager", ("professional_accepted",), "with_client", False),
    "client_approve": ("client", ("with_client",), "client_approved", True),
    "client_request_changes": ("client", ("with_client",), "client_changes_requested", True),
    "withdraw": ("project_manager", ("selected", "awaiting_professional", "professional_accepted", "professional_rejected", "with_client", "client_changes_requested"), "withdrawn", True),
}
LIVE = ("selected", "awaiting_professional", "professional_accepted", "professional_rejected", "with_client", "client_approved", "client_changes_requested")
CLIENT_VISIBLE = ("with_client", "client_approved", "client_changes_requested")
ADVANCING = ("assign_verification", "professional_accept", "submit_to_client", "client_approve")
VARIABLES = ("Construction sequencing", "Workforce allocation", "Formwork allocation and reuse", "Equipment allocation", "Procurement strategy", "Material alternative", "Construction method", "Design alternative")
REVIEW_VARIABLES = ("Material alternative", "Construction method", "Design alternative")
RECORD_NOTE = "Project record only. Not an engineering approval; 88 engineering approvals remain pending."
SYNTHETIC_KEY = "synthetic:" + "SYN-DI-001"


def ensure(mem):
    with mem.lock:
        for name, columns in TABLES.items():
            mem.db.execute(f"CREATE TABLE IF NOT EXISTS {name}({columns})")
            for op in ("UPDATE", "DELETE"):
                mem.db.execute(f"CREATE TRIGGER IF NOT EXISTS {name}_no_{op.lower()} BEFORE {op} ON {name} BEGIN SELECT RAISE(ABORT, 'append-only: {name} rows are immutable'); END")


def _fields(body, allowed):
    extra = sorted(set(body) - set(allowed))
    if extra:
        raise Error(422, "unknown_field", f"Unknown field(s): {extra}. Accepted: {list(allowed)}.")


def _text(value, name, low, high):
    return cr._text(value, name, low, high)


def _request_digest(body, role):
    return core.digest({"role": role, "body": {k: v for k, v in body.items() if k != "client_token"}})


def _replayed(mem, table, column, project_id, token, request):
    """The stored row for a repeated key, or None. The same key with a different request is refused."""
    row = mem.db.execute(f"SELECT {column} AS id, request_sha256 FROM {table} WHERE project_id=? AND client_token=?", (project_id, token)).fetchone() if token else None
    if row is None:
        return None
    if row["request_sha256"] != request:
        raise Error(409, "idempotency_conflict", "That request key was already used for a different request. Nothing was recorded.")
    return row["id"]


def _core(call):
    try:
        return call()
    except core.DecisionError as exc:
        raise Error(exc.status, exc.code, str(exc)) from None


def _need_role(role, allowed, action):
    if role not in allowed:
        raise Error(403, "role_not_permitted", f"The {role} demonstration role may not {action}.")


# ---- proposals --------------------------------------------------------------------------------------------------------------------------
def proposals(mem, project_id, revision_id=None):
    ensure(mem)
    out = []
    for r in mem.db.execute("SELECT * FROM decision_proposals WHERE project_id=? ORDER BY rowid", (project_id,)):
        content = pm.unjson(r["content_json"])
        if revision_id is None or content["revised_revision_id"] == revision_id:
            out.append({"proposal_id": r["proposal_id"], "ts": r["ts"], "actor": r["actor"], "role": r["role"], **content})
    return out


def add_proposal(mem, project_id, body, role):
    ensure(mem)
    mem.project(project_id)
    _need_role(role, ("professional",), "register a technical proposal")
    _fields(body, ("title", "description", "variables", "revised_revision_id", "geometry_revision_id", "actor", "client_token"))
    title = _text(body.get("title"), "title", 3, 120)
    description = _text(body.get("description"), "description", 3, 1200)
    variables = body.get("variables")
    if not isinstance(variables, dict) or not variables or set(variables) - set(VARIABLES):
        raise Error(422, "invalid_variables", f"variables must name at least one of {list(VARIABLES)}.")
    variables = {k: _text(v, "variable_value", 1, 200) for k, v in variables.items()}
    revised = mem.revision(project_id, str(body.get("revised_revision_id") or ""))
    geometry = body.get("geometry_revision_id") or None
    sha = None
    if geometry:
        linked = mem.revision(project_id, str(geometry))
        if linked["seq"] <= revised["seq"] or linked["ifc_sha256"] == revised["ifc_sha256"]:
            raise Error(422, "invalid_geometry_revision", "Proposal geometry must be a later registered revision with different IFC bytes than the revision it answers.")
        geometry, sha = linked["revision_id"], linked["ifc_sha256"]
    token = _text(body.get("client_token"), "client_token", 0, 80) or None
    content = {"title": title, "description": description, "variables": variables, "revised_revision_id": revised["revision_id"], "revision_id": geometry, "revision_sha256": sha,
               "requires_professional_review": bool(set(variables) & set(REVIEW_VARIABLES))}
    request = _request_digest(body, role)
    with mem.lock:
        existing = _replayed(mem, "decision_proposals", "proposal_id", project_id, token, request)
        if existing:
            return next(p for p in proposals(mem, project_id) if p["proposal_id"] == existing), False
        count = mem.db.execute("SELECT COUNT(*) FROM decision_proposals WHERE project_id=?", (project_id,)).fetchone()[0]
        proposal_id = f"ALT-{count + 1:03d}-{token_hex(2)}"
        who, actor_kind = mem._actor(body.get("actor"))
        text = pm.canon(content)
        mem.db.execute("INSERT INTO decision_proposals VALUES(?,?,?,?,?,?,?,?,?,?)", (proposal_id, project_id, pm.utc(), who, actor_kind, role, text, sha256(text.encode()).hexdigest(), token, request))
    return next(p for p in proposals(mem, project_id) if p["proposal_id"] == proposal_id), True


# ---- evaluation ---------------------------------------------------------------------------------------------------------------------------
def _pair(mem, project_id, a, b):
    original, revised = mem.revision(project_id, str(a or "")), mem.revision(project_id, str(b or ""))
    if original["seq"] >= revised["seq"]:
        raise Error(422, "invalid_revision_pair", "Choose an earlier revision as original and a later one as revised.")
    return original, revised


def _context_identity(mem, project_id, kind, a=None, b=None):
    """(context_key, digest). A change in any input of an evaluation changes the digest, which makes older snapshots stale."""
    engine = core.engine_provenance()["files"]
    if kind == "synthetic":
        return SYNTHETIC_KEY, core.digest({"scenario": core.load_scenario()["sha256"], "engine": engine})
    original, revised = _pair(mem, project_id, a, b)
    key = f"revision:{original['revision_id']}:{revised['revision_id']}"
    return key, core.digest({"pair": [original["ifc_sha256"], revised["ifc_sha256"]], "proposals": [p["proposal_id"] for p in proposals(mem, project_id, revised["revision_id"])], "engine": engine})


def evaluate(mem, project_id, body):
    """Computes without writing anything."""
    ensure(mem)
    mem.project(project_id)
    kind = body.get("kind")
    if kind not in ("synthetic", "revision"):
        raise Error(422, "invalid_kind", "kind must be 'synthetic' or 'revision'.")
    policy, sliders, constraints = body.get("policy") or "balanced", body.get("weights"), body.get("constraints")
    if kind == "synthetic":
        result = _core(lambda: core.evaluate_synthetic(policy, sliders, constraints))
    else:
        original, revised = _pair(mem, project_id, body.get("a"), body.get("b"))
        result = _core(lambda: core.evaluate_revision(project_id, (original, revised), proposals(mem, project_id, revised["revision_id"]), policy, sliders, constraints))
    return result


def create_snapshot(mem, project_id, body, role):
    ensure(mem)
    _need_role(role, ("project_manager",), "record an evaluation")
    _fields(body, ("kind", "a", "b", "policy", "weights", "constraints", "actor", "client_token"))
    token = _text(body.get("client_token"), "client_token", 0, 80) or None
    result = evaluate(mem, project_id, body)
    key, identity = _context_identity(mem, project_id, result["kind"], body.get("a"), body.get("b"))
    request = _request_digest(body, role)
    with mem.lock:
        existing = _replayed(mem, "decision_snapshots", "snapshot_id", project_id, token, request)
        if existing:
            return snapshot(mem, project_id, existing), False
        seq = mem.db.execute("SELECT COUNT(*) FROM decision_snapshots WHERE project_id=?", (project_id,)).fetchone()[0] + 1
        snapshot_id = f"CMP-{seq:04d}-{token_hex(3)}"
        who, actor_kind = mem._actor(body.get("actor"))
        text = pm.canon(result)
        mem.db.execute("INSERT INTO decision_snapshots VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (snapshot_id, project_id, seq, pm.utc(), who, actor_kind, role, result["kind"], key, identity, text, sha256(text.encode()).hexdigest(), token, request))
    return snapshot(mem, project_id, snapshot_id), True


def snapshot(mem, project_id, snapshot_id):
    ensure(mem)
    row = mem.db.execute("SELECT * FROM decision_snapshots WHERE project_id=? AND snapshot_id=?", (project_id, snapshot_id)).fetchone()
    if row is None:
        raise Error(404, "unknown_snapshot", "No such stored comparison in this project.")
    if sha256(row["content_json"].encode()).hexdigest() != row["content_sha256"]:
        raise Error(500, "snapshot_corrupt", "The stored comparison no longer matches its fingerprint.")
    result = pm.unjson(row["content_json"])
    latest = mem.db.execute("SELECT snapshot_id FROM decision_snapshots WHERE project_id=? AND context_key=? ORDER BY seq DESC LIMIT 1", (project_id, row["context_key"])).fetchone()["snapshot_id"]
    pair = result.get("pair") or [None, None]
    _, identity = _context_identity(mem, project_id, row["kind"], *pair)
    stale = None
    if identity != row["context_sha256"]:
        stale = "Its inputs have changed since it was recorded (proposals, scenario or engine)."
    elif row["kind"] == "revision" and mem.revisions(project_id)[-1]["seq"] > mem.revision(project_id, pair[1])["seq"]:
        stale = f"A newer revision than {pair[1]} has been registered."
    elif latest != snapshot_id:
        stale = f"A later evaluation ({latest}) replaced it."
    return {"snapshot_id": snapshot_id, "seq": row["seq"], "ts": row["ts"], "actor": row["actor"], "role": row["role"], "kind": row["kind"], "context_key": row["context_key"],
            "content_sha256": row["content_sha256"], "stale": stale, "result": result}


def snapshots(mem, project_id):
    ensure(mem)
    return [{"snapshot_id": r["snapshot_id"], "seq": r["seq"], "ts": r["ts"], "actor": r["actor"], "kind": r["kind"], "context_key": r["context_key"], "content_sha256": r["content_sha256"]}
            for r in mem.db.execute("SELECT * FROM decision_snapshots WHERE project_id=? ORDER BY seq", (project_id,))]


# ---- decision threads ---------------------------------------------------------------------------------------------------------------------
def _events(mem, project_id):
    out = []
    for r in mem.db.execute("SELECT * FROM decision_events WHERE project_id=? ORDER BY event_id", (project_id,)):
        e = dict(r)
        e["data"] = pm.unjson(e.pop("data_json"))
        e.pop("client_token", None)
        out.append(e)
    return out


HASHED = ("project_id", "snapshot_id", "alternative_id", "ts", "actor", "actor_kind", "role", "action", "from_status", "to_status", "rationale", "data", "prev_hash")


def chain_valid(events):
    prev = "0" * 64
    for e in events:
        if e["prev_hash"] != prev or sha256(pm.canon({k: e[k] for k in HASHED}).encode()).hexdigest() != e["entry_hash"]:
            return False
        prev = e["entry_hash"]
    return True


def _append(mem, project_id, snapshot_id, alternative_id, role, actor, action, from_status, to_status, rationale, data, token=None, request=None):
    """Caller holds mem.lock."""
    who, actor_kind = mem._actor(actor)
    row = mem.db.execute("SELECT entry_hash FROM decision_events WHERE project_id=? ORDER BY event_id DESC LIMIT 1", (project_id,)).fetchone()
    body = {"project_id": project_id, "snapshot_id": snapshot_id, "alternative_id": alternative_id, "ts": pm.utc(), "actor": who, "actor_kind": actor_kind, "role": role,
            "action": action, "from_status": from_status, "to_status": to_status, "rationale": rationale, "data": data, "prev_hash": row["entry_hash"] if row else "0" * 64}
    entry = sha256(pm.canon(body).encode()).hexdigest()
    mem.db.execute("INSERT INTO decision_events(project_id,snapshot_id,alternative_id,ts,actor,actor_kind,role,action,from_status,to_status,rationale,data_json,prev_hash,entry_hash,client_token,request_sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (project_id, snapshot_id, alternative_id, body["ts"], who, actor_kind, role, action, from_status, to_status, rationale, pm.canon(data), body["prev_hash"], entry, token, request))


def valid_actions(status, role):
    return [name for name, (who, froms, _, _) in ACTIONS.items() if who == role and status in froms]


def threads(mem, project_id, role=None):
    """One thread per (snapshot, alternative), folded from its events."""
    ensure(mem)
    grouped = {}
    for e in _events(mem, project_id):
        grouped.setdefault((e["snapshot_id"], e["alternative_id"]), []).append(e)
    out = []
    for (snapshot_id, alternative_id), history in grouped.items():
        snap = snapshot(mem, project_id, snapshot_id)
        card = next(a for a in snap["result"]["alternatives"] if a["id"] == alternative_id)
        thread = {"snapshot_id": snapshot_id, "alternative_id": alternative_id, "title": card["title"], "kind": snap["kind"], "context_key": snap["context_key"],
                  "status": history[-1]["to_status"], "assignee": next((e["data"]["assignee"] for e in reversed(history) if e["data"].get("assignee")), None),
                  "history": history, "evidence_stale": _evidence_stale(mem, project_id, snap), "updated_utc": history[-1]["ts"], "note": RECORD_NOTE}
        if role:
            thread["valid_actions"] = valid_actions(thread["status"], role)
        out.append(thread)
    return out


def _evidence_stale(mem, project_id, snap):
    """Evidence staleness blocks further approval; a mere later re-evaluation does not rewrite an existing decision."""
    return None if snap["stale"] is None or snap["stale"].startswith("A later evaluation") else snap["stale"]


def act(mem, project_id, body, role):
    ensure(mem)
    mem.project(project_id)
    _fields(body, ("snapshot_id", "alternative_id", "action", "rationale", "assignee", "acknowledged_limitations", "actor", "client_token"))
    action = body.get("action")
    if action not in ACTIONS:
        raise Error(422, "invalid_action", f"action must be one of {sorted(ACTIONS)}. There is no engineering-approval action.")
    needed_role, froms, to_status, needs_rationale = ACTIONS[action]
    token = _text(body.get("client_token"), "client_token", 0, 80) or None
    with mem.lock:
        _need_role(role, (needed_role,), f"perform '{action}'")
        request = _request_digest(body, role)
        if _replayed(mem, "decision_events", "event_id", project_id, token, request):
            return {"threads": threads(mem, project_id, role), "recorded": False}
        snap = snapshot(mem, project_id, str(body.get("snapshot_id") or ""))
        alternative_id = str(body.get("alternative_id") or "")
        card = next((a for a in snap["result"]["alternatives"] if a["id"] == alternative_id), None)
        if card is None:
            raise Error(404, "unknown_alternative", "That alternative is not part of the stored comparison.")
        mine = [t for t in threads(mem, project_id) if (t["snapshot_id"], t["alternative_id"]) == (snap["snapshot_id"], alternative_id)]
        status = mine[0]["status"] if mine else None
        if status not in froms:
            raise Error(409, "invalid_transition", f"'{action}' is not valid while this alternative is '{(status or 'not selected').replace('_', ' ')}'.")
        rationale = _text(body.get("rationale"), "rationale", 3 if needs_rationale else 0, 2000)
        data = {"content_sha256": snap["content_sha256"], "alternative_values": card["values"], "policy": snap["result"]["policy"], "weights": snap["result"]["weights"],
                "alternative_digest": core.digest(card), "note": RECORD_NOTE}
        if action == "select":
            if snap["stale"]:
                raise Error(409, "stale_snapshot", f"Evaluate again before selecting. {snap['stale']}")
            if not card["selectable"]:
                raise Error(422, "not_selectable", f"This alternative cannot be selected: {card['explanation']['verdict']}")
            acknowledged = body.get("acknowledged_limitations")
            if acknowledged is not True:
                raise Error(422, "limitations_not_acknowledged", "Confirm that you have read the limitations before selecting.")
            data.update(acknowledged_limitations=card["explanation"]["uncertainty"], rejected_alternatives=[
                {"id": a["id"], "title": a["title"], "why": a["explanation"]["verdict"]} for a in snap["result"]["alternatives"] if a["id"] != alternative_id and a["role"] != "original_scope"])
        if action in ADVANCING and mine and mine[0]["evidence_stale"]:
            raise Error(409, "stale_evidence", f"This decision rests on evidence that is out of date. {mine[0]['evidence_stale']} Withdraw it and evaluate again.")
        if action == "assign_verification":
            data["assignee"] = _text(body.get("assignee"), "assignee", 1, 80)
        if action == "select":
            # one live preferred proposal per context: earlier ones are superseded, never overwritten
            for other in threads(mem, project_id):
                if other["context_key"] == snap["context_key"] and other["status"] in LIVE and (other["snapshot_id"], other["alternative_id"]) != (snap["snapshot_id"], alternative_id):
                    _append(mem, project_id, other["snapshot_id"], other["alternative_id"], "system", "pmi-workflow", "superseded", other["status"], "superseded",
                            f"Replaced by {alternative_id} in {snap['snapshot_id']}.", {"superseded_by": [snap["snapshot_id"], alternative_id]})
        _append(mem, project_id, snap["snapshot_id"], alternative_id, role, body.get("actor"), action, status, to_status, rationale, data, token, request)
    return {"threads": threads(mem, project_id, role), "recorded": True}


def client_view(mem, project_id):
    """What a client may see: proposals actually submitted to them, with outcomes but without rates or internal inputs."""
    out = []
    for t in threads(mem, project_id, "client"):
        if not any(e["to_status"] == "with_client" for e in t["history"]):
            continue
        snap = snapshot(mem, project_id, t["snapshot_id"])
        result = snap["result"]
        keep = ("id", "title", "role", "status", "values", "delta_percent", "pareto", "geometry")
        simple = [{**{k: a[k] for k in keep}, "verdict": a["explanation"]["verdict"], "better": a["explanation"]["better"], "worse": a["explanation"]["worse"], "what_changed": a["explanation"]["what_changed"],
                   "uncertainty": a["explanation"]["uncertainty"], "chosen": a["id"] == t["alternative_id"], "unavailable": a["unavailable"]} for a in result["alternatives"]]
        history = [{k: e[k] for k in ("ts", "actor", "role", "action", "to_status", "rationale")} for e in t["history"] if e["action"] in ("submit_to_client", "client_approve", "client_request_changes", "withdraw", "superseded", "professional_accept")]
        out.append({k: t[k] for k in ("snapshot_id", "alternative_id", "title", "kind", "status", "evidence_stale", "updated_utc", "note", "valid_actions")} |
                   {"hypothetical": result["hypothetical"], "label": result["label"], "pair": result.get("pair"), "units": result.get("units", core.UNIT_LABEL), "alternatives": simple, "history": history})
    return out


def activity(mem, project_id):
    ensure(mem)
    rows = []

    def add(ts, actor, summary, rationale, ref):
        rows.append({"kind": "decision_intelligence", "ts": ts, "actor": actor, "summary": summary, "rationale": rationale or "", "ref": ref})

    for s in snapshots(mem, project_id):
        tag = "HYPOTHETICAL demonstration " if s["kind"] == "synthetic" else ""
        add(s["ts"], s["actor"], f"{tag}comparison {s['snapshot_id']} recorded", "", s["snapshot_id"])
    for p in proposals(mem, project_id):
        add(p["ts"], p["actor"], f"proposal {p['proposal_id']} registered: {p['title']}", p["description"], p["proposal_id"])
    for e in _events(mem, project_id):
        tag = "HYPOTHETICAL demonstration: " if e["alternative_id"].startswith("SYN-") else ""
        add(e["ts"], e["actor"], f"{tag}{e['alternative_id']}: {e['action'].replace('_', ' ')} → {e['to_status'].replace('_', ' ')} ({e['snapshot_id']})", e["rationale"], e["snapshot_id"])
    return rows


# ---- decision context: only what the project actually holds ------------------------------------------------------------------------------
def _consequences(payload):
    data = payload["data"]
    names = {}
    for side in ("baseline", "revised"):
        for e in data["generations"][side]["generation"]["elements"]:
            names[e["global_id"]] = {"gid": e["global_id"], "name": e.get("name") or e.get("short_id") or e["global_id"], "ifc_class": e.get("ifc_class"), "storey": e.get("storey_name")}
    changes = data.get("architectural_changes", [])
    added = [c for c in changes if c["source_status"] == "added"]
    removed = [c for c in changes if c["source_status"] == "removed"]
    interface = [c for c in changes if c["source_status"] not in ("added", "removed") and all(x == "physical_interface" for x in c["categories"])]
    modified = [c for c in changes if c["source_status"] not in ("added", "removed") and c not in interface]
    listing = lambda rows: [names.get(c["element_id"], {"gid": c["element_id"], "name": c["element_id"]}) for c in rows[:200]]  # noqa: E731
    volumes = {}
    for side in ("baseline", "revised"):
        for e in data["generations"][side]["generation"]["elements"]:
            value = (e.get("quantities") or {}).get("volume_m3_geometry")
            if isinstance(value, (int, float)):
                bucket = volumes.setdefault(e.get("ifc_class") or "?", {"baseline": 0.0, "revised": 0.0})
                bucket[side] += value
    counts = data.get("counts") or {}
    return {
        "elements": {"added": listing(added), "removed": listing(removed), "modified": listing(modified), "interface_only": listing(interface),
                     "counts": {"added": len(added), "removed": len(removed), "modified": len(modified), "interface_only": len(interface)}},
        "direct_elements": len(added) + len(removed) + len(modified), "indirect_elements": len(interface),
        "volumes_m3": [{"ifc_class": k, "baseline": round(v["baseline"], 3), "revised": round(v["revised"], 3), "change": round(v["revised"] - v["baseline"], 3)} for k, v in sorted(volumes.items())],
        "quantity_note": "Solid volume from IFC geometry only. Reinforcement, formwork area and construction quantities are unavailable.",
        "affected_activities": counts.get("unique_affected_activities"), "affected_phases": [p.get("name") or p.get("id") for p in data.get("phases", []) if p.get("status") != "NO_IDENTIFIED_IMPACT"],
        "attribution": {"direct_records": counts.get("direct"), "downstream_records": counts.get("potential"), "reassessment_records": counts.get("engineering_reassessment")},
        "identical_bytes": data.get("identical_bytes"),
    }


def context(mem, project_id, a=None, b=None):
    ensure(mem)
    project = mem.project(project_id)
    revisions = mem.revisions(project_id)
    short = [{k: r.get(k) for k in ("revision_id", "filename", "ifc_sha256", "submitted_utc", "riba_stage", "author", "parent_revision_id")} for r in revisions]
    lifecycle = mem.get_lifecycle(project_id)
    base = {"project": {"project_id": project_id, "name": project["name"]}, "revisions": short, "pointers": mem.pointers(project_id), "lifecycle": lifecycle, "pair": None, "comparison": None,
            "consequences": None, "riba_stages_affected": [], "programme": mem.get_programme(project_id), "change_requests": [], "pm_decisions": [], "raci": mem.raci_matrix(project_id),
            "responsibles": [], "unavailable_inputs": core.UNAVAILABLE, "variables": list(VARIABLES), "evidence_classes": core.EVIDENCE_CLASSES,
            "neural_interface": {"state": "unavailable", "reason": "No revision-impact model exists. The live MLP predicts a whole-project duration descriptor and is not used for element or alternative values.",
                                 "future_input": "revision pair IFC digests and generated-graph digests", "future_output": "experimental estimate with model identity, domain check and unit, shown apart from calculated results"}}
    if len(revisions) < 2 and not (a and b):
        return base
    a = a or revisions[0]["revision_id"]
    b = b or revisions[-1]["revision_id"]
    original, revised = _pair(mem, project_id, a, b)
    base["pair"] = [original["revision_id"], revised["revision_id"]]
    comparison_id = mem.find_comparison(project_id, original["revision_id"], revised["revision_id"])
    if comparison_id:
        stored = mem.get_comparison(project_id, comparison_id)
        base["comparison"] = {k: stored[k] for k in ("comparison_id", "created_utc", "engine_fingerprint", "payload_sha256")}
        base["consequences"] = _consequences(stored["payload"])
        stages = {}
        for t in mem.tasks(project_id):
            if t.get("comparison_id") == comparison_id:
                stages[str(t["riba_stage"])] = stages.get(str(t["riba_stage"]), 0) + 1
        base["riba_stages_affected"] = [{"stage": k, "name": pm.RIBA[int(k)] if isinstance(pm.RIBA, (list, tuple)) else pm.RIBA.get(k, ""), "review_tasks": v} for k, v in sorted(stages.items())]
    base["change_requests"] = [{k: r[k] for k in ("request_id", "revision_id", "revised_revision_id", "status", "description", "assignee", "assignee_role")}
                               for r in cr.list_all(mem, project_id) if {r["revision_id"], r["revised_revision_id"]} & {original["revision_id"], revised["revision_id"]}]
    base["pm_decisions"] = [{k: d[k] for k in ("ts", "actor", "scope", "decision", "rationale", "revision_id")} for d in mem.decisions(project_id) if d["revision_id"] in (original["revision_id"], revised["revision_id"])]
    people = [{"who": r["assignee"], "role": r["assignee_role"], "source": r["request_id"]} for r in base["change_requests"] if r["assignee"]]
    base["responsibles"] = people
    return base
