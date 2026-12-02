# PMI development handover

A running record of development on the `development/pmi-autonomous` branch: commits, changes, test results, decisions and open dependencies. It is ordinary project documentation. Any developer can maintain PMI from it without AI tooling.

- **Branch:** `development/pmi-autonomous`. It is local only, with no upstream, and was branched from `main` at `72d1f5d` on 2026-11-29.
- **Git rules:** commit only completed, tested and verified changes, staging specific files. No push, merge, force-push or history rewrite without the project lead's approval. Untracked research evidence, credentials, virtual environments and local tool configuration are never committed.
- **Work queue:** [task_queue.md](task_queue.md). **Test reference:** [test_baseline.md](test_baseline.md).

## Commit log

| Date | Commit | Files | Summary | Verification |
|---|---|---|---|---|
| 2026-11-29 | `1087229` | `.gitignore` | Split the merged `~$*/.venv-speckle/` line into `~$*` and `.venv-speckle/` (finding G1). Exclude local assistant-tool configuration files; none were tracked. | `git check-ignore -v` matched each pattern, including `~$*.xlsx`. The 21 untracked paths were unchanged, and the staged diff was inspected before commit. |
| 2026-11-29 | `5bb4717` | `docs/` (5 new files) | Maintainer guide, line-ending and provenance documentation (option a, plus the option b proposal), G2 handover for Agent 1, offline M4/M5 plan, and this handover. | Every relative link resolves and every referenced repository path exists, except the planned `guid_audit.py`. No secrets or local configuration were staged, the staged diff was inspected, and the 21 untracked paths were unchanged. Documentation only. |
| 2026-11-29 | `ca4866e` | `docs/` (3 new, 1 updated) | Test baseline reference, task queue, project reference, and handover tidy-up with decisions and session handover. | All doc links and referenced paths resolve. No credentials, private paths or local-tool configuration details are included. The staged diff was inspected, and the 21 untracked paths were unchanged. Documentation only. |
| 2026-11-29 | `26b414a` | `docs/development_handover.md` | Recorded safeguard activation, the first `COMPLETE_BASELINE_PASS` and the frozen-configuration decision. | 83/83 complete pass; registered hashes 9/9 with the G2 exception; stash unchanged. Documentation only. |
| 2026-11-29 | `0d60e44` | `docs/development_handover.md` | Additive protected-manifest update for the authorized teammate deliveries; M-A Option A (test-only), verifier-report storage and T04/T06 re-scope decisions. | 324 additions checked against the supplied hashes; 83/83 `COMPLETE_BASELINE_PASS` (2,203 files). Documentation only. |
| 2026-11-29 | `afd11e9` | `guid_audit.py`, `test_guid_audit.py`, M5 handover, 2 verifier reports | T02: offline M5 GUID set audit. | 45/45 in both environments; verifier PASS after condition closure; 83/83 baseline. |
| 2026-11-29 | `5eb71d6` | `link_table.py`, `test_link_table.py`, M4-A contract, verifier report | T03: offline M4-A link-table contract and validator. | 91/91 in both environments, 0 skipped; verifier PASS after condition closure; 83/83 baseline. |
| 2026-11-29 | `046429f`, `74227b1`, `defc09a`, `6966e12`, `b3e1bba`, `24ff2f6` | docs | T01 run-book and rehearsal; decisions D1–D13; T09/T12 assessments and the implementation plan; Phase 0 recovery proposal; Nandini request; T09 boundary-rule corrections. | Verifier reviews in `docs/verification/`. T09 READY FOR IMPLEMENTATION. Documentation only. |
| 2026-11-29 | `f45eb0c`…`fe42aff` (lead) | teammate deliveries | The lead committed the S3/S4 deliveries and fast-forwarded the development branch to `fe42aff`. `main` = `origin/main` = `fe42aff` (pushed by the lead outside the autonomous session). | Branch recovery verified; no autonomous change on `main`. |
| 2026-11-29 | `08d1b34` | verifier activation report | Safeguard-activation probe report committed separately. | — |
| 2026-11-29 | `540482f` (lead) | `.gitattributes` + 118 delivery files | G2b: narrow `-text` rule; 89 files restored from the verified ZIPs; 113 CRLF originals re-stored byte-exactly; 4 S4 SVGs and Nandini's workbook added. | 320/320 ZIP members exact in blobs, working tree and fresh clones (`core.autocrlf` true and false); 83/83. |
| 2026-11-30 | `a0d179e` | `tests/reference_outputs/three_element_frame/*`, `tests/test_reference_three_element_frame.py` | P0.2: frozen 3-element reference framework (13 byte-exact, 14 normalized under R1–R3; negative controls; CP-SAT drift classification). | 17/17; verifier CONDITIONAL PASS, V1 (D13 statement) closed by the lead in `87e88d4`. |
| 2026-11-30 | (this commit) | `pmi_core/bim/{geometry_qualified,solid_intersection,_geom_cells}.py`, `tests/{geometry_fixtures,test_geometry_qualified,test_solid_intersection}.py`, T09 verifier report | Phase 1: qualified non-convex closed-polyhedron volume and rule-C solid intersection (new entry points; protected core untouched). S4 V1 12.320 / V2 13.510 m³, 16 face-contact pairs each, 0 overlaps; S1 originals refused (20 overlaps each). | New tests 58 + 78 = 136/136; reference 17/17; baseline 83/83 (runner prints FAIL only for an unrelated untracked teammate-B xlsx integrity drift); verifier CONDITIONAL PASS, V1–V3 closed by the implementer, suites re-run green by the lead. |

Each commit's row is added in the working tree right after that commit and is committed with the next checkpoint, because a commit cannot record its own hash.

`1087229` carries an AI co-author trailer. By the project lead's final decision it stays unchanged, because history is not rewritten.

## Test results

The accepted 83/83 baseline (2026-11-29) is the reference for all future development; see [test_baseline.md](test_baseline.md). Every checkpoint that touches code must re-run it and record the result here.

| Date | Commit | Suites | Result | Notes |
|---|---|---|---|---|
| 2026-11-29 | `1087229` | Full accepted set | 83/83 OK | Baseline. Working tree unchanged by the run. |
| 2026-11-29 | `ca4866e` (activation) | Full accepted set | 83/83, `COMPLETE_BASELINE_PASS` | First run with the corrected runner (exact 83, 0 skips, status and protected-file fingerprints unchanged; 1,879 files, the 21 untracked evidence paths identical). An earlier run in the same session reported FAIL because the independent verifier wrote its activation report into the repository during the run. That was the runner's change detection working correctly, not a test defect; the rerun with no concurrent agents passed. Registered hashes 9/9, with the documented G2 fresh-clone exception. |
| 2026-11-29 | `26b414a` + working tree (manifest update) | Full accepted set | 83/83, `COMPLETE_BASELINE_PASS` | After the additive manifest update: 2,203 protected files match, the 21 original paths are identical, status unchanged. New-module suites (not part of the baseline): `test_guid_audit` 45/45 and `test_link_table` 91/91 in both `.venv` and `.venv-planning`. Registered hashes 9/9 with the G2 exception. |
| 2026-11-30 | `87e88d4` + P0.1 active + manifest `8aadedad…` | Full accepted set + safeguards | 83/83, `COMPLETE_BASELINE_PASS` — **Phase 0 accepted** | 2,212 protected files match. Manifest delta from `fd959a94…` (backed up byte-exactly in `outputs/integrity_manifest_history/`) is exactly the 5 approved replacements + 9 approved additions. Provenance 9/9 + G2 exception. `guid_audit` 45/45 and `link_table` 91/91 (both environments); reference framework 17/17; guard 64 run (63 pass, 1 skipped: file symlinks need Developer Mode/admin on Windows); git hooks 10/10; runner and integrity 21/21. `main` = `origin/main` = `fe42aff`; stash unchanged; 21 original evidence paths identical. |

## Environment notes

- **Python environments.** There are three, and none should be merged:
  - `.venv`: Python 3.14.7, for IFC work, `pmi_core`, ML and browser tests.
  - `.venv-planning`: Python 3.12.14, for OR-Tools CPM and CP-SAT. It has no pip; use `uv pip`.
  - `.venv-speckle`: Python 3.14.7, for SpecklePy only.
- **Test runner.** Tests use `unittest`; pytest is not installed. Outside `discover -s tests`, run the `tests/test_stage5_*` modules with `PYTHONPATH="tests;."`.
- **Browser tests.** These use the installed Microsoft Edge through Playwright, not Playwright's bundled browsers.
- **Node.js** is not required. The Stage 5.4D frontend is plain HTML, JS and CSS.

## Line endings and registered hashes

- The decision is **option (a): document**. The full details are in [line_endings_and_provenance.md](line_endings_and_provenance.md).
  - Registered hashes are digests of a Windows `core.autocrlf=true` checkout (CRLF).
  - ZIP packages are authoritative on every platform.
  - The R0 transfer copy is the same blob as the canonical R0 IFC. The project lead owns it.
- Option (b), a root `.gitattributes` with `eol=crlf`, is **proposed only** and awaits independent verification. It does not fix G2.
- G2 is handed over to Agent 1 in [handover/G2_speckle_frame_line_endings.md](handover/G2_speckle_frame_line_endings.md). The correction was proven in a disposable clone and not implemented here.

## Decisions log

| Date | Decision (project lead) |
|---|---|
| 2026-11-29 | **Roles.** A lead developer implements. A separate independent verifier reviews the work and never modifies what it reviews. Other agents' work and earlier verified results are preserved. |
| 2026-11-29 | **Git.** Local checkpoint commits are allowed for completed, tested and verified work, with specific files staged and the staged diff inspected. No push, merge, force-push, reset, rebase, stash or history rewrite without approval. No AI attribution trailers on new commits. Local tool configuration stays git-ignored. |
| 2026-11-29 | **`1087229` is final.** It stays unchanged, including its original trailer. |
| 2026-11-29 | **Test baseline.** The 83/83 accepted suites are the reference. No unexplained regressions are allowed. |
| 2026-11-29 | **G2.** Assigned to Agent 1. Registered hashes, canonical files and authoritative ZIPs are preserved. |
| 2026-11-29 | **Line endings.** Option (a) is documented. Option (b) is prepared for verification and not applied. |
| 2026-11-29 | **Speckle M3.** The lead supplies credentials and identifiers separately. No upload and no external Speckle access until explicitly authorized. Tokens are never stored in tracked files. |
| 2026-11-29 | **Speckle M4/M5.** M5 becomes a separate module with tests; Agent 1's `speckle_identity.py` is not modified without coordination. M4 uses offline components only, and no live integration is claimed. Plan: [speckle_m4_m5_independent_work_plan.md](speckle_m4_m5_independent_work_plan.md). |
| 2026-11-29 | **Demo and dependencies.** The fallback viewer is preserved as the 3 December demo path. Ahmed's overlap convention (M-A) is pending and not invented. The 88 approvals stay PENDING. |
| 2026-11-29 | **Tooling.** No Node.js until the M4 architecture is confirmed. No GitHub integration beyond Git and the GitHub CLI. Playwright stays on Edge. |
| 2026-11-29 | **Independence.** PMI must stay executable, maintainable and deployable without any AI tooling or service. |
| 2026-11-29 | **Sequencing.** No application implementation until the development-tooling setup is approved and the lead authorizes the start. |
| 2026-11-29 | **Tooling safeguards corrected and frozen.** An independent review's findings F01–F08 on the local (git-ignored) development safeguards were corrected, approved by the lead and installed. The live activation checks passed: skills, 7 agents, live agent identity, verifier restrictions (report `research/validation/autonomous_verifier/2026-11-29_activation/restriction_probes.md`, PASS), guard tests, runner tests, 9/9 git-hook tests, 83/83 `COMPLETE_BASELINE_PASS`, integrity and provenance. The configuration is frozen; it changes only for a concrete critical defect. Known limit: one symlink test is skipped because Windows needs Developer Mode or admin rights to create symlinks, and the OS settings are deliberately left unchanged. Supervised autonomous development is authorized: T01, then T02, then T03, then the queue. |
| 2026-11-29 | **Additive update of the protected-artifact manifest.** The lead confirmed as genuine, authorized deliveries: Ahmed's S3 integration handover and S4 computational-IFC package with the Rhino model (`research/teammateA_handover/latest_speckle_transfer/`), and Nandini's structural comparison workbook (`research/teammateB_handover/speckle_structural_test_01/`). All 324 additions were checked before recording: 188 S3 and 128 S4 files match the supplied `SHA256SUMS.txt` (counts equal the manifests' `file_count`); both transfer ZIPs' members match the unpacked packages; the `.3dm` is identical to the copy listed in S3; the 4 manifest files are excluded by design; the workbook has no supplied hash (SHA-256 `7c08166c…`). 0 changed, 0 missing; the original 21 evidence paths are identical. The previous manifest (`0bc1eefe…`, 1,879 files) is kept in `outputs/integrity_manifest_history/`. The new manifest (`fd959a94…`, 2,203 files) adds exactly these 324 files and changes no earlier entry. |
| 2026-11-29 | **M-A, Option A: compatibility testing only.** Separate, non-overlapping computational IFC representations using the hypothetical SLAB > COLUMN > BEAM allocation, preserving the original architectural envelope and source models. This resolves the architectural-approach decision, but does not establish computational qualification or authorize scheduling execution. The 88 approvals stay PENDING, AP-TOL is unset, and real-project eligibility stays false. |
| 2026-11-29 | **Verifier reports.** Claude Code refuses report-file writes by subagents, and the verifier folder is reserved for the verifier. Verifier reports are therefore saved verbatim by the lead, with a provenance header, in `docs/verification/`. The tooling configuration stays frozen. |
| 2026-11-29 | **T01 demo run-book.** `docs/demo_runbook_2026-12-03.md` was written from the scripted Edge rehearsal `outputs/demo_rehearsal/20261129T130930Z` (6/6 steps). It was revised for verifier conditions V1–V3a and R2 (closed on re-check), then V4 (the CP-SAT step is now conditional on the on-screen comparison line, and the evidence bundle is named) and N1/N3 (precautions moved to §2; manual-walkthrough row added). V4/N1/N3 were applied as the verifier prescribed but have not been re-reviewed. **Open:** the project lead's manual walkthrough in a normal Edge window on the demo machine (V3b), including the unrehearsed step 6 colour check after Clear selection. Record its date and outcome here. |
| 2026-11-29 | **Objective and roles.** The objective is a functioning, integrated V1/V2 controlled demonstration by 3 December 2026, not only requirements documents. The lead developer (Claude) coordinates and implements the remaining repository development. References to Agent 1 in historical documents are kept for provenance, but no separate developer is assumed. Agent 1's existing files are not edited in place: generalization goes behind new, explicitly qualified entry points. |
| 2026-11-29 | **D1 non-convex geometry:** controlled development and qualification of non-convex geometry support for V2 is authorized. The demonstration is not restricted to V1. Ahmed's architectural envelope and the 50 mm projection are not modified. An isolated, explicitly qualified entry point is used where needed to preserve R0 behaviour. **D2 multiple storeys:** authorized; storey identities are preserved, and explicit engineering support relationships are required (support is never inferred from geometric contact alone). **D3 classification:** a rule and data-contract change, not renaming the material in the IFC; C30/37 stays the strength designation and the construction method becomes a separate explicit engineering input. **D4 concrete variant:** C30/37 is supported as a distinct concrete specification; Nandini supplies the hypothetical construction parameters, curing and release conditions, productivity assumptions and catalogue references; missing values are never fabricated and no other grade is silently substituted. |
| 2026-11-29 | **D5:** register the V1 and V2 computational IFC hashes after G2 is resolved and byte-exact reproducibility is verified; registration is not scheduling authorization. **D6:** Ahmed's adapter may run unmodified in an isolated PMI test environment after its source and dependencies are reviewed; teammate files are preserved; verify timezone fields, `capacity_checks`, cost totals, source hashes and approval-state validation; an empty approval list is never engineering approval. **D7:** the offline-derived identity crosswalk is used for the 3 December controlled demonstration; propose link-table v2 with a distinct offline-derived evidence kind; offline-derived identities are never presented as officially verified Speckle identities. **D8:** Ahmed's S4 renderer is the primary integration target for 3 December, subject to acceptance testing; the PMI fallback viewer is the backup; official Speckle viewer integration is a secondary research objective; web access is authorized for official documentation, licensing and technical requirements; no Node.js and no unnecessary dependencies without approval. **D9:** evidence from Ahmed's renderer never satisfies official Speckle viewer verification; a separate PMI renderer verification status is proposed; offline identity mapping, PMI renderer selection and official Speckle viewer selection stay distinct. |
| 2026-11-29 | **D10 demonstration target:** the S4 application with both V1 and V2 and real controlled scheduling outputs, if all qualification gates are met. It should show architectural revision detection, concrete quantity changes, engineering input integration, the CPM baseline, CP-SAT resource-constrained scheduling, linked geometry and Gantt selection, sequence playback, and the V1/V2 programme and cost comparison. If qualification is incomplete, show only the verified capabilities and disclose the limitations. **D11:** no publication of the computational IFC to Speckle at this stage; the original architectural versions are preserved. **D12:** the lead developer proposes and documents a computational geometry tolerance (based on model units, numerical precision and the geometry kernel), with verifier review and negative-control tests before acceptance; it is separate from AP-TOL and is not an engineering approval; bounding boxes stay as the broad phase, and robust solid-intersection validation is investigated for candidate pairs. **D13:** nine-element scheduling execution stays **unauthorized**; the lead will authorize controlled execution separately after geometry qualification, engineering-configuration intake and scheduling-readiness verification. |
| 2026-11-29 | **Implementation plan `defc09a` approved**, with these decisions:<ul><li>**P0:** protect the four core files (`pmi_core/bim/geometry.py`, `pmi_core/adapters/ifc.py`, `pmi_core/construction/classification.py`, `pmi_core/construction/engine.py`), freeze the 3-element reference outputs, and preserve the previous manifest.</li><li>**G-Q1:** 1e-6 m is the proposed computational tolerance, subject to qualification; keep the refusal for declared precision coarser than 1e-4 m and address incompatible source precision explicitly.</li><li>**G-Q2:** new modules under `pmi_core/bim/`.</li><li>**G-Q3/Q4:** basis name approved; OpenCASCADE cross-checks during testing and qualification, including both real S4 models.</li><li>**G-Q5:** small/large overlap split kept, for reporting only.</li><li>**G-Q6/S-Q10:** version-specific contact lists and candidate-pairs tables go to Nandini, labelled as geometric evidence, not structural support.</li><li>**G-Q7:** separate verifier review, with negative controls reproduced.</li><li>**S-Q1:** separate package builder.</li><li>**S-Q2:** keep CR06 and add CR05 routing; AP-CR05 and AP-CR06 stay PENDING.</li><li>**S-Q3:** every element needs an explicit support relationship or a ground/foundation declaration.</li><li>**S-Q4:** dependency events are referred to Nandini; no invented relationships.</li><li>**S-Q5:** catalogue stand-ins are refused; HA-25/HA-30 approval coverage and C30/37 applicability are referred to Nandini and the approval owner.</li><li>**S-Q6:** modules approved.</li><li>**Q7:** qualification only, with no nine-element estimation, CPM or CP-SAT.</li><li>**Q8:** separate V1 and V2 support declarations.</li><li>**P0.3/B4:** the G2 fix, then S4 hash registration, as separate checkpoints.</li></ul>Before implementation, the verifier re-reviews the corrections made after its review. Phases 0–2 proceed subject to verification at each gate. The geometry work must have consistent boundary behaviour, tests at the exact tolerance and ±10 %, dimensionally appropriate linear, area and volume tolerances, stable contact areas, and fail-closed handling of unresolved geometry. Ahmed's geometry, identities, envelope, material designation and net quantities are preserved. D13 stays in force. |
| 2026-11-29 | **Re-scope T04 and T06** against Ahmed's S3/S4 deliverables (identity crosswalk, viewer verification protocol, programmatic viewer capability assessment, S4 app), so as not to duplicate his geometry transformation, identity mapping and visualization work. Investigate the V2 non-convex geometry and the real solid-intersection validation requirements without weakening safeguards. No further implementation until the consolidated verification report for T01–T03 is delivered. |

## Documentation index

- [maintainer_guide.md](maintainer_guide.md): setup, environments, tests, integrity rules and Git workflow.
- [test_baseline.md](test_baseline.md): the accepted regression baseline and the no-regression rule.
- [task_queue.md](task_queue.md): prioritized tasks with owners, acceptance criteria, dependencies and verification.
- [project_reference.md](project_reference.md): confirmed requirements, the architecture as implemented, and the dataset provenance index.
- [line_endings_and_provenance.md](line_endings_and_provenance.md): the CRLF dependency and the option (b) proposal.
- [handover/G2_speckle_frame_line_endings.md](handover/G2_speckle_frame_line_endings.md): G2 handover for Agent 1.
- [speckle_m4_m5_independent_work_plan.md](speckle_m4_m5_independent_work_plan.md): offline M4/M5 plan.

## Open dependencies (blockers)

| ID | Item | Owner | Status (2026-11-29) |
|---|---|---|---|
| G2 | `speckle_frame.ifc` committed bytes do not match the registered hash | Lead developer (originally Agent 1; roles decision 2026-11-29) | Open. Scheduled as P0.3 from the proven handover note. Do not modify the registered hash. |
| G2b | Teammate deliveries committed under `core.autocrlf=true`: 89 working-tree files and 113 blobs differ from Ahmed's ZIPs in line endings only (0 content differences) | Project lead (apply), lead developer (verify) | Proposal `docs/proposals/P0_integrity_line_endings_and_protection.md`: a narrow `-text` `.gitattributes`, byte restoration from the verified ZIPs, and a re-commit. Not applied yet. |
| R0 copy | Line-ending dependence of the registered hashes (see above) | Project lead | Option (a) documented; option (b) awaits verification |
| M3 | Live Speckle receive | Lead developer | Blocked until the lead supplies credentials and identifiers and explicitly authorizes access |
| M4 (live part) | Speckle viewer selection proof | Lead developer | Blocked on M3. The local fallback viewer is the demo path for 3 December 2026. |
| M-A | Overlap convention for Ahmed's model | Ahmed / lead | Architectural approach decided 2026-11-29: Option A (separate, non-overlapping computational IFC representations, hypothetical SLAB > COLUMN > BEAM allocation, original envelope and source models preserved), authorized by the lead for **compatibility testing only**. Computational qualification and scheduling execution are **not** authorized. Open: V2 non-convex column geometry and the requirements for real solid-intersection validation (Ahmed's S4 readiness report). |

Standing constraints: all 88 engineering approvals stay PENDING (75 register rows plus 13 AP-X addendum rows), AP-TOL is unset, and outputs are not eligible for real projects. Teammate B's measurement workstream is closed at computational-verification level. That is not engineering acceptance.

## Session handover

At the end of each working session, update this section.

### 2026-11-30: Phase 0 accepted; start a fresh session for Phase 1

**State.** Branch `development/pmi-autonomous` at the Phase 0 checkpoint (see the commit log). `main` = `origin/main` = `fe42aff`, untouched. The tooling configuration is frozen. P0.1 is active:
- the four core files are protected (`pmi_core/bim/geometry.py`, `adapters/ifc.py`, `construction/classification.py`, `construction/engine.py`);
- the frozen reference is protected (`tests/reference_outputs/**`, `tests/test_reference_three_element_frame.py`);
- the branch safeguard is active;
- subagents are denied approval-required files.

Integrity manifest `8aadedad…` covers 2,212 files; backups are in `outputs/integrity_manifest_history/`. All 88 approvals PENDING, AP-TOL unset, M-A open (Option A for compatibility testing only), real-project eligibility false, **D13 in force: no nine-element estimation or scheduling**.

**Done.**
- **T02** M5 GUID audit and **T03** M4-A link table (verifier PASS).
- **T01** run-book and rehearsal: documentation complete. The lead's manual walkthrough is in progress: M1 PASS, **M2 open**, waiting for the lead to confirm the COL-REBAR row click and the line `04 Jan, 08:00 – 04 Jan, 08:25 CET`. Log: `docs/demo_walkthrough_2026-11-29.md`.
- **T09** (READY FOR IMPLEMENTATION) and **T12** assessments.
- **G2b** teammate byte integrity.
- **P0.1** protection, **P0.2** frozen reference, and the combined manifest.

**Open approvals and blockers.**
- B3b: Nandini's engineering inputs. The request `docs/handover/2026-11-29_Nandini_engineering_decision_request.md` is ready for the lead to forward.
- B3c / D13: nine-element scheduling is not authorized.
- B4: G2 (`speckle_frame.ifc` committed bytes). B6: S4 hash registration after G2.
- B5: Ahmed's manual viewer protocols not run.
- Deferred by the lead: usage proposals E and F (agent `model:` fields; narrowing guard false positives).

**Phase 1 objective** (T09, approved decisions D1 and D12): new modules `pmi_core/bim/geometry_qualified.py` and `pmi_core/bim/solid_intersection.py`, with no edits to the protected core files.
- **Qualified closed-polyhedron volume:** closure, orientation, manifold and single-shell checks; no near-duplicate vertices; non-degenerate triangles; no self-intersection.
- **Intersection:** bbox broad phase, then a narrow phase under the single coincidence rule C (ε_L = 1e-6 m, applied to plane merge, cell split, broad phase, coplanarity and clip box). Classes: DISJOINT / CONTACT_FACE / CONTACT_EDGE_OR_POINT / OVERLAP. τ_V is a reported flag only.
- **Acceptance** (`docs/proposals/T09_geometry_assessment_and_proposal.md` §6–§7):
  - S4 V1 and V2 qualify, with 0 overlaps;
  - the S1 originals are refused, with exactly 20 overlaps each;
  - the controls N1–N11 and M1–M8 behave as specified;
  - §7 item 2a boundary tests at d = ε_L exactly and ±10 %, applied to the achieved d, with the thin-cell fixture ≈ 2.025e-7 m³ classed OVERLAP;
  - OpenCASCADE cross-checks in tests, including both S4 models;
  - verifier notes N2–N4 and NF14–NF16 carried into the tests as acceptance criteria;
  - R0, the 3-element reference (17/17) and the 83/83 baseline unchanged;
  - one independent verifier review.

  Phase 2 (T12) follows the same pattern.

**Approved resource-efficient strategy** (lead, 2026-11-30):
- per-call agent models: Sonnet for routine work, Opus for complex geometry and maths and for critical verification, Haiku for light checks;
- sequential by default;
- one full review per deliverable, plus targeted closure checks for blocking findings only;
- concise reports, with evidence in files;
- fresh sessions at milestones.

**Recommended models.**

| Task | Model |
|---|---|
| Phase 1 geometry core (narrow phase, rule C, self-intersection) | Opus |
| Phase 1 test scaffolding and fixtures | Sonnet |
| Phase 1 verifier review | Opus |
| Phase 2 T12 implementation | Sonnet |
| Phase 2 review | Opus |
| T04′ conformance, T11 proposal, T06′ ADR (web access allowed), T13 intake | Sonnet |
| Status, hash and inventory checks; closure re-checks | Haiku |
| Lead session | Sonnet by default; switch to Opus for the Phase 1 design of rule C and the narrow phase |

**Exact next action.** In a fresh session on `development/pmi-autonomous`:
1. Read this section and the T09 proposal §5.3–§7.
2. Write the Phase 1 tests first: fixtures, controls, and the 2a boundary table.
3. Implement `pmi_core/bim/geometry_qualified.py`, then `solid_intersection.py`.
4. Run the new tests, the reference test and `run_baseline.py`.
5. Request one Opus verifier review.
6. Commit.

### 2026-11-30 (later): Phase 1 implemented

Phase 1 (T09) code and tests are committed locally; see the commit log row. Verifier: CONDITIONAL PASS, V1–V3 closed. The lead re-ran the suites; the verifier's condensed report is `docs/verification/2026-11-30_T09_phase1_geometry_verifier_report.md`. A targeted closure re-check by the independent verifier was not run.

**Open:**
- B6 S4 hash registration (depends on G2) and the S4 qualification report document.
- Phase 2 (T12) not started; T04′, T11, T06′, T13 pending.
- An untracked `workbooks/v3/PMI_S4_Hypothetical_Engineering_Config_v3.xlsx` under the teammate B `speckle_structural_test_01` folder appeared at 09:45 and makes `run_baseline.py` print FAIL (integrity ADDED). Origin unknown; not touched; manifest not re-recorded.
- NF14–NF16 are cited but defined nowhere in the repository (verifier N8).
- Known limits: genus 0, planar faces only; acute tips narrower than ε_L resolve to CONTACT_EDGE_OR_POINT (fail-open by design, exposed as `acute_tip_limit`); no scaling test beyond S4; mutation testing was by code reading only.

### 2026-11-30 (evening): Nandini S4 addendum support package (Claude Code session)

Reconciliation: HEAD and local `main` both at `a483a666`; stash@{0} intact. The nine-file Phase 2 review candidate matches its fingerprints (candidate JSON `16b7f160…`, eight LF hashes). The candidate files and `outputs/pmi_s4_v5_phase2/intake_report.json` (`20f74a9d…`) were read only. A stray untracked repo-root file, whose name is a mistyped worktree command for `PMI-main`, was left untouched.

Deliverable: `docs/handover/nandini_s4_addendum_support/` (generator in `build/`). ZIP: `outputs/nandini_s4_addendum_support/PMI_S4_addendum_support_package_20261130.zip`, SHA-256 `b9c591a9df1972cb9827dd9ffe5f18cabf1127c8a4913b8bcf16ed78c7821bd8`, 23 entries.

Checks:
- Counts: V1 16 interfaces and 16 links; V2 24 interfaces and 20 links, 4 of them stop-end links.
- Contract copies are byte-identical.
- The example validates against the derived JSON Schema; an HA-25 code is refused.
- Importer dry run on a detached copy: 46 ledger changes, base unchanged, 7/7 negative controls refused, 3/3 provenance examples accepted.
- No S4 estimation, duration, cost, CPM or CP-SAT was run (D13).

Findings for the lead:
- **STRIP-F1**: HYP-FORM capacity is a headcount, but production treats one unit as one crew.
- **STRIP-F2**: the `standard_and_bundled` area excludes ADD-COL-PANEL (0.18 m² per column).
- **J-F1**: the eight V2 cap-face interfaces are not bound to a contact plane.
- **C-F1**: catalogue codes are checked by pattern only.
- **O-F1**: there is no restart field; inspection criterion is a production requirement but not a core blocker.

Not committed (awaiting authorization).

| Date | Commit | Files | Summary | Verification |
|---|---|---|---|---|
| 2026-11-30 | `5e6efccf` | 23 files under `docs/handover/nandini_s4_addendum_support/` + this log | S4 engineering addendum support package | 22/22 manifest entries; committed blobs byte-identical to ZIP `b9c591a9…`; documentation only |

### 2026-11-30 (late): corrective candidate 01 (uncommitted)

Codex withheld Phase 2 acceptance; its report is not in the repository. The rejected candidate is preserved byte for byte in `outputs/phase2_rejected_candidate_16b7f160/`.

Implemented:
- **STRIP-F1**: `workforce.py`.
- **STRIP-F2**: `formed_area.py`; the production area now includes the staged column panel.
- **J-F1**: `joint_face_binding.py`; resolved, all 40 interfaces bind.
- **C-F1**: `catalogue_registry.py`; the importer is fail-closed for `/1` and `/2`.
- **O-F1**: response contract `/2` with `restart_policy`, `workforce` and the STRIP catalogue basis; preflight now has `inspection_readiness`.

Documents:
- Supplement 01 for Nandini: ZIP `outputs/nandini_s4_addendum_support/PMI_S4_addendum_supplement_01_20261130.zip`, `20216153…`.
- `docs/proposals/2026-11-30_protected_change_authorization_request.md`.
- `docs/verification/2026-11-30_corrective_candidate_01.md`; candidate JSON `9e36d5cb…`.

Tests:
- Targeted: 111/111.
- Baseline: 83/83.
- Integrity: 2,218/2,218, manifest `b321a33e…`.
- Provenance: 9/9.

Not started:
- Strength and resource-release holds.
- Trusted fixture and approval binding.
- Renderer OPTIMAL gate.
- Phase 1 closure matrix.

R2 was BLOCKED at the time of this entry; see the update below.

### 2026-11-30 (night): intake checks before the next implementation session

- **R2 archive** at `15_S4_Computational_IFC_R2/`:
  - SHA-256 `66ddf316…` matches.
  - 175 entries, no unsafe paths, `testzip` clean.
  - 173/173 internal manifest entries and 173/173 SHA256SUMS lines match.
  - Extracted tree identical to the ZIP.
  - IFC V1 `f142bef8…` and V2 `bb97ad70…` unchanged.
  - Against Nov 29: 107 files unchanged, 23 changed, 45 added, 0 removed.
  - Contact and face registers unchanged; crosswalk identity columns identical.
- **Integrity** now reports `matches manifest: False` solely because of 176 ADDED R2 paths under a protected teammate path. An additive manifest proposal is needed; it is not applied.
- **Nandini drafts** are on Chloe's Desktop, not at `addenda/20261130/`. Hashes:
  - DRAFT `92db0cf3…`
  - DRAFT2 `7d1aecca…`
  - summary `a0760c0b…`

  Read-only importer dry runs accepted both. DRAFT2 makes 246 ledger changes; unconfirmed links V1 16 / V2 16. **Finding JA-F1**: 16 vertical joints are bounded `after = column RELEASE` while the face is still covered by formwork or a stop-end until column STRIP.
- **Corrective candidate 01**: 18/18 fingerprints unchanged.
- **PyG smoke test**: torch 2.15.0+cpu, PyG 2.8.1; SAGEConv forward and backward on CPU OK.
- **Fallback server**: 200, OPTIMAL, 3 elements, 3 packages, 21 activities.

### 2026-11-30 (late night): decisions round, corrective candidate 02 (uncommitted)

- **Nandini copy**: blocked by the guard (deny: teammate-owned deliverable). Chloe to copy them herself; the exact command was supplied.
- **Additive manifest proposal**: 2,218 + 179 = 2,397 entries, proposed SHA-256 `d96353fa…`, not applied. Document: `docs/proposals/2026-11-30_additive_manifest_proposal_R2_nandini.md`.
- **JA-F1 count corrected**: 24 affected records (V1 8, V2 16), not 16. All 40 interfaces now cross-check across seven sources, including the R2 face-contact JSON and the registered IFC geometry.
- **Supplement 01 r1**: `outputs/nandini_s4_addendum_support/PMI_S4_addendum_supplement_01_r1_20261130.zip`, `03baaee4…`. Supplement 01 (`20216153…`) is unchanged.
- **Requests A and B**: revision 2 completed; nothing implemented.
- **Corrective candidate 02**: findings A–E and JA-F1. JSON `1c52b9a0…`, 22 files.
  - Synthetic fixture made byte-deterministic and registered as `51fcf5ce…`.
  - Tests: targeted 122/122, baseline 83/83, provenance 9/9.
  - Integrity: 176 ADDED (R2 arrival), 0 changed, 0 missing.
- **Process deviation**: three candidate-01 files were edited in place before being snapshotted. They were reconstructed byte-exact (18/18 LF hashes match) into `outputs/corrective_candidate_01_9e36d5cb/`.
  - **Rule from now on (Chloe):** before any change to a frozen candidate's files, copy the complete candidate and verify the copy against its fingerprint. Never rely on reconstructing earlier versions by reversing edits.

### 2026-11-30 (night 2): verification handover round

- **Nandini intake**: Chloe copied the three files. Desktop, intake and proposal hashes match. Integrity reports exactly 179 ADDED, equal to `additions.json`, and the proposed manifest's file map equals the current fingerprint.
- **Manifest and constant**: `s4_application.py` is a Candidate 02 file, so the constant update becomes a Candidate 02a one-file delta (`0f64155c…` → `61e55d30…`). The atomic apply-or-restore script `outputs/manifest_proposal_20261130/apply_atomic.py` (`2bbd6096…`) passed its dry run. Procedure: `docs/proposals/2026-11-30_manifest_constant_atomic_update.md`. Not applied.
- **R2 review**: `docs/verification/2026-11-30_R2_intake_review.md`. The app is unchanged. The R2 crosswalk `3e4fc3b9…` is refused by the pinned `CROSSWALK_SHA256` (correct fail-closed behaviour); its identity rows equal Nov 29. Updating to R2 is deferred.
- **Phase 1 closure matrix**: `docs/verification/2026-11-30_Phase1_finding_closure_matrix.md`. Geometry 157/157 + reference 17/17. N6 and N8 (NF14–NF16) remain open.
- **Demo sections A–D**: `docs/handover/2026-12-03_demo_sections.md`. The R0 figure of 14,850 is elapsed minutes (Mon 08:00 → Thu+1wk 15:30), not working time.
- **AI Phase A**: delegated to a research subagent writing only to `research/implementation/ai_track/` and `outputs/ai_track/`.
- **Candidate 02** (`1c52b9a0…`): unchanged during this round.

### 2026-12-01: Nandini Supplement 01 r1 response intake (untimed dry run only)

- **Files**: R1 `3000c3b8…`, R2 `b9229289…`, summary `d346bceff…`; all three are on the Desktop and match. The dated intake folder is guard-denied, so Chloe copies them.
- **R1 as submitted is refused**: `workforce.<V>` lacks `contract_version: pmi-workforce/1`. That is the only correction requested.
- **Merge**: new module `addendum_merge.py` (5 tests) merges DRAFT2 + R1 + R2 with 24 declared supersessions. Merged SHA-256 `63c505f8…`, 340 changes. Links confirmed: V1 16/16, V2 20/20.
- **Joints**: the 24 vertical joints compile to STRIP → preparation → inspection → FORM with no RELEASE substitution and no cycles; access 40/40 pass. Horizontal joints are unchanged and not executable.
- **Crew conflict**: the HYP-FORM capacity conflict (qualified headcount 3 vs 1 available crew) blocks production STRIP. This is a Candidate 03 change.
- **Incremental manifest proposal**: 2,400 entries, `be03668b…`, not applied.
- **Report**: `docs/verification/2026-12-01_Nandini_supplement01_r1_intake.md`.
- **Phase A C01**: frozen `7732aa81…` with a verified snapshot. The stray background shell was stopped; the candidate is unchanged.

### 2026-12-01: ownership release to Codex (Claude Code lead session)

Claude has stopped all modifications. There are no unfinished writes, no running background processes and no active subagents. The working tree is unstaged and uncommitted.

**Released paths:**
- `pmi_core/construction/{production_handoff,engineering_addendum,joint_preparation,multistorey,s4_application,addendum_merge,catalogue_registry,formed_area,joint_access,joint_face_binding,workforce}.py`
- Associated tests: `tests/{test_generalized_production,test_s4_application_integration,test_workforce,test_formed_area,test_joint_face_binding,test_joint_access,test_catalogue_registry,test_addendum_v2,test_addendum_merge}.py`
- Request A: `pmi_core/adapters/ifc4d.py`. Protected: the guard asks and the manifest records it. Not modified.
- Request B: `pmi_core/optimization/{preparation,model,validation}.py`. Not modified.

**Exceptions (frozen or evidence; not for editing):**
- Candidate 02 (`1c52b9a0…`, 22 files), which includes `addendum_merge`-independent versions of several released files. Editing them creates a new candidate.
- Phase A C01 `research/implementation/ai_track_c01/` (`7732aa81…`) and the original `research/implementation/ai_track/`.
- Preserved snapshots under `outputs/` (`phase2_rejected_candidate_16b7f160`, `corrective_candidate_01_9e36d5cb`, `ai_track_frozen_fb8da0e3`, `ai_track_c01_frozen_7732aa81`).

**Not in Candidate 02:** `addendum_merge.py` and `tests/test_addendum_merge.py` are new and uncommitted. The stray root file, 13,681 bytes and SHA-256 `10e2e442…`, is a captured `git diff --stat` and is left in place.

### 2026-12-01: Codex development checkpoint

- Phase A C01 independently failed its official stage authorization checks after 84/84 tests and isolated simulator, graph and bootstrap controls. Both frozen snapshots were preserved. See `outputs/pmi_transfer_20261201/phase_a_c01_independent_review.txt`.
- Candidate 02 was preserved byte-for-byte before edits; all 22 fingerprints and the original inventory match. Candidate 03 with Requests A/B is frozen at `outputs/corrective_candidate_03_f5f832c1` with integrated SHA-256 `f5f832c1324f91bf42047ecffdc3c2208d25fae1c9a171be199a40d2bd2bf578`. Independent Phase 2 acceptance is withheld.
- Targeted tests passed 131/131. Baseline tests passed 83/83, while the baseline verdict failed on manifest integrity. Registered provenance passed 9/9. Both R0 replay resolutions regenerated all six artifacts byte-for-byte and passed the local browser checks.
- Both untimed S4 preflights and D13 refusal were verified. The exact register accounts for 8 V1 and 16 V2 covered interfaces. The unmodified R1 refuses on the two missing workforce contract versions. The isolated structural check retains 16 horizontal RELEASE declarations. The direct renderer proof and approval seam, substantive engineering inputs, Phase 1 N6/N8 and fresh review remain open.
- Active manifest and constant remain `b321a33e?`. Verified the 2,397 and 2,400 proposals. The prior paired apply procedure still pins Candidate 02 application bytes, the protected Request A adapter needs separate registration, and three incremental destinations are absent.
- Demo assets, alternative replay, Phase A diagram and operator notes are in `outputs/dec03_delivery_20261201/`. The progress and Phase B reviews are in `outputs/pmi_transfer_20261201/`. D13 is active, and all 88 approvals remain PENDING.

### 2026-12-01 ? December 3 demo walkthrough and readiness

This entry integrates [Claude's prepared handover](handover/2026-12-01_codex_handover_entry_walkthrough_manifest.md) using the later [manual walkthrough record, revision 2](verification/2026-12-01_manual_walkthrough_acceptance_record.md). Repository check for this entry used `development/pmi-autonomous` at `5e6efccf5e4bf75ccb822b405a26b6743c093f5c`. Demo evidence and formal acceptance are recorded separately.

#### Recorded rehearsal and walkthrough

- **Scripted rehearsal, 6/6 PASS.** The 1 December rehearsal log records Microsoft Edge for Business **158.0.4370.45** and software WebGL. This documentation pass compared the six saved images with the November 29 set and confirmed all six pairs are byte-identical. [Rehearsal log](../outputs/demo_rehearsal/20261201T090855Z/rehearsal_log.json)
- **Recorded regression checkpoint, 83/83 tests PASS, zero skips.** The independent re-review reported a **FAIL** overall baseline verdict on integrity (X1). The November 30 Phase 0 `COMPLETE_BASELINE_PASS` above applies to its recorded checkpoint. This documentation pass did not rerun the suites.
- **Controlled fallback manual walkthrough.** The lead reported HTTP 200, three IFC elements rendered, the hypothetical-use banner, and OPTIMAL **20,295 minutes** with a bound of **20,295**. Clicking **COL-REBAR** selected the linked turquoise column and seven activities. The tooltip read **04 Jan, 08:00?08:25**, with **CET** visible in the simulated-date counter; the scripted trace supplies the time-zone context. Clear selection followed by final playback left all three elements green, no selection and **21 completed**. The fallback `0 active` counter is cropped in the manual screenshot. The **26 dependency links** are data/script-verified; the viewer has no link counter.
- **Authenticated R0 replay, pre-generated, five-minute tick.** The lead confirmed the hypothetical banner, three elements, 88 pending approvals, OPTIMAL **14,850 elapsed minutes** with an equal bound and coincident CPM/CP-SAT dates. The replay ended **14 Jan 2027, 15:30 CET**, all three elements green, **0 active / 21 completed**. The alternate 15-minute replay is **14,880 elapsed minutes**. [Saved replay checks](../outputs/dec03_delivery_20261201/replay_checks.json)
- **Independent verifier findings.** V4 closed on the conditional CPM/CP-SAT comparison line and named evidence. N1 closed on placing the earlier-instance precaution with the prerequisites. N3 closed on documenting the manual walkthrough requirement. The lead accepted those three closures. The verifier did not re-perform the manual walkthrough. [Independent re-review](../research/validation/autonomous_verifier/2026-12-01_T01_runbook_rereview.md)
- **W1/W2.** The actual walkthrough window mode was not reported. The intended presentation mode is Edge InPrivate with the loopback address typed by hand. W2 is in [run-book ?5](demo_runbook_2026-12-03.md#5-failure-recovery): stop when the banner is missing, check the selected application and reference data, and use only a previously validated fallback with its banner visible. Use the saved evidence if recovery fails. The lead accepted existing CET labels in the date counter and information panel. W3?W6 remain deferred unless demo-critical.

#### S4 V1/V2 comparison

The lead visually confirmed all nine rows against the saved untimed comparison. These readiness counts belong to the baseline preflight used for the demo.

| Registered S4 quantity or readiness measure | V1 | V2 |
| --- | ---: | ---: |
| Elements / storeys | 9 / 2 | 9 / 2 |
| Net concrete, m? | 12.320 | 13.510 |
| Combined staged formwork, m? | 80.00 | 85.75 |
| Temporary stop-ends included in formwork, m? | 0.00 | 0.72 |
| Synthetic reinforcement, kg | 990.097171591 | 1007.143202002 |
| Untimed packages | 9 | 9 |
| Core readiness diagnostics | 28 | 28 |
| Unconfirmed dependency links | 16 | 20 |
| Blocked joint interfaces | 16 | 24 |

#### Open gates and current integrity

- **T01 / V3b / M2.** T01 remains open. V3b still needs the actual window mode evidenced and the fallback `0 active` counter read directly or captured uncropped. M2 selection direction, linked column, seven activities and timestamps are confirmed by the lead; formal M2 closure remains the lead's decision. The 26 links and the nine S4 rows have evidence in revision 2.
- **Current read-only integrity check.** The active manifest has **2,218 entries** and SHA-256 `b321a33e82cc261f9f9aef3557e5208a85911cca4f511b7cb495dc4fc3bcbbde`, matching the constant. Integrity is **FAIL** with **179 added** files (176 S4 R2 and three November 30 Nandini files), **one changed** protected adapter (`pmi_core/adapters/ifc4d.py`, recorded `f6565431?`, current `2939b05f?`), and **zero missing**. The old 2,397-entry proposal retains the previous adapter hash and its apply script pins Candidate 02 application bytes. The 2,400-entry proposal adds three files absent at their registered destinations. [Transaction preview](proposals/2026-12-01_manifest_transaction_preview.md)
- **Claude's active scope.** Request A independent review is in progress. T1 is deferred, T2 is the preferred conditional transaction after successful Request A review and explicit execution authorization, and T3 is unauthorized. The 2,400-entry proposal is outside T2. This demo plan uses the existing local paths and saved evidence while the checkpoint is open. The pre-generated R0 replay has no runtime dependency on Request A; the controlled fallback uses three adapter helpers whose bytes were outside the Request A change.
- Candidate 02 remains rejected. Candidate 03 and Requests A/B remain frozen with independent Phase 2 acceptance withheld. D8 acceptance and M3/M4 live activation are open. D13 remains in force, all 88 engineering approvals are PENDING, AP-TOL is unset, and real-project eligibility is false. [December 3 presentation and contingency plan](handover/2026-12-03_demo_preparation.md)

### 2026-12-01 ? Consolidated programme checkpoint

- **Phase A C02** remains frozen at `c656aa3677b4ebcb92a9e6a4ccb12a7e9963bc4017bf49c46f0a9f45bd18b3f5`. The installed files, installed environment and Windows Jobs were checked against the archive. Claude's [independent review](../research/validation/autonomous_verifier/2026-12-01_phaseA_C02_independent_review.md) gives static CONDITIONAL PASS. Independent execution and scope decisions V1?V4 are open. The exact V4 smoke proposal is incompatible with the frozen split gate; the replacement timing-probe proposal and authorized-run procedure are prepared. Project-level rows and epoch history would need separately approved telemetry before the single official run. No official authorization or run was created. [Readiness and conditions](../outputs/dec03_programme_20261201/phase_a_execution_readiness.txt)
- **Request A adapter status (RA-08).** At ownership release the protected adapter was unmodified. Its registered raw hash is `f6565431f1ee5f848c91799e91a818685324d087822cd8be013061bba895e748`. The live, unregistered Candidate 03 change is `2939b05fd05fab607d417ea4dd2d3592128bfea989a4ca0964487afe3f3cb7c5`. It has a [conditional independent verdict](../research/validation/autonomous_verifier/2026-12-01_request_A_independent_review.md) tied to those bytes. The separately frozen correction is `765acd5f3be7e1bfa57f6dc9ebf803798d543ed9295a1c7c7d21ab605de1d4f1`, with adapter `a916cb0d39382328f2cd6ec9b48870bd9dca4b60cc000841714e2f77427a23b9`. It adds receipt-bound semantic revalidation through the installed planning validator and a calendar-interrupted synthetic STRIP round trip. It retains the narrower generalized-flag design. Detached renderer admission and EXPRESS WHERE checks remain outside its evidence. All 26 targeted tests passed. All six R0 artifacts regenerated byte-exact with both adapters. The live protected file and the 24-file Candidate 03 snapshot retain their earlier bytes. [Corrected overlay inventory](../outputs/dec03_programme_20261201/request_a_corrected_765acd5f/inventory.json)
- **Manifest.** Active 2,218-entry state remains 179 added, one changed adapter, zero missing. Two conditional T2 byte previews describe the live and corrected adapter cases, each with a separate prospective constant and integrated fingerprint. The constant-bearing application file is outside the manifest. Neither preview was applied. Unconditional independent acceptance and explicit exact-hash authorization remain necessary. [Read-only reconciliation](../outputs/dec03_programme_20261201/manifest_transaction_reconciliation.json)
- **Engineering and architectural evidence.** Nandini's three originals match on the Desktop and remain absent at the protected destinations. Original R1 needs a separate corrected revision. The 23 targeted checks passed. S5 matches its supplied archive SHA and 51 internal payload hashes; its 14 recorded passes and one deviation remain supplementary. Geometry-only validation independently re-derived 12.320 and 13.510 m? and matched nine IFC identities per version to the R2 crosswalk. [Evidence notes](../outputs/dec03_programme_20261201/s5_and_nandini_evidence.txt)
- **Request B.** All eleven calendar controls passed again. Alternate named calendars work at the optimizer boundary; combined CPM and CP-SAT uses the project calendar. The detached S4 bundle gate remains open. [Calendar and renderer checkpoint](../outputs/dec03_programme_20261201/request_b_and_renderer.txt)
- **December 3. M2 is closed by the project lead under the consolidated programme.** The COL-REBAR observation and times remain in the walkthrough record. V3b stays open pending evidence of the actual Edge window mode and an uncropped fallback `0 active` screenshot. Saved demo assets and rehearsal evidence are preserved. D8 and Phase 2 remain withheld, D13 is active, all 88 approvals are PENDING, and real-project eligibility is false.

### 2026-12-01 - Phase A V4 timing rehearsal for Claude's independent assessment

C02 `c656aa3677b4ebcb92a9e6a4ccb12a7e9963bc4017bf49c46f0a9f45bd18b3f5` matched before and after the rehearsal. The non-official workload completed in 1,595.34 wall seconds with 1,104.66 seconds remaining under the 2,700-second cap. Coverage was 31/31 selection fits, 38/38 final fits and 76/76 prediction passes. Recorded CPU time was 1,764.11 seconds. Peak Job commit plus supervisor private memory was 753,139,712 bytes against 4,294,967,296 bytes. The smoke harness exercised full numerical reporting on separate synthetic families. No official authorization, registry, held-out opening marker or official partition was used.

Claude's handoff contains exact commands, boundary differences, logs and evidence fingerprints. V4 assessment and V1/V2 remain independent. The lead accepted the complete 45-minute wall clock including evaluation. Official authorization is still pending. [V4 handoff](../outputs/phase_a_c02_timing_20261201/CLAUDE_V4_HANDOFF.md) ? [SHA-256 inventory](../outputs/phase_a_c02_timing_20261201/evidence_sha256.json)

### 2026-12-01 — Post-rehearsal execution checkpoint

- **AI research.** Claude's executable closure supersedes the earlier open V1/V2 record. V1 passed 101/101 with zero skipped. V2 refused 29/29 bypass attempts, reproduced both C01 failure controls and exercised real Windows Job stubs at four stages. The completed V4 rehearsal met the measured threshold; formal equivalence remains with Claude. A disposable outer Job probe established a kernel page-aligned cap of 3,999,997,952 bytes and refused a deliberately above-cap allocation under a smaller test limit. Effective Torch intra-op and native compute pools were 1 in the separate probe, with reported inter-op 24. Exact in-child thread equivalence and authorization remain open. No official run or active approvals exist. [Official-readiness packet](../outputs/dec03_programme_20261201/c02_official_readiness.md)
- **Production.** Current Candidate 03 and its archive still match all 24 files. Request A's corrected overlay has a static conditional verdict. The 26/26 and six byte-exact R0 results above are developer evidence (RA-08b). Earlier scripts and evidence have a provenance gap (RA-14) for Claude's fresh execution. RA-13 exact solver timestamp correspondence remains a targeted review question. Request B's recorded 11/11 is developer evidence. The review index records separate fingerprints, review controls and outstanding renderer gates.
- **Evidence.** Nandini's three originals match in outputs/nandini_s4_addendum_support and remain absent under the expected protected paths. Original R1 remains refused pending rev2. Her filed human review matches all 18 screenshot hashes and application IDs. This is one human review. Ahmed's S5 R1 supplement, full sidecar and revised 32-row inventory remain outstanding. M09 remains PASS WITH DEVIATION. Official Speckle internal object IDs are 0/18 and Revit remains NOT TESTED.
- **Integrity.** The current scanner found 180 additions, one changed registered adapter and zero missing registered files, FAIL. Three previously proposed paths were relocated with identical bytes. The separately verified human review CSV accounts for the additional file. The 2,398-entry dry preview binds both adapter choices and paired constant bytes. No change was applied and the recorded baseline and provenance results are historical.
- **Demo.** Use authenticated R0, then the untimed S4 comparison and the independent AI research design. Keep the 20,295-minute controlled fallback separate from the 14,850 elapsed-minute R0 result. M2 is closed. V3b still requires actual window-mode evidence and an uncropped zero-active screenshot. Phase B remains NO-GO. [Review index and operator sequence](handover/2026-12-03_post_rehearsal_review_index.md)

D13 remains active. All 88 approvals are PENDING. D8 and Phase 2 remain withheld.
