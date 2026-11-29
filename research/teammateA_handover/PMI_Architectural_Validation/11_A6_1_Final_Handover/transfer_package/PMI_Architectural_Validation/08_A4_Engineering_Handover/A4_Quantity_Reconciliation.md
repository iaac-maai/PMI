# A4 - Quantity Reconciliation (V4 total concrete)

Correction record **A4-C01** (versioned; frozen A2/A3 evidence not modified).

## Question

The A4 brief quotes V4 total concrete as **287.544 m3** ("earlier A2 summary"); A3 reports **286.944 m3**.

## Totals by source (m3)

| Version | Recomputed from frozen IFC4 (sum of NetVolume) | A2 Quantity Delta CSV | A2 Validation report | A3 Work Package Register | A3 Revision Impact Register |
|---|---|---|---|---|---|
| V1 | 274.848 | 274.848 | 274.848 | 274.848 | 274.848 |
| V2_Columns | 288.510 | 288.510 | 288.510 | 288.510 | 288.510 |
| V3_Slab | 318.696 | 318.696 | 318.696 | 318.696 | 318.696 |
| V4_Beams | 286.944 | 286.944 | 286.944 | 286.944 | 286.944 |

## Evidence

- V4 IFC4 file: `C:\Users\ahmed\OneDrive\Desktop\researchstudio\PMI_Architectural_Validation\02_Revisions\V4_Beams\PMI_Frame_V4_Beams_IFC4.ifc`, SHA-256 `a9b8f2f6c1c07fb75ceb2b97b8aaf0ba7d74f93039dead5e4e476ab636caf7fa`.
- Same SHA-256 recorded in `A2_Input_Manifest.json` and `A3_Input_Manifest.json`: True.
- V4 class totals: columns 26.016 + beams 66.528 + slabs 194.400 = 286.944 m3 (A2 and A3).
- All five sources agree within 0.0005 m3: **True**.
- The value 287.544 occurs in the frozen A2/A3 evidence files: **no (searched all A2 and A3 files)**.
- Difference brief - recomputed: +0.600 m3.

## Classification

**REPORTING_TRANSCRIPTION_ERROR.**

- Not a source-version mismatch: the IFC hash is identical in A2, A3 and now A4.
- Not a calculation defect: the independent recomputation from the IFC equals every report.
- The 287.544 m3 figure does not exist in any A2 or A3 deliverable; it entered in the brief's summary.

## Correction

| Id | Item | Incorrect value | Corrected value | Applies to | Frozen evidence changed |
|---|---|---|---|---|---|
| A4-C01 | V4_Beams total net concrete (IfcColumn + IfcBeam + IfcSlab) | 287.544 m3 | **286.944 m3** | A4 brief / stage summaries | No |

