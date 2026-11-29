# IFC Validation Report

Generated 2026-11-20 15:52 by scripts/validate_ifc.py

## Files

| Version | File | Schema | Schema errors | Passed | Columns | Beams | Slabs |
|---|---|---|---|---|---|---|---|
| V1 | PMI_Frame_V1_IFC2X3.ifc | IFC2X3 | 0 | yes | 48 | 72 | 3 |
| V1 | PMI_Frame_V1_IFC4.ifc | IFC4 | 0 | yes | 48 | 72 | 3 |
| V2_Columns | PMI_Frame_V2_Columns_IFC2X3.ifc | IFC2X3 | 0 | yes | 48 | 72 | 3 |
| V2_Columns | PMI_Frame_V2_Columns_IFC4.ifc | IFC4 | 0 | yes | 48 | 72 | 3 |
| V3_Slab | PMI_Frame_V3_Slab_IFC2X3.ifc | IFC2X3 | 0 | yes | 48 | 72 | 3 |
| V3_Slab | PMI_Frame_V3_Slab_IFC4.ifc | IFC4 | 0 | yes | 48 | 72 | 3 |
| V4_Beams | PMI_Frame_V4_Beams_IFC2X3.ifc | IFC2X3 | 0 | yes | 48 | 72 | 3 |
| V4_Beams | PMI_Frame_V4_Beams_IFC4.ifc | IFC4 | 0 | yes | 48 | 72 | 3 |

## Failed checks and notes

None.

## IFC4 vs IFC2X3 consistency

All pairs agree.

## Revisions vs V1 baseline (IFC4)

| Version | Class | Count V1 | Count | Volume V1 (m3) | Volume (m3) |
|---|---|---|---|---|---|
| V2_Columns | IfcColumn | 48 | 48 | 26.016 | 40.65 |
| V2_Columns | IfcBeam | 72 | 72 | 54.432 | 53.46 |
| V2_Columns | IfcSlab | 3 | 3 | 194.4 | 194.4 |
| V3_Slab | IfcColumn | 48 | 48 | 26.016 | 25.8 |
| V3_Slab | IfcBeam | 72 | 72 | 54.432 | 49.896 |
| V3_Slab | IfcSlab | 3 | 3 | 194.4 | 243.0 |
| V4_Beams | IfcColumn | 48 | 48 | 26.016 | 26.016 |
| V4_Beams | IfcBeam | 72 | 72 | 54.432 | 66.528 |
| V4_Beams | IfcSlab | 3 | 3 | 194.4 | 194.4 |
