# Agent 1 independent verification of the S4 v5 quantities

**Verdict:** The reported concrete, staged formwork and synthetic reinforcement quantities reconcile for both registered S4 sources. This review checked quantities and hypothetical resource semantics. Structural design adequacy and temporary-works approval remain outside its scope. All 88 approvals remain PENDING and AP-TOL is unset. Option A is used for compatibility testing, real-project eligibility is false, and D13 remains active.

## Independent quantities

| Measure | V1 | V2 |
|---|---:|---:|
| IFC net concrete, m³ | 12.320 | 13.510 |
| F-B base, m² | 79.28 | 84.31 |
| Column-panel addition, m² | 0.72 | 0.72 |
| Temporary stop-ends, m² | 0.00 | 0.72 |
| Combined staged formwork, m² | 80.00 | 85.75 |
| F-A base, m² | 74.16 | 79.91 |
| Separately cast interface area, single-sided, m² | 8.08 | 8.85 |
| Synthetic reinforcement, kg | 990.097171591 | 1007.143202002 |
| Coded faces / contact patches | 74 / 16 | 94 / 24 |

Concrete was verified per GlobalId against the authored NetVolume quantity in each pinned IFC, including the source unit, and agrees with the committed Phase 1 qualification. The workbook abbreviates the IFC hashes. The adapter checks those abbreviations against the registry and binds the IFC bytes using the full digest.

Each of the 168 Face_Category rows matched Ahmed’s S4_Face_Register.csv by ID, version, element, normal, neighbour, kind and area. Categories were derived independently from the hypothesis and the source orientation. A face can enter only one category. Each of the 40 contact surfaces matched two reciprocal faces with opposite normals, agreeing with Ahmed’s contact register in plane and area. For each contact at most one reciprocal face is formed. The additions are column-side contact faces. Base F-B faces are external, so the area sets are disjoint. The separately cast interface totals count each interface once, including vertical beam ends and V2 cap edges.

Reinforcement was reconstructed directly from Rebar_Params. The calculation used the authored widths and sections, clear spans and cover, the stated anchorage cap, per-hook allowances, stated spacing and bar counts, and circular bar area × steel density. For each of 48 bar groups across 18 element/version rows, diameter, count, length and mass were compared with a separate evaluation of the workbook BOQ formulas, within 1e-9 in the corresponding units. The resulting per-element masses are 56.630701032 / 60.103040560 kg per column, 66.826752556 / 67.615920630 kg per beam and 496.267357241 kg per slab. Formula caches were unnecessary. Original workbooks and logs were retained byte-for-byte.

## Resources and events

The approved hypothetical formwork counts are 2 column, 4 complete beam and 1 slab set. In the isolated, untimed resource graph, both version variants are feasible with four beam form sets and synthetic prop pools of four beam sets and one slab set. The two-beam-form-set control is infeasible in both variants. Beam forms and props are acquired at their beam FORM and released at their beam STRIP. The explicit slab STRIP → beam STRIP edge keeps both occupied beyond beam RELEASE. Slab forms and props are released at slab STRIP. V2 additionally requires each column STRIP → slab FORM; the V1 fixture has no such edge.

Contract v1 accepts a single opt-in `SYNTHETIC_SET_PER_ELEMENT` prop pool with five unique allocations for the four beams and slab. The untimed graph also supports separate typed pools. Columns explicitly require no props. The primary configurations preserve MISSING physical prop capacity and retain the abstract option separately. V2’s temporary stop-ends are bundled into each column set in v5. The current validator asks for a separate stop-end pool whenever that quantity is positive. A contract change to carry bundled resource components is needed, unless engineering declares a separate pool.

The new RELEASE sheet supplies the precedence endpoints and distinguishes hypothetically elapsed release holds from physical STRIP work. The 24 h curing hold and 24 h column / 168 h beam and slab RELEASE holds remain software-test placeholders. The V2 cap is explicitly an abutment. The additional V2 STRIP → FORM edge is a declared stop-end removal prerequisite independent of bearing. Support claims were taken from the workbook, and geometrical contacts remain evidence only. Lag values and bases remain missing. The candidate intake therefore carries proposed dependency edges outside the executable dependency list.

Joint_Treatment requires preparation on horizontal and vertical independently cast interfaces. The current v1 schema has no joint-preparation operation, method, quantity-treatment or inspection link. The adapter retains the requirement and the unresolved method, continuity and inspection fields in the intake evidence. It assigns no zero effort or cost.

## Readiness reconciliation

| Readiness diagnostic | V4 per version | V5 V1 | V5 V2 |
|---|---:|---:|---:|
| CONCRETE_SPECIFICATION_MISSING | 1 | 1 | 1 |
| ELEMENT_SPECIFICATION_MISSING | 9 | 9 | 9 |
| INSPECTION_BASIS_MISSING | 9 | 9 | 9 |
| HOLD_DURATION_MISSING for physical STRIP | 0 | 9 | 9 |
| FORMWORK_QUANTITY_MISSING | 9 | 0 | 0 |
| PROPS_REQUIREMENT_MISSING | 5 | 0 | 0 |
| SUPPORT_BOUNDARY_MISSING | 5 | 0 | 0 |
| RESOURCE_CAPACITY_MISSING | 3 | 1 | 2 |
| **Total** | **41** | **29** | **30** |

Exact field paths are exported in each version’s `assessment.blockers`. They comprise `concrete_specification`, `elements.<GlobalId>.specification_id` for all nine elements, `holds.<element>-inspection.hours_basis`, `holds.<element>-strip.duration_hours` for B01–B04, C01–C04 and S01, `resources.PROPS`, and V2-only `resources.stop_end_sets`. Crew and vibrator capacity are now explicit.

The 21 original inputs describe engineering requirements, some of which are collapsed into one runtime blocker or sit outside the schema. Items 1–8 (concrete designation, constituent classifications, catalogue and curing basis), 9–11 (substantive inspection duration, basis and condition), 13–14 (throughput basis and physical prop capacity), and 15–21 (lags, per-link and per-element declarations, specification references, supply allowance, pinned references and execution bounds) remain gates. Item 12, STRIP crew, is supplied as HYP-FORM. Item 16 has workbook-level evidence for each transcribed hypothetical link and still needs engineering confirmation of ownership and evidence. Item 18 has quantity cell references and still needs attribution for unresolved engineering declarations. Item 13 has an explicit unconstrained ready-mix hypothesis and no numeric capacity. Items 20–21 belong to the lead. Joint preparation and physical STRIP effort are clarified requirements that remain open.

The Agent 1 quantity check is recorded here. The original workbook check cells were left untouched. [Source registry](../contracts/s4_source_registration.json) · [Phase 1 qualification](2026-11-30_S4_geometry_qualification.md) · [V4 input register](../contracts/engineering_workbook_v4_mapping.md)

## Remaining questions for Nandini

- Confirm the full C30/37 catalogue correspondence, consistency, maximum aggregate size, exposure class, per-family codes, curing method and assumed conditions, and the release criterion. Supply the specification ID and per-element evidence.
- For the named support and procedural links, confirm per-link lag and basis, provenance and V2 stop-end removal applicability. Confirm whether the stop-end stays bundled with the column set in every applicable scenario.
- Confirm the five abstract prop-set assignments and beam soffit/side retention assumption for software testing. Supply a physical temporary-works design and capacity only when that separate engineering input is available.
- Provide inspection conditions and substantive effort with a typed hours basis, physical stripping effort, and interface preparation method, continuity and inspection for horizontal and vertical joints. Confirm the staged-supply/restart rule and whether on-demand delivery remains the sole throughput assumption.
