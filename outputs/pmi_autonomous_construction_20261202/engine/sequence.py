"""Stage 3: untimed logical sequence (dependency-depth layers). No durations, no calendar."""
from __future__ import annotations

from .dependencies import TYPE_RANK, activity_key, validate_edges


def generate(phases: list, activities: list, edges: list, und: dict) -> dict:
    by_id = {a["id"]: a for a in activities}
    key_of = {i: activity_key(a) for i, a in by_id.items()}
    checks = validate_edges(edges, by_id, key_of)  # raises ValueError on cycle
    if not checks["no_missing_endpoints"]:
        raise ValueError(f"edges reference unknown activities: {checks['missing_endpoint_edges']}")
    erank = {e["global_id"]: i for i, e in enumerate(und.get("elements", []))}

    def sk(i):
        a = by_id[i]
        g = (a.get("element_ids") or [""])[0]
        return (erank.get(g, len(erank)), g, TYPE_RANK.get(a["type"], 99), i)

    indeg = {i: 0 for i in by_id}
    succ = {i: [] for i in by_id}
    for e in edges:
        indeg[e["successor"]] += 1
        succ[e["predecessor"]].append(e["successor"])
    ready = sorted((i for i, d in indeg.items() if d == 0), key=sk)
    layers, order, layer_of = [], [], {}
    while ready:
        idx = len(layers)
        nxt = []
        for i in ready:
            layer_of[i] = idx
            for s in succ[i]:
                indeg[s] -= 1
                if indeg[s] == 0:
                    nxt.append(s)
        ids = list(ready)
        order += ids
        layers.append({"index": idx, "activity_ids": ids,
                       "element_ids": sorted({g for i in ids for g in by_id[i].get("element_ids") or []}),
                       "phase_ids": sorted({by_id[i]["phase_id"] for i in ids if by_id[i].get("phase_id")})})
        ready = sorted(nxt, key=sk)
    if len(order) != len(by_id):
        raise ValueError("dependency cycle detected during layering")

    spans = []
    for p in phases:
        ls = [layer_of[i] for i, a in by_id.items() if a.get("phase_id") == p["id"]]
        spans.append({"phase_id": p["id"], "first_layer": min(ls) if ls else None, "last_layer": max(ls) if ls else None})

    tl: dict = {}
    for i in order:
        a = by_id[i]
        for g in a.get("element_ids") or []:
            t = tl.setdefault(g, {"first_layer": layer_of[i], "cast_layer": None, "released_layer": None, "last_layer": layer_of[i]})
            t["first_layer"] = min(t["first_layer"], layer_of[i])
            t["last_layer"] = max(t["last_layer"], layer_of[i])
            if a["type"] == "POUR":
                t["cast_layer"] = layer_of[i]
            elif a["type"] == "RELEASE":
                t["released_layer"] = layer_of[i]
    for t in tl.values():
        if t["released_layer"] is None:
            t["released_layer"] = t["last_layer"]

    return {"untimed": True, "layers": layers, "order": order, "phase_spans": spans,
            "parallel_groups": [{"layer": l["index"], "activity_ids": l["activity_ids"]} for l in layers if len(l["activity_ids"]) > 1],
            "element_timeline": dict(sorted(tl.items())),
            "assumptions": [
                "Layers are the longest-path depth of the finish-to-start graph; no durations, calendars or lags are used.",
                "Dependencies are rule-derived candidates unless marked engineering_confirmed; all are hypothetical pending engineering review.",
                "Activities in the same layer are logically independent only; resource (crew, formwork, crane) feasibility is not assessed.",
                "Activities with no edges sit in layer 0; absence of an edge is not evidence of independence in practice.",
                "released_layer falls back to the element's last layer when it has no RELEASE activity."],
            "interpretation": "Layers are dependency depth, not calendar time. Parallel groups are not resource-feasible.",
            "scope": "hypothetical_fixture_only", "real_project_eligible": False}
