# S3: Proposed shared input contract and scheduler compatibility

**Status: PROPOSED. Not agreed by Agent 1, Nandini or Chloe.**
- Machine-readable: `S3_Shared_Input_Contract.json`.
- Gap register: `S3_Scheduler_Compatibility_Gap_Analysis.csv`.

## What was inspected

- **Repository:** Agent 1's engine at `iaac-maai/PMI` `origin/main` commit **`72d1f5d`** ("speckle intergration test", Chloe Hraibeh, 2026-11-29). This is the milestone pipeline for the separate three-element controlled frame.
- **Files:** `research/implementation/speckle_milestone/` plus the `pmi_core` modules it calls.
- **Method:** static reading of a `git archive` extract. The scheduler was **not executed and not modified**. Blob hashes of every file read are in `evidence/S3_Agent1_Source_Inspection.json`.

**The engine does not publish a separate input schema.** Its contract is implicit in four places:
1. the hash-registered source IFC (`application.py:13-16`);
2. `manifest.json` (`engineering` and `scheduling`);
3. the qualification checks in `engineering.py`;
4. the identity checks in `speckle_identity.py`.

The proposal below is derived from that code. **It needs Agent 1's confirmation** (`S3_Agent1_Contract_Request.md`).

## Inputs per pipeline stage

| Stage | Code | What it needs |
|---|---|---|
| IFC importer | `pmi_core.cli build-construction --geometry` (engineering.py:76) | <ul><li>IFC4</li><li>units</li><li>GlobalIds</li><li>storey containment</li><li>material association</li><li>body geometry</li></ul> |
| Element package builder | construction/engine.py:142-154, classification.py | <ul><li>Column, beam or slab</li><li>a material name classifying as **CR05 cast-in-place**</li><li>one element per package</li><li>`cage_first` (COL) / `formwork_first` (BEAM, SLAB)</li></ul> |
| Quantity extraction | bim/quantities.py; engineering.py:110-118 | <ul><li>Represented body volume, from geometry</li><li>any authored NetVolume must equal it</li></ul> |
| Estimation | engineering.py:138-177 | <ul><li>`HA-25/P/20/XC2` only</li><li>BCCA catalogue codes</li><li>crews and equipment</li><li>per-element formwork m², rebar kg, holds and conditions</li></ul> |
| CPM | worker.py:242 | <ul><li>Positive durations</li><li>FS elapsed edges</li><li>calendar</li><li>start, horizon and tick</li><li>capacities</li></ul> |
| CP-SAT | worker.py:246-257 | <ul><li>Everything CPM needs</li><li>88 PENDING approvals</li><li>an OPTIMAL and validated result</li></ul> |
| IFC4D exporter | ifc4d.py:22-40 | <ul><li>A schedule bound to the same IFC SHA-256</li><li>every IfcElement scheduled</li></ul> |
| Speckle identity | speckle_identity.py | <ul><li>An **IFC-upload** bundle with `IFC GUID` properties</li><li>a token in the environment</li></ul> |

## The four layers (never merged)

| Layer | Owner | Content | State |
|---|---|---|---|
| A. Architectural | Ahmed | <ul><li>IFC file and hash</li><li>Speckle IDs</li><li>PMI ID</li><li>GlobalId (derived)</li><li>class, storey, material name, geometry</li><li>gross / net (hypothetical)</li></ul> | **Available.** Three blocking gaps: storeys, material name, overlaps |
| B. Engineering | Nandini | `manifest.engineering`: concrete specification, catalogue, crews, equipment, support links, and per-GlobalId formwork, rebar, sequence, holds and conditions | **Not received.** HYPOTHETICAL only |
| C. Scheduling | Chloe / Agent 1 | `manifest.scheduling`: project ID, calendar, start, horizon, tick, capacities | **Not defined** for the nine-element run |
| D. Authorization | Chloe | <ul><li>Run authorization (A6.1 OD-C08)</li><li>registered source and manifest hashes</li><li>88 PENDING approvals</li><li>`eligible_for_real_scheduling = false`</li></ul> | **Not authorized** |

## Identity mapping

| Item | Value |
|---|---|
| Scheduler key | `ifc_global_id` |
| Speckle key | `speckle_application_id` (= Rhino GUID) |
| Rule | `ifc_global_id = ifcopenshell.guid.compress(UUID(application_id).hex)`, deterministic, verified 18/18 |
| Table | `S3_Identity_Crosswalk.csv` |
| Viewer | `viewer_object_id` is **UNVERIFIED** |

## Quantity conventions

| Item | Value |
|---|---|
| Gross | each solid alone (14.032 / 15.292 m³) |
| Net | HYPOTHETICAL SLAB > COLUMN > BEAM (12.320 / 13.510 m³) |
| Engine | measures each IFC solid's body volume and **requires disjoint solids**, so it neither applies nor reads the PMI net rule |

## Confirmed compatibility (static evaluation, `evidence/S3_Static_Qualification_Predicates.json`)

- IFC4 with 0 schema errors.
- Only IfcColumn, IfcBeam and IfcSlab; all GlobalIds unique.
- 9/9 elements contained in exactly one storey.
- No authored NetVolume that could conflict.
- 22-character GlobalIds, stable from V1 to V2 and deterministic from Speckle identity.

**These results are static and consistent with the code. They are not run results.**

## Blocking gaps

| Gap | Issue | Agent 1 code | Decision |
|---|---|---|---|
| GAP-01 | Two storeys; one required | engineering.py:64 | Chloe |
| GAP-02 | Material "C30/37" classifies as **CR06**, so no package is created | classification.py:12-13, engine.py:142 | Chloe + Nandini |
| GAP-03 | 20 overlapping pairs per version; overlaps are rejected | engineering.py:193-195 | Chloe: Option A, disjoint solids, recommended by Agent 2; or Option B |
| GAP-04 | Only `HA-25/P/20/XC2` is accepted; the model says C30/37 | engineering.py:154 | Chloe + Nandini |
| GAP-05 / 06 | Per-element engineering inputs and support links missing | engineering.py:124-198 | Nandini |
| GAP-07 | Source and manifest hashes hard-coded for the three-element frame | application.py:13-16 | Chloe → Agent 1 |
| GAP-08 | No scheduling parameters | worker.py | Chloe / Agent 1 |
| GAP-09 | Agent 1's committed `speckle_frame.ifc` is the LF blob `b3e61285…`, not the registered `d06a3a78…` (Agent 2 G2 still open) | application.py:15 | Agent 1 |

**Non-blocking gaps (GAP-10 to GAP-20):**
- Speckle identity route: the S1 versions are Rhino bundles, so join offline through the crosswalk.
- Viewer ID unverified.
- Single-version runs.
- Unit scaling (m vs mm) unverified.
- Proposed multi-element packages carried as metadata only.
- Inspection-hours basis (M6).
- EXPRESS rules not run.
- PredefinedType unset.
- Header `FILE_NAME`.
- Agent 1 `.gitignore` (G1).

**Nothing in this package changes the accepted S1 prototypes.** Fixing GAP-01 to GAP-03 means a **new** prototype revision (for example `S1_V1_prototype_IFC4_r2.ifc`), produced only after Chloe decides on the overlap convention.
