# S3: Integration readiness report (2026-11-29)

## Decision

| Question | Answer |
|---|---|
| Is the architectural transfer package complete and verified? | **YES: READY TO SEND.** |
| Can the nine-element model run through Agent 1's existing pipeline today? | **NO.** The accepted prototypes fail three qualification predicates (GAP-01 to GAP-03). The engineering inputs and scheduling parameters do not exist yet (GAP-04 to GAP-08). |
| Is scheduling execution authorized? | **NO.** Not by Chloe (A6.1 OD-C08). All 88 approvals are PENDING. The data is `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`. |

**Transfer readiness is not scheduling authorization.** This package hands over verified architectural facts, a proposed contract and a gap register. It does not authorize, perform or simulate a scheduling run. No separate scheduler was developed.

## What was verified in S3

| Check | Result |
|---|---|
| Byte-exact copy of S1 (incl. the 7-file handover + cover note), S2 and the A6 adapter | **162/162** SHA-256 match; read-only attribute preserved |
| S1 suite, run from the package copy | **12/12 OK** (credential scan ran against the live local account, in memory only) |
| S2 suite, run from the package copy | **14/14 OK** |
| IFC4 prototypes re-read | <ul><li>9 elements</li><li>IFC4</li><li>0 schema errors</li><li>hashes, classes and GlobalIds equal the original audit</li></ul> |
| IFC conversion reproducibility (scratch re-run) | **Byte-identical**, V1 and V2; audit JSON identical |
| Identity crosswalk | <ul><li>18 rows</li><li>PMI ID, Rhino GUID and `application_id` stable 9/9</li><li>GlobalId = compress(`application_id`) 18/18</li><li>viewer ID **UNVERIFIED**</li></ul> |
| Quantity reconciliation (reference, Rhino, connector, mesh, IFC Qto, IFC geometry, net, Nandini totals) | **20/20 RECONCILED** within 1×10⁻⁶ m³ |
| Agent 1 contract | Static reading at `72d1f5d`. Not executed, not modified |
| Originals (A1–A6.1, S1, S2) after S3 | Unchanged: SHA-256 before and after, 405/405 files (`evidence/S3_Originals_Unchanged_Check.txt`) |
| ZIP vs manifest | See `README.md` §Verification |

## Compatibility

**Confirmed (static) for both versions:**
- IFC4, 0 schema errors.
- Only IfcColumn, IfcBeam and IfcSlab; GlobalIds unique.
- Every element in exactly one storey.
- No conflicting authored NetVolume.
- Element GlobalIds stable from V1 to V2 and deterministically joined to Speckle.

**Unresolved: blocking for a pipeline run.**

| Gap | Issue | Decision | Action |
|---|---|---|---|
| GAP-01 | One storey required; model has two | Chloe | Ahmed or Agent 1 |
| GAP-02 | "C30/37" classifies as CR06, so no package is created | Chloe + Nandini (method statement) | Ahmed (new prototype revision) |
| GAP-03 | Overlapping solids rejected (20 pairs) | Chloe: Option A, disjoint solids, recommended by Agent 2 | Ahmed |
| GAP-04 | Only `HA-25/P/20/XC2` accepted | Chloe + Nandini | Nandini / Agent 1 |
| GAP-05/06 | Per-element engineering inputs and support links missing | Nandini | Nandini |
| GAP-07 | Source and manifest hashes hard-coded for the three-element frame | Chloe | Agent 1 |
| GAP-08 | No calendar, start, horizon or capacities | Chloe | Agent 1 |
| GAP-09 | Agent 1's committed `speckle_frame.ifc` is the LF blob, not the registered hash (G2 still open) | Agent 1 | Agent 1 |

**Non-blocking:** GAP-10 to GAP-20 (`S3_Scheduler_Compatibility_Gap_Analysis.csv`).

## Missing engineering inputs

For all nine elements, in both versions:
- reinforcement mass;
- formwork area;
- formwork and reinforcement basis;
- sequence acceptance;
- support links (construction sequence);
- inspection hours and their basis;
- curing hours;
- striking (strength-release) hours;
- conditions;
- manual-handling flag;
- concrete variant (declared hypothetical);
- construction method;
- crews and productivity (BCCA codes);
- equipment;
- calendar;
- cost catalogue codes.

None was generated here.

## Viewer verification status

- **Official Speckle viewer:** NOT RUN. Viewer identity is UNVERIFIED.
- **S2 mouse selection:** NOT RUN by a human.
- **Protocol and template:** `S3_Viewer_Verification_Protocol.md`, `evidence/viewer_verification/S3_Viewer_Verification_Results.csv`.
- **Grasshopper:** deferred.

## Coordination status

**No message has been sent to Agent 1, Nandini or Chloe from this session.** The requests are drafts:
- `S3_Agent1_Contract_Request.md`
- `S3_Nandini_Engineering_Input_Request.md` / `.csv`

## Required actions

**Ahmed**
1. Send the ZIP and the two requests.
2. Run the viewer protocol (parts A and B; about 12 minutes). Add the screenshots and the CSV to `evidence/viewer_verification/`, then re-run `manifest` and `package`.
3. After Chloe decides on GAP-01 to GAP-03, produce a **new** prototype revision (do not overwrite r1).
4. Close the stray headless Rhino instance from S2, if it is still open.

**Agent 1**
1. Answer the 11 questions in `S3_Agent1_Contract_Request.md`.
2. Fix G2 (re-stage `speckle_frame.ifc`) and G1 (`.gitignore`).
3. Only after Chloe authorizes it, register the nine-element candidate. Choose an identity route: the offline crosswalk, or an upload to a separate model.

**Nandini**
1. Confirm access to both viewer links.
2. Supply the HYPOTHETICAL inputs in `S3_Nandini_Engineering_Input_Request.csv`, waiting for Chloe's overlap decision before computing formwork.
3. State the construction method and concrete variant as declared hypotheticals.

**Chloe**
1. Decide the overlap convention (A or B), the one-storey question and the material-name route.
2. Decide whether a separate Speckle model may receive an IFC upload.
3. Decide whether, and when, to authorize a controlled run.
