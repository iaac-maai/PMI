# Nandini Supplement 01 r1 response: intake and untimed dry run

Lead review, 2026-12-01. Scope: untimed dry runs on detached copies only. Everything is hypothetical, D13 is active, and all 88 approvals are PENDING. No estimation, scheduling, optimization, cost or IFC4D. Evidence: `outputs/nandini_supplement01_r1_intake/`:
- `intake_dryrun_report.json` `6cee3e55…`
- `merge_ledger.json` `4d699d9a…`
- `merged_response_DRYRUN_NOT_A_DECLARATION.json` `11152513…`
- the script `run_intake_dryrun.py`

## 1. Intake paths and hashes

| File | SHA-256 (matches the coordinator's) | Location |
|---|---|---|
| `s4_engineering_addendum_supplement01_R1_priority_response.json` | `3000c3b8c187c1dd81eed0b83255299e5a744b52d7601f852f42c1d80b35fbae` | Chloe's Desktop |
| `s4_engineering_addendum_supplement01_R2_remaining_response.json` | `b92292892459cfee153e1dab26abc67d1802566ce227207c29ee8f967e9a6a0d` | Desktop |
| `Supplement01_R1_response_summary.md` | `d346bceff84aca2adde99131694b18818e9b2a0e49372c86072e7314862509c7` | Desktop |

- **Proposed dated folder:** `research/teammateB_handover/speckle_structural_test_01/addenda/20261201_supplement01_r1/`. The guard denies writes there as a teammate-owned deliverable, so Chloe copies the files manually.
- **Earlier deliveries untouched:** DRAFT1, DRAFT2, the v3–v5 workbooks, decision log v7 and Supplement 01 r1.
- **Bindings:** for both files, the workbook `26d4bf43…`, the IFC sources V1 `f142bef8…` and V2 `bb97ad70…`, and the candidate digests V1 `2f604221…` and V2 `2fc16e16…` all equal the pinned base.

## 2. Contract /2 dry-run results

| Run | Result |
|---|---|
| R1 as submitted | **Refused:** `Invalid workforce for V1: WORKFORCE_CONTRACT: Expected contract_version pmi-workforce/1` |
| R1 with the single format correction below (in memory only) | Accepted, 116 changes; workforce and STRIP productivity stored |
| R2 | Accepted, 74 changes. Links confirmed: V1 16/16, V2 16 of 20 (the remaining 4 are DRAFT2's stop-end links). Restart `NOT_PERMITTED`. Specification ID assigned to all nine elements per version. |
| DRAFT2 + R1 + R2 merged without declared supersession | **Refused** (conflicting `dependencies`, V1:J01 first) |
| DRAFT2 + R1 + R2 merged with the 24 declared supersessions | Merged SHA-256 `63c505f8…`: 169 declared, 24 superseded, 24 identical repeats. Import accepted, 340 changes. Links confirmed: **V1 16/16, V2 20/20**. |

After the merged import, the core blockers per version are:
- `CATALOGUE_NOT_SELECTED` 1;
- `CONCRETE_FIELD_MISSING` 6;
- `INSPECTION_BASIS_MISSING` 9;
- `HOLD_DURATION_MISSING` 9.

The last of these is the core STRIP-hours blocker. The production path covers it with the declared productivity, but the core diagnostic remains by design.

## 3. Field-format corrections requested from Nandini

1. **Blocking:** add `"contract_version": "pmi-workforce/1"` as the first key of `workforce.V1` and `workforce.V2` in R1. Nothing else changes. The trade keys `TO00400` and `TP00100`, the counts, composition, `available_crews: 1`, `working_method: "trade_parallel"` and provenance are all correct.
2. **Joint `dependencies` format:** correct as submitted (`after` and `before`, each with `element_global_id` and `event`).
3. **Horizontal joints (optional):** the contract has no reinforcement event for joint bounds (`before` accepts `FORM` or `POUR`). If the conservative FORM bound is wanted for any of the 16 horizontal joints, declare it explicitly per interface in a further response. Until then they keep DRAFT2's RELEASE → POUR.

## 4. Merge policy (implemented, `pmi_core/construction/addendum_merge.py`; tests `tests/test_addendum_merge.py` 5/5)

- **Single document.** Responses bound to the same base are merged into one `/2` document before import, because the importer binds each document to the base candidate digest.
- **Explicit supersession.** A later response may change an earlier field only if that exact field address is listed as a supersession. For R1, these are the 24 `joints/<V>/<interface>/dependencies` addresses. Any other differing value refuses. Identical repeats are recorded as repeats. A listed but unused supersession also refuses.
- **Field-level provenance.** Each field keeps its declaring provenance: R1's provenance on the 24 `dependencies`, and DRAFT2's on method and owner. Unrelated DRAFT2 fields and the 16 horizontal dependencies are untouched.
- **Ledger.** It records source document hashes, the merged SHA-256, and every declared, superseded (before and after) and repeated field.

## 5. Joint dependency compilation

| | V1 | V2 |
|---|---|---|
| Vertical: after column STRIP, before later-element FORM | 8 | 16 (8 beam–column + 8 lateral cap) |
| Horizontal: after RELEASE, before POUR (DRAFT2, unchanged) | 8 | 8 |
| Physical access (JA-F1 rule, face categories from the R2 registers) | 16/16 pass | 24/24 pass |
| Compiled edges column STRIP → preparation → inspection → later FORM, and no RELEASE → preparation edge | **8/8** | **16/16** |
| Cycles in element chain + support links + joint edges | none | none |

- The compile check is a probe. It inserts in-memory placeholder effort, inspection and resources only so that `package_joint_preparation` builds edges; the placeholders are never persisted.
- The element chain FORM → POUR → RELEASE → STRIP is kept, so strength RELEASE still precedes STRIP.
- As Nandini noted, the new bound makes column STRIP precede beam FORM, a logic change on top of the support link column RELEASE → beam FORM. The probe confirms no cycle results.
- **Horizontal joints:** physically accessible under the rule (open top, exposed at POUR) and syntactically complete. They are **not executable**: effort, inspection and resources are undeclared, and that is true of all 40 joints.

## 6. Workforce and STRIP

| Check | Result |
|---|---|
| Workforce schema with keys `TO00400` and `TP00100` | Valid once `contract_version` is added: 1 complete crew from 2 + 1 workers, 1 available, no worker double allocation |
| Catalogue basis | Code 05HED00001 is a stripping item in m², and the coefficients equal the BCCA decomposition (0.03 and 0.15 person-h/m²) |
| Declared productivity | 6.666666666666667 m²/crew-h equals the independent derivation min(2/0.03, 1/0.15) = 20/3 under `trade_parallel` |
| Person-hours | 0.18 person-h/m² is kept as catalogue effort, distinct from crew attendance |
| Area basis | `standard_bundled_and_staged`: F-B standard + 0.18 m² column panel + bundled stop-end, each counted once (V1 80.00, V2 85.75; `tests/test_formed_area.py`) |
| 16.6667 m²/crew-h | Not declared (sensitivity only) |
| **Production consistency** | **Conflict.** The v5 qualified pool HYP-FORM has capacity 3, labelled headcount. Production requires planning capacity to equal both the qualified pool count (3) and the declared available crews (1), so a crew-hour STRIP would be refused. See section 8. |

No STRIP duration or cost was calculated.

## 7. Remaining engineering readiness (after the merged dry run)

| Item | Status |
|---|---|
| Links | V1 16/16, V2 20/20 confirmed, all 0 elapsed minutes |
| Restart policy | `NOT_PERMITTED` for both versions; independent of supply |
| Concrete supply | `UNCONSTRAINED` (DRAFT2) |
| Specification | `HYP-C30-37-COMMON-01` assigned to all 9 + 9 elements. HA-30 05HHP00103 stays `CANDIDATE_ONLY` / `NOT_ASSUMED`. Six fields are missing (design-code designation, consistency, max aggregate, exposure, correspondence basis, curing method), and the catalogue is not selected. Not inferred. |
| Inspection (hours basis, effort, criterion, resource) | Missing |
| STRIP | Productivity declared; production blocked by the HYP-FORM capacity conflict |
| Joints | Owner, method and bounds declared; effort, continuity, inspection effort and resources missing |
| Curing conditions, release criterion, staged supply | Null |
| Execution | D13 blocks it; all 88 approvals PENDING |

## 8. Candidate 03 implications (proposed; not implemented)

Candidate 02 (`1c52b9a0…`) is under verification and unchanged. The following change candidate-bound files and so belong in a later candidate:

1. **HYP-FORM crew capacity.** Where the addendum declares a workforce crew for a pool, production should check the planning capacity against `available_crews` instead of the qualified headcount, and record the supersession of v5's "capacity = headcount". This touches `production_handoff.py`.
2. **S4 application binding of the new evidence:**
   - accept a merged document plus its supersession ledger (`s4_application.prepare_preflight`);
   - derive `staged_formwork_additions` from `intake.column_panels_by_global_id`;
   - derive `joint_surface_exposure` from the registered face categories (`joint_access`).
3. **Housekeeping:** Candidate 02a (the `MANIFEST_SHA256` constant), and adopting the R2 crosswalk (`s4_handoff.CROSSWALK_SHA256`).

None of this authorizes execution.

## 9. Additive manifest proposal (incremental; not applied)

- Builds on the pending proposal `d96353fa…` (2,397 entries) and adds the 3 files at the dated destination: **2,400 entries**, proposed SHA-256 `be03668bbeca5cc3d15e4560430c4bbbca982f9c1fe48b6324354ea3a7a73f8e`.
- Additions list: `outputs/manifest_proposal_20261201_supplement01_r1/additions.json` (`3d2c09ac…`).
- It applies only after the manual copy, and either after or instead of the first proposal. The atomic constant update then targets `be03668b…` rather than `d96353fa…`.
