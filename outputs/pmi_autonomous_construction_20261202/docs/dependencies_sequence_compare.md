# Stage 3: dependencies, phase graph, sequence, compare

Scope: `hypothetical_fixture_only`, `real_project_eligible: false`. Untimed: no durations, costs or dates. All rules are hypothetical engineering choices pending review (88 approvals stay PENDING).

## Modules
- `engine/dependencies.py`: `infer(und, phases, activities, binding=None)`, `validate_edges`, `find_cycle`, `activity_key`.
- `engine/phase_graph.py`: `derive` (pure; copies phases), `mutual_links` (phase pairs that precede each other at activity level).
- `engine/sequence.py`: `generate` (Kahn layering, deterministic tie-break by element order, element, activity type, id).
- `engine/compare.py`: `compare(gen_a, gen_b)`.

## Rules (each edge: rule_id, rationale, evidence, FS, lag null)
| id | kind | edge |
|---|---|---|
| INTRA | intra_element | TEMP_SUPPORT, FORM, REBAR, INSPECT, POUR, CURE, RELEASE, STRIP; consecutive existing activities only |
| SUP | support | supporting RELEASE -> supported FORM, support candidates only |
| RET | retention | supported STRIP -> supporting STRIP when supporting is IfcBeam/IfcColumn and supported is IfcSlab/IfcBeam (carrier stays until what it carries is stripped) |
| JNT | joint | supporting RELEASE (else STRIP) -> JOINT_PREP -> JOINT_INSPECT -> supported POUR; only where joint activities exist |
| TMP | temporary_works | RELEASE -> TEMP_SUPPORT_REMOVE of the same element |

Status is `rule_derived_candidate`, or `engineering_confirmed` only for an exact `"gid:EVENT"` pair in `binding["confirmed_dependencies"]`. A confirmed pair matching no derived edge is reported in `unresolved` (`confirmed_dependency_not_derived`), not added.

## Not edges
- Contacts that are not support candidates, and column/wall stack continuity: `unresolved` with reason.
- Shared formwork or crew (same type, same work package, more than one activity): `potential_resource_dependencies`, status `unresolved`.

## Integrity
`checks`: acyclic, no_duplicates, no_missing_endpoints, no_contradictions, deterministic_hash (sha256 of canonical sorted edges), counts by kind/status. A cycle raises `ValueError` naming the activity keys. One edge per ordered activity pair; a second rule deriving the same pair is added to `evidence`. Output is independent of input order.

## Sequence
Layer = longest dependency depth. `parallel_groups` are logically independent only; they are not resource-feasible and not calendar time. `element_timeline.released_layer` falls back to the last layer if there is no RELEASE.

## Compare
Phases and work packages are matched by category (or name) plus overlap of GlobalId sets, never by generated id. Activities are keyed by `gid:TYPE` (multi-element joints: `gid1+gid2:TYPE`); dependencies by predecessor key, successor key, kind. `summary.phase_structure_changed` is true when phases are added/removed, membership changes, or elements move. When quantities change without that, the explanation says geometry changed but the phase structure did not.

## Limitations
- Activity-level only; quantities are compared as carried on activities (geometry-derived previews).
- Columns on a slab (stack continuity) get no ordering edge: Stage 1 emits no such support candidate, so it is left unresolved.
- RET can make two phases precede each other at activity level; `mutual_links` exposes it. The phase graph is then not a DAG, while the activity graph stays acyclic.
- Rules are unvalidated; no structural-safety inference.
