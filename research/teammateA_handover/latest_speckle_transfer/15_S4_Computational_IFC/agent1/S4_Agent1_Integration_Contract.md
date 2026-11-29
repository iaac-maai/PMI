# S4: Integration contract for Agent 1 (architectural input → PMI engine → S4 visualization)

**Status: PROPOSED.** Agent 1 has not accepted it, and **no communication with Agent 1 has taken place.**
- Field names on the engine side are taken from Agent 1's code at `origin/main` **`72d1f5d`**, still the latest on 2026-11-29: `schedule_result.py` (`pmi-schedule/1`), `viewer_data.py` (`pmi-ifc4d-viewer/1`), the milestone `application.py`, `engineering.py` and `worker.py`.
- That code was read only: **not executed, not modified.**

## 1. Inputs supplied by Ahmed

| Item | V1 | V2 |
|---|---|---|
| Computational IFC4 | `15_S4_Computational_IFC/ifc/S4_V1_computational_IFC4.ifc` | `…/S4_V2_computational_IFC4.ifc` |
| SHA-256 (to register in `application.py`) | `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` | `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` |
| Derived from (accepted prototype) | `S1_V1_prototype_IFC4.ifc` `769f9f07…` | `S1_V2_prototype_IFC4.ifc` `21e38e14…` |
| Source Speckle | `ee5d87be2f` / `a23d927f70` / **`dc8f18a010`** | **`42e005c4d4`** |
| Total represented volume | 12.320 m³ | 13.510 m³ |

**Geometry representation:**
- IFC4, metre units.
- 9 elements: IfcColumn ×4, IfcBeam ×4, IfcSlab ×1.
- One `Body` item per element, no openings.
- V1: all `IfcExtrudedAreaSolid`.
- V2: beams and slab `IfcExtrudedAreaSolid`; **C01–C04 `IfcFacetedBrep`** (closed, **non-convex**).
- Solids are disjoint: 0 m³ pairwise intersection, union preserved.

**Identity:**

| Item | Value |
|---|---|
| Join key | `ifc_global_id`, preserved from the accepted prototypes and identical in V1 and V2 for every element |
| Rule | `ifc_global_id = ifcopenshell.guid.compress(UUID(speckle_application_id).hex)`, DERIVED |
| Table | `reports/S4_Identity_Crosswalk.csv` (18 rows) |
| Storey GlobalIds | preserved per file, but **different in V1 and V2**; never join versions by storey |

**Quantity semantics:**
- `Qto_*BaseQuantities.NetVolume` = represented solid volume (equal to the Body). It is the only authored volume.
- The original gross is in `PMI_Computational_Geometry.OriginalArchitecturalGross_m3`, not a quantity basis.
- **Do not apply any further allocation.** The allocation is already in the geometry.

**Preserved by instruction (not changed to suit the engine):**
- two storeys;
- material `C30/37`;
- the nine-element identity.

## 2. Known incompatibilities with the current engine

Source-code inference; details in `reports/S4_Scheduler_Compatibility.md`.

| # | Requirement | V1 | V2 | Owner |
|---|---|---|---|---|
| 1 | Exactly one storey (`engineering.py:64`) | FAIL | FAIL | Agent 1 / Chloe |
| 2 | CR05 cast-in-place material (`classification.py`; `construction/engine.py:142`) | FAIL ("C30/37" maps to CR06) | FAIL | Nandini (method) + Agent 1 / Chloe |
| 3 | Convex solids (`bim/geometry.py:55-58`) | PASS | **FAIL** (C01–C04) | Agent 1 |
| 4 | Bbox overlap guard (`engineering.py:193-195`) | PASS | **FAIL** (C0x–S01) | Agent 1 |
| 5 | `HA-25/P/20/XC2` only (`engineering.py:154`) | Manifest-level | same | Nandini / Chloe |
| 6 | Source and manifest hash registration (`application.py:13-16`) | Not registered | same | Agent 1, after Chloe authorizes |
| 7 | Engineering manifest per GlobalId | Missing | same | Nandini |
| 8 | Repo G2: committed `speckle_frame.ifc` blob ≠ registered hash | open | | Agent 1 |

## 3. Engineering configuration required (manifest `engineering`)

Fields read by `engineering.py`; template in `14_S3_…/S3_Nandini_Engineering_Input_Request.csv`.

| Level | Fields |
|---|---|
| Per GlobalId | `formwork_m2`, `reinforcement_kg`, `sequence` (`cage_first` COL / `formwork_first` BEAM, SLAB), `formwork_rule`, `reinforcement_boq`, `inspection_elapsed_hours`, `curing_elapsed_hours`, `striking_elapsed_hours_from_pour`, the three `*_condition` strings, `manual_handling_and_staged_supply` |
| Document | `concrete_specification`, `catalogue`, `crews`, `crew_by_operation`, `equipment`, `support_links`, `input_state = hypothetical_fixture`, `source_sha256` (= the computational IFC hash above), `reference_sha256` |
| `scheduling` | `calendar` (`timezone`, `working_windows`, `date_exceptions`, `evidence_ref`), `start`, `horizon`, `tick`, `resource_capacity`, `evidence_ref` |

**All of it is HYPOTHETICAL. All 88 approvals and AP-TOL remain PENDING.**

## 4. Output consumed by the S4 visualization

**Folder:** `15_S4_Computational_IFC/app/data/schedules/<V1|V2>/`. Copy the files from the engine's output bundle; S4 never runs the engine.

| File | Contract | Fields read (exact names) |
|---|---|---|
| `schedule.json` (required) | `pmi-schedule/1` | <ul><li>Header: `contract_version`, `project_id`, `model_version_id`, `source_ifc_sha256`, `real_project_eligible`, `internal_timestamp_validated`</li><li>`proof.status`, `proof.schedule_scope`, `proof.project_makespan_minutes`, `proof.lower_bound_minutes`, `proof.optimality_gap`</li><li>`cpm.makespan_minutes`, `cpm.critical_activity_ids`</li><li>`activities[]`: `activity_id`, `reference_id`, `ifc_global_id`, `work_package_id`, `kind`, `optimized.{start,finish,working_minutes,elapsed_minutes}`, `baseline.{start,finish,cpm_critical}`, `direct_reference_cost_eur`, `approval_ids`, `input_state`</li><li>`work_packages[]`: `id`, `family`, `global_ids`, `activity_ids`</li><li>`cost.{scope,currency,total_direct_reference_eur}`</li><li>`resource_input`, `resource_occupancy`, `pending_approvals[].status`</li></ul> |
| `viewer.json` (optional) | `pmi-ifc4d-viewer/1` | `activities_by_id[<id>].element_global_ids`, which gives many-to-many activity→element links |
| `manifest.json` (optional) | run manifest | `scheduling.calendar.timezone`, for display only |

### Mapping rules (implemented in `app/src/s4_schedule_adapter.py`)

| Item | Rule |
|---|---|
| Activity → elements | `ifc_global_id` ∪ `viewer.activities_by_id[id].element_global_ids`. If both are empty, fall back to the `global_ids` of its `work_package_id` (labelled `element_link = work_package_global_ids`) |
| Element → activities / packages | Inverse of the above. **One-to-many and many-to-many are supported** |
| GlobalId → PMI element | Through the S4 crosswalk. Unknown GlobalIds are **dropped with a warning**, never guessed |
| Activity and package IDs | Displayed **verbatim**. They are never derived from PMI IDs, Speckle IDs or S1 proposed packages |

### Dates, calendar and timezone

- Timestamps must be ISO-8601 **with a UTC offset**, as the engine emits them (`calendar.display`, e.g. `…T08:00+01:00`). Naive timestamps are rejected.
- The UI shows times in `manifest.scheduling.calendar.timezone` when it is supplied. Otherwise it shows UTC, labelled "engine timezone not provided".
- No date is hard-coded or computed.

### Playback

- Element state at time *t* is computed only from its linked activities' `optimized.start` / `optimized.finish`:
  - **not started** if *t* < the earliest start;
  - **completed** if *t* ≥ the latest finish;
  - **in progress** otherwise.
- Elements with no link are shown as "no schedule link".
- This is a schedule state, **not** physical completion.

### Cost and programme comparison

- Only engine values are shown, with V2 − V1 where both exist.
- Missing values are shown as "not available", never 0.

### Acceptance (otherwise REJECTED, with the reason)

All of the following must hold:
- `contract_version == "pmi-schedule/1"`;
- the `source_ifc_sha256` S4 hash for that version;
- `internal_timestamp_validated == true`;
- `proof.status == "OPTIMAL"` and `proof.schedule_scope == "complete_project"`;
- `real_project_eligible == false`;
- every `pending_approvals[].status == "PENDING"`.

## 5. Authorization

- No scheduler run on these inputs until **Chloe authorizes it**.
- Registration of the S4 hashes is Agent 1's change.
- S4 contains no scheduler code. A test asserts this: no engine import, no OR-Tools.

## 6. Unresolved questions for Agent 1

1. Will the engine accept **two storeys**, or must the nine-element run be refused or handled differently? (We were instructed to keep both storeys.)
2. Will you relax **convexity** (`geometry.py`) and/or replace the **bbox guard** with a true solid-intersection test, so that V2 C01–C04 can be qualified? Otherwise only V1 can run geometrically.
3. Is a material name stating the **construction method** (from Nandini) the intended route to CR05, while keeping the designation C30/37 (for example as a separate classification property)? Which exact property should it be?
4. Will `work_packages[].global_ids` and `activity_ids` stay in `pmi-schedule/1` for the nine-element run? S4 relies on them for package links.
5. Will `viewer.json` (`pmi-ifc4d-viewer/1`) be produced for these runs? It gives multi-element activity links.
6. Can the run manifest (or `schedule.json`) carry the **calendar timezone**? `pmi-schedule/1` has no timezone field (Agent 2 finding L4).
7. Is `cost.total_direct_reference_eur` guaranteed? It is currently copied from the handover cost block. Is a cost breakdown per package or work item planned?
8. `resource_occupancy` comes from `optimization/validation.py:21-28`, with ledger rows `resource_id`, `holder_id`, `occupancy_basis`, `demand`, `unit`, `start`, `finish`. S4 shows capacity and demand at the playback time from these rows. Please confirm that `schedule.json` will carry this ledger, and whether `capacity_checks` (peak per resource) can be added to `pmi-schedule/1`. It is currently not copied by `schedule_result.py`.
9. Will each version's output be delivered as the `bundle/` folder written by `application.py`, so `schedule.json` and `viewer.json` sit together?
10. Fix G2 (`speckle_frame.ifc` LF blob) before any registration, so fresh checkouts verify.
