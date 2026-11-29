# A3 - IFC-to-Construction Work Package Mapping: Validation

Built by `07_A3_Work_Package_Mapping/a3_mapping.py` from the four frozen IFC4 models and the Stage A2 audit (`06_A2_IFC_Revision_Audit/reports`). Inputs are read-only; hashes are in `A3_Input_Manifest.json`.

IFC SHA-256 equal to the A2 manifest: V1=True, V2_Columns=True, V3_Slab=True, V4_Beams=True.

## 1. Evidence classes used in all outputs

| Class | Meaning | CSV column prefix |
|---|---|---|
| VERIFIED_IFC_FACT | Read directly from the frozen IFC4 file (entity attributes, relationships, Qto_*BaseQuantities written by the Revit exporter). | `fact_` |
| DERIVED_GEOMETRY | Computed by IfcOpenShell from the exported Body geometry in project coordinates (metres); not authored in the IFC. | `derived_` |
| PROPOSED_GROUPING | Work packages and zones proposed by this stage from the PMI taxonomy rule (trade, storey, zone); not approved. | work package / zone columns |
| ENGINEERING_ASSUMPTION | Statement required for construction use that has not been approved by engineering. | `EA-xx` ids |
| UNSUPPORTED_OR_MISSING | Information that neither the IFC nor the PMI taxonomy provides. | `unsupported_activity_categories` |

## 2. Spatial structure recovered from the IFC

| Storey code | Name | Elevation (m) | GlobalId |
|---|---|---|---|
| S00 | Level 00 | 0.000 | `1w2kgyXAD2C9c7QsT4npO9` |
| S01 | Level 01 | 3.500 | `1w2kgyXAD2C9c7QsT4npsv` |
| S02 | Level 02 | 7.000 | `253hGu4yv2wvSDqXqWn7Fq` |
| S03 | Level 03 | 10.500 | `253hGu4yv2wvSDqXqWn7Fx` |

- Storeys, containment (`IfcRelContainedInSpatialStructure`) and storey GlobalIds are verified IFC facts and identical in all four versions.
- Grid: 2 `IfcGrid` instances per file; their axes coincide. Axes (project coordinates, m): A=0.000, B=6.000, C=12.000, D=18.000; 1=0.000, 2=6.000, 3=12.000, 4=18.000.
- Grid issues: none.
- `IfcZone`: 0, `IfcSpace`: 0. **No construction zones exist in the IFC.**
- Coordinate system: IFC project coordinates in metres (no `IfcMapConversion`). Element positions are **derived** from the exported Body geometry (bounding box and its centre), because the Revit exporter places every `ObjectPlacement` at the origin (A2 finding). Grid tolerance: element centre within 5 mm of an axis.

| Version | Grid reference status | Elements |
|---|---|---|
| V1 | AREA | 3 |
| V1 | INTERSECTION | 48 |
| V1 | ON_AXIS_BETWEEN | 72 |
| V2_Columns | AREA | 3 |
| V2_Columns | INTERSECTION | 48 |
| V2_Columns | ON_AXIS_BETWEEN | 72 |
| V3_Slab | AREA | 3 |
| V3_Slab | INTERSECTION | 48 |
| V3_Slab | ON_AXIS_BETWEEN | 72 |
| V4_Beams | AREA | 3 |
| V4_Beams | INTERSECTION | 48 |
| V4_Beams | ON_AXIS_BETWEEN | 72 |

Columns resolve to axis intersections (e.g. `B-2`), beams to one axis between two others (e.g. `A/1-2`), slabs to the area `A-D/1-4`. The grid reference is recorded per element as derived evidence for a future, approved zoning; it is not used to split packages.

## 3. Candidate work packages

Grouping rule from the PMI taxonomy (`default_config.yaml`, `gnn_synthetic_generator_spec.md`): IfcColumn, IfcBeam, IfcSlab -> trade `structure`, phase 2 `Frame`; one activity per **(trade, storey, zone)**. This stage keeps one package per IFC class within that group (EA-03) and one zone per storey (EA-01).

| Version | Packages | Elements assigned | Net concrete (m3) |
|---|---|---|---|
| V1 | 9 | 123 | 274.848 |
| V2_Columns | 9 | 123 | 288.510 |
| V3_Slab | 9 | 123 | 318.696 |
| V4_Beams | 9 | 123 | 286.944 |

| Work package | Storey | Class | Elements | V1 (m3) | V2 (m3) | V3 (m3) | V4 (m3) | Id status V2/V3/V4 |
|---|---|---|---|---|---|---|---|---|
| `A3-WP-S00-COL-Z01` | Level 00 | IfcColumn | 16 | 8.672 | 13.550 | 8.600 | 8.672 | STABLE/STABLE/STABLE |
| `A3-WP-S01-BEAM-Z01` | Level 01 | IfcBeam | 24 | 18.144 | 17.820 | 16.632 | 22.176 | STABLE/STABLE/STABLE |
| `A3-WP-S01-COL-Z01` | Level 01 | IfcColumn | 16 | 8.672 | 13.550 | 8.600 | 8.672 | STABLE/STABLE/STABLE |
| `A3-WP-S01-SLAB-Z01` | Level 01 | IfcSlab | 1 | 64.800 | 64.800 | 81.000 | 64.800 | STABLE/STABLE/STABLE |
| `A3-WP-S02-BEAM-Z01` | Level 02 | IfcBeam | 24 | 18.144 | 17.820 | 16.632 | 22.176 | STABLE/STABLE/STABLE |
| `A3-WP-S02-COL-Z01` | Level 02 | IfcColumn | 16 | 8.672 | 13.550 | 8.600 | 8.672 | STABLE/STABLE/STABLE |
| `A3-WP-S02-SLAB-Z01` | Level 02 | IfcSlab | 1 | 64.800 | 64.800 | 81.000 | 64.800 | STABLE/STABLE/STABLE |
| `A3-WP-S03-BEAM-Z01` | Level 03 | IfcBeam | 24 | 18.144 | 17.820 | 16.632 | 22.176 | STABLE/STABLE/STABLE |
| `A3-WP-S03-SLAB-Z01` | Level 03 | IfcSlab | 1 | 64.800 | 64.800 | 81.000 | 64.800 | STABLE/STABLE/STABLE |

Activity categories: the PMI taxonomy defines trades and phases only, **no sub-activities**. `candidate_activity_categories` is therefore empty; `formwork`, `reinforcement`, `concreting`, `inspection`, `stripping`, `curing` are listed as `unsupported_activity_categories` and need an approved taxonomy extension before use.

## 4. Revision propagation (vs V1)

`DIRECT` = the package contains elements whose IFC type changed. `INDIRECT_JOIN_GEOMETRY` = no type change, but Revit join geometry changed the exported NetVolume (A2 Section 5).

| Comparison | Level | Id | V1 (m3) | Revision (m3) | Delta (m3) | Direct | Indirect | Unchanged | Impact | A2 (m3) | Reconciled |
|---|---|---|---|---|---|---|---|---|---|---|---|
| V1->V2_Columns | package | `A3-WP-S00-COL-Z01` | 8.672 | 13.550 | 4.878 | 16 | 0 | 0 | DIRECT | n/a |  |
| V1->V2_Columns | package | `A3-WP-S01-BEAM-Z01` | 18.144 | 17.820 | -0.324 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V2_Columns | package | `A3-WP-S01-COL-Z01` | 8.672 | 13.550 | 4.878 | 16 | 0 | 0 | DIRECT | n/a |  |
| V1->V2_Columns | package | `A3-WP-S01-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V2_Columns | package | `A3-WP-S02-BEAM-Z01` | 18.144 | 17.820 | -0.324 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V2_Columns | package | `A3-WP-S02-COL-Z01` | 8.672 | 13.550 | 4.878 | 16 | 0 | 0 | DIRECT | n/a |  |
| V1->V2_Columns | package | `A3-WP-S02-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V2_Columns | package | `A3-WP-S03-BEAM-Z01` | 18.144 | 17.820 | -0.324 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V2_Columns | package | `A3-WP-S03-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V2_Columns | class | `IfcColumn` | 26.016 | 40.650 | 14.634 | 48 | 0 | 0 | DIRECT | 40.650 | True |
| V1->V2_Columns | class | `IfcBeam` | 54.432 | 53.460 | -0.972 | 0 | 72 | 0 | INDIRECT_JOIN_GEOMETRY | 53.460 | True |
| V1->V2_Columns | class | `IfcSlab` | 194.400 | 194.400 | 0.000 | 0 | 0 | 3 | NONE | 194.400 | True |
| V1->V2_Columns | total | `TOTAL` | 274.848 | 288.510 | 13.662 | 48 | 72 | 3 | DIRECT | 288.510 | True |
| V1->V3_Slab | package | `A3-WP-S00-COL-Z01` | 8.672 | 8.600 | -0.072 | 0 | 16 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S01-BEAM-Z01` | 18.144 | 16.632 | -1.512 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S01-COL-Z01` | 8.672 | 8.600 | -0.072 | 0 | 16 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S01-SLAB-Z01` | 64.800 | 81.000 | 16.200 | 1 | 0 | 0 | DIRECT | n/a |  |
| V1->V3_Slab | package | `A3-WP-S02-BEAM-Z01` | 18.144 | 16.632 | -1.512 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S02-COL-Z01` | 8.672 | 8.600 | -0.072 | 0 | 16 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S02-SLAB-Z01` | 64.800 | 81.000 | 16.200 | 1 | 0 | 0 | DIRECT | n/a |  |
| V1->V3_Slab | package | `A3-WP-S03-BEAM-Z01` | 18.144 | 16.632 | -1.512 | 0 | 24 | 0 | INDIRECT_JOIN_GEOMETRY | n/a |  |
| V1->V3_Slab | package | `A3-WP-S03-SLAB-Z01` | 64.800 | 81.000 | 16.200 | 1 | 0 | 0 | DIRECT | n/a |  |
| V1->V3_Slab | class | `IfcColumn` | 26.016 | 25.800 | -0.216 | 0 | 48 | 0 | INDIRECT_JOIN_GEOMETRY | 25.800 | True |
| V1->V3_Slab | class | `IfcBeam` | 54.432 | 49.896 | -4.536 | 0 | 72 | 0 | INDIRECT_JOIN_GEOMETRY | 49.896 | True |
| V1->V3_Slab | class | `IfcSlab` | 194.400 | 243.000 | 48.600 | 3 | 0 | 0 | DIRECT | 243.000 | True |
| V1->V3_Slab | total | `TOTAL` | 274.848 | 318.696 | 43.848 | 3 | 120 | 0 | DIRECT | 318.696 | True |
| V1->V4_Beams | package | `A3-WP-S00-COL-Z01` | 8.672 | 8.672 | 0.000 | 0 | 0 | 16 | NONE | n/a |  |
| V1->V4_Beams | package | `A3-WP-S01-BEAM-Z01` | 18.144 | 22.176 | 4.032 | 24 | 0 | 0 | DIRECT | n/a |  |
| V1->V4_Beams | package | `A3-WP-S01-COL-Z01` | 8.672 | 8.672 | 0.000 | 0 | 0 | 16 | NONE | n/a |  |
| V1->V4_Beams | package | `A3-WP-S01-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V4_Beams | package | `A3-WP-S02-BEAM-Z01` | 18.144 | 22.176 | 4.032 | 24 | 0 | 0 | DIRECT | n/a |  |
| V1->V4_Beams | package | `A3-WP-S02-COL-Z01` | 8.672 | 8.672 | 0.000 | 0 | 0 | 16 | NONE | n/a |  |
| V1->V4_Beams | package | `A3-WP-S02-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V4_Beams | package | `A3-WP-S03-BEAM-Z01` | 18.144 | 22.176 | 4.032 | 24 | 0 | 0 | DIRECT | n/a |  |
| V1->V4_Beams | package | `A3-WP-S03-SLAB-Z01` | 64.800 | 64.800 | 0.000 | 0 | 0 | 1 | NONE | n/a |  |
| V1->V4_Beams | class | `IfcColumn` | 26.016 | 26.016 | 0.000 | 0 | 0 | 48 | NONE | 26.016 | True |
| V1->V4_Beams | class | `IfcBeam` | 54.432 | 66.528 | 12.096 | 72 | 0 | 0 | DIRECT | 66.528 | True |
| V1->V4_Beams | class | `IfcSlab` | 194.400 | 194.400 | 0.000 | 0 | 0 | 3 | NONE | 194.400 | True |
| V1->V4_Beams | total | `TOTAL` | 274.848 | 286.944 | 12.096 | 72 | 0 | 51 | DIRECT | 286.944 | True |

No double counting: every element belongs to exactly one package, and package volumes are sums of NetVolume, which Revit has already reduced by the join overlaps (slab-column and slab-beam overlap stays in the slab, column-beam overlap stays in the column, per A2 Section 5). Package, class and total deltas therefore add up exactly (EA-04).

## 5. Automated checks

| Check | Passed | Detail |
|---|---|---|
| V1 element coverage | True | 123 elements, 123 assigned |
| V1 GlobalIds unique | True | 123 unique |
| V1 each element in exactly one package | True | 123 assignments |
| V1 package volumes = A2 class totals | True | packages 274.848000 m3, A2 274.848000 m3 |
| V1 IfcColumn package sum = A2 | True | 26.016000 vs 26.016000 |
| V1 IfcBeam package sum = A2 | True | 54.432000 vs 54.432000 |
| V1 IfcSlab package sum = A2 | True | 194.400000 vs 194.400000 |
| V1 element volumes = A2 inventory | True | 0 differing |
| V1 no missing NetVolume | True | 0 missing |
| V1 grid reference resolved | True | 0 unresolved |
| V1 grid definition consistent | True | 2 IfcGrid, identical axes |
| V2_Columns element coverage | True | 123 elements, 123 assigned |
| V2_Columns GlobalIds unique | True | 123 unique |
| V2_Columns each element in exactly one package | True | 123 assignments |
| V2_Columns package volumes = A2 class totals | True | packages 288.510000 m3, A2 288.510000 m3 |
| V2_Columns IfcColumn package sum = A2 | True | 40.650000 vs 40.650000 |
| V2_Columns IfcBeam package sum = A2 | True | 53.460000 vs 53.460000 |
| V2_Columns IfcSlab package sum = A2 | True | 194.400000 vs 194.400000 |
| V2_Columns element volumes = A2 inventory | True | 0 differing |
| V2_Columns no missing NetVolume | True | 0 missing |
| V2_Columns grid reference resolved | True | 0 unresolved |
| V2_Columns grid definition consistent | True | 2 IfcGrid, identical axes |
| V2_Columns package ids stable vs V1 | True | all stable |
| V3_Slab element coverage | True | 123 elements, 123 assigned |
| V3_Slab GlobalIds unique | True | 123 unique |
| V3_Slab each element in exactly one package | True | 123 assignments |
| V3_Slab package volumes = A2 class totals | True | packages 318.696000 m3, A2 318.696000 m3 |
| V3_Slab IfcColumn package sum = A2 | True | 25.800000 vs 25.800000 |
| V3_Slab IfcBeam package sum = A2 | True | 49.896000 vs 49.896000 |
| V3_Slab IfcSlab package sum = A2 | True | 243.000000 vs 243.000000 |
| V3_Slab element volumes = A2 inventory | True | 0 differing |
| V3_Slab no missing NetVolume | True | 0 missing |
| V3_Slab grid reference resolved | True | 0 unresolved |
| V3_Slab grid definition consistent | True | 2 IfcGrid, identical axes |
| V3_Slab package ids stable vs V1 | True | all stable |
| V4_Beams element coverage | True | 123 elements, 123 assigned |
| V4_Beams GlobalIds unique | True | 123 unique |
| V4_Beams each element in exactly one package | True | 123 assignments |
| V4_Beams package volumes = A2 class totals | True | packages 286.944000 m3, A2 286.944000 m3 |
| V4_Beams IfcColumn package sum = A2 | True | 26.016000 vs 26.016000 |
| V4_Beams IfcBeam package sum = A2 | True | 66.528000 vs 66.528000 |
| V4_Beams IfcSlab package sum = A2 | True | 194.400000 vs 194.400000 |
| V4_Beams element volumes = A2 inventory | True | 0 differing |
| V4_Beams no missing NetVolume | True | 0 missing |
| V4_Beams grid reference resolved | True | 0 unresolved |
| V4_Beams grid definition consistent | True | 2 IfcGrid, identical axes |
| V4_Beams package ids stable vs V1 | True | all stable |
| storey GlobalIds identical across versions | True | 4 storeys |
| class-level deltas reconcile with A2 | True | 12 class/total rows |
| every changed package classified direct/indirect | True | all classified |

## 6. Mapping exceptions and warnings

| Version | Element flag | Elements |
|---|---|---|
| V1 | A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED | 36 |
| V1 | STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE | 123 |
| V2_Columns | A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED | 36 |
| V2_Columns | STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE | 123 |
| V3_Slab | A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED | 36 |
| V3_Slab | STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE | 123 |
| V4_Beams | A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED | 36 |
| V4_Beams | STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE | 123 |

- `A2_QTO_LENGTH_CSA_UNRELIABLE_NOT_USED`: edge/corner columns whose authored `Length` / `CrossSectionArea` are wrong (A2 Section 6). This stage uses NetVolume only.
- `STRENGTH_NAME_ONLY_NOT_MACHINE_READABLE`: C30/37 appears only in the material name; no strength is inferred.
- Every package carries `PROPOSED_NOT_APPROVED` and `ZONE_IS_WHOLE_STOREY_REQUIRES_APPROVAL`.

## 7. Engineering assumptions requiring approval

| Id | Statement | Affects | Status |
|---|---|---|---|
| EA-01 | One construction zone per storey (whole floor). No pour breaks or construction joints are defined in the IFC; finer zoning needs an approved pour plan. | zone_id of every package | REQUIRES_ENGINEERING_APPROVAL |
| EA-02 | Columns are grouped with the storey that contains them in the IFC (their base storey); each column package covers the columns from that storey up to the next. | column packages | REQUIRES_ENGINEERING_APPROVAL |
| EA-03 | Beams and slabs of the same storey are separate packages (one package per IFC class) although they may be cast monolithically; merging them is an engineering decision. | beam and slab packages | REQUIRES_ENGINEERING_APPROVAL |
| EA-04 | Package concrete volume = sum of Revit-exported NetVolume, which is net of Revit join cut-backs (slabs keep slab-column and slab-beam overlap, columns keep column-beam overlap). Joined concrete is therefore counted once, in the element Revit assigns it to; reassigning it between packages (e.g. for pour planning) is an engineering decision. | net_volume_m3 | REQUIRES_ENGINEERING_APPROVAL |
| EA-05 | Trade 'structure' / phase 2 'Frame' is taken from the PMI synthetic generator taxonomy (indicative, 'to be completed and versioned'). | trade, phase | REQUIRES_ENGINEERING_APPROVAL |

Not produced by this stage: durations, costs, crew sizes, resource-feasible schedule, reinforcement quantities, formwork quantities, curing periods, precedence / construction sequence.

## 8. Decision for downstream engineering integration

**CONDITIONAL GO**

All 50 checks pass: 123/123 elements assigned exactly once in every version, package quantities reconcile with A2 at element, class and total level, package ids are stable V1-V4 (identical membership fingerprints) and every changed package is classified direct or indirect.

Conditions before scheduling use:

1. Engineering approval of EA-01 to EA-05 (zoning, column storey assignment, class-separated packages, net-of-joins quantities, taxonomy trade).
2. A sub-activity taxonomy (formwork, reinforcement, concreting, inspection, stripping, curing) must be approved and versioned before packages are split into activities.
3. Indirect (join-geometry) volume changes must be handled as exported quantity changes, not as new design scope.
4. Identity stability is demonstrated only for models from one Revit document lineage.
