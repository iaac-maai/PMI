# Verified R1 jury operator guide

**Conditional go.** Use R1 for the IFC comparison, untimed construction progression, an experimental live MLP forward pass and the separate authenticated R0 replay. This route passed at 1920 × 1080, 1600 × 900 and 1366 × 768. Keep live Observatory 3D node picking and native Rhino out of the jury walkthrough.

## Start

From the repository root, use the R1 launcher on an available port. Port 8827 was used for independent verification. Leave existing listeners running and open the loopback URL the launcher prints. R0 uses port 8765.

```powershell
Set-Location 'C:\Users\Chloe\PMI\PMI'
& .\.venv\Scripts\python.exe -B .\outputs\pmi_dec03_live_inference_r1\launch_impact.py --port 8827
```

The verified R1 manifest SHA-256 is `9a2032c5584a8ea50dc22e6f5d961b164c5b7e03b83d6d8fce8bb0d7d7466329`. The shipped guide's startup directory points to the superseded candidate.

## Jury walkthrough

1. **Model Intelligence** → upload `PMI_Multistorey_V1.ifc` and `PMI_Multistorey_V2.ifc` from `C:\Users\Chloe\Desktop\PMI_Multistorey_Deliverables` → **Analyze revisions**. The verified pair yielded 31 architectural change rows, including 30 dimensional rows.
2. **Construction Intelligence** → **Play**, then pause at a phase. The progression uses untimed dependency layers. The pair yielded 327 unique affected activities across 2,042 attribution records.
3. **Predict** → **Load historical example**, with Sl.no 5 selected → **Run prediction**. The expected live result is **29.9291 ProjDura**, unit unverified. For a reproducible manual comparison, use [the descriptor and refusal card](R1_MLP_REHEARSAL_CONTROLS.md).
4. Select Sl.no 12 → **Load historical example** → **Run prediction**. Expect **Prediction withheld** for AreaUnit 5164, above the 838–5050 range. Switch back to Sl.no 5, load it and run again. The same value should return with a fresh request ID.
5. **Controlled Reference R0** → wait for **Authenticated R0 ready** → **Play** inside the viewer. Show three model meshes, the 21-row timed Gantt and the advancing playhead. R0 is a separate registered hypothetical fixture.

Describe the MLP as an experimental whole-project duration estimate from nine manually entered descriptors. Its development set has **40 rows from 39 project IDs**. The repeated grouped MLP R² is −0.278. Keep the inference separate from IFC geometry, construction progression, scheduling and cost. D13 is active and all 88 engineering approvals are PENDING.

If the live inference route is unavailable, the earlier integrated freeze is the verified alternative for IFC comparison, untimed progression and R0 replay.

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\pmi_dec03_final_integrated\launch_impact.py
```

[Independent acceptance and evidence](FINAL_R1_INDEPENDENT_VERIFICATION.md)
