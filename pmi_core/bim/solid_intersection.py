"""Two-phase solid intersection check under the single coincidence rule C (T09 Phase 1, proposal 5.3-5.5).

Meshes are ``(vertices (n, 3) float64, faces (m, 3) int)`` in SI metres, world coordinates. Element ids are
opaque keys (IFC GlobalIds in PMI); no Speckle or viewer identity is used or implied.

Rule C: a signed offset ``s`` computed in float64 from the built coordinates is exactly 0 if ``|s| <= eps_len``.
It is applied uniformly to

* the broad phase: a pair is a candidate when the AABB overlap on every axis is ``>= -eps_len``;
* the clip box (the AABB-overlap box): an axis whose overlap is ``<= eps_len`` in magnitude collapses to zero
  extent, so no volume cell can form along it; the six clip walls take part in plane merging;
* plane merging, across both meshes and the clip walls: unit normals within 1e-9 and offsets within eps_len;
* the cell split: a plane splits a convex cell only if some cell vertex has ``s > eps_len`` and another
  ``s < -eps_len`` (vertices with ``|s| <= eps_len`` are on the plane);
* contact coplanarity: opposite-facing triangles whose offsets differ by ``<= eps_len``;
* face-contact positivity: a coplanar overlap counts only if it is wider than eps_len (mitre erosion by
  eps_len / 2 leaves something), so slivers of face area at or below eps_len are merged away;
* boundary touching: the minimum triangle-triangle distance between the two boundaries is ``<= eps_len``.

Classification is by topology only (never by a volume or area threshold):

``OVERLAP``                at least one leaf cell lies inside both solids (winding number > 1/2 at its vertex
                           mean), whatever its volume;
``CONTACT_FACE``           no such cell, and a positive coplanar opposite-facing boundary overlap;
``CONTACT_EDGE_OR_POINT``  neither, but the boundaries meet under rule C;
``DISJOINT``               none of the above (including every broad-phase reject).

``UNRESOLVED_PENETRATION``  (refused) no inside-both cell survives rule C, yet a vertex or edge point of one
                           solid lies more than eps_len inside the other (see the depth search below).

``tau_v`` (eps_len x largest face area of the rule-C clip box) is a reported consistency value only; an
OVERLAP with volume at or below it carries the diagnostic flag ``thin_overlap_below_tau_v`` and is never
reclassified. Unqualified operands (``UNQUALIFIED_OPERAND``) and plane arrangements needing more than
``max_cells`` leaf cells (``CELL_BUDGET_EXCEEDED``) are refused, fail closed.

Four reported outcomes (``PairResult.outcome``, ``OUTCOMES``):

(a) ``CONTACT_OR_DISJOINT_WITHIN_RULE_C``  DISJOINT, CONTACT_FACE, CONTACT_EDGE_OR_POINT (gate passes);
(b) ``MEASURED_POSITIVE_INTERSECTION``     OVERLAP with its measured volume (gate fails);
(c) ``UNRESOLVED_PENETRATION``             numerically unresolved penetration deeper than eps_len (refused);
(d) ``UNSUPPORTED_GEOMETRY``               UNQUALIFIED_OPERAND or CELL_BUDGET_EXCEEDED (refused).

Depth search (Phase 1 closure; runs only for broad-phase candidates with no inside-both cell). The signed
depth of a point x into a solid S is g(x) = dist(x, boundary of S), positive inside (winding number > 1/2) and
negative outside; the sign is evaluated only where the distance exceeds eps_len (elsewhere +distance, which
bounds g from above). g is 1-Lipschitz, and along a segment pq the distance to any one triangle T is convex,
so max g on pq <= min( (g(p) + g(q) + |pq|) / 2 , min_T max(d(p, T), d(q, T)) ). Every edge of each solid
near the other (which includes every vertex) is searched by branch and bound with this bound until each
interval is cleared (bound <= max(eps_len, best found)) or shorter than ``DEPTH_RESOLUTION_RATIO`` x eps_len.
The pair is UNRESOLVED_PENETRATION if some evaluated point has g > eps_len (rule C: a depth <= eps_len is
coincident), or, fail closed, if the search exceeds ``max_depth_evaluations``. The search certifies vertices
and edges of both solids; a penetration attained only in face interiors while every vertex and edge point of
both solids stays within eps_len is not separately tested (documented residual).

Contacts are geometric evidence only. No result names or implies a structural or scheduling relation.

eps_len (default 1e-6 m) is a computational tolerance, NOT AP-TOL, and not an engineering approval.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
import hashlib
from itertools import combinations
import math

import numpy as np

from pmi_core.bim import _geom_cells as gc
from pmi_core.bim.geometry_qualified import (MAX_ABS_COORDINATE_M, SCOPE, QualificationResult, qualify_mesh,
                                             tolerance_block)

MODULE_VERSION = "pmi-solid-intersection-0.1.0"
EPS_L = 1e-6
DEFAULT_MAX_CELLS = 20000
NORMAL_MERGE_TOL = 1e-9
OVERLAP_BAND_RATIO = 1e-3
THIN_FLAG = "thin_overlap_below_tau_v"
ALLOWED_CLASSES = ("DISJOINT", "CONTACT_FACE", "CONTACT_EDGE_OR_POINT")
REFUSED_CLASSES = ("UNQUALIFIED_OPERAND", "CELL_BUDGET_EXCEEDED", "UNRESOLVED_PENETRATION")
OUTCOMES = {
    "CONTACT_OR_DISJOINT_WITHIN_RULE_C": ALLOWED_CLASSES,
    "MEASURED_POSITIVE_INTERSECTION": ("OVERLAP",),
    "UNRESOLVED_PENETRATION": ("UNRESOLVED_PENETRATION",),
    "UNSUPPORTED_GEOMETRY": ("UNQUALIFIED_OPERAND", "CELL_BUDGET_EXCEEDED"),
}
DEFAULT_MAX_DEPTH_EVALUATIONS = 200000
DEPTH_RESOLUTION_RATIO = 1e-3      # search intervals stop at 1e-3 eps_len (depth certified to 5e-4 eps_len)
FINE_EPS_RATIO = 1e-6              # diagnostic-only fine decomposition of an unresolved penetration
SEARCH_INCOMPLETE_FLAG = "penetration_search_incomplete"


def outcome_of(classification):
    """The reported outcome (a)-(d) of a pair class."""
    return next(name for name, classes in OUTCOMES.items() if classification in classes)


def acute_tip_limit(eps_len=EPS_L):
    """The documented acute-tip limitation (proposal 5.3 item 5) at tolerance ``eps_len``."""
    return {
        "min_resolvable_tip_width_m": float(eps_len),
        "behaviour": "UNRESOLVED_PENETRATION",
        "refused": True,
        "description": (
            "Rule C forbids splitting a cell unless it has vertices more than eps_len on both sides of a plane. A "
            "penetrating tip is isolated as its own cell only when every vertex of the tip section at the "
            "penetrated face lies more than eps_len from each opposite tip face plane. A tip whose section at the "
            "penetrated face is at most eps_len wide (min_resolvable_tip_width_m = eps_len) can therefore never "
            "be isolated, even if its apex is deeper than eps_len. Such a pair is detected by the depth search "
            "(a vertex or edge point more than eps_len inside the other solid) and reported "
            "UNRESOLVED_PENETRATION: refused, the model gate fails closed, and the diagnostics carry the maximum "
            "penetration depth, the deepest point and the unresolved section width. It is never reported as a "
            "harmless contact, never DISJOINT and never a guessed OVERLAP volume. A tip at most eps_len deep "
            "is a contact by rule C. Width above eps_len is necessary, not sufficient, for an OVERLAP: the "
            "vertex-to-opposite-face distance is about width x sin(face angle). Verified for the "
            "orthogonal-corner (54.7 degree) sliver, section width sqrt(6) d, resolved (OVERLAP) for "
            "d >= 1.1 eps_len at eps_len 1e-6 and 1e-5; square needles of section 3e-8 m at depths 1.5e-6 m and "
            "1e-4 m and knife-edge ridges crossing a face are UNRESOLVED_PENETRATION. eps_len is a computational "
            "tolerance, not AP-TOL."),
    }


ACUTE_TIP_LIMIT = acute_tip_limit(EPS_L)


@dataclass(frozen=True)
class PairResult:
    classification: str
    refused: bool
    volume_m3: float
    contact_area_m2: float
    cells: int
    flags: tuple = ()
    overlap_band: str | None = None
    tau_v: float = 0.0
    diagnostics: dict = field(default_factory=dict)
    contact_surfaces: tuple = ()     # per-plane face-contact records (appended field; see _contact_area)

    @property
    def outcome(self):
        return outcome_of(self.classification)

    def to_dict(self):
        return {"classification": self.classification, "outcome": self.outcome, "refused": self.refused,
                "volume_m3": self.volume_m3, "contact_area_m2": self.contact_area_m2, "cells": self.cells,
                "flags": list(self.flags), "overlap_band": self.overlap_band, "tau_v_m3": self.tau_v,
                "contact_surfaces": _jsonable(list(self.contact_surfaces)),
                "diagnostics": _jsonable(self.diagnostics)}


@dataclass(frozen=True)
class ModelPairsResult:
    qualified: bool
    pairs: dict
    counts: dict
    operands: dict
    eps_len: float = EPS_L
    max_cells: int = DEFAULT_MAX_CELLS

    def contact_surface_records(self):
        """Flat per-surface face-contact records ``{element_a, element_b, classification, ...surface}`` in pair
        order (``element_a < element_b``; the outward normal is that of ``element_a``). Geometric evidence only."""
        return [dict(element_a=str(a), element_b=str(b), classification=r.classification, **_jsonable(s))
                for (a, b), r in self.pairs.items() for s in r.contact_surfaces]

    def to_dict(self):
        return {
            "report": "solid_intersection",
            "module_version": MODULE_VERSION,
            "scope": SCOPE,
            "real_project_eligible": False,
            "tolerance": dict(tolerance_block(self.eps_len), acute_tip_limit=acute_tip_limit(self.eps_len)),
            "max_cells": self.max_cells,
            "gate": "qualified iff every operand qualifies and every pair is DISJOINT, CONTACT_FACE or "
                    "CONTACT_EDGE_OR_POINT (outcome CONTACT_OR_DISJOINT_WITHIN_RULE_C); OVERLAP, "
                    "UNRESOLVED_PENETRATION, UNQUALIFIED_OPERAND and CELL_BUDGET_EXCEEDED fail it",
            "qualified": self.qualified,
            "counts": dict(self.counts),
            "outcome_counts": dict(sorted(Counter(r.outcome for r in self.pairs.values()).items())),
            "contact_surface_records": self.contact_surface_records(),
            "operands": {str(k): {"qualified": o.qualified, "refusal_code": o.refusal_code,
                                  "qualified_volume_m3": o.qualified_volume_m3, "checks": dict(o.checks)}
                         for k, o in self.operands.items()},
            "pairs": [dict(element_a=str(a), element_b=str(b), **r.to_dict()) for (a, b), r in self.pairs.items()],
            "contact_semantics": "geometric evidence only; no structural or scheduling relation is inferred",
            "approvals": "none; all engineering approvals remain PENDING",
        }


@dataclass(frozen=True)
class _Operand:
    result: QualificationResult
    ok: bool
    reason: str | None
    v: np.ndarray | None = None
    f: np.ndarray | None = None
    tri: np.ndarray | None = None
    unit: np.ndarray | None = None
    lo: np.ndarray | None = None
    hi: np.ndarray | None = None
    key: str = ""


def _prepare(mesh, eps):
    raw_v = np.ascontiguousarray(np.asarray(mesh[0], float))
    raw_f = np.ascontiguousarray(np.asarray(mesh[1]))
    key = hashlib.sha256(raw_v.tobytes() + str(raw_v.shape).encode() + np.asarray(raw_f, np.int64).tobytes()).hexdigest()
    q = qualify_mesh(raw_v, raw_f, eps_len=eps)
    if not q.result.qualified:
        return _Operand(q.result, False, q.result.refusal_code, key=key)
    v, f = q.vertices, q.faces
    if not np.abs(v).max() <= MAX_ABS_COORDINATE_M:
        return _Operand(q.result, False, "PRECONDITION_COORDINATE_EXTENT", key=key)
    tri = v[f]
    return _Operand(q.result, True, None, v, f, tri, gc.unit_normals(tri)[0], tri.min(axis=1), tri.max(axis=1), key)


# ----------------------------------------------------------------------------- public API
def broad_phase(meshes, *, eps_len=EPS_L):
    """Sorted candidate pairs ``(id_a, id_b)``, ``id_a < id_b``, whose AABBs overlap by ``>= -eps_len`` on every
    axis (rule C; touching pairs included)."""
    ids = sorted(meshes)
    if len(ids) < 2:
        return []
    lo = np.array([np.asarray(meshes[k][0], float).reshape(-1, 3).min(axis=0) for k in ids])
    hi = np.array([np.asarray(meshes[k][0], float).reshape(-1, 3).max(axis=0) for k in ids])
    i, j = gc.aabb_pairs(lo, hi, pad=float(eps_len))
    return sorted((ids[a], ids[b]) for a, b in zip(i.tolist(), j.tolist()))


def classify_pair(mesh_a, mesh_b, *, eps_len=EPS_L, max_cells=DEFAULT_MAX_CELLS,
                  max_depth_evaluations=DEFAULT_MAX_DEPTH_EVALUATIONS):
    """Classify one pair; operands are qualified internally with the same ``eps_len``."""
    eps = float(eps_len)
    return _classify_operands(_prepare(mesh_a, eps), _prepare(mesh_b, eps), eps, int(max_cells),
                              int(max_depth_evaluations))


def qualify_model_pairs(meshes, *, eps_len=EPS_L, max_cells=DEFAULT_MAX_CELLS, refused=None,
                        max_depth_evaluations=DEFAULT_MAX_DEPTH_EVALUATIONS):
    """Qualify every operand once and classify every unordered pair (broad-phase rejects are DISJOINT with
    ``cells == 0``). The model qualifies only if every operand qualifies and no pair is OVERLAP or refused.

    ``refused`` (optional ``{id: refusal code}``) names elements refused before meshing (for example curved or
    precondition failures in ``geometry_qualified``); they take part as unqualified operands, so every pair
    involving them is ``UNQUALIFIED_OPERAND`` and the model gate fails."""
    eps = float(eps_len)
    refused = dict(refused or {})
    ids = sorted(set(meshes) | set(refused))
    prepared = {k: _refused_operand(refused[k]) if k in refused else _prepare(meshes[k], eps) for k in ids}
    meshes = {k: v for k, v in meshes.items() if k not in refused}
    candidates = set(broad_phase(meshes, eps_len=eps))
    pairs = {}
    for a, b in combinations(ids, 2):
        pa, pb = prepared[a], prepared[b]
        if not (pa.ok and pb.ok):
            pairs[a, b] = _unqualified(pa, pb)
        elif (a, b) not in candidates:
            pairs[a, b] = PairResult("DISJOINT", False, 0.0, 0.0, 0, diagnostics={"broad_phase_candidate": False})
        else:
            pairs[a, b] = _classify_operands(pa, pb, eps, int(max_cells), int(max_depth_evaluations))
    counts = dict(sorted(Counter(r.classification for r in pairs.values()).items()))
    qualified = (all(p.ok for p in prepared.values())
                 and all(r.classification in ALLOWED_CLASSES for r in pairs.values()))
    return ModelPairsResult(qualified, pairs, counts, {k: prepared[k].result for k in ids}, eps, int(max_cells))


# ----------------------------------------------------------------------------- narrow phase
def _refused_operand(code):
    from pmi_core.bim.geometry_qualified import CHECK_ORDER
    code = str(code or "REFUSED_BEFORE_MESHING")
    result = QualificationResult(False, code, None, {key: None for key in CHECK_ORDER},
                                 {"refused_before_meshing": code})
    return _Operand(result, False, code)


def _unqualified(pa, pb):
    return PairResult("UNQUALIFIED_OPERAND", True, 0.0, 0.0, 0, diagnostics={
        "operand_a_refusal": None if pa.ok else pa.reason, "operand_b_refusal": None if pb.ok else pb.reason})


def _classify_operands(pa, pb, eps, max_cells, max_depth_evaluations=DEFAULT_MAX_DEPTH_EVALUATIONS):
    if not (pa.ok and pb.ok):
        return _unqualified(pa, pb)
    # canonical operand order, so that the result is exactly symmetric in its inputs; ``swapped`` only orients
    # the reported per-surface normals and the penetrated-operand label back to the caller's order
    swapped = pb.key < pa.key
    if swapped:
        pa, pb = pb, pa
    return _narrow(pa, pb, eps, max_cells, max_depth_evaluations, swapped)


def _narrow(pa, pb, eps, max_cells, max_depth_evaluations=DEFAULT_MAX_DEPTH_EVALUATIONS, swapped=False):
    lo = np.maximum(pa.lo.min(axis=0), pb.lo.min(axis=0))
    hi = np.minimum(pa.hi.max(axis=0), pb.hi.max(axis=0))
    gap = hi - lo
    diag = {"broad_phase_candidate": bool((gap >= -eps).all()), "bbox_overlap_m": [float(x) for x in gap]}
    if not diag["broad_phase_candidate"]:
        return PairResult("DISJOINT", False, 0.0, 0.0, 0, diagnostics=diag)
    collapsed = np.abs(gap) <= eps                                    # rule C on the clip box axes
    extent = np.where(collapsed, 0.0, gap)
    tau_v = eps * float(max(extent[0] * extent[1], extent[1] * extent[2], extent[0] * extent[2]))
    diag["collapsed_axes"] = [bool(x) for x in collapsed]
    region_lo, region_hi = lo - eps, hi + eps
    ra = np.flatnonzero(((pa.hi >= region_lo) & (pa.lo <= region_hi)).all(axis=1))
    rb = np.flatnonzero(((pb.hi >= region_lo) & (pb.lo <= region_hi)).all(axis=1))

    volume, cells, inside = 0.0, 0, 0
    if not collapsed.any():
        outcome = _cells(pa, ra, pb, rb, lo, hi, eps, max_cells, diag)
        if outcome is None:
            return PairResult("CELL_BUDGET_EXCEEDED", True, 0.0, 0.0, max_cells + 1, tau_v=tau_v, diagnostics=diag)
        volume, cells, inside = outcome
    surfaces = []
    area = _contact_area(pa, ra, pb, rb, eps, diag, surfaces, swapped)

    flags = []
    band = None
    if not inside:
        depth = _penetration(pa, ra, pb, rb, eps, max_depth_evaluations, swapped, diag)
        if depth["detected"] or not depth["search_complete"]:
            if not depth["search_complete"]:
                flags.append(SEARCH_INCOMPLETE_FLAG)
            if depth["detected"]:
                _describe_unresolved(pa, ra, pb, rb, lo, hi, eps, max_cells, depth)
            return PairResult("UNRESOLVED_PENETRATION", True, 0.0, 0.0, int(cells), tuple(flags), None,
                              float(tau_v), diag)
    if inside:
        classification = "OVERLAP"
        thin = volume <= tau_v   # diagnostic flag only; never changes the class
        if thin:
            flags.append(THIN_FLAG)
        band = "OVERLAP_SMALL" if volume <= OVERLAP_BAND_RATIO * min(pa.result.qualified_volume_m3,
                                                                     pb.result.qualified_volume_m3) else "OVERLAP_LARGE"
    elif area > 0.0:
        classification = "CONTACT_FACE"
    else:
        distance = _boundary_distance(pa, ra, pb, rb, eps)
        diag["min_boundary_distance_m"] = None if not np.isfinite(distance) else float(distance)
        classification = "CONTACT_EDGE_OR_POINT" if distance <= eps else "DISJOINT"
    if classification != "OVERLAP":
        volume = 0.0
    if classification in ("DISJOINT", "CONTACT_EDGE_OR_POINT"):
        area = 0.0
        surfaces = []
    return PairResult(classification, False, float(volume), float(area), int(cells), tuple(flags), band,
                      float(tau_v), diag, tuple(surfaces))


def _canonical_planes(unit, tri0):
    """Canonical-sign unit normals and offsets of triangles; returns (normals, offsets, orientation sign)."""
    # sign fixed by the largest-magnitude component; among components within 1e-9 of that magnitude the
    # first one wins, so float noise on near-tied components cannot flip the sign of one plane's triangles
    magnitude = np.abs(unit)
    first = np.argmax(magnitude >= magnitude.max(axis=1, keepdims=True) - NORMAL_MERGE_TOL, axis=1)
    sign = np.where(unit[np.arange(len(unit)), first] < 0, -1.0, 1.0)
    normals = unit * sign[:, None]
    offsets = np.einsum("ij,ij->i", normals, tri0)
    return normals, offsets, sign


def _merge(normals, offsets, eps, reps_n=(), reps_d=()):
    """Greedy, deterministic plane merge (rule C): a plane joins the first representative whose normal is
    within 1e-9 and whose offset is within eps; otherwise it becomes a representative. Returns
    (representative index per plane, representative normals, representative offsets)."""
    rn = [np.asarray(n, float) for n in reps_n]
    rd = [float(d) for d in reps_d]
    labels = np.empty(len(normals), int)
    order = np.lexsort((offsets, normals[:, 2], normals[:, 1], normals[:, 0])) if len(normals) else []
    for k in order:
        n, d = normals[k], offsets[k]
        hit = -1
        if rn:
            close = (np.linalg.norm(np.array(rn) - n, axis=1) <= NORMAL_MERGE_TOL) & (np.abs(np.array(rd) - d) <= eps)
            if close.any():
                hit = int(np.argmax(close))
        if hit < 0:
            rn.append(n)
            rd.append(float(d))
            hit = len(rn) - 1
        labels[k] = hit
    return labels, np.array(rn).reshape(-1, 3), np.array(rd)


def _cells(pa, ra, pb, rb, lo, hi, eps, max_cells, diag, collect=None):
    """Exact convex-cell decomposition of the clip box by the merged face planes (rule C splits).

    Returns ``(inside-both volume, leaf cells, inside-both cells)`` or ``None`` when the budget is exceeded.
    ``collect`` (optional list) receives the inside-both leaf cells."""
    wall_n = [np.eye(3)[k] for k in range(3) for _ in (0, 1)]
    wall_d = [float(lo[k]) if s == 0 else float(hi[k]) for k in range(3) for s in (0, 1)]
    na, da, _ = _canonical_planes(pa.unit[ra], pa.tri[ra, 0])
    nb, db, _ = _canonical_planes(pb.unit[rb], pb.tri[rb, 0])
    normals = np.vstack([na, nb]) if len(na) + len(nb) else np.zeros((0, 3))
    offsets = np.concatenate([da, db])
    _, rep_n, rep_d = _merge(normals, offsets, eps, wall_n, wall_d)
    split_n, split_d = rep_n[6:], rep_d[6:]
    diag["split_planes"] = int(len(split_n))
    leaves = []
    stack = [(gc.box_cell(lo, hi), 0)]
    while stack:
        cell, k = stack.pop()
        chosen = None
        if k < len(split_n):
            s = cell[0] @ split_n[k:].T - split_d[k:]
            splits = (s.max(axis=0) > eps) & (s.min(axis=0) < -eps)
            if splits.any():
                chosen = k + int(np.argmax(splits))
        if chosen is None:
            leaves.append(cell)
            if len(leaves) > max_cells:
                diag["cell_budget"] = max_cells
                return None
            continue
        plus, minus = gc.split_cell(cell, split_n[chosen], split_d[chosen])
        for child in (minus, plus):
            if len(child[1]) >= 4:
                stack.append((child, chosen + 1))
    points = np.array([cell[0].mean(axis=0) for cell in leaves])
    w_a = gc.winding_numbers(points, pa.v, pa.f)
    w_b = gc.winding_numbers(points, pb.v, pb.f)
    both = (w_a > 0.5) & (w_b > 0.5)
    volumes = [gc.cell_volume(cell) for cell in leaves]
    volume = math.fsum(v for v, keep in zip(volumes, both) if keep)
    margin = np.minimum(np.abs(w_a - 0.5), np.abs(w_b - 0.5))
    diag.update(leaf_cells=len(leaves), inside_both_cells=int(both.sum()),
                min_winding_margin=float(margin.min()) if len(margin) else None)
    if collect is not None:
        collect.extend(cell for cell, keep in zip(leaves, both) if keep)
    return volume, len(leaves), int(both.sum())


def _contact_area(pa, ra, pb, rb, eps, diag, surfaces=None, swapped=False):
    """Coplanar (rule C), opposite-facing boundary overlap area; strips not wider than eps are merged away.

    ``surfaces`` (optional list) receives one record per merged plane and facing side with a positive overlap:
    the canonical plane (unit normal, offset; an axis label when the normal is a coordinate axis), the area,
    the number of polygon patches, the 3D bounding box of the overlap and the outward normal of the caller's
    first operand (``swapped`` restores the caller's order). The record areas sum to the returned total."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    diag["face_contact_groups"] = 0
    diag["sub_tolerance_face_strips"] = 0
    if not len(ra) or not len(rb):
        return 0.0
    na, da, sa = _canonical_planes(pa.unit[ra], pa.tri[ra, 0])
    nb, db, sb = _canonical_planes(pb.unit[rb], pb.tri[rb, 0])
    labels, rep_n, rep_d = _merge(na, da, eps)
    total = 0.0
    for r in range(len(rep_n)):
        n, d = rep_n[r], rep_d[r]
        near_b = (np.linalg.norm(nb - n, axis=1) <= NORMAL_MERGE_TOL) & (np.abs(db - d) <= eps)
        if not near_b.any():
            continue
        u, w = gc._plane_basis(n)
        for side in (1.0, -1.0):
            ia = ra[(labels == r) & (sa == side)]
            ib = rb[near_b & (sb == -side)]
            if not len(ia) or not len(ib):
                continue
            poly_a = unary_union([Polygon(np.column_stack([t @ u, t @ w])) for t in pa.tri[ia]])
            poly_b = unary_union([Polygon(np.column_stack([t @ u, t @ w])) for t in pb.tri[ib]])
            overlap = poly_a.intersection(poly_b)
            if overlap.is_empty or overlap.area <= 0.0:
                continue
            if overlap.buffer(-eps / 2.0, join_style=2).is_empty:
                diag["sub_tolerance_face_strips"] += 1
                continue
            diag["face_contact_groups"] += 1
            total += float(overlap.area)
            if surfaces is not None:
                surfaces.append(_surface_record(overlap, n, d, u, w, side, swapped))
    return total


def _surface_record(overlap, n, d, u, w, side, swapped):
    parts = [g for g in getattr(overlap, "geoms", [overlap]) if g.geom_type == "Polygon" and g.area > 0.0]
    coords = np.array([c for g in parts for c in g.exterior.coords], float)
    points = coords[:, :1] * u + coords[:, 1:2] * w + d * n
    axis = int(np.flatnonzero(n)[0]) if np.count_nonzero(n) == 1 else None
    outward = n * (side if not swapped else -side)
    return {"plane_axis": "XYZ"[axis] if axis is not None else None,
            "plane_coordinate_m": float(d) if axis is not None else None,
            "plane_unit_normal": [float(x) + 0.0 for x in n], "plane_offset_m": float(d),
            "outward_normal_of_first_operand": [float(x) + 0.0 for x in outward], "area_m2": float(overlap.area),
            "patches": len(parts), "bbox_min_m": [float(x) + 0.0 for x in points.min(axis=0)],
            "bbox_max_m": [float(x) + 0.0 for x in points.max(axis=0)]}


def _signed_depth(points, dst, eps):
    """Upper-bounding signed depth of ``points`` into the solid ``dst`` and the per-triangle distance matrix.

    The distance is to every triangle of ``dst`` (never a subset, which could only over-estimate it). The sign
    (winding number > 1/2: inside) is evaluated only where the distance exceeds eps; at or below eps the
    returned value is +distance, an upper bound of the true signed depth that rule C treats as coincident."""
    dist = gc.point_triangle_distances(points, dst.tri, dst.unit)
    d = dist.min(axis=1)
    g = d.copy()
    far = d > eps
    if far.any():
        w = gc.winding_numbers(points[far], dst.v, dst.f)
        g[far] = np.where(w > 0.5, d[far], -d[far])
    return g, dist


def _edge_depth_search(src, rs, dst, eps, budget, state):
    """Branch and bound of the signed depth into ``dst`` over the edges of ``src`` near ``dst`` (see the module
    docstring). Updates ``state`` (best depth and point, evaluations, unrefined upper bound, completeness)."""
    edges = gc.mesh_edges(src.f[rs])
    if not len(edges):
        return None
    p, q = src.v[edges[:, 0]], src.v[edges[:, 1]]
    box_lo, box_hi = dst.v.min(axis=0) - eps, dst.v.max(axis=0) + eps
    keep = ((np.maximum(p, q) >= box_lo) & (np.minimum(p, q) <= box_hi)).all(axis=1)
    edges = edges[keep]
    if not len(edges):
        return None
    verts = np.unique(edges)
    if state["evaluations"] + len(verts) > budget:
        state["complete"] = False
        return None
    g_v, d_v = _signed_depth(src.v[verts], dst, eps)
    state["evaluations"] += len(verts)
    best = None
    k = int(np.argmax(g_v))
    if g_v[k] > state["depth"]:
        state["depth"], state["point"], best = float(g_v[k]), src.v[verts[k]], True
    i, j = np.searchsorted(verts, edges[:, 0]), np.searchsorted(verts, edges[:, 1])
    p, q, gp, gq, dp, dq = src.v[edges[:, 0]], src.v[edges[:, 1]], g_v[i], g_v[j], d_v[i], d_v[j]
    resolution = DEPTH_RESOLUTION_RATIO * eps
    while len(p):
        length = np.linalg.norm(q - p, axis=1)
        bound = np.minimum(0.5 * (gp + gq + length), np.maximum(dp, dq).min(axis=1))
        # signed bound: an endpoint known to be outside (g < 0 only where the sign was evaluated) and a segment
        # that stays clear of the boundary of dst (distance > resolution, far above float noise of a missed
        # crossing) lie entirely outside dst
        outside = (bound > max(eps, state["depth"])) & ((gp < 0.0) | (gq < 0.0))
        if outside.any():
            clear = gc.segment_mesh_distances(p[outside], q[outside], dst.tri, dst.unit)
            bound[np.flatnonzero(outside)[clear > resolution]] = -clear[clear > resolution]
        open_ = bound > max(eps, state["depth"])
        fine = length <= resolution
        if (open_ & fine).any():
            state["unrefined_bound"] = max(state["unrefined_bound"], float(bound[open_ & fine].max()))
        sel = open_ & ~fine
        if not sel.any():
            break
        p, q, gp, gq, dp, dq = p[sel], q[sel], gp[sel], gq[sel], dp[sel], dq[sel]
        if state["evaluations"] + len(p) > budget:
            state["complete"] = False
            break
        m = 0.5 * (p + q)
        gm, dm = _signed_depth(m, dst, eps)
        state["evaluations"] += len(m)
        k = int(np.argmax(gm))
        if gm[k] > state["depth"]:
            state["depth"], state["point"], best = float(gm[k]), m[k], True
        p, q = np.vstack([p, m]), np.vstack([m, q])
        gp, gq = np.concatenate([gp, gm]), np.concatenate([gm, gq])
        dp, dq = np.vstack([dp, dm]), np.vstack([dm, dq])
    return best


def _penetration(pa, ra, pb, rb, eps, budget, swapped, diag):
    """Depth search for a pair with no inside-both cell: is any vertex or edge point of one solid more than
    eps inside the other? Writes ``diag["penetration"]`` and returns it."""
    state = {"depth": -math.inf, "point": None, "evaluations": 0, "unrefined_bound": -math.inf, "complete": True,
             "into": None}
    for src, rs, dst, into_second in ((pa, ra, pb, True), (pb, rb, pa, False)):
        if state["complete"] and len(rs) and _edge_depth_search(src, rs, dst, eps, budget, state):
            state["into"] = into_second
    depth = state["depth"]
    if state["into"] is None:
        penetrated = None
    else:
        penetrated = "second_operand" if state["into"] != swapped else "first_operand"
    info = {
        "detected": bool(depth > eps),
        "max_penetration_depth_m": None if not math.isfinite(depth) else float(depth),
        "depth_upper_bound_m": None if not state["complete"] else float(max(eps, depth, state["unrefined_bound"])),
        "deepest_point_m": None if state["point"] is None else [float(x) for x in state["point"]],
        "penetrated_operand": penetrated,
        "rule_c_inside_both_cells": 0,
        "search_complete": bool(state["complete"]),
        "evaluations": int(state["evaluations"]),
        "resolution_m": DEPTH_RESOLUTION_RATIO * eps,
        "method": "signed depth of vertices and edge points of each solid into the other; branch and bound "
                  "with the Lipschitz and convex-triangle bounds; detected iff a depth > eps_len is evaluated",
    }
    diag["penetration"] = info
    return {"detected": info["detected"], "search_complete": info["search_complete"], "info": info}


def _describe_unresolved(pa, ra, pb, rb, lo, hi, eps, max_cells, depth):
    """Diagnostic only (never decides the class): a fine decomposition (split and merge tolerance
    ``FINE_EPS_RATIO`` x eps) of the true clip box measures the unresolved inside-both region; its widest cell's
    smallest face-normal extent is reported as the unresolved section width."""
    info = depth["info"]
    fine = FINE_EPS_RATIO * eps
    cells = []
    outcome = _cells(pa, ra, pb, rb, lo, hi, fine, max_cells, {}, collect=cells) if (hi - lo > 0).all() else None
    if outcome is None or not cells:
        info.update(unresolved_section_width_m=None, unresolved_volume_estimate_m3=None, fine_eps_m=fine)
        return
    widths = [gc.cell_min_face_width(cell) for cell in cells]
    info.update(unresolved_section_width_m=float(max(widths)), unresolved_volume_estimate_m3=float(outcome[0]),
                unresolved_fine_cells=len(cells), fine_eps_m=fine)


def _boundary_distance(pa, ra, pb, rb, eps):
    if not len(ra) or not len(rb):
        return math.inf
    i, j = gc.aabb_pairs(pa.lo[ra], pa.hi[ra], pb.lo[rb], pb.hi[rb], pad=eps)
    if not len(i):
        return math.inf
    ia, jb = ra[i], rb[j]
    d = gc.triangle_triangle_distance(pa.tri[ia], pb.tri[jb], pa.unit[ia], pb.unit[jb])
    return float(d.min())


def _jsonable(value):
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, np.generic):
        return value.item()
    return value
