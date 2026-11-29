# S4: Engineering geometry handover for Nandini

**From:** Ahmed (architectural geometry)
**Date:** 2026-11-29
**Model:** nine-element S1 model, Speckle `ee5d87be2f` / `a23d927f70`, V1 `dc8f18a010`, V2 `42e005c4d4`

**This is geometry only.**
- **HYPOTHETICAL:** the computational solids follow the allocation convention SLAB > COLUMN > BEAM. Chloe authorized this convention (Option A) for compatibility testing; it is **not engineering-approved**.
- **Not a formwork take-off:** a face or contact listed here does not mean formwork is or isn't needed. That is your decision, based on construction sequence, temporary works and engineering rules. Every row is marked `formwork_requirement = NOT_DETERMINED (Nandini)`.

## 1. What changed from the original model

The original Rhino/Speckle solids overlap: columns run through the slab, and beams run into the columns and the slab. The computational IFC splits that concrete so each region belongs to exactly one element.

| Element | V1 computational solid | V2 computational solid |
|---|---|---|
| S01 | Unchanged: x, y −0.2 → 6.2, z 3.3 → 3.5 | Unchanged |
| C01–C04 | 0.4 × 0.4 box, **z 0 → 3.3** (stops under the slab) | 0.5 × 0.5 shaft to z 3.3, **plus an L-shaped cap from z 3.3 to 3.5**: a 0.05 m strip outside the slab edge, because the slab was not enlarged in V2. The result is non-convex |
| B01–B04 | 0.3 × 0.3, **z 3.0 → 3.3**, between column faces: 5.6 m long | Same, but 5.5 m long |

**Volumes (m³):**

| Version | Original gross total | Computational total | Removed |
|---|---:|---:|---:|
| V1 | 14.032 | **12.320** | 1.712 |
| V2 | 15.292 | **13.510** | 1.782 |

- The **total concrete envelope is unchanged**: the union of the original solids equals the union of the computational solids exactly.
- There are no gaps and no overlaps.

**Diagrams** (`diagrams/`):
- `S4_Interface_Section_C01_B01_S01.svg`: section through C01, B01 and S01, V1 and V2;
- `S4_Interface_Plan_C01_slab_edge.svg`: the V2 cap at the slab edge;
- `S4_Plan_V1.svg`, `S4_Plan_V2.svg`.

## 2. Per-element values (examples; all 18 rows are in `S4_Element_Geometry_Summary.csv`)

| Ver | Element | Original section | Original → computational (m³) | Removed (to) | External faces (m²) | Contacts (m²) | Adjacent |
|---|---|---|---|---|---:|---:|---|
| V1 | C01 | 400×400 | 0.560 → 0.528 | 0.032 (S01) | 5.26 | 0.34 | B01, B04, S01 |
| V1 | B01 | 300×500 | 0.900 → 0.504 | 0.396 (S01 0.36; C01, C02 0.018 each) | 5.04 | 1.86 | C01, C02, S01 |
| V1 | S01 | 200 mm | 8.192 → 8.192 | none | 79.68 | 7.36 | all eight |
| V2 | C01 | 500×500 | 0.875 → 0.8345 | 0.0405 (S01) | 6.9375 | 0.5625 | B01, B04, S01 |
| V2 | B01 | 300×500 | 0.900 → 0.495 | 0.405 (S01 0.36; C01, C02 0.0225 each) | 4.95 | 1.83 | C01, C02, S01 |
| V2 | S01 | 200 mm | 8.192 → 8.192 | none | 78.91 | 8.13 | all eight |

**Reading the face data:**
- A column's −Z face at z = 0 is its **base**. No foundation element is modelled, so it is listed as EXTERNAL.
- In V2, each column cap has a small exposed top (+Z, 0.0475 m²) and touches the slab **edge** on two vertical faces (0.09 m² each).
- Beam undersides (−Z at z 3.0) and the outer slab soffit are EXTERNAL geometrically. Whether they are formed is for you to decide.

## 3. Files for you

| File | Content |
|---|---|
| `S4_Element_Geometry_Summary.csv` | 18 rows (9 elements × V1/V2). Columns:<ul><li>PMI ID, Rhino GUID, Speckle application ID, Speckle element ID (not available in bundles), IFC GlobalId</li><li>storey, material C30/37</li><li>original section and bbox, computational bbox and shape</li><li>original gross, computational volume, removed volume and who received it</li><li>external area total and per orientation (±X, ±Y, ±Z), contact total</li><li>adjacent elements, provenance</li></ul> |
| `S4_Face_Register.csv` | 168 face patches (74 in V1, 94 in V2): <ul><li>`face_id`, element, orientation, plane coordinate</li><li>neighbour (EXTERNAL or element), area</li><li>extents, shape, geometric role</li></ul> |
| `S4_Contact_Surface_Register.csv` | 40 element-to-element contacts (16 in V1, 24 in V2), with plane and area |
| `S4_Face_Contact_Register.json` | Same content, machine-readable |
| `../ifc/S4_V1_computational_IFC4.ifc`, `S4_V2_…` | The computational IFC4 files (open in any IFC viewer) |
| `../../14_S3_Integration_Handover/S3_Nandini_Engineering_Input_Request.csv` | Template for your inputs (unchanged from S3). Keep using it, keyed by `ifc_global_id`; the GlobalIds did not change |

## 4. What I am **not** providing

These are yours to determine, and all remain HYPOTHETICAL until approved:
- formwork areas;
- reinforcement;
- construction sequence and support links;
- inspection, curing and striking times;
- crews;
- calendar;
- concrete variant;
- construction method.

No value has been assumed on your behalf.

## 5. Known downstream constraints you should be aware of

These are not yours to fix:
- Agent 1's importer accepts only **convex** solids, so the V2 columns would be rejected.
- Its bounding-box overlap guard would still flag V2 columns against the slab.
- It currently requires one storey (the model keeps two, by instruction).
- It does not classify "C30/37" as a cast-in-place method; that needs your construction-method statement.

Chloe and Agent 1 are handling these points.
