"""Private numerical kernels shared by ``geometry_qualified`` and ``solid_intersection`` (T09 Phase 1).

Everything here works on float64 arrays in SI metres. Nothing in this module decides a class or a refusal:
it returns distances, candidate index pairs, winding numbers and convex cells, and the calling modules apply
the single coincidence rule (rule C: a signed offset ``s`` is exactly 0 if ``|s| <= eps_len``).

Exactness notes (relied on by the rule-C boundary tests):

* Unit normals of axis-aligned triangles are exactly ``(+-1, 0, 0)`` etc. (the cross product has two exact zero
  components), so plane offsets ``n . p`` and signed offsets ``n . x - d`` are exact coordinate differences;
  for nearby coordinates those differences are exact in float64 (Sterbenz), so the rule-C comparison sees the
  same value as a test computing ``x_b - x_a`` from the built coordinates.
* Cell clipping snaps the cut coordinate onto an axis-aligned plane exactly.
"""
from __future__ import annotations

import numpy as np

_PARALLEL_REL = 1e-14


# ----------------------------------------------------------------------------- candidate pairs
def aabb_pairs(lo_a, hi_a, lo_b=None, hi_b=None, pad=0.0):
    """Index pairs (i, j) whose axis-aligned boxes overlap by ``>= -pad`` on every axis.

    Sort-and-sweep on x (bounded by the widest box of the swept set), then an exact test on all axes.
    With only ``lo_a, hi_a`` the pairs are within one set and ``i < j``. Returns two int arrays, sorted."""
    lo_a, hi_a = np.asarray(lo_a, float), np.asarray(hi_a, float)
    same = lo_b is None
    if same:
        lo_b, hi_b = lo_a, hi_a
    lo_b, hi_b = np.asarray(lo_b, float), np.asarray(hi_b, float)
    empty = (np.zeros(0, int), np.zeros(0, int))
    if not len(lo_a) or not len(lo_b):
        return empty
    order = np.argsort(lo_b[:, 0], kind="stable")
    sorted_lo = lo_b[order, 0]
    width = float((hi_b[:, 0] - lo_b[:, 0]).max())
    start = np.searchsorted(sorted_lo, lo_a[:, 0] - width - pad, side="left")
    end = np.searchsorted(sorted_lo, hi_a[:, 0] + pad, side="right")
    counts = np.maximum(end - start, 0)
    total = int(counts.sum())
    if total == 0:
        return empty
    ia = np.repeat(np.arange(len(lo_a)), counts)
    offsets = np.arange(total) - np.repeat(np.cumsum(counts) - counts, counts)
    jb = order[np.repeat(start, counts) + offsets]
    keep = ((np.minimum(hi_a[ia], hi_b[jb]) - np.maximum(lo_a[ia], lo_b[jb])) >= -pad).all(axis=1)
    if same:
        keep &= ia < jb
    ia, jb = ia[keep], jb[keep]
    order2 = np.lexsort((jb, ia))
    return ia[order2], jb[order2]


# ----------------------------------------------------------------------------- distances
def unit_normals(tri):
    """Unit normals and raw cross products of triangles ``tri`` (k, 3, 3)."""
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    length = np.linalg.norm(n, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        unit = n / length[:, None]
    return unit, n, length


def point_segment_distance(p, a, b):
    ab = b - a
    denom = np.einsum("ij,ij->i", ab, ab)
    with np.errstate(invalid="ignore", divide="ignore"):
        t = np.einsum("ij,ij->i", p - a, ab) / denom
    t = np.clip(np.nan_to_num(t, nan=0.0), 0.0, 1.0)
    return np.linalg.norm(p - (a + ab * t[:, None]), axis=1)


def point_triangle_distance(p, tri, unit=None):
    """Euclidean distance from points ``p`` (k, 3) to triangles ``tri`` (k, 3, 3) (pairwise)."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    if unit is None:
        unit = unit_normals(tri)[0]
    inside = ((np.einsum("ij,ij->i", np.cross(b - a, p - a), unit) >= 0)
              & (np.einsum("ij,ij->i", np.cross(c - b, p - b), unit) >= 0)
              & (np.einsum("ij,ij->i", np.cross(a - c, p - c), unit) >= 0))
    plane = np.abs(np.einsum("ij,ij->i", p - a, unit))
    edge = np.minimum(np.minimum(point_segment_distance(p, a, b), point_segment_distance(p, b, c)),
                      point_segment_distance(p, c, a))
    return np.where(inside, plane, edge)


def segment_segment_distance(p1, q1, p2, q2):
    """Distance between segments p1q1 and p2q2 (pairwise; Ericson, Real-Time Collision Detection 5.1.9)."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a = np.einsum("ij,ij->i", d1, d1)
    e = np.einsum("ij,ij->i", d2, d2)
    f = np.einsum("ij,ij->i", d2, r)
    c = np.einsum("ij,ij->i", d1, r)
    b = np.einsum("ij,ij->i", d1, d2)
    denom = a * e - b * b
    with np.errstate(invalid="ignore", divide="ignore"):
        s = np.where(denom > _PARALLEL_REL * a * e, np.clip((b * f - c * e) / denom, 0.0, 1.0), 0.0)
        t = (b * s + f) / e
        low, high = t < 0.0, t > 1.0
        s = np.where(low, np.clip(-c / a, 0.0, 1.0), np.where(high, np.clip((b - c) / a, 0.0, 1.0), s))
    t = np.clip(t, 0.0, 1.0)
    return np.linalg.norm((p1 + d1 * s[:, None]) - (p2 + d2 * t[:, None]), axis=1)


def segment_crosses_triangle(p, q, tri, unit=None):
    """True where segment pq has endpoints strictly on opposite sides of the triangle plane and its crossing
    point lies in the closed triangle. Touching cases are covered by the distance terms of the callers."""
    a, b, c = tri[:, 0], tri[:, 1], tri[:, 2]
    if unit is None:
        unit = unit_normals(tri)[0]
    sp = np.einsum("ij,ij->i", p - a, unit)
    sq = np.einsum("ij,ij->i", q - a, unit)
    crossing = ((sp > 0) & (sq < 0)) | ((sp < 0) & (sq > 0))
    denom = np.where(crossing, sp - sq, 1.0)
    t = np.where(crossing, sp / denom, 0.0)
    x = p + (q - p) * t[:, None]
    inside = ((np.einsum("ij,ij->i", np.cross(b - a, x - a), unit) >= 0)
              & (np.einsum("ij,ij->i", np.cross(c - b, x - b), unit) >= 0)
              & (np.einsum("ij,ij->i", np.cross(a - c, x - c), unit) >= 0))
    return crossing & inside


def segment_triangle_distance(p, q, tri, unit=None):
    if unit is None:
        unit = unit_normals(tri)[0]
    d = np.minimum(point_triangle_distance(p, tri, unit), point_triangle_distance(q, tri, unit))
    for k in range(3):
        d = np.minimum(d, segment_segment_distance(p, q, tri[:, k], tri[:, (k + 1) % 3]))
    return np.where(segment_crosses_triangle(p, q, tri, unit), 0.0, d)


def triangle_triangle_distance(t1, t2, unit1=None, unit2=None):
    """Exact-in-float64 minimum distance between triangle pairs (vertex-face, edge-edge and crossing terms)."""
    if unit1 is None:
        unit1 = unit_normals(t1)[0]
    if unit2 is None:
        unit2 = unit_normals(t2)[0]
    d = np.full(len(t1), np.inf)
    crossing = np.zeros(len(t1), bool)
    for k in range(3):
        d = np.minimum(d, point_triangle_distance(t1[:, k], t2, unit2))
        d = np.minimum(d, point_triangle_distance(t2[:, k], t1, unit1))
        p1, q1 = t1[:, k], t1[:, (k + 1) % 3]
        p2, q2 = t2[:, k], t2[:, (k + 1) % 3]
        crossing |= segment_crosses_triangle(p1, q1, t2, unit2)
        crossing |= segment_crosses_triangle(p2, q2, t1, unit1)
        for m in range(3):
            d = np.minimum(d, segment_segment_distance(p1, q1, t2[:, m], t2[:, (m + 1) % 3]))
    return np.where(crossing, 0.0, d)


# ----------------------------------------------------------------------------- winding number
def winding_numbers(points, vertices, faces, chunk=256):
    """Generalised winding number (van Oosterom-Strackee solid angles) of ``points`` w.r.t. a closed mesh."""
    points = np.atleast_2d(np.asarray(points, float))
    a0, b0, c0 = vertices[faces[:, 0]], vertices[faces[:, 1]], vertices[faces[:, 2]]
    out = np.empty(len(points))
    for start in range(0, len(points), chunk):
        p = points[start:start + chunk, None, :]
        a, b, c = a0[None] - p, b0[None] - p, c0[None] - p
        la, lb, lc = (np.linalg.norm(x, axis=2) for x in (a, b, c))
        det = np.einsum("pij,pij->pi", a, np.cross(b, c))
        den = (la * lb * lc + np.einsum("pij,pij->pi", a, b) * lc + np.einsum("pij,pij->pi", b, c) * la
               + np.einsum("pij,pij->pi", c, a) * lb)
        out[start:start + chunk] = (2.0 * np.arctan2(det, den)).sum(axis=1) / (4.0 * np.pi)
    return out


# ----------------------------------------------------------------------------- convex cells
def box_cell(lo, hi):
    """Axis-aligned box as a convex cell: (vertices (8, 3), faces as outward CCW index lists)."""
    x0, y0, z0 = (float(t) for t in lo)
    x1, y1, z1 = (float(t) for t in hi)
    v = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                  [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]])
    faces = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [0, 4, 7, 3]]
    return v, faces


def _plane_basis(n):
    helper = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, helper)
    u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def split_cell(cell, n, d):
    """Split a convex cell exactly by the plane ``n . x = d`` (unit ``n``).

    The caller decides *whether* to split (rule C); this function only computes the two exact children
    ``(positive side, negative side)``. Vertices exactly on the plane belong to both children."""
    v, faces = cell
    s = v @ n - d
    axis = int(np.argmax(np.abs(n))) if np.count_nonzero(n) == 1 else None
    new = {}
    points = [p for p in v]

    def cut(i, j):
        key = (i, j) if i < j else (j, i)
        if key not in new:
            a, b = key
            p = v[a] + (v[b] - v[a]) * (s[a] / (s[a] - s[b]))
            if axis is not None:
                p = p.copy()
                p[axis] = d * n[axis]
            new[key] = len(points)
            points.append(p)
        return new[key]

    plus_faces, minus_faces = [], []
    for face in faces:
        plus, minus = [], []
        for k, i in enumerate(face):
            j = face[(k + 1) % len(face)]
            if s[i] >= 0:
                plus.append(i)
            if s[i] <= 0:
                minus.append(i)
            if (s[i] > 0 and s[j] < 0) or (s[i] < 0 and s[j] > 0):
                x = cut(i, j)
                plus.append(x)
                minus.append(x)
        if len(plus) >= 3:
            plus_faces.append(plus)
        if len(minus) >= 3:
            minus_faces.append(minus)
    cap = sorted(set([i for i in range(len(v)) if s[i] == 0] + list(new.values())))
    pts = np.array(points)
    if len(cap) >= 3:
        u, w = _plane_basis(n)
        centre = pts[cap].mean(axis=0)
        rel = pts[cap] - centre
        order = np.argsort(np.arctan2(rel @ w, rel @ u), kind="stable")
        ring = [cap[k] for k in order]            # counter-clockwise seen from +n
        minus_faces.append(ring)                  # the negative child's cap faces +n
        plus_faces.append(ring[::-1])             # the positive child's cap faces -n
    return _compact(pts, plus_faces), _compact(pts, minus_faces)


def _compact(points, faces):
    used = sorted({i for face in faces for i in face})
    remap = {old: new for new, old in enumerate(used)}
    return points[used], [[remap[i] for i in face] for face in faces]


def point_triangle_distances(points, tri, unit, chunk=4096):
    """Distance matrix (k, t) from ``points`` (k, 3) to every triangle of ``tri`` (t, 3, 3) (unit normals given)."""
    points = np.atleast_2d(np.asarray(points, float))
    k, t = len(points), len(tri)
    out = np.empty((k, t))
    step = max(1, chunk // max(t, 1))
    for start in range(0, k, step):
        p = points[start:start + step]
        n = len(p)
        d = point_triangle_distance(np.repeat(p, t, axis=0), np.tile(tri, (n, 1, 1)), np.tile(unit, (n, 1)))
        out[start:start + n] = d.reshape(n, t)
    return out


def segment_mesh_distances(p, q, tri, unit, chunk=4096):
    """Minimum distance (k,) from each segment ``p[i] q[i]`` to the triangles ``tri`` (0 where it crosses one)."""
    p, q = np.atleast_2d(np.asarray(p, float)), np.atleast_2d(np.asarray(q, float))
    k, t = len(p), len(tri)
    out = np.empty(k)
    step = max(1, chunk // max(t, 1))
    for start in range(0, k, step):
        a, b = p[start:start + step], q[start:start + step]
        n = len(a)
        d = segment_triangle_distance(np.repeat(a, t, axis=0), np.repeat(b, t, axis=0), np.tile(tri, (n, 1, 1)),
                                      np.tile(unit, (n, 1)))
        out[start:start + n] = d.reshape(n, t).min(axis=1)
    return out


def mesh_edges(faces):
    """Unique undirected edges (e, 2) of the triangles ``faces`` (sorted vertex indices, sorted rows)."""
    faces = np.asarray(faces)
    if not len(faces):
        return np.zeros((0, 2), int)
    e = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    return np.unique(np.sort(e, axis=1), axis=0)


def cell_min_face_width(cell):
    """Smallest extent of a convex cell along its own face normals (an upper bound on its minimum width)."""
    v, faces = cell
    best = np.inf
    for face in faces:
        p = v[face]
        n = np.cross(p[1:-1] - p[0], p[2:] - p[0]).sum(axis=0)     # Newell-type normal of the planar face
        length = np.linalg.norm(n)
        if length > 0.0:
            s = v @ (n / length)
            best = min(best, float(s.max() - s.min()))
    return best


def cell_volume(cell):
    v, faces = cell
    c = v.mean(axis=0)
    total = 0.0
    for face in faces:
        p = v[face] - c
        if len(p) >= 3:
            total += float(np.einsum("ij,ij->", np.broadcast_to(p[0], p[1:-1].shape), np.cross(p[1:-1], p[2:])))
    return total / 6.0
