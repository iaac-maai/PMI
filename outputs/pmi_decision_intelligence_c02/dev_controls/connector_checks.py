"""Negative and isolation checks for the connector adapter. Usage: connector_checks.py <port>"""
import http.client, json, sys, time, urllib.parse
from pathlib import Path
PORT = int(sys.argv[1])
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
S4 = Path(__file__).resolve().parents[2] / "pmi_autonomous_construction_20261202"
OUT = {}


def req(method, path, body=None, headers=None, host=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=300)
    h = dict(headers or {})
    c.putrequest(method, path, skip_host=host is not None)
    if host is not None:
        c.putheader("Host", host)
    if body is not None:
        h["Content-Length"] = str(len(body))
    for k, v in h.items():
        c.putheader(k, v)
    c.endheaders(body)
    r = c.getresponse(); raw = r.read(); c.close()
    try:
        return r.status, json.loads(raw)
    except ValueError:
        return r.status, raw[:60]


def rec(name, got, expect_status, expect_code=None):
    status, body = got
    ok = status == expect_status and (expect_code is None or (isinstance(body, dict) and body.get("code") == expect_code))
    OUT[name] = {"ok": ok, "status": status, "code": body.get("code") if isinstance(body, dict) else None}
    print(("PASS " if ok else "FAIL ") + name, status, OUT[name]["code"])


J = {"Content-Type": "application/json"}
O = lambda name: {"Content-Type": "application/octet-stream", "X-File-Name": urllib.parse.quote(name)}
rec("info", req("GET", "/api/v1/connector/info"), 200)
rec("missing name", req("POST", "/api/v1/connector/projects", b'{"x":1}', J), 422, "invalid_name")
rec("not json", req("POST", "/api/v1/connector/projects", b"zz", J), 400, "invalid_json")
s, p = req("POST", "/api/v1/connector/projects", b'{"name":"checks"}', J); key = p["project_key"]
rec("bad key shape", req("GET", "/api/v1/connector/projects/XYZ"), 400, "invalid_project_key")
rec("unknown project", req("GET", "/api/v1/connector/projects/" + "0" * 32), 404, "unknown_project")
v1 = (M / "PMI_Multistorey_V1.ifc").read_bytes(); v2 = (M / "PMI_Multistorey_V2.ifc").read_bytes()
rec("revision before baseline", req("POST", f"/api/v1/connector/projects/{key}/revisions", v2, O("v2.ifc")), 409, "baseline_missing")
rec("wrong content type", req("POST", f"/api/v1/connector/projects/{key}/baseline", v1, {"Content-Type": "text/plain", "X-File-Name": "a.ifc"}), 400, "invalid_content_type")
rec("bad filename", req("POST", f"/api/v1/connector/projects/{key}/baseline", v1, O("../x.txt")), 400, "invalid_file_name")
rec("not an IFC", req("POST", f"/api/v1/connector/projects/{key}/baseline", b"hello world", O("a.ifc")), 422, "not_ifc_step")
rec("empty body", req("POST", f"/api/v1/connector/projects/{key}/baseline", b"", O("a.ifc")), 413, "invalid_size")
rec("wrong Host header", req("GET", "/api/v1/connector/info", host="localhost:%d" % PORT), 404)
rec("baseline ok", req("POST", f"/api/v1/connector/projects/{key}/baseline", v1, O("v1.ifc")), 201)
# a different IFC project must be rejected by the existing identity rule, and must not become active
s5 = (S4 / "S4_V2_computational_IFC4.ifc")
if s5.exists():
    s, op = req("POST", f"/api/v1/connector/projects/{key}/revisions", s5.read_bytes(), O("s4v2.ifc"))
    rec("revision accepted for processing", (s, op), 202)
    while True:
        _, st = req("GET", f"/api/v1/connector/operations/{op['operation_id']}")
        if st["status"] in ("succeeded", "failed"): break
        time.sleep(1.5)
    OUT["different IFC project rejected"] = {"ok": st["status"] == "failed", "detail": st.get("error")}
    print(("PASS " if st["status"] == "failed" else "FAIL ") + "different IFC project rejected ->", st.get("error"))
    rec("rejected revision is not active", req("GET", f"/api/v1/connector/projects/{key}/active"), 404, "no_active_revision")
rec("unknown operation", req("GET", "/api/v1/connector/operations/abc"), 404, "unknown_operation")
rec("unknown route", req("GET", "/api/v1/connector/nothing"), 404, "unknown_route")
rec("scheduling route absent", req("POST", "/api/v1/connector/schedule", b"{}", J), 404, "unknown_route")
Path(__file__).with_name("connector_checks.json").write_text(json.dumps(OUT, indent=1), "utf-8")
print(sum(v["ok"] for v in OUT.values()), "/", len(OUT))
