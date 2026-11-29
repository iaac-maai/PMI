# A2 - IFC Revision Detection and Quantity Audit

Generated 2026-11-20T15:10:35.579428+00:00 by `06_A2_IFC_Revision_Audit/a2_ifc_audit.py` (IfcOpenShell 0.9.0.post1, Python 3.12.4).
Reference version: **V1**. Inputs were opened read-only; SHA-256 before and after the run identical: **True**.

## 1. Inputs

| Version | File | Size (bytes) | SHA-256 | Schema | MVD (header) | Schema errors | Units (L / A / V) |
|---|---|---|---|---|---|---|---|
| V1 | `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\01_Baseline_V1\PMI_Frame_V1_IFC4.ifc` | 387163 | `86fd13efb113e923566c4db143cacf328d997c63571ea20aab1fdf7f3d616881` | IFC4 | ViewDefinition [CoordinationView_V2.0, QuantityTakeOffAddOnView] | 0 | MILLI METRE / SQUARE_METRE / CUBIC_METRE |
| V2_Columns | `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\02_Revisions\V2_Columns\PMI_Frame_V2_Columns_IFC4.ifc` | 390765 | `de1e172e9580b54c6ba5b038dfb4829b92febda2c9229839eb18b57e4cf7e027` | IFC4 | ViewDefinition [CoordinationView_V2.0, QuantityTakeOffAddOnView] | 0 | MILLI METRE / SQUARE_METRE / CUBIC_METRE |
| V3_Slab | `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\02_Revisions\V3_Slab\PMI_Frame_V3_Slab_IFC4.ifc` | 390371 | `4e90937fdef09668706871e5ae0168fdfc3d3081ee513c92b3a11ca46f23b8d1` | IFC4 | ViewDefinition [CoordinationView_V2.0, QuantityTakeOffAddOnView] | 0 | MILLI METRE / SQUARE_METRE / CUBIC_METRE |
| V4_Beams | `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\02_Revisions\V4_Beams\PMI_Frame_V4_Beams_IFC4.ifc` | 381801 | `a9b8f2f6c1c07fb75ceb2b97b8aaf0ba7d74f93039dead5e4e476ab636caf7fa` | IFC4 | ViewDefinition [CoordinationView_V2.0, QuantityTakeOffAddOnView] | 0 | MILLI METRE / SQUARE_METRE / CUBIC_METRE |

Mixed project units: lengths are authored in millimetres, areas in m2 and volumes in m3. Every quantity is converted with the file's own unit assignment; raw values and units are kept in `A2_IFC_Element_Inventory.csv` (`authored_quantities_json`).

## 2. Element identity (GlobalId matching)

| Version | IfcColumn | IfcBeam | IfcSlab |
|---|---|---|---|
| V1 | 48 | 72 | 3 |
| V2_Columns | 48 | 72 | 3 |
| V3_Slab | 48 | 72 | 3 |
| V4_Beams | 48 | 72 | 3 |

| Comparison | UNCHANGED | MODIFIED | ADDED | REMOVED | IDENTITY_CONFLICT | UNMATCHED_CANDIDATE |
|---|---|---|---|---|---|---|
| V1->V2_Columns | 3 | 120 | 0 | 0 | 0 | 0 |
| V1->V3_Slab | 0 | 123 | 0 | 0 | 0 | 0 |
| V1->V4_Beams | 51 | 72 | 0 | 0 | 0 | 0 |

- GlobalId sets identical in all four files: **True**.
- For every matched GlobalId the IFC class, Revit element tag (`Tag`), `ObjectPlacement` and the plan centre of the exported body were also compared (tolerance 0.5 mm). Rows that fail any of these: **0** (see `A2_GlobalId_Comparison.csv`).
- Note: the Revit exporter writes every `ObjectPlacement` at the origin (0,0,0) and positions the body through the mapped representation, so placement alone cannot distinguish elements; the geometry plan centre is the effective positional check.
- Matching counts alone were not used as evidence: each element is matched on its own GlobalId and then cross-checked on tag and location.

## 3. Change classification

`DIRECT_TYPE_CHANGE` = the element's IFC type (section) changed. `INDIRECT_GEOMETRY_CHANGE` = same type, but its exported body and quantities changed.

| Comparison | Class | Kind | Extents change (x, y, z m) | Authored volume change | Elements |
|---|---|---|---|---|---|
| V1->V2_Columns | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (0.300,5.600,0.400) -> (0.300,5.500,0.400) | 0.6720 -> 0.6600 | 18 |
| V1->V2_Columns | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (0.300,5.600,0.600) -> (0.300,5.500,0.600) | 0.8400 -> 0.8250 | 18 |
| V1->V2_Columns | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (5.600,0.300,0.400) -> (5.500,0.300,0.400) | 0.6720 -> 0.6600 | 18 |
| V1->V2_Columns | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (5.600,0.300,0.600) -> (5.500,0.300,0.600) | 0.8400 -> 0.8250 | 18 |
| V1->V2_Columns | IfcColumn | DIRECT_TYPE_CHANGE | (0.400,0.400,3.300) -> (0.500,0.500,3.300) | 0.5280 -> 0.8250 | 12 |
| V1->V2_Columns | IfcColumn | DIRECT_TYPE_CHANGE | (0.400,0.400,3.500) -> (0.500,0.500,3.500) | 0.5440 -> 0.8500 | 24 |
| V1->V2_Columns | IfcColumn | DIRECT_TYPE_CHANGE | (0.400,0.400,3.500) -> (0.500,0.500,3.500) | 0.5520 -> 0.8625 | 12 |
| V1->V3_Slab | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (0.300,5.600,0.400) -> (0.300,5.600,0.350) | 0.6720 -> 0.5880 | 18 |
| V1->V3_Slab | IfcBeam | INDIRECT_GEOMETRY_CHANGE | (5.600,0.300,0.400) -> (5.600,0.300,0.350) | 0.6720 -> 0.5880 | 18 |
| V1->V3_Slab | IfcBeam | INDIRECT_GEOMETRY_CHANGE | extents unchanged | 0.8400 -> 0.7980 | 36 |
| V1->V3_Slab | IfcColumn | INDIRECT_GEOMETRY_CHANGE | (0.400,0.400,3.300) -> (0.400,0.400,3.250) | 0.5280 -> 0.5200 | 12 |
| V1->V3_Slab | IfcColumn | INDIRECT_GEOMETRY_CHANGE | extents unchanged | 0.5440 -> 0.5400 | 24 |
| V1->V3_Slab | IfcColumn | INDIRECT_GEOMETRY_CHANGE | extents unchanged | 0.5520 -> 0.5500 | 12 |
| V1->V3_Slab | IfcSlab | DIRECT_TYPE_CHANGE | (18.000,18.000,0.200) -> (18.000,18.000,0.250) | 64.8000 -> 81.0000 | 3 |
| V1->V4_Beams | IfcBeam | DIRECT_TYPE_CHANGE | (0.300,5.600,0.400) -> (0.300,5.600,0.500) | 0.6720 -> 0.8400 | 18 |
| V1->V4_Beams | IfcBeam | DIRECT_TYPE_CHANGE | (0.300,5.600,0.600) -> (0.300,5.600,0.700) | 0.8400 -> 1.0080 | 18 |
| V1->V4_Beams | IfcBeam | DIRECT_TYPE_CHANGE | (5.600,0.300,0.400) -> (5.600,0.300,0.500) | 0.6720 -> 0.8400 | 18 |
| V1->V4_Beams | IfcBeam | DIRECT_TYPE_CHANGE | (5.600,0.300,0.600) -> (5.600,0.300,0.700) | 0.8400 -> 1.0080 | 18 |

| Comparison | Intended class | Direct (type) changes found | All and only the intended class |
|---|---|---|---|
| V1->V2_Columns | IfcColumn | {'IfcColumn': 48} | True |
| V1->V3_Slab | IfcSlab | {'IfcSlab': 3} | True |
| V1->V4_Beams | IfcBeam | {'IfcBeam': 72} | True |

## 4. Quantities

Authored = `Qto_*BaseQuantities.NetVolume` written by the Revit IFC exporter. Geometry = volume of the exported `Body` solid computed by IfcOpenShell. Reported = `04_Documentation/IFC_Validation_Report.md`.

| Version | Class | Count | Missing authored | Authored (m3) | Geometry (m3) | Reported (m3) | Delta vs V1 authored (m3) | Reconciled |
|---|---|---|---|---|---|---|---|---|
| V1 | IfcColumn | 48 | 0 | 26.016 | 26.016 | 26.016 | 0.000 | True |
| V1 | IfcBeam | 72 | 0 | 54.432 | 54.432 | 54.432 | 0.000 | True |
| V1 | IfcSlab | 3 | 0 | 194.400 | 194.400 | 194.400 | 0.000 | True |
| V2_Columns | IfcColumn | 48 | 0 | 40.650 | 40.650 | 40.650 | 14.634 | True |
| V2_Columns | IfcBeam | 72 | 0 | 53.460 | 53.460 | 53.460 | -0.972 | True |
| V2_Columns | IfcSlab | 3 | 0 | 194.400 | 194.400 | 194.400 | 0.000 | True |
| V3_Slab | IfcColumn | 48 | 0 | 25.800 | 25.800 | 25.800 | -0.216 | True |
| V3_Slab | IfcBeam | 72 | 0 | 49.896 | 49.896 | 49.896 | -4.536 | True |
| V3_Slab | IfcSlab | 3 | 0 | 243.000 | 243.000 | 243.000 | 48.600 | True |
| V4_Beams | IfcColumn | 48 | 0 | 26.016 | 26.016 | 26.016 | -0.000 | True |
| V4_Beams | IfcBeam | 72 | 0 | 66.528 | 66.528 | 66.528 | 12.096 | True |
| V4_Beams | IfcSlab | 3 | 0 | 194.400 | 194.400 | 194.400 | 0.000 | True |

- Elements with a missing authored volume: **0** (none substituted).
- Elements whose authored NetVolume differs from the geometry volume by > 1e-6 m3: **0**.
- Where both are exported, `GrossVolume` equals `NetVolume`: **True**. The exported volumes are therefore *after* Revit's join cut-backs; the IFC holds no uncut (nominal) volume.
- Authored and geometry volumes agree because the exporter computes the quantities from the same joined body it writes: the geometry value confirms the export is self-consistent; it is **not** an independent check of the Revit design intent.

## 5. Investigation of the unexpected volume changes

Dimensions read back from each file's own geometry (mode over elements):

| Version | Column width (m) | Column net heights (m) | Beam clear length (m) | Beam depths (m) | Slab thickness (m) | Storey height (m) | Bay (m) |
|---|---|---|---|---|---|---|---|
| V1 | 0.4 | [3.3, 3.5] | 5.6 | [0.4, 0.6] | 0.2 | 3.5 | 6.0 |
| V2_Columns | 0.5 | [3.3, 3.5] | 5.5 | [0.4, 0.6] | 0.2 | 3.5 | 6.0 |
| V3_Slab | 0.4 | [3.25, 3.5] | 5.6 | [0.35, 0.6] | 0.25 | 3.5 | 6.0 |
| V4_Beams | 0.4 | [3.3, 3.5] | 5.6 | [0.5, 0.7] | 0.2 | 3.5 | 6.0 |

Checks (all computed from the table above, tolerance 1 mm):

- V1: beam clear length = bay - column width: **True**; shortest column = storey height - slab thickness: **True**; full beam depth - cut beam depth = slab thickness: **True**.
- V2_Columns: beam clear length = bay - column width: **True**; shortest column = storey height - slab thickness: **True**; full beam depth - cut beam depth = slab thickness: **True**.
- V3_Slab: beam clear length = bay - column width: **True**; shortest column = storey height - slab thickness: **True**; full beam depth - cut beam depth = slab thickness: **True**.
- V4_Beams: beam clear length = bay - column width: **True**; shortest column = storey height - slab thickness: **True**; full beam depth - cut beam depth = slab thickness: **True**.

Findings:

1. **No model regeneration.** All four files carry the same 123 GlobalIds with the same Revit tags and plan centres; the revisions are edits of the same elements, not re-created ones.
2. **Intersections (Revit join geometry) explain every indirect change.** Columns are cut by the slabs over the slab depth (full height only outside the slab edge), beams are trimmed between column faces and cut by the slab above. Hence:
   - V2 (columns 400->500 mm): beam clear length 5.6 -> 5.5 m, i.e. each beam loses the extra column width, so beam volume falls although beams were not edited.
   - V3 (slab 200->250 mm): shortest column 3.3 -> 3.25 m and cut beam depth 0.4 -> 0.35 m: the thicker slab removes more column and beam concrete.
   - V4 (beams 600->700 mm deep): beams hang below the slab, columns and slabs keep their geometry, so only beam volume changes.
3. **Not quantity computation or export behaviour.** Authored NetVolume equals the geometry volume element by element, and IFC4 and IFC2X3 totals agree (existing validator). The deltas come from the geometry Revit hands to the exporter, which already contains the join cuts.
4. **Join priority decides who owns overlap concrete.** The slab keeps its full volume (18 x 18 x thickness per storey) and columns/beams lose the shared concrete. Downstream tests must therefore compare total concrete or account for joins; a class-isolated delta is not the net design change.

## 6. Authored quantity anomalies

Checks on authored `Length` / `CrossSectionArea` (columns, beams): both present, `Length` equal to the body extent along the member axis (1 mm), and `Length x CrossSectionArea` equal to the authored `NetVolume` (1e-4 m3). Elements failing: **144**.

| Version | Class | Elements | Typical example |
|---|---|---|---|
| V1 | IfcColumn | 36 | 253hGu4yv2wvSDqXqWn7F2: Length missing |
| V2_Columns | IfcColumn | 36 | 253hGu4yv2wvSDqXqWn7F2: Length missing |
| V3_Slab | IfcColumn | 36 | 253hGu4yv2wvSDqXqWn7F2: Length missing |
| V4_Beams | IfcColumn | 36 | 253hGu4yv2wvSDqXqWn7F2: Length missing |

Failure reasons in V1: Length missing x12; Length 0.400 m != body axis extent 3.500 m x24.

All failing elements are columns at the slab edge or corner, i.e. only partly cut by the slab. Their exported body is no longer a single prismatic extrusion and the exporter derives `Length` / `CrossSectionArea` from the wrong direction (or omits `Length`). `NetVolume` is unaffected (it equals the geometry volume). **Use only `NetVolume` downstream; do not use column `Length` / `CrossSectionArea` from these files.**

## 7. Materials

| Version | Class | Association entity | Material name(s) | Contains C30/37 | Machine-readable strength found | Status |
|---|---|---|---|---|---|---|
| V1 | IfcBeam | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (72) |
| V1 | IfcColumn | IfcMaterial | Concrete, Cast-in-Place - C30/37 | True | False | PASS (1) |
| V1 | IfcColumn | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (47) |
| V1 | IfcSlab | IfcMaterialLayerSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (3) |
| V2_Columns | IfcBeam | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (72) |
| V2_Columns | IfcColumn | IfcMaterial | Concrete, Cast-in-Place - C30/37 | True | False | PASS (1) |
| V2_Columns | IfcColumn | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (47) |
| V2_Columns | IfcSlab | IfcMaterialLayerSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (3) |
| V3_Slab | IfcBeam | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (72) |
| V3_Slab | IfcColumn | IfcMaterial | Concrete, Cast-in-Place - C30/37 | True | False | PASS (1) |
| V3_Slab | IfcColumn | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (47) |
| V3_Slab | IfcSlab | IfcMaterialLayerSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (3) |
| V4_Beams | IfcBeam | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (72) |
| V4_Beams | IfcColumn | IfcMaterial | Concrete, Cast-in-Place - C30/37 | True | False | PASS (1) |
| V4_Beams | IfcColumn | IfcMaterialProfileSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (47) |
| V4_Beams | IfcSlab | IfcMaterialLayerSetUsage | Concrete, Cast-in-Place - C30/37 | True | False | PASS (3) |

- Elements passing (exactly one material whose name contains C30/37): **492 / 492**. Material names used by structural elements: `Concrete, Cast-in-Place - C30/37`.
- `IfcMaterial` entities per file: V1=['Concrete, Cast-in-Place - C30/37']; V2_Columns=['Concrete, Cast-in-Place - C30/37']; V3_Slab=['Concrete, Cast-in-Place - C30/37']; V4_Beams=['Concrete, Cast-in-Place - C30/37']. `IfcMaterialProperties` entities per file: V1=0, V2_Columns=0, V3_Slab=0, V4_Beams=0.
- Machine-readable strength properties found (material properties, element or type psets matching compressive/strength/fck/grade): **0**.
- Conclusion: the 30 MPa compressive strength set in the Revit structural asset is **not exported**. C30/37 is present only as text in the material name and must not be read as a machine-readable property.

## 8. Suitability and verdict

**Verdict: CONDITIONAL GO**

Blocking issues: none.

Evidence for use in downstream quantity and schedule-impact testing:

- Schema errors per file: V1=0, V2_Columns=0, V3_Slab=0, V4_Beams=0.
- V1->V2_Columns: 123 of 123 GlobalIds matched (unchanged 3, modified 120, added 0, removed 0, identity conflicts 0, unmatched candidates 0).
- V1->V3_Slab: 123 of 123 GlobalIds matched (unchanged 0, modified 123, added 0, removed 0, identity conflicts 0, unmatched candidates 0).
- V1->V4_Beams: 123 of 123 GlobalIds matched (unchanged 51, modified 72, added 0, removed 0, identity conflicts 0, unmatched candidates 0).
- Class volume totals reconcile with `IFC_Validation_Report.md` (0.0005 m3): True.
- Missing authored volumes: 0; authored vs geometry mismatches: 0.
- Direct type changes confined to the intended class: True.

Conditions / unresolved issues:

- Revisions propagate to non-edited classes through Revit join geometry (Section 5); schedule-impact tests must treat these as real exported quantity changes, or compare total concrete, not attribute them to new work.
- Authored `Length` / `CrossSectionArea` base quantities are missing or wrong for 144 element instances across the four files (V1=36, V2_Columns=36, V3_Slab=36, V4_Beams=36); use `NetVolume` only (Section 6).
- Concrete strength C30/37 is name-only; no machine-readable fck in the IFC.
- Material association entity is not uniform within a class (V1 IfcColumn, V2_Columns IfcColumn, V3_Slab IfcColumn, V4_Beams IfcColumn): e.g. one IfcColumn uses a direct IfcMaterial while the others use IfcMaterialProfileSetUsage. The material name is the same, but parsers must handle both forms.
- The IFC4 files declare `ViewDefinition [CoordinationView_V2.0, QuantityTakeOffAddOnView]` in the header (an IFC2X3 MVD label), i.e. they are not IFC4 Reference View / Design Transfer View exports. Schema validation passes, but MVD-specific checkers may reject or treat them differently.
- Exported volumes are net of joins; no nominal/gross volume is available in the IFC. Any nominal value must be computed and labelled separately.
- All four models come from one Revit document lineage, so stable GlobalIds are expected here; identity matching has not been tested against independently re-authored models.

Not in scope and not produced: reinforcement quantities, formwork areas, durations.
