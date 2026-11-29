# S3: IFC4 prototype register (V1 and V2)

**Status:** HYPOTHETICAL PROTOTYPE. These files are not canonical, not engineering-approved, and have never been passed to the scheduler.

**Accepted files:** byte-exact copies of the S1 originals. They were **not** regenerated in place.

**Machine-readable record:** `S3_IFC_Prototype_Register.json`, with every pset, Qto, container, material, bbox and re-measured volume per element.

## Files

| | V1 | V2 |
|---|---|---|
| File | `source/12_S1_Speckle_Interoperability/ifc_prototype/S1_V1_prototype_IFC4.ifc` | `…/S1_V2_prototype_IFC4.ifc` |
| SHA-256 | `769f9f07912f042a192e62c54703a0cd0119222c3207cbfef12dc795a8864a86` | `21e38e147b3e357fb16c790de39475ee1f5701b378c0e1341fa47e1704e59f46` |
| Size | 22,626 bytes | 22,566 bytes |
| Schema | IFC4 (`ViewDefinition[DesignTransferView]`) | IFC4 |
| Source Speckle | `ee5d87be2f` / `a23d927f70` / `dc8f18a010` | `ee5d87be2f` / `a23d927f70` / `42e005c4d4` |
| Elements | 9: 4 IfcColumn, 4 IfcBeam, 1 IfcSlab | 9: same classes |
| Units | LENGTHUNIT metre, VOLUMEUNIT cubic metre (no area unit) | same |
| Spatial structure | IfcProject → IfcSite → IfcBuilding → IfcBuildingStorey `Level 00` (z 0.0) and `Level 01` (z 3.5) | same |
| Containment | C01–C04 in Level 00; B01–B04 and S01 in Level 01. 9/9 elements have exactly one container | same |
| Material | Single `IfcMaterial` "C30/37", category "concrete", for all nine elements | same |
| Custom psets | `PMI_Speckle_Source` (PMI_ID, Speckle project/model/version/application IDs, GlobalIdProvenance, StructuralClassProvenance, Section, Status); `PMI_Quantities_Hypothetical` (NetVolumeHypothetical, NetAllocationRule) | same |
| Quantity sets | `Qto_ColumnBaseQuantities` / `Qto_BeamBaseQuantities` / `Qto_SlabBaseQuantities`, holding **GrossVolume only** | same |
| Geometry | `Body` / `SweptSolid` / `IfcExtrudedAreaSolid`, rebuilt from the retrieved axis-aligned boxes | same |
| Schema validation | `ifcopenshell.validate` 0.9.0.post1: **0 errors** (re-run in S3; equals the original audit) | **0 errors** |
| EXPRESS rules | **Not run.** The validator needs `pytest`, which is not installed in the accepted environment and was not added | Not run |
| Reproducibility | Re-run of `s1_ifc_prototype.py` on a scratch copy: **byte-identical**; audit JSON identical | byte-identical |

## GlobalId methodology

- **Element GlobalIds are DERIVED:** `ifcopenshell.guid.compress(UUID(application_id).hex)`, where `application_id` is the Rhino object GUID. 18/18 rows were re-checked in S3. They are **stable from V1 to V2**.
- They are not source GlobalIds. The Rhino/Speckle source has no GlobalId, and every element records this in `PMI_Speckle_Source.GlobalIdProvenance`.
- **Non-element GlobalIds** (project, site, building, storeys, relationships, psets) come from `uuid5(namespace, "S1|<version>|<class>|<entity id>")`. They are therefore **different in V1 and V2**.
  - Storey GlobalIds: V1 `0miDfXgZLIxvNDdFmFztXs` / `0SGn$ecEPPQQ4Rxy4eewgn`; V2 `0kqmGD34LOkAs2I_ttzvm$` / `3MohjdSx9JpuC3UfxFaIWO`.
  - **Never join versions by storey GlobalId.**

## Quantities: authored, connector-computed and derived

| Quantity | Class | Where it lives | V1 total | V2 total |
|---|---|---|---:|---:|
| Element dimensions | **AUTHORED** (Rhino solids, `model/authored_V*.json`) | `.3dm` source | n/a | n/a |
| Reference gross | REFERENCE (analytic, from authored dimensions) | `reference/S1_Reference_Quantity_Register.csv` | 14.032 | 15.292 |
| Rhino Brep volume | DERIVED by Rhino from the authored solid | S1 reconciliation | 14.032 | 15.292 |
| Speckle `volume` | **CONNECTOR-COMPUTED** | bundle `connector_properties.volume` | 14.032 | 15.292 |
| IFC `Qto_*.GrossVolume` | Connector value **transcribed** by the PMI script | IFC | 14.032 | 15.292 |
| IFC geometry volume | DERIVED (IfcOpenShell re-measurement in S3) | computed | 14.032 | 15.292 |
| Display-mesh volume | DERIVED by the PMI audit | S1 reconciliation | 14.0320006 | 15.2920027 |
| Net volume | DERIVED by PMI; HYPOTHETICAL rule SLAB > COLUMN > BEAM | IFC pset `PMI_Quantities_Hypothetical`, normalized JSON | 12.320 | 13.510 |
| Authored quantity takeoff | NOT_APPLICABLE | Rhino has none | | |

All 18 element rows and both totals are **RECONCILED** within 1×10⁻⁶ m³ (`S3_Quantity_Reconciliation.csv`). They agree with S1 and with Nandini's independent totals.

The union overlap of the gross solids is 1.712 m³ (V1) and 1.782 m³ (V2). The pairwise overlaps sum to more than this (1.853 / 1.947 m³) because the beam–beam–column regions inside the column cores are counted more than once.

## Original validation reports (unchanged)

- `source/12_S1_Speckle_Interoperability/ifc_prototype/S1_IFC_Prototype_Audit.json`
- S1 tests `test_ifc_prototype_globalids_marked_derived` (S3 re-run: OK)
- `evidence/S3_IFC_Reproduction_Check.json` (S3 re-run on a scratch copy)
