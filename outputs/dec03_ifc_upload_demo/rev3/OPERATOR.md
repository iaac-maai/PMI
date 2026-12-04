# December 3 | REV3 operator card

The workstation checkout and installed PMI Python environment are required for live operation. From `C:\Users\Chloe\PMI\PMI` run:

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\dec03_ifc_upload_demo\rev3\start.py
```

The launcher verifies the registered IFC and schedule hashes, starts authenticated five-minute R0 on port **8765**, verifies its readiness and starts Model Intelligence on port **8780**, or **8781** when a prior interface occupies 8780. It opens the printed Model Intelligence URL. An already-running verified R0 service may be reused. A port collision with another planning service is reported. The separate controlled fallback requires a separate operator action.

1. In **Model Intelligence**, upload `models/original.ifc` and `models/revised_v3.ifc`. Read the schema and results. The coordinator's manual rehearsal took **15.32 s** and returned 14 modified, 251 unchanged and three unresolved. Twelve rows changed geometrically. Geometry generated for 265 of 268 elements in both versions.
2. Select **Fit Model**, then choose the modified window. Read its width evidence at the top of the right-hand panel. Discuss the retained type name. Show the slabs and footings on the REV3 evidence slide. The seven +100% volumes are computed geometry. Engineering qualification is required for concrete quantities and scheduling.
3. If time permits, clear the inputs and upload `models/revised.ifc` against `models/revised_v3.ifc`. The two files are byte-identical.
4. Open **Construction Planning**. Confirm that the checked source is the registered **14,850 elapsed minute** replay, with 21 activities and 88 pending approvals. Show selection, Clear and completion. If Planning reports unavailable, retry the status check or use recorded authenticated R0. The independent controlled fallback of **20,295 elapsed minutes** is a different fixture.
5. Show **AI Research** as research design. Official predictive outcomes remain pending. Present the nine-element S4 comparison as a separate untimed engineering case. Its current dependency graph has 0/16 reachable horizontal bounds and its declaration-only reconstruction has 16/16.

Ctrl+C in the startup console requests shutdown of the servers started by that launcher. A pre-existing R0 instance stays running. An in-flight REV3 upload can take up to 75 seconds to finish. If Edge is unavailable, the launcher requests the default browser. Use recorded evidence when live startup, geometry or WebGL is unavailable.
