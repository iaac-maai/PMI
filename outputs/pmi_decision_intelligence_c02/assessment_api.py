"""HTTP routes under /api/v1/decision/assessment/*. Loopback only. Internal demonstration roles only; the client role gets nothing here."""
from __future__ import annotations

import base64
import binascii
import json
from pathlib import Path

import assessment
import geometry_evidence as ge
import memory_api
import project_memory as pm
import sources

HERE = Path(__file__).resolve().parent
GRAPH = HERE / "evidence_models" / "graph_evidence.json"
UPLOAD_LIMIT = 8_000_000


def evidence():
    graph = json.loads(GRAPH.read_text("utf-8")) if GRAPH.exists() else None
    if graph:
        for key, pair in graph["pairs"].items():
            a, b = key.split(":")
            if pair["model_sha256"] != [ge.MODELS[a]["sha256"], ge.MODELS[b]["sha256"]]:
                graph = None  # built from other bytes: do not show it
                break
    return {"models": {v: ge.load(v) for v in ge.MODELS}, "differences": {f"V1:{v}": ge.difference("V1", v) for v in ("V2", "V3")}, "graph": graph, "components": ge.COMPONENTS}


def _upload(body):
    try:
        data = base64.b64decode(str(body.get("content_base64") or ""), validate=True)
    except (binascii.Error, ValueError):
        data = b""
    name = str(body.get("filename") or "")[:200]
    if not data or not name:
        raise pm.MemoryError_(422, "invalid_upload", "Send a filename and the file content.")
    return name, data


def _inputs(mem):
    records = assessment.current_inputs(mem)
    return {"records": records, "readiness": assessment.readiness(records), "fields": assessment.FIELDS, "applies": assessment.APPLIES, "components": ge.COMPONENTS,
            "constraints": assessment.CONSTRAINTS, "requirements": assessment.REQUIREMENTS, "policies": assessment.POLICIES, "note": assessment.NOTE}


def handle(handler, method, parts, mem, role):
    """parts: the path after .../decision/assessment/. Returns True when it answered."""
    send = handler.send_json
    if method == "GET":
        if parts == ["evidence"]:
            send(200, evidence())
        elif parts == ["inputs"]:
            send(200, _inputs(mem))
        elif parts == ["library"]:
            library = sources.library()
            keep = ("id", "catalogue", "code", "group", "description", "unit", "price_eur", "labour_hours_per_unit", "plant_hours_per_unit", "co2_kg_per_unit", "boundary", "indicator", "dataset_type",
                    "edition", "location", "price_date", "price_includes", "file", "file_sha256", "licence", "note")
            send(200, {"entries": [{k: e.get(k) for k in keep} for e in library["entries"].values()], "problems": library["problems"], "proposed_mapping": sources.PROPOSED_MAPPING})
        elif parts == ["template.csv"]:
            handler.send(200, assessment.template_csv().encode("utf-8"), "text/csv")
        elif parts == ["runs"]:
            send(200, {"runs": assessment.runs(mem)})
        elif parts == ["qualified"]:
            send(200, assessment.qualified(mem))
        else:
            return False
        return True
    if method != "POST":
        return False
    if parts == ["import"]:
        body = memory_api._json(handler, UPLOAD_LIMIT)
        name, data = _upload(body)
        send(201, assessment.import_table(mem, name, data, body.get("actor"), role))
    elif parts in (["bc3"], ["bc3", "adopt"]):
        body = memory_api._json(handler, UPLOAD_LIMIT)
        name, data = _upload(body)
        if parts == ["bc3"]:
            send(200, assessment.bc3_items(data, str(body.get("query") or "")[:80]))
        else:
            send(201, assessment.bc3_adopt(mem, name, data, body, role))
    else:
        body = memory_api._json(handler)
        if parts == ["inputs"]:
            send(201, assessment.add_input(mem, body, role))
        elif len(parts) == 3 and parts[0] == "inputs" and parts[2] == "review":
            send(200, assessment.review_input(mem, parts[1], body, role))
        elif parts == ["adopt"]:
            send(201, assessment.adopt(mem, body, role))
        elif parts == ["adopt-proposed"]:
            send(201, assessment.adopt_proposed(mem, body, role))
        elif parts == ["calculate"]:
            send(200, assessment.preliminary(mem, body.get("options")))
        elif parts == ["runs"]:
            send(201, assessment.save_run(mem, body, role))
        elif parts == ["alternatives"]:
            send(200, assessment.alternatives(mem, body.get("version"), body.get("variables"), body.get("policy") or "balanced", body.get("weights"), body.get("constraints"), body.get("surface") or "exposed"))
        else:
            return False
    return True
