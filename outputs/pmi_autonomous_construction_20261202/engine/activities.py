"""Per-element activity selection (untimed). Never emits duration, dates or cost."""
from __future__ import annotations

from engine import knowledge_library as kl

# binding element_quantities key -> (activity types, required-input code it supplies for that element)
_BOUND_QTY = {"net_concrete": (("POUR", "CURE"), None),
              "formed_area": (("FORM", "STRIP"), "formed_area"),
              "reinforcement": (("REBAR",), "reinforcement_quantity")}
HORIZONTAL_ABOVE_GRADE_CLASSES = ("IfcBeam", "IfcSlab")


def _grade_z(und):
    els = kl.usable_elements(und)
    vert = [e["z_base_m"] for e in els if e["orientation"] == "vertical"]
    if vert:
        return min(vert)
    return min((e["z_base_m"] for e in els), default=0.0)


def _geom_quantity(e):
    q = e.get("quantities") or {}
    vg, va = q.get("volume_m3_geometry"), q.get("net_volume_m3_authored")
    if vg is not None:
        basis = "net volume from triangulated geometry; geometry-derived preview, not an engineering quantity"
        if va is not None and vg and abs(va - vg) / vg > 0.05:
            basis += f"; authored volume {va:.6f} m3 differs by more than 5 percent"
        return {"value": round(vg, 6), "unit": "m3", "basis": basis, "classification": "geometry_derived_preview"}
    if va is not None:
        return {"value": round(va, 6), "unit": "m3",
                "basis": f"authored model volume ({q.get('authored_source')}); no geometry volume available; unverified",
                "classification": "geometry_derived_preview"}
    return None


def generate_activities(und, phases, wbs, binding=None) -> list[dict]:
    sha = und["model"]["sha256"]
    els = {e["global_id"]: e for e in kl.usable_elements(und)}
    phase_of = {g: p for p in phases for g in p["element_ids"]}
    phase_idx = {p["id"]: i for i, p in enumerate(phases)}
    wp_of = {}
    for n in wbs["nodes"]:
        if n["level"] == "work_package":
            for g in n["element_ids"]:
                wp_of[g] = n["id"]
    grade = _grade_z(und)
    tol = und["levels"]["tolerance_m"]
    b = binding or None
    missing_codes = set((b or {}).get("missing_input_codes") or [])
    pin = (b or {}).get("provided_inputs") or {}
    eq = pin.get("element_quantities") or {}

    def input_status(code, gid):
        if not b or code in missing_codes:
            return "missing"
        if code in pin and code != "element_quantities":
            return "provided_hypothetical"
        if code == "crew_composition" and pin.get("workforce_declared_for_hypothetical_crew"):
            return "provided_hypothetical"
        for key, (_, supplied) in _BOUND_QTY.items():
            if supplied == code and isinstance(eq.get(gid, {}).get(key), dict):
                return "provided_hypothetical"
        return "missing"

    def bound_quantity(gid, typ):
        for key, (types, _) in _BOUND_QTY.items():
            if typ in types and isinstance(eq.get(gid, {}).get(key), dict):
                q = dict(eq[gid][key])
                out = {"value": q.get("value"), "unit": q.get("unit"),
                       "basis": f"registered binding {b.get('registered')} {b.get('revision')} element_quantities.{key}",
                       "classification": "engineering_bound"}
                out["quantity_classification"] = q.get("classification")
                out["approval_state"] = q.get("approval_state")
                return out
        return None

    def make(typ, gids, interface=None):
        t = kl.ACTIVITY_TEMPLATES[typ]
        owner = els[gids[-1]]
        ph = phase_of[owner["global_id"]]
        short = " / ".join(els[g]["short_id"] for g in gids) if interface is None else \
            f"{els[gids[0]]['short_id']} -> {els[gids[1]]['short_id']}"
        qty, ev, rat = None, [f"class {owner['ifc_class']}, z_base {owner['z_base_m']:.3f} m, phase '{ph['name']}'"], \
            f"Rule ACT-{typ}: {kl.RULES['ACT-' + typ]['description']}"
        if typ in ("POUR", "CURE"):
            qty = _geom_quantity(owner)
            if qty:
                ev.append(f"net volume {qty['value']:.6f} m3 ({qty['basis'].split(';')[0]})")
        if typ == "FORM":
            rat += " Formed area is NOT computed from geometry (net surface area is not contact area)."
        if typ in ("TEMP_SUPPORT", "TEMP_SUPPORT_REMOVE"):
            ev.append(f"z_base {owner['z_base_m']:.3f} m above grade reference {grade:.3f} m")
        if b:
            bq = bound_quantity(owner["global_id"], typ)
            if bq:
                qty = bq
                ev.append(f"quantity supplied by registered binding ({bq['quantity_classification']}, "
                          f"approval {bq['approval_state']})")
        a = {
            "id": kl.det_id(sha, "activity", f"{typ}|{'|'.join(gids)}"),
            "type": typ, "name": f"{t['verb']} {short}", "phase_id": ph["id"],
            "work_package_id": wp_of.get(owner["global_id"]),
            "element_ids": list(gids), "quantity": qty,
            "required_resources": [{"category": c, "status": "unresolved"} for c in t["resources"]],
            "required_inputs": [{"code": c, "description": kl.REQUIRED_INPUTS[c],
                                 "status": input_status(c, owner["global_id"])} for c in t["inputs"]],
            "source_rule": f"ACT-{typ}", "rationale": rat, "evidence": ev,
            "assumptions": ["Construction method cast-in-place reinforced concrete is hypothetical.",
                            "No duration, date or cost is defined; activity is an untimed preview."],
            "qualification_status": "untimed_preview", "duration": None, "schedulable": False,
            "construction_method": kl.METHOD,
        }
        if interface:
            a["interface"] = interface
        return a

    out = []
    for g, e in els.items():
        if g not in phase_of:
            continue
        types = ["FORM", "REBAR", "INSPECT", "POUR", "CURE", "RELEASE", "STRIP"]
        if e.get("embedded_items"):
            types.append("EMBED")
        if (e["ifc_class"] in HORIZONTAL_ABOVE_GRADE_CLASSES and e["orientation"] != "vertical"
                and e["z_base_m"] > grade + tol):
            types += ["TEMP_SUPPORT", "TEMP_SUPPORT_REMOVE"]
        for typ in types:
            out.append(make(typ, [g]))
    contacts = {c["id"]: c for c in und.get("contacts", [])}
    for sc in und.get("support_candidates", []):
        a, s = sc["supporting"], sc["supported"]
        if a not in phase_of or s not in phase_of or phase_of[a]["id"] == phase_of[s]["id"]:
            continue
        c = contacts.get(sc.get("contact_id"))
        iface = {"supporting": a, "supported": s, "support_candidate_id": sc["id"],
                 "contact_id": sc.get("contact_id"), "verified": False,
                 "note": "geometric contact; not verified structural support"}
        for typ in ("JOINT_PREP", "JOINT_INSPECT"):
            act = make(typ, [a, s], iface)
            act["evidence"].append(f"supporting {els[a]['short_id']} cast in phase '{phase_of[a]['name']}', supported "
                                   f"{els[s]['short_id']} in phase '{phase_of[s]['name']}'"
                                   + (f"; contact area {c['area_m2']:.4f} m2" if c else ""))
            out.append(act)
    order = {t: i for i, t in enumerate(kl.TYPE_ORDER)}
    out.sort(key=lambda a: (phase_idx[a["phase_id"]], els[a["element_ids"][-1]]["z_base_m"],
                            els[a["element_ids"][-1]]["name"], a["element_ids"][-1], order[a["type"]],
                            a["element_ids"]))
    return out
