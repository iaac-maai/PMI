"""Capture real request/response pairs from the running candidate server. Usage: capture_api_examples.py <port>"""
import http.client, json, sys
from pathlib import Path
PORT = int(sys.argv[1])
GOOD = {"AreaSite": 9000, "BuiltArea": 25000, "TowerNum": 2, "TowerHgt": 50, "TowerFlr": 16, "BasementNum": 1, "AreaBase": 2500, "UnitNum": 150, "AreaUnit": 1800}


def call(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    c.request(method, path, body=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"} if body is not None else {})
    r = c.getresponse(); out = json.loads(r.read()); c.close(); return r.status, out


ex = {}
def add(name, method, path, body=None):
    s, o = call(method, path, body); ex[name] = {"request": {"method": method, "path": path, "body": body}, "status": s, "response": o}


add("manual_valid", "POST", "/api/v1/prediction/duration", {"project_id": "S4", "revision_id": "V1", "mode": "manual", "inputs": GOOD})
add("manual_changed_input", "POST", "/api/v1/prediction/duration", {"project_id": "S4", "revision_id": "V2", "mode": "manual", "inputs": {**GOOD, "TowerFlr": 20, "TowerHgt": 60}})
add("historical_heldout", "POST", "/api/v1/prediction/duration", {"project_id": "demo", "revision_id": "heldout", "mode": "historical_heldout", "sl_no": 5})
add("missing_feature", "POST", "/api/v1/prediction/duration", {"project_id": "S4", "revision_id": "V1", "mode": "manual", "inputs": {k: v for k, v in GOOD.items() if k != "UnitNum"}})
add("out_of_domain", "POST", "/api/v1/prediction/duration", {"project_id": "S4", "revision_id": "V1", "mode": "manual", "inputs": {**GOOD, "BuiltArea": 5000000}})
add("reproduction", "GET", "/api/v1/prediction/duration/reproduction")
Path(__file__).with_name("api_examples.json").write_text(json.dumps(ex, indent=1), "utf-8")
for k, v in ex.items():
    r = v["response"]
    print(k, v["status"], r.get("status") or r.get("code"), r.get("prediction"), r.get("forward_pass_count"), r.get("max_abs_prediction_difference"))
