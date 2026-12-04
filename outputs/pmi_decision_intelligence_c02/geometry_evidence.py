"""Geometry evidence read from Ahmed's three registered IFC models. Geometry only: nothing here is an approved construction quantity.

Volumes   net = IFC Qto NetVolume (checked against the solid's own box); gross = IFC PMI_ResearchIdentity.SourceBoxVolume (before overlap removal).
Contacts  positive-area face contacts computed from the solids and checked against the IfcRelConnectsElements in the same file.
Surfaces  face areas by element type, with and without the contacted parts (rule G-FW1 below). A geometric surface, not a formwork measurement."""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.element as ue

HERE = Path(__file__).resolve().parent
MODEL_DIR = HERE / "evidence_models"
MODELS = {  # digests as listed in Ahmed's SHA256SUMS.txt
    "V1": {"file": "PMI_Multistorey_V1.ifc", "sha256": "279c053900f2571efa1ccc0683e04c9e03d82f5b238309e6dd94ee826ad4d4e7", "label": "V1 baseline, three storeys"},
    "V2": {"file": "PMI_Multistorey_V2.ifc", "sha256": "ada8b3415024541c45f5cd80d2a703c60a511928dd5a1cdcaf836ec4b48d132c", "label": "V2 dimensional revision of V1"},
    "V3": {"file": "PMI_Multistorey_V3.ifc", "sha256": "e88b3d057599a0df9f2d06b6da4ff03036d482bcf343ee8b3d44a849565d5077", "label": "V3 fourth storey added to V1"},
}
COMPONENTS = {"IfcFooting": "Footings", "IfcColumn": "Columns", "IfcBeam": "Beams", "IfcSlab": "Slabs"}
SURFACE_RULE = ("G-FW1 (geometry rule, not an approved measurement): footing = four sides; column = four sides; beam = soffit and both long sides; "
                "slab = soffit and perimeter edges. 'Exposed' deducts the areas where another represented element touches that face.")
QUANTITY_NOTE = "Geometry-derived from the IFC solids. Not an approved quantity takeoff: no measurement convention has been approved, and no reinforcement is modelled."
TOL = 1e-6


class EvidenceError(Exception):
    pass


def _boxes(path):
    model = ifcopenshell.open(str(path))
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    rows = []
    for element in model.by_type("IfcElement"):
        if element.is_a() not in COMPONENTS:
            continue
        shape = ifcopenshell.geom.create_shape(settings, element)
        verts = shape.geometry.verts
        low = [min(verts[i::3]) for i in range(3)]
        high = [max(verts[i::3]) for i in range(3)]
        psets = ue.get_psets(element)
        quantity = next((v for k, v in psets.items() if k.startswith("Qto_")), {})
        identity = psets.get("PMI_ResearchIdentity", {})
        material = ue.get_material(element)
        storey = ue.get_container(element)
        net = quantity.get("NetVolume")
        box_volume = (high[0] - low[0]) * (high[1] - low[1]) * (high[2] - low[2])
        if net is None or abs(net - box_volume) > 1e-4:
            raise EvidenceError(f"{element.Name}: NetVolume does not match the represented solid.")
        rows.append({"gid": element.GlobalId, "key": element.Name, "class": element.is_a(), "type": element.PredefinedType, "storey": storey.Name if storey else None,
                     "elevation": float(storey.Elevation or 0) if storey else 0.0, "material": getattr(material, "Name", None), "low": [round(v, 6) for v in low], "high": [round(v, 6) for v in high],
                     "size_m": [round(high[i] - low[i], 4) for i in range(3)], "net_m3": round(net, 6), "gross_m3": None if identity.get("SourceBoxVolume") is None else round(identity["SourceBoxVolume"], 6)})
    declared = {frozenset((r.RelatingElement.GlobalId, r.RelatedElement.GlobalId)) for r in model.by_type("IfcRelConnectsElements")}
    return sorted(rows, key=lambda r: (r["elevation"], r["class"], r["key"])), declared


def _contacts(rows):
    """(a, b, axis, sign of the face on a, area). sign +1: a's high face touches b's low face."""
    out = []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            for axis in range(3):
                sign = 1 if abs(a["high"][axis] - b["low"][axis]) < TOL else (-1 if abs(a["low"][axis] - b["high"][axis]) < TOL else 0)
                if not sign:
                    continue
                spans = [min(a["high"][k], b["high"][k]) - max(a["low"][k], b["low"][k]) for k in range(3) if k != axis]
                if min(spans) > TOL:
                    out.append((a["gid"], b["gid"], axis, sign, spans[0] * spans[1]))
    return out


def _faces(row):
    """Formable faces under G-FW1 as (axis, sign)."""
    sx, sy = row["size_m"][0], row["size_m"][1]
    if row["class"] in ("IfcFooting", "IfcColumn"):
        return [(0, -1), (0, 1), (1, -1), (1, 1)]
    if row["class"] == "IfcBeam":
        across = 1 if sx >= sy else 0
        return [(2, -1), (across, -1), (across, 1)]
    return [(2, -1), (0, -1), (0, 1), (1, -1), (1, 1)]


def _surfaces(rows, contacts):
    touching = {}
    for a, b, axis, sign, area in contacts:
        touching[(a, axis, sign)] = touching.get((a, axis, sign), 0) + area
        touching[(b, axis, -sign)] = touching.get((b, axis, -sign), 0) + area
    for row in rows:
        gross = exposed = 0.0
        for axis, sign in _faces(row):
            spans = [row["size_m"][k] for k in range(3) if k != axis]
            area = spans[0] * spans[1]
            gross += area
            exposed += max(0.0, area - touching.get((row["gid"], axis, sign), 0.0))
        row["formable_gross_m2"] = round(gross, 4)
        row["formable_exposed_m2"] = round(exposed, 4)
        row["contact_m2"] = round(sum(v for (gid, _, _), v in touching.items() if gid == row["gid"]), 4)


def _total(rows):
    keys = ("net_m3", "gross_m3", "formable_gross_m2", "formable_exposed_m2")
    return {"elements": len(rows)} | {k: round(sum(r[k] or 0 for r in rows), 4) for k in keys}


@lru_cache(maxsize=None)
def load(version):
    spec = MODELS.get(version)
    if spec is None:
        raise EvidenceError("Unknown registered model.")
    path = MODEL_DIR / spec["file"]
    data = path.read_bytes() if path.exists() else b""
    if sha256(data).hexdigest() != spec["sha256"]:
        raise EvidenceError(f"{spec['file']} is missing or its bytes differ from Ahmed's registered digest.")
    rows, declared = _boxes(path)
    contacts = _contacts(rows)
    pairs = {frozenset((c[0], c[1])) for c in contacts}
    _surfaces(rows, contacts)
    storeys = list(dict.fromkeys(r["storey"] for r in rows))
    return {"version": version, "file": spec["file"], "sha256": spec["sha256"], "label": spec["label"], "elements": rows, "total": _total(rows),
            "by_component": {c: _total([r for r in rows if r["class"] == c]) for c in COMPONENTS},
            "by_storey": [{"storey": s, "total": _total([r for r in rows if r["storey"] == s]),
                           "by_component": {c: _total([r for r in rows if r["storey"] == s and r["class"] == c]) for c in COMPONENTS}} for s in storeys],
            "contacts": {"count": len(contacts), "area_m2": round(sum(c[4] for c in contacts), 4), "ifc_declared_pairs": len(declared), "match_ifc_relations": pairs == declared},
            "materials": sorted({r["material"] or "not assigned" for r in rows}), "surface_rule": SURFACE_RULE, "note": QUANTITY_NOTE}


def difference(a, b):
    """Element changes from model a to model b, matched by GlobalId."""
    old, new = load(a), load(b)
    first = {r["gid"]: r for r in old["elements"]}
    second = {r["gid"]: r for r in new["elements"]}
    fields = ("class", "type", "storey", "material", "size_m", "low", "high", "net_m3")
    added = [second[g] for g in second if g not in first]
    removed = [first[g] for g in first if g not in second]
    modified = []
    for gid in first.keys() & second.keys():
        x, y = first[gid], second[gid]
        changed = [f for f in fields if x[f] != y[f]]
        surface = round(y["formable_exposed_m2"] - x["formable_exposed_m2"], 4)
        if changed or surface:
            modified.append({"gid": gid, "key": y["key"], "class": y["class"], "storey": y["storey"], "changed": changed + (["formable_exposed_m2"] if surface else []),
                             "old_size_m": x["size_m"], "new_size_m": y["size_m"], "old_type": x["type"], "new_type": y["type"],
                             "net_m3_change": round(y["net_m3"] - x["net_m3"], 4), "formable_exposed_m2_change": surface})
    keys = ("elements", "net_m3", "gross_m3", "formable_gross_m2", "formable_exposed_m2")
    return {"from": a, "to": b, "added": added, "removed": removed, "modified": sorted(modified, key=lambda r: (-abs(r["net_m3_change"]), r["key"])),
            "change": {k: round(new["total"][k] - old["total"][k], 4) for k in keys},
            "by_component": {c: {k: round(new["by_component"][c][k] - old["by_component"][c][k], 4) for k in keys} for c in COMPONENTS},
            "contacts_change": {"count": new["contacts"]["count"] - old["contacts"]["count"], "area_m2": round(new["contacts"]["area_m2"] - old["contacts"]["area_m2"], 4)}}
