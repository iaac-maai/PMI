# PMI ↔ S3/S4 integration: queue assessment, lead decisions and implementation plan

**For:** Chloe (project lead), Ahmed (architecture / S3–S4), Nandini (engineering).
**From:** PMI lead developer. **Date:** 2026-11-29. **Demonstration:** 3 December 2026.
**Status:** shared technical handover. It is a planning document and approves nothing. All 88 engineering approvals stay PENDING, AP-TOL is unset, and real-project eligibility is false. Option A is authorized for **compatibility testing only**, and M-A stays open for engineering approval. Nine-element scheduling execution is **not authorized** (D13).

Paths: `S3/` = `research/teammateA_handover/latest_speckle_transfer/14_S3_Integration_Handover/`, `S4/` = `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/`. Ahmed's files are read-only for PMI and are never modified.

Evidence labels: **V** = verified (read in the file or code), **C** = claimed (a teammate document says so; not independently reproduced), **I** = inferred. Evidence level: almost all of S3/S4 is level 1 (hypothetical nine-element model, computational checks only). No engineer has reviewed any of it.

The assessment in sections 1–2 was prepared read-only on 2026-11-29 by a PMI research specialist. The lead developer re-checked three of its code citations: the concave-solid rejection in `pmi_core/bim/geometry.py:55-58`, the one-storey check in `research/implementation/speckle_milestone/engineering.py:64`, and the 88-approvals check in `pmi_core/adapters/ifc4d.py:127`. The `.xlsx` workbook in `research/teammateB_handover/speckle_structural_test_01/` could not be read with the available tools.

---

## 1. Assessment by priority area

### a. Controlled non-convex IFC geometry (S4 V2 columns, bbox guard)
- **Completed by Ahmed:**
  - Computational IFC4 files for V1 (`f142bef8…`) and V2 (`bb97ad70…`) using the SLAB > COLUMN > BEAM split, with 0 unresolved cells (C, `S4/reports/S4_Geometry_Topology_Transformation_Report.md`).
  - The V2 columns C01–C04 are closed but non-convex `IfcFacetedBrep` solids. An L-shaped cap from z 3.3 to 3.5 sits outside the unchanged slab edge (the 50 mm projection) (C).
  - He compared options A–D and recommends either relaxing the engine or running V1 only (C, `S4/reports/S4_Scheduler_Compatibility.md`).
- **PMI engine facts:**
  - The importer rejects concave solids, `pmi_core/bim/geometry.py:55-58` (V), and lines 68-73 limit the body types it accepts (V).
  - The milestone bbox guard, `engineering.py:193-195`, rejects a pair only when all three axes overlap by more than 1e-8 (V).
  - The divergence-theorem volume formula is valid for any closed, consistently oriented mesh. The convexity test also excludes self-intersecting input (V for the code; I for its intent).
- **Lead decision D1:** non-convex support for V2 is authorized, behind an isolated, explicitly qualified new entry point. R0 behaviour is unchanged, and Ahmed's envelope and the 50 mm projection are not modified.
- **Evidence:** level 1, C only. PMI has not yet reproduced the convexity or bbox predicates on the S4 files; that is task T09.

### b. Solid-intersection validation
- **What S4 did:**
  - `S4/tools/s4_validate.py` tessellates each solid with IfcOpenShell and ray-casts grid cells (V). Its own note says this is exact only for **orthogonal polyhedra** (V).
  - Reported: 0.0 m³ maximum pairwise overlap over 36 pairs, the union unchanged, and a negative control that finds the 20 original overlaps (C).
  - EXPRESS ran in a separate environment with pytest and reported 0 issues (C). PMI has never run EXPRESS validation.
- **What a real validation needs (I):**
  1. A method that works for general B-reps.
  2. A self-intersection check on each solid.
  3. A face-contact rule: V2 caps touch the slab edge, so their bboxes overlap while the solids are disjoint.
  4. An implementation independent of Ahmed's validator (the C01 lesson).
  5. Negative controls: the 20 original overlaps, a touching-face pair, a small true overlap.
  6. A declared computational tolerance, explicitly **not** AP-TOL.
- **Lead decision D12:** the lead developer proposes and documents the computational tolerance from the model units, numerical precision and kernel. Verifier review and negative-control tests are required before acceptance. Bboxes stay as the broad phase, and robust intersection runs on candidate pairs.

### c. Multiple storeys and support relationships
- **Completed:**
  - Two storeys are kept: Level 00 holds the columns, Level 01 the beams and slab (C).
  - Storey GlobalIds differ between V1 and V2, so the versions must never be joined by storey (C, `S3/S3_Scheduler_Compatibility_Gap_Analysis.csv` GAP-12).
  - Face and contact registers: 16 contacts in V1 and 24 in V2 (C, `S4/nandini/S4_Nandini_Geometry_Handover.md`).
- **Engine facts:**
  - `engineering.py:64` requires exactly one storey (V).
  - `pmi_core/construction/classification.py:22-32` resolves each element's storey (V).
  - Links between elements come only from the manifest's `support_links` (`engineering.py:196-198`, V).
  - Dependencies are generated within each package only (`pmi_core/construction/engine.py:155`, V).
- **Lead decision D2:** multiple storeys are authorized. Storey identities are preserved, and explicit engineering support relationships are required. Support is **never inferred from contact**; contacts are evidence offered to Nandini.

### d. Construction-method and material classification
- **Engine facts:**
  - Classification uses only regular expressions on material names (V, `classification.py:7-17, 34-37`). "C30/37" matches CR06 (method unstated), so the scope is `classification_only` and no package is created (V).
  - The milestone concrete check expects `HA-25/P/20/XC2` (`engineering.py:154`, V).
  - Registration hashes are hard-coded (`application.py:15-16`, V).
- **Lead decision D3:** a rule and data-contract change, not a renamed material in the IFC. C30/37 stays the strength designation, and the construction method becomes a separate explicit engineering input.
- **Lead decision D4:** C30/37 is a distinct concrete specification. Its hypothetical parameters come from Nandini; nothing is fabricated or silently substituted.

### e. Nandini's executable engineering configuration
- **What exists:**
  - Only Ahmed's **architectural template**, `S3/source/12_S1_…/handover/S1_Engineering_Configuration.json`. It is HYPOTHETICAL / NOT_APPROVED and lists `missing_engineering_inputs` (V).
  - Nandini's configuration is NOT_RECEIVED (C), and `S4/app/src/s2_engineering.py:56` reports this (V).
  - The request template exists (`S3/S3_Nandini_Engineering_Input_Request.md/.csv`, 18 rows, V).
- **What PMI needs** (as read in `engineering.py:124-177`, V):
  - **Per GlobalId:** `formwork_m2`, `reinforcement_kg`, `sequence`, `formwork_rule`, `reinforcement_boq`; the inspection, curing and striking hours; the three condition strings; `manual_handling_and_staged_supply`.
  - **Per document:** `concrete_specification`, `catalogue`, `crews`, `crew_by_operation`, `equipment`, `support_links` and a `scheduling` block.
  - **Also:** the M6 inspection-hours basis.
  - Everything is declared HYPOTHETICAL. Formwork depends on the Option A geometry, so Ahmed's face register is an input to Nandini (C).

### f. Compatibility with Ahmed's S4 schedule adapter and visualization
- **Completed by Ahmed:**
  - `S4/app/src/s4_schedule_adapter.py` reads `schedule.json` (`pmi-schedule/1`), optionally with `viewer.json` and `manifest.json`. It is standard library only and computes no values (V).
  - A three.js renderer (vendored, no Node.js) with API and mouse selection, multi-select, isolate and reset, Gantt-to-element links in both directions, and playback. It is keyed by `application_id`. Edge self-tests: 15/15 with no schedule and 26/26 with a synthetic fixture (C, `S4/reports/S4_Test_Report.md`).
- **Field compatibility:** the adapter's field names match `pmi_core/schedule_result.py:25-75` and `pmi_core/viewer_data.py:13-33` (V). Gaps:
  - `pmi-schedule/1` has no timezone field (V);
  - `capacity_checks` is not copied (V);
  - whether `cost.total_direct_reference_eur` is present is unknown.
- **Acceptance behaviour:**
  - `source_ifc_sha256` must be one of the S4 crosswalk hashes, so output from PMI's 3-element frame is **rejected by design** (I from the code).
  - The approvals check passes on an **empty** `pending_approvals` list, which is weaker than PMI's rule of exactly 88 (V; a point for Ahmed).
  - Unknown GlobalIds are dropped with a warning, whereas PMI's link-table validator rejects them (V).
- **Identity (I):**
  - Link-table `/1` evidence ties a Speckle version to the same IFC bytes. Ahmed's Speckle versions are Rhino bundles, and his IFC GlobalIds are derived offline (C, GAP-10).
  - His route therefore needs a link-table `/2` with an explicit offline-derived kind (task T11).
  - `guid_audit` applies only to an IFC-upload route.
  - His renderer key is not an official viewer object ID, which he states himself (C).
- **Lead decisions:**
  - D6: run his adapter unmodified in an isolated PMI test environment after a source and dependency review. An empty approval list is never treated as approval.
  - D8: his S4 renderer is the **primary** integration target for 3 December, subject to acceptance testing. The PMI fallback is the backup.
  - D9: evidence from his renderer never satisfies official Speckle viewer verification; a separate PMI-renderer status is proposed.

---

## 2. Revised acceptance criteria for T04 and T06

**T04 is replaced by T04′, S4 output-contract conformance.** The Plotly selection adapter and the synthetic Speckle response (M4-B/C/D) are dropped, because Ahmed's renderer and the PMI fallback already provide them. T04′ acceptance:
1. An independent PMI-side check, built from the S4 contract, confirms that PMI output carries every field the S4 adapter reads, with UTC-offset timestamps and `real_project_eligible: false`.
2. Ahmed's adapter, run unmodified on PMI output, is checked for timezone, `capacity_checks`, cost totals, source hashes and approval-state handling. An empty approval list is never approval.
3. The 3-element frame is shown to be rejected on its source hash, as expected; nothing is spoofed.
4. Gaps are listed, and PMI-side gaps are fixed in PMI.
5. No teammate file is modified.
6. The 83/83 baseline holds, with a separate verifier review.

**T06 becomes T06′, a viewer ADR.**
- It adopts `S4/viewer/S4_Programmatic_Viewer_Capability_Assessment.md` by reference.
- It adds only what that assessment lacks: the licences of `@speckle/viewer` and three.js, the Node.js requirement, offline behaviour, and citations re-checked against official documentation with access dates (web access authorized).
- No Node.js is installed. The path is already chosen by D8.

---

## 3. Lead decisions of 2026-11-29 (summary; the full text is in `docs/development_handover.md`)

| ID | Decision |
|---|---|
| D1 | Non-convex V2 geometry authorized behind an isolated, qualified entry point. Not V1-only. Envelope and 50 mm projection unchanged. |
| D2 | Multiple storeys authorized. Storey identities preserved. Explicit support links required; never inferred from contact. |
| D3 | Rule and data-contract change. C30/37 stays the strength; the construction method is a separate explicit engineering input. |
| D4 | C30/37 as a distinct specification. Parameters from Nandini; no fabrication or substitution. |
| D5 | Register the V1/V2 computational IFC hashes after G2 is resolved and byte-exact reproducibility is verified. This is not scheduling authorization. |
| D6 | Ahmed's adapter runs unmodified in isolated PMI tests after review. An empty approvals list is never approval. |
| D7 | The offline-derived crosswalk is used for 3 December. A link-table v2 proposal adds an offline-derived evidence kind. Offline identities are never presented as official. |
| D8 | The S4 renderer is primary for 3 December (subject to acceptance). The PMI fallback is the backup. The official Speckle viewer is secondary research. Web access authorized; no Node.js. |
| D9 | Renderer evidence never counts as official Speckle viewer verification. A separate PMI-renderer status is used. |
| D10 | The demonstration target is S4 with V1 and V2 and real controlled scheduling outputs, if all gates pass. Otherwise only verified capabilities are shown, with the limitations disclosed. |
| D11 | No publication of the computational IFC to Speckle now. The original versions are preserved. |
| D12 | The lead developer proposes the computational tolerance. Verifier review and negative controls are required. Separate from AP-TOL. Bbox broad phase plus robust narrow phase. |
| D13 | Nine-element scheduling execution is **not authorized**. It is authorized separately after geometry qualification, configuration intake and scheduling-readiness verification. |

**Roles:** the PMI lead developer (Claude) coordinates and implements the remaining repository development. Historical references to Agent 1 are kept for provenance; no separate developer is assumed.

---

## 4. Revised queue (approved 2026-11-29)

| Priority | ID | Scope |
|---|---|---|
| 1 | T09 | Geometry assessment and implementation proposal (non-convex V2, solid intersection, computational tolerance) |
| 2 | T12 | Multi-storey, support, material and construction-method requirements and design |
| 3 | T04′ | S4 output-contract conformance |
| 4 | T11 | Offline-derived identity evidence proposal (link table v2, PMI-renderer status) |
| 5 | T06′ | Viewer ADR adopting Ahmed's assessment |
| 6 | T13 | Intake of Nandini's configuration, when received |

Blockers: B3a engine generalization (lead developer), B3b Nandini's inputs, B3c nine-element execution (not authorized), B4 G2 (lead developer), B5 Ahmed's manual viewer protocols not run, B6 S4 hash registration after G2.

---

## 5. What each person is asked for

- **Nandini:**
  - the construction-method statement;
  - the C30/37 hypothetical construction parameters, curing and release conditions, productivity assumptions and catalogue references;
  - per-element inputs (formwork, reinforcement, sequence, inspection, curing and striking hours, and so on);
  - explicit support links;
  - the M6 inspection-hours basis.
  The request template is `S3/S3_Nandini_Engineering_Input_Request.md`. Ahmed's face and contact registers are offered as evidence, not as support.
- **Ahmed:**
  - run the S3 and S4 manual viewer verification protocols;
  - decide whether the S4 adapter should refuse an empty approvals list or a count other than 88;
  - keep the originals unchanged.
  PMI will not duplicate his geometry transformation, identity mapping or visualization.
- **Chloe:**
  - authorize nine-element execution only after the gates in D13;
  - review the implementation plan in section 6 when it is presented.

---

## 6. Implementation plan

To be completed after the T09 and T12 assessments. It will set out the controlled geometry and scheduling generalization with explicit acceptance criteria, and will be presented to the project lead before implementation.
