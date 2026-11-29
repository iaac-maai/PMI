# PMI_Architectural_Validation

| Folder | Contents |
|---|---|
| 01_Baseline_V1 | PMI_Frame_V1.rvt, PMI_Frame_V1_IFC4.ifc, PMI_Frame_V1_IFC2X3.ifc, evidence/ |
| 02_Revisions/V2_Columns | PMI_Frame_V2_Columns.rvt, *_IFC4.ifc, *_IFC2X3.ifc, evidence/ |
| 02_Revisions/V3_Slab | PMI_Frame_V3_Slab.rvt, *_IFC4.ifc, *_IFC2X3.ifc, evidence/ |
| 02_Revisions/V4_Beams | PMI_Frame_V4_Beams.rvt, *_IFC4.ifc, *_IFC2X3.ifc, evidence/ |
| 03_Reference_Quantities | PMI_Frame_V1_Quantities.xlsx, PMI_Revision_Quantity_Comparison.xlsx |
| 04_Documentation | PMI_Frame_V1_Export_Settings.pdf, Modelling_Assumptions.pdf, Revision_Log.pdf, IFC_Validation_Report.pdf |
| 05_Rhino_Optional | Empty. Use only after everything else is complete. |
| scripts | build_v1, check_model, make_revision, export_ifc, validate_ifc, build_workbooks; logs/ |

Workflow: build_v1 -> check_model -> export_ifc -> validate_ifc -> make_revision (V2, V3, V4) -> export_ifc / validate_ifc per revision -> build_workbooks.
