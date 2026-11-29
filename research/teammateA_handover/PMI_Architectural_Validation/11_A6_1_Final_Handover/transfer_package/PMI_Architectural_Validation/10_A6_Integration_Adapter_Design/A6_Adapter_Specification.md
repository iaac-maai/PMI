# A6: Controlled integration adapter specification

**Adapter:** `a6-adapter/0.1.0` (`adapter/a6_adapter.py`). **Payload contract:** `pmi-a6-candidate-integration-payload/0.1`, defined by A6. It is **not** a scheduler contract.
**Scheduler reference:** iaac-maai/PMI `d05e284b2bcdb61dd0dd455c0925d20fe1288504`, `PENDING_OWNER_CONFIRMATION`.

## 1. Boundary

```
 A3 handover + registers ─┐                          ┌─> A6_Work_Package_Crosswalk.csv
 A4 approval register ────┤                          ├─> A6_Cross_Version_Identity_Register.csv
 A5 matrix + missing ─────┼──> a6_adapter (pure) ────┼─> A6_Candidate_Integration_Payload.json  [NOT AUTHORIZED]
 Scheduler Stage 5.2A ────┘   no scheduler import    ├─> A6_Unsupported_Field_Sidecar.json
 outputs captured in A5       no scheduler call      └─> A6_Engineering_Input_Template.csv
 (inputs/…, read-only)                                     export_for_scheduler()  ──X  always raises
```

- The adapter imports nothing from `pmi_core` or OR-Tools and never runs the scheduler. Tests assert both.
- The scheduler-side identifiers come from the Stage 5.2A construction outputs that A5 produced in isolation (`inputs/scheduler_construction_run1|run2/`, project_id `A5-PROBE`). That stage has no authorisation gate and marks its own output `engineering_review_required`. A6 reuses those files as they are and does not run it again.
- The adapter never produces a normalized optimizer problem: no `scope`, `fixture_exceptions`, `activities[].duration_minutes`, resources, calendars or dependencies. `export_for_scheduler()` always raises `SchedulingNotAuthorized`, even when the payload's flags have been edited.

## 2. Field handling (from the A5 matrix)

The adapter reads `09_A5_…/A5_Scheduler_Contract_Compatibility.csv` at run time. `check_matrix()` fails if the matrix's set of transformable fields differs from the adapter's set of transformers.

### 2.1 Transformed fields (8)

| A3 field | A5 class | Transformation | Self-check in payload |
|---|---|---|---|
| `source_ifc_sha256` | DIRECTLY_COMPATIBLE | Copied from `inputs.<version>` → `pmi-schedule/1 source_ifc_sha256` | equals the scheduler import's `model_version.sha256`; the test also re-hashes the frozen IFC |
| `work_package_id` | DETERMINISTIC | `evidence_ref = "A3:<id>@<fingerprint>"`, plus `activity_metadata[activity_id].package_id` for every existing scheduler activity whose element belongs to the package | no package-level activity is created (AM-01 undecided) |
| `membership_fingerprint` | DETERMINISTIC | Carried in `evidence_ref`; recomputed as `sha256("\n".join(sorted(GlobalIds)))[:16]` | `verified`: recomputed value = A3 value |
| `model_version` | DETERMINISTIC | A3 label → scheduler `model_version_id`, joined on `source_ifc_sha256` | records the scheduler `project_id` because the ID depends on it |
| `ifc_class` | DETERMINISTIC | IfcColumn→COL, IfcBeam→BEAM, IfcSlab→SLAB | `verified`: every member's scheduler family equals the mapped family |
| `storey_global_id` | DETERMINISTIC | Storey GlobalId → scheduler spatial element ID in the same version | `verified`: every member package's `storey_id` equals it |
| `element_global_ids` | DETERMINISTIC | Sorted list; `GlobalId → scheduler element ID` and `→ scheduler package ID` maps | `verified_all_present` |
| `quantity_source` | DETERMINISTIC | "IFC Qto NetVolume" → scheduler quantity record (`ifc_quantity`, `net_volume`, m³) per element | `verified_all_present`. This shows the source matches; it does **not** mean the scheduler accepts the quantity (A5: 1/123). |

### 2.2 Preserved, not transformed (18): `A6_Unsupported_Field_Sidecar.json`

| A5 class | Fields | Handling |
|---|---|---|
| REQUIRES_TEAMMATE_B_ENGINEERING_INPUT (3) | material_names, net_volume_m3, trade | A3 value copied unchanged; template rows request scheduler-acceptable inputs |
| REQUIRES_ENGINEERING_APPROVAL (2) | zone_id, candidate_activity_categories | A3 value copied unchanged; template rows reference EA-01 / TX-01..06 |
| UNSUPPORTED (13) | id_status, storey_name, element_tags, element_type_names, grid_refs, bbox, phase, storey_code, revision_impact_type, engineering_assumptions, engineering_approval_status, validation_warnings, unsupported_or_missing | A3 value copied unchanged, with its A3 location |

The sidecar has one entry per version, package and field (4 × 9 × 18). The payload points to it by path and SHA-256. Nothing is discarded, and no target field is invented.

## 3. Work-package crosswalk (`A6_Work_Package_Crosswalk.csv`)

There is one row per version and element (4 × 123 = 492). The two groupings are kept as separate columns and are never merged.

| Side | Grouping | Columns |
|---|---|---|
| Architectural | many-to-one: n elements → 1 A3 package (proposed, not approved) | `a3_work_package_id`, `a3_membership_fingerprint`, `a3_package_element_count`, `a3_grouping` |
| Scheduler | one-to-one: 1 element → 1 scheduler package → 5 candidate activities | `scheduler_element_id`, `scheduler_package_id`, `scheduler_package_family`, `scheduler_package_element_count` (always 1), `scheduler_activity_ids` (`work_item=id`), `scheduler_activities_schedulable` (always 0), `scheduler_grouping` |
| Provenance | n/a | `version`, `source_ifc_sha256`, `global_id`, `scheduler_model_version_id`, `scheduler_id_scope`, `evidence_ref_annotation` |

The adapter does **not** assume the scheduler supports the many-to-one grouping. A3 package membership is attached only as an annotation on the scheduler's own per-element candidates.

## 4. Cross-version identity (`A6_Cross_Version_Identity_Register.csv`)

- **Permanent key:** the IFC GlobalId (`identity_key`). The A3 package ID is stable for every GlobalId across V1-V4, and this is tested.
- **Version-specific:** `scheduler_element_id` and `scheduler_package_id`, both marked `VERSION_SPECIFIC_NOT_PERMANENT`. They differ in every version and also depend on the scheduler `project_id`.
- **Revision:** `a2_revision_status` (A2/A3) and the derived `revision_class` (REFERENCE, DIRECT, INDIRECT or UNCHANGED).
- **Quantity:** `verified_net_volume_m3` comes from the A3 spatial register (IFC Qto NetVolume, 6 dp). The 3-dp element-map value does not sum to A3 package totals. `quantity_delta_vs_v1_m3` is exact decimal arithmetic. `scheduler_net_volume_m3` and `volume_reconciled_with_scheduler_import` are included as cross-checks.

## 5. Engineering input template (`A6_Engineering_Input_Template.csv`, 2,253 rows)

All `value`, `input_state`, `evidence_ref`, `quantity_provenance` and `provided_by` cells are empty. `approval_status` is `NOT_GRANTED`, or is copied unchanged (A4 `PROPOSED_NOT_APPROVED`, scheduler `PENDING`).

| Section | Rows | Source of the requirement |
|---|---:|---|
| Q_ELEMENT_QUANTITY | 1,472 | Exactly the scheduler's unavailable `quantity_requirements`, deduplicated by element and basis: UI09 rebar (4×123), UI10 formwork area (4×123), SC-11 concrete volume (4×122). The IFC NetVolume is shown as a reference fact that the scheduler does not accept. |
| D_DESIGN_DECISION | 276 | UI06, UI08, UI11, UI12, UI13, UI16, UI17 per A3 package; UI21 for slab packages, UI22 for column packages |
| P_PRODUCTIVITY_DURATION | 216 | 4 versions × 9 packages × TX-01..06 mapped to scheduler work items; contract fields `duration_minutes`, `crew_mode`, `positive_capacity`, `demand_hours` |
| S_SEQUENCE_CHOICE | 192 | One `cage_first` / `overlap` / `formwork_first` choice per column, so no SS edge is left |
| L_DEPENDENCY | 48 | Candidate pairs instantiated from scheduler rules DR09 and DR10 and the EA-03 beam/slab question. Relation and lag are empty; marked `CANDIDATE_FROM_RULE_LIBRARY_NOT_APPROVED`. |
| R_RESOURCE / C_CALENDAR | 5 / 5 | Contract field requirements only; no resource or calendar is proposed |
| A_APPROVAL | 39 | EA-01..05 and TX-01..06 (A4), plus the 28 scheduler approval IDs on the candidate activities |

## 6. Candidate payload (`A6_Candidate_Integration_Payload.json`)

- `authorization.status = NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`.
- `scheduling_execution_authorized`, `real_project_eligible` and `fixture_scope_requested` are all `false`.
- Five listed blockers.
- Scheduler commit marked `PENDING_OWNER_CONFIRMATION`.

For each version: the source hash, scheduler model version, and each A3 package with its 8 transformed fields, its scheduler candidates (element package IDs, `activity_metadata` for all member activities, schedulable count 0), the fields routed to Teammate B, approval or the sidecar, and a sidecar pointer.

The 11 A4 approvals appear with their status unchanged (`PROPOSED_NOT_APPROVED`). The output is canonical JSON (sorted keys, no timestamps), so it is byte-deterministic.

## 7. What a future, authorised integration would still need (not done in A6)

1. Owner decisions on the scheduler gates (real-project scope; a verified route for approvals).
2. Engineering decisions on AM-01 granularity, EA-01..05, TX-01..06 and the dependency definitions.
3. Teammate B's filled template, with evidence.
4. Then, and only then, a separately reviewed converter from this payload plus the filled template into `pmi-optimization-result/2`.

`export_for_scheduler()` is the single place where that converter would go. In A6 it is deliberately closed.
