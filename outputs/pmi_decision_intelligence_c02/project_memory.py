"""Persistent project memory for the jury-plus candidate (local only).

SQLite (WAL) + a write-once, content-addressed IFC store. Nothing historical is ever overwritten:
  * IFC payloads live at ifc/<sha[:2]>/<sha>.ifc and are created with mode 'xb'; an existing file is verified, never rewritten.
  * revisions, artifacts, comparisons, decisions, RACI history, review tasks and task events are protected by SQLite triggers that
    abort UPDATE and DELETE. The only mutable rows are the project's "active viewed revision" pointer and the current RACI cells
    (every RACI change is also appended to raci_history).
  * decisions form a hash chain (each entry hashes the previous one) that verify_chain() re-checks.
A comparison result is stored exactly as computed, with the fingerprint of the engine that computed it; reading never regenerates it.
There is no approval route for engineering approvals or D13: recorded decisions here are project-record entries only."""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import zlib
from hashlib import sha256
from pathlib import Path
from secrets import token_hex

HERE = Path(__file__).resolve().parent
DEFAULT_ROOT = HERE / "project_memory"
ENGINE_FILES = ("impact.py", "impact_server.py", "matching.py", "engineering.py")
KEY = re.compile(r"[a-f0-9]{32}\Z")
RIBA = ["0", "1", "2", "3", "4", "5", "6", "7"]
RACI_LETTERS = ("R", "A", "C", "I")
ROLES = ["Client", "Architect", "Structural engineer", "MEP engineer", "Quantity surveyor", "Contractor", "Project manager", "BIM coordinator", "Facilities manager"]
LEVELS = ("stage", "work_package", "activity", "review_task", "change_request")
DECISION_SCOPES = {"revision_review": ("accept_revision", "reject_revision", "request_changes"),
                   "client_scope": ("approve_scope_change", "decline_scope_change", "defer_scope_change"),
                   "review_task": ("accept_finding", "reject_finding", "defer_finding")}
TASK_STATUSES = ("proposed", "assigned", "in_review", "completed", "dismissed")
QUALIFICATION = {"scope": "hypothetical_fixture_only", "real_project_eligible": False, "d13_active": True, "engineering_approvals_pending": 88,
                 "note": "Project-record entries only. Nothing recorded here clears D13 or any engineering approval."}

SCHEMA = """
CREATE TABLE IF NOT EXISTS programme_log(seq INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects(project_id), ts TEXT NOT NULL, actor TEXT NOT NULL, actor_kind TEXT NOT NULL,
  kind TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0, revision_id TEXT, base_seq INTEGER, content_json TEXT NOT NULL, reason TEXT, changes_json TEXT);
CREATE TABLE IF NOT EXISTS lifecycle_log(seq INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL REFERENCES projects(project_id), ts TEXT NOT NULL, actor TEXT NOT NULL, actor_kind TEXT NOT NULL,
  focal_stage INTEGER, statuses_json TEXT NOT NULL, scenario TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS projects(project_id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT, created_utc TEXT NOT NULL, metadata_json TEXT NOT NULL,
  created_by TEXT NOT NULL, created_by_kind TEXT NOT NULL, active_revision_id TEXT);
CREATE TABLE IF NOT EXISTS revisions(project_id TEXT NOT NULL REFERENCES projects(project_id), revision_id TEXT NOT NULL, seq INTEGER NOT NULL, parent_revision_id TEXT,
  filename TEXT NOT NULL, ifc_sha256 TEXT NOT NULL, size_bytes INTEGER NOT NULL, submitted_utc TEXT NOT NULL, author TEXT NOT NULL, author_kind TEXT NOT NULL,
  source_application TEXT NOT NULL, riba_stage TEXT NOT NULL, label TEXT, same_bytes_as_revision_id TEXT, PRIMARY KEY(project_id, revision_id), UNIQUE(project_id, seq));
CREATE TABLE IF NOT EXISTS artifacts(artifact_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, revision_id TEXT NOT NULL, kind TEXT NOT NULL,
  created_utc TEXT NOT NULL, engine_fingerprint TEXT, payload_sha256 TEXT NOT NULL, payload BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS comparisons(comparison_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, rev_a TEXT NOT NULL, rev_b TEXT NOT NULL, created_utc TEXT NOT NULL,
  engine_fingerprint TEXT NOT NULL, payload_sha256 TEXT NOT NULL, payload BLOB NOT NULL, summary_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS decisions(decision_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, revision_id TEXT, ts TEXT NOT NULL, actor TEXT NOT NULL,
  actor_kind TEXT NOT NULL, scope TEXT NOT NULL, decision TEXT NOT NULL, rationale TEXT NOT NULL, evidence_json TEXT NOT NULL, subject TEXT, prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS raci_cells(project_id TEXT NOT NULL, level TEXT NOT NULL, item_key TEXT NOT NULL, role TEXT NOT NULL, letter TEXT NOT NULL, status TEXT NOT NULL,
  updated_utc TEXT NOT NULL, PRIMARY KEY(project_id, level, item_key, role));
CREATE TABLE IF NOT EXISTS raci_history(history_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, actor_kind TEXT NOT NULL,
  level TEXT NOT NULL, item_key TEXT NOT NULL, role TEXT NOT NULL, old_letter TEXT, new_letter TEXT, status TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS review_tasks(task_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, trigger_revision_id TEXT NOT NULL, compared_to_revision_id TEXT NOT NULL,
  comparison_id TEXT NOT NULL, rule_id TEXT NOT NULL, riba_stage TEXT NOT NULL, title TEXT NOT NULL, explanation TEXT NOT NULL, suggested_role TEXT NOT NULL,
  element_gids_json TEXT NOT NULL, phase_refs_json TEXT NOT NULL, activity_refs_json TEXT NOT NULL, created_utc TEXT NOT NULL, engine_fingerprint TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS task_events(event_id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, actor_kind TEXT NOT NULL,
  kind TEXT NOT NULL, body TEXT, from_status TEXT, to_status TEXT, assignee TEXT);
CREATE TABLE IF NOT EXISTS change_requests(request_id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(project_id), seq INTEGER NOT NULL, ts TEXT NOT NULL,
  revision_id TEXT NOT NULL, ifc_sha256 TEXT NOT NULL, target_kind TEXT NOT NULL, element_gid TEXT, element_label TEXT, storey_name TEXT, description TEXT NOT NULL, rationale TEXT NOT NULL,
  actor TEXT NOT NULL, actor_kind TEXT NOT NULL, submitted_role TEXT NOT NULL, riba_stage TEXT, client_token TEXT, UNIQUE(project_id, seq));
CREATE TABLE IF NOT EXISTS change_request_events(event_id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL, project_id TEXT NOT NULL, ts TEXT NOT NULL, actor TEXT NOT NULL, actor_kind TEXT NOT NULL,
  role TEXT NOT NULL, action TEXT NOT NULL, from_status TEXT, to_status TEXT, rationale TEXT, data_json TEXT NOT NULL, prev_hash TEXT NOT NULL, entry_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS revision_context(project_id TEXT NOT NULL, revision_id TEXT NOT NULL, change_request_id TEXT, rationale TEXT, PRIMARY KEY(project_id, revision_id));
"""
IMMUTABLE = ("change_requests", "change_request_events", "revision_context", "programme_log", "lifecycle_log", "revisions", "artifacts", "comparisons", "decisions", "raci_history", "review_tasks", "task_events")


class MemoryError_(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def pack(obj):
    raw = canon(obj).encode()
    return sha256(raw).hexdigest(), zlib.compress(raw, 6)


def unjson(text):
    return json.loads(text)


def unpack(blob):
    return json.loads(zlib.decompress(blob))


def engine_fingerprint():
    h = sha256()
    for name in ENGINE_FILES:
        p = HERE / name
        h.update(name.encode() + b"\0" + (sha256(p.read_bytes()).hexdigest().encode() if p.is_file() else b"missing"))
    return h.hexdigest()


class Memory:
    def __init__(self, root: Path = DEFAULT_ROOT):
        self.root = Path(root)
        (self.root / "ifc").mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._path = str(self.root / "pmi_memory.sqlite3")
        self._tl = threading.local(); self._conns = []
        self.db.executescript(SCHEMA)
        for t in IMMUTABLE:
            for op in ("UPDATE", "DELETE"):
                self.db.execute(f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op.lower()} BEFORE {op} ON {t} BEGIN SELECT RAISE(ABORT, 'append-only: {t} rows are immutable'); END")
        self.db.execute("CREATE TRIGGER IF NOT EXISTS projects_no_delete BEFORE DELETE ON projects BEGIN SELECT RAISE(ABORT, 'projects are never deleted'); END")
        self.engine = engine_fingerprint()

    @property
    def db(self):
        """One SQLite connection per thread (a single shared connection raised errors under concurrent GETs). Writes stay serialised by self.lock."""
        c = getattr(self._tl, "c", None)
        if c is None:
            c = sqlite3.connect(self._path, isolation_level=None, timeout=30)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL"); c.execute("PRAGMA foreign_keys=ON"); c.execute("PRAGMA busy_timeout=30000")
            self._tl.c = c
            with self.lock: self._conns.append(c)
        return c

    def close(self):
        with self.lock:
            for c in self._conns:
                try: c.close()
                except Exception: pass
            self._conns = []; self._tl = threading.local()

    # ---- content-addressed IFC store ------------------------------------------------------------------------------------------------
    def _ifc_path(self, digest):
        return self.root / "ifc" / digest[:2] / f"{digest}.ifc"

    def _store_ifc(self, data: bytes):
        digest = sha256(data).hexdigest()
        path = self._ifc_path(digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(path, "xb") as f:
                f.write(data)
        except FileExistsError:
            if sha256(path.read_bytes()).hexdigest() != digest:
                raise MemoryError_(500, "store_corrupt", "A stored IFC does not match its content address; it was not overwritten.") from None
        return digest

    def get_ifc(self, project_id, revision_id):
        r = self.revision(project_id, revision_id)
        path = self._ifc_path(r["ifc_sha256"])
        if not path.is_file():
            raise MemoryError_(500, "store_missing", "The stored IFC file is missing from the content-addressed store.")
        data = path.read_bytes()
        if sha256(data).hexdigest() != r["ifc_sha256"]:
            raise MemoryError_(500, "store_corrupt", "The stored IFC no longer matches its fingerprint.")
        return data

    # ---- projects ---------------------------------------------------------------------------------------------------------------------
    def create_project(self, name, description="", metadata=None, actor=None):
        name = (name or "").strip()
        if not 1 <= len(name) <= 120:
            raise MemoryError_(422, "invalid_name", "name is required (1 to 120 characters).")
        pid = token_hex(16)
        who, kind = self._actor(actor)
        with self.lock:
            self.db.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,?,NULL)", (pid, name, (description or "")[:500], utc(), canon(metadata or {}), who, kind))
        return self.project(pid)

    @staticmethod
    def _actor(actor):
        actor = (actor or "").strip()[:80]
        return (actor, "declared_not_authenticated") if actor else ("unknown", "unknown")

    def project(self, project_id):
        if not KEY.fullmatch(project_id or ""):
            raise MemoryError_(400, "invalid_project_id", "The project id must be 32 lowercase hexadecimal characters.")
        row = self.db.execute("SELECT * FROM projects WHERE project_id=?", (project_id,)).fetchone()
        if row is None:
            raise MemoryError_(404, "unknown_project", "No such project in project memory.")
        return dict(row)

    def list_projects(self):
        return [dict(r) | {"revision_count": self.db.execute("SELECT COUNT(*) FROM revisions WHERE project_id=?", (r["project_id"],)).fetchone()[0]}
                for r in self.db.execute("SELECT * FROM projects ORDER BY created_utc DESC")]

    # ---- revisions --------------------------------------------------------------------------------------------------------------------
    def revision(self, project_id, revision_id):
        row = self.db.execute("SELECT * FROM revisions WHERE project_id=? AND revision_id=?", (project_id, revision_id)).fetchone()
        if row is None:
            raise MemoryError_(404, "unknown_revision", "No such revision in this project.")
        return dict(row)

    def revision_context(self, project_id, revision_id):
        row = self.db.execute("SELECT change_request_id, rationale FROM revision_context WHERE project_id=? AND revision_id=?", (project_id, revision_id)).fetchone()
        return dict(row) if row else {"change_request_id": None, "rationale": None}

    def revisions(self, project_id):
        return [dict(r) for r in self.db.execute("SELECT * FROM revisions WHERE project_id=? ORDER BY seq", (project_id,))]

    def submit_revision(self, project_id, filename, data, *, parent=None, author=None, source_application="browser upload", riba_stage="5", label="", change_request_id=None, rationale=None):
        self.project(project_id)
        if not filename.lower().endswith(".ifc") or len(filename) > 200 or any(c in filename for c in "/\\:") or any(ord(c) < 32 for c in filename):
            raise MemoryError_(400, "invalid_file_name", "The file name must be a plain name ending in .ifc.")
        if not data or b"ISO-10303-21" not in data[:512]:
            raise MemoryError_(422, "not_ifc_step", "The body is not an IFC STEP file (missing ISO-10303-21 header).")
        if str(riba_stage) not in RIBA:
            raise MemoryError_(422, "invalid_riba_stage", "riba_stage must be 0 to 7.")
        digest = sha256(data).hexdigest()
        who, kind = self._actor(author)
        with self.lock:
            existing = self.revisions(project_id)
            latest = existing[-1] if existing else None
            if latest and latest["ifc_sha256"] == digest:
                return {"revision": latest, "created": False, "duplicate": True, "message": "Identical bytes to the latest revision: no new revision was created."}
            same = next((r for r in reversed(existing) if r["ifc_sha256"] == digest), None)
            if parent is None:
                parent = latest["revision_id"] if latest else None
            elif not any(r["revision_id"] == parent for r in existing):
                raise MemoryError_(422, "unknown_parent", "The parent revision does not exist in this project.")
            self._store_ifc(data)
            seq = len(existing) + 1
            rid = f"REV-{seq:04d}"
            self.db.execute("INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (project_id, rid, seq, parent, filename, digest, len(data), utc(), who, kind,
                                                                                         (source_application or "unknown")[:60], str(riba_stage), (label or "")[:80], same["revision_id"] if same else None))
            if change_request_id or (rationale or "").strip():
                self.db.execute("INSERT INTO revision_context VALUES(?,?,?,?)", (project_id, rid, change_request_id, (rationale or "").strip()[:500]))
            if self.project(project_id)["active_revision_id"] is None:
                self.db.execute("UPDATE projects SET active_revision_id=? WHERE project_id=?", (rid, project_id))
        rev = self.revision(project_id, rid)
        try:
            self.add_artifact(project_id, rid, "inventory", self._inventory(data))
        except Exception as exc:  # noqa: BLE001 - an inventory failure never blocks registration; it is recorded
            self.add_artifact(project_id, rid, "inventory", {"error": f"inventory unavailable: {type(exc).__name__}"})
        return {"revision": rev, "created": True, "duplicate": False,
                "reversion_of": same["revision_id"] if same else None}

    @staticmethod
    def _inventory(data):
        import tempfile

        import ifcopenshell
        with tempfile.TemporaryDirectory(prefix="pmi-inv-") as folder:
            p = Path(folder) / "m.ifc"
            p.write_bytes(data)
            f = ifcopenshell.open(str(p))
        counts, volume = {}, {}
        for e in f.by_type("IfcElement"):
            counts[e.is_a()] = counts.get(e.is_a(), 0) + 1
            for rel in getattr(e, "IsDefinedBy", None) or []:
                d = getattr(rel, "RelatingPropertyDefinition", None)
                if d is not None and d.is_a("IfcElementQuantity"):
                    for q in d.Quantities:
                        if q.is_a("IfcQuantityVolume") and q.Name == "NetVolume":
                            volume[e.is_a()] = round(volume.get(e.is_a(), 0) + float(q.VolumeValue), 6)
        storeys = sorted(({"name": s.Name, "elevation": float(s.Elevation) if s.Elevation is not None else None} for s in f.by_type("IfcBuildingStorey")), key=lambda s: (s["elevation"] is None, s["elevation"]))
        project = f.by_type("IfcProject")
        return {"schema": f.schema, "project_name": project[0].Name if project else None, "element_counts": dict(sorted(counts.items())), "element_total": sum(counts.values()),
                "net_volume_m3_by_class": dict(sorted(volume.items())), "storeys": storeys,
                "note": "Counts and authored NetVolume quantities read directly from the IFC; no engineering interpretation."}

    # ---- artifacts --------------------------------------------------------------------------------------------------------------------
    def add_artifact(self, project_id, revision_id, kind, payload, engine=None):
        self.revision(project_id, revision_id)
        digest, blob = pack(payload)
        with self.lock:
            cur = self.db.execute("INSERT INTO artifacts(project_id,revision_id,kind,created_utc,engine_fingerprint,payload_sha256,payload) VALUES(?,?,?,?,?,?,?)",
                                  (project_id, revision_id, kind, utc(), engine, digest, blob))
        return cur.lastrowid

    def artifacts(self, project_id, revision_id, kind=None, with_payload=True):
        q, a = "SELECT * FROM artifacts WHERE project_id=? AND revision_id=?", [project_id, revision_id]
        if kind:
            q, a = q + " AND kind=?", a + [kind]
        out = []
        for r in self.db.execute(q + " ORDER BY artifact_id", a):
            d = {k: r[k] for k in ("artifact_id", "kind", "created_utc", "engine_fingerprint", "payload_sha256")}
            if with_payload:
                if sha256(zlib.decompress(r["payload"])).hexdigest() != r["payload_sha256"]:
                    raise MemoryError_(500, "artifact_corrupt", "A stored artifact no longer matches its fingerprint.")
                d["payload"] = unpack(r["payload"])
            out.append(d)
        return out

    # ---- pointers ---------------------------------------------------------------------------------------------------------------------
    def set_active(self, project_id, revision_id):
        self.revision(project_id, revision_id)
        with self.lock:
            self.db.execute("UPDATE projects SET active_revision_id=? WHERE project_id=?", (revision_id, project_id))
        return self.pointers(project_id)

    def review_status(self, project_id, revision_id):
        row = self.db.execute("SELECT decision FROM decisions WHERE project_id=? AND revision_id=? AND scope='revision_review' ORDER BY decision_id DESC LIMIT 1", (project_id, revision_id)).fetchone()
        return {"accept_revision": "accepted", "reject_revision": "rejected", "request_changes": "changes_requested"}.get(row["decision"], "unreviewed") if row else "unreviewed"

    def pointers(self, project_id):
        revs = self.revisions(project_id)
        accepted = next((r["revision_id"] for r in reversed(revs) if self.review_status(project_id, r["revision_id"]) == "accepted"), None)
        return {"original_baseline": revs[0]["revision_id"] if revs else None, "latest_submitted": revs[-1]["revision_id"] if revs else None,
                "active_viewed": self.project(project_id)["active_revision_id"], "latest_formally_accepted": accepted,
                "note": "Acceptance is a recorded project decision made by a person; no revision is accepted automatically."}

    def cards(self, project_id):
        ptr, out = self.pointers(project_id), []
        for r in self.revisions(project_id):
            inv = next(iter(self.artifacts(project_id, r["revision_id"], "inventory")), None)
            n_cmp = self.db.execute("SELECT COUNT(*) FROM comparisons WHERE project_id=? AND (rev_a=? OR rev_b=?)", (project_id, r["revision_id"], r["revision_id"])).fetchone()[0]
            n_pred = self.db.execute("SELECT COUNT(*) FROM artifacts WHERE project_id=? AND revision_id=? AND kind='prediction'", (project_id, r["revision_id"])).fetchone()[0]
            out.append({**r, **self.revision_context(project_id, r["revision_id"]), "review_status": self.review_status(project_id, r["revision_id"]), "inventory": inv["payload"] if inv else None, "comparison_count": n_cmp, "prediction_count": n_pred,
                        "is_original_baseline": r["revision_id"] == ptr["original_baseline"], "is_latest_submitted": r["revision_id"] == ptr["latest_submitted"],
                        "is_active_viewed": r["revision_id"] == ptr["active_viewed"], "is_latest_accepted": r["revision_id"] == ptr["latest_formally_accepted"]})
        return {"pointers": ptr, "revisions": out, "qualification": QUALIFICATION}

    # ---- comparisons (immutable; stored exactly as computed) ---------------------------------------------------------------------------
    def comparisons(self, project_id):
        return [dict(r) | {"summary": json.loads(r["summary_json"])} for r in self.db.execute(
            "SELECT comparison_id,rev_a,rev_b,created_utc,engine_fingerprint,payload_sha256,summary_json FROM comparisons WHERE project_id=? ORDER BY created_utc, rowid", (project_id,))]

    def find_comparison(self, project_id, a, b):
        row = self.db.execute("SELECT comparison_id FROM comparisons WHERE project_id=? AND rev_a=? AND rev_b=? ORDER BY rowid LIMIT 1", (project_id, a, b)).fetchone()
        return row["comparison_id"] if row else None

    def get_comparison(self, project_id, comparison_id):
        row = self.db.execute("SELECT * FROM comparisons WHERE project_id=? AND comparison_id=?", (project_id, comparison_id)).fetchone()
        if row is None:
            raise MemoryError_(404, "unknown_comparison", "No such stored comparison.")
        if sha256(zlib.decompress(row["payload"])).hexdigest() != row["payload_sha256"]:
            raise MemoryError_(500, "comparison_corrupt", "The stored comparison no longer matches its fingerprint.")
        return {k: row[k] for k in ("comparison_id", "rev_a", "rev_b", "created_utc", "engine_fingerprint", "payload_sha256")} | {"summary": json.loads(row["summary_json"]), "payload": unpack(row["payload"])}

    def compare(self, project_id, a, b, engine, *, force_new=False):
        """engine(path_a, path_b, name_a, name_b, sha_a, sha_b) -> assessment response dict. Reuses a stored comparison unless force_new."""
        ra, rb = self.revision(project_id, a), self.revision(project_id, b)
        if not force_new:
            existing = self.find_comparison(project_id, a, b)
            if existing:
                return self.get_comparison(project_id, existing) | {"reused": True}
        import tempfile
        with tempfile.TemporaryDirectory(prefix="pmi-memcmp-") as folder:
            pa, pb = Path(folder) / "input_a.ifc", Path(folder) / "input_b.ifc"
            pa.write_bytes(self.get_ifc(project_id, a))
            pb.write_bytes(self.get_ifc(project_id, b))
            response = engine(pa, pb, ra["filename"], rb["filename"], ra["ifc_sha256"], rb["ifc_sha256"])
        return self.store_comparison(project_id, a, b, response)

    def store_comparison(self, project_id, a, b, response):
        """Persist an already computed assessment response (exactly as computed) for revisions a and b."""
        ra, rb = self.revision(project_id, a), self.revision(project_id, b)
        data, ctx = response["data"], response["context"]
        if (ctx["baseline_sha256"], ctx["revised_sha256"]) != (ra["ifc_sha256"], rb["ifc_sha256"]):
            raise MemoryError_(409, "fingerprint_mismatch", "The assessment does not belong to these two stored revisions.")
        summary = {"identical_bytes": data.get("identical_bytes"), "counts": data.get("counts"), "architectural_change_count": len(data.get("architectural_changes", [])),
                   "storeys_added": [s["name"] for s in data.get("graph_changes", {}).get("storeys", {}).get("added", [])],
                   "storeys_removed": [s.get("name") for s in data.get("graph_changes", {}).get("storeys", {}).get("removed", [])],
                   "new_phases": [p["name"] for p in data.get("phases", []) if p.get("status") == "NEW_PHASE"],
                   "baseline_sha256": ctx["baseline_sha256"], "revised_sha256": ctx["revised_sha256"], "baseline_graph_sha256": ctx["baseline_graph_sha256"], "revised_graph_sha256": ctx["revised_graph_sha256"],
                   "autonomous_generation_version": ctx["autonomous_generation_version"], "impact_rule_version": ctx["impact_rule_version"], "qualification_status": ctx["qualification_status"]}
        digest, blob = pack(response)
        cid = token_hex(12)
        with self.lock:
            self.db.execute("INSERT INTO comparisons VALUES(?,?,?,?,?,?,?,?,?)", (cid, project_id, a, b, utc(), self.engine, digest, blob, canon(summary)))
            for rid, side in ((a, "baseline"), (b, "revised")):
                self.add_artifact(project_id, rid, "construction_graph_ref", {"comparison_id": cid, "side": side, "graph_sha256": ctx[f"{side}_graph_sha256"],
                                                                         "generation_version": ctx["autonomous_generation_version"], "note": "the full graph is inside the stored comparison payload"}, self.engine)
                self.add_artifact(project_id, rid, "engineering_refs", {"comparison_id": cid, "engineering_evidence_version": ctx.get("engineering_evidence_version"),
                                                                    "engineering_approvals_pending": ctx["engineering_approvals_pending"], "d13_active": ctx["d13_active"]}, self.engine)
        return self.get_comparison(project_id, cid) | {"reused": False}

    # ---- predictions (recorded only from a server-side accepted result) ----------------------------------------------------------------
    def record_prediction(self, project_id, revision_id, result):
        keep = {k: result[k] for k in ("request_id", "prediction_utc", "binding", "mode", "inputs", "input_sha256", "prediction", "unit", "model", "domain", "forward_pass_ms") if k in result}
        keep["note"] = "Whole-project duration descriptor from the historical MLP; unit unverified; not distributed across RIBA stages or activities; no calendar dates."
        return self.add_artifact(project_id, revision_id, "prediction", keep)

    # ---- decisions (append-only hash chain) ---------------------------------------------------------------------------------------------
    def record_decision(self, project_id, revision_id, scope, decision, rationale, evidence=None, actor=None, subject=None):
        self.project(project_id)
        if scope not in DECISION_SCOPES or decision not in DECISION_SCOPES[scope]:
            if scope not in DECISION_SCOPES:
                raise MemoryError_(422, "invalid_decision", f"scope must be one of {sorted(DECISION_SCOPES)}.")
            raise MemoryError_(422, "invalid_decision", f"For scope '{scope}' the decision must be one of {list(DECISION_SCOPES[scope])}; got {str(decision)[:40]!r}.")
        if scope != "review_task" and revision_id is None:
            raise MemoryError_(422, "revision_required", "A revision-level decision needs a revision_id.")
        if revision_id is not None:
            self.revision(project_id, revision_id)
        rationale = (rationale or "").strip()
        if len(rationale) < 3 or len(rationale) > 2000:
            raise MemoryError_(422, "rationale_required", "A rationale of 3 to 2000 characters is required.")
        who, kind = self._actor(actor)
        with self.lock:
            prev = self.db.execute("SELECT entry_hash FROM decisions WHERE project_id=? ORDER BY decision_id DESC LIMIT 1", (project_id,)).fetchone()
            prev_hash = prev["entry_hash"] if prev else "0" * 64
            ts = utc()
            body = {"project_id": project_id, "revision_id": revision_id, "ts": ts, "actor": who, "actor_kind": kind, "scope": scope, "decision": decision, "rationale": rationale,
                    "evidence": evidence or {}, "subject": subject, "prev_hash": prev_hash}
            entry = sha256(canon(body).encode()).hexdigest()
            self.db.execute("INSERT INTO decisions(project_id,revision_id,ts,actor,actor_kind,scope,decision,rationale,evidence_json,subject,prev_hash,entry_hash) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                            (project_id, revision_id, ts, who, kind, scope, decision, rationale, canon(evidence or {}), subject, prev_hash, entry))
        return {**body, "entry_hash": entry, "qualification": QUALIFICATION}

    def decisions(self, project_id):
        return [dict(r) | {"evidence": json.loads(r["evidence_json"])} for r in self.db.execute("SELECT * FROM decisions WHERE project_id=? ORDER BY decision_id", (project_id,))]

    def verify_chain(self, project_id):
        prev, n = "0" * 64, 0
        for r in self.db.execute("SELECT * FROM decisions WHERE project_id=? ORDER BY decision_id", (project_id,)):
            body = {"project_id": r["project_id"], "revision_id": r["revision_id"], "ts": r["ts"], "actor": r["actor"], "actor_kind": r["actor_kind"], "scope": r["scope"], "decision": r["decision"],
                    "rationale": r["rationale"], "evidence": json.loads(r["evidence_json"]), "subject": r["subject"], "prev_hash": r["prev_hash"]}
            if r["prev_hash"] != prev or sha256(canon(body).encode()).hexdigest() != r["entry_hash"]:
                return {"valid": False, "broken_at_decision_id": r["decision_id"], "entries": n}
            prev, n = r["entry_hash"], n + 1
        return {"valid": True, "entries": n}

    # ---- lifecycle status register (operator-declared; append-only log, newest row is current) ---------------------------------------------
    STAGE_STATUSES = ("not_started", "in_progress", "completed", "on_hold", "awaiting_review", "not_applicable")
    SCENARIOS = {"stage2_demo": {"label": "Stage 2 demonstration scenario (operator-declared)", "focal_stage": 2,
                                 "statuses": {"0": "completed", "1": "completed", "2": "in_progress", **{str(i): "not_started" for i in range(3, 8)}}}}

    def get_lifecycle(self, project_id):
        self.project(project_id)
        row = self.db.execute("SELECT * FROM lifecycle_log WHERE project_id=? ORDER BY seq DESC LIMIT 1", (project_id,)).fetchone()
        base = {"statuses": {str(i): "not_started" for i in range(8)}, "focal_stage": None, "scenario": None, "declared": False}
        if row:
            base = {"statuses": json.loads(row["statuses_json"]), "focal_stage": row["focal_stage"], "scenario": row["scenario"], "declared": True, "updated_utc": row["ts"], "actor": row["actor"], "actor_kind": row["actor_kind"], "note": row["note"]}
        base["history_entries"] = self.db.execute("SELECT COUNT(*) FROM lifecycle_log WHERE project_id=?", (project_id,)).fetchone()[0]
        base["notice"] = "Operator-declared project stage context. It is not verified project progress and is never inferred from IFC geometry."
        return base

    def set_lifecycle(self, project_id, statuses=None, focal_stage="keep", scenario=None, note=None, actor=None):
        cur = self.get_lifecycle(project_id)
        if scenario:
            if scenario not in self.SCENARIOS:
                raise MemoryError_(422, "invalid_scenario", f"scenario must be one of {sorted(self.SCENARIOS)}.")
            sc = self.SCENARIOS[scenario]; new, focal, label = dict(sc["statuses"]), sc["focal_stage"], scenario
        else:
            new, focal, label = dict(cur["statuses"]), cur["focal_stage"], cur["scenario"]
            for k, v in (statuses or {}).items():
                if str(k) not in {str(i) for i in range(8)} or v not in self.STAGE_STATUSES:
                    raise MemoryError_(422, "invalid_status", f"stage must be 0-7 and status one of {list(self.STAGE_STATUSES)}.")
                new[str(k)] = v
            if statuses: label = "custom"
            if focal_stage != "keep":
                if focal_stage is not None and focal_stage not in range(8):
                    raise MemoryError_(422, "invalid_stage", "focal_stage must be 0-7 or null.")
                focal = focal_stage
        who, kind = self._actor(actor)
        with self.lock:
            self.db.execute("INSERT INTO lifecycle_log(project_id,ts,actor,actor_kind,focal_stage,statuses_json,scenario,note) VALUES(?,?,?,?,?,?,?,?)", (project_id, utc(), who, kind, focal, canon(new), label, (note or "")[:300]))
        return self.get_lifecycle(project_id)

    def lifecycle_history(self, project_id):
        self.project(project_id)
        return [dict(r) for r in self.db.execute("SELECT seq,ts,actor,actor_kind,focal_stage,statuses_json,scenario,note FROM lifecycle_log WHERE project_id=? ORDER BY seq", (project_id,))]

    # ---- project programme (operator-declared planning targets; append-only log) ----------------------------------------------------------
    PROGRAMME_FIELDS = ("planned_start", "planned_finish", "actual_start", "actual_finish", "deadline_type", "open_ended", "responsible_role", "depends_on", "milestones", "notes", "provenance", "accountable_role", "completion_rationale")
    PROGRAMME_NOTICE = ("Operator-declared planning targets. They are not a computed or approved construction schedule, not derived from IFC geometry, and not the learned duration inference. "
                        "Unknown dates remain null; nothing is generated automatically.")
    DEMO_PROGRAMME = {  # explicitly labelled rehearsal data: illustrative dates, never project data
        "0": ("2027-01-11", "2027-02-05", "fixed"), "1": ("2027-02-08", "2027-03-19", "fixed"), "2": ("2027-03-22", "2027-06-18", "flexible"), "3": ("2027-06-07", "2027-09-24", "flexible"),
        "4": ("2027-08-02", "2027-12-17", "flexible"), "5": ("2028-02-07", "2029-01-26", "flexible"), "6": ("2029-01-29", "2029-03-30", "flexible"), "7": ("2029-04-02", None, None)}

    @staticmethod
    def _date(v, field):
        if v in (None, ""):
            return None
        try:
            import datetime as _dt
            if not isinstance(v, str) or len(v) != 10:
                raise ValueError
            _dt.date.fromisoformat(v)
        except ValueError:
            raise MemoryError_(422, "invalid_date", f"{field} must be an ISO date YYYY-MM-DD or null (got {str(v)[:20]!r}).")
        return v

    def normalise_programme(self, stages):
        if not isinstance(stages, dict):
            raise MemoryError_(422, "invalid_programme", "stages must be an object keyed by RIBA stage 0-7.")
        out, warnings = {}, []
        for i in range(8):
            raw = stages.get(str(i)) or {}
            if not isinstance(raw, dict):
                raise MemoryError_(422, "invalid_programme", f"stage {i} must be an object.")
            unknown = set(raw) - set(self.PROGRAMME_FIELDS)
            if unknown:
                raise MemoryError_(422, "invalid_programme", f"stage {i}: unknown field(s) {sorted(unknown)}.")
            st = {f: raw.get(f) for f in self.PROGRAMME_FIELDS}
            for f in ("planned_start", "planned_finish", "actual_start", "actual_finish"):
                st[f] = self._date(st[f], f"stage {i} {f}")
            if st["planned_start"] and st["planned_finish"] and st["planned_finish"] < st["planned_start"]:
                raise MemoryError_(422, "invalid_range", f"stage {i}: planned finish {st['planned_finish']} is before planned start {st['planned_start']}.")
            if st["actual_start"] and st["actual_finish"] and st["actual_finish"] < st["actual_start"]:
                raise MemoryError_(422, "invalid_range", f"stage {i}: actual finish is before actual start.")
            st["open_ended"] = bool(st["open_ended"])
            if st["open_ended"] and st["planned_finish"]:
                raise MemoryError_(422, "invalid_open_ended", f"stage {i}: an open-ended stage has no planned finish; clear the finish date or untick open-ended.")
            if st["deadline_type"] not in (None, "", "fixed", "flexible"):
                raise MemoryError_(422, "invalid_deadline_type", f"stage {i}: deadline_type must be fixed, flexible or null.")
            st["deadline_type"] = st["deadline_type"] or None
            if st["responsible_role"] not in (None, "") and st["responsible_role"] not in ROLES:
                raise MemoryError_(422, "invalid_role", f"stage {i}: responsible_role must be one of the RACI roles.")
            st["responsible_role"] = st["responsible_role"] or None
            if st["accountable_role"] not in (None, "") and st["accountable_role"] not in ROLES:
                raise MemoryError_(422, "invalid_role", f"stage {i}: accountable_role must be one of the RACI roles.")
            st["accountable_role"] = st["accountable_role"] or None
            st["completion_rationale"] = str(st["completion_rationale"] or "")[:500]
            deps = st["depends_on"] or []
            if not isinstance(deps, list) or any(str(d) not in {str(k) for k in range(8)} or str(d) == str(i) for d in deps):
                raise MemoryError_(422, "invalid_dependency", f"stage {i}: depends_on must list other stages 0-7.")
            st["depends_on"] = sorted({str(d) for d in deps})
            ms = st["milestones"] or []
            if not isinstance(ms, list) or len(ms) > 20:
                raise MemoryError_(422, "invalid_milestones", f"stage {i}: at most 20 milestones.")
            st["milestones"] = [{"name": str(m.get("name", ""))[:120], "date": self._date(m.get("date"), f"stage {i} milestone date")} for m in ms if isinstance(m, dict) and str(m.get("name", "")).strip()]
            st["notes"] = str(st["notes"] or "")[:500]; st["provenance"] = str(st["provenance"] or "")[:200]
            out[str(i)] = st
        # declared-dependency cycle check (informational dependencies must still be acyclic) and date-consistency warnings
        state = {}
        def visit(n, path):
            if state.get(n) == 2: return
            if state.get(n) == 1: raise MemoryError_(422, "dependency_cycle", f"declared stage dependencies form a cycle: {' -> '.join(path + [n])}.")
            state[n] = 1
            for d in out[n]["depends_on"]: visit(d, path + [n])
            state[n] = 2
        for k in out: visit(k, [])
        for k, st in out.items():
            for d in st["depends_on"]:
                if out[d]["planned_finish"] and st["planned_start"] and st["planned_start"] < out[d]["planned_finish"]:
                    warnings.append(f"Stage {k} starts before its declared predecessor Stage {d} finishes (overlap is allowed).")
        return out, warnings

    def _programme_rows(self, project_id):
        return [dict(r) for r in self.db.execute("SELECT * FROM programme_log WHERE project_id=? ORDER BY seq", (project_id,))]

    @staticmethod
    def _prog_view(r):
        return {"seq": r["seq"], "ts": r["ts"], "actor": r["actor"], "actor_kind": r["actor_kind"], "kind": r["kind"], "is_demo": bool(r["is_demo"]), "revision_id": r["revision_id"], "base_seq": r["base_seq"],
                "stages": json.loads(r["content_json"]), "reason": r["reason"], "changes": json.loads(r["changes_json"] or "[]")}

    def get_programme(self, project_id):
        self.project(project_id)
        rows = [self._prog_view(r) for r in self._programme_rows(project_id)]
        bases = [r for r in rows if r["kind"] == "baseline"]
        props = [r for r in rows if r["kind"] == "proposal"]; adopts = [r for r in rows if r["kind"] == "adoption"]
        adopted_ids = {a["base_seq"] for a in adopts}
        for pr in props:
            pr["adopted"] = pr["seq"] in adopted_ids
        return {"original_baseline": bases[0] if bases else None, "current_baseline": bases[-1] if bases else None, "baseline_versions": len(bases), "proposals": props, "adoptions": adopts,
                "notice": self.PROGRAMME_NOTICE, "demo_programme_available": True, "declared": bool(bases)}

    def set_programme(self, project_id, stages, actor=None, note=None, demo=False):
        self.project(project_id)
        norm, warnings = self.normalise_programme(stages)
        who, kind = self._actor(actor)
        with self.lock:
            self.db.execute("INSERT INTO programme_log(project_id,ts,actor,actor_kind,kind,is_demo,content_json,reason) VALUES(?,?,?,?,?,?,?,?)", (project_id, utc(), who, kind, "baseline", 1 if demo else 0, canon(norm), (note or "")[:300]))
        return {**self.get_programme(project_id), "warnings": warnings}

    def programme_history(self, project_id):
        self.project(project_id)
        return [self._prog_view(r) for r in self._programme_rows(project_id)]

    def save_stage(self, project_id, stage, fields=None, status=None, note=None, actor=None):
        """The project manager's record for ONE stage. Other stages are copied unchanged; a status is recorded only when explicitly given."""
        if str(stage) not in RIBA:
            raise MemoryError_(422, "invalid_stage", "stage must be 0 to 7.")
        fields = fields or {}
        if not isinstance(fields, dict) or set(fields) - set(self.PROGRAMME_FIELDS):
            raise MemoryError_(422, "invalid_programme", f"fields may only contain {list(self.PROGRAMME_FIELDS)}.")
        if status is not None and status not in self.STAGE_STATUSES:
            raise MemoryError_(422, "invalid_status", f"status must be one of {list(self.STAGE_STATUSES)}.")
        with self.lock:
            current = self.get_programme(project_id)["current_baseline"]
            if status == "completed":
                evidence = fields.get("completion_rationale") or (current or {}).get("stages", {}).get(str(stage), {}).get("completion_rationale")
                if len(str(evidence or "").strip()) < 3:
                    raise MemoryError_(422, "completion_rationale_required", "Declaring a stage completed needs a completion rationale or supporting evidence.")
            if fields:
                stages = {k: dict(current["stages"][k]) for k in RIBA} if current else {k: {} for k in RIBA}
                before = dict(stages[str(stage)])
                stages[str(stage)].update(fields)
                if current is None or self.normalise_programme(stages)[0][str(stage)] != self.normalise_programme({str(stage): before})[0][str(stage)]:
                    self.set_programme(project_id, stages, actor, note or f"Stage {stage} record updated", demo=bool(current and current["is_demo"]))
            if status is not None:
                cur = self.get_lifecycle(project_id)
                if not cur["declared"] or cur["statuses"][str(stage)] != status:
                    self.set_lifecycle(project_id, {str(stage): status}, "keep", None, note, actor)
        return self.get_programme(project_id)

    def load_demo_programme(self, project_id, actor=None):
        stages = {}
        for k, (a, b, d) in self.DEMO_PROGRAMME.items():
            stages[k] = {"planned_start": a, "planned_finish": b, "deadline_type": d, "open_ended": b is None, "provenance": "DEMONSTRATION programme for jury rehearsal: illustrative dates, not project data",
                         "notes": "Demonstration only." + (" Open-ended use stage." if b is None else "")}
        stages["5"]["notes"] = "Demonstration planning target for construction. Not a computed or approved construction schedule."
        return self.set_programme(project_id, stages, actor, "Demonstration programme (explicitly labelled, not project data)", demo=True)

    def propose_programme(self, project_id, revision_id, stages, reason, actor=None):
        self.project(project_id); self.revision(project_id, revision_id)
        if not (reason or "").strip():
            raise MemoryError_(422, "reason_required", "A reason is required for a proposed date change.")
        rows = [self._prog_view(r) for r in self._programme_rows(project_id)]
        bases = [r for r in rows if r["kind"] == "baseline"]
        if not bases:
            raise MemoryError_(409, "no_baseline", "Declare the original programme before proposing revised dates.")
        base = bases[-1]
        norm, warnings = self.normalise_programme(stages)
        changes = []
        for k in map(str, range(8)):
            for f in ("planned_start", "planned_finish", "deadline_type", "open_ended", "milestones"):
                if norm[k][f] != base["stages"][k].get(f):
                    changes.append({"stage": int(k), "field": f, "from": base["stages"][k].get(f), "to": norm[k][f]})
        if not changes:
            raise MemoryError_(422, "no_change", "The proposal does not differ from the current baseline; nothing was recorded.")
        who, kind = self._actor(actor)
        with self.lock:
            cur = self.db.execute("INSERT INTO programme_log(project_id,ts,actor,actor_kind,kind,is_demo,revision_id,base_seq,content_json,reason,changes_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                                  (project_id, utc(), who, kind, "proposal", base["is_demo"], revision_id, base["seq"], canon(norm), reason.strip()[:500], canon(changes)))
        return {**self.get_programme(project_id), "created_seq": cur.lastrowid, "warnings": warnings}

    def adopt_proposal(self, project_id, proposal_seq, reason, actor=None):
        self.project(project_id)
        row = self.db.execute("SELECT * FROM programme_log WHERE project_id=? AND seq=? AND kind='proposal'", (project_id, proposal_seq)).fetchone()
        if not row:
            raise MemoryError_(404, "unknown_proposal", "No such programme proposal.")
        if not (reason or "").strip():
            raise MemoryError_(422, "reason_required", "Adopting a proposal requires an explicit reason.")
        who, kind = self._actor(actor)
        with self.lock:
            self.db.execute("INSERT INTO programme_log(project_id,ts,actor,actor_kind,kind,is_demo,revision_id,base_seq,content_json,reason) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (project_id, utc(), who, kind, "adoption", row["is_demo"], row["revision_id"], proposal_seq, row["content_json"], reason.strip()[:500]))
        return self.get_programme(project_id)

    # ---- RACI ------------------------------------------------------------------------------------------------------------------------
    def set_raci(self, project_id, level, item_key, role, letter, actor=None):
        self.project(project_id)
        if level not in LEVELS or role not in ROLES or letter not in RACI_LETTERS + ("",):
            raise MemoryError_(422, "invalid_raci", f"level must be one of {LEVELS}, role one of the configured roles, letter R, A, C, I or empty to clear.")
        if not 1 <= len(item_key or "") <= 200:
            raise MemoryError_(422, "invalid_item", "item_key is required.")
        if level == "stage" and item_key not in RIBA:
            raise MemoryError_(422, "invalid_item", "A stage item_key must be 0 to 7.")
        if level == "review_task" and self.task(item_key)["project_id"] != project_id:
            raise MemoryError_(404, "unknown_task", "No such review task in this project.")
        who, kind = self._actor(actor)
        with self.lock:
            old = self.db.execute("SELECT letter FROM raci_cells WHERE project_id=? AND level=? AND item_key=? AND role=?", (project_id, level, item_key, role)).fetchone()
            if letter == "":
                self.db.execute("DELETE FROM raci_cells WHERE project_id=? AND level=? AND item_key=? AND role=?", (project_id, level, item_key, role))
            else:
                self.db.execute("INSERT INTO raci_cells VALUES(?,?,?,?,?,?,?) ON CONFLICT(project_id,level,item_key,role) DO UPDATE SET letter=excluded.letter, updated_utc=excluded.updated_utc",
                                (project_id, level, item_key, role, letter, "draft", utc()))
            self.db.execute("INSERT INTO raci_history(project_id,ts,actor,actor_kind,level,item_key,role,old_letter,new_letter,status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (project_id, utc(), who, kind, level, item_key, role, old["letter"] if old else None, letter or None, "draft"))
        return self.raci_item(project_id, level, item_key)

    def raci_item(self, project_id, level, item_key):
        cells = {r["role"]: r["letter"] for r in self.db.execute("SELECT role,letter FROM raci_cells WHERE project_id=? AND level=? AND item_key=?", (project_id, level, item_key))}
        return {"level": level, "item_key": item_key, "cells": cells, **self.validate_raci(cells)}

    @staticmethod
    def validate_raci(cells):
        """A formally assignable item needs at least one Responsible role and exactly one Accountable role."""
        r, a = [k for k, v in cells.items() if v == "R"], [k for k, v in cells.items() if v == "A"]
        problems = []
        if not r:
            problems.append("no Responsible role")
        if len(a) == 0:
            problems.append("no Accountable role")
        if len(a) > 1:
            problems.append(f"{len(a)} Accountable roles (exactly one is required)")
        return {"status": "complete" if not problems else "incomplete_draft", "problems": problems}

    def raci_matrix(self, project_id):
        items = {}
        for r in self.db.execute("SELECT * FROM raci_cells WHERE project_id=? ORDER BY level,item_key", (project_id,)):
            items.setdefault((r["level"], r["item_key"]), {})[r["role"]] = r["letter"]
        return [{"level": lv, "item_key": k, "cells": c, **self.validate_raci(c)} for (lv, k), c in items.items()]

    def raci_history(self, project_id):
        return [dict(r) for r in self.db.execute("SELECT * FROM raci_history WHERE project_id=? ORDER BY history_id", (project_id,))]

    # ---- review tasks (rule-based; deterministic; not trained AI) ---------------------------------------------------------------------------
    def create_tasks(self, project_id, comparison_id, tasks):
        c = self.get_comparison(project_id, comparison_id)
        made = []
        with self.lock:
            for t in tasks:
                tid = sha256(canon([project_id, comparison_id, t["rule_id"], t["riba_stage"], t["suggested_role"], t["title"]]).encode()).hexdigest()[:20]
                if self.db.execute("SELECT 1 FROM review_tasks WHERE task_id=?", (tid,)).fetchone():
                    continue
                self.db.execute("INSERT INTO review_tasks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (tid, project_id, c["rev_b"], c["rev_a"], comparison_id, t["rule_id"], t["riba_stage"], t["title"], t["explanation"], t["suggested_role"],
                                                                                           canon(t["element_gids"]), canon(t["phase_refs"]), canon(t["activity_refs"]), utc(), c["engine_fingerprint"]))
                self.db.execute("INSERT INTO task_events(task_id,ts,actor,actor_kind,kind,body,to_status) VALUES(?,?,?,?,?,?,?)", (tid, utc(), "pmi-rule-engine", "rule_engine", "created",
                                                                                                                              "Proposed by the deterministic review-rule table; not an approval.", "proposed"))
                made.append(tid)
        return made

    def task_event(self, task_id, kind, actor=None, body=None, to_status=None, assignee=None):
        row = self.db.execute("SELECT * FROM review_tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise MemoryError_(404, "unknown_task", "No such review task.")
        if kind not in ("comment", "status", "assign"):
            raise MemoryError_(422, "invalid_event", "kind must be comment, status or assign.")
        who, actor_kind = self._actor(actor)
        cur = self.task_state(task_id)
        if kind == "status":
            if to_status not in TASK_STATUSES or to_status == "proposed":
                raise MemoryError_(422, "invalid_status", f"to_status must be one of {TASK_STATUSES[1:]}.")
        if kind == "comment" and not (body or "").strip():
            raise MemoryError_(422, "comment_required", "A comment needs text.")
        if kind == "assign":
            assignee = (assignee or "").strip()[:80]
            if not assignee:
                raise MemoryError_(422, "assignee_required", "An assignee name must be supplied explicitly; none is ever chosen automatically.")
            to_status = "assigned" if cur["status"] == "proposed" else None
        with self.lock:
            self.db.execute("INSERT INTO task_events(task_id,ts,actor,actor_kind,kind,body,from_status,to_status,assignee) VALUES(?,?,?,?,?,?,?,?,?)",
                            (task_id, utc(), who, actor_kind, kind, (body or "")[:1000], cur["status"] if to_status else None, to_status, assignee if kind == "assign" else None))
        return self.task(task_id)

    def task_state(self, task_id):
        status, assignee = "proposed", None
        for e in self.db.execute("SELECT * FROM task_events WHERE task_id=? ORDER BY event_id", (task_id,)):
            if e["to_status"]:
                status = e["to_status"]
            if e["kind"] == "assign":
                assignee = e["assignee"]
        return {"status": status, "assignee": assignee}

    def task(self, task_id):
        row = self.db.execute("SELECT * FROM review_tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is None:
            raise MemoryError_(404, "unknown_task", "No such review task.")
        events = [dict(e) for e in self.db.execute("SELECT * FROM task_events WHERE task_id=? ORDER BY event_id", (task_id,))]
        d = dict(row)
        for k in ("element_gids_json", "phase_refs_json", "activity_refs_json"):
            d[k.removesuffix("_json")] = json.loads(d.pop(k))
        return d | self.task_state(task_id) | {"events": events}

    def tasks(self, project_id):
        return [self.task(r["task_id"]) for r in self.db.execute("SELECT task_id FROM review_tasks WHERE project_id=? ORDER BY rowid", (project_id,))]


# --------------------------------------------------------------------------------------------------------------------------------------
# Deterministic review-rule table. Input: a stored comparison payload. Output: proposed review tasks. This is NOT trained AI, it assigns no
# person, sends no notification and grants no approval. Physical contact between elements is never treated as verified structural support.
RULE_TABLE = {
    "RR-01": ("A storey was added", "A storey exists in the revised model but not in the compared model.", [
        ("2", "Architect", "Reassess massing and storey strategy for the added storey (candidate upstream design review)."),
        ("3", "BIM coordinator", "Re-run spatial coordination for the added storey and its interfaces."),
        ("4", "Structural engineer", "Review structural design and loads for the added storey."),
        ("4", "Quantity surveyor", "Update quantities and cost information for the added storey."),
        ("5", "Contractor", "Review the regenerated construction sequence and added construction phases."),
        ("6", "Facilities manager", "Update handover and asset information for the added storey."),
    ]),
    "RR-02": ("Elements were added", "Elements with new GlobalIds appear in the revised model.", [
        ("4", "Structural engineer", "Review the added structural elements and their connections."),
        ("4", "Quantity surveyor", "Update quantities for the added elements."),
    ]),
    "RR-03": ("Elements were removed", "Elements present in the compared model are absent from the revised model.", [
        ("4", "Structural engineer", "Review load paths and stability after the removal."),
        ("5", "Contractor", "Review removed construction scope and temporary works."),
    ]),
    "RR-04": ("Elements were modified", "Elements with an unchanged GlobalId show changed geometry, quantity, material or storey.", [
        ("3", "BIM coordinator", "Re-check coordination of the modified elements."),
        ("4", "Structural engineer", "Review the modified elements."),
    ]),
    "RR-05": ("New construction phase generated", "The generated construction graph of the revised model contains phases the compared model does not.", [
        ("5", "Project manager", "Review the added construction phases for programme and logistics (no dates are implied)."),
        ("5", "Contractor", "Review construction method and inputs for the added phases."),
    ]),
    "RR-06": ("Existing phase affected", "Generated phases present in both models are directly affected or flagged for engineering reassessment.", [
        ("4", "Structural engineer", "Reassess affected phases; geometric contact is not verified structural support."),
        ("5", "Project manager", "Review the affected phases."),
    ]),
}


def propose_tasks(payload):
    """Deterministic rules over a stored comparison payload (context+data). Returns task dicts for Memory.create_tasks()."""
    data = payload["data"]
    if data.get("identical_bytes"):
        return []
    gc = data.get("graph_changes", {})
    changes = data.get("architectural_changes", [])
    ids = lambda status: sorted({c["element_id"] for c in changes if c.get("source_status") == status})  # noqa: E731
    phases = data.get("phases", [])
    new_ph = [p for p in phases if p.get("status") == "NEW_PHASE"]
    hit_ph = [p for p in phases if p.get("status") in ("DIRECTLY_AFFECTED", "ENGINEERING_REASSESSMENT_REQUIRED")]
    out = []

    def emit(rule, elements, phase_refs, extra=""):
        head, why, rows = RULE_TABLE[rule]
        for stage, role, text in rows:
            out.append({"rule_id": rule, "riba_stage": stage, "suggested_role": role, "title": f"{head}: {text}", "element_gids": elements,
                        "phase_refs": [{"id": p.get("revised_phase_id") or p.get("id"), "name": p.get("name"), "status": p.get("status")} for p in phase_refs],
                        "activity_refs": sorted({a for p in phase_refs for a in p.get("affected_activity_ids", [])})[:200],
                        "explanation": f"Rule {rule} (deterministic, not trained AI): {why} Proposed role: {role}. {extra}".strip()})
    if gc.get("storeys", {}).get("added"):
        emit("RR-01", sorted({c["element_id"] for c in changes}), new_ph + hit_ph, f"Added storey: {', '.join(s['name'] for s in gc['storeys']['added'])}.")
    if ids("added"):
        emit("RR-02", ids("added"), new_ph + hit_ph)
    if ids("removed"):
        emit("RR-03", ids("removed"), hit_ph)
    if ids("modified"):
        emit("RR-04", ids("modified"), hit_ph)
    if new_ph:
        emit("RR-05", sorted({e for p in new_ph for e in p.get("element_ids", [])}), new_ph)
    if hit_ph:
        emit("RR-06", sorted({e for p in hit_ph for e in p.get("element_ids", [])}), hit_ph)
    return out
