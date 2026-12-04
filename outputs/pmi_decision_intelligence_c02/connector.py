"""Minimal external connector adapter (Rhino and other tools) for the live-inference candidate ONLY.

Reuses the application backend: every submitted revision is analysed by impact_server.compute() (the same comparison, autonomous
generation and impact assessment the browser upload runs) and stored in the normal per-workspace assessment store. The browser makes the
latest revision the active project revision by loading the stored IFC bytes through its normal upload form (see ui/js/connector.js).
Loopback only. No scheduling or estimation route exists; every response carries the qualification block (D13 active)."""
from __future__ import annotations

import json
import re
import subprocess
import threading
import time
from hashlib import sha256
import os
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit

import memory_api
import project_memory as pm

BASE = "/api/v1/connector"
MAX_PROJECTS, MAX_REVISIONS, MAX_OPERATIONS = 20, 25, 100
KEY = re.compile(r"[a-f0-9]{32}\Z")
STATE = Path(os.environ["PMI_DI2_STATE_DIR"]) if os.environ.get("PMI_DI2_STATE_DIR") else Path(__file__).resolve().parent / "connector_state"
QUALIFICATION = {"scope": "hypothetical_fixture_only", "real_project_eligible": False, "d13_active": True, "engineering_approvals_pending": 88,
                 "timed_scheduling": "unavailable", "estimation": "unavailable", "approval_state": "none; analysis is untimed and requires engineering review"}


class ConnectorError(Exception):
    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code = status, code


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.projects, self.operations = {}, {}

    def project(self, key):
        if not KEY.fullmatch(key or ""):
            raise ConnectorError(400, "invalid_project_key", "The project key must be 32 lowercase hexadecimal characters.")
        with self.lock:
            p = self.projects.get(key)
            if p is None:
                p = self._rehydrate(key)
        if p is None:
            raise ConnectorError(404, "unknown_project", "No such connector project (not in this server run and not in persistent project memory).")
        return p

    def _rehydrate(self, key):
        """Rebuild a connector project from persistent project memory (after a server restart). Revisions come back registered; analysed ones are marked so."""
        mem = memory_api.memory()
        try:
            proj = mem.project(key)
        except pm.MemoryError_:
            return None
        revs = mem.revisions(key)
        if not revs:
            return None
        base = revs[0]
        p = {"key": key, "name": proj["name"], "external_id": json.loads(proj["metadata_json"]).get("external_id"), "workspace_id": token_hex(16), "created_utc": proj["created_utc"],
             "baseline": {"file_name": base["filename"], "sha256": base["ifc_sha256"], "bytes": base["size_bytes"], "path": str(mem._ifc_path(base["ifc_sha256"])),
                          "registered_utc": base["submitted_utc"], "memory_revision_id": base["revision_id"]},
             "revisions": [], "active": None}
        for r in revs[1:]:
            number = r["seq"] - 1
            analysed = mem.find_comparison(key, base["revision_id"], r["revision_id"]) is not None
            p["revisions"].append({"revision_id": f"REV-{number:04d}", "number": number, "label": r["label"] or "", "file_name": r["filename"], "sha256": r["ifc_sha256"], "bytes": r["size_bytes"],
                                   "path": str(mem._ifc_path(r["ifc_sha256"])), "status": "analysed" if analysed else "registered", "submitted_utc": r["submitted_utc"],
                                   "operation_id": None, "memory_revision_id": r["revision_id"]})
        active = proj["active_revision_id"]
        for r in p["revisions"]:
            if r["memory_revision_id"] == active:
                p["active"] = r["revision_id"]
                r["status"] = "active"
        self.projects[key] = p
        return p


STORE = Store()


def _clean_name(raw):
    name = unquote(raw or "")
    if not name.lower().endswith(".ifc") or len(name) > 200 or any(c in name for c in "/\\:") or any(ord(c) < 32 for c in name):
        raise ConnectorError(400, "invalid_file_name", "X-File-Name must be a plain filename ending in .ifc (URL-encoded, no path separators).")
    return name


def _read_ifc(handler, max_file):
    try:
        size = int(handler.headers.get("Content-Length", ""))
    except ValueError:
        size = 0
    if handler.headers.get("Content-Type") != "application/octet-stream":
        raise ConnectorError(400, "invalid_content_type", "Content-Type must be application/octet-stream with the raw IFC bytes as the body.")
    if not 1 <= size <= max_file:
        raise ConnectorError(413, "invalid_size", "The IFC body must be 1 byte to 12 MiB.")
    name = _clean_name(handler.headers.get("X-File-Name", ""))
    data = handler.rfile.read(size)
    if len(data) != size:
        raise ConnectorError(400, "incomplete_upload", "Incomplete upload.")
    if b"ISO-10303-21" not in data[:512]:
        raise ConnectorError(422, "not_ifc_step", "The body is not an IFC STEP file (missing ISO-10303-21 header).")
    return name, data


def _json_body(handler):
    try:
        size = int(handler.headers.get("Content-Length", "0"))
        if handler.headers.get("Content-Type") != "application/json" or not 2 <= size <= 4096:
            raise ValueError
        body = json.loads(handler.rfile.read(size))
        if not isinstance(body, dict):
            raise ValueError
        return body
    except ValueError:
        raise ConnectorError(400, "invalid_json", "Send a JSON object with Content-Type: application/json (at most 4 KiB).") from None


def _urls(handler, key):
    port = handler.server.server_port
    base = f"http://127.0.0.1:{port}"
    return {"base_url": base, "project": f"{base}{BASE}/projects/{key}", "browser_workspace": f"{base}/?connector={key}"}


def _public(p, handler):
    revs = [{k: r[k] for k in ("revision_id", "number", "label", "file_name", "sha256", "bytes", "status", "operation_id", "submitted_utc")} for r in p["revisions"]]
    return {"project_key": p["key"], "name": p["name"], "external_id": p["external_id"], "workspace_id": p["workspace_id"], "created_utc": p["created_utc"],
            "baseline": None if p["baseline"] is None else {k: p["baseline"][k] for k in ("file_name", "sha256", "bytes", "registered_utc")},
            "revisions": revs, "active_revision_id": p["active"], "links": _urls(handler, p["key"]), "qualification": QUALIFICATION}


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _run(op, project, rev, server_mod, assessments):
    """Background worker: the same compute() the browser upload uses, under the same analysis lock and workspace store."""
    service = server_mod.service
    rev["status"], op["status"], op["started_utc"] = "running", "running", _utc()
    deadline = time.monotonic() + 150
    while not service.ANALYSIS.acquire(blocking=False):
        if time.monotonic() > deadline:
            op.update(status="failed", error={"code": "service_busy", "http_status": 429, "message": "Another analysis kept the service busy for 150 s."}, finished_utc=_utc())
            rev["status"] = "failed"
            return
        time.sleep(0.25)
    try:
        with TemporaryDirectory(prefix="pmi-connector-") as folder:
            paths = []
            for side, src in (("a", project["baseline"]["path"]), ("b", rev["path"])):
                target = Path(folder) / f"input_{side}.ifc"
                target.write_bytes(Path(src).read_bytes())
                paths.append(target)
            names = [project["baseline"]["file_name"], rev["file_name"]]
            digests = [project["baseline"]["sha256"], rev["sha256"]]
            token = assessments.begin(project["workspace_id"], rev["number"])
            response, export = server_mod.compute(paths, names, digests, project["workspace_id"], token)
        assessments.put(project["workspace_id"], token, export)
        ctx, data = response["context"], response["data"]
        counts = data.get("counts", {})
        mem = memory_api.memory()
        stored = mem.store_comparison(project["key"], project["baseline"]["memory_revision_id"], rev["memory_revision_id"], response)
        mem.set_active(project["key"], rev["memory_revision_id"])
        with STORE.lock:
            project["active"] = rev["revision_id"]
        rev["status"] = "active"
        for other in project["revisions"]:
            if other is not rev and other["status"] in ("active", "analysed"):
                other["status"] = "superseded"
        op.update(status="succeeded", finished_utc=_utc(), result={
            "project_key": project["key"], "revision_id": rev["revision_id"], "memory_revision_id": rev["memory_revision_id"], "memory_comparison_id": stored["comparison_id"], "workspace_id": ctx["workspace_id"], "assessment_id": ctx["assessment_id"],
            "project_id": ctx["project_id"], "baseline_revision": ctx["baseline_revision"], "revised_revision": ctx["revised_revision"],
            "baseline_sha256": ctx["baseline_sha256"], "revised_sha256": ctx["revised_sha256"],
            "baseline_graph_sha256": ctx["baseline_graph_sha256"], "revised_graph_sha256": ctx["revised_graph_sha256"],
            "autonomous_generation_version": ctx["autonomous_generation_version"], "impact_rule_version": ctx["impact_rule_version"],
            "generation": {side: {"phases": len(response["data"]["generations"][side]["generation"].get("phases", [])),
                                  "activities": len(response["data"]["generations"][side]["generation"].get("activities", []))} for side in ("baseline", "revised")},
            "counts": counts, "qualification_status": ctx["qualification_status"], "qualification": QUALIFICATION,
            "resources": {r: f"/api/v1/impact/{ctx['assessment_id']}/{r}?a={ctx['baseline_sha256']}&b={ctx['revised_sha256']}&project={ctx['project_id']}"
                          for r in ("phases", "activities", "dependencies", "interfaces", "readiness", "export")},
            "resources_require_header": {"X-PMI-Workspace": ctx["workspace_id"]}})
    except server_mod.APIError as exc:
        _fail(op, rev, exc.status, "analysis_rejected" if exc.status in (409, 422) else "analysis_error", str(exc))
    except subprocess.TimeoutExpired:
        _fail(op, rev, 408, "analysis_timeout", "A comparison or generation worker exceeded its time limit.")
    except OSError:
        _fail(op, rev, 503, "workspace_unavailable", "The local workspace or registered source is unavailable.")
    except ValueError as exc:
        _fail(op, rev, 422, "analysis_rejected", f"The construction impact could not be assessed. {exc}")
    finally:
        service.ANALYSIS.release()


def _fail(op, rev, status, code, message):
    rev["status"] = "failed"
    op.update(status="failed", finished_utc=_utc(), error={"code": code, "http_status": status, "message": message})


def handle(handler, method, server_mod):
    """Route /api/v1/connector/*; returns after sending the response. server_mod is impact_server (avoids a circular import)."""
    parts = [p for p in urlsplit(handler.path).path.removeprefix(BASE).split("/") if p]
    try:
        if method == "GET" and parts == ["info"]:
            return handler.send_json(200, {"service": "pmi-connector-adapter/1", **_urls(handler, "<project_key>"), "limits": {"max_ifc_bytes": server_mod.MAX_FILE, "max_projects": MAX_PROJECTS,
                                           "max_revisions_per_project": MAX_REVISIONS}, "qualification": QUALIFICATION})
        if method == "POST" and parts == ["projects"]:
            body = _json_body(handler)
            name = str(body.get("name", "")).strip()
            if not 1 <= len(name) <= 120:
                raise ConnectorError(422, "invalid_name", "name is required (1 to 120 characters).")
            ext = body.get("external_id")
            if ext is not None and (not isinstance(ext, str) or len(ext) > 120):
                raise ConnectorError(422, "invalid_external_id", "external_id must be a string of at most 120 characters.")
            with STORE.lock:
                if len(STORE.projects) >= MAX_PROJECTS:
                    raise ConnectorError(429, "project_limit", f"At most {MAX_PROJECTS} connector projects per server run.")
                key = memory_api.memory().create_project(name, "", {"external_id": ext, "created_by_adapter": "connector"}, handler.headers.get("X-Author"))["project_id"]
                STORE.projects[key] = p = {"key": key, "name": name, "external_id": ext, "workspace_id": token_hex(16), "created_utc": _utc(), "baseline": None, "revisions": [], "active": None}
            return handler.send_json(201, _public(p, handler))
        if len(parts) >= 2 and parts[0] == "projects":
            p = STORE.project(parts[1])
            rest = parts[2:]
            if method == "GET" and not rest:
                return handler.send_json(200, _public(p, handler))
            if method == "POST" and rest == ["baseline"]:
                if p["revisions"]:
                    raise ConnectorError(409, "baseline_locked", "The baseline cannot change after a revision was submitted. Create a new project.")
                name, data = _read_ifc(handler, server_mod.MAX_FILE)
                mem = memory_api.memory()
                res = mem.submit_revision(p["key"], name, data, source_application=unquote(handler.headers.get("X-Source-Application", "connector"))[:60] or "connector",
                                          riba_stage=handler.headers.get("X-Riba-Stage", "5"), author=unquote(handler.headers.get("X-Author", "")) or None)
                p["baseline"] = {"file_name": name, "sha256": res["revision"]["ifc_sha256"], "bytes": len(data), "path": str(mem._ifc_path(res["revision"]["ifc_sha256"])),
                                 "registered_utc": res["revision"]["submitted_utc"], "memory_revision_id": res["revision"]["revision_id"]}
                return handler.send_json(201, _public(p, handler))
            if method == "POST" and rest == ["revisions"]:
                if p["baseline"] is None:
                    raise ConnectorError(409, "baseline_missing", "Register the baseline model before submitting a revision.")
                if len(p["revisions"]) >= MAX_REVISIONS:
                    raise ConnectorError(429, "revision_limit", f"At most {MAX_REVISIONS} revisions per project.")
                if any(r["status"] in ("queued", "running") for r in p["revisions"]):
                    raise ConnectorError(409, "revision_in_progress", "Wait for the previous revision operation to finish.")
                name, data = _read_ifc(handler, server_mod.MAX_FILE)
                digest = sha256(data).hexdigest()
                mem = memory_api.memory()
                res = mem.submit_revision(p["key"], name, data, source_application=unquote(handler.headers.get("X-Source-Application", "connector"))[:60] or "connector",
                                          riba_stage=handler.headers.get("X-Riba-Stage", "5"), label=unquote(handler.headers.get("X-Revision-Label", ""))[:80],
                                          author=unquote(handler.headers.get("X-Author", "")) or None)
                if res["duplicate"]:
                    return handler.send_json(200, {"status": "duplicate", "message": res["message"], "memory_revision_id": res["revision"]["revision_id"], "sha256": digest, "qualification": QUALIFICATION})
                number = res["revision"]["seq"] - 1
                rid = f"REV-{number:04d}"
                rev = {"revision_id": rid, "number": number, "label": res["revision"]["label"] or "", "file_name": name, "sha256": digest, "bytes": len(data),
                       "path": str(mem._ifc_path(digest)), "status": "queued", "submitted_utc": res["revision"]["submitted_utc"], "memory_revision_id": res["revision"]["revision_id"]}
                op = {"operation_id": token_hex(12), "project_key": p["key"], "revision_id": rid, "status": "queued", "submitted_utc": rev["submitted_utc"]}
                rev["operation_id"] = op["operation_id"]
                with STORE.lock:
                    p["revisions"].append(rev)
                    STORE.operations[op["operation_id"]] = op
                    while len(STORE.operations) > MAX_OPERATIONS:
                        STORE.operations.pop(next(iter(STORE.operations)))
                threading.Thread(target=_run, args=(op, p, rev, server_mod, handler.server.assessments), daemon=True).start()
                return handler.send_json(202, {"operation_id": op["operation_id"], "revision_id": rid, "status": "queued", "poll_url": f"{BASE}/operations/{op['operation_id']}",
                                               "sha256": digest, **_urls(handler, p["key"]), "qualification": QUALIFICATION})
            if method == "GET" and len(rest) == 2 and rest[0] == "models":
                which = rest[1]
                if which == "baseline" and p["baseline"]:
                    src = p["baseline"]
                else:
                    src = next((r for r in p["revisions"] if r["revision_id"] == which), None)
                if src is None:
                    raise ConnectorError(404, "unknown_model", "No such registered model.")
                return handler.send(200, Path(src["path"]).read_bytes(), "application/octet-stream")
            if method == "GET" and rest == ["active"]:
                if p["active"] is None:
                    raise ConnectorError(404, "no_active_revision", "No revision has completed analysis yet.")
                rev = next(r for r in p["revisions"] if r["revision_id"] == p["active"])
                return handler.send_json(200, {"project_key": p["key"], "name": p["name"], "active_revision_id": rev["revision_id"],
                                               "baseline": {"file_name": p["baseline"]["file_name"], "sha256": p["baseline"]["sha256"], "url": f"{BASE}/projects/{p['key']}/models/baseline"},
                                               "revised": {"file_name": rev["file_name"], "sha256": rev["sha256"], "url": f"{BASE}/projects/{p['key']}/models/{rev['revision_id']}"},
                                               "qualification": QUALIFICATION})
        if method == "GET" and len(parts) == 2 and parts[0] == "operations":
            op = STORE.operations.get(parts[1])
            if op is None:
                raise ConnectorError(404, "unknown_operation", "No such operation on this server run.")
            return handler.send_json(200, {**op, "qualification": QUALIFICATION})
        raise ConnectorError(404, "unknown_route", "Unknown connector route. Timed planning is unavailable.")
    except ConnectorError as exc:
        return handler.connector_error(exc.status, exc.code, str(exc))
    except Exception:  # noqa: BLE001 - structured 500 instead of a dropped connection
        import sys
        import traceback
        traceback.print_exc(file=sys.stderr)
        return handler.connector_error(500, "internal_error", "The connector hit an unexpected internal error.")
