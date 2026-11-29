# T09: Geometry assessment and implementation proposal (non-convex V2, solid intersection, computational tolerance)

**For:** the PMI lead developer. **From:** the BIM/Speckle specialist. **Date:** 2026-11-29.
**Task:** T09 in `docs/task_queue.md`, under decisions D1, D12 and D13 (`docs/development_handover.md`) and `docs/handover/2026-11-29_S3_S4_integration_assessment.md` §1a–b.

**Status:** an assessment and a proposal only. Nothing in it is implemented in the repository, and it approves nothing.
- All 88 engineering approvals stay PENDING, AP-TOL is unset, and `real_project_eligible` is false.
- Option A is authorized for compatibility testing only.
- Nine-element scheduling execution is **not authorized** (D13).
- The computational tolerance proposed in §5.4 is a numerical comparison tolerance. It is **not AP-TOL**, it is not an engineering tolerance, and it is not an engineering approval.

**Evidence labels:**
- **V** = verified: I ran it, or read it in the code or file named.
- **C** = claimed by Ahmed's S4 reports, and not reproduced here.
- **I** = inferred.

Where a V result reproduces a C claim, both labels are given.

**Paths:** `S4/` is `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/`. All teammate files were opened read-only. None were modified, moved or re-saved.

---

## 0. Summary

1. **The V2 facts reproduce independently (V = C).** Neither Ahmed's validator nor PMI's modules were imported; the predicates were re-implemented in scratch code. The reproduced facts are:
   - **Hashes:** both S4 SHA-256 values match Ahmed's README, and match the copies inside the transfer ZIP.
   - **Elements:** 9 per file (4 `IfcColumn`, 4 `IfcBeam`, 1 `IfcSlab`) on 2 storeys, in metre units.
   - **Closure:** all 36 solids (S1 and S4, V1 and V2) are closed, consistently oriented 2-manifolds with one shell (Euler characteristic 2).
   - **Convexity:** the V2 columns C01–C04 are the only non-convex solids. Under PMI's own convexity predicate the maximum support-plane violation is 0.45 m, against a threshold of 3.5e-8 m.
   - **Volumes:** the totals are 12.320 m³ (V1) and 13.510 m³ (V2), equal to every authored `NetVolume` within 1e-15 m³.
   - **The 50 mm projection** is confirmed: the column footprint is ±0.25 m and the slab edge is ±0.20 m.
   - **The bbox guard** (`engineering.py:193-195`, restated) trips on exactly C01–C04 × S01 in V2, on no pair in V1, and on 20 pairs in each S1 original.
2. **PMI's existing narrow-phase options in `.venv` are not adequate on their own (V by experiment).**
   - ifcopenshell 0.9.0.post1 has four geometry libraries compiled in: `opencascade`, `cgal`, `cgal-simple` and `manifold`.
   - The `tree` clash methods are **not supported** by the only registered tree backend (`opencascade.brep`).
   - Kernel booleans via `IfcBooleanResult(INTERSECTION)` do work, but they are fuzzy:
     - OpenCASCADE returns 0 for true overlaps up to 1e-4 m deep;
     - CGAL dilates its operands by about the context precision (1e-5 m), so it reports positive volume for touching faces;
     - `cgal-simple` fails every boolean, and `manifold` fails 16–20 of 36.
   - OpenCASCADE is exact for large overlaps: it gives Ahmed's 20 original overlaps, 1.853 / 1.947 m³, to 1e-14 m³.
3. **A PMI-owned numpy + shapely narrow phase is feasible.** A scratch prototype (plane-arrangement convex-cell decomposition, plus generalised winding number, plus coplanar contact area) did the following:
   - reproduced all 20 S1 overlaps per version to within 1.1e-14 m³ of OpenCASCADE;
   - classified the 16 S4 face contacts per version as CONTACT, with contact areas equal to Ahmed's contact register (8.08 m² for V1, 8.85 m² for V2);
   - detected true overlaps of 2e-6 m and deeper, at ε_L = 1e-6 m. Behaviour at a depth of exactly ε_L is **not yet consistent** between fixtures (§5.4, §6 N7b, §8 R6);
   - rejected open, flipped, inward, two-shell, sliver and self-intersecting meshes;
   - accepted a valid non-convex dent.

   **Proposal:** a new isolated module provides a *qualified closed-polyhedron volume* and a *two-phase intersection check*:
   - the bbox broad phase is kept;
   - PMI's prototype method makes the narrow-phase decision;
   - OpenCASCADE is a cross-check only for overlaps above its blind depth;
   - the computational length tolerance is ε_L = 1e-6 m, with fail-closed preconditions.

   R0 is untouched: no edit to `geometry.py`, `engineering.py` or `adapters/ifc.py`, and a new quantity basis that no R0 consumer reads.

---

## 1. Method and reproduction

**Environment:** `.venv`, Python 3.14.7, ifcopenshell 0.9.0.post1, numpy 2.5.4, shapely and scipy present (V). Nothing was installed. There was no network access and no Speckle access.

**Scratch scripts** are in `outputs/t09/`, which is git-ignored (V: `.gitignore:10`). Run them from the repository root with `./.venv/Scripts/python.exe -B outputs/t09/<script>`.

| Script | Purpose |
|---|---|
| `t09_facts.py` | Hashes, classes, storeys, units, representation types, a restated `geometry.py::_volume` predicate set per element, volumes, bboxes, and the restated bbox guard. Writes `t09_facts.json` |
| `t09_tree_clash.py` | Probes `ifcopenshell.geom.tree` |
| `t09_boolean.py` | Pairwise `IfcBooleanResult(INTERSECTION)` volumes per kernel, plus shifted-slab controls |
| `t09_precision.py` | Kernel sensitivity to the context `Precision` and to `precision-factor` |
| `t09_occ_scan.py`, `t09_select_scan.py` | Blind depth of the OpenCASCADE boolean and of `tree.select` |
| `t09_narrow.py` | **Prototype** qualified volume and narrow phase. Scratch quality, not production code |
| `t09_controls.py` | Runs the prototype on S1/S4 and on the negative controls. Run it with `T09_EPS=1e-6` or `1e-5`; it writes `t09_controls_eps*.json`. (`t09_controls.json` is from an earlier run, before the self-intersection fix, and is superseded) |

**Persisted logs** (added after verifier finding N2) are in `outputs/t09/logs/`:
- one `<script>.log` per script above, plus `t09_controls_eps1e-6.log` and `t09_controls_eps1e-5.log`;
- `environment.log` (Python and package versions);
- `scripts_sha256.txt` (the SHA-256 of each scratch script as it was run).

All scripts were re-run on 2026-11-29 with exit code 0. The logs reproduce the script-derived numbers cited in §2, §3 and §6. Excluded are the package inventory and the library-availability flags (§3, not persisted) and the inferred items labelled I.

A further probe, `t09_probe_extra.py`, was added after verifier findings NF4 and NF5. Its output, `t09_probe_extra.log`, persists:
- the `clash_intersection_many`, `clash_collision_many` and `clash_clearance_many` refusals;
- the float64 offset values quoted in §4 and §5.4. These are scratch outputs in a git-ignored folder. They are not committed evidence; to make them durable, the lead must copy or register them.

**The prototype is not production code.** `t09_narrow.py` / `t09_controls.py` exist only to show the design is feasible. Its classifier emits only `DISJOINT`, `CONTACT`, `OVERLAP_SMALL` and `OVERLAP_LARGE`. The `CONTACT_FACE` / `CONTACT_EDGE_OR_POINT` split of §5.3 is **not implemented**; contact area is reported alongside the label, but it does not change the label.

**Independence:**
- I re-implemented PMI's predicates by reading `pmi_core/bim/geometry.py:17-59` and `engineering.py:92-109, 193-195`; I did not import or patch them.
- I did not run or import Ahmed's `s4_validate.py`. His reports are used only as the **C** side of each comparison.
- **Tessellation:** for the mesh-level predicates I used `ifcopenshell.geom.create_shape` with the default library (OpenCASCADE), exactly as PMI does. A tessellation-independent check is therefore *not* claimed.
  - This is acceptable for planar-faced solids: every S4 item is either an `IfcExtrudedAreaSolid` with a rectangle profile or an `IfcFacetedBrep`.
  - Cross-check: the four kernels agree on the C01 solid volume (0.834500000000 m³).

---

## 2. Reproduced geometry facts

### 2.1 Files and provenance

| File | SHA-256 (V) | README (C) | In the transfer ZIP (V) | Line endings (V) |
|---|---|---|---|---|
| `S4/ifc/S4_V1_computational_IFC4.ifc` | `f142bef8…7691109` | match | identical | CRLF only (428) |
| `S4/ifc/S4_V2_computational_IFC4.ifc` | `bb97ad70…08319cbc` | match | identical | CRLF only (2176) |
| `S4/inputs/accepted_prototypes/S1_V1_prototype_IFC4.ifc` | `769f9f07…8a864a86` | match (transformation report, abbreviated) | — | CRLF only |
| `S4/inputs/accepted_prototypes/S1_V2_prototype_IFC4.ifc` | `21e38e14…04e59f46` | match (abbreviated) | — | CRLF only |

These files are untracked and **not registered** in PMI (B6/D5). The CRLF-only content means a future registration must follow `docs/line_endings_and_provenance.md` (the G2 lesson). The ZIP members carry the same bytes.

### 2.2 Model structure (V; agrees with C)

| | S4 V1 | S4 V2 |
|---|---|---|
| Schema | IFC4 | IFC4 |
| Elements | 4 IfcColumn, 4 IfcBeam, 1 IfcSlab | same |
| Storeys | Level 00 (elevation 0.0), Level 01 (elevation 3.5): columns in Level 00; beams and slab in Level 01 | same (storey GlobalIds differ from V1) |
| Length unit / context `Precision` | METRE / 1e-5 | METRE / 1e-5 |
| Body representation | 9 × SweptSolid `IfcExtrudedAreaSolid` | 5 × SweptSolid (B01–B04, S01); **C01–C04: Brep `IfcFacetedBrep`** |
| Placements | identity for all 9 | identity for all 9 |
| One body, one item, no openings | yes | yes |

For comparison (V): R0 `stage5_2/controlled_frame.ifc` and `speckle_milestone/speckle_frame.ifc` declare MILLIMETRE with `Precision` 1e-5, which is 1e-8 m.

### 2.3 Per-element mesh checks and PMI's convexity predicate (V)

PMI's `_volume` predicates were restated as follows:
- exact-duplicate weld;
- every directed edge used once, with its reverse used once;
- every vertex used, and V − E + F = 2;
- vertex links form one cycle;
- a degeneracy floor of scale² × 1e-14;
- signed volume;
- a support-plane convexity check with threshold scale × 1e-8.

| Model | Element(s) | V, E, F | Closed, oriented, one shell | Volume (m³) | Authored Qto (m³) | Max convexity violation / threshold | PMI outcome (predicted) |
|---|---|---|---|---|---|---|---|
| S4 V1 | B01–B04 | 8, 18, 12 | yes | 0.504 each | NetVolume 0.504 | 0 / 5.6e-8 | valid |
| S4 V1 | C01–C04 | 8, 18, 12 | yes | 0.528 each | NetVolume 0.528 | 0 / 3.3e-8 | valid |
| S4 V1 | S01 | 8, 18, 12 | yes | 8.192 | NetVolume 8.192 | 0 / 6.4e-8 | valid |
| S4 V2 | B01–B04 | 8, 18, 12 | yes | 0.495 each | NetVolume 0.495 | 0 / 5.5e-8 | valid |
| S4 V2 | **C01–C04** | **112, 330, 220** | yes | **0.8345 each** | NetVolume 0.8345 | **0.45 m / 3.5e-8 m (48 of 220 faces violate)** | **unsupported (non-convex)** |
| S4 V2 | S01 | 8, 18, 12 | yes | 8.192 | NetVolume 8.192 | 0 / 6.4e-8 | valid |
| S1 V1 / V2 | all 9 | 8, 18, 12 | yes | gross 14.032 / 15.292 total | GrossVolume | 0 | valid (convex boxes) |

**Totals (V = C):**
- S4 V1 = **12.320 m³**, S4 V2 = **13.510 m³**;
- S1 V1 = 14.032 m³, S1 V2 = 15.292 m³.

All authored `NetVolume` values equal the mesh volume within 1e-15 m³. This is well inside `reconcile_body_volume` (`pmi_core/bim/quantities.py:253`, rel 1e-6 / abs 1e-9) and `engineering.py:113-116` (abs 1e-8).

**Consequence (I):** because the V2 column volume is a closed-mesh divergence-theorem volume, `pmi_core` would produce exactly 0.8345 m³ if the convexity gate alone were lifted. It is the gate, not the formula, that blocks V2.

### 2.4 The 50 mm projection (V = C)

The world bboxes (in metres) are:
- **V2 columns:** C01 x, y ∈ [−0.25, 0.25], z ∈ [0, 3.5]. C02–C04 are mirrored to 6.0 ± 0.25.
- **Slab S01 (unchanged from S1):** x, y ∈ [−0.2, 6.2], z ∈ [3.3, 3.5].

Each V2 corner column therefore extends **0.05 m beyond the slab edge on its two outer faces**.

Ahmed's construction is reproduced numerically:
- the shaft 0.5 × 0.5 × 3.3 = 0.825 m³ plus an L-shaped cap (0.5² − 0.45²) × 0.2 = 0.0095 m³ gives 0.8345 m³;
- the removed slab overlap is 0.45 × 0.45 × 0.2 = 0.0405 m³.

### 2.5 The milestone bbox guard (restated; V = C)

The guard uses world-coordinate tessellations (`settings.set("use-world-coords", True)`, as `engineering.py:94`). It rejects a pair when `min(hi) − max(lo) > 1e-8` on all three axes.

| Model | Pairs that trip the guard (of 36) |
|---|---|
| S1 V1 | 20: the 4 beam–beam corners, 8 beam–column, 4 beam–slab, 4 column–slab |
| S1 V2 | 20 (same pairs) |
| S4 V1 | **0**. The touching faces give overlap exactly 0, which is not greater than 1e-8 |
| S4 V2 | **4: C01–S01, C02–S01, C03–S01, C04–S01**, with overlap (0.45, 0.45, 0.20) m, although the solids are disjoint |

### 2.6 True pairwise overlaps and contacts (V; agrees with C)

| Model | True overlaps (prototype; OpenCASCADE boolean agrees to ≤1.1e-14 m³) | Overlap sum (m³) | Face contacts (pairs) | Contact area sum (m²) |
|---|---|---|---|---|
| S1 V1 | 20 | **1.853** (C: 1.853) | — | — |
| S1 V2 | 20 | **1.947** (C: 1.947) | — | — |
| S4 V1 | 0 | 0 | 16 | 8.08 (C register: 16 rows, 8.08) |
| S4 V2 | 0 | 0 | 16 pairs | 8.85 (C register: 24 surface rows, 8.85; each C0x–S01 pair has 3 surfaces: 0.09 + 0.09 + 0.2025 = 0.3825) |

The per-pair S1 overlap volumes match Ahmed's `S4_Pairwise_Intersection_Report.csv` row by row:
- 0.01125 beam–beam;
- 0.03 / 0.0375 beam–column;
- 0.36 beam–slab;
- 0.032 / 0.0405 column–slab.

---

## 3. Kernel assessment (what `.venv` can do without installing anything)

Every V in this table is backed by a persisted log in `outputs/t09/logs/`:
- the clash API: `t09_tree_clash.log` (collision and clearance) and `t09_probe_extra.log` (intersection at tolerance 0.002 and 0.0, plus collision and clearance again);
- the booleans and shifted-slab controls: `t09_boolean.log`;
- the effect of context Precision: `t09_precision.log`;
- the OpenCASCADE and CGAL depth scan: `t09_occ_scan.log`;
- `tree.select`: `t09_select_scan.log`;
- the prototype: `t09_controls_eps1e-6.log`.

The package inventory and the library availability flags (`has_geometry_library`) were run but not persisted: **V (run; output not persisted)**. `environment.log` records only the Python, ifcopenshell and numpy versions.

| Capability | Result | Label |
|---|---|---|
| Python OCC bindings (`OCC.Core`), trimesh, manifold3d, pymeshlab, open3d, CGAL Python | **not installed**. `ifcopenshell.geom.has_occ` is False | V |
| Geometry libraries compiled into ifcopenshell | `opencascade`, `cgal`, `cgal-simple` and `manifold` are True; `hybrid-cgal-simple-opencascade` is False | V |
| `ifcopenshell.geom.tree` clash API | Only the `opencascade.brep` backend is registered. `clash_intersection_many`, `clash_collision_many` and `clash_clearance_many` raise "does not support" | V |
| `tree.select(element, extend)` | At default `extend`, S1 gives the 20 overlap pairs and S4 gives 0. At extend +1e-5, S4 gives the 16 contact pairs. **But** on two unit cubes, default `extend` *misses* a 1 mm overlap, and at extend ±1e-6 it cannot tell overlap from touching from a 1e-6 gap. **Not usable as a narrow phase.** | V |
| `IfcBooleanResult(INTERSECTION)` + `create_shape(geometry_library="opencascade")` | S1: 20 / 20 pairs, exact (1.853 / 1.947 m³). S4: 0 for all touching pairs. **Blind** to true overlaps of depth ≤1e-5 m (column–slab) and ≤1e-4 m (unit cubes; 2e-4 m detected exactly). Independent of the context `Precision` (1e-5 to 1e-9 tested) | V |
| Same with `geometry_library="cgal"` | Systematic positive bias. Touching faces give 3.8e-6 m³ (C01–S01) or 1e-5 per m² of contact (cubes). An overlap of depth d is measured as about d + 1e-5 m. The bias scales with max(context `Precision`, about 1e-7 m), which suggests operand dilation by the precision (I for the mechanism). **Not usable as an exact narrow phase**, although as a detector it is conservative and never missed an overlap | V (behaviour), I (cause) |
| `cgal-simple` | Fails every boolean (36 / 36 RuntimeError) | V |
| `manifold` | 16–20 of 36 booleans fail; where it succeeds, it is biased (about 8e-4 m³ on touching S4 pairs) | V |
| Solid volume of C01 (V2) via each library | 0.834500000000 m³ in all four | V |
| numpy (+ shapely, scipy) | Sufficient for a qualified narrow phase on closed planar triangle meshes: prototype results in §2.6 and §6. Exact intersection volume for *general* (non-planar or curved) B-reps is out of scope. Performance: about 2 s for 36 pairs with ≤220 triangles (2.1 s for S4 V2, 0.3–0.5 s for the others, in `t09_controls_eps1e-6.log`); the self-intersection check is O(F²) and needs a BVH or sweep for large meshes | V (prototype), I (scaling) |
| EXPRESS rule validation | Not run (pytest not installed in any environment). Ahmed's EXPRESS 0 / 0 stays C | V (not run) |

**Conclusion (I, from the measurements above):**
- None of the bundled kernels gives an exact, tolerance-controlled answer for the decision that matters: *touching, or overlapping by more than ε?*
- OpenCASCADE errs towards false negatives (thin overlaps are missed), and CGAL errs towards false positives (contacts become overlaps).
- The decision should therefore come from a PMI-owned, tolerance-explicit method. OpenCASCADE then serves as an independent cross-check on volumes wherever the overlap depth exceeds its measured blind band (≥1e-3 m, a margin of 5× over the 2e-4 m observation).

---

## 4. How the method works (prototype, verified on scratch)

**Qualified volume** (`t09_narrow.qualify`). Each element mesh is refused unless every check passes:
1. the mesh is finite, with valid indices;
2. exact duplicate vertices are welded, and *near* duplicates (0 < distance ≤ ε_L) refuse;
3. every directed edge appears once, and its reverse appears once (closed, consistently oriented, edge-manifold);
4. every vertex link is a single cycle (vertex-manifold);
5. all vertices are used, and V − E + F = 2 (one shell, genus 0);
6. the minimum triangle height is greater than ε_L, and the relative-area floor of `geometry.py` holds (no slivers);
7. the signed volume is greater than 0 (outward orientation);
8. there is no self-intersection.

**The self-intersection test** works on triangle pairs:
- For non-incident triangle pairs, it tests every edge for a proper crossing (endpoints beyond ±ε_L of the plane, crossing point inside by more than ε_L).
- For pairs sharing one vertex, it tests only the edges not incident to that vertex.
- For edge-adjacent pairs, it tests for a coplanar fold-back.

The volume is then the divergence-theorem volume, valid for non-convex closed polyhedra.

**Narrow phase** (`t09_narrow.intersect`), for a candidate pair:
1. Clip to the bbox-overlap box. If any axis gap is below −ε_L, the pair is DISJOINT.
2. Decompose that box by the distinct face planes of both meshes. Planes are merged when their normals agree within 1e-9 and their offsets agree within ε_L. A cell is split only when it lies more than ε_L on both sides of a plane, so every resulting cell is convex and lies entirely inside or outside each solid.
3. Classify each cell by the generalised winding number of an interior point. It is inside a solid if w > 0.5.
4. The intersection volume is the sum of the volumes of the cells inside both solids. The contact area is the overlap area (shapely) of coplanar, opposite-facing boundary triangles within ε_L.
5. Enforce a cell budget (20,000). If it is exceeded, **refuse**; the check fails closed.

**Prototype limits:**
- The prototype emits only `CONTACT`. The face versus edge-or-point split of §5.3 is not implemented.
- The prototype applies ε_L in several separate places with **mixed inclusive and exclusive comparisons** (V, `t09_narrow.py` and `t09_controls.py`):
  - plane merge uses `|Δd| ≤ ε_L`, and only *within* each mesh, never between A and B;
  - cell split requires `> ε_L` on both sides;
  - the broad-phase entry tests the overlap-box extent at `> ε_L`;
  - the contact-plane test counts an offset `≤ ε_L` as coplanar;
  - the overlap gate is `volume > τ_V`.
- In addition, a nominal offset of ε_L is not exactly ε_L in float64 (V):
  - \|(3.3 − 1e-6) − 3.3\| evaluates to 1.000000000139778e-6 m;
  - \|(1 − 1e-6) − 1\| evaluates to 1.0000000000287557e-6 m.

  These values are persisted in `outputs/t09/logs/t09_probe_extra.log`. Both are greater than ε_L, so a d = ε_L fixture lands on the "beyond tolerance" side of some tests by rounding alone. At a depth of exactly ε_L the outcome therefore depends on float rounding and on the fixture (§6 N7b, §8 R6). The exact path inside the cell decomposition for the S4 shift (volume 0 although the extent exceeds ε_L) was not traced.

This is the general (arbitrary-orientation) form of exact cell partition. Ahmed's builder uses grid cells for axis-aligned boxes (C), so the method family is related. The *implementation* is independent, and it is cross-checked by OpenCASCADE booleans (§2.6) and by a rotated, non-axis-aligned control (§6).

---

## 5. Proposed design

### 5.1 Placement and R0 isolation

- **New modules only** (the names are proposals):
  - `pmi_core/bim/geometry_qualified.py`: `qualify_closed_polyhedron(...)` and the `extract_geometry_qualified(entity, record, project, evidence, *, tolerance)` entry point.
  - `pmi_core/bim/solid_intersection.py`: `broad_phase(...)` and `narrow_phase(...)`.
  - If the lead prefers to keep `pmi_core` unchanged until promotion, both live under `research/implementation/geometry_qualification/` with the same API.
- **No edits** to `pmi_core/bim/geometry.py`, `pmi_core/adapters/ifc.py`, `research/implementation/speckle_milestone/engineering.py`, or any R0 or 5.4D file.
- **Distinct output basis.** The new entry point emits a `QuantityRecord` with basis `qualified_closed_polyhedron_volume` (proposed name) and its own derivation text. That text names the tolerance, the check list and the module version.
  - `engineering.py:110-112` and `reconcile_body_volume` select only `represented_body_volume`, so **no existing consumer can pick the new value up silently** (V for the selectors; I for "no other consumer"; an implementation test must grep-assert it).
  - The import is run as today. The qualified pass then runs as a **separate post-pass over the same `ifcopenshell` model**, and its output goes to a separate `geometry_qualified.json`. `import.json` is therefore byte-identical to today's.
- **Parity on convex input.** For every element that `geometry.py` accepts, the qualified volume must equal `represented_body_volume` to a relative 1e-12. This uses the same formula and the same weld, so the parity is expected to be exact (I); it is to be tested.
- **Consumption** (later, in the T12 entry point; not part of T09): a new milestone engineering entry point uses `solid_intersection` in place of the bbox-only guard. It reads the qualified basis for non-convex elements, and requires parity for convex ones.
- **Integrity manifest.** `pmi_core/bim/geometry.py` (`109ac59e…`) and `pmi_core/adapters/ifc.py` are **not** in `.claude/skills/pmi-regression-runner/scripts/integrity_manifest.json`; only 3 `pmi_core` files are (V). I recommend that the lead add them before implementation starts. Re-recording needs lead approval.

### 5.2 Qualified closed-polyhedron volume

- Use the checks in §4, in that order, with a refusal code per check:
  - `OPEN_OR_NONMANIFOLD_EDGE`
  - `NONMANIFOLD_VERTEX`
  - `NOT_ONE_SHELL`
  - `NEAR_DUPLICATE_VERTEX`
  - `DEGENERATE_TRIANGLE`
  - `INWARD_ORIENTATION`
  - `SELF_INTERSECTION`
  - `CELL_BUDGET_EXCEEDED`
- **Domain restriction:** planar-faced items only, meaning:
  - `IfcExtrudedAreaSolid` with a polygonal or rectangle profile;
  - `IfcFacetedBrep`;
  - `IfcTriangulatedFaceSet` and `IfcPolygonalFaceSet`.

  Curved profiles and surfaces are **refused** (`CURVED_GEOMETRY_NOT_QUALIFIED`), because their tessellated volume depends on mesher deflection.
  - Observation (V for the code): `geometry.py` does not check this today. An extruded circle profile would be measured as its polygon. This is not a defect for R0 (rectangular profiles), but the qualified entry point should be stricter.
- **Genus:** Euler = 2 limits the domain to genus 0 (no through-holes). This is enough for S4; it is stated as a limitation.
- Keep the units handling of `geometry.py` (one project length unit, `_factor`, a rigid-placement check) by reusing `pmi_core.bim.quantities._factor` read-only.

### 5.3 Two-phase intersection check

**The single coincidence rule (rule C; amended after verifier finding NF10).** Every ε_L comparison in the narrow phase uses one rule:
- **Rule C:** a signed offset s is treated as exactly 0 if \|s\| ≤ ε_L. The offset s is computed in float64 from the built coordinates. It may be vertex to plane, plane to plane (normals within 1e-9), or an axis-interval gap.

Rule C applies everywhere a tolerance is compared:
- **Plane merge:** across both meshes, not only within each mesh (the prototype merges within each mesh only).
- **Cell split:** a plane splits a cell only if some cell vertex has s > ε_L and another has s < −ε_L. Vertices with \|s\| ≤ ε_L count as on the plane.
- **Broad-phase candidate test:** an axis overlap ≥ −ε_L.
- **Coplanarity in the contact test:** opposite-facing faces whose plane offset satisfies rule C are coplanar.
- **Clip box and inside test (added after verifier finding NF13/V3):** the bbox-overlap (clip) box is built under rule C. Any axis extent whose magnitude is ≤ ε_L is collapsed to exactly zero, so that axis yields no volume cell, and the clip-box walls take part in plane merge like any other plane. The inside-both test is evaluated only on cells that survive. Without this, a clip box thinner than ε_L (for example the cube at 0.9 ε_L) would itself be a sub-tolerance cell lying inside both solids.

The consequence is that **no intersection cell thinner than ε_L along a merged normal, or along a clip-box axis, can form**. The class is decided by **topology only**, never by comparing a volume with a threshold:

1. **Broad phase:** world-coordinate AABBs, as today. A pair is a candidate when the overlap on every axis is ≥ −ε_L under rule C. Touching pairs are included, so that contacts are reported.
2. **Narrow phase:** the method of §4 with rule C, on qualified meshes only. If either mesh is unqualified, refuse the pair (`UNQUALIFIED_OPERAND`).
3. **Classification (decided by these predicates alone):**
   - `OVERLAP`: **at least one cell lies inside both solids, whatever its volume.** It is reported as `OVERLAP_SMALL` / `OVERLAP_LARGE` for information only. The split is at 1e-3 × the smaller element volume, and it is not a gate.
   - `CONTACT_FACE`: no cell inside both, and the coplanar (under rule C) opposite-facing boundary overlap has positive area.
   - `CONTACT_EDGE_OR_POINT`: no cell inside both, zero face-contact area, and the boundaries meet under rule C: the bbox intervals touch on some axis, and an edge or vertex of one solid lies on the other's boundary.
   - `DISJOINT`: none of the above.
4. **τ_V is no longer a gate.** τ_V = ε_L × the largest face of the bbox-overlap box is kept only as a **reported consistency value**.
   - An `OVERLAP` whose volume is ≤ τ_V gets the diagnostic flag `thin_overlap_below_tau_v`, so that the verifier can inspect it.
   - It is **never reclassified**.
   - Volumes are reported to their measured accuracy (about 1e-14 m³, §2.6); comparisons within that accuracy are not used for any decision.
   - The contact-area sub-split (ε_L² in the earlier draft) is replaced by "positive area". Below ε_L any sliver of face area is already merged away by rule C.
5. **Penetration depth d** (the quantity the tests vary) is defined per fixture family:
   - For **parallel-face families** (cubes, S4 slab/column), d is the offset between the penetrating face plane and the penetrated face plane.
   - For the **oblique-sliver family**, d is the maximum signed distance, below the penetrated face plane, of any vertex of the penetrating solid. This is the depth along that face normal.
   - The expected class for every family is: `OVERLAP` iff d_ach > ε_L, otherwise `CONTACT_*`.
   - This holds for oblique slivers too, even though their intersection volume (proportional to d² or d³) can be far below τ_V. That is the case in which the earlier volume gate and the depth rule genuinely diverged; rule C removes the divergence by never consulting the volume.
   - **Oblique-sliver fixture (defined):** a unit cube rotated so that one corner points along −n of a box face, all three faces at about 54.7° to n. The corner penetrates that face by d. Its tip at depth d is about 2.4 d wide, so for d > ε_L the tip is also wider than ε_L and an inside-both cell can form.
   - **Expected:** `OVERLAP` for d_ach = ε_L × 1.1, and `CONTACT_EDGE_OR_POINT` for d_ach ≤ ε_L. The latter applies at d = ε_L exactly in the built coordinates, and at ε_L × 0.9.
   - **Limitation (I):** for very acute tips (width at depth d ≤ ε_L) rule C can merge the tip away. The result is then `CONTACT_*` even though d > ε_L. The implementation must document the smallest resolvable tip angle and include one acute fixture that asserts the documented behaviour; that behaviour is not assumed here.
6. **Gate:** a model qualifies only if **every** pair is `DISJOINT`, `CONTACT_FACE` or `CONTACT_EDGE_OR_POINT`. Any `OVERLAP_*`, `UNQUALIFIED_OPERAND` or `CELL_BUDGET_EXCEEDED` refuses the model.
7. **Cross-check (mandatory in tests, optional at runtime):**
   - the OpenCASCADE `IfcBooleanResult` volume must agree with the prototype within 1e-9 m³ wherever the PMI volume is ≥ 1e-3 m × the overlap-box face area;
   - for contacts, OpenCASCADE must report 0.
   - The tests also record CGAL's dilation bias, so that a change in the kernel version is noticed.
8. **Contacts are evidence, not support** (D2). The contact list is an output for Nandini. No dependency is inferred from it.

### 5.4 Computational tolerance proposal (D12): ε_L = 1e-6 m

| Input | Value | Label |
|---|---|---|
| Model units | S4: metre. R0 / speckle_frame: millimetre. All coordinates are converted to metres before checking | V |
| Declared IFC context `Precision` (IFC4: the distance below which points are considered identical) | 1e-5 in model units, so 1e-5 m for S4 and 1e-8 m for R0 | V (values), I (semantics, from the IFC4 definition; no web check made) |
| Model extent | max \|coordinate\| ≤ 6.25 m (S4) | V |
| float64 resolution at that scale | ulp(6.25) ≈ 8.9e-16 m. The observed tessellation noise is 1.8e-16 m (for example 0.20000000000000018) | V |
| Accumulated arithmetic error in plane, clip and winding computations | about 10–100 ulp, so ≤ 1e-13 m | I |
| Ahmed's coordinate snapping | 1e-9 m | C |
| Kernel blind band (OpenCASCADE boolean) | 1e-5 to 2e-4 m. CGAL dilation is about 1e-5 m | V |
| Smallest modelled feature in S4 | 0.05 m (the projection); the thinnest element is 0.2 m | V |

**Proposal:** **ε_L = 1e-6 m** (1 µm), fixed and stated in metres after unit conversion. It has these margins:
- **Above numerical noise:** it is ≥ 10⁷ × the worst-case arithmetic error at model scale, and 10³ × Ahmed's 1e-9 m snapping. Floating-point noise can therefore never create or hide a contact, **except within float error of |d| = ε_L** (R6; §4, §7 item 2a). There, a nominal offset of ε_L evaluates to slightly above or below ε_L, and the boundary rule decides the outcome.
- **Below the model's own declared precision:** it is 10 × below the S4 file `Precision` (1e-5 m). The gate is *stricter* than the file, so sub-precision overlaps are refused, not accepted. That is the fail-closed direction.
- **Below features:** it is 5 × 10⁴ × below the smallest S4 feature (0.05 m).
- **Independent of the kernel:** the kernels are not used for the decision, so their 1e-5 to 1e-4 m fuzz does not set ε_L. They are cross-checks only, above their measured blind band.

**Derived thresholds:**
- **Volume:** τ_V = ε_L × the largest face area of the bbox-overlap box, the volume of an ε_L-thick layer. For C01–S01 (V2), τ_V = 2.0e-7 m³. Since NF10 it is a **reported consistency value only, not a gate** (§5.3 items 3–4): the class is decided by rule C and cell topology, and an `OVERLAP` below τ_V is flagged, never reclassified.
- **Area:** no area threshold. The earlier ε_L² sub-split is withdrawn (verifier V1): face-contact area is classified only as positive or zero (§5.3), and no area value ever decides a class.
- **Volume reconciliation** (qualified volume against the authored `NetVolume`): this is separate from ε_L. Keep the existing `rel 1e-6 / abs 1e-9` (`quantities.py:253`). The observed difference is 1e-15.

**Fail-closed preconditions:**
- max \|coordinate\| ≤ 1e4 m, which keeps ε_L / ulp ≥ 5 × 10⁵;
- exactly one length unit;
- a rigid placement;
- a declared context `Precision` ≤ 1e-4 m. Coarser declared precision would mean the authoring tool considers 0.1 mm features identical; refuse it.

**Alternative for the lead:** ε_L = 1e-5 m, equal to the declared S4 precision. Both values were run (V; `t09_controls_eps1e-06.json` and `t09_controls_eps1e-05.json`).
- All S1 and S4 classifications are identical under both.
- The two tolerances give different results in three places. All are from `t09_controls_eps1e-6.log` and `t09_controls_eps1e-5.log`:
  1. **Strictly between the two values,** ε_L(1e-6) < d < ε_L(1e-5): the slab shift dz = −2e-6 is `OVERLAP_SMALL` (4.05e-7 m³) at 1e-6, and `CONTACT` (volume 0, area 0.3825) at 1e-5.
  2. **At d = 1e-5:** the unit cube with an overlap of depth 1e-5 is `OVERLAP_SMALL` (1.0e-5 m³) at ε_L = 1e-6, and `CONTACT` (volume 0, area 1.0) at ε_L = 1e-5. The slab shift dz = −1e-5 is `OVERLAP_SMALL` (2.025e-6 m³) at 1e-6, and `CONTACT` (volume 0, **area 0.18**) at 1e-5.
  3. **At d = 1e-6:** the unit-cube overlap of depth 1e-6 is `OVERLAP_SMALL` at ε_L = 1e-6 (volume 1.0e-6 m³, against τ_V = 1.0e-6), and `CONTACT` at 1e-5.

  The earlier statement that they "differ only for 1e-6 < d ≤ 1e-5" was therefore wrong (verifier findings C2, NF3).
- The behaviour at d = ε_L is **fixture-dependent** in the prototype:
  - at ε_L = 1e-5, the unit-cube depth-1e-5 overlap is `CONTACT`, but at ε_L = 1e-6 the depth-1e-6 cube overlap is `OVERLAP_SMALL`;
  - the S4 slab shifted by dz = ±1e-6 at ε_L = 1e-6 stays at volume 0 (`CONTACT`), but its contact area drops from 0.3825 to 0.18 m². The horizontal contact (0.2025 m²) is lost:
    - the contact test is inclusive (`≤ ε_L`);
    - but the shifted offset evaluates to 1.0000000001e-6 > ε_L, so the slab underside is no longer treated as coplanar with the column top;
    - the vertical contacts (offset 0) survive.

    The volume stays 0 through a path in the cell decomposition that I did not trace (see NF9 in §7 item 2a).
  - **The same area drop happens at ε_L = 1e-5:** the slab shift dz = −1e-5 gives volume 0, `CONTACT`, and area 0.18 instead of 0.3825. Its offset evaluates to 1.0000000000065512e-5, which is greater than ε_L.
  - By contrast, the cube offset \|(1 − 1e-5) − 1\| evaluates to 9.99999999995449e-6, which is less than ε_L. The cube keeps area 1.0 (`t09_probe_extra.log`).

  The implementation must define one rule (§7 item 2a). I recommend 1e-6 m as the more conservative choice. The single rule is now fixed as rule C (§5.3).

**Status:** this tolerance is **not AP-TOL**, has no engineering meaning and is not an approval. Acceptance requires verifier review and the negative controls of §6 (D12).

### 5.5 Output and evidence contract (proposal)

The output, `geometry_qualified.json`, carries:
- `scope: hypothetical_fixture_only` and `real_project_eligible: false`;
- the `tolerance` block: ε_L, rule C, τ_V as a reported consistency value, the preconditions, and the label "computational, not AP-TOL";
- the source SHA-256;
- the module version;
- one row per element: GlobalId, the checks passed or failed, `qualified_volume_m3` and the refusal code;
- one row per pair: the classification, intersection volume, contact area, cells and cross-check result.

The IFC GlobalId stays the element key. No Speckle `application_id` or viewer object ID is used or implied.

---

## 6. Negative and positive controls

| # | Control | Source | Expected | Prototype result (ε_L = 1e-6) | OpenCASCADE |
|---|---|---|---|---|---|
| N1 | The 20 original overlaps, S1 V1 | `S4/inputs/accepted_prototypes/S1_V1…` (read-only) | 20 × OVERLAP; sum 1.853 m³ | 20 OVERLAP_LARGE, 1.853000000 | 1.853, Δ ≤ 1.1e-14 |
| N2 | The 20 original overlaps, S1 V2 | `…S1_V2…` | 20 × OVERLAP; sum 1.947 m³ | 20 OVERLAP_LARGE, 1.947000000 | Δ ≤ 7.9e-15 |
| P1 | S4 V1 | S4 IFC | 0 overlaps; 16 face contacts | 16 CONTACT, 20 DISJOINT; area 8.08 m² | 0 |
| P2 | S4 V2 (non-convex columns; bbox guard false positive) | S4 IFC | 0 overlaps; C0x–S01 = CONTACT | 16 CONTACT, 20 DISJOINT; C0x–S01 area 0.3825 m² | 0 |
| N3 | Touching face (unit cubes) | synthetic | CONTACT_FACE, area 1 | CONTACT, area 1.0 | 0 |
| N4 | Touching edge / vertex | synthetic | CONTACT_EDGE_OR_POINT | CONTACT, area 0 | 0 |
| N5 | Small true overlap, 1e-5 m deep (1 m² face) | synthetic | OVERLAP | OVERLAP_SMALL, 1.0e-5 m³ | **0 (missed)** |
| N6 | Small true overlap, 2e-6 m deep, slab moved into the V2 column (in memory; the file is untouched) | S4 V2 mesh + shift | OVERLAP 4.05e-7 m³ | OVERLAP_SMALL 4.05e-7 | **0 (missed)** |
| N7 | Sub-tolerance overlap, depth d **< ε_L** (1e-9 and 1e-7 m) | synthetic / shift | CONTACT (by definition of ε_L) | CONTACT (cube 1e-7; slab dz −1e-9, −1e-7; contact area 0.3825 kept) | 0 |
| N7b | Overlap at **nominal d = ε_L** (1e-6 m; the achieved d is in §7 item 2a) | synthetic / shift | **Undefined in the prototype**; the implementation must fix one rule (§7 item 2a). Under rule C applied to the achieved d (§7 item 2a table):<ul><li>both overlaps (cube 1 − 1e-6, slab dz −1e-6) round **above** ε_L, so OVERLAP is expected (slab: NF9);</li><li>the cube gap (1 + 1e-6) rounds **below** ε_L, so CONTACT_FACE, area 1.0;</li><li>the slab gap (dz +1e-6) rounds **above** ε_L, so CONTACT_FACE on the vertical faces only, area 0.18.</li></ul> | <ul><li>Unit cube overlap: OVERLAP_SMALL, as expected.</li><li>S4 slab dz −1e-6: CONTACT, volume 0, area 0.18. **Wrong**: OVERLAP expected (NF9).</li><li>S4 slab dz +1e-6 (gap): CONTACT, area 0.18, matching expectation.</li><li>The cube gap at 1e-6 was not run in the prototype (only gap 1e-7 and 1e-3).</li></ul> | 0 |
| N8 | Gap 1e-3 m | synthetic | DISJOINT | DISJOINT | 0 |
| N9 | Containment (unit cube in a 3 m cube) | synthetic | OVERLAP 1.0 | OVERLAP_LARGE 1.0 | 1.0 |
| N10 | Rotated overlap (30°, not axis-aligned) | synthetic | OVERLAP | 0.2625833 m³ | 0.2625833 |
| N11 | Rotated, bboxes overlap but the solids are disjoint (the M8 false-positive case) | synthetic | DISJOINT; bbox guard trips | DISJOINT; guard trips: True | 0 |
| M1 | Open mesh (one triangle removed) | synthetic | refuse | refused (edge check) | — |
| M2 | One flipped triangle | synthetic | refuse | refused | — |
| M3 | Whole mesh inward-oriented | synthetic | refuse | refused (signed volume < 0) | — |
| M4 | Two shells in one item | synthetic | refuse | refused (Euler 4) | — |
| M5 | Degenerate sliver (a corner collapsed to 1e-9 m) | synthetic | refuse | refused (height ≤ ε_L) | — |
| M6 | Self-intersecting: a vertex pulled through the solid | synthetic | refuse | refused (2 crossings; also inward) | — |
| M7 | Self-intersecting "poke", still outward-oriented and Euler 2 | synthetic | refuse | **refused: 4 crossings**. *The first prototype missed this; see §7 R4* | — |
| M8 | Valid non-convex dent | synthetic | qualify | qualified | — |

**Still to add in the implementation** (I): the oblique-sliver family and an acute-tip sliver (§5.3 item 5; class by depth under rule C, never by volume), a genus-1 solid (refuse), a curved-profile extrusion (refuse), a near-duplicate-vertex mesh, a cell-budget overflow (refuse), and parity on R0 `controlled_frame.ifc` and `speckle_frame.ifc`.

---

## 7. Test plan and acceptance criteria (for the later implementation)

**Tests** (unittest, `.venv`; new files only, for example `tests/test_geometry_qualified.py` and `tests/test_solid_intersection.py`, or beside the research module):
1. **Unit:** each refusal code has a dedicated fixture (M1–M7 plus the additions above). Valid non-convex fixtures (M8; an L-shape like the V2 column) qualify with the exact analytic volume (to 1e-12 relative).
2. **Narrow phase:** N3–N11 with analytic expected volumes and areas.

   2a. **One boundary rule (blocking; verifier findings C2, NF10–NF12).** The implementation uses **rule C** of §5.3 (\|s\| ≤ ε_L is coincidence) in every place a tolerance is compared:
   - plane merge, across both meshes;
   - cell split;
   - the broad-phase candidate test;
   - contact coplanarity.

   The class is decided by topology alone (inside-both cell or not). **τ_V is not a gate.** A test fails if any code path re-decides a class from a volume or area threshold.

   **Families.** Three fixture families are tested: unit cubes, the S4 C01/S01 slab shift, and the oblique sliver (§5.3 item 5). Each is tested at nominal d = ε_L and at ε_L × (1 ± 10 %), on both the **overlap** and the **gap** side. The rotated pair (N10) stays a large-overlap control, because its depth is not near ε_L.

   **How d_ach is computed** (NF12):
   - For every fixture, the test computes the achieved offset d_ach **from the actual built face coordinates of the fixture**, never from a literal base value:
     - for the cubes, the moved face vertices minus the fixed face vertices;
     - for the S4 shift, the shifted tessellated S01 underside vertices minus the built C01 shaft-top level. In the S4 V2 tessellation, the C01 vertex z levels are {0.0, 3.0, 3.3, 3.5} and the S01 underside is exactly 3.3 (`t09_probe_extra.log`);
     - for the sliver, the signed distance of the built apex vertex from the built face plane.
   - The test derives the expected class from d_ach under rule C, asserts it, and records d_ach.

   **What must hold:**
   - **Classification identical across families at the OVERLAP versus CONTACT_* level** on the overlap side (both sides of ε_L) and on the gap side for d_ach ≤ ε_L (verifier V2). The CONTACT sub-class may differ by family: cubes and the S4 slab give `CONTACT_FACE`, and the oblique sliver gives `CONTACT_EDGE_OR_POINT`.
   - **On the gap side beyond ε_L,** the expected class is per family and may differ. The cube and the sliver are `DISJOINT`. The S4 slab stays `CONTACT_FACE`, because its vertical cap/slab-edge faces (offset 0) are unaffected by dz.
   - **Contact area,** for \|d_ach\| ≤ ε_L, equals that family's analytic value for the built geometry: 1.0 m² for the cubes; 0.3825 m² for S4 C01–S01, varying only by the O(ε_L × 0.45 m) change of the vertical faces' z-overlap. It must not change discontinuously within \|d_ach\| ≤ ε_L.
   - **Volume** of an `OVERLAP` must equal the analytic volume of the built geometry to 1e-12 relative or 1e-14 m³, whichever is larger. It is reported, and it never decides the class.

   **Expected results** (achieved values from `t09_probe_extra.log`; at ε_L × (1 ± 10 %), d_ach differs from ε_L by about 1e-7 m, far above float error):

   | Family | Side | Nominal d | d_ach (m) | Expected class | Expected area / volume |
   |---|---|---|---|---|---|
   | Unit cube | overlap | ε_L (built 1 − 1e-6) | 1.0000000000287557e-6 > ε_L | `OVERLAP` | volume = d_ach × 1 m² |
   | Unit cube | overlap | 1.1 ε_L / 0.9 ε_L | computed | `OVERLAP` / `CONTACT_FACE` | d_ach × 1 m² / area 1.0 |
   | Unit cube | gap | ε_L (built 1 + 1e-6) | 9.999999999177334e-7 **≤ ε_L (rounds below)** | `CONTACT_FACE` | area 1.0 |
   | Unit cube | gap | 0.9 ε_L / 1.1 ε_L | computed | `CONTACT_FACE` / `DISJOINT` | area 1.0 / — |
   | S4 slab | overlap | ε_L (dz = −1e-6) | 1.000000000139778e-6 > ε_L | `OVERLAP` (**NF9**) | ≈ 0.45 × 0.45 × d_ach ≈ 2.025e-7 m³ |
   | S4 slab | overlap | 1.1 ε_L / 0.9 ε_L | computed | `OVERLAP` / `CONTACT_FACE` | ≈ 0.2025 × d_ach / area ≈ 0.3825 |
   | S4 slab | gap | ε_L (dz = +1e-6) | 1.000000000139778e-6 **> ε_L** | `CONTACT_FACE` (vertical faces only) | area ≈ 0.18 (**matches the prototype**) |
   | S4 slab | gap | 0.9 ε_L / 1.1 ε_L | computed | `CONTACT_FACE` / `CONTACT_FACE` | area ≈ 0.3825 / ≈ 0.18 |
   | Oblique sliver | overlap | ε_L / 1.1 ε_L / 0.9 ε_L | computed | per d_ach: `OVERLAP` iff d_ach > ε_L, else `CONTACT_EDGE_OR_POINT` | analytic tip volume (reported only) |
   | Oblique sliver | gap | 0.9 ε_L / 1.1 ε_L | computed | `CONTACT_EDGE_OR_POINT` / `DISJOINT` | — |

   **Explicit fixture NF9** (from the verifier's code reading): the S4 V2 slab shifted by dz = −1e-6 at ε_L = 1e-6.
   - Since d_ach > ε_L, the correct result is a thin intersection cell of about 2.025e-7 m³, classified `OVERLAP` under rule C.
   - The **prototype reports volume 0 (`CONTACT`)**, which is wrong. The implementation must not inherit this.
   - The same applies to dz = −1e-5 at ε_L = 1e-5: d_ach = 1.0000000000065512e-5 > ε_L, so the expected result is `OVERLAP`, about 2.025e-6 m³. The prototype gives volume 0.
   - Both are mandatory fixtures. A further fixture is the acute-tip sliver required by the limitation in §5.3 item 5.
3. **Integration on teammate files (read-only, hash-checked first; skip with an explicit reason if absent):**
   - N1 and N2: 20 overlaps each, the sums 1.853 / 1.947;
   - P1 and P2: 0 overlaps;
   - the contact lists and areas equal `S4/nandini/S4_Contact_Surface_Register.csv`, aggregated per pair;
   - V2 C01–C04 qualify at 0.8345 m³;
   - totals 12.320 / 13.510.
4. **Kernel cross-check:** the OpenCASCADE `IfcBooleanResult` volume agrees within 1e-9 m³ for every overlap ≥ the blind band, and is 0 for every contact.
5. **R0 non-regression:**
   - the 83/83 baseline;
   - `check_integrity.py` shows no drift;
   - `pmi-provenance-check` shows no new mismatch;
   - the `sha256` of `pmi_core/bim/geometry.py`, `pmi_core/adapters/ifc.py` and `speckle_milestone/engineering.py` is unchanged;
   - `import.json` for R0 `controlled_frame.ifc` and the 3-element frame is byte-identical with and without the new module present;
   - the 3-element frame milestone outputs are unchanged (CPM = CP-SAT OPTIMAL 20,295 min).
6. **Parity:** for every element accepted by `geometry.py` (R0 frame, speckle_frame, S4 V1), the qualified volume equals `represented_body_volume` within 1e-12 relative.
7. **Isolation:** a grep-style test asserts that no existing module reads the basis `qualified_closed_polyhedron_volume`.

**Acceptance (the implementation, later; agrees with T09 in `task_queue.md`):**
- V1 and V2 qualify through the new entry point;
- N1/N2, N3 and N5/N6 behave as specified;
- all M controls refuse, and M8 qualifies;
- R0 and the 3-element outputs are unchanged;
- 83/83, with new tests reported separately as additions;
- a separate independent verifier review of the code, the tolerance justification and the controls.

**Not included:** scheduling (D13), engineering approval, AP-TOL, and promotion of any contact to a support link.

---

## 8. Risks, limitations and observations

- **R1: the method family is close to Ahmed's.** Cell partition is also what his builder uses (C). Mitigation: independent code, arbitrary plane orientations, and an OpenCASCADE cross-check. The verifier should review the classifier independently.
- **R2: cost.** The worst case of the plane arrangement is O(k³) cells per pair, and the self-intersection check is O(F²). For S4 this is about 2 s per model (2.1 s for V2). For larger models, add a sweep or BVH (scipy `cKDTree` is available) and keep the fail-closed cell budget.
- **R3: tessellation dependence.** Meshes come from IfcOpenShell's OpenCASCADE tessellation. For planar items this is exact up to float rounding (the four kernels agree). Curved items are refused rather than approximated.
- **R4: a prototype defect found and fixed during T09.** The first self-intersection test skipped every triangle pair that shares a vertex, so it **missed** M6 and M7. It now tests the non-incident edges of vertex-sharing pairs and the fold-backs of edge-sharing pairs. This shows why the self-intersection fixtures must be part of acceptance.
- **R5: the kernel behaviour was measured on ifcopenshell 0.9.0.post1 only.** An upgrade can change the OpenCASCADE fuzz or the CGAL dilation. The cross-check tests pin and detect this.
- **R6: inconsistent tolerance boundary in the prototype** (verifier finding C2). The ε_L comparisons listed in §4 mix `≤` and `>`, and they include a volume gate. Separately, float64 rounds a nominal ε_L offset to slightly above **or below** ε_L, depending on how the fixture is built:
- above for the overlaps 1 − 1e-6 and 3.3 ∓ 1e-6;
- **below** for the cube gap 1 + 1e-6 (9.999999999177334e-7).

At nominal d = ε_L the prototype result is therefore fixture-dependent. The unit cube overlap is OVERLAP, while the S4 overlap shift is CONTACT with its contact area dropping from 0.3825 to 0.18 m² (wrong; NF9). The fix is the single rule C with a topology-only decision (§5.3), applied to d_ach computed from the built coordinates (§7 item 2a). This does not affect any S1 or S4 classification (their depths are 0 or ≥ 0.15 m), but it must be fixed before acceptance (§7 item 2a).
- **O1:** `geometry.py`'s convexity gate is also its only protection against self-intersecting closed meshes. A self-intersecting single shell with positive signed volume (M7) passes every other `_volume` check (V by construction: M7 passes the edge, Euler, link and degeneracy checks). Lifting convexity *without* the self-intersection test would be unsafe.
- **O2:** the bbox guard's 1e-8 m threshold is in metres (world coordinates are tessellated in SI). It is consistent for mm and m models (V for `use-world-coords` + default `convert-back-units` False → metres; I that this holds for all files).
- **O3:** the S4 files are CRLF-only and untracked. Registration (D5) must not repeat G2.

---

## 9. Open questions for the lead

1. **Tolerance:** accept ε_L = 1e-6 m (recommended), or use 1e-5 m (= the declared S4 `Precision`)? Should the precondition "declared precision ≤ 1e-4 m" stay as a refusal?
2. **Location:** should the new modules go in `pmi_core/bim/` now, or under `research/implementation/geometry_qualification/` until they are promoted? And should `pmi_core/bim/geometry.py` and `pmi_core/adapters/ifc.py` be added to the integrity manifest first (a re-record needs your approval)?
3. **Basis name:** is `qualified_closed_polyhedron_volume` acceptable, and should convex elements in the V2 pipeline also use the qualified basis (with the parity test), so the basis is uniform?
4. **Runtime kernel cross-check:** should the OpenCASCADE check be test-only or also run at runtime? At runtime it adds an ifcopenshell boolean per overlapping pair; contacts cost nothing extra.
5. **Reporting band:** is the OVERLAP_SMALL / OVERLAP_LARGE split at 1e-3 × the smaller volume wanted at all? It does not affect the gate.
6. **Contact output:** should the PMI contact list be published to Nandini alongside Ahmed's register (both agree here), or kept internal as a cross-check (D2: never support)?
7. **Verifier scope:** should the verifier re-run `outputs/t09/` independently, or review only the eventual implementation and its tests?

---

## 10. What I could not verify

- **EXPRESS rule validation** of the S4 files: not run, because pytest is not installed. Ahmed's 0 / 0 stays C.
- **The internal mechanism** of the CGAL dilation and the OpenCASCADE fuzz in ifcopenshell. Only their behaviour was measured.
- **The IFC4 normative wording** of `IfcGeometricRepresentationContext.Precision`: cited from memory (I). There was no web check.
- **Ahmed's 1e-9 m coordinate snapping, and the byte-identical rebuild** of the IFCs: C only.
- **Scaling** of the prototype to larger or curved models: I only.
- **Whether any consumer outside the files read** would pick up a new quantity basis: I. The implementation must add the isolation test.
