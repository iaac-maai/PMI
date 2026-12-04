# Stage 2: phases, WBS, activities (design note)

Scope: `hypothetical_fixture_only`, `real_project_eligible: false`. All rules in `engine/knowledge_library.py`
(`pmi-rc-rules/0.1`) are hypothetical engineering proposals (AP-DR09 / AP-X-SEQ-01 pending). No duration, date or cost
is produced; activities have `duration: null`, `schedulable: false`, `qualification_status: untimed_preview`.

## Phase rules (data-driven; storey names are labels/evidence only)
- PH-FOUND: only with an IfcFooting, or non-footing elements wholly below the lowest vertical base when `foundation_present`.
- PH-LIFT: vertical elements per geometric lift (single lift: "Vertical structure", no numbering).
- PH-DECK: horizontal elements go to the highest lift that starts below the element top (overlap with the lift top allowed,
  as in S4 where beams overlap the column heads). One phase per lift level, so beams+slab of one level are one phase and a
  single-level model never gets floor-by-floor phases.
- PH-ROOF: a horizontal group above the top lift, only when there are at least two lifts.
- PH-CORE: contact-connected wall group (merged across lifts by plan-footprint overlap) with at least 3 walls in one lift and
  a plan bounding box of at most 35 percent of the model plan bounding box. Core walls leave the lift phases.
- PH-ZONE: a level splits when its contact graph (core excluded) has at least two components of 2+ elements; unconnected
  singletons stay in Z1 and are noted.
- PH-CYCLE: levels with equal class multiset and plan footprint (within tolerance) get a `cycle` annotation
  (`cycle_id`, `repetition`, `of`, `levels`) on their phases. No extra phase is created. No construction-joint phase category is
  generated; joints are activities.
- Storey disagreements (several declared storeys in one lift, one declared storey over several lifts, storey elevation vs lift
  base) are recorded in `evidence` as `STOREY/GEOMETRY DISAGREEMENT`.

## WBS
Project -> Phase -> (Zone or declared-storey node only when it distinguishes something) -> Work package (class + method
`cast_in_place_rc`) -> Element group (same class, dims, base) -> Activity. `build_wbs` returns `{nodes, tree}`;
`attach_activities(wbs, activities)` returns a new wbs with activity leaves under the group of the last `element_ids` entry.
Zone, core and storey groupings are flagged `proposed_requires_engineering_review`.

## Activities
Per element: FORM, REBAR, INSPECT, POUR, CURE, RELEASE, STRIP; TEMP_SUPPORT and TEMP_SUPPORT_REMOVE only for beams/slabs whose
base is above grade (grade = lowest vertical base); EMBED only when the element has `embedded_items` evidence; JOINT_PREP and
JOINT_INSPECT per support candidate whose two elements are in different phases (`element_ids = [supporting, supported]`,
`interface` block, `verified: false`). Quantities: POUR/CURE net volume (geometry mesh volume, else authored) labelled
`geometry_derived_preview`; formed area and reinforcement are NOT computed (quantity null).

## Binding (S4 only)
`provided_inputs.element_quantities[gid]` keys `net_concrete` (POUR, CURE), `formed_area` (FORM, STRIP) and `reinforcement`
(REBAR) turn that activity quantity into `engineering_bound`, keeping the source `classification` (as `quantity_classification`)
and `approval_state`. A required input becomes `provided_hypothetical` only if it is not in `missing_input_codes` and the binding
supplies it: a top-level `provided_inputs` key equal to the code, `formed_area`/`reinforcement_quantity` via the element
quantities, or `crew_composition` via `workforce_declared_for_hypothetical_crew`. Everything else stays `missing`.

## Limitations
Single construction method; no structural-safety inference; support links are geometric candidates only; declared storeys are
never trusted alone; ids are uuid5 over model sha + semantic key.
