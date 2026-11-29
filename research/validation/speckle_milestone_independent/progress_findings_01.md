# Speckle Milestone — Independent Progress Findings #1

**Reviewer:** Agent 2 (independent verifier) · **Date:** 2026-11-26 · **HEAD:** `c245e143bd7eb3f1e3e813f51c33fdb05e7397ae` (milestone work is staged or untracked, not committed)
**Status:** **progressive findings, not acceptance.** No final acceptance is issued for incomplete work.
**Mode:** read-only. No implementation code, Git index, R0 artifact or approval was modified. My reproduction runs wrote only to the session scratchpad.

---

## 1. Git staging integrity (Task 2)

| Path | Owner | State | Finding |
|---|---|---|---|
| `.gitignore` | Agent 1 (milestone) | staged M | **Defect G1 (blocking before commit).** The final line changed from `~$*` to `~$*/.venv-speckle/`, a missing newline. This **removes the Office lock-file ignore**, and the pattern does not ignore `.venv-speckle/` either. The intended change was two lines: `~$*` and `.venv-speckle/`. |
| `speckle_milestone/engineering.py`, `worker.py`, `requirements-speckle-lock.txt` | Agent 1 | staged A | Consistent with the working tree. |
| `speckle_milestone/speckle_identity.py` | Agent 1 | staged A **plus unstaged edits** | The staged version differs from the working tree: the BOM is removed, imports are trimmed, and `mark_received=False` is added. Agent 1's edits are still in progress. |
| `speckle_milestone/speckle_frame.ifc` | Agent 1 | staged A | **Defect G2 (blocking before commit).** The working tree is CRLF (4,047 bytes, `d06a3a78…`), which is the hash registered in `manifest.json` and `application.py`. The **staged blob is LF** (3,965 bytes, `b3e61285…`), because it was staged before the milestone `.gitattributes` (`*.ifc -text`) existed. With `-text` now in effect, a committed LF blob would be checked out unchanged, and the registered-hash check would **fail on any fresh checkout**. Agent 1 needs to re-stage the file now that `.gitattributes` is in place, and to stage `.gitattributes` too. |
| `speckle_milestone/.gitattributes`, `README.md`, `application.py`, `fallback.py`, `ifc4d.py`, `manifest.json`, `test_milestone.py` | Agent 1 | **untracked** | Staging is incomplete: the staged subset is not runnable on its own (`worker.py` without `application.py` or `manifest.json`). |
| `teammateB_handover/v2_20261126/**/*.xlsx`, `*.csv` | Nandini (data) | staged A | Hashes equal `v2_inventory.json`. Evidence images are untracked. |
| `validation/speckle_integration_independent/speckle_integration_review.md` | Agent 2 | staged A | My report, staged by someone else. Content unchanged. |
| `validation/teammate_b_handover_intake/v2_review/{v2_inventory.json, r0_transfer/*}` | Agent 2 | staged A | My files, staged by someone else. The staged `r0_transfer/controlled_frame.ifc` blob is the **LF variant** (`9dc16e93…`). See the R0 note below. |
| `v2_review/quantity_verification_results.csv`, `second_intake_review.md` | Agent 2 | untracked | Updated by this review with the direct-inspection addendum. |
| `v2_review/r0_transfer.zip` | **unknown, probably the project lead's transfer package** | untracked | **Not created by me.** Its contents are verified below. |
| `stage5_4d/screenshots/`, `stage5_4d_independent/screenshot_*.png`, `engineering_resource_input_independent/next_stage_recommendation.md`, handover evidence folders | various | untracked | No change. |

No unexpected modification of accepted artifacts: `git diff HEAD` is empty for `pmi_core` and every accepted stage folder.

**Canonical R0 verification:**
- `research/implementation/stage5_2/controlled_frame.ifc` hashes to `8932ed0e…`, the registered value.
- `r0_transfer/controlled_frame_R0_transfer.zip` → `controlled_frame.ifc` hashes to `8932ed0e…`.
- `r0_transfer.zip` (lead's package) → `r0_transfer/controlled_frame.ifc` hashes to `8932ed0e…`, and so does the nested zip's `controlled_frame.ifc`.
- The **staged** copy `r0_transfer/controlled_frame.ifc` is the LF variant (`9dc16e93…`). If committed, the repository copy would not carry the registered bytes on non-CRLF checkouts.
- **The zips are the authoritative transfer artifacts.** Recommendation, for the lead to decide: either do not commit the loose `.ifc` copy, or add a `-text` attribute for that folder before staging. I have not changed any attributes or the index.

## 2. Implementation status by priority (Task 4)

The milestone processes a **3-element synthetic frame**. It is derived from `create_frame.py`, with the column raised to 3.4 m and new GlobalIds. **It is not Ahmed's model.**

| # | Priority | Status | Independent evidence |
|---|---|---|---|
| 1 | Generalized estimation | **Implemented for the 3-element frame** (`engineering.py`) | <ul><li>Uses the actual Stage 5.2 output, represented body volumes from the IFC, and the reused `estimate_operation`.</li><li>The R0 `estimate_frame` is untouched.</li><li>Still scoped: one storey; COL/BEAM/SLAB only; one element per package; fixed sequences; fixed `HA-25/P/20/XC2`; any bounding-box overlap rejected; authored NetVolume must equal body volume.</li></ul> |
| 2 | I04 scheduling worker | **Implemented** (`worker.py`) | <ul><li>Unchanged `cpm.calculate` and `pmi_core.optimization.solve`.</li><li>`ControlledRegistry` uses fixture-free defaults.</li><li>Approval sources are hash-checked (`d86a26ce…`, `fdc1e1ce…`).</li><li>FS/elapsed edges only. Requires OPTIMAL and a validated result.</li><li>No R0 aliases, `ROOT_GUIDS` or timezone substitution.</li></ul> |
| 3 | Actual IFC-derived inputs | **Yes, for identity and concrete volume.** Formwork m², rebar kg and holds are declared `hypothetical_fixture` in `manifest.json`. | My tessellation: column 0.544, beam 0.800, slab 2.400 m³. These equal the Qto NetVolume. Elements touch at faces only, with zero volumetric overlap. |
| 4 | New-model CPM and CP-SAT | **Working, reproduced independently** | Two fresh runs. Each gave 3 packages, 21 activities and 26 edges, **OPTIMAL 20,295 min = bound = CPM makespan**, with identical activities. My checks found <ul><li>0 dependency violations (CPM and CP-SAT)</li><li>0 duration mismatches</li><li>0 calendar-window violations</li><li>0 capacity overloads</li></ul> Schedule runs 2027-01-04 08:00 to 2027-01-18 10:15 (UTC+1). |
| 5 | Speckle authentication and retrieval | **Code only; not executed live** | `.venv-speckle` exists (specklepy 2026.9.0b3, pyarrow 26.0.1; accepted venvs untouched). The token comes from an environment variable and the host is pinned. **No upload or `receive3` has been run.** |
| 6 | GlobalId → Speckle identity mapping | **Unit-tested with mocks only** | See M3 and M5. |
| 7 | Linked visualization | **Fallback local viewer works** (2/2 milestone tests including Edge). **Speckle viewer linking not started**: `viewer_object_id` is `None`. | — |
| 8 | IFC4D generation | **Implemented** (`ifc4d.py`) as a separate exporter. The R0 adapter is unchanged. | My re-read of `scheduled.ifc`: 24 tasks (21 activities plus 3 packages), 26 `IfcRelSequence`, each leaf task assigned to its one GlobalId, source elements unchanged. Structural validation only; EXPRESS rules not run. |
| 9 | R0 preservation | **Preserved** | <ul><li>`pmi_core` and all accepted stage folders unchanged vs HEAD.</li><li>R0 IFC `8932ed0e…`, `r0_5` `c892fe27…`, `r0_15` `04ad9df1…` and the register `d86a26ce…` unchanged.</li><li>IFC-side suite OK; optimizer and integration suite OK.</li><li>The 5.4C and 5.4D verifiers were not re-run in this pass.</li></ul> |

## 3. Findings

### Blocking before the 3 December demonstration

| ID | Finding | Owner action |
|---|---|---|
| **G1** | Malformed `.gitignore` line drops the `~$*` ignore. | Restore `~$*` and add `.venv-speckle/` on its own line. |
| **G2** | The staged `speckle_frame.ifc` is LF and does not match the registered `d06a3a78…`. | Stage `.gitattributes`, then re-stage the IFC. Afterwards, verify `git show :research/implementation/speckle_milestone/speckle_frame.ifc \| sha256sum` gives `d06a3a78…`. |
| **M3** | Speckle retrieval and identity have **never run against a live version**. `identity_map` assumes `obj.properties` is a dict with `"IFC GUID"` or `"IFC Attributes"` keys and that `obj.application_id` exists on 2026.9 `Model.objects`. Neither is verified, and the docs describe path-keyed accessors (`get_string`, `under`). | Run the day-1 spike on a pinned upload of the registered IFC. Record the raw property shape, and only then fix the accessor. |
| **M4** | Linked Speckle visualization is absent: no viewer object-id mapping and no selection or isolation proof. | Map IFC GUID to a viewer-selectable object on the pinned version. Prove both selection directions. If this isn't proven by about 1 December, keep the fallback viewer as the demonstration path. |
| **M-A** | The milestone **cannot process Ahmed's model as described** (§4). | Decide the authoring convention before the IFC4 is final (§4). |

### Non-blocking (fix if time allows; report if not)

| ID | Finding |
|---|---|
| M5 | `identity_map` skips objects whose GUID isn't in the expected set, so **extra** IFC elements in the Speckle version go undetected. Set equality (my acceptance criterion 1) needs a check that every element-class object with an IFC GUID is expected. |
| M6 | `inspection_elapsed_hours` is consumed as **inspector working time** (`kind: inspection`, `productive_hours`). This is the UI17 basis ambiguity. Rename the field or declare the basis in the manifest. |
| M7 | Support logic is `RELEASE(col) → FORM(beam)` and `RELEASE(beam) → FORM(slab)`. That differs from the accepted R0 controlled interpretation (C-CURE/C-STRIP → B-FORM, B-CURE → S-FORM, S-STRIP → B-STRIP). This is acceptable as a declared hypothetical, but label it as such in the manifest. AP-DR09 and AP-X-SEQ-01 remain PENDING. |
| M8 | The overlap guard compares axis-aligned bounding boxes. That is coarse: rotated or adjacent elements could give false positives. Touching faces pass correctly. |
| M9 | The fallback reuses the 5.4D `app.js`, which hard-codes Europe/Madrid and the literal "CET". The milestone calendar is Europe/Paris, with the same offset in January, so the times shown are correct for this fixture, but the label isn't data-driven (inherited L4). The banner and approval text are also static (inherited L3). |
| M10 | `engineering.py` and `ifc4d.py` import private helpers from `pmi_core` (`_external_resources`, `_dates`, `_metadata`, `_task_metadata`). This is read-only reuse and acceptable for a milestone, but it is fragile coupling. |
| M11 | Only structural IFC validation; full EXPRESS rules are not run. This is stated in the README. |

## 4. Ahmed's Rhino model: review preparation (Task 3)

The reported values (4 columns, 4 beams, 1 slab; C30/37; gross 14.032 m³; proposed net 12.320 m³) are **unqualified references**. The proposed net-volume allocation is **not** treated as approved practice.

**What the current milestone would do with this model:**
- 9 elements become 9 single-element packages. That is supported in principle, but every element needs a manifest entry, and support links are needed for each column→beam and beam→slab pair (declared hypothetical DR09).
- **Gross 14.032 vs net 12.320 implies about 1.712 m³ of overlapping solids.** `engineering.py` rejects any positive bounding-box overlap. If the IFC carries authored `NetVolume` values that differ from body volumes, it rejects that too.
- **C30/37** in the model and the manifest's fixed `HA-25/P/20/XC2` would contradict each other. Selecting a BCCA variant (`05HHP00003` HA-25 vs `05HHP00103` HA-30) is an engineering mapping (UI08, AP-W-*-CONC). For the demonstration it can only be a declared hypothetical choice, and it must not be presented as derived from C30/37.

**Options for the overlap convention.** Neither is approved; this is for the lead's decision.

| Option | Approach | Assessment |
|---|---|---|
| **A** | Ahmed exports **disjoint solids**: for example, columns stop at the beam soffit and beams stop at the slab soffit or column face. The trimming is recorded as a *hypothetical model-authoring convention* in the fixture manifest. | PMI then measures represented geometry, without any allocation logic. This is the smallest code change and the shortest route. |
| **B** | Ahmed exports gross overlapping solids, and PMI implements an allocation rule. | That rule is a measurement convention (AP-DC06/07) and would need its own specification and acceptance. **Not recommended for 3 December.** |

Option A is also not an engineering approval. It only keeps the hypothetical convention in the model instead of in PMI code.

**Checks I will run on receipt** (no code change needed):
1. SHA-256 registration.
2. IFC4 schema, units, one storey.
3. Classes limited to IfcColumn, IfcBeam and IfcSlab, 4/4/1.
4. Unique GlobalIds, and the PMI identity mapping (Rhino IDs → IFC GlobalIds, 1:1).
5. Placements and storey containment.
6. My own tessellated gross volumes against 14.032 m³.
7. Pairwise **solid** overlap volumes, computed analytically for the extrusions, against 1.712 m³.
8. Material text against CR05/CR06 classification.
9. Stage 5.2 packages and dependencies.
10. Required hypothetical inputs listed per element.
11. An independent reference CPM, with resource and calendar checks, before the CP-SAT result is compared.

## 5. Second engineering intake (Task 1): preserved

- The intake report, CSV, inventory and R0 transfer record are preserved in `research/validation/teammate_b_handover_intake/v2_review/`.
- The direct-inspection addendum was appended. It includes a correction: QV01 had not previously been directly inspected.
- All 11 identities are now directly inspected.
- Six of the nine v2 MEN-RES screenshots were taken in `BIM_residential_building.0001`, which strengthens the provenance note.
- AP-TOL, AP-DC06, AP-DC07 and AP-DC08 are unresolved, and all 88 approvals are PENDING.

## 6. Next independent checkpoint

Once G1 and G2 are fixed, M3 has been tried live, and Ahmed's IFC4 is registered:
1. Re-verify the staging.
2. Run the §4 qualification on Ahmed's model.
3. Build the independent reference schedule.
4. Re-run the full acceptance checklist from `speckle_integration_review.md` §6, including the 5.4C and 5.4D verifiers.
