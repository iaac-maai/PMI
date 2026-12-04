"""(1) A revision from a different IFC project is rejected and never becomes active. (2) /?connector=<key> loads the active revision
through the normal upload workflow in the real browser. Usage: connector_browser_check.py <port>"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]); BASE = f"http://127.0.0.1:{PORT}"
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables"); REPO = Path(__file__).resolve().parents[3]
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
R = {}


def call(method, path, body=None, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(BASE + path, data=body, method=method, headers=headers or {}), timeout=300) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def make(name):
    s, p = call("POST", "/api/v1/connector/projects", json.dumps({"name": name}).encode(), {"Content-Type": "application/json"}); return p["project_key"]


def up(key, kind, path):
    return call("POST", f"/api/v1/connector/projects/{key}/{kind}", Path(path).read_bytes(), {"Content-Type": "application/octet-stream", "X-File-Name": urllib.parse.quote(Path(path).name)})


def wait(op):
    while True:
        _, st = call("GET", f"/api/v1/connector/operations/{op}")
        if st["status"] in ("succeeded", "failed"): return st
        time.sleep(1.5)


# (1) different IFC project
other = REPO / "models" / "original.ifc"
k = make("mismatch"); up(k, "baseline", M / "PMI_Multistorey_V1.ifc")
s, op = up(k, "revisions", other); st = wait(op["operation_id"])
R["different IFC project rejected"] = st["status"] == "failed"
R["rejection detail"] = st.get("error")
R["rejected revision not active"] = call("GET", f"/api/v1/connector/projects/{k}/active")[0] == 404
# (2) browser activation, two revisions: the second must be the one shown
k = make("browser"); up(k, "baseline", M / "PMI_Multistorey_V1.ifc")
for f in ("PMI_Multistorey_V2.ifc", "PMI_Multistorey_V3.ifc"):
    s, op = up(k, "revisions", M / f); assert wait(op["operation_id"])["status"] == "succeeded"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True)
    page = b.new_context(viewport={"width": 1600, "height": 900}).new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:120]))
    page.goto(f"{BASE}/?connector={k}")
    page.locator("#mi-impact-open").wait_for(state="visible", timeout=180000)
    R["browser: revised input is the active revision file"] = page.evaluate("() => document.getElementById('revised').files[0].name") == "PMI_Multistorey_V3.ifc"
    R["browser: original input is the baseline"] = page.evaluate("() => document.getElementById('original').files[0].name") == "PMI_Multistorey_V1.ifc"
    R["browser: banner names REV-0002"] = "REV-0002" in page.locator("body").inner_text()
    R["browser: normal impact summary shown"] = "Untimed impact assessment" in page.locator("#mi-impact-status").inner_text()
    page.screenshot(path=str(Path(__file__).parent / "connector_browser.png"))
    R["browser: no page errors"] = not errs
    b.close()
print(json.dumps(R, indent=1))
print(sum(v is True for v in R.values()), "true of", sum(isinstance(v, bool) for v in R.values()))
