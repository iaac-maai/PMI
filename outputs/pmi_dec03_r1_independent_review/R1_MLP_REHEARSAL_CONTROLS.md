# R1 live MLP rehearsal controls

These vectors reproduce the independent R1 review. Enter the nine values exactly in the Predict form, or send them to the already-running isolated R1 endpoint. Values are in the historical descriptor conventions. The output is experimental total-project `ProjDura`, with an unverified unit.

| Descriptor in checkpoint order | A | B | C |
|---|---:|---:|---:|
| AreaSite | 9600 | 9600 | 10200 |
| BuiltArea | 28000 | 28000 | 30200 |
| TowerNum | 2 | 2 | 2 |
| TowerHgt | 52 | 52 | 56 |
| TowerFlr | 17 | 19 | 19 |
| BasementNum | 1 | 1 | 1 |
| AreaBase | 2700 | 2700 | 3000 |
| UnitNum | 160 | 160 | 176 |
| AreaUnit | 1950 | 1950 | 2075 |
| **Expected live value** | **44.1789** | **44.5507** | **44.9357** |

A→A gives equality. A→B changes only TowerFlr and gives **+0.3718**. A→C gives **+0.7568**. Repeating A→B should preserve the outputs with new request IDs and higher forward-pass counts. Independent NumPy values were 44.17890924, 44.55068068 and 44.93568942 before API rounding.

| Control | Expected observable result |
|---|---|
| Historical Sl.no 5 | HTTP 200, executed, 29.9291. |
| Historical Sl.no 12 | HTTP 422 `out_of_domain`, AreaUnit 5164 outside 838–5050, `executed:false`, `prediction:null`. |
| Sl.no 5 immediately after Sl.no 12 | HTTP 200, same 29.9291 and a new request ID. |
| A with UnitNum absent | HTTP 422 `invalid_inputs`, with a UnitNum field error and no prediction. |
| A with AreaSite nonfinite | HTTP 422 `invalid_inputs` and no prediction. |
| Invalid revision syntax such as `bad/rev` | HTTP 422 `invalid_binding`. |
| Malformed JSON | HTTP 400 `invalid_json`. |
| A against A with AreaUnit 5164 | One result, one withholding, no numerical difference. |
| Both sides with AreaUnit above 5050 | Two refusals and no numerical difference or stale values. |

## Direct HTTP replay

Run from the root with the installed environment and the isolated R1 launcher already listening on 8827. If the launcher selected a different port, edit the port number. This script uses the declared R1 manual context and leaves release files alone.

```powershell
@'
import http.client
import json

conn = http.client.HTTPConnection("127.0.0.1", 8827, timeout=15)
fields = "AreaSite BuiltArea TowerNum TowerHgt TowerFlr BasementNum AreaBase UnitNum AreaUnit".split()
a = dict(zip(fields, (9600, 28000, 2, 52, 17, 1, 2700, 160, 1950)))
b = dict(a, TowerFlr=19)
c = dict(zip(fields, (10200, 30200, 2, 56, 19, 1, 3000, 176, 2075)))
ctx = {"project_id": "jury-r1-rehearsal", "revision_id": "original"}

def run(name, payload, expected_status, expected_value=None, expected_code=None):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    conn.request("POST", "/api/v1/prediction/duration", raw, {"Content-Type": "application/json"})
    response = conn.getresponse()
    result = json.loads(response.read())
    assert response.status == expected_status, (name, response.status, result)
    assert result["executed"] is (expected_status == 200), (name, result)
    assert result["prediction"] == expected_value, (name, result)
    if expected_code:
        assert result["code"] == expected_code, (name, result)
    print(name, response.status, result.get("prediction"), result.get("code"), result.get("request_id"))
    return result

def historical(row):
    return dict(ctx, mode="historical_heldout", sl_no=row)

def manual(inputs, side="original"):
    return dict(ctx, mode="manual", inputs=inputs, revision_id=side)

old = run("Sl.no 5", historical(5), 200, 29.9291)
run("Sl.no 12", historical(12), 422, expected_code="out_of_domain")
new = run("Sl.no 5 recovery", historical(5), 200, 29.9291)
assert new["request_id"] != old["request_id"]
run("A", manual(a), 200, 44.1789)
first = run("B", manual(b, "revised"), 200, 44.5507)
run("C", manual(c, "revised"), 200, 44.9357)
again = run("B repeat", manual(b, "revised"), 200, 44.5507)
assert again["request_id"] != first["request_id"] and again["forward_pass_count"] > first["forward_pass_count"]
run("A out of range", manual(dict(a, AreaUnit=5164)), 422, expected_code="out_of_domain")
run("Other side out of range", manual(dict(a, AreaUnit=5200), "revised"), 422, expected_code="out_of_domain")
run("Missing UnitNum", manual({k: v for k, v in a.items() if k != "UnitNum"}), 422, expected_code="invalid_inputs")
run("Nonfinite AreaSite", manual(dict(a, AreaSite=float("nan"))), 422, expected_code="invalid_inputs")
run("Invalid binding", manual(a, "bad/rev"), 422, expected_code="invalid_binding")
run("Malformed JSON", b"{bad", 400, expected_code="invalid_json")
conn.close()
'@ | & ./.venv/Scripts/python.exe -B -
```

[Recorded HTTP controls and raw request fields](negative_controls_and_comparison.json) · [Independent numerical reference](model_reproduction.json)
