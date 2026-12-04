"""Data-driven phase generation (Stage 2). Phases come from elevations, classes and contacts.

Declared storeys are labels/evidence only. No duration, date or cost.
"""
from __future__ import annotations

from collections import Counter, defaultdict

from engine import knowledge_library as kl

QUAL = "proposed_requires_engineering_review"
CORE_MIN_WALLS = 3
CORE_MAX_PLAN_SHARE = 0.35
CATEGORY_ORDER = {"foundation": 0, "structural_core": 1, "vertical_structure": 2,
                  "horizontal_structure": 3, "roof_top_deck": 4}


def _f(v):
    return f"{v:.3f}"


def _classes(els):
    c = Counter(e["ifc_class"] for e in els)
    return ", ".join(f"{n} x {k}" for k, n in sorted(c.items()))


def _components(ids, contacts):
    ids = set(ids)
    adj = defaultdict(set)
    for c in contacts:
        if c["a"] in ids and c["b"] in ids:
            adj[c["a"]].add(c["b"])
            adj[c["b"]].add(c["a"])
    seen, comps = set(), []
    for g in sorted(ids):
        if g in seen:
            continue
        stack, comp = [g], []
        seen.add(g)
        while stack:
            x = stack.pop()
            comp.append(x)
            for y in sorted(adj[x]):
                if y not in seen:
                    seen.add(y)
                    stack.append(y)
        comps.append(sorted(comp))
    return comps


def _bbox(els):
    return (min(e["bbox"]["min"][0] for e in els), min(e["bbox"]["min"][1] for e in els),
            max(e["bbox"]["max"][0] for e in els), max(e["bbox"]["max"][1] for e in els))


def _area(b):
    return max(b[2] - b[0], 0.0) * max(b[3] - b[1], 0.0)


def _signature(els):
    return sorted(((e["ifc_class"], round(e["bbox"]["min"][0], 2), round(e["bbox"]["min"][1], 2),
                    round(e["bbox"]["max"][0], 2), round(e["bbox"]["max"][1], 2)) for e in els))


def _same_sig(a, b, tol):
    if len(a) != len(b):
        return False
    return all(x[0] == y[0] and all(abs(x[i] - y[i]) <= tol for i in range(1, 5)) for x, y in zip(a, b))


def generate_phases(und: dict) -> list[dict]:
    sha = und["model"]["sha256"]
    tol = und["levels"]["tolerance_m"]
    els = {e["global_id"]: e for e in kl.usable_elements(und)}
    if not els:
        return []
    storeys = {s["global_id"]: s for s in und.get("storeys", [])}
    contacts = und.get("contacts", [])
    plan_all = _bbox(list(els.values()))
    model_area = _area(plan_all)

    orig_lifts = sorted(und["levels"]["lifts"], key=lambda l: (l["z_base_m"], l["z_top_m"], l["id"]))
    orig_ids = [[g for g in l["element_ids"] if g in els] for l in orig_lifts]
    lift_of = {g: i for i, ids in enumerate(orig_ids) for g in ids}
    vertical_in_lift = set(lift_of)

    assigned = set()
    # ---- foundation
    found = {g for g, e in els.items() if e["ifc_class"] == "IfcFooting"}
    lowest_vbase = min((els[g]["z_base_m"] for g in vertical_in_lift), default=None)
    below = set()
    if und.get("foundation_present") and lowest_vbase is not None:
        below = {g for g, e in els.items() if g not in vertical_in_lift and e["ifc_class"] != "IfcFooting"
                 and e["orientation"] != "vertical" and e["z_top_m"] <= lowest_vbase + tol}
    found |= below
    assigned |= found

    # ---- structural core
    wall_ids = sorted(g for g in vertical_in_lift if els[g]["ifc_class"] == "IfcWall" and g not in assigned)
    cores = []
    # per-lift contact components, merged across lifts when their plan footprints overlap (wall stacks)
    parts = [c for c in _components(wall_ids, contacts)]
    merged = []
    for c in parts:
        b = _bbox([els[g] for g in c])
        hit = [m for m in merged if min(m["b"][2], b[2]) - max(m["b"][0], b[0]) > 0
               and min(m["b"][3], b[3]) - max(m["b"][1], b[1]) > 0]
        for m in hit:
            merged.remove(m)
        ids = sorted(set(c).union(*[m["ids"] for m in hit])) if hit else list(c)
        merged.append({"ids": set(ids), "b": _bbox([els[g] for g in ids]),
                       "maxpart": max([len(c)] + [m["maxpart"] for m in hit])})
    for m in merged:
        comp = sorted(m["ids"])
        if m["maxpart"] < CORE_MIN_WALLS:
            continue
        b = m["b"]
        share = _area(b) / model_area if model_area > 0 else 1.0
        if share <= CORE_MAX_PLAN_SHARE:
            cores.append((comp, b, share))
    cores.sort(key=lambda c: (c[1][0], c[1][1]))
    for comp, _, _ in cores:
        assigned |= set(comp)

    # ---- lifts rebuilt from the vertical elements that remain (core excluded): vertical elements whose
    # bases agree within tolerance form one lift even when their tops differ (data-driven, not declared storeys)
    rem = sorted((g for g in vertical_in_lift if g not in assigned), key=lambda g: (els[g]["z_base_m"], g))
    clusters = []
    for g in rem:
        if clusters and els[g]["z_base_m"] - clusters[-1]["z_base_m"] <= tol:
            clusters[-1]["element_ids"].append(g)
            clusters[-1]["z_top_m"] = max(clusters[-1]["z_top_m"], els[g]["z_top_m"])
        else:
            clusters.append({"z_base_m": els[g]["z_base_m"], "z_top_m": els[g]["z_top_m"], "element_ids": [g]})
    lifts = []
    for c in clusters:
        c["element_ids"].sort()
        c["id"] = kl.det_id(sha, "lift", "|".join(c["element_ids"]))
        lifts.append(c)
    lift_ids = [c["element_ids"] for c in lifts]

    # ---- levels: vertical ids per lift, horizontal ids per supporting lift
    horiz = defaultdict(list)
    stray = []
    for g, e in sorted(els.items()):
        if g in assigned or g in vertical_in_lift:
            continue
        if e["orientation"] == "vertical":
            stray.append(g)
        idx = None
        for i, l in enumerate(lifts):
            if l["z_base_m"] < e["z_top_m"] - tol:  # lift starts below the element top (overlap allowed)
                idx = i
        horiz[idx].append(g)
    verts = {i: [g for g in lift_ids[i] if g not in assigned] for i in range(len(lifts))}
    n_lifts = len(lifts)
    top = n_lifts - 1

    # ---- zones per level
    zone_of = {}  # level key -> {gid: zone label}
    zone_note = {}
    for key in sorted(set(list(verts) + list(horiz)), key=lambda k: (-1 if k is None else k)):
        members = sorted(set(verts.get(key, [])) | set(horiz.get(key, [])))
        comps = [c for c in _components(members, contacts)]
        big = [c for c in comps if len(c) >= 2]
        if len(big) >= 2:
            big.sort(key=lambda c: (_bbox([els[g] for g in c])[0], _bbox([els[g] for g in c])[1]))
            m = {}
            for n, c in enumerate(big, 1):
                for g in c:
                    m[g] = f"Z{n}"
            lone = [g for c in comps if len(c) < 2 for g in c]
            for g in lone:
                m[g] = "Z1"
            zone_of[key] = m
            zone_note[key] = (f"contact graph of level has {len(big)} plan-disconnected components "
                              f"(sizes {[len(c) for c in big]})" + (f"; {len(lone)} unconnected element(s) kept in Z1" if lone else ""))

    # ---- repeated cycles over levels with a lift
    cycle_info = {}
    if n_lifts >= 2:
        sigs = {i: _signature([els[g] for g in lift_ids[i] + horiz.get(i, [])]) for i in range(n_lifts)}
        used = set()
        for i in range(n_lifts):
            if i in used:
                continue
            grp = [j for j in range(n_lifts) if j not in used and _same_sig(sigs[i], sigs[j], tol)]
            if len(grp) >= 2:
                used |= set(grp)
                cid = kl.det_id(sha, "cycle", "|".join(sorted(g for j in grp for g in lift_ids[j])))
                for n, j in enumerate(grp, 1):
                    cycle_info[j] = {"cycle_id": cid, "repetition": n, "of": len(grp),
                                     "levels": [lifts[k]["id"] for k in grp]}

    # ---- storey/geometry disagreement evidence
    def storey_evidence(ids, kind, lift_idx=None):
        out = []
        names = sorted({els[g]["storey_name"] for g in ids if els[g].get("storey_name")})
        out.append(f"declared storeys of members: {names if names else 'none declared'}")
        if kind == "vertical" and len(names) > 1:
            out.append("STOREY/GEOMETRY DISAGREEMENT: elements of one geometric lift are declared in "
                       f"different storeys {names}")
        if kind == "vertical" and lift_idx is not None:
            for nm in names:
                other = [j for j in range(n_lifts) if j != lift_idx and
                         any(els[g].get("storey_name") == nm for g in lift_ids[j])]
                if other:
                    out.append(f"STOREY/GEOMETRY DISAGREEMENT: declared storey '{nm}' also holds elements of "
                               f"geometric lift(s) {[j + 1 for j in other]}")
            zb = min(els[g]["z_base_m"] for g in ids)
            for sid in sorted({els[g].get("storey_global_id") for g in ids if els[g].get("storey_global_id")}):
                s = storeys.get(sid)
                if s is not None and s.get("elevation_m") is not None and abs(s["elevation_m"] - zb) > tol:
                    out.append(f"STOREY/GEOMETRY DISAGREEMENT: storey '{s['name']}' elevation {_f(s['elevation_m'])} m "
                               f"vs geometric lift base {_f(zb)} m")
        if kind == "horizontal" and len(names) > 1:
            out.append(f"horizontal group spans declared storeys {names}")
        return out

    phases = []

    def add(category, name, ids, zone, purpose, rationale, evidence, assumptions, rule, extra=None):
        ids = sorted(ids)
        e = [els[g] for g in ids]
        ph = {
            "id": kl.det_id(sha, "phase", f"{category}|{zone or ''}|{'|'.join(ids)}"),
            "name": name, "category": category, "element_ids": ids,
            "storeys": sorted({x["storey_name"] for x in e if x.get("storey_name")}),
            "zone": zone, "purpose": purpose, "predecessors": [], "successors": [],
            "rationale": rationale,
            "evidence": [f"{len(ids)} element(s): {_classes(e)}",
                         f"z_base {_f(min(x['z_base_m'] for x in e))} m to z_top {_f(max(x['z_top_m'] for x in e))} m"]
                        + evidence,
            "assumptions": assumptions + ["Phase structure is a hypothetical proposal derived from geometry; "
                                          "not approved sequencing (AP-DR09 / AP-X-SEQ-01 pending)."],
            "qualification_status": QUAL, "source_rule": rule,
            "_z": min(x["z_base_m"] for x in e),
        }
        if extra:
            ph.update(extra)
        phases.append(ph)

    def split(key, ids):
        zm = zone_of.get(key)
        if not zm:
            return [(None, ids, [])]
        out = defaultdict(list)
        for g in ids:
            out[zm[g]].append(g)
        return [(z, out[z], [f"zone {z}: {zone_note[key]}"]) for z in sorted(out)]

    # foundation
    if found:
        fe = [els[g] for g in found]
        ev = [f"{sum(1 for x in fe if x['ifc_class'] == 'IfcFooting')} IfcFooting element(s) present"]
        if below:
            ev.append(f"{len(below)} non-footing element(s) wholly below the lowest vertical base "
                      f"{_f(lowest_vbase)} m (foundation_present={und.get('foundation_present')})")
        if lowest_vbase is not None:
            ev.append(f"lowest vertical base {_f(lowest_vbase)} m")
        add("foundation", "Foundation", found, None, "Cast foundation elements below the vertical structure",
            "Footing evidence exists in the model (class IfcFooting or elements wholly below the lowest vertical base).",
            ev, ["Foundation elements are assumed to be cast before the vertical structure they carry (hypothetical)."],
            "PH-FOUND")

    # core
    for n, (comp, b, share) in enumerate(cores, 1):
        ce = [els[g] for g in comp]
        spans = sorted({(orig_lifts[lift_of[g]]["z_base_m"], orig_lifts[lift_of[g]]["z_top_m"]) for g in comp})
        nm = "Structural core" if len(cores) == 1 else f"Structural core {chr(64 + n)}"
        add("structural_core", nm, comp, None, "Compact continuous wall group cast as one structural core",
            f"{len(comp)} walls are contact-connected and occupy {share * 100:.1f}% of the model plan bounding box "
            f"(limit {CORE_MAX_PLAN_SHARE * 100:.0f}%).",
            [f"wall group plan bbox x {_f(b[0])}..{_f(b[2])} m, y {_f(b[1])}..{_f(b[3])} m",
             f"core spans lift interval(s) {[(_f(a), _f(c)) for a, c in spans]}"] +
            storey_evidence(comp, "vertical", None),
            ["Core walls are assumed cast as one group irrespective of lift (hypothetical)."], "PH-CORE")

    # vertical per lift
    for i in range(n_lifts):
        if not verts[i]:
            continue
        l = lifts[i]
        nm = "Vertical structure" if n_lifts == 1 else f"Vertical structure - lift {i + 1}"
        for z, ids, zev in split(i, verts[i]):
            nm2 = nm + (f" - zone {z}" if z else "")
            ev = [f"lift {i + 1} of {n_lifts}: z {_f(l['z_base_m'])}..{_f(l['z_top_m'])} m"] + zev + \
                 storey_evidence(ids, "vertical", i)
            extra = {}
            if i in cycle_info:
                extra["cycle"] = dict(cycle_info[i])
                ev.append(f"repeated cycle: level {cycle_info[i]['repetition']} of {cycle_info[i]['of']} with "
                          "matching class multiset and plan footprint")
            add("vertical_structure", nm2, ids, z, "Cast vertical elements of one geometric lift",
                f"Vertical elements share the lift z {_f(l['z_base_m'])}..{_f(l['z_top_m'])} m.", ev,
                ["Each lift is cast in one phase (hypothetical)."], "PH-ZONE" if z else "PH-LIFT", extra)

    # horizontal per level group
    n_groups = len([k for k in horiz if horiz[k]])
    for key in sorted(horiz, key=lambda k: (-1 if k is None else k)):
        ids = horiz[key]
        if not ids:
            continue
        roof = key is not None and key == top and n_lifts >= 2
        if key is None:
            nm, cat, rule = "Ground-level horizontal structure", "horizontal_structure", "PH-DECK"
            why = "Horizontal elements lie below or without a supporting lift."
        elif roof:
            nm, cat, rule = "Roof / top deck", "roof_top_deck", "PH-ROOF"
            why = (f"Horizontal elements sit above the top lift (lift top {_f(lifts[top]['z_top_m'])} m) of a "
                   f"{n_lifts}-lift model.")
        else:
            nm = "Horizontal structure" if n_groups == 1 else f"Horizontal structure above lift {key + 1}"
            cat, rule = "horizontal_structure", "PH-DECK"
            why = f"Horizontal elements rest at or above lift {key + 1} top ({_f(lifts[key]['z_top_m'])} m)."
        decks = [d for d in und["levels"]["decks"] if set(d["element_ids"]) & set(ids)]
        for z, zids, zev in split(key, ids):
            ev = [f"{len(decks)} deck cluster(s) in this level group at z_base "
                  f"{[_f(d['z_base_m']) for d in decks]}"] + zev + storey_evidence(zids, "horizontal")
            if stray and set(stray) & set(zids):
                ev.append("vertical element(s) outside any lift were placed here: " + ", ".join(sorted(set(stray) & set(zids))))
            extra = {}
            if key in cycle_info:
                extra["cycle"] = dict(cycle_info[key])
                ev.append(f"repeated cycle: level {cycle_info[key]['repetition']} of {cycle_info[key]['of']}")
            add(cat, nm + (f" - zone {z}" if z else ""), zids, z,
                "Cast horizontal elements of one level group", why, ev,
                ["Beams and slabs of one level group are one phase; their internal order is left to dependency "
                 "inference (hypothetical)."], "PH-ZONE" if z else rule, extra)

    phases.sort(key=lambda p: (p["_z"], CATEGORY_ORDER[p["category"]], p["zone"] or "", p["name"], p["id"]))
    for p in phases:
        del p["_z"]
    return phases
