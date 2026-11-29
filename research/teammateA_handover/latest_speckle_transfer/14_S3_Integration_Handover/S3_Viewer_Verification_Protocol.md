# S3: Viewer identity verification protocol (manual, about 10 minutes)

**Status: NOT RUN. All viewer identities are UNVERIFIED.**
- No screenshots or notes from the official Speckle viewer exist yet. S2 recorded this as PENDING.
- The official viewer cannot be controlled programmatically through any documented API (`source/13_S2_Interactive_Demo/S2_Viewer_Selection_Results.md` §B). This protocol is manual and claims nothing else.
- **Run it before any optional Grasshopper test.**

**Rules:**
- Be signed in to `app.speckle.systems` with your own account.
- **Do not** create share links or embeds, and do not change project visibility.
- Do not publish anything.

## A. Official Speckle viewer: C01, B01, S01 in V1 and V2

**URLs:**
- V1: https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@dc8f18a010
- V2: https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@42e005c4d4

**For each of the 6 selections:**
1. Click the object.
2. Open the selection or properties panel.
3. Record exactly what is displayed in `evidence/viewer_verification/S3_Viewer_Verification_Results.csv`.
4. Take one screenshot showing **the browser address bar (version ID)**, the highlighted object and the properties panel.

| # | Version | Click | Expected name | Expected properties | Expected identity (if the panel shows any ID) | Screenshot file |
|---|---|---|---|---|---|---|
| 1 | V1 | C01 | C01 | PMI_ID=C01, PMI_CLASS=COLUMN, PMI_STOREY=Level 00, PMI_SECTION=400x400, PMI_MATERIAL=C30/37, PMI_AUTHORED_VERSION=V1, volume ≈ 0.56 | `7427a242-f154-4284-9cd4-147df7dec293` | `S3_VV_V1_C01.png` |
| 2 | V1 | B01 | B01 | PMI_CLASS=BEAM, PMI_STOREY=Level 01, PMI_SECTION=300x500, volume ≈ 0.9 | `3dedb356-14e3-482b-b9dd-dbaf7dcbcad0` | `S3_VV_V1_B01.png` |
| 3 | V1 | S01 | S01 | PMI_CLASS=SLAB, PMI_STOREY=Level 01, PMI_SECTION=`200 mm`, volume ≈ 8.192 | `7e85c97e-ffbd-4ffa-8995-2552ccf77080` | `S3_VV_V1_S01.png` |
| 4 | V2 | C01 | C01 | PMI_SECTION=500x500, PMI_AUTHORED_VERSION=V2, volume ≈ 0.875 | `7427a242-…` (same as V1) | `S3_VV_V2_C01.png` |
| 5 | V2 | B01 | B01 | unchanged from V1: 300x500, ≈ 0.9, **PMI_AUTHORED_VERSION=V1** (not edited in V2; this is correct) | `3dedb356-…` (same) | `S3_VV_V2_B01.png` |
| 6 | V2 | S01 | S01 | unchanged from V1: `200 mm`, ≈ 8.192, **PMI_AUTHORED_VERSION=V1** (correct) | `7e85c97e-…` (same) | `S3_VV_V2_S01.png` |

**What to inspect, in order:**
1. Object name.
2. Every `PMI_*` property.
3. Any `volume` / `area`.
4. Any identifier field (applicationId, id or similar), copied **verbatim**. If none is shown, write `NOT_DISPLAYED`. **Do not infer one.**
5. The collection / model-tree path (expected `PMI-Speckle-Structural-Test-01 › Level 00 › Columns`, or `› Level 01 › Beams` / `Slab`).

**Optional 7th screenshot:** the model tree (`S3_VV_tree.png`).

**Pass criteria per row:**
- PASS if the name and `PMI_*` values match the expected values.
- An identifier counts as **VERIFIED** only when it is displayed and equals the `speckle_application_id` in `S3_Identity_Crosswalk.csv`.
- If the name and properties match but no identifier is displayed, the result is **PASS_BY_PROPERTIES / IDENTITY_NOT_DISPLAYED**, and `viewer_selectable_object_id` stays UNVERIFIED.
- Note: the IFC GlobalId will **not** appear in this viewer. It exists only in the derived IFC prototype.

**Save to:** `evidence/viewer_verification/`. After adding the files, re-run `tools/s3_build.py manifest` and `package`.

## B. S2 interface: manual mouse-selection test (about 2 minutes)

Implemented, but never clicked by a human: the headless test could not click.

1. Start the server (`S3_Launch_Instructions.md` §5) and open http://127.0.0.1:8765/. The banner must read **CACHED DEMONSTRATION SNAPSHOT**.
2. Select **V1**.
   - Left-click (without dragging) on C01, near the origin corner. Expected:
     - the mesh turns blue-highlighted;
     - the C01 table row is highlighted;
     - the Properties panel heading reads **"C01 · COLUMN REFERENCE"**;
     - Speckle application ID `7427a242-f154-4284-9cd4-147df7dec293`;
     - gross 0.5600, net 0.5280 m³.
   - Then B01 (`3dedb356-…`, gross 0.9000, net 0.5040), then S01 (`7e85c97e-…`, gross 8.1920, net 8.1920).
3. Select **V2** and repeat:
   - C01: **DIRECT**, gross 0.8750, net 0.8345, Δ net +0.3065;
   - B01: **INDIRECT**, net 0.4950, Δ net −0.0090;
   - S01: **UNCHANGED**.
4. Click empty background. The selection clears and the panel reads "Select an element…".
5. Drag to orbit. **No** selection change is expected (drags over 4 px are ignored).
6. Click a table row (B03). The matching mesh highlights.

**Record:**
- pass or fail per step in the same CSV (rows `S2-*`);
- one screenshot `S3_S2_V2_C01.png` with the panel visible.

## C. Relationship to the crosswalk

| Viewer | What a selected object is keyed by |
|---|---|
| S2 (PMI viewer) | `application_id`. **Verified** by automated dataset tests; the mouse path is pending part B |
| Official Speckle viewer | Documented as `applicationId` for bundles (Speckle docs, read in S2). **UNVERIFIED** on this model until part A shows an identifier |

The crosswalk keeps `viewer_selectable_object_id = UNVERIFIED` until part A shows one.
