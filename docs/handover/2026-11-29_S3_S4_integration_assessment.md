# PMI ↔ S3/S4 integration: queue assessment, lead decisions and implementation plan

**For:** Chloe (project lead), Ahmed (architecture / S3–S4), Nandini (engineering).
**From:** PMI lead developer. **Date:** 2026-11-29. **Demonstration:** 3 December 2026.
**Status:** shared technical handover. It is a planning document and approves nothing. All 88 engineering approvals stay PENDING, AP-TOL is unset, and real-project eligibility is false. Option A is authorized for **compatibility testing only**, and M-A stays open for engineering approval. Nine-element scheduling execution is **not authorized** (D13).

Paths: `S3/` = `research/teammateA_handover/latest_speckle_transfer/14_S3_Integration_Handover/`, `S4/` = `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/`. Ahmed's files are read-only for PMI and are never modified.

Evidence labels: **V** = verified (read in the file or code), **C** = claimed (a teammate document says so; not independently reproduced), **I** = inferred. Evidence level: almost all of S3/S4 is level 1 (hypothetical nine-element model, computational checks only). No engineer has reviewed any of it.

The assessment in sections 1–2 was prepared read-only on 2026-11-29 by a PMI research specialist. The lead developer re-checked three of its code citations: the concave-solid rejection in `pmi_core/bim/geometry.py:55-58`, the one-storey check in `research/implementation/speckle_milestone/engineering.py:64`, and the 88-approvals check in `pmi_core/adapters/ifc4d.py:127`. **Correction (T12, 2026-11-29):** the `.xlsx` workbook in `research/teammateB_handover/speckle_structural_test_01/` *can* be read (openpyxl, read-only). It contains no engineering values, and its `Open_items` sheet states that the engineering configuration is MISSING (V).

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

## 6. Implementation plan (proposed 2026-11-29; awaiting the lead's approval)

Sources: `docs/proposals/T09_geometry_assessment_and_proposal.md` and `docs/proposals/T12_storeys_support_material_method_requirements.md`. Every item below is new code behind new entry points. The frozen R0 path, the 3-element milestone outputs, Agent 1's files and Ahmed's files are not edited. Each phase gets its own tests, a separate verifier review and its own checkpoint commit, and the 83/83 baseline is required.

### What T09 and T12 established
- **Geometry (T09, reproduced independently, not using Ahmed's validator):**
  - S4 V1 and V2 each have 9 elements on 2 storeys, all closed, consistently oriented single-shell meshes.
  - Volumes are 12.320 and 13.510 m³, matching the authored values.
  - Only the 4 V2 columns are non-convex, and the 50 mm projection is confirmed.
  - The milestone bbox guard trips only on V2 C01–C04 × S01.
  - The S1 originals have 20 true overlaps each; S4 has 0 overlaps and 16 face contacts per version.
  - The **convexity check, not the volume formula, is what blocks V2**, and it is today's only protection against self-intersecting meshes.
- **Kernels (T09, measured):**
  - OpenCASCADE booleans miss overlaps up to 1e-4 m deep.
  - CGAL reports touching faces as overlaps.
  - The other two kernels fail many cases.
  - A **scratch prototype** of a PMI-owned narrow phase (numpy and shapely, both already installed) matched the expected classification on all listed controls **except** the face versus edge/point contact split (not implemented) and the case at a depth exactly equal to the tolerance (N7b, undefined). It matched the OpenCASCADE volumes to within 1.1e-14 m³ above OpenCASCADE's blind depth. It detected overlaps from 2e-6 m deep and took 2 s or less per model. It is **not production code**: it emits only CONTACT (the face versus edge/point split is not implemented), and its behaviour at a depth exactly equal to the tolerance is still inconsistent between fixtures (verifier finding C2) and must be fixed in implementation.
- **Engine (T12, code reading):**
  - One hard storey gate (`engineering.py:64`); no storey GlobalId is preserved.
  - "C30/37" always classifies as CR06, so no package is created.
  - The concrete is hard-coded to HA-25 in two places.
  - Support links have no provenance; a bad link raises a bare `KeyError`; there is no cycle check before handover.
  - Storey order is unsafe: Level 01 is at 3.5 m but its beams are at 3.0–3.3 m.

### Phase 0: prerequisites (lead approval needed)
- P0.1 Add `pmi_core/bim/geometry.py`, `pmi_core/adapters/ifc.py`, `pmi_core/construction/classification.py` and `pmi_core/construction/engine.py` to the protected-integrity manifest, so the "unchanged" claims can be checked mechanically (`check_integrity.py --record`, additive, through the approval prompt).
- P0.2 Record a golden capture of the 3-element frame's outputs: makespan 20,295 min, 21 activities, 26 edges, plus the digests. It goes under `outputs/t12/golden/` and is compared after every phase.
- P0.3 G2 fix (B4), implemented by the lead developer from the proven handover. Then D5 registration of the S4 V1/V2 hashes after byte-exact reproducibility is verified (B6).

### Phase 1: qualified non-convex geometry (T09; D1, D12)
- New `pmi_core/bim/geometry_qualified.py` (closed-polyhedron volume with closure, orientation, manifold, single-shell, degeneracy and **self-intersection** checks) and `pmi_core/bim/solid_intersection.py` (bbox broad phase, then a narrow phase classifying DISJOINT, CONTACT_FACE, CONTACT_EDGE_OR_POINT or OVERLAP).
- New quantity basis `qualified_closed_polyhedron_volume`. It runs as a separate pass after import, and R0 `import.json` stays byte-identical.
- **Tolerance (D12): 1e-6 m proposed** after unit conversion. It is pending the lead's decision G-Q1, verifier review and the negative controls. Models are refused when coordinates exceed 1e4 m or the declared precision is coarser than 1e-4 m. This is a computational tolerance, **not AP-TOL**, and not an engineering approval. The implementation must define one inclusive/exclusive rule at a depth exactly equal to the tolerance, and test that depth and ±10 % around it.
- **Acceptance:**
  - S4 V1 and V2 qualify, with 0 overlaps.
  - The S1 originals are refused, with exactly 20 overlaps each.
  - The touching-face pair is CONTACT_FACE.
  - Small true overlaps from 2e-6 m are OVERLAP.
  - Open, flipped, two-shell, sliver and self-intersecting meshes are refused; a valid non-convex dent is accepted.
  - The OpenCASCADE cross-check agrees above its blind depth.
  - R0 and the golden capture are unchanged.
  - 83/83, and a verifier review that includes independent negative controls.

### Phase 2: storeys, support, method and concrete (T12; D2, D3, D4)
- `qualify_multistorey()` keeps storey GlobalIds and names in the new output only. `compare_storey_registers()` reports V1/V2 storey-ID differences but refuses to join on them. Order comes **only** from explicit support links, never from storey, elevation or contact.
- **Support-link contract:** IDs, per-version source hash, supporting and supported GlobalIds, events, FS only, explicit lag, DR09 or DR10 cited, `support_basis`, `declared_by`, `evidence_ref`, `hypothetical_fixture`, and PENDING approval IDs. All problems are reported together, with a cycle check before handover.
- `classify_with_method()` wraps the unchanged `classify()`. A UI06 `cast_in_place` declaration resolves CR06 elements only. Declarations that conflict with the material name are refused. "C30/37" is kept as `strength_designation`. A parallel package builder (Option 6) must be byte-identical to `build_construction` for a cast-in-place element.
- **C30/37 specification contract:** required fields with no defaults; all missing fields listed before refusing; the strength class must match the IFC material exactly; any catalogue row whose description lacks the designation Nandini supplies is refused (no silent HA-25).
- **T13 intake validator:** verdicts PRESENT_VALID, MISSING, INVALID_TYPE, INVALID_VALUE, CONFLICT, UNKNOWN_IDENTIFIER and NOT_HYPOTHETICAL. It reuses Ahmed's `s2_engineering.py` by reference and never fills a value.
- **Acceptance:**
  - About 50 tests on a synthetic two-storey fixture, with hand-calculated expectations: 14 activities and 17 edges with one link; 16 edges and no inferred edges with zero links.
  - The old entry point still refuses two storeys.
  - R0 and the golden capture are unchanged.
  - 83/83, and a verifier review.

### Phase 3: S4 conformance and identity (T04′, T11)
- **T04′** (acceptance in section 2): an independent conformance check, and Ahmed's adapter run unmodified in isolation (D6). The 3-element frame is rejected on its source hash. Gaps go to Ahmed and PMI fixes its own.
- **T11:** a link-table `/2` proposal with an offline-derived evidence kind and a separate PMI-renderer selection status (D7, D9). Implementation follows after approval.
- **T06′:** the viewer ADR, which can run in parallel (web access authorized).

### Phase 4: V1/V2 qualification run (needs Q7) and scheduling (needs D13 plus Nandini)
- With Q7 approval: qualification only (geometry, storeys, classification and the intake verdicts) on S4 V1 and V2. This is not estimation or scheduling unless approved. It produces the revision report (quantity changes, geometry changes) for the demonstration.
- With D13 lifted **and** Nandini's configuration received and passing T13: estimation, CPM, CP-SAT, IFC4D and the S4 adapter for V1 and V2, plus the V1/V2 programme and cost comparison in the S4 renderer, under the same verification gates.

### Critical path and demonstration fallback (D10)
- **The gating item for real V1/V2 scheduling outputs is Nandini's engineering configuration** (B3b). None of its values exist today: her workbook's `Open_items` says MISSING. Without them, estimation and scheduling cannot run without fabrication, which D4 forbids.
- If the gates are not met by 3 December, only what is verified at that time will be shown, with the limitations disclosed. **None of the following exists yet**; each item can be shown only once its gate is met:
  - qualified V1/V2 geometry: after Phase 1 is implemented and verifier-reviewed, and Q7 is approved;
  - the S4 renderer showing PMI output: after T04′ acceptance (D8);
  - revision detection and concrete quantity changes from PMI: after the Phase 4 qualification run (Q7);
  - an intake report of the missing engineering inputs: after the T13 validator is built (it is queued as blocked on Nandini; a fixture-only build would need the lead's approval).
- **What is verified today:** the existing 3-element controlled programme (CPM, CP-SAT, linked selection, playback) on the PMI fallback, plus T09's assessment-level geometry facts about S4, presented as an assessment and not as qualified output.

### Decisions requested from the lead
| ID | Question | Recommendation |
|---|---|---|
| G-Q1 | Tolerance 1e-6 m or 1e-5 m; keep the refusal for precision coarser than 1e-4 m | 1e-6 m; keep the refusal |
| G-Q2 | Module location: `pmi_core/bim/` or a research path | `pmi_core/bim/` (new files only) |
| G-Q3/Q4 | Basis name; OpenCASCADE cross-check in tests only, or at runtime too | Name as proposed; tests only |
| P0 | Add the four `pmi_core` files to the integrity manifest; golden capture | Yes to both |
| S-Q1 | Parallel package builder (Option 6), or an exception to edit `construction/engine.py` | Option 6 |
| S-Q2 | UI06-resolved elements keep CR06 and add CR05 routing, with AP-CR05 and AP-CR06 PENDING | Yes |
| S-Q3 | Support-completeness rule (every element supported or declared on ground/foundation) | Yes |
| S-Q4 | Allowed link events (RELEASE, STRIP or POUR before FORM) | Confirm with Nandini |
| S-Q5 | Refuse any catalogue stand-in for C30/37; whether AP-W-*-CONC (described as HA-25) cover an HA-30 variant | Refuse stand-ins; the coverage question goes to Nandini and the approval owner, and no approval rows are added |
| Q7 | Qualification-only run on S4 V1/V2 before D13 is lifted | Yes, qualification only |
| Q8 | Support links declared per version | Yes |
| G-Q5 | Keep the small/large overlap split (reporting only) | Yes, reporting only |
| G-Q6 | Send PMI's contact list to Nandini as evidence alongside Ahmed's register | Yes, labelled as evidence, not support |
| G-Q7 | Verifier scope: re-run the `outputs/t09` experiments, or review the implementation only | Review the implementation and re-run the negative controls independently |
| S-Q6 | Module names and locations for the T12 entry points (no `stage5_5` name) | New modules beside the Phase 1 ones, named in the implementation plan |
| S-Q10 | Produce a "candidate pairs for review" table from the contact register for Nandini | Yes, as evidence only |

Also found (nothing changed): the CR06 rule misses three-digit strength classes ("C100/115" falls through to CR01); and `engineering.py:196-198` raises a bare `KeyError` on a bad link, with no cycle check before handover. Both are recorded for the owner of the frozen or milestone path.
