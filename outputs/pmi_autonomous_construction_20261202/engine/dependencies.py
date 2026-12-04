"""Stage 3: activity dependency inference (rule derived, untimed, FS only).

Every edge carries rule_id, rationale and evidence. Nothing is "engineering_confirmed"
unless the exact pair is listed in binding["confirmed_dependencies"]. Contacts that are
not support candidates are never converted into ordering edges. Resource sharing is
reported separately and is never an edge. Scope: hypothetical_fixture_only.
"""
from __future__ import annotations

import hashlib
import json
import uuid

CHAIN = ["TEMP_SUPPORT", "FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP"]
TYPE_RANK = {t: i for i, t in enumerate(CHAIN + ["TEMP_SUPPORT_REMOVE", "JOINT_PREP", "JOINT_INSPECT"])}
KIND_RANK = {"intra_element": 0, "support": 1, "retention": 2, "joint": 3, "temporary_works": 4}

DEPENDENCY_RULES = {
    "INTRA": {"kind": "intra_element", "hypothetical": True,
              "description": "Construction-method chain within one element: TEMP_SUPPORT, FORM, REBAR, INSPECT, POUR, CURE, RELEASE, STRIP (only activities that exist)."},
    "SUP": {"kind": "support", "hypothetical": True,
            "description": "Supporting element RELEASE precedes supported element FORM, only for geometric support candidates (not verified structural support)."},
    "RET": {"kind": "retention", "hypothetical": True,
            "description": "Supported slab/beam STRIP precedes the STRIP of the supporting beam/column that carries it: that element is retained until what it carries is stripped."},
    "JNT": {"kind": "joint", "hypothetical": True,
            "description": "Supporting RELEASE (else STRIP) -> JOINT_PREP -> JOINT_INSPECT -> supported POUR at construction-joint interfaces."},
    "TMP": {"kind": "temporary_works", "hypothetical": True,
            "description": "TEMP_SUPPORT_REMOVE follows the RELEASE of the element the temporary support carries."},
}
SCOPE = {"scope": "hypothetical_fixture_only", "real_project_eligible": False}


def activity_key(act: dict) -> str:
    """'gid:TYPE' for single-element activities, 'gid1+gid2:TYPE' for multi-element ones."""
    return "+".join(sorted(act.get("element_ids") or [])) + ":" + act["type"]


def _uid(*parts) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "pmi/dep/" + "/".join(str(p) for p in parts)))


def find_cycle(nodes, pairs):
    """Return a list of nodes forming a cycle (first == last) or None. Deterministic."""
    adj = {n: [] for n in nodes}
    for p, s in pairs:
        if p in adj and s in adj:
            adj[p].append(s)
    for n in adj:
        adj[n].sort()
    color = {n: 0 for n in adj}
    for root in sorted(adj):
        if color[root]:
            continue
        stack = [(root, iter(adj[root]))]
        path = [root]
        color[root] = 1
        while stack:
            node, it = stack[-1]
            for nxt in it:
                if color[nxt] == 1:
                    return path[path.index(nxt):] + [nxt]
                if color[nxt] == 0:
                    color[nxt] = 1
                    stack.append((nxt, iter(adj[nxt])))
                    path.append(nxt)
                    break
            else:
                color[node] = 2
                stack.pop()
                path.pop()
    return None


def edge_hash(edges) -> str:
    canon = sorted(([e["predecessor"], e["successor"], e["kind"], e["status"], e["rule_id"], e["relation"]] for e in edges))
    return hashlib.sha256(json.dumps(canon, separators=(",", ":")).encode()).hexdigest()


def validate_edges(edges, activity_ids, key_of=None) -> dict:
    """Integrity checks. Raises ValueError (naming the cycle) when the graph is cyclic."""
    ids = set(activity_ids)
    key_of = key_of or {}
    missing = [e["id"] for e in edges if e["predecessor"] not in ids or e["successor"] not in ids]
    pairs = [(e["predecessor"], e["successor"]) for e in edges]
    seen, dup = set(), []
    for p in pairs:
        if p in seen:
            dup.append(p)
        seen.add(p)
    contradictions = sorted({tuple(sorted(p)) for p in seen if p[0] != p[1] and (p[1], p[0]) in seen})
    cyc = find_cycle(sorted(ids), [p for p in pairs if p[0] in ids and p[1] in ids])
    if cyc:
        named = " -> ".join(key_of.get(n, n) for n in cyc)
        raise ValueError(f"dependency cycle detected: {named}")
    by_kind, by_status = {}, {}
    for e in edges:
        by_kind[e["kind"]] = by_kind.get(e["kind"], 0) + 1
        by_status[e["status"]] = by_status.get(e["status"], 0) + 1
    return {"acyclic": True, "no_duplicates": not dup, "no_missing_endpoints": not missing,
            "no_contradictions": not contradictions, "deterministic_hash": edge_hash(edges),
            "edge_count": len(edges), "counts_by_kind": dict(sorted(by_kind.items())),
            "counts_by_status": dict(sorted(by_status.items())),
            "duplicates": [list(p) for p in dup], "missing_endpoint_edges": missing,
            "contradictions": [list(c) for c in contradictions]}


def _parse_confirmed(binding):
    out = set()
    for d in (binding or {}).get("confirmed_dependencies") or []:
        out.add((d.get("predecessor"), d.get("successor")))
    return out


def infer(und: dict, phases: list, activities: list, binding: dict | None = None) -> dict:
    binding = binding or {}
    elems = {e["global_id"]: e for e in und.get("elements", [])}

    def ename(g):
        e = elems.get(g)
        return f"{e.get('short_id') or e.get('name') or g} ({e.get('ifc_class')})" if e else g

    acts = sorted(activities, key=lambda a: a["id"])
    by_id = {a["id"]: a for a in acts}
    by_key: dict = {}          # (gid, type) -> activity (single-element chain types)
    joints = {"JOINT_PREP": [], "JOINT_INSPECT": []}
    unresolved: list = []
    for a in acts:
        t = a["type"]
        if t in joints:
            joints[t].append(a)
            continue
        for g in a.get("element_ids") or []:
            if (g, t) in by_key:
                unresolved.append({"id": _uid("ambiguous", g, t), "kind": "ambiguous_activity",
                                   "element_id": g, "activity_type": t,
                                   "reason": f"more than one {t} activity for the same element; first by id used",
                                   "activity_ids": [by_key[(g, t)]["id"], a["id"]]})
            else:
                by_key[(g, t)] = a

    edges: dict = {}  # (pred id, succ id) -> edge

    def add(kind, rule, p, s, rationale, evidence):
        if p is None or s is None:
            return
        k = (p["id"], s["id"])
        if k in edges:
            edges[k]["evidence"].append(f"also derived by rule {rule} ({kind})")
            return
        edges[k] = {"id": _uid(p["id"], s["id"], kind), "predecessor": p["id"], "successor": s["id"],
                    "relation": "FS", "kind": kind, "status": "rule_derived_candidate", "rule_id": rule,
                    "rationale": rationale, "evidence": list(evidence), "lag": None}

    # INTRA + TMP, per element in deterministic order
    gids = sorted({g for (g, _t) in by_key})
    for g in gids:
        chain = [by_key[(g, t)] for t in CHAIN if (g, t) in by_key]
        for p, s in zip(chain, chain[1:]):
            add("intra_element", "INTRA", p, s,
                f"{ename(g)}: {p['type']} precedes {s['type']} in the construction-method chain (hypothetical rule).",
                [f"element {g}", f"activities {p['id']} -> {s['id']}"])
        if (g, "TEMP_SUPPORT_REMOVE") in by_key:
            rel = by_key.get((g, "RELEASE"))
            if rel is None:
                unresolved.append({"id": _uid("tmp-norelease", g), "kind": "missing_predecessor", "element_id": g,
                                   "reason": "TEMP_SUPPORT_REMOVE exists but the element has no RELEASE activity; no ordering invented"})
            else:
                add("temporary_works", "TMP", rel, by_key[(g, "TEMP_SUPPORT_REMOVE")],
                    f"{ename(g)}: temporary support is removed only after the element's strength release.",
                    [f"element {g}", "rule TMP (hypothetical, engineering review pending)"])

    # support-candidate based rules
    candidate_contacts = set()
    for sc in sorted(und.get("support_candidates", []), key=lambda c: (c["supporting"], c["supported"], c.get("id", ""))):
        sup, sub = sc["supporting"], sc["supported"]
        candidate_contacts.add(sc.get("contact_id"))
        ev = [f"support_candidate {sc.get('id')}", f"contact {sc.get('contact_id')}",
              "geometric contact; not verified structural support"]
        sup_rel, sup_strip = by_key.get((sup, "RELEASE")), by_key.get((sup, "STRIP"))
        sub_form, sub_pour, sub_strip = by_key.get((sub, "FORM")), by_key.get((sub, "POUR")), by_key.get((sub, "STRIP"))
        pair = f"{ename(sup)} -> {ename(sub)}"
        # SUP
        if sup_rel and sub_form:
            add("support", "SUP", sup_rel, sub_form,
                f"{pair}: supported element formwork starts after the supporting element reached release strength (candidate, not verified support).", ev)
        else:
            unresolved.append({"id": _uid("sup-missing", sup, sub), "kind": "support_candidate_not_ordered",
                               "supporting": sup, "supported": sub, "support_candidate_id": sc.get("id"),
                               "reason": "SUP needs supporting RELEASE and supported FORM; one of them has no activity"})
        # RET
        s_cls = (elems.get(sup) or {}).get("ifc_class")
        t_cls = (elems.get(sub) or {}).get("ifc_class")
        if s_cls in ("IfcBeam", "IfcColumn") and t_cls in ("IfcSlab", "IfcBeam") and sub_strip and sup_strip:
            add("retention", "RET", sub_strip, sup_strip,
                f"{pair}: the supporting {s_cls[3:].lower()} stays formed/propped until the {t_cls[3:].lower()} it may carry has been stripped (hypothetical retention rule).", ev)
        # JNT
        def pick(t):
            exact = [a for a in joints[t] if {sup, sub} <= set(a["element_ids"])]
            return exact or [a for a in joints[t] if sub in a["element_ids"] and sup not in a["element_ids"]]
        preps, insps = pick("JOINT_PREP"), pick("JOINT_INSPECT")
        if preps or insps:
            src = sup_rel or sup_strip
            if src is None:
                unresolved.append({"id": _uid("jnt-nosrc", sup, sub), "kind": "joint_not_ordered", "supporting": sup,
                                   "supported": sub, "reason": "joint activities exist but supporting element has no RELEASE or STRIP"})
            else:
                for p in preps:
                    add("joint", "JNT", src, p, f"{pair}: joint preparation starts after the supporting element's {src['type']}.", ev)
                tail = []
                for p in preps:
                    match = [i for i in insps if set(i["element_ids"]) == set(p["element_ids"])]
                    for i in match:
                        add("joint", "JNT", p, i, f"{pair}: joint inspection follows joint preparation.", ev)
                    tail += match or [p]
                if not preps:
                    tail = insps
                    for i in insps:
                        add("joint", "JNT", src, i, f"{pair}: joint inspection follows the supporting element's {src['type']}.", ev)
                for t_act in sorted({a["id"]: a for a in tail}.values(), key=lambda a: a["id"]):
                    if sub_pour:
                        add("joint", "JNT", t_act, sub_pour, f"{pair}: supported element is poured only after the joint is prepared and inspected.", ev)
                    else:
                        unresolved.append({"id": _uid("jnt-nopour", sup, sub), "kind": "joint_not_ordered", "supported": sub,
                                           "reason": "joint activities exist but the supported element has no POUR"})

    # contacts that are not support candidates: never edges
    for c in sorted(und.get("contacts", []), key=lambda c: c.get("id", "")):
        if c.get("id") not in candidate_contacts:
            unresolved.append({"id": _uid("contact", c.get("id")), "kind": "contact_not_support_candidate",
                               "contact_id": c.get("id"), "a": c.get("a"), "b": c.get("b"),
                               "contact_kind": c.get("kind"), "area_m2": c.get("area_m2"),
                               "reason": "contact is not a support candidate; physical contact alone implies no ordering"})
    for cont in sorted(und.get("continuity", []), key=lambda c: c.get("id", "")):
        unresolved.append({"id": _uid("continuity", cont.get("id")), "kind": "continuity_not_ordered",
                           "continuity_id": cont.get("id"), "element_ids": list(cont.get("element_ids", [])),
                           "reason": "stack continuity does not by itself define a pour/strip order; engineering decision required"})

    # engineering confirmation (exact pair only)
    key_of = {a["id"]: activity_key(a) for a in acts}
    confirmed = _parse_confirmed(binding)
    matched = set()
    for e in edges.values():
        pr = (key_of[e["predecessor"]], key_of[e["successor"]])
        if pr in confirmed:
            e["status"] = "engineering_confirmed"
            e["evidence"].append("exact pair listed in binding.confirmed_dependencies")
            matched.add(pr)
    for pr in sorted(confirmed - matched, key=lambda x: (str(x[0]), str(x[1]))):
        unresolved.append({"id": _uid("confirmed-unmatched", *pr), "kind": "confirmed_dependency_not_derived",
                           "predecessor": pr[0], "successor": pr[1],
                           "reason": "confirmed pair does not correspond to any rule-derived edge; not added automatically"})

    out = sorted(edges.values(), key=lambda e: (KIND_RANK[e["kind"]], key_of[e["predecessor"]], key_of[e["successor"]]))
    checks = validate_edges(out, by_id, key_of)

    # potential resource dependencies (never edges)
    res, groups = [], {}
    for a in acts:
        if a["type"] in ("FORM", "REBAR", "POUR", "STRIP"):
            groups.setdefault((a["type"], a.get("work_package_id")), []).append(a["id"])
    for (t, wp), ids in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
        if len(ids) > 1:
            res.append({"id": _uid("res", t, wp), "kind": {"FORM": "shared_formwork", "STRIP": "shared_formwork"}.get(t, "shared_crew"),
                        "activity_type": t, "work_package_id": wp, "activity_ids": sorted(ids), "status": "unresolved",
                        "reason": "activities of the same type may compete for the same formwork/crew; capacity is unknown, no ordering inferred"})
    unresolved.sort(key=lambda u: (u["kind"], u["id"]))
    return {"edges": out, "unresolved": unresolved, "potential_resource_dependencies": res, "checks": checks,
            "rules": DEPENDENCY_RULES, **SCOPE}
