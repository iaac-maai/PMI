"""Work breakdown structure: flat nodes plus nested tree. No duration, date or cost."""
from __future__ import annotations

import copy
from collections import defaultdict

from engine import knowledge_library as kl

QUAL = "proposed_requires_engineering_review"
PROPOSED = "proposed_requires_engineering_review"


def build_tree(nodes: list[dict]) -> dict:
    by = {n["id"]: dict(n, children=[]) for n in nodes}
    root = None
    for n in nodes:  # nodes are in deterministic DFS order
        if n["parent_id"] is None:
            root = by[n["id"]]
        else:
            by[n["parent_id"]]["children"].append(by[n["id"]])
    return root


def build_wbs(und: dict, phases: list[dict]) -> dict:
    sha = und["model"]["sha256"]
    els = {e["global_id"]: e for e in kl.usable_elements(und)}
    nodes = []

    def node(level, parent, code, name, ids, grouping, rationale, evidence, assumptions, rule, key, **extra):
        n = {"id": kl.det_id(sha, f"wbs-{level}", key), "parent_id": parent["id"] if parent else None,
             "level": level, "code": code, "name": name, "element_ids": sorted(ids), "grouping": grouping,
             "rationale": rationale, "evidence": evidence, "assumptions": assumptions,
             "qualification_status": QUAL, "source_rule": rule}
        n.update(extra)
        nodes.append(n)
        return n

    uns = list(und.get("unsupported", []))
    seen = {u["global_id"] for u in uns}
    uns += [{"global_id": e["global_id"], "ifc_class": e["ifc_class"], "name": e["name"]}
            for e in kl.excluded_elements(und) if e["global_id"] not in seen]
    pev = [f"{len(els)} supported element(s)", f"{len(phases)} phase(s)",
           f"{len(und.get('storeys', []))} declared storey(s), {len(und['levels']['lifts'])} geometric lift(s)",
           f"{len(uns)} unsupported element(s) excluded: " +
           (", ".join(sorted(f"{u['ifc_class']} {u['name']}" for u in uns)) if uns else "none")]
    root = node("project", None, "1", und["model"].get("name") or "Project", list(els), "rule",
                "Project root for the model.", pev,
                ["Reinforced-concrete cast-in-place only; unsupported elements are listed, not scheduled.",
                 "scope: hypothetical_fixture_only"], "WBS-PROJECT", "root")
    for pi, ph in enumerate(phases, 1):
        pc = f"1.{pi}"
        pgroup = "rule" if ph["category"] in ("foundation", "vertical_structure", "horizontal_structure") \
            and not ph["zone"] else PROPOSED
        pn = node("phase", root, pc, ph["name"], ph["element_ids"], pgroup,
                  f"Phase {ph['name']} ({ph['category']}) from rule {ph['source_rule']}.",
                  list(ph["evidence"]), list(ph["assumptions"]), "WBS-PHASE", ph["id"], phase_id=ph["id"])
        parent, code = pn, pc
        if ph["zone"]:
            parent = node("zone", pn, f"{pc}.1", f"Zone {ph['zone']}", ph["element_ids"], PROPOSED,
                          "Zone from plan-disconnected contact components.", [f"zone {ph['zone']}"],
                          ["Zone boundaries are inferred from contacts (hypothetical)."], "WBS-ZONE",
                          ph["id"] + "/zone", phase_id=ph["id"])
            code = f"{pc}.1"
        by_storey = defaultdict(list)
        for g in ph["element_ids"]:
            by_storey[els[g].get("storey_name") or "(no declared storey)"].append(g)
        containers = [(parent, code, ph["element_ids"])]
        if len(by_storey) > 1:
            containers = []
            for si, s in enumerate(sorted(by_storey), 1):
                sn = node("zone", parent, f"{code}.{si}", f"Declared storey {s}", by_storey[s], PROPOSED,
                          "Declared storeys differ within the phase; storey node distinguishes them (label only).",
                          [f"{len(by_storey[s])} element(s) declared in storey '{s}'"],
                          ["Declared storey is a label, not a sequencing driver."], "WBS-ZONE",
                          ph["id"] + "/storey/" + s, phase_id=ph["id"])
                containers.append((sn, f"{code}.{si}", by_storey[s]))
        for par, pcode, ids in containers:
            by_class = defaultdict(list)
            for g in ids:
                by_class[els[g]["ifc_class"]].append(g)
            for wi, cls in enumerate(sorted(by_class), 1):
                wids = by_class[cls]
                wc = f"{pcode}.{wi}"
                wp = node("work_package", par, wc,
                          f"{kl.CLASS_LABEL_PLURAL.get(cls, cls)} - cast-in-place reinforced concrete", wids,
                          "rule", f"Work package = class {cls} + construction method {kl.METHOD}.",
                          [f"{len(wids)} {cls} element(s) in phase {ph['name']}"],
                          ["Construction method cast-in-place reinforced concrete is hypothetical."],
                          "WBS-WP", f"{ph['id']}/{par['id']}/{cls}", phase_id=ph["id"], ifc_class=cls,
                          method=kl.METHOD)
                groups = defaultdict(list)
                for g in wids:
                    e = els[g]
                    d = e["dims_m"]
                    groups[(round(d["x"], 2), round(d["y"], 2), round(d["z"], 2), round(e["z_base_m"], 2))].append(g)
                for gi, k in enumerate(sorted(groups), 1):
                    gids = sorted(groups[k])
                    shorts = [els[g]["short_id"] for g in gids]
                    node("element_group", wp, f"{wc}.{gi}",
                         f"{len(gids)} x {kl.CLASS_LABEL.get(cls, cls)} {k[0]:.2f} x {k[1]:.2f} x {k[2]:.2f} m "
                         f"at z={k[3]:.2f} m: " + ", ".join(shorts[:6]) + (" ..." if len(shorts) > 6 else ""),
                         gids, "rule", "Identical class, dimensions and base elevation.",
                         [f"dims {k[0]:.2f} x {k[1]:.2f} x {k[2]:.2f} m", f"z_base {k[3]:.2f} m"],
                         ["Identical geometry groups are managed together (hypothetical)."], "WBS-GROUP",
                         f"{wp['id']}/{k}", phase_id=ph["id"])
    return {"nodes": nodes, "tree": build_tree(nodes)}


def attach_activities(wbs: dict, activities: list[dict]) -> dict:
    """Return a new wbs with activity leaves under the element group of the owning element."""
    nodes = [dict(n) for n in copy.deepcopy(wbs["nodes"]) if n["level"] != "activity"]
    group_of = {}
    for n in nodes:
        if n["level"] == "element_group":
            for g in n["element_ids"]:
                group_of[g] = n
    counters = defaultdict(int)
    acts = defaultdict(list)
    for a in activities:
        grp = group_of.get(a["element_ids"][-1])
        if grp is not None:
            acts[grp["id"]].append(a)
    out = []
    for n in nodes:
        out.append(n)
        for a in acts.get(n["id"], []) if n["level"] == "element_group" else []:
            counters[n["id"]] += 1
            out.append({"id": a["id"], "parent_id": n["id"], "level": "activity",
                        "code": f"{n['code']}.{counters[n['id']]}", "name": a["name"],
                        "element_ids": list(a["element_ids"]), "grouping": "rule",
                        "rationale": a["rationale"], "evidence": list(a.get("evidence", [])),
                        "assumptions": list(a.get("assumptions", [])),
                        "qualification_status": a["qualification_status"], "source_rule": a["source_rule"],
                        "activity_type": a["type"]})
    return {"nodes": out, "tree": build_tree(out)}
