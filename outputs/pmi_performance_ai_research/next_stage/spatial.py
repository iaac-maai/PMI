"""Fixture-only geometric feature, contact and revision extraction."""
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, product
import json
import math

import ifcopenshell
import ifcopenshell.geom
from ifcopenshell.util import shape, unit


VERSION = "pmi.box-geometry/1"
TOLERANCE = 1e-6
CLASSES = ("IfcColumn", "IfcBeam", "IfcSlab", "IfcFooting", "IfcWall")


@dataclass(frozen=True)
class Box:
    guid: str
    category: str
    label: str
    low: tuple[float, ...]
    high: tuple[float, ...]
    volume: float


@dataclass(frozen=True)
class Geometry:
    digest: str
    ifc_project: str
    boxes: tuple[Box, ...]
    unsupported: tuple[str, ...]


def extract(raw):
    digest = sha256(raw).hexdigest()
    model = ifcopenshell.file.from_string(raw.decode("utf-8-sig"))
    projects = model.by_type("IfcProject")
    if len(projects) != 1 or not projects[0].GlobalId:
        raise ValueError("one explicit IFC project identity is required")
    # Geometry kernel returns SI world coordinates. Scope this prototype to metre input.
    units = projects[0].UnitsInContext
    has_length_unit = units is not None and sum(u.UnitType == "LENGTHUNIT" for u in units.Units
                                                if hasattr(u, "UnitType")) == 1
    if not has_length_unit or not math.isclose(unit.calculate_unit_scale(model), 1.0, rel_tol=0, abs_tol=1e-12):
        raise ValueError("fixture prototype supports metre units only")
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    boxes, unsupported, seen = [], [], set()
    for element in model.by_type("IfcElement"):
        guid = element.GlobalId
        if not guid or guid in seen:
            raise ValueError("element identity is missing or ambiguous")
        seen.add(guid)
        if element.is_a() not in CLASSES or not element.Representation:
            unsupported.append(guid)
            continue
        try:
            geometry = ifcopenshell.geom.create_shape(settings, element)
        except RuntimeError:
            unsupported.append(guid)
            continue
        vertices = shape.get_vertices(geometry.geometry)
        if len(vertices) != 8:
            unsupported.append(guid)
            continue
        low = tuple(round(float(v), 8) for v in vertices.min(axis=0))
        high = tuple(round(float(v), 8) for v in vertices.max(axis=0))
        corners = set(product(*zip(low, high)))
        if {tuple(round(float(v), 8) for v in point) for point in vertices} != corners:
            unsupported.append(guid)
            continue
        volume = round(abs(float(shape.get_volume(geometry.geometry))), 8)
        expected = math.prod(b - a for a, b in zip(low, high))
        if (min(b - a for a, b in zip(low, high)) <= TOLERANCE
                or not math.isclose(volume, expected, abs_tol=1e-8, rel_tol=1e-7)):
            unsupported.append(guid)
            continue
        boxes.append(Box(guid, element.is_a(), element.Name or "", low, high, volume))
    return Geometry(digest, projects[0].GlobalId, tuple(sorted(boxes, key=lambda x: x.guid)),
                    tuple(sorted(unsupported)))


def contact(left, right, tolerance=TOLERANCE):
    if left.guid > right.guid:
        left, right = right, left
    for axis in range(3):
        if not (abs(left.high[axis] - right.low[axis]) < tolerance
                or abs(right.high[axis] - left.low[axis]) < tolerance):
            continue
        spans = [min(left.high[k], right.high[k]) - max(left.low[k], right.low[k])
                 for k in range(3) if k != axis]
        if min(spans) > tolerance:
            return left.guid, right.guid, axis, round(math.prod(spans), 9)
    return None


def all_pairs(boxes):
    return frozenset(edge for a, b in combinations(boxes, 2) if (edge := contact(a, b)) is not None)


def spatial_pairs(boxes, changed=None):
    """Conservative sweep and prune, with exact shared face refinement."""
    ordered = sorted(boxes, key=lambda b: (b.low[0], b.guid))
    active = []
    results = set()
    for box in ordered:
        active = [a for a in active if a.high[0] + TOLERANCE >= box.low[0]]
        for candidate in active:
            if changed is not None and candidate.guid not in changed and box.guid not in changed:
                continue
            if any(candidate.high[k] + TOLERANCE < box.low[k] or box.high[k] + TOLERANCE < candidate.low[k]
                   for k in (1, 2)):
                continue
            edge = contact(candidate, box)
            if edge:
                results.add(edge)
        active.append(box)
    return frozenset(results)


def compare(old, new, old_contacts, *, same_scope):
    if not same_scope or old.ifc_project != new.ifc_project:
        raise ValueError("revision pair is outside the authorized project namespace")
    if old.unsupported or new.unsupported:
        raise ValueError("partial geometry requires full qualified coverage before incremental reuse")
    a = {b.guid: b for b in old.boxes}
    b = {b.guid: b for b in new.boxes}
    removed = a.keys() - b.keys()
    added = b.keys() - a.keys()
    common = a.keys() & b.keys()
    dimensions = {k for k in common if (a[k].low, a[k].high) != (b[k].low, b[k].high)}
    metadata = {k for k in common if (a[k].category, a[k].label) != (b[k].category, b[k].label)}
    invalid = added | removed | dimensions
    retained = frozenset(edge for edge in old_contacts if edge[0] not in invalid and edge[1] not in invalid)
    updated = retained | spatial_pairs(new.boxes, invalid)
    return {"added": added, "removed": removed, "geometry_changed": dimensions,
            "metadata_changed": metadata, "contacts": updated,
            "reused_edges": len(retained), "structural_affected": invalid | metadata}


def features(geometry):
    """Submission-time measurements. No conversion to unrelated MLP descriptors."""
    return {
        "scope": "hypothetical_fixture_only",
        "real_project_eligible": False,
        "geometry_sha256": geometry.digest,
        "coverage": "partial" if geometry.unsupported else "supported_box_subset_complete",
        "elements": len(geometry.boxes),
        "supported_volume_m3": round(sum(b.volume for b in geometry.boxes), 8),
        "class_counts": {cls: sum(b.category == cls for b in geometry.boxes) for cls in CLASSES},
        "unsupported_elements": len(geometry.unsupported),
        "prediction": {"status": "unavailable", "value": None,
                       "reason": "no qualified mapping from IFC features to registered model descriptors"},
    }


def cache_bytes(geometry):
    """Canonical output snapshot for equivalence and content verification."""
    from dataclasses import asdict
    return json.dumps(asdict(geometry), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def contact_graph(boxes, edges, *, previous=None, affected=None):
    """Rebuild adjacency only where this contact graph's endpoint payloads changed."""
    if (previous is None) != (affected is None):
        raise ValueError("reuse requires an explicit invalidation set")
    current = {b.guid: b for b in boxes}
    reused = dict(previous or {})
    rebuild = current.keys() if affected is None else current.keys() & affected
    result = {key: reused[key] for key in current.keys() - rebuild}
    incident = {key: [] for key in rebuild}
    for a, b, axis, area in edges:
        if a in incident:
            incident[a].append((b, axis, area))
        if b in incident:
            incident[b].append((a, axis, area))
    for key in rebuild:
        result[key] = (current[key], tuple(sorted(incident[key])))
    return result
