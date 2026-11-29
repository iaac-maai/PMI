# S4: Geometry and topology transformation report

**Status:** HYPOTHETICAL computational representation. Allocation convention SLAB > COLUMN > BEAM (Option A, authorized by Chloe for scheduler compatibility testing). **Not engineering-approved.** AP-TOL and all 88 approvals remain PENDING.

## Inputs (unchanged, hash-verified)

| | V1 | V2 |
|---|---|---|
| Accepted prototype | `inputs/accepted_prototypes/S1_V1_prototype_IFC4.ifc` | `…/S1_V2_prototype_IFC4.ifc` |
| SHA-256 | `769f9f07…8a86` | `21e38e14…9f46` |
| Speckle version | `dc8f18a010` | `42e005c4d4` |

- **Hash records:** S1 audit, S3 register and S3 manifest (`inputs/S4_Input_Provenance.json`).
- **Originals untouched:** the S1 originals in `12_S1…/ifc_prototype/` are byte-identical before and after S4.
- **Source geometry:** read from the accepted IFC (`IfcExtrudedAreaSolid` of `IfcRectangleProfileDef`, +Z extrusion, identity placements). It was cross-checked as **identical** to the retrieved Speckle solids (S1 normalized bboxes) for 18/18 elements.
- **No manual reconstruction.**

## Method (`tools/s4_geometry.py`)

1. **Exact partition.** Space is split into the cells of the grid formed by all box coordinates (coordinates snapped to 1×10⁻⁹ m). For axis-aligned boxes this is exact.
2. **Ownership.** Each occupied cell goes to the member of the highest-priority category.
   - A cell is UNRESOLVED if that category has two members. The build stops on it rather than assigning ownership.
   - **Result: 0 unresolved cells** in V1 and V2.
3. **Same-category overlaps.**
   - Beam ∩ beam occurs in 8 cells per version, all inside column cores, so they are resolved by COLUMN priority.
   - There are no column ∩ column or slab ∩ slab overlaps.
4. **Writing the solids.**
   - Box results become `IfcExtrudedAreaSolid`, the same form as the source.
   - Non-box results become one closed `IfcFacetedBrep` (boundary cell faces, shared vertices).

## Topology and representation changes

| Element | V1 | V2 |
|---|---|---|
| **S01** | Unchanged: box, extrusion | Unchanged |
| **C01–C04** | Box trimmed: z 0–3.5 → **0–3.3**. Removed 0.032 m³ each, to S01. Still an extrusion | **Non-box.** The 0.5×0.5 shaft runs to z 3.3; above it, z 3.3–3.5, an **L-shaped cap** remains outside the slab edge (slab plan −0.2…6.2 is unchanged). Removed 0.0405 m³ each, to S01. Changed from extrusion to **`IfcFacetedBrep`**, a single closed but **non-convex** shell |
| **B01–B04** | Box trimmed: z 3.0–3.5 → **3.0–3.3**, length 6.0 → **5.6** (column face to column face). Removed 0.396 m³ each: 0.36 to S01 and 0.018 to each of its two columns | Same, length **5.5**. Removed 0.405 m³ each: 0.36 to S01 and 0.0225 to each column |

**Totals:**

| Version | Removed (gross − computational) | Computational total |
|---|---:|---:|
| V1 | 14.032 − 12.320 = **1.712 m³** | **12.320 m³** |
| V2 | 15.292 − 13.510 = **1.782 m³** | **13.510 m³** |

**What was preserved:**
- All 9 element GlobalIds (DERIVED, as in S1) and the project, site, building and storey GlobalIds of each accepted file.
- Two storeys: Level 00 (columns) and Level 01 (beams, slab).
- Containment, classes, names and tags.
- Material `IfcMaterial "C30/37"`. **Not** renamed to HA-25/P/20/XC2.
- Pset `PMI_Speckle_Source`, byte-for-byte equal values.
- Units: metre, cubic metre.

**Quantity semantics** (no double subtraction):

| Item | Accepted prototype | Computational IFC |
|---|---|---|
| `Qto_*BaseQuantities` | `GrossVolume` = original architectural gross | **`NetVolume` = represented computational solid volume** (equal to the Body volume within 1×10⁻⁸). The only authored volume |
| Original gross | in the Qto | moved to Pset `PMI_Computational_Geometry.OriginalArchitecturalGross_m3`. The name is not a quantity basis, so `pmi_core` ignores it |
| Pset `PMI_Quantities_Hypothetical` | NetVolumeHypothetical | **removed**; replaced by `PMI_Computational_Geometry` with: <ul><li>AllocationRule</li><li>RemovedIntersection_m3, RemovedTo</li><li>ComputationalSolid_m3</li><li>RepresentationType, TopologyChange</li><li>source file and SHA-256, Speckle version</li><li>Status</li></ul> |

**Why downstream code cannot subtract twice:**
- The solid is already disjoint.
- The single authored volume equals it.
- No property carries an allocation that a consumer could apply again.

**Header changes:**
- `FILE_NAME` set to the real file name (the S1 prototypes carried `/dev/null`).
- Timestamp fixed at 2026-11-29T00:00:00 for determinism.

## Outputs

| | V1 | V2 |
|---|---|---|
| File | `ifc/S4_V1_computational_IFC4.ifc` | `ifc/S4_V2_computational_IFC4.ifc` |
| SHA-256 | `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` | `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` |

## Validation (`tools/s4_validate.py`; independent of the builder)

The validator re-reads the written files, tessellates them with IfcOpenShell, and runs ray-cast point-in-mesh tests on the grid of all tessellated vertices. Full results: `S4_Geometry_Validation_Report.json`, `S4_Pairwise_Intersection_Report.csv` and `S4_Element_Quantity_Reconciliation.csv`.

| Check | V1 | V2 |
|---|---|---|
| 9 elements (4 IfcColumn, 4 IfcBeam, 1 IfcSlab) | PASS | PASS |
| 2 storeys with their original GlobalIds; containment unchanged | PASS | PASS |
| Element and spatial GlobalIds, Name/Tag, `PMI_Speckle_Source`, C30/37, units preserved | PASS | PASS |
| Closed, consistently oriented, single shell (Euler 2), no degenerate triangles | 9/9 | 9/9 |
| Positive volumes | 9/9 | 9/9 |
| Max pairwise intersection, 36 pairs (tolerance 1×10⁻⁹ m³) | **0.0** | **0.0** |
| Union(original) vs union(computational), symmetric difference | **0.0 m³** (12.320 = 12.320) | **0.0 m³** (13.510 = 13.510) |
| Element volumes vs S1 derived net (1×10⁻⁹ m³) | 9/9 RECONCILED | 9/9 RECONCILED |
| Total | 12.320 | 13.510 |
| Exactly one authored volume (`NetVolume`) equal to the Body; no `GrossVolume` | PASS | PASS |
| IfcOpenShell schema validation | 0 errors | 0 errors |
| EXPRESS rules (separate venv with pytest; negative control confirmed) | **0 issues** | **0 issues** |
| Deterministic: rebuild in a separate process | byte-identical | byte-identical |

**Validator negative control:** it finds the 20 overlapping pairs in the **original** prototypes (sum 1.853 / 1.947 m³ pairwise; union 12.320 / 13.510 m³), matching S1.

**Tolerances:**
- 1×10⁻⁹ m for coordinates and 1×10⁻⁹ m³ for volumes, plus the restated `pmi_core` convexity tolerance.
- These are computational comparison tolerances only. **They are not AP-TOL and not engineering tolerances.**
