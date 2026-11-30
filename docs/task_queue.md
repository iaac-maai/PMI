# PMI task queue

Prioritized work for `development/pmi-autonomous`, created 2026-11-29. Status values: `ready`, `blocked`, `in-progress`, `done`, `waiting-authorization`.

**Priorities:**
- **P0:** needed for, or de-risks, the 3 December 2026 demo.
- **P1:** milestone completion.
- **P2:** hardening.

**Rule:** when the top task is blocked, record why and take the next `ready` task whose dependencies are met. Do not stop all work because of one blocker.

**Gate:** implementation tasks start only after the project lead approves the development-tooling configuration and authorizes autonomous development (see the [decisions log](development_handover.md#decisions-log)). Until then every implementation task is `waiting-authorization`.

## Queue

### T01 · P0 · Demo run-book and fallback rehearsal

- **Status:** documentation complete; open: the project lead's manual walkthrough in a normal Edge window on the demo machine (verifier condition V3b), including the step 6 colour check. Run-book `docs/demo_runbook_2026-12-03.md` and rehearsal script `demo_rehearsal.py`; verifier conditions V1–V3a and R2 closed on re-check, V4 applied as prescribed (not yet re-reviewed). Mark done once the walkthrough is recorded in `docs/development_handover.md`.
- **Owner:** lead developer, with the frontend engineer.
- **Dependencies:** none.
- **Scope:** a step-by-step demo procedure for the local fallback viewer, covering start, the expected screens, failure recovery and the claims that may be stated. No code change to `fallback.py` or the 5.4D assets.
- **Acceptance:** a new run-book in `docs/` that follows the existing README commands. A rehearsal run in Edge shows both selection directions, mode switching and final playback. Every claim in the run-book is supported by evidence.
- **Verification:** regression suite 4 (2/2), a manual walkthrough by the lead, and a review by the independent verifier for overclaims.

### T02 · P0 · M5 unexpected-GUID audit module

- **Status:** done 2026-11-29 (`afd11e9`; verifier PASS after condition closure). Live predicate and integration remain with Agent 1 after M3.
- **Owner:** BIM/Speckle specialist.
- **Dependencies:** none for the offline part. The live `is_element` predicate depends on B1.
- **Scope:** new files `research/implementation/speckle_milestone/guid_audit.py` and `test_guid_audit.py`, as in [the M4/M5 plan](speckle_m4_m5_independent_work_plan.md). `speckle_identity.py` is not modified.
- **Acceptance:** reports missing, unexpected, duplicate, malformed and conflicting GUIDs. Spatial objects are excluded through an injected predicate. Fixtures are labelled `FIXTURE_ONLY_shape_unverified_until_M3`. The integration recommendation for Agent 1 is written.
- **Verification:** new tests pass, the 83/83 baseline is unchanged, and an independent verifier report is produced.

### T03 · P0 · M4-A link-table contract and validator

- **Status:** done 2026-11-29 (`5eb71d6`; verifier PASS after condition closure). Open items in contract §8: where the table lives once integrated (Agent 1 coordination), evidence-artifact hashing, ID conventions.
- **Owner:** data/backend engineer.
- **Dependencies:** none.
- **Scope:** a schema and validator for GlobalId → `activity_ids`, `speckle_application_id`, `viewer_object_id` and `link_status` (`local_only` / `speckle_identity_verified` / `viewer_selection_verified`), built from a fresh milestone bundle. New module only.
- **Acceptance:** a link table is built from `viewer.json` `activity_ids_by_element_global_id`. The validator rejects unknown GUIDs, duplicate IDs and any status above what the evidence supports. Offline output is always `local_only`.
- **Verification:** unit tests including rejection cases, the 83/83 baseline, and a verifier review.

### T04′ · P0 (priority 3) · S4 output-contract conformance (replaces T04)

- **Status:** approved 2026-11-29; after T09 and T12. The old T04 (a Plotly selection adapter, M4-B/C/D) is **dropped**: Ahmed's S4 renderer and PMI's fallback viewer already provide selection in both directions.
- **Owner:** lead developer, with the data/backend engineer.
- **Dependencies:** T03. D6 (Ahmed's adapter runs unmodified in an isolated PMI test environment after a review of its source and dependencies).
- **Reuse, do not duplicate:** Ahmed's `app/src/s4_schedule_adapter.py`, renderer, crosswalk, self-tests and integration contract §4 (cite them; teammate files stay unmodified).
- **Acceptance:**
  1. An independent PMI-side check, built from the S4 contract, confirms that PMI output carries every field the S4 adapter reads, with UTC-offset timestamps and `real_project_eligible: false`.
  2. Ahmed's adapter, run unmodified on PMI output, is checked for timezone fields, `capacity_checks`, cost totals, source hashes and approval-state handling. An empty approval list is never treated as approval.
  3. The 3-element frame is shown to be **rejected** on its source hash, as expected behaviour; nothing is spoofed.
  4. Gaps are listed, and fixed on the PMI side where they belong to PMI.
  5. The 83/83 baseline holds; separate verifier review.

### T05 · P1 · M3 offline receive harness (no network)

- **Status:** waiting-authorization.
- **Owner:** BIM/Speckle specialist.
- **Dependencies:** none for the offline part.
- **Scope:** a new script that, when authorized later, records the raw property shape of received objects to a local report without echoing credentials. It is tested now with mock objects only.
- **Acceptance:** the mock-based tests pass. The script refuses to run without explicit identifiers and the token variable, and never prints them. No network call happens in the tests.
- **Verification:** unit tests, a secret-leak review by the verifier, and the 83/83 baseline.

### T06′ · P1 (priority 5) · Viewer architecture decision record (re-scoped)

- **Status:** approved 2026-11-29. D8 has already chosen the path: Ahmed's S4 renderer is the primary target for 3 December, subject to acceptance; the PMI fallback is the backup; official Speckle viewer integration is secondary research.
- **Owner:** research specialist.
- **Scope:** adopt `S4/viewer/S4_Programmatic_Viewer_Capability_Assessment.md` by reference and add only what it lacks: licences (`@speckle/viewer`, three.js), the Node.js requirement, offline behaviour, and citations re-checked against official documentation with access dates (web access authorized). No project data is sent anywhere; no Node.js install.
- **Acceptance:** a cited ADR in `docs/` that maps the options (fallback, S4 renderer, future official viewer) and states what remains for the official route.
- **Verification:** the verifier checks citations and overclaims.

### T07 · P2 · Option (b) verification package

- **Status:** waiting-authorization.
- **Owner:** independent verifier.
- **Dependencies:** a lead request.
- **Scope:** independently reproduce the root-`.gitattributes` evidence in disposable clones for each `autocrlf` mode, and run the 5.4C/5.4D verifiers and the baseline in a non-Windows-style checkout. Nothing is applied to the repository.
- **Acceptance:** a report in the verifier folder.
- **Verification:** this task is itself verification. The lead decides.

### T08 · P2 · Non-blocking milestone findings M6, M7 and M9

- **Status:** blocked (owner coordination).
- **Owner:** Agent 1, with the lead coordinating.
- **Dependencies:** Agent 1's availability.
- **Scope:**
  - M6: declare the inspection-hours basis.
  - M7: label the support logic as hypothetical in the manifest.
  - M9: data-driven timezone label. This is a wrapper only; the accepted assets are not edited.
- **Acceptance:** Agent 1 accepts the proposed changes, or they are delegated with named files.
- **Verification:** the 83/83 baseline and a verifier review.

### T09 · P0 (priority 1) · Geometry assessment and implementation proposal

- **Status:** assessment done (`24ff2f6`, verifier READY FOR IMPLEMENTATION). **Phase 1 implementation is next**, in a fresh session (see the session handover in `docs/development_handover.md`).
- **Owner:** BIM/Speckle specialist (assessment); lead developer (implementation).
- **Dependencies:** Ahmed's S4 package (read only).
- **Scope:** reproduce, independently, the V1/V2 geometry facts (non-convex V2 columns, the 50 mm projection, the bbox guard). Propose a qualified non-convex volume and solid-intersection method behind a **new** entry point (R0 behaviour unchanged), with the computational tolerance of D12 (units, numerical precision, kernel; separate from AP-TOL), bboxes as the broad phase, and negative controls. Ahmed's envelope and geometry are not modified.
- **Acceptance (assessment):** a findings and proposal document separating verified from claimed facts, with a test plan. **Acceptance (implementation, later):** V1 and V2 qualify through the new entry point; negative controls (the 20 original overlaps, a touching-face pair, a small true overlap) behave as specified; R0 and the 3-element outputs are unchanged; 83/83; separate verifier review.

### T10 · P2 · Observation O-T01-1: only one CPM-critical activity

- **Status:** ready; analysis only.
- **Owner:** construction-planning specialist.
- **Scope:** explain why the controlled frame marks only 1 of 21 activities CPM-critical (one hypothesis: the weekend calendar gap). No change to the frozen R0 path or accepted schedules.
- **Acceptance:** a reproduced explanation, or a defect report for the owner.

### T11 · P1 (priority 4) · Offline-derived identity evidence proposal (link table v2)

- **Status:** approved 2026-11-29 (D7, D9).
- **Owner:** data/backend engineer.
- **Scope:** a proposal for `pmi-m4-link-table/2` with a distinct offline-derived evidence kind (Ahmed's crosswalk) and a separate **PMI renderer** selection status. `/1` statuses are never raised by offline evidence, and offline identity, PMI-renderer selection and official Speckle viewer selection stay distinct.
- **Acceptance:** a reviewed proposal; implementation only after lead approval.

### T12 · P0 (priority 2) · Multi-storey, support, material and construction-method requirements

- **Status:** in progress (approved 2026-11-29; D2, D3, D4).
- **Owner:** construction-planning specialist (assessment); lead developer (implementation).
- **Scope:** specify the controlled generalization behind new entry points:
  - more than one storey, with storey identities preserved;
  - explicit engineering support links, never inferred from contact;
  - the construction method as a separate explicit engineering input, with C30/37 kept as the strength designation;
  - C30/37 as a distinct concrete specification whose parameters come from Nandini, never fabricated or substituted.
- **Acceptance (assessment):** a requirements and design document with the data-contract changes and a test plan. **Acceptance (implementation, later):** the new entry points pass their tests; R0 and the 3-element outputs are unchanged; 83/83; separate verifier review.

### T13 · P1 (priority 6) · Intake of Nandini's engineering configuration

- **Status:** blocked until Nandini delivers.
- **Owner:** data/backend engineer.
- **Scope:** an intake check of her configuration against the fields the engine needs (see the queue assessment), without duplicating Ahmed's `s2_engineering.py`. Missing values are reported, never filled.

## Blocked: waiting on others

| ID | Item | Waiting for | Owner |
|---|---|---|---|
| B1 | M3 live Speckle receive on a pinned version | The lead's credentials, project/model/version IDs and explicit authorization (no upload or access before then) | Lead → BIM/Speckle specialist |
| B2 | M4 live selection proof in the hosted viewer | B1, plus the T06 decision | Frontend engineer |
| B3a | Engine generalization for V2 geometry and multiple storeys (D1, D2) | T09 and T12 assessments, then implementation behind new entry points | Lead developer |
| B3b | Nandini's engineering inputs: method statement, C30/37 parameters, curing and release conditions, productivity, catalogue references, per-element inputs, support links, M6 inspection-hours basis | Nandini's delivery | Nandini |
| B3c | Nine-element scheduling execution | **Not authorized** (D13). The lead authorizes separately after geometry qualification, configuration intake and scheduling-readiness verification. | Lead |
| B4 | G2 committed `speckle_frame.ifc` bytes | The fix proven in a disposable clone ([handover](handover/G2_speckle_frame_line_endings.md)); now implemented by the lead developer when scheduled (roles decision 2026-11-29) | Lead developer |
| B5 | Ahmed's manual S3 and S4 viewer verification protocols | Not run (claimed in his reports) | Ahmed |
| B6 | Registration of the S4 V1/V2 computational IFC hashes (D5) | G2 resolved and byte-exact reproducibility verified | Lead developer |

## Done

| Date | Item | Evidence |
|---|---|---|
| 2026-11-29 | G1 `.gitignore` fix | `1087229` |
| 2026-11-29 | Maintainer documentation, line-ending analysis, G2 handover, M4/M5 plan | `5bb4717` |
| 2026-11-29 | 83/83 regression baseline recorded | [test_baseline.md](test_baseline.md) |
| 2026-11-29 | T02 M5 GUID set audit | `afd11e9`; [verifier reports](verification/) |
| 2026-11-29 | T03 M4-A link-table contract and validator | `5eb71d6`; [verifier reports](verification/) |
| 2026-11-29 | G2b teammate-delivery byte integrity (`.gitattributes -text`, restoration from the ZIPs) | `540482f` (lead) |
| 2026-11-30 | P0.2 frozen 3-element reference framework | `a0d179e`, `87e88d4` |
| 2026-11-30 | **Phase 0 accepted**: P0.1 protection active, combined manifest `8aadedad…`, 83/83 `COMPLETE_BASELINE_PASS` | [handover log](development_handover.md) |
