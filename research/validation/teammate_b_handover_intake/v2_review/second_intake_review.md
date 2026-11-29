# Teammate B (Nandini) — Second Handover Intake Review

**Reviewer:** Agent 2 (independent verifier) · **Date:** 2026-11-26 · **HEAD:** `c245e143bd7eb3f1e3e813f51c33fdb05e7397ae`
**Received:** `research/teammateB_handover/v2_20261126/`. The requested name was `v2_2026-11-26`; the actual folder has no hyphens. It is untracked.

**Files in this review:**
- `v2_inventory.json`: 88 files, SHA-256, plus the check of the original handover.
- `quantity_verification_results.csv`: per-element results.
- `r0_transfer/`: the canonical R0 IFC copy, the zip and `R0_transfer_record.md`.

**Restrictions observed:** no Nandini file was modified, no engineering decision was approved, and no quantity is marked as engineering PASS. The R0 pipeline is unchanged.

---

## 0. Canonical R0 IFC transfer (Priority 0, done first)

| Item | Value |
|---|---|
| Source | `research/implementation/stage5_2/controlled_frame.ifc`, the only copy |
| Transfer package | `r0_transfer/controlled_frame_R0_transfer.zip` (IFC plus `.sha256`) |
| SHA-256 | `8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c`, 4,065 bytes. Byte-identical to the source. |
| Schema | IFC4, millimetre |
| GlobalIds | Column `24tlOXIsvMQfyRLiqh6fZt`, Beam `1jDfy2_jTRueAw6f5fc3Ev`, Slab `3wOB$MtWLSz8SJNgW3VJvy` |
| Generator | `research/implementation/stage5_2/create_frame.py` (`09cbccd8…`, commit `0933719`) |

**Warning:** the registered bytes have CRLF line endings. The git blob is LF (`9dc16e93…`). Transfer the **zip**, not a GitHub download. Full details are in `r0_transfer/R0_transfer_record.md`.

Nandini's `R0_frame_check` sheet was computed from "the repo copy". It should be re-checked against the transferred hash once she receives the file.

## 1. Inventory

**v2 contents:** 88 files.
- 85 `_shareable` screenshots covering all 11 QV IDs. Their names indicate account names and taskbars are masked.
- `B1_quantity_validation_worksheet_v2.xlsx` with new sheets `R0_frame_check`, `Element_notes` and `Agent2_followups`.
- `B8_Review_Register_v2.xlsx`
- `Teammate_B_Decision_Log_v2.xlsx`
- `Measured_vs_calculated_vertices_v2.csv`

**Checks:**
- The original handover is unchanged: **55/55 files match** the first intake inventory hashes. No file was added outside `v2_20261126/`.
- No duplicate content within v2.
- The B1 v2 worksheet changes only the QV09 dimensions, method and status, plus evidence and notes columns. All reference (grey) columns are unchanged.
- The v2 workbooks cite original evidence at `Training\evidence_v2\…`. Only the masked `_shareable` copies are in the repository, which is acceptable.

## 2. Quantity evidence (Priority 2)

Per-element results are in `quantity_verification_results.csv`. Summary:

**Identity**
- All 11 GlobalIds occur **exactly once** in their source IFC, so a full-GUID screenshot is sufficient. Missing level screenshots (QV09, QV22, QV27, QV28, QV29, QV30, QV32) **do not** prevent reliable identification.
- I viewed the identity screenshots for QV09, QV18, QV23, QV29 and QV30. QV01 had already been viewed in the first intake.
- QV21, QV22, QV27, QV28 and QV32 are verified by record (filenames and Element_notes), not each viewed.

**Arithmetic**
- All 11 hand volumes equal the IFC reference values: diff 0, or +1×10⁻⁶ m³ for QV23 (1500.3 vs 1500.286 mm).
- All measured dimensions equal the IFC profile dimensions that I extracted independently with IfcOpenShell.

**QV09**
- Resolved: full GUID, `ifcfooting`, CONC-FD01-01. The new 4.7100 m dimension visibly spans end face to end face.
- The four edges plus two heights give 0.7065 m³, equal to the IFC body. The IFC has no openings.
- The v1 4.591 m value is superseded and not reproduced. The likely cause is an interior snap; that is unconfirmed and needs no further work.
- The **Revit schedule 0.709 m³** (+0.35%) remains unexplained. It is internal to Revit. PMI uses the IFC, which gives exactly 0.7065 m³. The top-face marks are separate embedded steel-plate elements in the IFC. **This is not material to the research evidence, and further investigation is not recommended.**

**QV18**
- Identity resolved: the screenshot shows the GUID, Base Level F06-13.900, NameOverride GBZ1d-500X500:667621 and 0.448 m³.
- The six edges and the height match the IFC L-profile (500×500, 200 mm legs, right-angled point list), giving 0.448 m³.
- The bbox difference (0.525×0.510) is **explained** by the −2.928° plan rotation.
- The **GBZ11b label**: in the IFC, QV18 maps only to its own `GBZ1d` type object. The eight `GBZ11b` type objects belong to columns on F01 and F02. The label therefore comes from Revit's IFC-import naming; QV23 also shows an appended suffix, "LL7-200X500 18070". The root cause in Revit is undetermined, and **identity is unaffected**.
- **Through-slab height** (base F06 plus 2,800 mm top offset): recorded as an observation only. **AP-DC07 is not resolved.**

**QV23**
- Identity resolved: GUID, host level F07-16.700, span 1500.3 mm, 0.150 m³, and the schedule row is saved.
- **The beam depth includes the slab band** (IFC check): beam z 19.00–19.50; slab `0CQnC65I52bQtPZXPSNhsm` z 19.43–19.50, with tops flush.
- The slab **abuts** the beam side, with zero across-axis overlap, so there is **no volumetric double count** between this beam and slab in the IFC.
- **The 130 mm dimension:** the IFC has 60 mm `IfcBuildingElementProxy` panels "DBD-67-…" at z 19.37–19.43, directly below the 70 mm slab. 70 + 60 = 130 mm, a probable composite or precast-panel build-up. The 130 mm screenshot itself snaps to **Model Lines** with a Revit error dialog open, so it is weak evidence; the IFC geometry is the better basis.
- **AP-DC06** (beam depth basis) and **AP-DC08 / AP-W-SLAB-COMPOSITE** (layered slab) remain engineering decisions and are **not resolved here**.

**QV30:** identity resolved (GUID, tag 667729, 1,000 mm, 0.560 m³). The dimensions are supported.

**QV01, QV21, QV22, QV27, QV28, QV29, QV32:** identity, dimensions and calculations are consistent. Schedule rows are saved for all except QV01, where the framing schedule view exists but no row screenshot. The near-identical GUIDs of QV21 and QV29 are each unique and now captured in full.

## 3. Measurement methodology and the vertex evidence decision (Priority 3)

**What the Revit measurements are:**
- They are an **independent computational cross-check** of PMI's IFC interpretation: a different software kernel (Revit's IFC import) and a different operator reproduce PMI's dimensions and volumes.
- They are **not** independent of the IFC geometry, since they measure the same authored model.
- They are **not** design or as-built ground truth: no drawings, bar schedules or site measurement are involved.
- Agreement to 0.000 m³ is expected for unmodified extrusions and confirms consistency, not correctness of the design.

**`Measured_vs_calculated_vertices_v2.csv`:**
- It is correctly labelled. Every row says "CALCULATED from measured edge lengths assuming right angles; coordinates not measured".
- This review never treats those rows as measured vertices.

**Sufficiency for the intended geometric cross-check:**

| Element | Assessment | Unverified assumption | Is more evidence necessary? |
|---|---|---|---|
| Rectangular elements (QV01, QV09, QV21–QV32) | **Sufficient.** All four edges agree (QV09) or opposite edges are consistent, and the IFC profiles are exact rectangles. | Right angles (not measured) | **No.** A parallelogram with these edge lengths would need a large skew to change volume measurably; the IFC point lists are rectangular. |
| QV18 L-profile | **Sufficient for volume; weakest element.** | Right angles and the edge-to-vertex order (reconstructed) | **Not required.** The six edges match the IFC point list exactly, and any other arrangement of these lengths would not close as an L. If more rigour is wanted, the simplest reproducible step is one more measurement: the outer diagonal, expected 707.1 mm for a 500×500 corner, or two interior angles with Revit's Angular dimension. |

**Direct coordinate extraction is not necessary** for the cross-check. If it is wanted, the simplest reproducible procedure is the PMI-side IfcOpenShell extraction of profile point lists, which this review performed and records in the CSV column `ifc_profile_dims_m`. That is computational, not an independent measurement.

## 4. Engineering approval register (Priority 4)

| Check | Result |
|---|---|
| `All_88` sheet: IDs | **88 rows, 88 unique, equal to the 75 register rows plus the 13 AP-X addendum rows.** Descriptions match the source files verbatim. |
| Status | All **PENDING**. **0** decision, decided-by, date or condition cells are filled. |
| AP-TOL | PENDING, decision empty. **Remains unset.** |
| `All_75_original` | Identical to the v1 `All_75` sheet. |
| `Proposed_addendum` | Overlap column added: items 1–5 map to AP-X-FW-01..04 and item 6 to AP-X-SEQ-01, both marked "to confirm". Item 7 (curing/striking combination) has **no** overlapping ID, consistent with my architecture review. |
| Repository register | `priority_approval_register.csv` is unchanged (`d86a26ce…`). |

**Three different things, kept separate:**
1. **Computational verification:** this review. PMI's quantities and identities are reproduced.
2. **Evidence completeness:** identity and dimensions are complete for all 11 elements; the residual gaps are listed in §5.
3. **Engineering acceptance:** none exists. That requires a qualified reviewer, and AP-TOL first.

### Revit save incident

The handover files contain **no written account** of the incident, so I have assessed only what the evidence shows:
- **PMI inputs are unaffected.** The three source IFCs in `data/raw/` still match their registered download hashes (Restage `9162a43f…`, BIM_residential `9c5bfc05…`, Schependomlaan `03c2a13b…`). Revit does not write back to an IFC unless it is explicitly exported.
- **Revit-side provenance is affected.**
  - The QV29 v2 Properties screenshot was captured in a window titled **"BIM_residential_building.0001"**, which is Revit's numbered backup-file naming. Other sessions (QV18, QV23, QV30) show "BIM_residential_building".
  - The QV23 130 mm screenshot snaps to **Model Lines**, which shows content was added to that Revit session.
  - QV01 (v1) records that Revit unjoined elements on import.
  - Measurements may therefore have been taken in a Revit project that had been saved and possibly edited.
- **What the evidence supports:** for the 11 measured elements, every measured dimension equals the source IFC. That is positive evidence that *those elements' measured geometry* matched the IFC. It **does not verify** that no geometry edits occurred elsewhere, or that the saved file is unmodified.
- **Action, low effort:** Nandini should state which Revit file each v2 screenshot came from and whether anything was saved over a working copy. Future sessions should open the IFC fresh, read-only, and never save. No re-measurement is required unless she reports edits to measured elements.

## 5. Remaining work (Priority 5)

| Category | Item |
|---|---|
| **Evidence verified** | <ul><li>Identity of all 11 elements (full GUID; 5 viewed, 6 by record)</li><li>QV09 endpoints and the corrected 4.7100 m</li><li>QV18 identity and level</li><li>All 11 hand volumes equal the IFC references</li><li>The QV18 bbox explained</li><li>B8: 88/88 PENDING</li><li>Original handover unchanged</li><li>Vertex CSV honestly labelled</li></ul> |
| **Evidence incomplete** | <ul><li>Schedule-row screenshots for QV01, QV09, QV18 and QV30 (values seen live). This is low value, because the Properties screenshots already show the volumes; not required.</li><li>The save-incident statement (§4)</li><li>Nandini's `R0_frame_check` re-run against the transferred file</li></ul> |
| **Unexplained discrepancies** | <ul><li>QV09 Revit schedule 0.709 vs 0.7065 m³ (Revit-internal; **not material**)</li><li>QV18 Revit type label GBZ11b (Revit import naming; **identity unaffected**)</li><li>QV09 v1 4.591 m (superseded)</li></ul> |
| **Engineering decisions pending** | <ul><li>AP-TOL: prerequisite for any PASS</li><li>AP-DC07: QV18 height through slab</li><li>AP-DC06: QV23 beam depth includes the slab band</li><li>AP-DC08 / AP-W-SLAB-COMPOSITE: 70 + 60 mm layered slab</li><li>AP-CR11 / AP-CR12: QV01 and QV09 foundations</li><li>AP-CR13: QV27 and QV28 slab support</li><li>Curing/striking combination: no ID</li><li>All 88 PENDING</li></ul> |
| **Further measurements required** | <ul><li>**R0 Tier A** (column, beam and slab of the transferred `controlled_frame.ifc`): the only remaining measurement work with clear research value.</li><li>*Optional:* QV18 outer diagonal (expected 707.1 mm) or one interior angle.</li><li>*Optional:* select one DBD-67 panel to confirm the 60 mm layer.</li><li>Nothing else is requested.</li></ul> |

None of these items blocks the Speckle/I04 implementation. B1 remains a third-party computational cross-check outside the critical path.

---

## Addendum (2026-11-26, pre-freeze): direct inspection of the remaining identity evidence

**Correction to §2:** the earlier text says QV01's identity screenshot "had already been viewed in the first intake". That was wrong; it had been checked only through the worksheet record. All identity evidence has now been **directly inspected**:

| Element | Screenshot inspected | Directly observed | Window title |
|---|---|---|---|
| QV01 | `QV01_selected_guid_match_shareable.png` (the Properties panel in `…_properties_guid_3d_view` shows the GUID truncated) | IfcGUID `00IbOoI7nFSxfp71ZyLBPm`, ifcbeam | IFC Schependomlaan |
| QV21 | `QV21v2_properties_GUID_type_level_volume` | `04Z2pDbq59gubXi5cneOpX`, host B01-5.850, span 1500.0 mm, 0.150 m³ | **BIM_residential_building.0001** |
| QV22 | `QV22v2_properties_GUID_type_volume` | `0CQnC65I52bQtPZXPSNgJD`, tag 667039, span 1500.0 mm, 0.120 m³ | **BIM_residential_building.0001** |
| QV27 | `QV27v2_properties_GUID_area_volume_thickness` | `1ZYJGfcOv35fKozx6g84Vm`, 100 mm, 1.296 m², 0.130 m³ | **BIM_residential_building.0001** |
| QV28 | `QV28v2_properties_GUID_area_volume_thickness` | `26QRM2wU50HgKXlvA7A1hN`, 130 mm, 1.657 m², 0.215 m³ | **BIM_residential_building.0001** |
| QV32 | `QV32v2_properties_GUID_length_area_volume` | `2cXeH1oUL3_RnPwCiVXH_c`, tag 833736, 1625 mm, 1.462 m³ | **BIM_residential_building.0001** |

**Basis of the evidence now:**
- All 11 identities are **directly inspected**. QV09, QV18, QV23, QV29 and QV30 were inspected in the main review; the six above in this addendum.
- **Documentary only:** dimension screenshots not individually opened, live schedule values that were seen but not captured (QV01, QV09, QV18, QV30), and the Element_notes method descriptions.

**Provenance update to §4:**
- **Six** of the nine v2 MEN-RES screenshots (QV21, QV22, QV27, QV28, QV29, QV32) were taken in `BIM_residential_building.0001`, which is Revit backup-file naming.
- QV18, QV23 and QV30 were taken in `BIM_residential_building`.
- Every observed value still equals the source IFC.
- Nandini's source-file clarification remains the outstanding item. No re-measurement is required unless she reports edits to measured elements.

**Unchanged:** all 88 approvals PENDING. AP-TOL, AP-DC06, AP-DC07 and AP-DC08 are not resolved. No quantity is an engineering PASS.
