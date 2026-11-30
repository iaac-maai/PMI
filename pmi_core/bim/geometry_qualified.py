"""Qualified closed-polyhedron volume for planar-faced IFC Body items (T09 Phase 1, proposal sections 4, 5.1-5.5).

A new, separate entry point: ``pmi_core.bim.geometry`` and the frozen R0 path are not changed and do not import
this module. The output basis ``qualified_closed_polyhedron_volume`` is distinct from
``represented_body_volume``, so no existing consumer can pick the value up silently.

Method (fail closed; one refusal code per check, first failure wins, in this order):

1. ``finite_valid_indices``          finite coordinates, (n, 3) / (m, 3) arrays, valid distinct indices
2. ``no_near_duplicate_vertices``    exact duplicates are welded; 0 < distance <= eps_len refuses
3. ``closed_oriented_edge_manifold`` every directed edge once, its reverse once
4. ``vertex_manifold``               every vertex link is one cycle
5. ``one_shell_genus_0``             all vertices used, one connected shell, V - E + F = 2 (genus 0 only)
6. ``no_degenerate_triangle``        min triangle height > eps_len and the relative area floor of geometry.py
7. ``outward_orientation``           signed volume > 0 (above the measurability floor of geometry.py)
8. ``no_self_intersection``          rule C on triangle pairs (see ``_self_intersections``)

The volume is the divergence-theorem volume (valid for non-convex closed polyhedra), computed with exactly the
weld and formula of ``geometry._volume`` so that convex parity is bit-for-bit.

Domain: ``IfcExtrudedAreaSolid`` with a rectangle or polyline profile, ``IfcFacetedBrep``,
``IfcTriangulatedFaceSet`` and ``IfcPolygonalFaceSet``. Curved profiles and surfaces are refused with
``CURVED_GEOMETRY_NOT_QUALIFIED``. Preconditions (refused with ``PRECONDITION_*``): one project length unit,
a rigid placement, max |world coordinate| <= 1e4 m, a declared context ``Precision`` <= 1e-4 m.

eps_len (default 1e-6 m) is a computational tolerance, NOT AP-TOL, has no engineering meaning and is not an
approval. Outputs are ``hypothetical_fixture_only`` and ``real_project_eligible: false``.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import hashlib
from pathlib import Path

import numpy as np

from pmi_core.bim import _geom_cells as gc
from pmi_core.bim.quantities import _factor
from pmi_core.schemas.bim import GeometryAssessment, QuantityRecord, stable_id

MODULE_VERSION = "pmi-geometry-qualified-0.1.0"
BASIS = "qualified_closed_polyhedron_volume"
EPS_L = 1e-6
SCOPE = "hypothetical_fixture_only"
MAX_ABS_COORDINATE_M = 1e4
MAX_DECLARED_PRECISION_M = 1e-4
TOLERANCE_LABEL = ("computational tolerance, not AP-TOL; no engineering meaning; not an engineering approval")
RULE_C_TEXT = ("rule C: a signed offset s computed in float64 from the built coordinates is exactly 0 if "
               "|s| <= eps_len")

CHECK_ORDER = ("finite_valid_indices", "no_near_duplicate_vertices", "closed_oriented_edge_manifold",
               "vertex_manifold", "one_shell_genus_0", "no_degenerate_triangle", "outward_orientation",
               "no_self_intersection")
REFUSAL_CODES = ("OPEN_OR_NONMANIFOLD_EDGE", "NONMANIFOLD_VERTEX", "NOT_ONE_SHELL", "NEAR_DUPLICATE_VERTEX",
                 "DEGENERATE_TRIANGLE", "INWARD_ORIENTATION", "SELF_INTERSECTION",
                 "CURVED_GEOMETRY_NOT_QUALIFIED", "CELL_BUDGET_EXCEEDED")
CHECK_CODE = {
    "no_near_duplicate_vertices": "NEAR_DUPLICATE_VERTEX",
    "closed_oriented_edge_manifold": "OPEN_OR_NONMANIFOLD_EDGE",
    "vertex_manifold": "NONMANIFOLD_VERTEX",
    "one_shell_genus_0": "NOT_ONE_SHELL",
    "no_degenerate_triangle": "DEGENERATE_TRIANGLE",
    "outward_orientation": "INWARD_ORIENTATION",
    "no_self_intersection": "SELF_INTERSECTION",
}
PRECONDITION_CODES = ("PRECONDITION_LENGTH_UNIT", "PRECONDITION_RIGID_PLACEMENT",
                      "PRECONDITION_COORDINATE_EXTENT", "PRECONDITION_DECLARED_PRECISION")
_RELATIVE_AREA_FLOOR = 1e-14     # geometry.py: |cross| <= scale^2 * 1e-14 is degenerate
_RELATIVE_VOLUME_FLOOR = 1e-14   # geometry.py: |signed volume| <= scale^3 * 1e-14 is not measurable


@dataclass(frozen=True)
class QualificationResult:
    qualified: bool
    refusal_code: str | None
    qualified_volume_m3: float | None
    checks: dict = field(default_factory=dict)
    diagnostics: dict = field(default_factory=dict)


@dataclass(frozen=True)
class QualifiedMesh:
    """A welded mesh with its qualification (internal; used by ``solid_intersection``)."""
    result: QualificationResult
    vertices: np.ndarray | None
    faces: np.ndarray | None


def tolerance_block(eps_len=EPS_L):
    return {
        "eps_len_m": float(eps_len),
        "rule": "C",
        "rule_text": RULE_C_TEXT,
        "tau_v": "eps_len x largest face area of the rule-C bbox-overlap box; reported consistency value only, "
                 "never a gate",
        "preconditions": {
            "length_units": "exactly one project length unit",
            "placement": "rigid (orthonormal, det +1)",
            "max_abs_coordinate_m": MAX_ABS_COORDINATE_M,
            "max_declared_precision_m": MAX_DECLARED_PRECISION_M,
        },
        "label": TOLERANCE_LABEL,
    }


# ----------------------------------------------------------------------------- mesh qualification
def qualify_closed_polyhedron(vertices, faces, *, eps_len=EPS_L):
    """Qualify one closed triangle mesh (SI metres). Returns a ``QualificationResult``; never raises on bad
    geometry. The inputs are not modified."""
    return qualify_mesh(vertices, faces, eps_len=eps_len).result


def qualify_mesh(vertices, faces, *, eps_len=EPS_L):
    eps = float(eps_len)
    checks = {key: None for key in CHECK_ORDER}
    diag = {"eps_len_m": eps}

    def finish(welded_v=None, welded_f=None, volume=None):
        failed = next((key for key in CHECK_ORDER if checks[key] is False), None)
        if failed is None and all(checks[key] is True for key in CHECK_ORDER):
            return QualifiedMesh(QualificationResult(True, None, volume, dict(checks), diag), welded_v, welded_f)
        code = diag.get("finite_valid_indices_code") if failed == "finite_valid_indices" else CHECK_CODE.get(failed)
        return QualifiedMesh(QualificationResult(False, code or "OPEN_OR_NONMANIFOLD_EDGE", None, dict(checks), diag),
                             welded_v, welded_f)

    # 1 finite, well-formed arrays and valid indices
    problem = None
    try:
        v = np.array(vertices, dtype=float, copy=True)
        f_raw = np.array(faces, copy=True)
    except (TypeError, ValueError) as exc:
        v, f_raw, problem = None, None, ("OPEN_OR_NONMANIFOLD_EDGE", f"arrays not convertible: {exc}")
    if problem is None:
        if v.ndim != 2 or v.shape[1] != 3 or f_raw.ndim != 2 or f_raw.shape[1] != 3:
            problem = ("OPEN_OR_NONMANIFOLD_EDGE", "vertices must be (n, 3) and faces (m, 3)")
        elif len(v) < 4 or len(f_raw) < 4:
            problem = ("OPEN_OR_NONMANIFOLD_EDGE", "fewer than 4 vertices or 4 triangles")
        elif not np.issubdtype(f_raw.dtype, np.integer):
            problem = ("OPEN_OR_NONMANIFOLD_EDGE", "face indices are not integers")
        elif not np.isfinite(v).all():
            problem = ("DEGENERATE_TRIANGLE", "non-finite vertex coordinates")
        elif f_raw.min() < 0 or f_raw.max() >= len(v):
            problem = ("OPEN_OR_NONMANIFOLD_EDGE", "face index out of range")
        elif ((f_raw[:, 0] == f_raw[:, 1]) | (f_raw[:, 1] == f_raw[:, 2]) | (f_raw[:, 0] == f_raw[:, 2])).any():
            problem = ("DEGENERATE_TRIANGLE", "a face repeats a vertex index")
    if problem is not None:
        checks["finite_valid_indices"] = False
        diag["finite_valid_indices_code"], diag["finite_valid_indices_reason"] = problem
        return finish()
    checks["finite_valid_indices"] = True
    f_raw = f_raw.astype(np.int64)

    # exact-duplicate weld, exactly as geometry._volume
    u, remap = np.unique(v, axis=0, return_inverse=True)
    f = remap.reshape(-1)[f_raw]
    diag.update(n_input_vertices=int(len(v)), n_vertices=int(len(u)), n_triangles=int(len(f)))

    # 2 near duplicates (0 < distance <= eps)
    near = _near_duplicate_pairs(u, eps)
    diag["near_duplicate_vertex_pairs"] = near
    checks["no_near_duplicate_vertices"] = near == 0

    # 3 closed, consistently oriented, edge-manifold
    directed = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]])
    counts = Counter(map(tuple, directed.tolist()))
    bad_edges = sum(1 for (a, b), c in counts.items() if a == b or c != 1 or counts.get((b, a)) != 1)
    diag["bad_directed_edges"] = int(bad_edges)
    checks["closed_oriented_edge_manifold"] = bad_edges == 0

    # 6 degenerate triangles (independent of topology)
    tri = u[f]
    _, cross, length = gc.unit_normals(tri)
    longest = np.max(np.linalg.norm(tri - np.roll(tri, -1, axis=1), axis=2), axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        heights = np.where(longest > 0, length / longest, 0.0)
    scale = float(np.ptp(u, axis=0).max())
    min_height = float(heights.min())
    diag["min_triangle_height_m"] = min_height
    checks["no_degenerate_triangle"] = bool(min_height > eps and not (length <= scale ** 2 * _RELATIVE_AREA_FLOOR).any())

    if checks["closed_oriented_edge_manifold"]:
        # 4 vertex links are single cycles
        links = [dict() for _ in range(len(u))]
        for a, b, c in f.tolist():
            for centre, start, end in ((a, b, c), (b, c, a), (c, a, b)):
                links[centre][start] = end
        ok = True
        for link in links:
            if not link:
                continue                       # unused vertex: reported by the one-shell check
            first = current = next(iter(link))
            visited = set()
            while current not in visited and current in link:
                visited.add(current)
                current = link[current]
            if current != first or len(visited) != len(link):
                ok = False
                break
        checks["vertex_manifold"] = ok

        # 5 one shell, genus 0
        n_edges = len(counts) // 2
        euler = int(len(u) - n_edges + len(f))
        used = len(np.unique(f)) == len(u)
        components = _components(len(u), directed)
        diag.update(euler_characteristic=euler, all_vertices_used=bool(used), shell_components=components)
        checks["one_shell_genus_0"] = bool(used and euler == 2 and components == 1)

        # 7 outward orientation; geometry._volume's formula and centring, for parity
        points = u - u.mean(axis=0)
        triangles = points[f]
        a, b, c = triangles.transpose(1, 0, 2)
        normals = np.cross(b - a, c - a)
        signed = float(np.einsum("ij,ij->", a, normals).sum() / 6)
        diag["signed_volume_m3"] = signed if np.isfinite(signed) else None
        checks["outward_orientation"] = bool(np.isfinite(signed) and signed > scale ** 3 * _RELATIVE_VOLUME_FLOOR)

        # 8 self-intersection, only on a structurally valid, non-degenerate mesh
        if checks["vertex_manifold"] and checks["one_shell_genus_0"] and checks["no_degenerate_triangle"]:
            hits = _self_intersections(u, f, eps)
            diag["self_intersecting_triangle_pairs"] = hits
            checks["no_self_intersection"] = hits == 0
        volume = abs(signed) if np.isfinite(signed) else None
        return finish(u, f, volume)
    return finish(u, f)


def _near_duplicate_pairs(points, eps):
    if len(points) < 2:
        return 0
    try:
        from scipy.spatial import cKDTree
        pairs = cKDTree(points).query_pairs(eps, output_type="ndarray")
        if not len(pairs):
            return 0
        d = np.linalg.norm(points[pairs[:, 0]] - points[pairs[:, 1]], axis=1)
        return int(((d > 0) & (d <= eps)).sum())
    except ImportError:                                  # sweep fallback (exact comparison)
        lo = points - eps
        i, j = gc.aabb_pairs(lo, points + eps)
        d = np.linalg.norm(points[i] - points[j], axis=1)
        return int(((d > 0) & (d <= eps)).sum())


def _components(n, edges):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    graph = coo_matrix((np.ones(len(edges)), (edges[:, 0], edges[:, 1])), shape=(n, n))
    used = np.zeros(n, bool)
    used[edges.ravel()] = True
    count, labels = connected_components(graph, directed=False)
    return int(len(np.unique(labels[used])))


def _self_intersections(v, f, eps):
    """Count triangle pairs that violate rule C on one closed shell.

    * no shared vertex: the triangles must be more than eps apart (exact triangle-triangle distance);
    * one shared vertex: the edge of each triangle opposite the shared vertex must be more than eps from the
      other triangle (any crossing of two triangles sharing a vertex ends on such an edge);
    * one shared edge: a fold-back (the other apex within eps of the plane, normals opposed) is refused.
    Candidates come from an AABB sort-and-sweep padded by eps, so the cost is near-linear for sparse meshes."""
    tri = v[f]
    unit = gc.unit_normals(tri)[0]
    i, j = gc.aabb_pairs(tri.min(axis=1), tri.max(axis=1), pad=eps)
    if not len(i):
        return 0
    eq = f[i][:, :, None] == f[j][:, None, :]
    shared = eq.sum(axis=(1, 2))
    hits = 0
    m0 = shared == 0
    if m0.any():
        d = gc.triangle_triangle_distance(tri[i[m0]], tri[j[m0]], unit[i[m0]], unit[j[m0]])
        hits += int((d <= eps).sum())
    m1 = shared == 1
    if m1.any():
        ii, jj, e1 = i[m1], j[m1], eq[m1]
        pi = np.argmax(e1.any(axis=2), axis=1)
        pj = np.argmax(e1.any(axis=1), axis=1)
        rows = np.arange(len(ii))
        ti, tj = tri[ii], tri[jj]
        d_i = gc.segment_triangle_distance(ti[rows, (pi + 1) % 3], ti[rows, (pi + 2) % 3], tj, unit[jj])
        d_j = gc.segment_triangle_distance(tj[rows, (pj + 1) % 3], tj[rows, (pj + 2) % 3], ti, unit[ii])
        hits += int(((d_i <= eps) | (d_j <= eps)).sum())
    m2 = shared == 2
    if m2.any():
        ii, jj, e2 = i[m2], j[m2], eq[m2]
        oj = np.argmin(e2.any(axis=1), axis=1)
        apex = tri[jj][np.arange(len(jj)), oj]
        offset = np.einsum("ij,ij->i", apex - tri[ii][:, 0], unit[ii])
        opposed = np.einsum("ij,ij->i", unit[ii], unit[jj]) < 0
        hits += int(((np.abs(offset) <= eps) & opposed).sum())
    return hits


# ----------------------------------------------------------------------------- IFC entry points
_CURVED_ITEMS = ("IfcAdvancedBrep", "IfcSweptDiskSolid", "IfcRevolvedAreaSolid", "IfcSurfaceCurveSweptAreaSolid",
                 "IfcFixedReferenceSweptAreaSolid", "IfcDirectrixCurveSweptAreaSolid", "IfcSphere",
                 "IfcRightCircularCone", "IfcRightCircularCylinder", "IfcExtrudedAreaSolidTapered",
                 "IfcRevolvedAreaSolidTapered", "IfcSectionedSolid", "IfcSectionedSolidHorizontal")
_CURVED_PROFILES = ("IfcCircleProfileDef", "IfcCircleHollowProfileDef", "IfcEllipseProfileDef",
                    "IfcRoundedRectangleProfileDef")
_LINEAR_CURVES = ("IfcPolyline", "IfcLine")


class _Refusal(Exception):
    def __init__(self, status, code, detail):
        super().__init__(f"{code}: {detail}" if code else detail)
        self.status, self.code, self.detail = status, code, detail


def _curve_is_linear(curve):
    if curve is None:
        return False
    kind = curve.is_a()
    if kind in _LINEAR_CURVES:
        return True
    if kind == "IfcIndexedPolyCurve":
        return all(segment.is_a("IfcLineIndex") for segment in (curve.Segments or ()))
    if curve.is_a("IfcCompositeCurve"):
        return all(_curve_is_linear(segment.ParentCurve) for segment in (curve.Segments or ()))
    return False


def _check_planar_domain(item):
    """Raise ``_Refusal`` unless ``item`` is in the planar-faced domain of section 5.2."""
    kind = item.is_a()
    if any(item.is_a(name) for name in _CURVED_ITEMS):
        raise _Refusal("refused", "CURVED_GEOMETRY_NOT_QUALIFIED", f"{kind} has curved or ruled surfaces")
    if kind == "IfcExtrudedAreaSolid":
        profile = item.SweptArea
        pkind = profile.is_a()
        attributes = profile.get_info(include_identifier=False, recursive=False)
        if pkind in _CURVED_PROFILES or any("Radius" in name and value for name, value in attributes.items()):
            raise _Refusal("refused", "CURVED_GEOMETRY_NOT_QUALIFIED", f"profile {pkind} is curved")
        if pkind == "IfcRectangleProfileDef":
            return
        if pkind in ("IfcArbitraryClosedProfileDef", "IfcArbitraryProfileDefWithVoids"):
            curves = [profile.OuterCurve] + list(getattr(profile, "InnerCurves", None) or ())
            if all(_curve_is_linear(curve) for curve in curves):
                return
            raise _Refusal("refused", "CURVED_GEOMETRY_NOT_QUALIFIED", f"profile {pkind} has a non-linear curve")
        raise _Refusal("unsupported", None, f"profile {pkind} is outside the qualified planar domain")
    if item.is_a("IfcFacetedBrep") or kind in ("IfcTriangulatedFaceSet", "IfcPolygonalFaceSet"):
        if getattr(item, "Closed", None) is False:
            raise _Refusal("invalid", None, "Source declares an open mesh.")
        return
    raise _Refusal("unsupported", None, f"{kind} is outside the qualified planar domain")


def _declared_precision(context):
    while context is not None and context.is_a("IfcGeometricRepresentationSubContext"):
        context = context.ParentContext
    return getattr(context, "Precision", None) if context is not None else None


def _assess(entity, project, tolerance):
    """Shared body of ``extract_geometry_qualified`` and ``qualify_ifc_model``.

    Returns ``(status, code, detail, qualification, sources)``."""
    import ifcopenshell.geom
    from ifcopenshell.util.shape import get_shape_matrix

    representation = entity.Representation
    bodies = [row for row in (representation.Representations if representation else ())
              if row.RepresentationIdentifier == "Body"]
    if not bodies:
        return "missing", None, "No Body representation.", None, ()
    if len(bodies) != 1 or len(bodies[0].Items) != 1 or getattr(entity, "HasOpenings", ()):
        return "unsupported", None, "Multiple bodies, multiple items or openings.", None, ()
    body = bodies[0]
    item = body.Items[0]
    try:
        _check_planar_domain(item)
        assignment = project.UnitsInContext
        units = [u for u in (assignment.Units if assignment else ()) if getattr(u, "UnitType", None) == "LENGTHUNIT"]
        if len(units) != 1:
            raise _Refusal("refused", "PRECONDITION_LENGTH_UNIT", "geometry requires exactly one project length unit")
        try:
            factor, unit_steps = _factor(units[0], "length", "LENGTHUNIT", "METRE", 1)
        except (ValueError, RecursionError) as exc:
            raise _Refusal("refused", "PRECONDITION_LENGTH_UNIT", str(exc)) from exc
        if not np.isfinite(factor) or factor <= 0:
            raise _Refusal("refused", "PRECONDITION_LENGTH_UNIT", "invalid project length scale")
        precision = _declared_precision(body.ContextOfItems)
        if precision is None or not np.isfinite(precision) or precision * factor > MAX_DECLARED_PRECISION_M:
            raise _Refusal("refused", "PRECONDITION_DECLARED_PRECISION",
                           f"declared context Precision {precision!r} (x {factor!r} m) is missing or coarser than "
                           f"{MAX_DECLARED_PRECISION_M!r} m")
        settings = ifcopenshell.geom.settings()
        settings.set("convert-back-units", False)
        settings.set("use-world-coords", False)
        settings.set("context-ids", [body.ContextOfItems.id()])
        shape = ifcopenshell.geom.create_shape(settings, entity)
        matrix = np.asarray(get_shape_matrix(shape), float)
        axes = matrix[:3, :3]
        if (not np.isfinite(matrix).all() or not np.allclose(axes.T @ axes, np.eye(3), atol=1e-8)
                or not np.isclose(np.linalg.det(axes), 1.0, atol=1e-8)):
            raise _Refusal("refused", "PRECONDITION_RIGID_PLACEMENT", "placement is not a finite rigid transform")
        vertices = np.asarray(shape.geometry.verts, float).reshape(-1, 3)
        faces = np.asarray(shape.geometry.faces, dtype=int).reshape(-1, 3)
        world = vertices @ axes.T + matrix[:3, 3]
        if len(world) and not (np.abs(world).max() <= MAX_ABS_COORDINATE_M):
            raise _Refusal("refused", "PRECONDITION_COORDINATE_EXTENT",
                           f"max |world coordinate| exceeds {MAX_ABS_COORDINATE_M!r} m")
    except _Refusal as refusal:
        return refusal.status, refusal.code, refusal.detail, None, ()
    except (RuntimeError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as exc:
        return "invalid", None, str(exc) or type(exc).__name__, None, ()
    result = qualify_closed_polyhedron(vertices, faces, eps_len=tolerance)
    sources = (entity.id(), body.id(), item.id(), assignment.id(), *unit_steps)
    if not result.qualified:
        return "refused", result.refusal_code, _failure_detail(result), result, sources
    return "valid", None, None, result, sources


def _failure_detail(result):
    failed = [key for key in CHECK_ORDER if result.checks.get(key) is False]
    return f"failed check {failed[0] if failed else 'unknown'}"


def derivation_text(tolerance):
    return (f"Divergence-theorem volume of a qualified closed polyhedron (IFC Body tessellation, SI metres); "
            f"module {MODULE_VERSION}; eps_len={float(tolerance)!r} m ({RULE_C_TEXT}; {TOLERANCE_LABEL}); "
            f"checks passed in order: {', '.join(CHECK_ORDER)}; basis={BASIS}")


def extract_geometry_qualified(entity, record, project, evidence, *, tolerance=EPS_L):
    """New entry point beside ``geometry.extract_geometry``: returns ``(GeometryAssessment, QuantityRecord|None)``
    with basis ``qualified_closed_polyhedron_volume``."""
    status, code, detail, result, sources = _assess(entity, project, tolerance)
    if status != "valid":
        reason = f"{code}: {detail}" if code else detail
        return GeometryAssessment(record.id, status, reason), None
    key = stable_id(record.id, "geometry", "qualified_closed_polyhedron_volume")
    derivation = evidence.derive(key, derivation_text(tolerance), tuple(evidence.entity(step) for step in sources))
    return (GeometryAssessment(record.id, "valid"),
            QuantityRecord(key, (derivation,), record.id, "volume", BASIS, "geometry_qualified", "accepted",
                           result.qualified_volume_m3, "m3"))


def qualify_ifc_model(path, *, tolerance=EPS_L, include_pairs=False):
    """Read-only qualification report (``geometry_qualified.json`` content) for every IfcElement of a file.

    Rows are keyed by IFC GlobalId; no other identity is used. ``include_pairs`` adds the pairwise
    ``solid_intersection`` report on world-coordinate meshes of the qualified elements."""
    import ifcopenshell
    from pmi_core.validation.bim import Evidence

    path = Path(path)
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    model = ifcopenshell.open(str(path))
    projects = model.by_type("IfcProject")
    evidence = Evidence(stable_id("geometry-qualified", digest), f"sha256:{digest}", digest)
    elements = sorted(model.by_type("IfcElement"), key=lambda e: (e.GlobalId or "", e.id()))
    duplicates = sorted(g for g, n in Counter(e.GlobalId for e in elements).items() if n > 1)
    rows = {}
    for entity in elements:
        guid = entity.GlobalId
        if guid in duplicates or not guid:
            rows[guid or f"#missing-globalid-{entity.id()}"] = _row(entity, "refused", "DUPLICATE_OR_MISSING_GLOBALID",
                                                                     "GlobalId is duplicated or missing", None)
            continue
        if len(projects) != 1:
            rows[guid] = _row(entity, "refused", "PRECONDITION_LENGTH_UNIT", "file must contain exactly one IfcProject",
                              None)
            continue
        status, code, detail, result, _ = _assess(entity, projects[0], tolerance)
        rows[guid] = _row(entity, status, code, detail, result)
    report = {
        "report": "geometry_qualified",
        "module_version": MODULE_VERSION,
        "scope": SCOPE,
        "real_project_eligible": False,
        "source_name": path.name,
        "source_sha256": digest,
        "schema": model.schema,
        "basis": BASIS,
        "tolerance": tolerance_block(tolerance),
        "elements": rows,
        "summary": {
            "elements": len(rows),
            "qualified": sum(1 for r in rows.values() if r["qualified"]),
            "refused": sum(1 for r in rows.values() if not r["qualified"]),
            "duplicate_global_ids": duplicates,
        },
        "approvals": "none; all engineering approvals remain PENDING",
    }
    if include_pairs:
        report["pairs"] = _pair_report(model, rows, tolerance)
    return report


def _row(entity, status, code, detail, result):
    qualified = status == "valid"
    return {
        "name": entity.Name,
        "ifc_class": entity.is_a(),
        "status": status,
        "qualified": qualified,
        "refusal_code": None if qualified else code,
        "reason": None if qualified else detail,
        "qualified_volume_m3": result.qualified_volume_m3 if qualified else None,
        "basis": BASIS if qualified else None,
        "checks": dict(result.checks) if result is not None else {key: None for key in CHECK_ORDER},
    }


def _pair_report(model, rows, tolerance):
    import ifcopenshell.geom
    from pmi_core.bim import solid_intersection

    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    meshes, refused = {}, {}
    for key, row in rows.items():
        if not row["qualified"]:
            refused[key] = row["refusal_code"] or f"STATUS_{str(row['status']).upper()}"
    for entity in model.by_type("IfcElement"):
        key = entity.GlobalId
        if key in rows and key not in refused:
            try:
                shape = ifcopenshell.geom.create_shape(settings, entity)
            except RuntimeError:
                refused[key] = "WORLD_TESSELLATION_FAILED"
                continue
            meshes[key] = (np.asarray(shape.geometry.verts, float).reshape(-1, 3),
                           np.asarray(shape.geometry.faces, int).reshape(-1, 3))
    return solid_intersection.qualify_model_pairs(meshes, eps_len=tolerance, refused=refused).to_dict()
