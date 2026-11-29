# Engineering decision and input request: nine-element model (V1 / V2)

**To:** Nandini (Teammate B, structural engineering)
**From:** PMI lead developer, on behalf of the PMI team
**Date:** 2026-11-29
**Model:** Ahmed's nine-element frame (C01–C04, B01–B04, S01). Speckle project `ee5d87be2f`, model `a23d927f70`, versions V1 `dc8f18a010` and V2 `42e005c4d4`. PMI works on the S4 computational IFC4 files.

Dear Nandini,

thank you for the measurement work already closed. This note lists the engineering decisions and values PMI still needs from you for the nine-element model. **It is an addition to Ahmed's request, not a replacement.** Please keep using his template for the per-element values; this note asks only for what PMI needs on top of it.

---

## 1. Status: please read first

- **Everything is hypothetical.** Every value you give will be stored as a declared hypothetical input (`input_state = hypothetical_fixture`), credited to you, and never presented as approved practice or as derived from the model.
- **All 88 engineering approvals stay PENDING** (75 register rows plus 13 AP-X rows). Nothing you send changes their status. AP-TOL (the geometric tolerance approval) is still unset.
- Every PMI output keeps `scope: hypothetical_fixture_only` and `real_project_eligible: false`.
- **Option A** (the disjoint "SLAB > COLUMN > BEAM" split of the concrete into computational solids) was authorized by Chloe **for compatibility testing only**. It is not engineering-approved, and you are free to comment on it.
- **Nine-element scheduling is not authorized** (lead decision D13). When your answers arrive, PMI will first check them for completeness and consistency (the "T13 intake", §5). Estimation, CPM and CP-SAT runs on V1/V2 happen only after the lead lifts D13.
- PMI will not fill in, guess or substitute any value you leave blank. A blank stays a blank.

## 2. Related documents (please don't duplicate work)

| Document | Use |
|---|---|
| Ahmed's request, `research/teammateA_handover/latest_speckle_transfer/14_S3_Integration_Handover/S3_Nandini_Engineering_Input_Request.md` and `.csv` (18 rows = 9 elements × V1/V2) | **The main form for the per-element values.** Fill it in as it stands. Items N11 to N14 below point to its columns. |
| Ahmed's geometry handover, `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC/nandini/S4_Nandini_Geometry_Handover.md`, with `S4_Element_Geometry_Summary.csv`, `S4_Face_Register.csv`, `S4_Contact_Surface_Register.csv` and the diagrams | Geometry of the computational solids: volumes, faces and contacts per version. |
| PMI requirements, `docs/proposals/T12_storeys_support_material_method_requirements.md` (§3.2 to §3.5, §4) | Full technical contract behind this note, for reference only. |

**Two points in Ahmed's template have since been overtaken by lead decisions:**
- **Concrete:** the template says the engine accepts only `HA-25/P/20/XC2`. PMI is now adding C30/37 as a separate concrete specification (D4), so **you do not need to choose HA-25**. Please answer items N02 to N04 instead.
- **Support links:** the template gives "column RELEASE → beam FORM, beam RELEASE → slab FORM" as examples. **PMI does not assume these links.** Every link must be your declaration (items N16 to N18).

## 3. The contact lists are geometric evidence only, not structural support

PMI will send you, for **V1 and V2 separately**:
- a contact list, taken from Ahmed's `S4_Contact_Surface_Register.csv`: 16 element-to-element contacts in V1 and 24 in V2, with plane and area;
- a "candidate pairs for your review" table built from those contacts.

**These tables are geometric evidence only. They are never structural support:**
- a touching face says nothing about load path, bearing, direction or temporary works;
- every candidate-pairs row will be marked `NOT_A_SUPPORT_LINK`;
- PMI will never create, complete or validate a support link from contact (rules DR15 and CR14; decision D2).

One example from the model: in V2, each column cap touches the slab **edge** sideways on two vertical faces. That is a contact, but presumably not a bearing support. Please judge this yourself.

You may cite a contact row in a link you declare (`contact_evidence_ref`, optional). It is never required and never sufficient on its own.

## 4. Decisions and inputs requested

**How to read the table:**
- **Field / unit** is the exact name PMI will read.
- **V1 / V2** says whether a separate answer is needed per version. The element GlobalIds are the same in both versions; the V2 columns are 500×500 instead of 400×400 and have a cap at the slab edge.
- **Unblocks** names the step that cannot proceed without the answer. Every item also feeds the T13 intake check.
- Fields marked "(Ahmed CSV)" already exist in Ahmed's template; please answer them there.

### 4.1 Construction method and concrete specification

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N01 | **Construction method** (UI06) per element or element group. The IFC material says only "C30/37", which gives the strength and not the method. PMI therefore cannot treat the elements as cast-in-place on its own. Only `cast_in_place` can be packaged today; `precast` and `composite` have no catalogue route and would be reported as not supported. | `construction_methods[]`: `global_ids` (list), `construction_method` (`cast_in_place` / `precast` / `composite`), `basis` (text) | One statement may cover both versions if you say so explicitly | Classification. Without it, no work package is created (the material stays "method unstated", CR06) | |
| N02 | **Design-code designation of the C30/37 concrete.** PMI does **not** assume that C30/37 corresponds to HA-30/P/20/XC2. "C30/37" alone does not fix the consistency, the maximum aggregate size or the exposure class. | `concrete_specifications[]`: `specification_id`, `strength_class` (must read exactly `C30/37`), `design_code_designation` (text), `consistency`, `max_aggregate_mm` (mm), `exposure_classes` (list) | Both, unless you state a different specification for V2 | Estimation. There is no default and no fallback to HA-25 | |
| N03 | **Basis for the correspondence** between your designation and C30/37, with its reference | `strength_correspondence_basis` (text and reference) | As N02 | Estimation (D4) | |
| N04 | **BCCA catalogue codes for the concrete, per element type.** For your information only (not a recommendation): the registered selection holds HA-25/P/20/XC2 rows (05HHP00003, 05HHJ00003, 05HHL00003) and HA-30/P/20/XC2 alternatives (05HHP00103 column, 05HHJ00103 beam, 05HHL00103 slab). A code whose catalogue text does not contain your designation is refused, and so is any stand-in code. A designation with no registered row would need a new reviewed reference selection. | `catalogue.COL-CONC`, `catalogue.BEAM-CONC`, `catalogue.SLAB-CONC` (BCCA code) | As N02 | Estimation | |
| N05 | **BCCA codes for reinforcement, formwork and striking**, one per work item, or confirmation of the existing selection rows | `catalogue.REBAR`, `catalogue.FORM`, `catalogue.FRM-STRIP` (BCCA code) | Both | Estimation | |
| N15 | **Which concrete specification each element uses** | `specification_id` per `ifc_global_id` | Per version | Estimation | |

All costs PMI computes will carry the label "BCCA catalogue estimate for Andalucía, Dec-2023". They are catalogue reference values, not project prices.

### 4.2 Curing, release and striking, inspection

**Curing and striking:** give each value **once**, either per element type in the specification or per element in Ahmed's CSV. If the same value is given in both places, it is reported as a CONFLICT.

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N06 | **Curing** (UI12): method, duration, criterion (time, or a strength with its value and unit, e.g. % of fck) and the assumed conditions (temperature or season) | `curing_method`, `curing_elapsed_hours` (h, > 0), `curing_criterion`, `conditions_assumed`, `evidence_ref`; or, per element (Ahmed CSV), `curing_elapsed_hours`, `curing_condition` | Both; state it if V2 differs | Activity durations (used after D13) | |
| N07 | **Release and striking** (UI13), **separately for sides and for soffit/props**: time from the pour, release criterion, and whether reshoring is used. A projected strength release never clears a field hold. | `release_and_striking.sides` and `release_and_striking.soffit_props`, each with `striking_elapsed_hours_from_pour` (h, > 0), `release_criterion`, `reshoring` (true/false plus text), `evidence_ref`; or, per element (Ahmed CSV), `striking_elapsed_hours_from_pour`, `striking_condition` | Both | Activity durations; the start of supported elements (after D13) | |
| N08 | **Inspection** (UI17), and above all **its basis (finding M6)**. Today the engine uses the inspection hours as inspector *working time*. If you mean an *elapsed hold*, the meaning changes, so please state which one you mean. | `inspection_elapsed_hours` (h), `inspection_hours_basis` (`inspector_working_time` / `elapsed_hold`), `inspection_condition` (Ahmed CSV) | Per version | Activity durations and inspector resource use (after D13) | |

### 4.3 Productivity, crews, equipment

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N09 | **Productivity:** either confirm that the BCCA labour and equipment coefficients are used unadjusted, or list each adjustment with its basis. Each adjustment is applied exactly once. | `productivity.catalogue_coefficients_only` (true/false), or `productivity.adjustments[]`: `work_item`, `factor` (dimensionless), `basis`, `evidence_ref` | Both | Durations and cost | |
| N10 | **Crews, equipment and capacities** (UI14). The working calendar (UI15) is Chloe's decision, but proposals are welcome. | `crews` (trade → whole number), `crew_by_operation` (FORM / REBAR / CONC / STRIP → crew), `equipment` (item → whole number), `concurrent_throughput` (whole number) | Both | Resource-constrained scheduling (after D13) | |

### 4.4 Per-element values (Ahmed's CSV, 18 rows)

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N11 | **Formwork area and rule** (UI10, UI11). In `formwork_rule`, please also say which geometry you measured: the S4 computational solids (Option A) or the authored sections. Ahmed's face register is evidence for this, not a take-off. | `formwork_m2` (m²), `formwork_rule` (text) (Ahmed CSV) | **Yes, separately** | Estimation: FORM and STRIP quantities | |
| N12 | **Reinforcement mass and basis** (UI09). PMI will not convert from kg/m³ or derive it from the geometry. | `reinforcement_kg` (kg), `reinforcement_boq` (text) (Ahmed CSV) | **Yes, separately** | Estimation: REBAR | |
| N13 | **Sequence within each element**, stated by you and not copied from the engine. `overlap` cannot be represented, because the scheduler handles finish-to-start links only. | `sequence` (`cage_first` / `formwork_first`) (Ahmed CSV) | Per version | Package logic | |
| N14 | **Manual handling and staged supply**; also any restart or batching allowance for split pours | `manual_handling_and_staged_supply` (true/false) (Ahmed CSV); `supply` allowance (m³, if any) | Per version | Concrete supply quantities | |

### 4.5 Support relationships and dependency events

**Q8:** support links are declared **separately for V1 and V2**, even where they are the same. Each link is tied to one version's IFC file:
- V1: `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109`
- V2: `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc`

PMI will **not** order elements by storey or elevation. Level 01 is at 3.5 m, but its beams sit at 3.0–3.3 m.

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N16 | **Support links**: which element supports which, from which event to which event, and with what lag | `support_links[]`: `link_id`, `version` (V1 / V2), `supporting_global_id`, `supported_global_id`, `predecessor_event`, `successor_event`, `relation` (`FS` only), `lag_minutes` (min, ≥ 0, write 0 explicitly), `lag_basis` (`elapsed` / `working`), `rule_id` (`DR09` column to the level above / `DR10` storey to storey), `support_basis` (your engineering statement), optional `contact_evidence_ref` | **Yes, separately** | Ordering between elements. Without links, the packages are unordered | |
| N17 | **Support completeness (S-Q3)**: every element must be either supported through at least one link or declared as bearing on ground or a foundation that is not modelled. The column bases are external faces with no foundation modelled; whether they are declared as ground bearing is your call, not PMI's. | `support_boundary` per element (`supported_by_links` / `ground_or_foundation_not_modelled`), `support_boundary_basis` | **Yes, separately** | Completeness check: an omitted link becomes a refusal, not a silently unconstrained element | |
| N18 | **Allowed dependency events (S-Q4), for your decision.** *PMI's proposal only:* the predecessor event is RELEASE, STRIP or POUR, and the successor event is FORM. Please accept, restrict or replace these. If you need a relation PMI cannot represent (for example a monolithic pour or a start-to-start link), say so: PMI will record it as a limitation and will not approximate it. | `allowed_link_events.predecessor` (list), `allowed_link_events.successor` (list), `remarks` | Both, unless you state otherwise | The event vocabulary of the link contract | |

### 4.6 Approval coverage

| ID | What is needed | Field / unit | V1 / V2 | Unblocks | Answer |
|---|---|---|---|---|---|
| N19 | **HA-25 / HA-30 approval coverage and C30/37 applicability (S-Q5).** The pending approvals AP-W-COL-CONC, AP-W-BEAM-CONC and AP-W-SLAB-CONC describe "concrete HA-25". In your view, can they cover the designation you give in N02, and is a C30/37 specification applicable to these elements? Or is a separate approval item needed? **This question also goes to the approval owner, whom Chloe will identify (see below).** PMI will not add or change approval rows. | `approval_coverage_opinion` (text) | Both | Governance record for the concrete specification | |

**Who the approval owner is:** project records do not name the owner of the engineering approvals register, so this note names no one. Chloe will identify the approval owner and forward N19 to them.

### 4.7 Proposed schema extensions (not yet part of the PMI contract)

Three fields in this note are **not** in PMI's reviewed T12 design contract (`docs/proposals/T12_storeys_support_material_method_requirements.md`). They were added only so that your answers have a place to go. They are **proposed extensions**, pending the project lead's acceptance and an independent review. Until then, PMI will not treat them as accepted requirements and will not build validation logic that depends on them.

| Field | Why it is proposed | How it relates to the T12 contract | Status |
|---|---|---|---|
| `version` (V1 / V2) on each support link | Lets you label a link by version instead of writing a file hash | T12 ties each link to a version through `source_sha256`. PMI would map `version` to the hash listed in §4.5 and record both; a mismatch would be refused. | PROPOSED |
| `allowed_link_events` (predecessor and successor lists) | Records your S-Q4 decision on which events a support link may connect | T12 fixes the event vocabulary in the link contract. This field would make that vocabulary an engineering input instead of a PMI assumption. | PROPOSED |
| `approval_coverage_opinion` (text) | Records your S-Q5 view on HA-25/HA-30 coverage and C30/37 applicability | T12 has no field for it. It would be stored as a governance note only. It is never an approval and never changes any approval row, all of which stay PENDING. | PROPOSED |

**Provenance on every record:** `declared_by`, `declared_on` (YYYY-MM-DD), `evidence_ref` and `input_state` = `hypothetical_fixture`. PMI attaches the relevant PENDING approval references itself and checks them. You do not need to supply them, and they stay PENDING.

## 5. How to answer

**Format:**
1. **Ahmed's CSV**, filled in as it stands (18 rows, keyed by `ifc_global_id` and `version_label`), for N08 and N11 to N14 and for the per-element curing or striking if you choose that route.
2. **A PMI supplement** for N01 to N07, N09, N10 and N15 to N19. It can be either:
   - one JSON file with the top-level keys `construction_methods`, `concrete_specifications`, `catalogue`, `productivity`, `crews`, `crew_by_operation`, `equipment`, `concurrent_throughput`, `support_links`, `support_boundaries`, `allowed_link_events` and `approval_coverage_opinion`; or
   - small CSV files with the same field names as column headers (for example `support_links.csv` with one row per link and a `version` column).

   The "Answer" column of this note is also fine for the short decisions (N18, N19).
3. Return the files to Chloe or the PMI lead developer. PMI will not edit them and will not place them in teammate folders on your behalf.

**Conventions:**
- Hours and minutes are plain decimal numbers with no unit in the cell.
- Booleans are `true` / `false`.
- Dates are written YYYY-MM-DD.
- Identifiers are the IFC GlobalIds from the CSVs.
- If a field does not apply, leave it blank and give the reason in `evidence_ref`. Never write 0 for "unknown".

**What happens next.** PMI runs the T13 intake and sends you back a report with one verdict per field:

| Verdict | Meaning |
|---|---|
| `PRESENT_VALID` | Present, with the right type, unit and range |
| `MISSING` | Blank or absent. A blank is never read as 0 |
| `INVALID_TYPE` | For example text or true/false where a number is expected |
| `INVALID_VALUE` | For example negative hours, an unknown enum value, or a catalogue code that does not match the designation |
| `CONFLICT` | Given twice and differently, for example curing at both the element and the specification level |
| `UNKNOWN_IDENTIFIER` | A GlobalId, version or code that does not exist |
| `NOT_HYPOTHETICAL` | `input_state` is not `hypothetical_fixture`, or a value is labelled as approved |

PMI reports gaps and never fills them. After a clean intake, the lead decides separately whether to lift D13.

Thank you. Partial answers are welcome: each item is checked on its own, and we would rather have a few firm answers than many provisional ones.
