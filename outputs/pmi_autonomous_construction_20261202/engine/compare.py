"""Stage 3: comparison of two full generations (never matches by generated id)."""
from __future__ import annotations

import json

from .dependencies import activity_key


def _match(a_items, b_items, key_fn):
    """Greedy one-to-one matching by key_fn equality + overlap of element id sets."""
    def sk(x):
        return (key_fn(x), x.get("name", ""), tuple(sorted(x.get("element_ids") or [])))
    a_items, b_items = sorted(a_items, key=sk), sorted(b_items, key=sk)
    cand = []
    for i, a in enumerate(a_items):
        sa = set(a.get("element_ids") or [])
        for j, b in enumerate(b_items):
            if key_fn(a) != key_fn(b):
                continue
            sb = set(b.get("element_ids") or [])
            ov = len(sa & sb)
            if ov > 0 or (not sa and not sb and a.get("name") == b.get("name")):
                cand.append((-ov, -(ov / len(sa | sb)) if sa | sb else 0.0, i, j))
    cand.sort()
    ua, ub, pairs = set(), set(), []
    for _o, _jac, i, j in cand:
        if i in ua or j in ub:
            continue
        ua.add(i)
        ub.add(j)
        pairs.append((a_items[i], b_items[j]))
    added = [b for j, b in enumerate(b_items) if j not in ub]
    removed = [a for i, a in enumerate(a_items) if i not in ua]
    return pairs, added, removed


def _brief(x):
    return {"id": x.get("id"), "name": x.get("name"), "category": x.get("category"),
            "element_count": len(x.get("element_ids") or [])}


def _diff_item(a, b, extra_fields=()):
    sa, sb = set(a.get("element_ids") or []), set(b.get("element_ids") or [])
    ch = {}
    if sa - sb:
        ch["elements_removed"] = sorted(sa - sb)
    if sb - sa:
        ch["elements_added"] = sorted(sb - sa)
    for f in ("name",) + tuple(extra_fields):
        if a.get(f) != b.get(f):
            ch[f] = {"a": a.get(f), "b": b.get(f)}
    return ch


def _by_key(gen):
    return {activity_key(a): a for a in gen.get("activities", [])}


def _norm(x):
    return json.dumps(x, sort_keys=True, default=str)


def compare(gen_a: dict, gen_b: dict) -> dict:
    # phases
    pa, pb = gen_a.get("phases", []), gen_b.get("phases", [])
    pairs, added, removed = _match(pa, pb, lambda p: p.get("category"))
    ph = {"added": [_brief(p) for p in added], "removed": [_brief(p) for p in removed], "modified": [], "unchanged": []}
    membership_changed = bool(added or removed)
    a2b = {}
    for a, b in pairs:
        a2b[a["id"]] = b["id"]
        ch = _diff_item(a, b, ("zone", "storeys", "purpose"))
        if ch:
            ph["modified"].append({"a_id": a["id"], "b_id": b["id"], "name": b.get("name"), "category": b.get("category"), "changes": ch})
            if "elements_added" in ch or "elements_removed" in ch:
                membership_changed = True
        else:
            ph["unchanged"].append({"a_id": a["id"], "b_id": b["id"], "name": b.get("name")})

    # work packages
    def wps(g):
        return [dict(n, element_ids=n.get("element_ids") or []) for n in (g.get("wbs") or {}).get("nodes", []) if n.get("level") == "work_package"]
    wp_pairs, wp_add, wp_rem = _match(wps(gen_a), wps(gen_b), lambda n: n.get("name"))
    work_packages = {"added": [_brief(n) for n in wp_add], "removed": [_brief(n) for n in wp_rem], "modified": [], "unchanged": []}
    for a, b in wp_pairs:
        ch = _diff_item(a, b)
        (work_packages["modified"] if ch else work_packages["unchanged"]).append(
            {"a_id": a["id"], "b_id": b["id"], "name": b.get("name"), **({"changes": ch} if ch else {})})

    # elements and assignments
    def members(phs):
        m = {}
        for p in phs:
            for g in p.get("element_ids") or []:
                m.setdefault(g, set()).add(p["id"])
        return m
    ma, mb = members(pa), members(pb)
    names_a = {p["id"]: p.get("name") for p in pa}
    names_b = {p["id"]: p.get("name") for p in pb}
    moved = []
    for g in sorted(set(ma) & set(mb)):
        tr = {a2b.get(x, "unmatched:" + x) for x in ma[g]}
        if tr != mb[g]:
            moved.append({"global_id": g, "from": sorted(names_a[x] for x in ma[g]), "to": sorted(names_b[x] for x in mb[g])})
    el_added, el_removed = sorted(set(mb) - set(ma)), sorted(set(ma) - set(mb))
    if moved:
        membership_changed = True

    # activities
    ka, kb = _by_key(gen_a), _by_key(gen_b)
    act_added, act_removed = sorted(set(kb) - set(ka)), sorted(set(ka) - set(kb))
    common = sorted(set(ka) & set(kb))
    qchg, rchg, qual = [], [], []
    for k in common:
        qa, qb = ka[k].get("quantity"), kb[k].get("quantity")
        if _norm(qa) != _norm(qb):
            va = (qa or {}).get("value")
            vb = (qb or {}).get("value")
            same_unit = (qa or {}).get("unit") == (qb or {}).get("unit")
            if va is not None and vb is not None and same_unit and abs(va - vb) <= 1e-9:
                pass
            else:
                qchg.append({"key": k, "unit": (qb or qa or {}).get("unit"), "a": va, "b": vb,
                             "delta": (vb - va) if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and same_unit else None})
        ra = {"required_resources": ka[k].get("required_resources"), "required_inputs": ka[k].get("required_inputs")}
        rb = {"required_resources": kb[k].get("required_resources"), "required_inputs": kb[k].get("required_inputs")}
        if _norm(ra) != _norm(rb):
            rchg.append({"key": k, "a": ra, "b": rb})
        if ka[k].get("qualification_status") != kb[k].get("qualification_status"):
            qual.append({"key": k, "a": ka[k].get("qualification_status"), "b": kb[k].get("qualification_status")})
    ra_, rb_ = gen_a.get("readiness") or {}, gen_b.get("readiness") or {}
    readiness = {"added": sorted(set(rb_) - set(ra_)), "removed": sorted(set(ra_) - set(rb_)),
                 "changed": [{"key": k, "a": ra_[k], "b": rb_[k]} for k in sorted(set(ra_) & set(rb_)) if _norm(ra_[k]) != _norm(rb_[k])]}

    # dependencies
    def dkeys(g):
        kk = {a["id"]: activity_key(a) for a in g.get("activities", [])}
        return {(kk.get(e["predecessor"], e["predecessor"]), kk.get(e["successor"], e["successor"]), e["kind"]): e
                for e in (g.get("dependencies") or {}).get("edges", [])}
    da, db = dkeys(gen_a), dkeys(gen_b)
    dep = {"added": [list(k) for k in sorted(set(db) - set(da))], "removed": [list(k) for k in sorted(set(da) - set(db))],
           "changed": [{"key": list(k), "a": {"status": da[k]["status"], "rule_id": da[k]["rule_id"]},
                        "b": {"status": db[k]["status"], "rule_id": db[k]["rule_id"]}}
                       for k in sorted(set(da) & set(db)) if (da[k]["status"], da[k]["rule_id"]) != (db[k]["status"], db[k]["rule_id"])]}

    geometry_changed = bool(qchg or el_added or el_removed)
    structure_changed = membership_changed
    st = [f"phases: {len(ph['added'])} added, {len(ph['removed'])} removed, {len(ph['modified'])} modified, {len(ph['unchanged'])} unchanged.",
          f"elements: {len(el_added)} added, {len(el_removed)} removed, {len(moved)} moved between phases.",
          f"activities: {len(act_added)} added, {len(act_removed)} removed; {len(qchg)} geometry-derived quantity changes.",
          f"dependencies: {len(dep['added'])} added, {len(dep['removed'])} removed, {len(dep['changed'])} changed status/rule."]
    if geometry_changed and not structure_changed:
        expl = ("Geometry-derived quantities changed but the phase structure did not: the same phases contain the same elements; "
                "only quantities (and any dependent estimates) are affected.")
    elif structure_changed:
        expl = "The phase structure changed (phases added/removed or element membership changed)."
    else:
        expl = "No geometric or structural change detected between the two generations."
    st.append(expl)
    return {"phases": ph, "work_packages": work_packages,
            "elements": {"added": el_added, "removed": el_removed, "moved": moved},
            "activities": {"added": act_added, "removed": act_removed},
            "quantity_changes": qchg, "dependency_changes": dep, "resource_requirement_changes": rchg,
            "readiness_changes": readiness, "qualification_changes": qual,
            "summary": {"phase_structure_changed": structure_changed, "geometry_changed": geometry_changed,
                        "explanation": expl, "statements": st, "untimed": True,
                        "scope": "hypothetical_fixture_only", "real_project_eligible": False}}
