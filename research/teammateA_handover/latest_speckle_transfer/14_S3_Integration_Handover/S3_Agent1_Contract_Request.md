# Request to Agent 1: confirm the input contract for the nine-element model

**From:** Ahmed (architectural model)
**Status:** draft for Ahmed to send. **No communication with Agent 1 has taken place.**

I read the milestone at `origin/main` `72d1f5d` without running or changing it. Please confirm or correct each point below. This is so the nine-element S1 model can go through the **existing** milestone pipeline: no separate scheduler is being developed.

## Please confirm (yes / no / correction)

1. **Contract location.** The milestone has no separate schema file. Its input contract is the source IFC, `manifest.json` (`project_id`, `engineering`, `scheduling`) and the predicates in `engineering.py` and `speckle_identity.py`. Is there a schema I have missed?
2. **Registration.**
   - For a nine-element run, will you register a new source and manifest pair (replacing or alongside `SOURCE_SHA` / `MANIFEST_SHA` in `application.py:13-16`), or parameterize the registration?
   - Which file names and folder should the candidate use?
3. **One storey** (`engineering.py:64`). The model has columns on Level 00, and beams and slab on Level 01. Should the architectural IFC be flattened to one storey, or will qualification accept two?
4. **Material classification.** "C30/37" matches CR06 (`concrete_method_unstated`), so `construction/engine.py:142` creates no package.
   - Is a material name stating the method, such as "Cast-in-place concrete C30/37", the intended route?
   - The method itself must come from Nandini (UI06) and be accepted by Chloe.
5. **Overlap** (`engineering.py:193-195`). Please confirm that Option A (disjoint authored solids, as in Agent 2's `progress_findings_01.md` §4) is the only route the current code supports.
   - The bbox test also rejects face-adjacent boxes only when every axis overlaps by more than 1e-8. Is that the intended tolerance?
6. **Concrete specification** (`engineering.py:154`). Only `HA-25/P/20/XC2` is accepted. Will the nine-element run use it as a declared hypothetical, or will you add another variant?
7. **Units.** S1 IFCs are in metres; your frame is in millimetres. Please confirm that the importer's SI-prefix scaling is expected to handle metres unchanged.
8. **Identity.**
   - `speckle_identity.py` expects an IFC-upload bundle with `IFC GUID` properties. The S1 versions are Rhino bundles, whose only identity is `application_id`.
   - Option (a): join offline with `ifc_global_id = compress(UUID(application_id).hex)`, using `S3_Identity_Crosswalk.csv`.
   - Option (b): upload the prototype IFC to a **separate** Speckle model (never `a23d927f70`) once Chloe approves.
   - Which do you want?
9. **Revisions.** Do you expect V1 and V2 as two independent runs? Element GlobalIds are stable; storey GlobalIds are **not** (they are seeded by version).
10. **Field names.** Are the per-element manifest keys in `S3_Nandini_Engineering_Input_Request.csv` exactly the ones `engineering.py` reads?
11. **Repository finding (yours to fix).** At `72d1f5d`:
    - `speckle_frame.ifc` is committed as the LF blob `b3e61285…`, while `application.py` registers `d06a3a78…`. A fresh checkout would refuse the source (Agent 2 G2).
    - `.gitignore` still ends with the malformed `~$*/.venv-speckle/` line (G1).

## What you receive in this package

| Item | Path |
|---|---|
| V1 and V2 IFC4 prototypes (exact, hash-verified) | `source/12_S1_Speckle_Interoperability/ifc_prototype/` |
| Prototype register | `S3_IFC_Prototype_Register.json` / `.md` |
| Identity crosswalk (18 rows) | `S3_Identity_Crosswalk.csv` / `.json` |
| Quantity reconciliation | `S3_Quantity_Reconciliation.csv` |
| Proposed contract | `S3_Shared_Input_Contract.json` / `.md` |
| Gap analysis | `S3_Scheduler_Compatibility_Gap_Analysis.csv` |
| Static predicate check against your code | `evidence/S3_Static_Qualification_Predicates.json` |

## Boundaries

- The S1 data is `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`.
- **Please do not run the scheduler on these files until Chloe authorizes it.** The accepted prototypes will fail qualification as they stand (GAP-01 to GAP-03).
