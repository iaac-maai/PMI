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

### T04 · P1 · M4-B/C selection-adapter interface and Edge tests

- **Status:** re-scope required (lead decision 2026-11-29). Before any work, compare this scope with Ahmed's S3/S4 deliverables in `research/teammateA_handover/latest_speckle_transfer/` (S4 viewer verification protocol and results, programmatic viewer capability assessment, S4 app, identity crosswalk) and remove anything that duplicates his visualization or identity-mapping work.
- **Owner:** frontend engineer.
- **Dependencies:** T03.
- **Scope:** `select`, `isolate` and `onSelect`, with a local adapter over the existing Plotly view, in new files. `app.js`, `fallback.py` and the 5.4D assets are not modified.
- **Acceptance:** both selection directions work through the interface in Edge on a fresh bundle, and the fallback demo still passes.
- **Verification:** new Edge tests, regression suite 4, the 83/83 baseline, and a verifier review.

### T05 · P1 · M3 offline receive harness (no network)

- **Status:** waiting-authorization.
- **Owner:** BIM/Speckle specialist.
- **Dependencies:** none for the offline part.
- **Scope:** a new script that, when authorized later, records the raw property shape of received objects to a local report without echoing credentials. It is tested now with mock objects only.
- **Acceptance:** the mock-based tests pass. The script refuses to run without explicit identifiers and the token variable, and never prints them. No network call happens in the tests.
- **Verification:** unit tests, a secret-leak review by the verifier, and the 83/83 baseline.

### T06 · P1 · M4-E viewer architecture decision record

- **Status:** re-scope required (lead decision 2026-11-29). Ahmed's S4 `viewer/S4_Programmatic_Viewer_Capability_Assessment.md` may already cover much of this; start from it rather than duplicating it.
- **Owner:** research specialist.
- **Dependencies:** none.
- **Scope:** compare the hosted Speckle embed with the `@speckle/viewer` package, covering two-way programmatic selection, the need for Node.js, licensing and offline behaviour. Public documentation only; no project data is sent anywhere.
- **Acceptance:** a cited ADR in `docs/`, with a recommendation and the lead decisions it needs. No Node.js install.
- **Verification:** the verifier checks citations and overclaims, and the lead decides.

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

### T09 · P1 · Investigate S4 V2 non-convex geometry and solid-intersection validation requirements

- **Status:** ready (lead decision 2026-11-29); analysis only, after the consolidated T01–T03 report.
- **Owner:** BIM/Speckle specialist, with the construction-planning specialist.
- **Dependencies:** Ahmed's S4 package (read-only).
- **Scope:** from Ahmed's S4 readiness and geometry reports, establish what blocks V2 (non-convex columns, bbox guard) and what real solid-intersection validation would require. Teammate files and safeguards are not changed; Option A is used for compatibility testing only.
- **Acceptance:** a findings document that separates what is verified from what is not, and lists the decisions the lead and Ahmed need to make.
- **Verification:** verifier review for overclaims.

### T10 · P2 · Observation O-T01-1: only one CPM-critical activity

- **Status:** ready; analysis only.
- **Owner:** construction-planning specialist.
- **Scope:** explain why the controlled frame marks only 1 of 21 activities CPM-critical (one hypothesis: the weekend calendar gap). No change to the frozen R0 path or accepted schedules.
- **Acceptance:** a reproduced explanation, or a defect report for the owner.

## Blocked: waiting on others

| ID | Item | Waiting for | Owner |
|---|---|---|---|
| B1 | M3 live Speckle receive on a pinned version | The lead's credentials, project/model/version IDs and explicit authorization (no upload or access before then) | Lead → BIM/Speckle specialist |
| B2 | M4 live selection proof in the hosted viewer | B1, plus the T06 decision | Frontend engineer |
| B3 | Ahmed's model: computational qualification and scheduling | Option A was authorized 2026-11-29 for compatibility testing only. Computational qualification and scheduling execution are not authorized (lead decision needed). | Ahmed / lead |
| B4 | G2 committed `speckle_frame.ifc` bytes | Agent 1 ([handover](handover/G2_speckle_frame_line_endings.md)) | Agent 1 |

## Done

| Date | Item | Evidence |
|---|---|---|
| 2026-11-29 | G1 `.gitignore` fix | `1087229` |
| 2026-11-29 | Maintainer documentation, line-ending analysis, G2 handover, M4/M5 plan | `5bb4717` |
| 2026-11-29 | 83/83 regression baseline recorded | [test_baseline.md](test_baseline.md) |
| 2026-11-29 | T02 M5 GUID set audit | `afd11e9`; [verifier reports](verification/) |
| 2026-11-29 | T03 M4-A link-table contract and validator | `5eb71d6`; [verifier reports](verification/) |
