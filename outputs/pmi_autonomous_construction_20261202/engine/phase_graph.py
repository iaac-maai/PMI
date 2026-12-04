"""Stage 3: phase predecessor/successor links derived only from activity edges that cross phases."""
from __future__ import annotations

import copy


def derive(phases: list, activities: list, edges: list) -> list:
    """Return a copy of phases with predecessors/successors filled from cross-phase activity edges."""
    out = copy.deepcopy(phases)
    pid = {a["id"]: a.get("phase_id") for a in activities}
    pred = {p["id"]: set() for p in out}
    succ = {p["id"]: set() for p in out}
    for e in edges:
        a, b = pid.get(e["predecessor"]), pid.get(e["successor"])
        if a and b and a != b and a in succ and b in pred:
            succ[a].add(b)
            pred[b].add(a)
    for p in out:
        p["predecessors"] = sorted(pred[p["id"]])
        p["successors"] = sorted(succ[p["id"]])
    return out


def mutual_links(phases: list) -> list:
    """Pairs of phases that precede each other at activity level (interleaved, not a phase DAG)."""
    succ = {p["id"]: set(p.get("successors") or []) for p in phases}
    return sorted({tuple(sorted((a, b))) for a, ss in succ.items() for b in ss if a in succ.get(b, set())})
