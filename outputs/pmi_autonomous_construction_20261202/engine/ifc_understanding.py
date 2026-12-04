"""Stage 1: deterministic geometric/semantic understanding of an IFC model.

Pure function ``understand(ifc_path, display_name=None) -> dict`` following
SPEC.md (schema ``pmi-ifc-understanding/1``).  Reuses ifcopenshell (importer,
geometry kernel, util.element, util.unit); nothing structural is inferred and
nothing is verified.  Scope: hypothetical_fixture_only, no timing, no cost.
"""
from __future__ import annotations

import hashlib
import os
import re
import uuid
from collections import defaultdict

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as uel
import ifcopenshell.util.unit as uunit

SCHEMA_VERSION = "pmi-ifc-understanding/1"
TOL = 0.05              # level clustering and contact proximity tolerance [m]
MIN_CONTACT_AREA = 1e-4  # [m2]
SUPPORTED_CLASSES = ("IfcColumn", "IfcBeam", "IfcSlab", "IfcFooting", "IfcWall")

# (supporting class -> supported classes) for lower->upper vertical contacts
PLAUSIBLE_SUPPORT = {
    "IfcFooting": ("IfcColumn", "IfcWall"),
    "IfcColumn": ("IfcBeam", "IfcSlab"),
    "IfcWall": ("IfcBeam", "IfcSlab"),
    "IfcBeam": ("IfcSlab",),
}

_CONCRETE_RE = re.compile(
    r"concrete|beton|hormig|b[eé]ton|\bC\d{2}\s*/\s*\d{2}\b|\bC(?:20|25|30|35|40|45|50)\b",
    re.IGNORECASE)
_STEEL_RE = re.compile(r"steel|acier|stahl|\bS(?:235|275|355|420|460)\b|\bHE[AB]\b|\bIPE\b", re.IGNORECASE)
_TIMBER_RE = re.compile(r"timber|wood|glulam|\bCLT\b|lumber|bois|holz", re.IGNORECASE)
_MASONRY_RE = re.compile(r"masonry|brick|block|mortar|stone", re.IGNORECASE)


def _r(x):
    return round(float(x), 6) + 0.0


def _uid(sha, kind, key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"pmi/{sha}/{kind}/{key}"))


# ---------------------------------------------------------------- materials
def _material_names(mat):
    """Collect names/categories/descriptions from any IfcMaterialSelect."""
    out = []
    if mat is None:
        return out

    def add(m):
        if m is None:
            return
        for attr in ("Name", "Category", "Description"):
            v = getattr(m, attr, None)
            if v:
                out.append(str(v))

    if mat.is_a("IfcMaterial"):
        add(mat)
    elif mat.is_a("IfcMaterialLayerSetUsage"):
        out += _material_names(mat.ForLayerSet)
    elif mat.is_a("IfcMaterialLayerSet"):
        add(type("N", (), {"Name": mat.LayerSetName, "Category": None, "Description": None})())
        for lyr in mat.MaterialLayers or []:
            add(lyr.Material)
    elif mat.is_a("IfcMaterialProfileSetUsage"):
        out += _material_names(mat.ForProfileSet)
    elif mat.is_a("IfcMaterialProfileSet"):
        for p in mat.MaterialProfiles or []:
            add(p.Material)
    elif mat.is_a("IfcMaterialConstituentSet"):
        for c in mat.MaterialConstituents or []:
            add(c.Material)
            if c.Name:
                out.append(str(c.Name))
    elif mat.is_a("IfcMaterialList"):
        for m in mat.Materials or []:
            add(m)
    else:
        add(mat)
    return out


def classify_material(names):
    text = " | ".join(names)
    hits = [c for c, rx in (("concrete", _CONCRETE_RE), ("steel", _STEEL_RE),
                            ("timber", _TIMBER_RE), ("masonry", _MASONRY_RE)) if rx.search(text)]
    if hits == ["concrete"]:
        return "concrete"
    if len(hits) == 1:
        return hits[0]
    return "unknown"  # none or contradictory evidence: never guessed


# ----------------------------------------------------------------- geometry
def _mesh_from_shape(shape):
    g = shape.geometry
    v = list(g.verts)
    f = list(g.faces)
    pts = [(v[i], v[i + 1], v[i + 2]) for i in range(0, len(v), 3)]
    index, verts, remap = {}, [], []
    for p in pts:
        key = (_r(p[0]), _r(p[1]), _r(p[2]))
        if key not in index:
            index[key] = len(verts)
            verts.append(list(key))
        remap.append(index[key])
    faces = []
    for i in range(0, len(f), 3):
        a, b, c = remap[f[i]], remap[f[i + 1]], remap[f[i + 2]]
        if a != b and b != c and a != c:
            faces.append([a, b, c])
    return verts, faces


def _mesh_metrics(verts, faces):
    vol6 = 0.0
    area = 0.0
    edges = defaultdict(int)
    for a, b, c in faces:
        pa, pb, pc = verts[a], verts[b], verts[c]
        vol6 += (pa[0] * (pb[1] * pc[2] - pb[2] * pc[1])
                 - pa[1] * (pb[0] * pc[2] - pb[2] * pc[0])
                 + pa[2] * (pb[0] * pc[1] - pb[1] * pc[0]))
        ux, uy, uz = pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2]
        wx, wy, wz = pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2]
        cx, cy, cz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
        area += 0.5 * (cx * cx + cy * cy + cz * cz) ** 0.5
        for e in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted(e))] += 1
    closed = bool(faces) and all(n == 2 for n in edges.values())
    return (abs(vol6) / 6.0 if closed else None), area, closed


def _orientation(cls, d):
    x, y, z = d
    if cls == "IfcColumn":
        return "vertical" if z >= max(x, y) else "other"
    if cls == "IfcWall":
        return "vertical" if z >= min(x, y) else "other"
    if cls == "IfcBeam":
        return "horizontal" if max(x, y) >= z else "other"
    if cls in ("IfcSlab", "IfcFooting"):
        return "horizontal" if z <= max(x, y) else "other"
    return "other"


def _authored_volume(el, vol_scale):
    for name, props in sorted(uel.get_psets(el, qtos_only=True).items()):
        if name.startswith("Qto_") and isinstance(props.get("NetVolume"), (int, float)):
            return _r(props["NetVolume"] * vol_scale), f"{name}.NetVolume"
    return None, None


def _cluster(items, keyfn):
    """Anchor-based clustering of (value-tuple, payload); deterministic."""
    clusters = []
    for it in sorted(items, key=lambda i: (keyfn(i), i[1])):
        k = keyfn(it)
        for c in clusters:
            if all(abs(a - b) <= TOL for a, b in zip(c["anchor"], k)):
                c["items"].append(it)
                break
        else:
            clusters.append({"anchor": k, "items": [it]})
    return clusters


# ------------------------------------------------------------------- main
def understand(ifc_path, display_name=None):
    with open(ifc_path, "rb") as fh:
        raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    f = ifcopenshell.open(ifc_path)
    diagnostics = []
    try:
        len_scale = uunit.calculate_unit_scale(f)
    except Exception as exc:  # pragma: no cover
        len_scale = 1.0
        diagnostics.append(f"unit scale not resolved ({exc}); assumed 1.0")
    try:
        vol_scale = uunit.calculate_unit_scale(f, "VOLUMEUNIT")
    except Exception:
        vol_scale = len_scale ** 3

    projects = f.by_type("IfcProject")
    model = {
        "name": display_name or os.path.basename(ifc_path), "sha256": sha, "schema": f.schema,
        "bytes": len(raw), "ifc_project_global_id": projects[0].GlobalId if projects else None,
        "unit": "m",
    }

    storeys = []
    for s in f.by_type("IfcBuildingStorey"):
        elev = getattr(s, "Elevation", None)
        storeys.append({"global_id": s.GlobalId, "name": s.Name,
                        "elevation_m": None if elev is None else _r(elev * len_scale)})
    storeys.sort(key=lambda s: (s["elevation_m"] is None, s["elevation_m"] or 0.0, s["name"] or "", s["global_id"]))

    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)

    elements, unsupported = [], []
    seen = set()
    all_products = sorted(f.by_type("IfcElement"), key=lambda e: e.GlobalId)
    for el in all_products:
        if el.is_a("IfcFeatureElement") or el.GlobalId in seen:
            continue
        seen.add(el.GlobalId)
        cls = el.is_a()
        gid, name = el.GlobalId, el.Name
        base = next((c for c in SUPPORTED_CLASSES if el.is_a(c)), None)
        if base is None:
            unsupported.append({"global_id": gid, "ifc_class": cls, "name": name,
                                "reason": f"class {cls} is outside the reinforced-concrete scope "
                                          f"({', '.join(SUPPORTED_CLASSES)})"})
            continue
        try:
            mnames = _material_names(uel.get_material(el, should_inherit=True))
        except Exception as exc:
            mnames = []
            diagnostics.append(f"{gid}: material lookup failed ({exc})")
        mnames = sorted(set(mnames))
        category = classify_material(mnames)
        if category != "concrete":
            reason = ("structural material is " + category + (f" ({'; '.join(mnames)})" if mnames else "")
                      if mnames or category != "unknown" else "no material assignment")
            if category == "unknown" and mnames:
                reason = f"material not identifiable as concrete ({'; '.join(mnames)})"
            unsupported.append({"global_id": gid, "ifc_class": cls, "name": name,
                                "reason": "non-concrete or unidentified material: " + reason})
            continue
        container = None
        try:
            container = uel.get_container(el)
        except Exception:
            pass
        if container is not None and not container.is_a("IfcBuildingStorey"):
            container_st = None
            try:
                c = container
                while c is not None and not c.is_a("IfcBuildingStorey"):
                    c = uel.get_aggregate(c)
                container_st = c
            except Exception:
                pass
            container = container_st
        auth, auth_src = _authored_volume(el, vol_scale)
        rec = {
            "global_id": gid, "ifc_class": cls, "name": name,
            "short_id": getattr(el, "Tag", None) or name,
            "orientation": "other",
            "material": {"names": mnames, "category": category, "supported": True},
            "storey_global_id": container.GlobalId if container is not None else None,
            "storey_name": container.Name if container is not None else None,
            "bbox": None, "dims_m": None, "z_base_m": None, "z_top_m": None,
            "quantities": {"net_volume_m3_authored": auth, "authored_source": auth_src,
                           "volume_m3_geometry": None, "surface_area_m2_geometry": None},
            "geometry": {"status": "failed", "triangles": 0, "mesh": None, "error": None},
            "_base": base,
        }
        try:
            if el.Representation is None:
                raise ValueError("element has no geometric representation")
            verts, faces = _mesh_from_shape(ifcopenshell.geom.create_shape(settings, el))
            if not verts or not faces:
                raise ValueError("empty mesh")
            xs, ys, zs = zip(*verts)
            mn = [min(xs), min(ys), min(zs)]
            mx = [max(xs), max(ys), max(zs)]
            dims = [_r(mx[i] - mn[i]) for i in range(3)]
            vol, area, closed = _mesh_metrics(verts, faces)
            if not closed:
                diagnostics.append(f"{gid}: mesh not closed; geometry volume not computed")
            rec.update({
                "orientation": _orientation(base, dims),
                "bbox": {"min": mn, "max": mx},
                "dims_m": {"x": dims[0], "y": dims[1], "z": dims[2]},
                "z_base_m": mn[2], "z_top_m": mx[2],
            })
            rec["quantities"]["volume_m3_geometry"] = None if vol is None else _r(vol)
            rec["quantities"]["surface_area_m2_geometry"] = _r(area)
            rec["geometry"] = {"status": "ok", "triangles": len(faces),
                               "mesh": {"vertices": verts, "faces": faces}, "error": None}
        except Exception as exc:
            msg = f"{type(exc).__name__}: {exc}"
            rec["geometry"]["error"] = msg
            diagnostics.append(f"{gid} ({cls} {name}): geometry failed: {msg}")
            unsupported.append({"global_id": gid, "ifc_class": cls, "name": name,
                                "reason": f"geometry failure: {msg} (element also listed in elements with status failed)"})
        elements.append(rec)

    def sort_key(e):
        return (e["z_base_m"] is None, e["z_base_m"] if e["z_base_m"] is not None else 0.0,
                e["ifc_class"], e["name"] or "", e["global_id"])

    elements.sort(key=sort_key)
    ok = [e for e in elements if e["geometry"]["status"] == "ok"]
    by_gid = {e["global_id"]: e for e in elements}

    # ------------------------------------------------------------- levels
    horiz = [((e["z_base_m"],), e["global_id"]) for e in ok if e["orientation"] == "horizontal"]
    vert = [((e["z_base_m"], e["z_top_m"]), e["global_id"]) for e in ok if e["orientation"] == "vertical"]

    def build(clusters, kind):
        out = []
        for c in clusters:
            gids = sorted(g for _, g in c["items"])
            out.append({"id": _uid(sha, kind, "|".join(gids)),
                        "z_base_m": min(by_gid[g]["z_base_m"] for g in gids),
                        "z_top_m": max(by_gid[g]["z_top_m"] for g in gids),
                        "element_ids": gids})
        out.sort(key=lambda l: (l["z_base_m"], l["z_top_m"], l["element_ids"]))
        return out

    decks = build(_cluster(horiz, lambda i: i[0]), "deck")
    lifts = build(_cluster(vert, lambda i: i[0]), "lift")

    footing = any(e["ifc_class"] and e["_base"] == "IfcFooting" for e in elements)
    below = False
    vlist = [e for e in ok if e["orientation"] == "vertical"]
    if vlist:
        low = min(e["z_base_m"] for e in vlist)
        below = any(e["orientation"] != "vertical" and e["z_top_m"] <= low + TOL for e in ok)
    foundation_present = bool(footing or below)

    # ----------------------------------------------------------- contacts
    contacts = []
    for i, ea in enumerate(ok):
        for eb in ok[i + 1:]:
            a, b = (ea, eb) if ea["global_id"] < eb["global_id"] else (eb, ea)
            amn, amx, bmn, bmx = a["bbox"]["min"], a["bbox"]["max"], b["bbox"]["min"], b["bbox"]["max"]
            lo = [max(amn[k], bmn[k]) for k in range(3)]
            hi = [min(amx[k], bmx[k]) for k in range(3)]
            gap = [lo[k] - hi[k] for k in range(3)]  # >0 separation, <0 overlap
            if all(g < -TOL for g in gap):
                diagnostics.append(
                    f"bbox interpenetration {a['name']} ({a['global_id']}) / {b['name']} ({b['global_id']}): "
                    f"overlap {-gap[0]:.6f} x {-gap[1]:.6f} x {-gap[2]:.6f} m (no overlap convention applied)")
            for k, axis in enumerate("xyz"):
                others = [j for j in range(3) if j != k]
                if any(gap[j] >= 0 for j in others):
                    continue  # no plan overlap on the other two axes
                area = (hi[others[0]] - lo[others[0]]) * (hi[others[1]] - lo[others[1]])
                if area <= MIN_CONTACT_AREA:
                    continue
                below_flag = None
                if abs(gap[k]) <= TOL:
                    if k == 2:
                        below_flag = abs(amx[2] - bmn[2]) <= abs(bmx[2] - amn[2])
                    how = f"bbox faces {abs(gap[k]):.6f} m apart on {axis} (<= {TOL} m)"
                elif k == 2:
                    # lower element ends inside the upper one (e.g. column through slab)
                    lower, upper = (a, b) if amn[2] < bmn[2] else (b, a)
                    if not (lower["z_base_m"] < upper["z_base_m"] - TOL
                            and upper["z_base_m"] + TOL < lower["z_top_m"] <= upper["z_top_m"] + TOL):
                        continue
                    below_flag = lower is a
                    how = (f"lower element top penetrates {-gap[2]:.6f} m into the upper element "
                           f"base (bbox interpenetration, not a flush face)")
                else:
                    continue
                contacts.append({
                    "id": _uid(sha, "contact", f"{a['global_id']}|{b['global_id']}|{axis}"),
                    "a": a["global_id"], "b": b["global_id"], "normal_axis": axis,
                    "area_m2": _r(area), "a_below_b": below_flag,
                    "kind": "vertical_contact" if k == 2 else "horizontal_contact",
                    "evidence": (f"{how}; overlap rectangle {hi[others[0]]-lo[others[0]]:.6f} x "
                                 f"{hi[others[1]]-lo[others[1]]:.6f} m from axis-aligned bounding "
                                 f"boxes (approximation for non axis-aligned elements)"),
                })
    contacts.sort(key=lambda c: (c["a"], c["b"], c["normal_axis"]))

    support = []
    for c in contacts:
        if c["kind"] != "vertical_contact" or c["a_below_b"] is None:
            continue
        lower, upper = (c["a"], c["b"]) if c["a_below_b"] else (c["b"], c["a"])
        lc, uc = by_gid[lower]["_base"], by_gid[upper]["_base"]
        if uc not in PLAUSIBLE_SUPPORT.get(lc, ()):
            continue
        if by_gid[lower]["z_top_m"] > by_gid[upper]["z_top_m"]:
            continue
        support.append({"id": _uid(sha, "support", f"{lower}|{upper}"), "supporting": lower,
                        "supported": upper, "contact_id": c["id"], "basis": "vertical_contact",
                        "verified": False, "note": "geometric contact; not verified structural support"})
    support.sort(key=lambda s: (s["supporting"], s["supported"]))

    # --------------------------------------------------------- continuity
    continuity = []
    for cls, kind in (("IfcColumn", "column_stack"), ("IfcWall", "wall_stack")):
        group = [e for e in ok if e["_base"] == cls and e["orientation"] == "vertical"]
        foot = []
        for e in group:
            foot.append(((e["bbox"]["min"][0], e["bbox"]["min"][1], e["bbox"]["max"][0], e["bbox"]["max"][1]),
                         e["global_id"]))
        for c in _cluster(foot, lambda i: i[0]):
            chain = sorted((by_gid[g] for _, g in c["items"]), key=lambda e: (e["z_base_m"], e["global_id"]))
            run = [chain[0]]
            runs = []
            for e in chain[1:]:
                if abs(e["z_base_m"] - run[-1]["z_top_m"]) <= TOL:
                    run.append(e)
                else:
                    runs.append(run)
                    run = [e]
            runs.append(run)
            for r in runs:
                if len(r) >= 2:
                    gids = [e["global_id"] for e in r]
                    continuity.append({"id": _uid(sha, kind, "|".join(sorted(gids))), "kind": kind,
                                       "element_ids": gids})
    continuity.sort(key=lambda c: (c["kind"], c["element_ids"]))

    for e in elements:
        e.pop("_base", None)
    unsupported.sort(key=lambda u: (u["ifc_class"], u["name"] or "", u["global_id"], u["reason"]))
    return {
        "schema_version": SCHEMA_VERSION, "model": model, "storeys": storeys,
        "elements": elements, "unsupported": unsupported,
        "levels": {"tolerance_m": TOL, "decks": decks, "lifts": lifts},
        "foundation_present": foundation_present, "contacts": contacts,
        "support_candidates": support, "continuity": continuity,
        "diagnostics": sorted(set(diagnostics)),
    }
