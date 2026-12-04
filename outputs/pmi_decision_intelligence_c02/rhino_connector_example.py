"""Working end-to-end example for the Rhino connector (Python standard library only).

    python rhino_connector_example.py --port 8797 --baseline V1.ifc --revision V2.ifc [--revision V3.ifc]

Registers a project, registers the baseline, submits each revision, polls the operation, prints the identifiers and the browser URL.
Host must be 127.0.0.1:<port> (not "localhost"). No Origin header is sent. Loopback only, no authentication."""
import argparse, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path


def call(base, method, path, body=None, headers=None):
    request = urllib.request.Request(base + path, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=300) as reply:
            return reply.status, json.loads(reply.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8797)
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--revision", action="append", required=True)
    ap.add_argument("--name", default="Rhino connector project")
    a = ap.parse_args()
    base = f"http://127.0.0.1:{a.port}"
    # 1. project registration
    status, project = call(base, "POST", "/api/v1/connector/projects", json.dumps({"name": a.name, "external_id": "rhino-doc-001"}).encode(), {"Content-Type": "application/json"})
    assert status == 201, (status, project)
    key = project["project_key"]
    print("project", key)

    def upload(path, route, extra=None):
        data = Path(path).read_bytes()
        headers = {"Content-Type": "application/octet-stream", "X-File-Name": urllib.parse.quote(Path(path).name), **(extra or {})}
        return call(base, "POST", route, data, headers)

    # 2. baseline registration
    status, body = upload(a.baseline, f"/api/v1/connector/projects/{key}/baseline")
    assert status == 201, (status, body)
    print("baseline", body["baseline"]["sha256"])
    # 3. revised model submission(s); each becomes the active revision when its operation succeeds
    for i, path in enumerate(a.revision, 1):
        status, op = upload(path, f"/api/v1/connector/projects/{key}/revisions", {"X-Revision-Label": urllib.parse.quote(f"Rhino save {i}")})
        assert status == 202, (status, op)
        print("submitted", op["revision_id"], "operation", op["operation_id"])
        while True:
            status, state = call(base, "GET", op["poll_url"])
            if state["status"] in ("succeeded", "failed"):
                break
            time.sleep(2)
        if state["status"] == "failed":
            print("FAILED", json.dumps(state["error"]))
            sys.exit(1)
        r = state["result"]
        print("succeeded", {k: r[k] for k in ("revision_id", "workspace_id", "assessment_id", "project_id", "baseline_revision", "revised_revision", "qualification_status")})
        print("generation", r["generation"], "| counts", r["counts"])
    print("browser workspace:", project["links"]["browser_workspace"])


if __name__ == "__main__":
    main()
