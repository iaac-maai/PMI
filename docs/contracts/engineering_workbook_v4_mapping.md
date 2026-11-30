# Nandini v4 workbook mapping and mandatory gaps

This mapping uses [the existing v3/v4 intake](../handover/2026-11-30_Nandini_v3_v4_intake.md). V4 is the primary hypothetical candidate and v3 is historical. Blank cells remain missing. Map each declaration only after confirming its evidence and applicability to that element and version. The workbook has no formula caches. For formula-backed quantities, retain the recomputation and source-cell reference before transcribing a value. S3_Template_Mapped M:Z and Element_Config Q:Y are unfilled and supply no declarations.

| Workbook source | Contract destination and mapping rule |
|---|---|
| Read_me and Element_Config | Bind `project_id` and `versions.V1/V2.source_sha256`. Verify storey IDs and containment from each pinned IFC. Join element rows on GlobalId within that version and keep C30/37 verbatim. |
| Chloe_Decisions and Assumptions_Register | Map a confirmed cast-in-place declaration to each applicable element's `construction_method`. Normalize workbook research labels to `hypothetical_fixture` for input state and the applicable declaration label. Preserve source provenance. |
| Concrete_Spec | Map strength to `concrete_specification.strength_designation`. Carry HA-30 as a candidate with no equivalence assumed. Leave catalogue selection unresolved. |
| Formwork_Options, Formwork_Treatment, Cap_Diagram and Face_Inputs | Map F-B as the proposed primary scenario and F-A as sensitivity. Keep standard and cap stop-end areas distinct. The staged column-panel additions require a separate allocation decision because the v1 formwork record has no dedicated column-panel field. |
| Rebar_Params, Rebar_BOQ and Rebar_Rollup | After documented recalculation, map per-version element `reinforcement.total_kg`, marks where applicable, and `boq_ref` as synthetic evidence. |
| Support_vs_Contact and Contact_Inputs | Map explicitly declared support and dependency records to `support_relationships` only after event, lag and attribution decisions. Put geometric observations in `contact_evidence`. |
| Sequencing_Resources and Assumptions_Register | Map the staged mode, package sequences, explicit inspection and release/strip holds, resources and hypothetical calendar where confirmed. Keep zero, missing and unconstrained distinct. |
| Productivity_Hyp and decision log v6 | Retain as evidence. Conditional catalogue, productivity and crew decisions require confirmation before consumption. The older pool values in B6-08 conflict with v4. |

## Mandatory missing-input register

Every row below remains unresolved in the delivered v4. Paths use `V*` for a version and `*` for a record key or index. `Intake gate` denotes a field or requirement pending a contract extension or engineering decision. Synthetic fixture values carry no authority to clear that gate.

| # | Missing input | Destination or intake gate |
|---:|---|---|
| 1 | Concrete consistency | `concrete_specification.consistency` |
| 2 | Maximum aggregate size | `concrete_specification.max_aggregate_mm` |
| 3 | Exposure classes | `concrete_specification.exposure_classes` |
| 4 | Design-code designation | `concrete_specification.design_code_designation` |
| 5 | Strength-correspondence basis | `concrete_specification.strength_correspondence_basis` |
| 6 | Catalogue selection for all concrete families | `concrete_specification.catalogue_selection` |
| 7 | Curing method | `concrete_specification.curing_method` |
| 8 | Assumed curing conditions | Intake gate. Obtain the conditions and their evidence with the release declaration. |
| 9 | Substantive inspection duration | `versions.V*.holds.*.duration_hours`. Intake gate stays open while the only value is the documented zero placeholder. |
| 10 | Inspection hours basis | `versions.V*.holds.*.hours_basis` |
| 11 | Inspection condition | `versions.V*.holds.*.criterion` for the inspection hold. Obtain the condition before supplying it. |
| 12 | STRIP crew assignment | Intake gate. Capacity records alone carry no operation assignment. |
| 13 | Concurrent throughput | Intake gate. On-demand supply is a separate declaration. |
| 14 | Prop pool count and design | `versions.V*.resources` props capacity remains MISSING. Prop design and retention basis remain intake gates. |
| 15 | Per-link lag and lag basis | `versions.V*.support_relationships.*.dependency.lag_minutes` and `lag_basis` |
| 16 | Per-link declarer, date and evidence | `versions.V*.support_relationships.*.provenance` |
| 17 | Per-element specification ID | `versions.V*.elements.*.specification_id` |
| 18 | Per-element evidence reference | Intake gate for the element record plus provenance on each supplied declaration. |
| 19 | Staged supply and restart allowance | Intake gate. Manual placement does not settle this condition. |
| 20 | Reference selection SHA-256 | Lead-supplied intake gate, distinct from the IFC source digest. |
| 21 | Scheduling horizon and tick | Lead-supplied intake gate. Inspection only while D13 is active. |

## Decisions that affect the lifecycle

- The proposed primary hypothetical scenario uses **four complete beam formwork sets**, subject to engineering confirmation. Retain the delivered **two-set** case as a potential infeasibility fixture. With beam sets held until slab STRIP and slab FORM gated on all beam releases, the isolated lifecycle test demonstrates the two-set deadlock and the four-set threshold. The prop pool remains missing in the actual intake.
- Resolve column RELEASE versus column STRIP before beam FORM, explicit column-to-slab support, and slab release versus slab STRIP as the end of beam retention. In the synthetic resource graph slab STRIP can precede beam STRIP. The v1 support-link vocabulary accepts FORM as its successor and cannot express STRIP-to-STRIP there.
- Confirm the F-B and F-A choices and temporary formwork allocation, concrete catalogue and curing criteria, inspection declarations, and per-element provenance. Keep unresolved workbook fields out of populated contract values. No actual nine-element estimation or scheduling follows from this mapping.
