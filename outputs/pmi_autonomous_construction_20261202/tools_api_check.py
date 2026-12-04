"""Lead helper: exercise the construction API over loopback (POST /generate, GET resources, compare, registered S4)."""
import hashlib
import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8783
ROOT = Path(__file__).resolve().parents[2]
client = build_opener(ProxyHandler({}))
BASE = f"http://127.0.0.1:{PORT}"


def call(path, data=None, headers=None):
    req = Request(BASE + path, data=data, headers=headers or {}, method="POST" if data is not None else "GET")
    try:
        with client.open(req, timeout=180) as r:
            return r.status, json.loads(r.read())
    except HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def show(label, status, body, keys=None):
    d = body.get("data")
    print(f"{status} {label}", (list(d)[:8] if isinstance(d, dict) and keys is None else ""), body.get("error", ""))


s4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
for rev in ("V1", "V2"):
    st, b = call(f"/api/v1/registered-test-skip") if False else call(f"/api/v1/construction/registered/s4/{rev}")
    g = b["data"]["generation"] if st == 200 else None
    print(st, f"registered s4 {rev}", g and (len(g["phases"]), len(g["activities"]), len(g["dependencies"]["edges"]), g["binding"]["engineering_evidence_bound"], g["binding"]["project"], g["binding"]["revision"]), b.get("error", ""))
    if st == 200:
        sha = g["binding"]["model_sha256"]
        for kind in ("summary", "phases", "wbs", "activities", "dependencies", "sequence", "elements", "readiness", "unresolved", "evidence", "meshes"):
            st2, b2 = call(f"/api/v1/construction/{sha}/{kind}")
            print("  ", st2, kind, b2["context"].get("rule_library_version"), b2["context"].get("engineering_evidence_bound"))
        if rev == "V1":
            v1 = sha
        else:
            st3, b3 = call(f"/api/v1/construction/compare?a={v1}&b={sha}")
            print(st3, "compare", list(b3.get("data", {}))[:12], b3.get("error", ""))
            print(json.dumps(b3.get("data", {}).get("summary"))[:700])

# upload route with a fixture (external)
f = ROOT / "outputs/pmi_autonomous_construction_20261202/fixtures/small_frame.ifc"
body = f.read_bytes()
st, b = call("/api/v1/construction/generate", body, {"Content-Type": "application/octet-stream", "X-Model-Name": f.name})
print(st, "upload small_frame", b.get("error") or (b["data"]["generation"]["binding"]["project"], b["data"]["generation"]["binding"]["engineering_evidence_bound"], hashlib.sha256(body).hexdigest()[:10] == b["data"]["generation"]["binding"]["model_sha256"][:10]))
st, b = call("/api/v1/construction/00" + "ab" * 31 + "/phases")
print(st, "unknown fingerprint ->", b.get("error"))
st, b = call("/api/v1/construction/generate", b"", {"Content-Type": "application/octet-stream", "X-Model-Name": "x.ifc"})
print(st, "empty upload ->", b.get("error"))
