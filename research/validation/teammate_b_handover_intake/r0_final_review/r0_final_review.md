# Teammate B — Final R0 Evidence Review and Measurement Workstream Closure

**Reviewer:** Agent 2 (independent verifier) · **Date:** 2026-11-29 · **HEAD:** `88b7521`
**Scope:** limited review. Read-only: no handover file, R0 artifact or approval was modified.
**Companion files:** `v4_inventory.json` (28 files, SHA-256) and `consolidated_quantity_summary.csv`.

## Decision

**Recommend closing the measurement workstream at the computational-verification level.**
- All 14 checks (11 third-party QV elements and 3 synthetic R0 elements) agree numerically with the source IFC.
- All 14 identities are directly inspected.
- No material discrepancy remains, so no further measurements are requested.

This is **not** engineering acceptance. It does not establish as-built or design ground truth. All 88 approvals remain PENDING, and AP-TOL remains unset.

---

## 1. Evidence intake (Task 1)

| Item | Finding |
|---|---|
| Location | The 26 images are in `research/teammateB_handover/v4_R0/`. **The two v4 workbooks were placed in the original folders** (`workbooks/R0_Revit_crosscheck_v4.xlsx`, `review/Teammate_B_Decision_Log_v4.xlsx`). `v4_R0/workbook/` and `v4_R0/review/` are empty. |
| Images | 13 distinct screenshots, duplicated byte-for-byte in `evidence/R0/` and `evidence shareable/R0/`. Both sets are the masked copies. |
| Preservation | First handover **55/55** unchanged; v2 handover **88/88** unchanged. The only additions to earlier folders are the two v4 workbooks. |
| Workbooks | `R0_Revit_crosscheck` (3 elements), `Revit_source_per_QV` (11 QV rows plus R0), `Save_incident` (6 lines); decision log v4 (41 rows). All mark the R0 results "SYNTHETIC, second review needed, cannot be PASS". |

## 2. R0 computational verification (Task 2)

- **Source:** the canonical `controlled_frame.ifc` hashes to `8932ed0e…`, the registered value. Nandini reports the same hash.
- **Revit file:** the window title in every R0 screenshot is `controlled_frame`. Which of the two transfer copies was opened isn't stated, but both carry the registered bytes, so this doesn't matter.

| Element | Identity (directly inspected) | Measured (mm) | My IFC extraction | Hand calculation (m³) | Revit-reported (m³) | IFC (m³) |
|---|---|---|---|---|---|---|
| Column | `24tlOXIsvMQfyRLiqh6fZt`, category Columns, base "Frame level", top offset 3000 | 400 × 400 × 3000 | 400 × 400 × 3000, z 0–3000 | 0.480 | **not available.** The Columns category has no Volume parameter. Recorded as a gap; **not substituted.** | 0.48 |
| Beam | `1jDfy2_jTRueAw6f5fc3Ev`, Structural Framing, offset from host 3000 | 4000 × 400 (width) × 500 (height) | 4000 × 400 × 500, z 3000–3500 | 0.800 | 0.800 (Properties; schedule row screenshot also saved) | 0.80 |
| Slab | `3wOB$MtWLSz8SJNgW3VJvy`, Generic Models, cast-in-place concrete | 4000 × 3000 × 200 | 4000 × 3000 × 200, z 3500–3700 | 2.400 | 2.400 (Properties) | 2.40 |

- **Beam width and height assignment:** verified from `R0_beam_width_400mm` and `R0_beam_height_500mm`. 400 mm is the horizontal edge of the end face and 500 mm the vertical edge, consistent with the IFC (y-extent 0.4 m, z-extent 0.5 m).
- **Directly inspected screenshots (7):** the three Properties panels, beam width, beam height, column edge (a) and slab thickness.
- **Documentary only, by filename and workbook (6):** column edge (b), column height 3000, slab edges 4000 and 3000, beam length 4000, beam schedule row.
- **Category mapping:** IfcColumn imported as Columns and IfcSlab as Generic Models. This is Revit import behaviour and doesn't affect PMI, which reads the IFC.

## 3. Provenance (Task 3)

| Item | Record |
|---|---|
| Save incident (26 Nov) | Nandini's statement, from her Explorer listing: <ul><li>`BIM_residential_building.rvt` was saved at 12:59.</li><li>`Restage_IP_ALL_MULTI_001.rvt` was saved at 12:40.</li><li>Backups `.0002` (12:21) and `.0003` (12:40) exist.</li><li>`BIM_residential_building.0001.rvt` is unchanged since 22 Nov.</li><li>The saved changes are "temporary working items only": schedules with GUID filters, view settings and hide/isolate. "No geometry edits."</li></ul> **This is a statement, not independent proof.** |
| Revit source per QV | **QV01:** undocumented, as she states. **QV09:** `Restage_IP_ALL_MULTI_001.rvt`, a file saved on 26 Nov. **QV18–QV32:** `BIM_residential_building.0001.rvt` per her session notes, all marked "Nandini to confirm". |
| Discrepancy with the screenshot record | The v2 screenshots for **QV18, QV23 and QV30** show the window title `BIM_residential_building`, not `.0001`; I inspected these directly on 26 Nov. QV21, QV22, QV27, QV28, QV29 and QV32 show `.0001`. QV18, QV23 and QV30 were therefore probably captured in `BIM_residential_building.rvt`, **the file saved at 12:59**, rather than in the unchanged `.0001`. |
| Model lines | Her statement: "No temporary model lines are known … Nandini to confirm." The QV23 130 mm screenshot snapped to `Lines : Model Lines`. These could come from the IFC import itself (axis or annotation curves) or from the session; this isn't resolved. |
| R0 session | Measure and hide/isolate only, and not saved. **The Place Structural Column tool was accidentally activated and cancelled before any placement. The Undo history was not inspected.** The workbook's own wording ("not saved by Claude") indicates an AI assistant was involved in operating Revit, whereas the cross-check sheet says "user-operated". |

**Absence of geometry edits is not independently proven.** It is supported only by her statement.

**Materiality for the computational cross-check: none.**
1. Every measured dimension and every Revit-reported volume equals the source IFC exactly. An edit to a measured element would have shown up as a difference, and none did.
2. PMI never consumes Revit files; it reads the IFC. The three source IFCs and the R0 IFC still match their registered hashes.
3. Edits elsewhere in a saved file cannot alter the measured elements' recorded values.

The limitations therefore affect only the **audit trail** of the Revit sessions, not the numerical result. They should be stated whenever the evidence is cited.

## 4. Consolidated engineering validation summary (Task 4)

Per-element values are in `consolidated_quantity_summary.csv`.

| Aspect | Result |
|---|---|
| **Third-party checks (11 QV)** | <ul><li>Three real models: SCH design, Restage, MEN-RES.</li><li>All 11 hand volumes equal the IFC reference. QV23 differs by 1×10⁻⁶ m³, explained by 1500.3 vs 1500.286 mm.</li><li>QV09's v1 4.591 m was superseded by the 4.7100 m end-to-end re-measurement.</li></ul> |
| **Synthetic R0 checks (3)** | Column, beam and slab hand volumes equal the IFC (0.48 / 0.80 / 2.40 m³). Revit volumes equal the IFC for the beam and slab; the column's is unavailable. |
| **Numerical agreement** | 14/14 agree to the precision shown. The one unexplained Revit-internal value (QV09 schedule 0.709 vs 0.7065 m³) is not material, because PMI uses the IFC. |
| **Identity evidence** | 14/14 full GlobalIds directly inspected in Revit Properties screenshots. Each GlobalId is unique in its source IFC. |
| **Interoperability limitations** | <ul><li>Revit re-categorises IFC elements (IfcSlab as Generic Models or Floors; IfcColumn as architectural Columns, with no Volume parameter).</li><li>Type labels can differ from the IFC (QV18 GBZ11b vs GBZ1d).</li><li>Revit gives edge lengths, not vertex coordinates. Polygon vertices are **calculated** under right-angle assumptions and labelled as such.</li><li>Revit schedule volumes are rounded to 3 decimals.</li></ul> |
| **Provenance limitations** | QV01's Revit file is undocumented. Probably QV18, QV23 and QV30 were captured in a file saved on 26 Nov, and QV09 likewise. The no-edit claims are declarative. Model lines are unexplained. The R0 Undo history was not inspected. The operator (person or AI assistant) is not specified. **None of these is material to the numbers (§3).** |
| **What this is** | **Computational verification:** a second software path (Revit's IFC import) and an operator reproduce PMI's IFC quantities and identities. |
| **What this is not** | **Not engineering acceptance:** no qualified reviewer, and AP-TOL is unset. **Not as-built or design ground truth:** no drawings, site survey or bar schedules; Revit measures the same authored geometry. For R0, the model is synthetic and generated by script. |
| **Approval status** | Register `d86a26ce…` and addendum `fdc1e1ce…` are unchanged. **All 88 PENDING; AP-TOL unset.** |
| **Outstanding engineering decisions** | <ul><li>AP-TOL</li><li>AP-DC06 (QV23 beam depth includes the 70 mm slab band)</li><li>AP-DC07 (QV18 height through slab)</li><li>AP-DC08 / AP-W-SLAB-COMPOSITE (QV23 probable 70 + 60 mm layered slab)</li><li>AP-CR11 / AP-CR12 (QV01 and QV09 foundations)</li><li>AP-CR13 (slab support: QV27, QV28, R0 slab)</li><li>The curing/striking combination, which has no ID</li><li>The remaining register items</li></ul> |

## 5. Closure (Task 5)

**Close the B1 / R0 measurement workstream at the computational-verification level.** No further measurements are requested: no material discrepancy was found.

**Optional items, for the audit trail only. They are non-blocking and need no new measurement:**
- Nandini confirms the Revit file for QV01, QV18, QV23 and QV30.
- She states who operated Revit during the R0 session.
- She keeps the saved `.rvt` files as they are, without restoring them, so the history isn't lost.

Nandini can move to the engineering configuration for Ahmed's nine-element model. The hypothetical inputs must be labelled per element: formwork m², rebar kg, holds, crews and the concrete variant (a declared hypothetical, not derived from C30/37). The overlap convention also needs the lead's decision, per `speckle_milestone_independent/progress_findings_01.md` §4.
