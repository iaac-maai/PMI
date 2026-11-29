# S4: Computational IFC vs Agent 1's existing engine (Phase 1.4)

**Source:** `iaac-maai/PMI` `origin/main` **`72d1f5d`**. This is still the latest commit: `git fetch` on 2026-11-29 returned nothing newer, and the S3 extraction has not been pushed.

**Method:** static reading only. The engine was **not executed and not modified**. Restated predicates were evaluated on the computational IFCs in `S4_Geometry_Validation_Report.json`.

**Resolving the intersections does not resolve the other scheduler restrictions.**

## Classification

| # | Requirement (Agent 1 code) | V1 computational | V2 computational | Basis |
|---|---|---|---|---|
| 1 | No positive overlap between solids | **PASS**: 0.0 m³, 36 pairs | **PASS**: 0.0 m³ | CONFIRMED by independent validation |
| 2 | Bounding-box overlap guard `engineering.py:193-195` | **PASS**: no bbox pairs overlap | **FAIL**: C01–S01, C02–S01, C03–S01, C04–S01. The cap's bbox reaches z 3.5 and overlaps the slab bbox, although the solids are disjoint (Agent 2 finding M8) | INFERRED from source code (guard restated) |
| 3 | Body item type in {IfcExtrudedAreaSolid, IfcTessellatedFaceSet, IfcFacetedBrep}, one item, no openings `pmi_core/bim/geometry.py:68-73` | PASS | PASS (C01–C04 are IfcFacetedBrep) | INFERRED |
| 4 | Closed manifold single shell `geometry.py:17-43` | PASS (restated check) | PASS | INFERRED |
| 5 | **Convex solid** `geometry.py:55-58` | PASS: 9/9 convex | **FAIL**: C01–C04 non-convex, so the importer returns `unsupported`; there is no `represented_body_volume`, and `engineering.py:110` would raise | INFERRED (restated) |
| 6 | Exactly one IfcBuildingStorey `engineering.py:64` | **FAIL** (2 storeys, preserved by instruction) | **FAIL** | INFERRED |
| 7 | Material classified CR05 cast-in-place `classification.py:11-13,72`; `construction/engine.py:142` | **FAIL**: "C30/37" maps to CR06, so no packages | **FAIL** | INFERRED |
| 8 | Authored NetVolume equals represented body volume `engineering.py:113-116` | PASS: equal to 1×10⁻⁸ | PASS for boxes; moot for C01–C04 (no body volume, see #5) | CONFIRMED value equality; consumption INFERRED |
| 9 | Placement quantity: single-material element may use `net_volume` (`construction/engine.py:23-32`); estimation uses the body volume | Consistent (same value), so no double subtraction | as #8 | INFERRED |
| 10 | Units scale (metre vs Agent 1's millimetre) `bim/quantities.py` | Expected OK | Expected OK | UNVERIFIED (needs an authorized importer run) |
| 11 | Concrete specification `HA-25/P/20/XC2` only `engineering.py:154` | **Blocker**: C30/37 is preserved and not renamed | same | INFERRED (manifest-level; Nandini/Chloe) |
| 12 | Registered source and manifest SHA-256 `application.py:13-16` | **Blocker**: S4 hashes not registered | same | INFERRED (Agent 1 change, after Chloe's authorization) |
| 13 | Engineering manifest per GlobalId (formwork, rebar, holds, support links) | **Missing** (Nandini) | same | INFERRED |
| 14 | Identity: `speckle_identity.py` expects an IFC-upload bundle with `IFC GUID` | Not applicable to the Rhino bundles; offline join by GlobalId (preserved) | same | INFERRED |
| 15 | Agent 1 repository G2 (committed LF `speckle_frame.ifc` ≠ registered hash) | Open at `72d1f5d` | | CONFIRMED by blob hash (S3) |

**Summary:**
- **V1** now meets every *geometric* predicate: disjoint, convex extrusions, and no bbox overlaps. It still fails on **storey count (#6)**, **material classification (#7)**, **concrete specification (#11)**, **registration (#12)** and **missing engineering inputs (#13)**.
- **V2** additionally fails **convexity (#5)** and the **bbox guard (#2)**, because the V2 columns protrude 0.05 m beyond the unchanged slab edge.

## Options for the V2 geometry blockers (decision: Chloe; none applied)

| Option | Effect | Assessment |
|---|---|---|
| A. Agent 1 accepts non-convex closed solids, or tests real solid intersection instead of bboxes | No model change | Scheduler change; Agent 1's decision |
| B. Give the protruding caps to S01 instead | C0x become boxes to z 3.3, but S01 becomes non-convex (slab plus four edge strips) and is rejected by the convexity check | Moves the blocker to the slab and violates "preserve the slab solid"; does not help |
| C. Split each V2 column into shaft + cap elements | 13 elements, not 9 | Breaks the 9-element identity; **not done** |
| D. Enlarge the slab in V2 to cover the 500×500 columns | Changes architectural geometry and the accepted V2 | **Not allowed** (preserve V2) |

The recommendation is A, or running V1 only through the existing engine until Agent 1 decides.
