# A5: Activity mapping requirements (A3 work packages to the Stage 5.4B scheduler)

**Scheduler:** iaac-maai/PMI at `d05e284b2bcdb61dd0dd455c0925d20fe1288504` (origin/main; contains `research/implementation/stage5_4b/` and `pmi_core/optimization/`). All `path:line` references point into that commit.
**Handover:** `07_A3_Work_Package_Mapping/A3_Scheduling_Handover.json` (9 packages × 4 model versions).

This document lists what a mapping needs. It contains no durations, costs, crew sizes or schedule dates, and it grants no approvals.

---

## 1. The scheduler's activity model

The scheduler has three activity layers. A3 packages meet each one differently.

| Layer | Contract | Unit of work | What it accepts |
|---|---|---|---|
| Construction candidates | Stage 5.2A, `pmi_core/construction/engine.py` | **One package per IFC element** (`engine.py:146-154`), five operations per package: rebar, form, place, cure, strip (`engine.py:14-20`) | Any valid strict IFC. Every activity is `schedulable: false` until approvals and inputs exist (`engine.py:194-211`). |
| Estimation and CPM | Stage 5.3A / 5.4A, `pmi_core/estimation/engine.py`, `pmi_core/scheduling/fixture.py` | Per-element activities with durations | **Only the controlled R0 fixture IFC** (SHA `8932ed0e…`): `estimation/engine.py:190-194`, `scheduling/fixture.py:74`. |
| CP-SAT optimizer | `pmi-optimization-result/2`, `pmi_core/optimization/preparation.py` | Arbitrary activities with unique string IDs | Only `scope == "hypothetical_fixture_only"` (`preparation.py:33`, `engine.py:28`), with a fixed field allow-list (`preparation.py:60-65`) and FS-only dependencies (`preparation.py:80`). |
| Unified result | `pmi-schedule/1`, `pmi_core/schedule_result.py` | Joins CPM and optimizer activities | Pure function. It takes `baseline.packages`, `source_sha256`, `model_version_id` and `activity_metadata`. `ifc_global_id` holds one value per activity (`schedule_result.py:27`). |

### Observed on the A3 IFCs

The scheduler's own builder was run read-only on all four A3 IFCs (`evidence/A5_construction_probe_summary.json`). The results are the same in every version:

- import is valid, `policy: strict`, and the source SHA-256 equals A3 `inputs.<version>`;
- **123 single-element packages** (48 COL, 72 BEAM, 3 SLAB), not 9;
- 615 activities, of which **0 are schedulable**;
- 663 dependencies. All of them are **within a package** (rules DR05-DR08), and 48 per version are SS options;
- all 123 A3 GlobalIds are present;
- **0 of 123** element or package IDs stay the same from V1 to V2, V3 or V4, because IDs are scoped to the model version (`adapters/ifc.py:105`).

## 2. Can the nine packages be represented without changing the scheduler?

| Question | Answer | Evidence |
|---|---|---|
| As activity IDs in the optimizer's normalized problem? | **Yes, in structure only.** The validator accepts nine A3 package IDs as activity IDs and stops at the first missing value, `duration_minutes`. | Probe P12 |
| With A3 fields attached (`work_package_id`, `ifc_global_ids`, `membership_fingerprint`, `source_ifc_sha256`)? | **No.** Each is rejected with `UNSUPPORTED_CONSTRAINT`. | P02-P05 |
| With A3 identity in a field the scheduler already supports? | **Yes.** `evidence_ref = "A3:<id>@<fingerprint>"` comes back unchanged and the R0 optimum stays at 14,850 min. `reference_id` also works, except on fixtures with registered fixture exceptions, where it is the alias key. | P11, P11b, P11a |
| As Stage 5.2A construction packages? | **No.** The construction layer only groups single elements. A3's multi-element grouping has to live in an adapter outside the scheduler. | Construction probe |
| Through the end-to-end application on A3 IFCs? | **No.** Estimation refuses non-fixture IFCs. | `evidence/estimation_gate_V1.log` |
| As a real-project schedule? | **No.** Scope is hard-gated, and `real_project_eligible` is always false. | P01; `schedule_result.py:75`; `integration_contract.json:54-55` |

**Conclusion:** the nine packages can be *described* in the scheduler's input format without changing it. They cannot be *scheduled* until the real-project gates are lifted, and lifting them is a scheduler change owned by the Stage 5.4B maintainer.

## 3. Activity decomposition rules

A3 supplies `candidate_activity_categories: []`. A4 proposes TX-01..TX-06 (not approved). The table maps each proposal to what the scheduler already has.

| A4 proposal | Scheduler work item / kind | Exists in scheduler? | Required decision |
|---|---|---|---|
| TX-02 reinforcement | `<FAM>-REBAR`, productive, kg (`engine.py:15`) | Yes | TX-02; UI09 quantity |
| TX-01 formwork | `<FAM>-FORM`, productive, m² (`engine.py:16`) | Yes | TX-01; UI10, UI11; UI21 for slabs |
| TX-03 inspection | optimizer kind `inspection` (`preparation.py:179`) | Optimizer only. **No construction operation.** | TX-03; UI17; inspector resource and pass events |
| TX-04 concreting | `<FAM>-CONC`, productive, m³ (`engine.py:17`) | Yes | TX-04; UI08; UI22 (columns); accepted volume |
| TX-05 curing | `CURE`, `elapsed_hold`, no resources (`engine.py:18`, `preparation.py:183`) | Yes | TX-05; UI12 |
| TX-06 stripping | `FRM-STRIP`, productive, m² (`engine.py:19`) | Yes | TX-06; UI13 |

Requirements:

- **AM-01, granularity.** Choose between:
  - **(a)** keep the scheduler's native per-element activities (123 elements → 615 activities per version) and roll them up to A3 packages by GlobalId for reporting;
  - **(b)** build package-level activities (9 packages × approved categories) in an adapter.

  Option (a) keeps one GlobalId per activity in `pmi-schedule/1`. Option (b) leaves `ifc_global_id` empty on activities, and the GlobalId list survives only in `work_packages[]`. This is an engineering decision.
- **AM-02, deterministic activity IDs.** For option (b), the activity ID must be a deterministic function of (A3 `work_package_id`, approved category). The A3 package ID and fingerprint go in `evidence_ref`.
- **AM-03, family operation sets.** COL, BEAM and SLAB each get rebar, form, place, cure and strip. A slab confirmed as on-grade drops form and strip (`engine.py:148`, UI21).
- **AM-04, activity kinds.** Only `productive`, `inspection`, `elapsed_hold` and `milestone` are allowed. `elapsed_hold` and `milestone` take no resources or windows, and a milestone has zero duration (`preparation.py:178-195`).
- **AM-05, input state.** Every activity needs an `input_state`. `engineer_approved` is rejected (P06). `user_provided_project` needs an `evidence_ref` (P07).

## 4. Dependency definitions

The optimizer accepts only `relation = "FS"`, `lag_basis = "elapsed"`, `lag_minutes ≥ 0`, both endpoints known, and an optional `rule_id` (`preparation.py:75-82`). SS is rejected (P08).

| Rule | Scope | Emitted by the scheduler for A3 IFCs | Needed |
|---|---|---|---|
| DR05 rebar→form (column) | in-package, FS or SS option | Yes, 48 FS + 48 SS options | Sequence choice per element (`cage_first` / `overlap` / `formwork_first`, `engine.py:118-120`) so that no SS edge remains |
| DR06 form+rebar→conc | in-package | Yes | Approval |
| DR07 conc→cure | in-package | Yes | Approval; UI12 |
| DR08 cure→strip | in-package | Yes | Approval; UI13 |
| DR09 column conc (+cure criterion)→beam/slab form above | **between packages** | **No** | Instantiate between A3 COL(Sk) and BEAM/SLAB(Sk+1); approval |
| DR10 storey n→storey n+1 | **between packages** | **No** | Instantiate from `storey_code` order; approval |
| DR11 zone k→zone k+1 | **between packages** | **No** | Depends on EA-01 / UI16; one zone per storey means no edges |
| Beam↔slab (monolithic pour) | between packages | Not defined | EA-03 decision (separate vs merged packages) |

The scheduler creates **no edges between packages** (0 in every version). Every A3 package-to-package edge therefore has to be defined, approved and supplied as explicit FS edges with non-negative lags.

## 5. Resource inputs

These are the R2 resource contract fields the optimizer checks (`preparation.py:109-142`; `resource_contract_fields.csv`). A3 supplies none of them.

| Contract element | Required fields | Notes |
|---|---|---|
| `resources{id}` | `resource_id` (matches `[A-Z0-9_][A-Z0-9_.-]*` and equals its key), `display_name`, `kind`, `unit`, integer `capacity`, `calendar`, `input_state`, `evidence_ref` | `kind` ∈ renewable, labour_trade, equipment, inspector, reusable_asset, supply_source |
| Labour (UI14) | one resource per trade, with capacity and calendar | A3 `trade = "structure"` is too coarse |
| Crew mode | `crew_mode`, `positive_capacity`, `demand_hours`, `crew_mode_input_state` | Must match the activity's resource demand exactly (`preparation.py:203-216`) |
| Reusable assets (formwork, props) | `kind = reusable_asset`, `calendar = "continuous"`, `unit` ∈ set, piece, panel; `reservations[]` with `release_condition` | `preparation.py:134-137` |
| Concrete supply | `kind = supply_source`, `unit = m3/h`, `max_volume_per_day_m3`; `planned_placed_volume_m3` needs exactly one supply source | `preparation.py:87-95` |
| Equipment declared as none | `explicit_none: true`, capacity 0 | An activity cannot demand it |
| Dated capacity | `capacity_by_date`, from local midnight to midnight | `integration_contract.json` `dated_capacity` |

## 6. Calendar mappings

- **CM-01** `project_calendar`: `timezone`, `working_windows[{weekday, start, end}]`, `date_exceptions[]` (ISO dates, no duplicates), optional `date_overrides`, `input_state`, `evidence_ref` (`preparation.py:15-28`, `input_states.py:21-24`).
- **CM-02** The problem's `timezone` must equal the project calendar's timezone (`preparation.py:97`). `tick_minutes` must divide 60 (`preparation.py:49`).
- **CM-03** Each working resource needs `calendar = "project"` or its own calendar. Reusable assets use `"continuous"` (`preparation.py:128-142`).
- **CM-04** Calendar exceptions apply only when registered and authorised. Unregistered exceptions fall back to the default calendar and are reported (`preparation.py:150-157`; `controlled_metadata.py:46-63`).
- **CM-05** A3 contains no calendar data. Everything above is a planner input (UI15).

## 7. Carrying provenance

| A3 element | How to carry it without changing the scheduler | Verified |
|---|---|---|
| `work_package_id` | `evidence_ref` on each activity, plus `schedule_result(activity_metadata={id: {"package_id": …}})` → `activities[].work_package_id` | P11: joined for 9/9 tagged activities |
| `membership_fingerprint` | inside `evidence_ref` (`A3:<id>@<fingerprint>`) and the verbatim package record | P11: round-trip true |
| `source_ifc_sha256` | `schedule_result(baseline={"source_sha256": …})` → `source_ifc_sha256` | P11; construction import hash equals the A3 hash for V1-V4 |
| `model_version` | join through `source_ifc_sha256` to the scheduler's `model_version_id` | Construction probe: 4 distinct IDs |
| `element_global_ids` | per element: scheduler `element.global_id` (option a); per package: `baseline.packages[]`, passed through unchanged (option b) | P11: package passed through unchanged; `ifc_global_id` holds a single value |
| Revision identity across V1-V4 | **Outside the scheduler.** Its IDs change with every IFC. Join by GlobalId and the A3 fingerprint. | 0/123 IDs stable |

The scheduler **stores** these values but does not **check** them. Checking stays the adapter's job, and is the G5/G6 work.

## 8. Approvals required (none granted here)

- A4: EA-01..EA-05 (grouping) and TX-01..TX-06 (taxonomy).
- The scheduler's register: 88 approvals (75 Stage 5.2 + 13 addendum), all PENDING. The controlled registry rejects any APPROVED row (P10) and any unregistered ID such as `EA-01` (P13).
- A route for approved inputs to enter the optimizer. `engineer_approved` is currently rejected by design (P06), so this would be a scheduler change owned by the Stage 5.4B maintainer.
