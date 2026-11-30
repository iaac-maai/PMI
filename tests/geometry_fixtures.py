"""Deterministic fixtures and independent reference calculations for the T09 geometry acceptance tests.

This module belongs to the Phase 1 tests ``tests/test_geometry_qualified.py`` and
``tests/test_solid_intersection.py``. It defines the *contract* those tests expect from two modules that
were implemented to these tests (test-first):

``pmi_core/bim/geometry_qualified.py``
    ``qualify_closed_polyhedron(vertices, faces, *, eps_len=1e-6) -> QualificationResult``
        ``QualificationResult`` is a (frozen) dataclass with ``qualified: bool``,
        ``refusal_code: str | None``, ``qualified_volume_m3: float | None``, ``checks: dict`` and
        ``diagnostics: dict``. ``checks`` always holds the keys in ``CHECK_KEYS`` below. A value is
        ``True`` (passed), ``False`` (failed) or ``None`` (not computable because an earlier structural
        check failed). ``refusal_code`` is the code of the FIRST failing check in ``CHECK_ORDER`` (the
        order of section 4 of the T09 proposal; near duplicates are tested before closure).
    ``REFUSAL_CODES`` (tuple of the nine codes) and ``MODULE_VERSION`` (str).
    ``extract_geometry_qualified(entity, record, project, evidence, *, tolerance=1e-6)`` returns
        ``(GeometryAssessment, QuantityRecord | None)``. Status ``"valid"`` and a ``QuantityRecord`` with
        basis ``qualified_closed_polyhedron_volume`` (unit ``m3``, status ``accepted``) when qualified;
        status ``"refused"`` with ``reason`` starting with the refusal code, and ``None``, otherwise.
    ``qualify_ifc_model(path) -> dict`` with ``source_sha256`` (hash of the file bytes as stored),
        ``scope == "hypothetical_fixture_only"``, ``real_project_eligible is False``,
        ``tolerance`` (``eps_len_m``, ``rule == "C"``, ``label`` containing "not AP-TOL") and
        ``elements``: ``{IFC GlobalId: row}`` where a row has ``name``, ``ifc_class``, ``qualified``,
        ``refusal_code``, ``qualified_volume_m3`` (SI metres cubed), ``basis``, ``checks``.

``pmi_core/bim/solid_intersection.py``
    A *mesh* is a pair ``(vertices (n, 3) float64, faces (m, 3) int)`` in SI metres, world coordinates.
    ``EPS_L == 1e-6``.
    ``broad_phase(meshes, *, eps_len=1e-6)``: ``meshes`` is ``{id: mesh}``; returns the sorted list of
        candidate pairs ``(id_a, id_b)`` (``id_a < id_b``) whose AABBs overlap by ``>= -eps_len`` on every
        axis (rule C; touching pairs included).
    ``classify_pair(mesh_a, mesh_b, *, eps_len=1e-6, max_cells=20000) -> PairResult``; the operands are
        qualified internally with the same ``eps_len``. ``PairResult`` has ``classification`` (one of
        ``DISJOINT``, ``CONTACT_FACE``, ``CONTACT_EDGE_OR_POINT``, ``OVERLAP``, ``UNQUALIFIED_OPERAND``,
        ``CELL_BUDGET_EXCEEDED``), ``refused: bool`` (true for the last two), ``volume_m3`` (measured
        intersection volume, 0.0 unless OVERLAP), ``contact_area_m2`` (coplanar opposite-facing boundary
        overlap area, rule C), ``cells`` (int: leaf cells of the plane arrangement inside the clip box, inside
        both solids or not; a pair needing more than ``max_cells`` of them is refused), ``flags`` (tuple of str; ``thin_overlap_below_tau_v`` iff
        ``classification == OVERLAP`` and ``volume_m3 <= tau_v``), ``overlap_band`` (``OVERLAP_SMALL`` if
        ``volume_m3 <= 1e-3 * min(volume_a, volume_b)`` else ``OVERLAP_LARGE``; ``None`` unless OVERLAP;
        informational only), ``tau_v`` (``eps_len`` x largest face area of the rule-C bbox-overlap box;
        reported only) and ``diagnostics`` (dict).
    ``ACUTE_TIP_LIMIT``: dict with ``min_resolvable_tip_width_m`` (float), ``behaviour`` (the class returned
        for a tip that rule C cannot resolve; ``"UNRESOLVED_PENETRATION"`` since the Phase 1 closure, refused,
        fail closed; it was ``"CONTACT_EDGE_OR_POINT"`` before) and ``description`` (str). It documents the
        limitation of section 5.3 item 5.
    Phase 1 closure (appended contract): ``UNRESOLVED_PENETRATION`` (refused) is returned when no inside-both
        cell survives rule C but a vertex or edge point of one solid lies more than ``eps_len`` inside the other;
        ``PairResult.outcome`` names one of the four outcomes in ``OUTCOMES``; ``PairResult.contact_surfaces``
        lists per-plane face-contact records (plane, area, outward normal of the first operand).
    ``qualify_model_pairs(meshes, *, eps_len=1e-6, max_cells=20000) -> ModelPairsResult`` with
        ``qualified: bool`` (the gate: every pair is DISJOINT/CONTACT_*), ``pairs`` (``{(id_a, id_b):
        PairResult}`` for EVERY unordered pair, broad-phase rejects being DISJOINT with ``cells == 0``),
        ``counts`` (``{classification: n}``), ``operands`` (``{id: QualificationResult}``) and
        ``to_dict()`` (JSON-able).
    Contacts are evidence, not support: no result field or dictionary key may name support, formwork or
    dependency.

Everything built here is synthetic and labelled so; nothing is derived from a real project.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import tempfile
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EPS = 1e-6

CHECK_ORDER = ("finite_valid_indices", "no_near_duplicate_vertices", "closed_oriented_edge_manifold",
               "vertex_manifold", "one_shell_genus_0", "no_degenerate_triangle", "outward_orientation",
               "no_self_intersection")
CHECK_KEYS = CHECK_ORDER

# Registered teammate and R0 inputs (read-only; hash-checked before any test uses them).
S4_DIR = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC"
REGISTERED = {
    "S4_V1": (S4_DIR / "ifc/S4_V1_computational_IFC4.ifc",
              "f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109"),
    "S4_V2": (S4_DIR / "ifc/S4_V2_computational_IFC4.ifc",
              "bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc"),
    "S1_V1": (S4_DIR / "inputs/accepted_prototypes/S1_V1_prototype_IFC4.ifc",
              "769f9f07912f042a192e62c54703a0cd0119222c3207cbfef12dc795a8864a86"),
    "S1_V2": (S4_DIR / "inputs/accepted_prototypes/S1_V2_prototype_IFC4.ifc",
              "21e38e147b3e357fb16c790de39475ee1f5701b378c0e1341fa47e1704e59f46"),
    "R0": (ROOT / "research/implementation/stage5_2/controlled_frame.ifc",
           "8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c"),
    "SPECKLE_FRAME": (ROOT / "research/implementation/speckle_milestone/speckle_frame.ifc",
                      "d06a3a78649e0e401be7faeaf148321a317dcfb8aa11ba13211a38fc2680b467"),
}
CONTACT_REGISTER = S4_DIR / "nandini/S4_Contact_Surface_Register.csv"
PAIRWISE_REPORT = S4_DIR / "reports/S4_Pairwise_Intersection_Report.csv"


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_registered(key):
    """Return the path of a registered input after a hash check; skip (explicit reason) if absent."""
    path, digest = REGISTERED[key]
    if not path.is_file():
        raise unittest.SkipTest(f"registered input {key} absent from this checkout: {path}")
    actual = sha256_file(path)
    if actual != digest:
        raise AssertionError(f"{key} bytes differ from the registered digest: {actual} != {digest}")
    return path


# ----------------------------------------------------------------------------- meshes
def _quad_faces(q):
    return [(q[0], q[1], q[2]), (q[0], q[2], q[3])]


def grid_solid(xs, ys, zs, occupied):
    """Closed, outward-oriented triangle mesh of a union of grid cells (tensor-product grid, conforming).

    ``occupied`` is a set of ``(i, j, k)`` cells, cell (i, j, k) spanning ``xs[i]..xs[i+1]`` etc.
    Surface quads between an occupied and an empty cell become two triangles each; because the grid is a
    tensor product, neighbouring quads share complete edges (no T-junctions)."""
    grids = (xs, ys, zs)
    index, verts, faces = {}, [], []

    def vid(node):
        if node not in index:
            index[node] = len(verts)
            verts.append([grids[0][node[0]], grids[1][node[1]], grids[2][node[2]]])
        return index[node]

    for (i, j, k) in sorted(occupied):
        cell = (i, j, k)
        for axis in range(3):
            for sign in (-1, 1):
                nb = list(cell)
                nb[axis] += sign
                if tuple(nb) in occupied:
                    continue
                plane = cell[axis] + (1 if sign > 0 else 0)
                u, v = (axis + 1) % 3, (axis + 2) % 3
                corners = []
                for du, dv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    node = [0, 0, 0]
                    node[axis], node[u], node[v] = plane, cell[u] + du, cell[v] + dv
                    corners.append(vid(tuple(node)))
                if sign < 0:
                    corners.reverse()
                faces.extend(_quad_faces(corners))
    return np.array(verts, float), np.array(faces, int)


def box(lo, hi):
    return grid_solid([lo[0], hi[0]], [lo[1], hi[1]], [lo[2], hi[2]], {(0, 0, 0)})


def cube(lo, size=1.0):
    lo = np.asarray(lo, float)
    return box(lo, lo + size)


def translate(mesh, delta):
    return mesh[0] + np.asarray(delta, float), mesh[1]


def rotation_z(degrees):
    t = np.radians(degrees)
    return np.array([[np.cos(t), -np.sin(t), 0], [np.sin(t), np.cos(t), 0], [0, 0, 1.0]])


def signed_volume(mesh):
    """Independent divergence-theorem volume (no PMI code), about the vertex mean for accuracy."""
    v, f = np.asarray(mesh[0], float), np.asarray(mesh[1], int)
    p = v - v.mean(axis=0)
    a, b, c = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
    return float(np.einsum("ij,ij->", a, np.cross(b, c)) / 6.0)


def l_prism(height=0.7):
    """Non-convex L-shaped prism (footprint area 3, so volume 3 * height). Hand-built triangulation."""
    poly = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)]
    tri = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 5)]  # CCW fan from the origin corner
    n = len(poly)
    verts = [[x, y, 0.0] for x, y in poly] + [[x, y, height] for x, y in poly]
    faces = [(a, c, b) for a, b, c in tri]                      # bottom, normal -z
    faces += [(a + n, b + n, c + n) for a, b, c in tri]         # top, normal +z
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, j + n), (i, j + n, i + n)]             # side wall, outward for a CCW polygon
    return np.array(verts, float), np.array(faces, int)


def frame_prism(height=1.0):
    """Genus-1 solid: a 3 x 3 square ring with a 1 x 1 hole, extruded (volume 8 * height). Must be refused."""
    outer = [(0, 0), (3, 0), (3, 3), (0, 3)]
    inner = [(1, 1), (2, 1), (2, 2), (1, 2)]
    pts = outer + inner
    n = len(pts)
    verts = [[x, y, 0.0] for x, y in pts] + [[x, y, height] for x, y in pts]
    ring = []   # trapezoids between outer edge i and inner edge i (all CCW seen from +z)
    for i in range(4):
        j = (i + 1) % 4
        ring.append((i, j, 4 + j, 4 + i))
    faces = []
    for q in ring:
        for t in _quad_faces(q):
            faces.append((t[0] + n, t[1] + n, t[2] + n))        # top, +z
            faces.append((t[0], t[2], t[1]))                    # bottom, -z
    for i in range(4):                                          # outer walls, outward
        j = (i + 1) % 4
        faces += [(i, j, j + n), (i, j + n, i + n)]
    for i in range(4):                                          # hole walls face into the hole
        j = (i + 1) % 4
        faces += [(4 + j, 4 + i, 4 + i + n), (4 + j, 4 + i + n, 4 + j + n)]
    return np.array(verts, float), np.array(faces, int)


def s4_like_column():
    """Replica of the S4 V2 column C01: 0.5 x 0.5 x 3.5 with a 0.45 x 0.45 x 0.2 notch cut from its top
    (+x, +y) corner. Non-convex, volume 0.5*0.5*3.5 - 0.45*0.45*0.2 = 0.8345 (FIXTURE built here, not the file)."""
    xs, ys, zs = [-0.25, -0.2, 0.25], [-0.25, -0.2, 0.25], [0.0, 3.3, 3.5]
    cells = {(i, j, k) for i in range(2) for j in range(2) for k in range(2)} - {(1, 1, 1)}
    return grid_solid(xs, ys, zs, cells)


def s4_like_slab():
    """Replica of S01: x, y in [-0.2, 6.2], z in [3.3, 3.5] (volume 8.192)."""
    return box((-0.2, -0.2, 3.3), (6.2, 6.2, 3.5))


def dented_cube():
    """M8: valid non-convex dent. Unit cube whose corner (1, 1, 1) is moved to (0.9, 0.9, 0.5)."""
    v, f = cube([0, 0, 0])
    k = int(np.argmin(np.abs(v - [1, 1, 1]).sum(axis=1)))
    v = v.copy()
    v[k] = [0.9, 0.9, 0.5]
    return v, f, k


EXACT_DENT_VOLUME = 23.0 / 30.0   # exact rational arithmetic on the dented cube (verified at authoring time)


def corner_vertex(mesh, corner):
    return int(np.argmin(np.abs(mesh[0] - np.asarray(corner, float)).sum(axis=1)))


# ----------------------------------------------------------------------------- invalid meshes
def bad_meshes():
    """Returns {name: (mesh, expected_refusal_code_or_tuple)} for the M-series (cube based, synthetic)."""
    v, f = cube([0, 0, 0])
    out = {}
    out["M1_open"] = ((v, f[:-1]), "OPEN_OR_NONMANIFOLD_EDGE")
    out["M2_flipped_triangle"] = ((v, np.vstack([f[:-1], f[-1][::-1]])), "OPEN_OR_NONMANIFOLD_EDGE")
    out["M3_inward"] = ((v, f[:, ::-1]), "INWARD_ORIENTATION")
    out["M4_two_shells"] = ((np.vstack([v, v + 5.0]), np.vstack([f, f + len(v)])), "NOT_ONE_SHELL")
    k = corner_vertex((v, f), (1, 1, 1))
    vs = v.copy(); vs[k] = [-0.5, -0.5, -0.5]
    out["M6_vertex_pulled_through"] = ((vs, f), None)   # also inward; see signed_volume in the test
    vp = v.copy(); vp[k] = [0.6, 0.6, -0.4]
    out["M7_poke"] = ((vp, f), "SELF_INTERSECTION")
    return out


def sliver_cube():
    """Valid-topology cube whose top vertex 5 is moved to within 5e-7 m of the line through vertices 4 and 6
    (all vertices >= 0.7 m apart): one triangle has height ~5e-7 <= eps, no near-duplicate vertices."""
    v, f = cube([0, 0, 0])
    k = corner_vertex((v, f), (1, 0, 1))
    v = v.copy()
    off = 5e-7 / np.sqrt(2)
    v[k] = [0.5 + off, 0.5 - off, 1.0]
    return v, f


def corner_collapsed_cube(distance=1e-9):
    """Prototype M5: the corner (1, 1, 1) collapsed to ``distance`` above the corner (1, 1, 0)."""
    v, f = cube([0, 0, 0])
    k = corner_vertex((v, f), (1, 1, 1))
    v = v.copy()
    v[k] = [1.0, 1.0, distance]
    return v, f


def two_cubes_with_near_duplicate_vertices():
    """Two cubes whose facing vertices are 5e-7 m apart: near duplicates, which must be reported before
    the shell count (section 4 order)."""
    a = cube([0, 0, 0])
    b = cube([1.0 + 5e-7, 0, 0])
    return np.vstack([a[0], b[0]]), np.vstack([a[1], b[1] + len(a[0])])


# ----------------------------------------------------------------------------- pair geometry
def acute_needle(apex_z, half_base=0.01, height=1.0):
    """Square pyramid, apex pointing down at (0, 0, apex_z); tip width at depth d is 2*d*half_base/height."""
    h = half_base
    v = np.array([[0, 0, apex_z], [-h, -h, apex_z + height], [h, -h, apex_z + height],
                  [h, h, apex_z + height], [-h, h, apex_z + height]], float)
    f = np.array([[0, 2, 1], [0, 3, 2], [0, 4, 3], [0, 1, 4], [1, 2, 3], [1, 3, 4]], int)
    return v, f


def apex_down_cube(min_z):
    """Unit cube rotated so a body diagonal is vertical, corner down; its lowest vertex is at ``min_z``
    (all three faces at ~54.7 degrees to the vertical). The tip at depth d is an orthogonal-corner pyramid
    of volume sqrt(3)/2 d^3 and width sqrt(6) d."""
    v, f = cube([-0.5, -0.5, -0.5])
    u = np.array([-1.0, -1.0, -1.0]) / np.sqrt(3.0)
    t = np.array([0.0, 0.0, -1.0])
    axis = np.cross(u, t)
    c = float(u @ t)
    kx = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    rot = np.eye(3) + kx + kx @ kx / (1.0 + c)
    v = v @ rot.T
    v = v + [0.0, 0.0, min_z - v[:, 2].min()]
    return v, f


def overlap_box_guard_trips(a, b, tol=1e-8):
    """The milestone bbox guard (engineering.py): overlap on all three axes by more than 1e-8 m."""
    return all(min(a[0][:, i].max(), b[0][:, i].max()) - max(a[0][:, i].min(), b[0][:, i].min()) > tol
               for i in range(3))


def n10_pair():
    """N10: a unit cube and a unit cube rotated 30 degrees about z, centre at (1.2, 0.5), both z in [0, 1]."""
    a = cube([0, 0, 0])
    b = cube([-0.5, -0.5, 0])
    return a, (b[0] @ rotation_z(30).T + [1.2, 0.5, 0.0], b[1])


def n10_analytic_volume():
    from shapely.geometry import Polygon
    a = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    corners = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])
    b = Polygon(corners @ rotation_z(30)[:2, :2].T + [1.2, 0.5])
    return float(a.intersection(b).area)      # both solids span z in [0, 1], so volume == area


def n11_pair():
    """N11: bounding boxes overlap, solids are disjoint (a unit cube and a 45 degree diamond ~7e-4 m away)."""
    a = cube([0, 0, 0])
    b = cube([-0.5, -0.5, 0])
    return a, (b[0] @ rotation_z(45).T + [1.0 + 0.5 * np.sqrt(2) + 1e-3 - 0.3, 1.0 + 0.3, 0.0], b[1])


# ----------------------------------------------------------------------------- boundary families (rule C)
def rule_c_sign(s, eps):
    """Rule C on a signed gap ``s`` (positive = gap, negative = overlap): -1 overlap beyond eps,
    0 coincident (|s| <= eps), +1 gap beyond eps."""
    if abs(s) <= eps:
        return 0
    return -1 if s < 0 else 1


class Case:
    """One boundary-table case: built meshes, the achieved signed gap ``s`` computed from the BUILT
    coordinates (N4: never from the nominal literal), and the class expected from s under rule C."""

    def __init__(self, family, side, factor, a, b, s, eps, expected, analytic_volume=None, analytic_area=None):
        self.family, self.side, self.factor = family, side, factor
        self.a, self.b, self.s, self.eps = a, b, s, eps
        self.expected = expected
        self.analytic_volume, self.analytic_area = analytic_volume, analytic_area

    @property
    def d_ach(self):
        return abs(self.s)

    @property
    def label(self):
        return f"{self.family}/{self.side}/{self.factor}eps/eps={self.eps:g}/s={self.s!r}"


def cube_case(side, factor, eps=EPS):
    nominal = -factor * eps if side == "overlap" else factor * eps
    a, b = cube([0, 0, 0]), cube([1.0 + nominal, 0, 0])
    s = float(b[0][:, 0].min() - a[0][:, 0].max())                    # built moved face - built fixed face
    r = rule_c_sign(s, eps)
    expected = {-1: "OVERLAP", 0: "CONTACT_FACE", 1: "DISJOINT"}[r]
    cross = float((b[0][:, 1].max() - b[0][:, 1].min()) * (b[0][:, 2].max() - b[0][:, 2].min()))
    return Case("unit_cube", side, factor, a, b, s, eps, expected,
                analytic_volume=-s * cross if r < 0 else None, analytic_area=1.0 if r == 0 else None)


def slab_case(side, factor, eps=EPS, column=None, slab=None):
    """C01/S01 slab shift. ``column``/``slab`` default to the in-code replica; the S4 V2 file meshes can be
    passed instead (same geometry, tessellated by ifcopenshell)."""
    column = column if column is not None else s4_like_column()
    slab = slab if slab is not None else s4_like_slab()
    nominal = -factor * eps if side == "overlap" else factor * eps
    b = (slab[0] + [0.0, 0.0, nominal], slab[1])
    levels = np.unique(column[0][:, 2])
    shaft_top = float(levels[np.argmin(np.abs(levels - 3.3))])         # built C01 shaft-top level
    s = float(b[0][:, 2].min() - shaft_top)                            # built S01 underside - shaft top
    r = rule_c_sign(s, eps)
    if r < 0:
        vol, area = 0.45 * 0.45 * (-s), None
    elif r == 0:
        vol, area = None, 0.2025 + 2 * 0.45 * (0.2 - abs(s))           # horizontal + two notch walls
    else:
        vol, area = None, 2 * 0.45 * (0.2 - s)                         # vertical notch walls only
    return Case("s4_slab", side, factor, column, b, s, eps, "OVERLAP" if r < 0 else "CONTACT_FACE",
                analytic_volume=vol, analytic_area=area)


def sliver_case(side, factor, eps=EPS):
    nominal = -factor * eps if side == "overlap" else factor * eps
    base = box((-3, -3, -1), (3, 3, 0.0))                              # penetrated face: z = 0, n = +z
    cube_mesh = apex_down_cube(nominal)                                # lowest vertex at z = nominal
    s = float(cube_mesh[0][:, 2].min() - 0.0)                          # signed distance of built apex
    r = rule_c_sign(s, eps)
    expected = {-1: "OVERLAP", 0: "CONTACT_EDGE_OR_POINT", 1: "DISJOINT"}[r]
    return Case("oblique_sliver", side, factor, base, cube_mesh, s, eps, expected,
                analytic_volume=float(np.sqrt(3.0) / 2.0 * abs(s) ** 3) if r < 0 else None)


def needle_case(factor=1.5, eps=EPS):
    base = box((-3, -3, -1), (3, 3, 0.0))
    needle = acute_needle(-factor * eps)
    s = float(needle[0][:, 2].min())
    width = 2.0 * (-s) * 0.01 / 1.0
    return base, needle, s, width


FAMILIES = {"unit_cube": cube_case, "s4_slab": slab_case, "oblique_sliver": sliver_case}


# ----------------------------------------------------------------------------- IFC helpers
def world_meshes(path, key="Name"):
    """{key: mesh} for every IfcElement of an IFC file, world coordinates, SI metres (ifcopenshell)."""
    import ifcopenshell
    import ifcopenshell.geom
    model = ifcopenshell.open(str(path))
    settings = ifcopenshell.geom.settings()
    settings.set("use-world-coords", True)
    out = {}
    for element in model.by_type("IfcElement"):
        shape = ifcopenshell.geom.create_shape(settings, element)
        out[getattr(element, key)] = (np.asarray(shape.geometry.verts, float).reshape(-1, 3),
                                      np.asarray(shape.geometry.faces, int).reshape(-1, 3))
    return out


def write_extrusion_ifc(path, profile, depth=3.0):
    """Write a tiny IFC4 file (metre) with one IfcColumn extruded from ``profile``:
    'rect' (0.4 x 0.6, polygonal), 'circle' (radius 0.2, CURVED), 'l_shape' (polyline L, non-convex).
    Returns the column's GlobalId. FIXTURE built in code; not derived from any project."""
    import ifcopenshell
    import ifcopenshell.guid
    f = ifcopenshell.file(schema="IFC4")
    new = f.create_entity
    pt = lambda *c: new("IfcCartesianPoint", Coordinates=[float(x) for x in c])  # noqa: E731
    metre = new("IfcSIUnit", UnitType="LENGTHUNIT", Name="METRE")
    new("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="T09 fixture project",
        UnitsInContext=new("IfcUnitAssignment", Units=[metre]))
    project = f.by_type("IfcProject")[0]
    world = new("IfcAxis2Placement3D", Location=pt(0, 0, 0))
    context = new("IfcGeometricRepresentationContext", ContextType="Model", CoordinateSpaceDimension=3,
                  Precision=1e-5, WorldCoordinateSystem=world)
    body_ctx = new("IfcGeometricRepresentationSubContext", ContextIdentifier="Body", ContextType="Model",
                   ParentContext=context, TargetView="MODEL_VIEW")
    project.RepresentationContexts = [context]
    origin2d = new("IfcAxis2Placement2D", Location=pt(0, 0))
    if profile == "rect":
        swept = new("IfcRectangleProfileDef", ProfileType="AREA", Position=origin2d, XDim=0.4, YDim=0.6)
    elif profile == "circle":
        swept = new("IfcCircleProfileDef", ProfileType="AREA", Position=origin2d, Radius=0.2)
    elif profile == "l_shape":
        poly = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2), (0, 0)]
        swept = new("IfcArbitraryClosedProfileDef", ProfileType="AREA",
                    OuterCurve=new("IfcPolyline", Points=[pt(x, y) for x, y in poly]))
    else:
        raise ValueError(profile)
    solid = new("IfcExtrudedAreaSolid", SweptArea=swept, Position=new("IfcAxis2Placement3D", Location=pt(0, 0, 0)),
                ExtrudedDirection=new("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]), Depth=float(depth))
    rep = new("IfcShapeRepresentation", ContextOfItems=body_ctx, RepresentationIdentifier="Body",
              RepresentationType="SweptSolid", Items=[solid])
    guid = ifcopenshell.guid.new()
    new("IfcColumn", GlobalId=guid, Name=f"T09 {profile}",
        ObjectPlacement=new("IfcLocalPlacement", RelativePlacement=world),
        Representation=new("IfcProductDefinitionShape", Representations=[rep]))
    f.write(str(path))
    return guid


class Scratch:
    """OpenCASCADE / CGAL cross-check: IfcBooleanResult(INTERSECTION) of two meshes rebuilt as
    IfcFacetedBreps in a fresh in-memory IFC4 model (same method as the T09 prototype, outputs/t09)."""

    def __init__(self):
        import ifcopenshell
        import ifcopenshell.api
        f = ifcopenshell.file(schema="IFC4")
        self.f = f
        ifcopenshell.api.run("root.create_entity", f, ifc_class="IfcProject", name="T09 scratch")
        ifcopenshell.api.run("unit.assign_unit", f, length={"is_metric": True, "raw": "METERS"})
        ctx = ifcopenshell.api.run("context.add_context", f, context_type="Model")
        self.body = ifcopenshell.api.run("context.add_context", f, context_type="Model", context_identifier="Body",
                                         target_view="MODEL_VIEW", parent=ctx)

    def _brep(self, mesh):
        f = self.f
        pts = [f.createIfcCartesianPoint([float(x) for x in p]) for p in mesh[0]]
        faces = [f.createIfcFace([f.createIfcFaceOuterBound(f.createIfcPolyLoop([pts[i] for i in tri]), True)])
                 for tri in mesh[1]]
        return f.createIfcFacetedBrep(f.createIfcClosedShell(faces))

    def intersection_volume(self, a, b, library="opencascade"):
        import ifcopenshell
        import ifcopenshell.geom
        import ifcopenshell.guid
        f = self.f
        item = f.createIfcBooleanResult("INTERSECTION", self._brep(a), self._brep(b))
        rep = f.createIfcShapeRepresentation(self.body, "Body", "CSG", [item])
        product = f.createIfcBuildingElementProxy(ifcopenshell.guid.new(), None, "pair")
        product.ObjectPlacement = f.createIfcLocalPlacement(
            None, f.createIfcAxis2Placement3D(f.createIfcCartesianPoint([0.0, 0.0, 0.0])))
        product.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
        settings = ifcopenshell.geom.settings()
        settings.set("use-world-coords", True)
        shape = ifcopenshell.geom.create_shape(settings, product, geometry_library=library)
        verts = np.asarray(shape.geometry.verts, float).reshape(-1, 3)
        faces = np.asarray(shape.geometry.faces, int).reshape(-1, 3)
        return abs(signed_volume((verts, faces))) if len(faces) else 0.0


def tempdir(testcase):
    holder = tempfile.TemporaryDirectory()
    testcase.addCleanup(holder.cleanup)
    return Path(holder.name)


# ----------------------------------------------------------------------------- appended (verifier V1/V2/N1)
def write_columns_ifc(path, columns, *, length_units=("METRE",), precision=1e-5):
    """Write a tiny IFC4 file with one IfcColumn per entry of ``columns`` (dicts with ``profile`` in
    {'rect', 'circle'}, optional ``location`` (x, y, z) in model units and optional ``guid``).

    ``length_units`` lists the SI LENGTHUNIT names to assign (0, 1 or 2 entries; 'METRE' or 'MILLIMETRE');
    ``precision`` is the declared context Precision (None leaves it undeclared). Returns the GlobalIds in
    order. FIXTURE built in code (precondition and identity controls); not derived from any project."""
    import ifcopenshell
    import ifcopenshell.guid
    f = ifcopenshell.file(schema="IFC4")
    new = f.create_entity
    pt = lambda *c: new("IfcCartesianPoint", Coordinates=[float(x) for x in c])  # noqa: E731
    units = []
    for name in length_units:
        prefix = "MILLI" if name == "MILLIMETRE" else None
        units.append(new("IfcSIUnit", UnitType="LENGTHUNIT", Prefix=prefix, Name="METRE"))
    new("IfcProject", GlobalId=ifcopenshell.guid.new(), Name="T09 precondition fixture",
        UnitsInContext=new("IfcUnitAssignment", Units=units) if units else None)
    project = f.by_type("IfcProject")[0]
    world = new("IfcAxis2Placement3D", Location=pt(0, 0, 0))
    context = new("IfcGeometricRepresentationContext", ContextType="Model", CoordinateSpaceDimension=3,
                  Precision=precision, WorldCoordinateSystem=world)
    body_ctx = new("IfcGeometricRepresentationSubContext", ContextIdentifier="Body", ContextType="Model",
                   ParentContext=context, TargetView="MODEL_VIEW")
    project.RepresentationContexts = [context]
    guids = []
    for column in columns:
        origin2d = new("IfcAxis2Placement2D", Location=pt(0, 0))
        if column["profile"] == "rect":
            swept = new("IfcRectangleProfileDef", ProfileType="AREA", Position=origin2d, XDim=0.4, YDim=0.6)
        elif column["profile"] == "circle":
            swept = new("IfcCircleProfileDef", ProfileType="AREA", Position=origin2d, Radius=0.2)
        else:
            raise ValueError(column["profile"])
        solid = new("IfcExtrudedAreaSolid", SweptArea=swept,
                    Position=new("IfcAxis2Placement3D", Location=pt(0, 0, 0)),
                    ExtrudedDirection=new("IfcDirection", DirectionRatios=[0.0, 0.0, 1.0]), Depth=0.7)
        rep = new("IfcShapeRepresentation", ContextOfItems=body_ctx, RepresentationIdentifier="Body",
                  RepresentationType="SweptSolid", Items=[solid])
        placement = new("IfcLocalPlacement", RelativePlacement=new(
            "IfcAxis2Placement3D", Location=pt(*column.get("location", (0.0, 0.0, 0.0)))))
        guid = column.get("guid") or ifcopenshell.guid.new()
        new("IfcColumn", GlobalId=guid, Name=f"T09 {column['profile']} {len(guids)}", ObjectPlacement=placement,
            Representation=new("IfcProductDefinitionShape", Representations=[rep]))
        guids.append(guid)
    f.write(str(path))
    return guids


def sub_tolerance_face_strip_pair(eps=EPS):
    """N1: two unit cubes whose x = 1 faces are coplanar but overlap only in a strip 0.5 eps wide (y), and whose
    y-intervals overlap by 0.5 eps (a collapsed clip axis under rule C): no face contact, boundaries touch."""
    return cube([0, 0, 0]), cube([1.0, 1.0 - 0.5 * eps, 0.0])


def exact_eps_offset_pair():
    """N1: A = [-1, 0] x [0, 1]^2, B = [1e-6, 1 + 1e-6] x [0, 1]^2: the built gap 1e-6 - 0 is exactly 1e-6 in
    float64, so rule C (|s| <= eps) makes the faces coincident."""
    return box((-1.0, 0.0, 0.0), (0.0, 1.0, 1.0)), box((1e-6, 0.0, 0.0), (1.0 + 1e-6, 1.0, 1.0))


# ----------------------------------------------------------------------------- appended (Phase 1 closure: unresolved penetration)
def rotation_x(degrees):
    t = np.radians(degrees)
    return np.array([[1.0, 0, 0], [0, np.cos(t), -np.sin(t)], [0, np.sin(t), np.cos(t)]])


def needle_pair(depth, width, tilt_deg=0.0, height=1.0):
    """Deep, narrow needle: a square pyramid (``acute_needle``) whose apex lies ``depth`` below the top face z = 0
    of the base box [-3, 3]^2 x [-1, 0], and whose section is ``width`` wide (measured across the axis) at
    ``depth`` from the apex. ``tilt_deg`` rotates the needle about the x axis through its apex (the apex stays
    the deepest point, exactly at the built depth). Returns ``(base, needle, s)`` with ``s`` the built signed
    apex offset (negative = below the face). FIXTURE built in code; not derived from any project."""
    base = box((-3, -3, -1), (3, 3, 0.0))
    needle = acute_needle(-depth, half_base=width * height / (2.0 * depth), height=height)
    if tilt_deg:
        apex = needle[0][0].copy()
        needle = (apex + (needle[0] - apex) @ rotation_x(tilt_deg).T, needle[1])
        needle[0][0] = apex
    return base, needle, float(needle[0][:, 2].min())


def ridge_wedge_pair(depth, width_at_face, length=4.0, height=1.0, plan_rotation_deg=0.0):
    """Thin sliver crossing: a triangular prism lying along x with its knife edge (ridge) pointing down at
    z = -depth, crossing the whole base box [-1, 1]^2 x [-1, 0] (ridge from x = -length/2 to +length/2, so both
    ridge vertices are outside the base). The prism is ``width_at_face`` wide at the penetrated face z = 0. No
    vertex of either solid lies inside the other; only the ridge edge penetrates. ``plan_rotation_deg`` rotates
    the prism about the vertical axis through the origin. Returns ``(base, wedge, s)`` with ``s`` the built
    ridge offset. FIXTURE built in code; not derived from any project."""
    base = box((-1, -1, -1), (1, 1, 0.0))
    half = width_at_face * height / (2.0 * depth)
    zr, zt, x0, x1 = -depth, -depth + height, -length / 2.0, length / 2.0
    v = np.array([[x0, 0.0, zr], [x0, -half, zt], [x0, half, zt],
                  [x1, 0.0, zr], [x1, -half, zt], [x1, half, zt]], float)
    f = np.array([[0, 1, 2], [3, 5, 4], [0, 3, 4], [0, 4, 1], [0, 2, 5], [0, 5, 3], [1, 4, 5], [1, 5, 2]], int)
    if plan_rotation_deg:
        v = v @ rotation_z(plan_rotation_deg).T          # z unchanged exactly (third row of R_z is e_z)
    return base, (v, f), float(v[:, 2].min())


def plane_label(axis, coordinate):
    """Label in the S4 register style, e.g. ``'Z = 3.3'`` (coordinate printed with 12 significant digits)."""
    return f"{axis} = {float(coordinate):.12g}"
