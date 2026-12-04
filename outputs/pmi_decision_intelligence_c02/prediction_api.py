"""POST /api/v1/prediction/duration and its read-only companions. Loopback only; stateless: every POST runs a new forward pass,
nothing is cached or reused, and every response is bound to the project, revision and exact inputs it was computed for.

HTTP policy (r1): 200 only when a forward pass was executed and a numeric prediction exists; 422 for missing, invalid or out-of-domain
inputs (executed:false, prediction:null, never a substitute value); 400/404 for malformed requests; 503 when the model is unavailable;
500 for any unexpected internal error (structured, logged to stderr, never an empty response)."""
from __future__ import annotations

import json
import re
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inference.duration_mlp import RESEARCH_ONLY, DurationModel, Unavailable  # noqa: E402

BASE = "/api/v1/prediction/duration"
ID = re.compile(r"[A-Za-z0-9_.:\- ]{1,200}\Z")
import collections

RECENT = collections.OrderedDict()  # last accepted results by request_id: lets project memory record a prediction only if the server really produced it


def recent(request_id):
    return RECENT.get(request_id)


MODEL = DurationModel()  # loaded once at server start; if unavailable, every endpoint says so (HTTP 503) and nothing is fabricated

FEATURE_REGISTER = [
    # name, meaning (name-based reading only: no data dictionary exists), unit status, dtype
    ("AreaSite", "Site area (name-based reading)", "unverified", "number"),
    ("BuiltArea", "Total built area (name-based reading)", "unverified", "number"),
    ("TowerNum", "Number of towers", "count", "integer"),
    ("TowerHgt", "Tower height (name-based reading)", "unverified", "number"),
    ("TowerFlr", "Number of floors per tower (name-based reading)", "count", "integer"),
    ("BasementNum", "Number of basements", "count", "integer"),
    ("AreaBase", "Basement area (name-based reading)", "unverified", "number"),
    ("UnitNum", "Number of dwelling units (name-based reading)", "count", "integer"),
    ("AreaUnit", "Unit area (name-based reading; its relation to BuiltArea/UnitNum does not reconcile, so the exact definition is unverified)", "unverified", "number"),
]


def feature_register():
    rows = []
    for name, meaning, unit, dtype in FEATURE_REGISTER:
        lo, hi = MODEL.domain[name] if MODEL.available else (None, None)
        rows.append({"name": name, "meaning": meaning, "unit": unit, "data_type": dtype, "valid_range": ">= 0" + (", whole number" if dtype == "integer" else ""),
                     "training_range": [lo, hi], "ifc_extractable": False,
                     "source": "manual project information (or a historical held-out row in demonstration mode)",
                     "ifc_note": "Not extracted: semantic equivalence to the original training feature is not established, and substituting IFC quantities (volume, element counts, storey count) would change the meaning."})
    return rows


def historical_rows():
    """Each held-out row with its LIVE eligibility. Historical evaluation eligibility (every held-out row was legitimately scored in the
    archived evaluation) is different from live eligibility (the row's descriptors must lie inside the training range to be predicted now)."""
    rows, demo = [], None
    for r in MODEL.test_rows:
        inputs = {f: r[f] for f in MODEL.features}
        _, _, warnings, ood = MODEL.validate(inputs)
        eligible = not ood
        if eligible and not warnings and demo is None:
            demo = r["Sl.no"]  # documented rule: lowest Sl.no that is in range with no domain warning
        rows.append({"sl_no": r["Sl.no"], "project": r["ProjName"], "inputs": inputs, "live_eligible": eligible,
                     "domain_issues": [f"{o['feature']} = {o['value']:g} is outside the training range {o['training_min']:g} to {o['training_max']:g}" for o in ood],
                     "domain_warnings": [w["code"] for w in warnings]})
    return rows, demo


def model_card():
    card = {"available": MODEL.available, "research_only": RESEARCH_ONLY, "feature_register": feature_register() if MODEL.available else []}
    if MODEL.available:
        rows, demo = historical_rows()
        card.update(model=MODEL.identity(), metrics=MODEL.metrics(), unit={"value": "unverified", "status": "UNVERIFIED"},
                    missing_value_policy=MODEL.c["missing_value_policy"], limitations=MODEL.c["limitations"] + [
                        "Predicts total project duration of a whole project, not activity durations.",
                        "Inputs are nine tabular descriptors; geometry of an IFC model is not an input, so a geometric change cannot move the prediction unless the descriptors are changed.",
                        "No confidence interval or probability is produced; none is justified by 50 rows."],
                    historical_heldout_rows=rows, demo_default_sl_no=demo,
                    demo_rule="Lowest Sl.no among the held-out rows whose descriptors are all inside the training range and raise no domain warning. Historical values are never edited.",
                    historical_eligibility_note="All ten held-out rows were legitimately scored in the archived evaluation (historical evaluation eligibility). Live prediction additionally requires every descriptor to lie inside the training range of the 40 development rows (live eligibility); a held-out row outside it is rejected, not extrapolated.")
    else:
        card["error"] = MODEL.error
    return card


def _fail(handler, status, code, message, fields=None, **extra):
    handler._drain()
    body = {"error": message, "code": code, "executed": False, "prediction": None}
    if fields:
        body["fields"] = fields
    body.update(extra)
    return handler.send_json(status, body)


def _read_json(handler):
    try:
        size = int(handler.headers.get("Content-Length", ""))
    except ValueError:
        size = 0
    if handler.headers.get("Content-Type") != "application/json" or not 2 <= size <= 8192:
        return None, ("invalid_request", "Send a JSON object (Content-Type: application/json, at most 8 KiB).")
    try:
        body = json.loads(handler.rfile.read(size))
        if not isinstance(body, dict):
            raise ValueError
        return body, None
    except ValueError:
        return None, ("invalid_json", "The body is not valid JSON.")


def _post(handler):
    body, bad = _read_json(handler)
    if bad:
        return _fail(handler, 400, *bad)
    project, revision = body.get("project_id"), body.get("revision_id")
    if not all(isinstance(v, str) and ID.fullmatch(v) for v in (project, revision)):
        return _fail(handler, 422, "invalid_binding", "project_id and revision_id are required identifiers (1-200 characters: letters, digits, space and _ . : -).")
    mode = body.get("mode", "manual")
    if mode not in ("manual", "historical_heldout"):
        return _fail(handler, 422, "invalid_mode", "mode must be 'manual' or 'historical_heldout'.")
    if not MODEL.available:
        return _fail(handler, 503, MODEL.error["code"], MODEL.error["message"])
    binding = {"project_id": project, "revision_id": revision}
    want_trace = body.get("include_trace") is True
    row = None
    try:
        if mode == "historical_heldout":
            sl = body.get("sl_no")
            found = MODEL.historical(sl) if isinstance(sl, int) and not isinstance(sl, bool) else None
            if found is None:
                return _fail(handler, 422, "unknown_heldout_row", "sl_no must be one of the ten held-out rows.", {"sl_no": [r["Sl.no"] for r in MODEL.test_rows]})
            inputs, provenance, row = found
            result, errors, _ = MODEL.predict(inputs, binding=binding, provenance=provenance, mode=mode, trace=want_trace)
        else:
            result, errors, _ = MODEL.predict(body.get("inputs"), binding=binding, provenance={}, mode=mode, trace=want_trace)
    except Unavailable as exc:
        return _fail(handler, 503, exc.code, str(exc))
    if errors:
        return _fail(handler, 422, "invalid_inputs", "One or more inputs are missing or invalid. No prediction was run.", errors, binding=binding)
    # Control flow: nothing below may assume a numeric prediction until it has been checked.
    if result is None or not result.get("executed") or not isinstance(result.get("prediction"), (int, float)):
        ood = (result or {}).get("domain", {}).get("out_of_training_range", [])
        extra = {"binding": binding, "mode": mode, "outcome": "withheld_out_of_domain", "withheld": True, "domain": (result or {}).get("domain"),
                 "input_sha256": (result or {}).get("input_sha256"), "inputs": (result or {}).get("inputs"), "model": MODEL.identity(), "research_only": RESEARCH_ONLY}
        if row is not None:
            extra["historical_row"] = {"sl_no": row["Sl.no"], "project": row["ProjName"], "live_eligible": False,
                                       "note": "This held-out row was scored in the archived evaluation, but its descriptors lie outside the training range, so it is not predicted live. No archived or substitute value is returned."}
        return _fail(handler, 422, "out_of_domain", "At least one input lies outside the range of the training data. The prediction is withheld rather than extrapolated: " +
                     "; ".join(f"{o['feature']} = {o['value']:g} is outside {o['training_min']:g} to {o['training_max']:g}" for o in ood), None, **extra)
    if row is not None:  # computed only now that a real prediction exists
        archived = MODEL.archived[row["Sl.no"]]
        result["historical_comparison"] = {"project": row["ProjName"], "actual_ProjDura": row["ProjDura"], "archived_prediction": archived,
                                           "recomputed_minus_archived": round(result["prediction"] - archived, 6),
                                           "note": "The archived value is shown only for comparison; the prediction above is a new forward pass."}
    RECENT[result["request_id"]] = result
    while len(RECENT) > 200:
        RECENT.popitem(last=False)
    return handler.send_json(200, result)


def handle(handler, method):
    """Always answers with an HTTP response, whatever happens inside."""
    path = handler.path.split("?", 1)[0]
    try:
        if method == "GET" and path == BASE + "/model":
            return handler.send_json(200, model_card())
        if method == "GET" and path == BASE + "/network":
            try:
                return handler.send_json(200, MODEL.network())
            except Unavailable as exc:
                return _fail(handler, 503, exc.code, str(exc))
        if method == "GET" and path == BASE + "/reproduction":
            try:
                return handler.send_json(200, MODEL.reproduce())
            except Unavailable as exc:
                return _fail(handler, 503, exc.code, str(exc))
        if method == "POST" and path == BASE:
            return _post(handler)
        return _fail(handler, 404, "unknown_route", "Unknown prediction route.")
    except Exception:  # noqa: BLE001 - last line of defence: a structured 500, never a dropped connection
        traceback.print_exc(file=sys.stderr)
        try:
            return _fail(handler, 500, "internal_error", "The prediction service hit an unexpected internal error. No prediction was produced.")
        except Exception:  # noqa: BLE001
            handler.close_connection = True
            raise
