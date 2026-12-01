# Intake: Nandini's hypothetical engineering delivery, config v3 (historical) and v4 (primary candidate)

Date: 2026-11-30. Branch `development/pmi-autonomous`. Read-only combined assessment by the construction-planning specialist.
Scope: `scope: hypothetical_fixture_only`, `real_project_eligible: false`. All 88 approvals stay PENDING. AP-TOL is unset. Nothing below is an approval, a validation or an acceptance of any engineering value. **D13 in force:** no duration, cost, schedule, CPM or CP-SAT result is produced or reported for the nine-element models. Evidence labels: [V] verified by recomputation in this task, [C] claimed by the delivery and not independently reproduced, [I] inference.

## 1. Files, hashes and byte stability

Directory: `research/teammateB_handover/speckle_structural_test_01/workbooks/`. Hashes computed with `sha256sum` before any other step and again after all work (identical).

| File | Bytes | SHA-256 | Role |
|---|---|---|---|
| `v4/PMI_S4_Hypothetical_Engineering_Config_v4.xlsx` | 188,339 | `9957438f4fb19434449dd92d038a396cc802b6d3c09088ba1e7ea28bbd7a7fd3` | PRIMARY candidate |
| `v4/Teammate_B_Decision_Log_v6.xlsx` | 20,143 | `786ee41c97b7fd81cbbed4a494b19f1b207d1ee66a3a217fd6f3f09964a8cfb5` | decision log |
| `v3/PMI_S4_Hypothetical_Engineering_Config_v3.xlsx` | 40,581 | `d42ca50b887f4cfb98c293608b5f1fe3c3521c66893bb3b9a393b2134fb05435` | historical |
| `diagrams/V2_column_cap_formwork_treatment.jpeg` | 112,698 | `d5748335db4be772d9ade87a39010478e576a5e6689979dcaa3eec031be44f56` | diagram (viewed) |
| `PMI_Speckle_Structural_Test_01_comparison_v1.xlsx` | 12,276 | `7c08166c426a5da574d216b329b25f254eb40c62880b199d3d2e9f2cfbe1971b` | context only; equals the recorded manifest entry |

Source models (`research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/ifc/`): V1 `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109`, V2 `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc`. Both equal the values quoted in the workbook Read_me and in the integrity manifest [V].

`check_integrity.py` (fingerprints only, no record) reports exactly four ADDED paths, the v3 workbook, the v4 workbook, the decision log and the JPEG. The comparison workbook and the 21 original untracked paths are identical. See `docs/proposals/P1_manifest_additive_update_v3_v4.md`.

## 2. Workbook inventory and independent formula recalculation

v4 has 19 sheets; v3 has 11; the decision log has 3. v4 vs v3: nine new sheets (Chloe_Decisions, Concrete_Spec, Formwork_Treatment, Cap_Diagram, Support_vs_Contact, Sequencing_Resources, Rebar_Params, Rebar_BOQ, Rebar_Rollup); `Hours_Cost_Options` (v3 only) was dropped, consistent with D13. A cell-by-cell diff of the shared sheets found changes only in Assumptions_Register (50 cells), Decisions_Needed (8 status cells), Read_me (2 new lines) and Formwork_Options (one new header note J1). Productivity_Hyp, Verification, S3_Template_Mapped, Element_Config, Face_Inputs and Contact_Inputs are byte-for-byte equal in cell content between v3 and v4. [V]

| Workbook | Formula cells | Cached values present | Recalculated independently | Result |
|---|---|---|---|---|
| v4 config | 508 (Rebar_BOQ 360, Rebar_Rollup 46, Formwork_Options 54, Verification 24, S3_Template_Mapped 18, Element_Config 6) | **0** | 508/508 | no evaluation error |
| v3 config | 282 | 0 | 282/282 | no error (the `Hours_Cost_Options` results are not retained or reported, D13) |
| comparison_v1 | 69 | 0 | 69/69 | no error |

**Finding F1: no formula in any of these workbooks has a cached value.** The files were written by a library and never recalculated in a spreadsheet application. A consumer that reads with `data_only=True` gets `None` for all totals, per-element masses and MATCH flags. Hence no mismatch between cached and recalculated values can exist (0 mismatches, 0 comparable cells), and every number quoted by the delivery's Read_me, Assumptions_Register and the decision log (`990.1`, `1007.1`, `84.31`) can only be confirmed by recalculation, which is done here. The evaluator is a small, purpose-written Python interpreter (`outputs/intake_v4/recalc.py`: INT, MIN, PI, ABS, IF, SUM, SUMIFS, COUNTIFS, cross-sheet references). The reinforcement totals were also derived by a second, formula-free Python implementation from the Rebar_Params values; both agree to better than 1e-9 kg.

The Verification sheet's "Independent result" column (D2:D13) holds typed values, not formulas. Its MATCH flags therefore compare typed numbers with typed numbers. I re-derived those values from the IFC (section 3); all 12 agree.

## 3. Identities, concrete quantities and formwork, recomputed from the IFC geometry

Method [V]: world-coordinate triangle meshes via ifcopenshell, a non-uniform grid built from every vertex coordinate, parity ray casting for cell ownership, then volumes and face areas by cell adjacency (external face vs contact with a named neighbour). Ahmed's face and contact registers were **not** used. No overlapping cell exists in either version (Option A, disjoint solids). Scripts and raw results: `outputs/intake_v4/` (`recompute_geometry.py`, `analyse_geometry.py`, `verify.py`, `verify_faces.py`, `verify_ids.py`).

Identities: 9 elements per version, all IFC4, one material `C30/37`; the 9 GlobalIds are identical in V1 and V2 and equal the GlobalIds in Rebar_BOQ (48 rows), Rebar_Rollup (18), Element_Config (18), S3_Template_Mapped (18) and Face_Inputs (168 rows, element names). Zero mismatches. Storey GlobalIds differ by version (V1 Level 00 `0miDfXgZLIxvNDdFmFztXs`, V2 `0kqmGD34LOkAs2I_ttzvm$`); elements in the workbook are keyed by element GlobalId, as T12 requires. Face_Inputs areas aggregated by element, orientation and neighbour equal the recomputed areas exactly (0 mismatches); patch counts 74 and 94, contact patches 16 and 24, as reported.

| Quantity | Reported | Recomputed | Agreement |
|---|---|---|---|
| Net concrete V1 | 12.320 m3 | 12.320 m3 (slab 8.192 + 4 x 0.528 + 4 x 0.504) | yes |
| Net concrete V2 | 13.510 m3 | 13.510 m3 (8.192 + 4 x 0.8345 + 4 x 0.495) | yes |
| V2 column, each of 4 | 0.8345 m3 | 0.8345 m3 (0.5 x 0.5 x 3.3 = 0.825, plus L-cap 0.0095) | yes |
| V1 formwork F-A | 74.16 m2 | 74.16 | yes |
| V1 formwork F-B | 79.28 m2 | 79.28 | yes |
| V1 column-panel addition (beam end patches, staged) | 0.72 m2 | 0.72 (8 x 0.09) | yes |
| V1 combined staged F-B | 80.00 m2 | 79.28 + 0.72 = 80.00 | yes |
| V2 formwork F-A | 79.91 m2 | 79.91 | yes |
| V2 formwork F-B | 84.31 m2 | 84.31 | yes |
| V2 column-panel addition | 0.72 m2 | 0.72 | yes |
| V2 temporary cap stop-ends | 0.72 m2 | 0.72 (8 faces x 0.09: 0.45 x 0.2) | yes |
| V2 combined staged F-B | 85.75 m2 | 84.31 + 0.72 + 0.72 = 85.75 | yes |

Allocation without double counting [V]. Rule F-A: columns = external vertical faces; beams = external vertical sides plus external soffit; slab = external soffit only; tops and column bases never counted. F-B adds the slab external edge. V1 columns 5.10 m2 each (4 faces of 0.4 x 3.3 = 5.28, less two 0.09 beam patches), beams 5.04 each (sides 3.36 + soffit 1.68), slab soffit 33.60 and edge 5.12. V2 columns 6.64, beams 4.95, slab soffit 33.55 and edge 4.40. The slab edge is 0.72 m2 smaller in V2 because exactly that area is the cap-to-slab contact, which is carried as the temporary stop-end and appears in no other category. The beam end patches (0.72 m2) are contacts, not external faces, so they are absent from F-A and F-B and are added once, as column-panel area, in the staged scenario. Standard formwork (F-A/F-B) and the temporary categories (column panel, stop-end) are disjoint by construction. Open pour surfaces at z = 3.3 (beam top 6.72/6.60, column top 0.64/0.81 m2) are construction joints, not formwork; the recomputed contact areas equal the Formwork_Treatment table. Column bases (0.16 and 0.25 m2 each) and cap tops (0.0475 m2) are not formed under either option.

Note: V2 column external face F06/F07 (1.57 m2) includes 0.01 m2 of cap on the 50 mm strip; the delivery states this and the recomputation agrees.

## 4. Reinforcement (SYNTHETIC research quantity fixture; no adequacy claim)

Recalculated totals [V]: **V1 990.0972 kg, V2 1007.1432 kg** (difference 17.0460 kg). Reported "about 990" and "about 1007": agree. Mass check cells G26, G27 recalculate to 0.0. Bar-group rows: 24 per version (48 BOQ rows); individual bars 402 per version.

| Element (each) | Layout (Rebar_Params, hypothetical synthetic) | Bar length V1 / V2 | Bars | Stirrups |
|---|---|---|---|---|
| Beam (4) | bottom 3 x d16, top 2 x d16, straight; anchorage MIN(40 d, column width - cover) into each column (0.37 m V1, 0.47 m V2) | 6.34 / 6.44 m (clear 5.6 / 5.5 plus 2 anchorages) | 5 | d8 at 0.20 m: 28 stirrups of 1.52 m (authored 300 x 500, cover 0.03, 2 hooks of 10 d) |
| Column (4) | 8 x d16 (4 corner, 4 mid-face), base cover to top cover through the slab (level 3.5) | 3.44 m | 8 | d8 at 0.15 m over 3.3 m: 22 stirrups of 1.52 / 1.92 m |
| Slab (1) | bottom d10 at 0.15 m both ways (43 + 43); top d8 at 0.20 m both ways (32 + 32); individual bars, not welded mesh | 6.34 m | 150 | none |

Per-element totals (V1 / V2): beam 66.8268 / 67.6159 kg, column 56.6307 / 60.1030 kg, slab 496.2674 / 496.2674 kg. Steel B500S, 7850 kg/m3, stock length 12 m (no laps, all bars below 12 m). Mass is counted in exactly one element (beam bars anchored into columns are counted in the beam; column bars through the slab are counted in the column); the Rollup masses equal the BOQ sums.

Observations (none is an adequacy claim):
- Authored dimensions are kept apart from computational geometry [V]: beam stirrups follow the authored 300 x 500 section, while the computational beam is 0.3 x 0.3 (Option A allocation). The cap in V2 is "assumed carried by the column bars"; no cap reinforcement is detailed.
- The beam anchorage parameter Rebar_Params!B20 is **blank** by design; the rule text in E20 is implemented inside the BOQ formulas. The anchorage value is therefore not an editable input although the sheet says "Parameters are edited here".
- Slab bars are anchored to cover on all sides, with no anchorage or lap detail. Slab top level for the column bars is 3.5 m, equal to the slab top.
- Mass per computational concrete volume is 80.4 kg/m3 (V1) and 74.5 kg/m3 (V2). These are outputs only and not used as inputs [I]; recorded so nobody mistakes them for a design ratio.
- Steel grade B500S is HYPOTHETICAL; Assumptions_Register A17 still lists B500S vs B400S and mesh as a DECISION.

## 5. Resources, supports, dependencies, holds and lifecycle (declared by the delivery)

Declared in `Sequencing_Resources` and `Support_vs_Contact` (all HYPOTHETICAL unless noted):
- Staged pours, one pour per element (4 columns, 4 beams, 1 slab); monolithic beam + slab is an alternative (AP-DR09), not primary.
- Sequence inside package: columns cage first (REBAR, FORM, CONC), beams and slab formwork first (FORM, REBAR, CONC).
- Support hypotheses (separate from geometric contact): columns support beams at their end faces (8 links per version: B01 on C01, C02; B02 on C02, C03; B03 on C03, C04; B04 on C01, C04); beams support the slab (4 links); columns bear the slab through the column top (4 links, "implicit"); the V2 cap-to-slab faces are not a support; the column base bears on an ASSUMED rigid ground support at z = 0 (not modelled).
- Events: column RELEASE to FORM of each carried beam; all four beam RELEASE to slab FORM; beam props and soffit forms stay until slab release; beam STRIP after slab STRIP; no reshoring, no re-propping.
- Holds (placeholders, not approved, not derived from a strength curve): curing 24 h after each pour; striking 24 h for column sides, 168 h for beam soffit and slab soffit; inspection 0 h (explicit placeholder). AP-DR07 and AP-DR08 remain PENDING.
- Crews: HYP-FORM 2 encofrador + 1 peon especial, HYP-REBAR 2 ferrallista, HYP-CONC 1 oficial 1a + 2 peon especial. Equipment: 1 vibrator, crane 0, pump 0 (explicit none, manual placement). Formwork sets: 2 column sets, **2 beam sets**, 1 slab set; return time 0 h. **Prop pool: MISSING.** Concrete delivery: ready-mix on demand, not a constraint; numeric capacity MISSING.

Release versus strip: the delivery distinguishes a RELEASE event (the supported element may carry load; a time-based hold after the pour) from STRIP (physical removal and return of the form set). Under the declared lifecycle the beam RELEASE enables the slab FORM, but the beam STRIP is deferred until after the slab STRIP, so a beam form set is occupied from its beam FORM until beam STRIP.

### 5.1 Deadlock analysis of two beam form sets (reasoning only, no scheduling run)

Declared lifecycle of beam i (i = 1..4): FORM_i needs one beam set and the RELEASE of its two columns; then REBAR, inspection, POUR_i, RELEASE_i (hold after the pour); STRIP_i occurs after RELEASE_i and after STRIP_slab; the set is held from FORM_i until STRIP_i. Slab: FORM_slab needs RELEASE_1..4 of all four beams; STRIP_slab follows POUR_slab and the slab hold.

With 2 beam sets only two beams can ever be formed. A third beam (say B03) needs a set; the only way a set becomes free is STRIP_1 or STRIP_2, which require STRIP_slab, which requires POUR_slab, which requires FORM_slab, which requires RELEASE_3, which requires POUR_3, which requires FORM_3. This is a closed wait-for cycle: FORM_3 -> (set freed by) STRIP_1 -> STRIP_slab -> FORM_slab -> RELEASE_3 -> POUR_3 -> FORM_3. **The declared configuration deadlocks: no finite schedule exists.** The same cycle holds for any beam set count k < 4 (including 3). It resolves only with k >= 4 beam sets (the slab set of 1 is sufficient), or if the lifecycle changes. A scheduler with finite capacity and FS relations would report INFEASIBLE rather than a long project [I]. The 2/2/1 pool therefore contradicts its own declared lifecycle; Nandini's rationale ("fewer sets than elements so the reuse logic is exercised") holds for columns but not for beams. The column sets (2 for 4 columns) do not deadlock: column STRIP depends only on the column's own pour, cure and release, and nothing declared holds a column set until a later beam or slab event.

The choice among the resolutions belongs to the engineering owner and the lead; this assessment does not choose one: (1) at least 4 beam sets; (2) model beam soffit forms and props as separate resources, return forms at beam release and hold only a prop pool to slab strip (prop pool is MISSING, and "no re-propping" must then be re-read); (3) the monolithic beam + slab alternative (AP-DR09), which removes the beam-release-to-slab-FORM link; (4) allow the slab FORM to start before all beams release. The decision log row B6-08 still lists the older demonstrative pools (2 column, 3 beam, 2 slab sets, 9 beam props, 10 slab props), which differ from v4 and are not superseded in the log; with 3 beam sets the same reasoning also deadlocks if the same lifecycle applied.

Further inconsistencies in the declared logic:
- Predecessor event for column-to-beam: Sequencing_Resources says RELEASE; Assumptions_Register A19 (from B7 v2) says "column strip before beam form". These differ (RELEASE is a hold; STRIP is a work activity).
- "Beam STRIP after slab STRIP" is a STRIP-to-STRIP relation. The T12 contract proposes successor event FORM only (Q4), so this relation cannot be expressed as a support link there.
- The column-to-slab dependency is called "implicit", yet the support hypothesis lists the column top as bearing the slab: it is unclear whether 4 explicit column-to-slab links are intended.

## 6. Missing mandatory inputs

Definitions used: MISSING = blank or stated unknown, never zero. ZERO/NONE = an explicit declared value. UNCONSTRAINED = explicitly declared "not a constraint". The count below covers content that T12 requires from Nandini or the lead and that the delivery leaves absent. It does not count D13-deferred cost items (concrete price, BEDEC/TCQ).

**MISSING (21):**
1. Concrete consistency
2. Maximum aggregate size
3. Exposure class(es)
4. Design-code designation as an engineering statement (HA-30 is only a "candidate", equivalence not assumed)
5. Strength-correspondence basis for C30/37
6. Per-family catalogue codes for COL-, BEAM- and SLAB-CONC (only 05HHP00103, the column code, is named; the registered selection also holds 05HHJ00103 and 05HHL00103)
7. Curing method
8. Curing assumed conditions
9. Real inspection duration (a value above zero; see conflict C3)
10. Inspection hours basis as a declared enum value
11. Inspection condition
12. Crew assignment for the STRIP operation
13. Concurrent throughput
14. **Prop pool** (count and design; kept MISSING)
15. Per-link lag minutes and lag basis
16. Per-link declared_by, declared_on and evidence_ref, per version
17. Per-element specification_id
18. Per-element evidence_ref
19. Staged supply / restart allowance (F01 pattern)
20. `reference_sha256` binding to the reference selection (lead-supplied)
21. Scheduling horizon and tick (lead-supplied; block checked only while D13 holds)

**Further absent content that is not counted:** cement type, admixtures and water-cement ratio (not required by the T12 contract); strength-based release criterion in MPa (the declared criterion is time-based); real equipment and supplier availability; work-zone definition (a single zone is declared hypothetical); a real bar schedule (the synthetic BOQ is a fixture).

**ZERO/NONE explicit (7):** crane 0, pump 0, inspection hold 0 h, reshoring none, re-propping not permitted, formwork return time 0 h, no holiday exceptions.

**UNCONSTRAINED explicit (1):** ready-mix delivery on demand (numeric m3/h still MISSING; the engine representation of "unconstrained" is not defined).

**Unfilled mapping:** the per-element input cells of `S3_Template_Mapped` (M to Z, 14 input columns x 18 rows = 252 cells) and `Element_Config` Q to Y are still empty in v4. The values exist only in global sheets (Sequencing_Resources, Formwork_Options, Rebar_BOQ, Assumptions_Register). They must be transposed per element and per version by a deliberate lead decision, not filled by PMI on its own.

## 7. Mapping to the T12 executable inputs

Source: `docs/proposals/T12_storeys_support_material_method_requirements.md` (sections 3.2 to 3.5) and `research/implementation/speckle_milestone/engineering.py` (read-only). States: PRESENT (value stated, hypothetical labelling aside), HYPOTHETICAL (stated and labelled), MISSING, CONFLICT. Where the sheet supplies a value only as free text, the entry is HYPOTHETICAL.

| Workbook field (sheet) | T12 requirement | State |
|---|---|---|
| Speckle ids, S4 hashes (Read_me) | `project_id`, `source_sha256` per version | PRESENT (hashes verified) |
| Reference selection by name only (Assumptions_Register A23) | `reference_sha256` | MISSING |
| Labels HYPOTHETICAL / SYNTHETIC | `input_state` = `hypothetical_fixture` | CONFLICT (token differs; mapping needed) |
| Level 00 / Level 01 (Element_Config) | `storeys` per source hash | PRESENT (storey GlobalIds come from the IFC) |
| Cast-in-place, both versions (Chloe_Decisions, A05) | `construction_methods` (UI06, AP-CR06) | HYPOTHETICAL (declared by the lead; basis and declarer fields not in T12 form) |
| C30/37 name (Concrete_Spec) | `strength_class` (byte-equal to the IFC material) | PRESENT |
| HA-30 05HHP00103 candidate | `design_code_designation`, `strength_correspondence_basis`, `catalogue` | CONFLICT / MISSING: equivalence expressly not assumed; only the column code named; registered HA-30 rows are all `/P/20/XC2`, whose consistency, aggregate and exposure values the delivery marks MISSING |
| Existing engine fixed to HA-25 (`engineering.py:154`) | no default, no HA-25 fallback in the new path | CONFLICT with the frozen path only; the new entry point is unaffected |
| Curing 24 h placeholder | `curing`: method, hours > 0, criterion, conditions, evidence | HYPOTHETICAL (hours, time criterion); method and conditions MISSING |
| Striking 24 h sides, 168 h soffit | `release_and_striking` (sides vs soffit, UI13) | HYPOTHETICAL; reshoring explicit "none" (HYPOTHETICAL) |
| Inspection 0 h, basis in prose | `inspection_elapsed_hours`, basis, condition | CONFLICT: `number(..., positive=True)` rejects 0; basis not an enum; condition MISSING |
| BCCA coefficients (Productivity_Hyp) | `productivity` (unadjusted or explicit adjustments) | HYPOTHETICAL (unadjusted implied, not declared; labour coefficients of FORM and STRIP rows match the registered reference selection [V]; unit prices not re-checked) |
| Crews, equipment (Sequencing_Resources) | `crews`, `equipment` | HYPOTHETICAL |
| Crew per operation | `crew_by_operation` FORM / REBAR / CONC / STRIP | MISSING for STRIP; FORM, REBAR, CONC implied by crew names |
| Concurrent throughput | `concurrent_throughput` | MISSING |
| Manual placement | `supply.manual_handling_and_staged_supply` | HYPOTHETICAL (manual); staged supply MISSING |
| Calendar (A01 to A04) | `scheduling` calendar block | HYPOTHETICAL (Europe/Madrid, 2027-01-04, Mon to Fri 08:00 to 16:00, no exceptions); horizon, tick MISSING |
| Panel sets 2 / 2 / 1, return time 0 h | resource capacities | HYPOTHETICAL, and CONFLICT with the declared lifecycle (section 5.1); props MISSING |
| Support topology (Support_vs_Contact) | `support_links` (per version, FS, RELEASE to FORM) | HYPOTHETICAL for the pairs; lag, lag basis, declarer, evidence MISSING per link; DR09 cited |
| Column RELEASE vs column STRIP before beam FORM | `predecessor_event` | CONFLICT (RELEASE in Sequencing_Resources, STRIP in A19) |
| Beam STRIP after slab STRIP | successor event | CONFLICT (outside the proposed FORM-only vocabulary, Q4) |
| Column base on assumed ground | `support_boundary` = ground_or_foundation_not_modelled | HYPOTHETICAL (declared; basis and declarer fields not in T12 form) |
| Beams, slab supported | `support_boundary` = `supported_by_links` | PRESENT (as topology) |
| Formwork F-B primary, F-A sensitivity (Formwork_Options) | `formwork_m2`, `formwork_rule` per element | HYPOTHETICAL; per-element values exist for both options; element cells in S3 template not filled |
| Staged additions 0.72 / 1.44 m2 | not representable: engine takes one `formwork_m2` and reuses it for FORM and STRIP | CONFLICT (decision needed: include in element `formwork_m2` or a separate temporary category) |
| Rebar_BOQ, Rebar_Rollup | `reinforcement_kg`, `reinforcement_boq` per element | HYPOTHETICAL (synthetic; formulas uncalculated in the file) |
| Sequence cage first / formwork first | `sequence` per element | HYPOTHETICAL (stated as scenario; per-element template cells empty) |
| (not in workbook) | `specification_id`, per-element `evidence_ref` | MISSING |
| Single-storey check in `engineering.py` (one IfcBuildingStorey) | multi-storey entry point | not applicable to the delivery; both versions have 2 storeys (new entry point of T12 required) |

## 8. Other observations

- The Verification sheet states "face-by-face areas beyond the counts" were not checked; the present recomputation closes that gap at the face-aggregate level [V].
- Official viewer identity verification remains NOT_RUN per the delivery; unchanged.
- Decision log v6 row S4-SEQ labels the delivery for review by Chloe and the engineering owner; the cap treatment is labelled "Proposed by Teammate B; not an approval", consistent with the rules here.
- The v3 workbook carries an hours and cost arithmetic sheet that v4 withdraws under D13. It was not evaluated for reporting and nothing from it is used.

## 9. What could not be verified

- No engineering correctness of any value (formwork scenario, reinforcement layout, holds, crews, sets, support logic). They are hypothetical and unreviewed by an engineering owner; all 88 approvals stay PENDING and AP-TOL is unset.
- The delivery's claim that the IFC was "parsed as text": immaterial here; the geometry was reconstructed independently from the solids, but only for these two files.
- The viewer-level identity and any Speckle-side data (no live access, M3).
- Concrete unit prices and BCCA concrete rows were not read, as D13 applies; unit prices of Productivity_Hyp not re-checked.
- The deadlock finding is derived from the declared lifecycle by reasoning, not by running any scheduler; the formal engine encoding may differ from the narrative in the sheets.
- Whether an unrecalculated workbook is acceptable as a handover is a lead decision (F1).

## 10. Reproduction

All scratch files are in `outputs/intake_v4/` (git-ignored). Run with `.venv` (openpyxl, ifcopenshell present): `recalc.py`, `recompute_geometry.py`, `analyse_geometry.py`, `verify.py`, `verify_faces.py`, `verify_ids.py`, `diff_v3_v4.py`. Nothing under `research/**` was opened for writing.
