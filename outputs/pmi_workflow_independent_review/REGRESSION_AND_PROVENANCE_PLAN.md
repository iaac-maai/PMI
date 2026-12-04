# Regression and provenance plan

## Intake and isolation

1. Record Claude's explicit release, full candidate path, independently provided manifest/checksum digests, branch and HEAD, Git status and initial listeners. Compare the inventory with the actual tree. Resolve every registered path, verify byte-level SHA-256 for each payload and external dependency, inspect package ZIP member/CRC integrity and list generated state or unexplained extras. Existing service listeners remain under their current ownership.
2. Verify the original Ahmed IFCs, R0 digest and schedule inputs, model and preprocessing artifacts and source repository assumptions. Compare the declared checksum paths to the actual launcher, runtime assets and adapter paths. Permit the existing comparison engine to consume approved input IFC and rule evidence. Independent expected results stay outside its inputs.
3. Use a fresh loopback port and disposable project, connector, upload, export, cache and log paths. Confirm resolved write locations before first launch. Reuse the same isolated storage for the process restart. Use clean independent browser profiles for roles and a second project for isolation cases. Keep credentials and session secrets out of evidence. Preserve the verified R1 fallback and all frozen evidence.
4. Repeat candidate, dependency and fallback fingerprints and Git status after teardown. Record differences with the earliest evidence, including extras. Halt acceptance if the frozen target changes or a required payload cannot be authenticated.

## Test order and gate semantics

Run Phase B using the installed environments. Execute the candidate's inherited suites using its handed-over command list, recording counts, skips and return codes per suite. Inspect the tests' write paths first and redirect optional output to disposable storage. Reuse the [R1 independent commands and procedures](../pmi_dec03_r1_independent_review/VERIFICATION_COMMANDS.md) and [Jury Plus acceptance controls](../pmi_dec03_r1_independent_review/JURY_PLUS_INDEPENDENT_TEST_SPECIFICATION.md) where applicable. Keep observed runtime failures and harness failures separately traceable.

From the repository root, use the official read-only checks and record each exit, stdout and stderr independently.

```powershell
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/check_integrity.py --json
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py --json
& .\.venv\Scripts\python.exe -B -I .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
```

If a protected path prevents the official scripts from completing, record the exact path and error. Verify readable registered paths against their stored worktree digests, retaining unreadable rows as BLOCKED. Run standalone suites when safe. Direct results keep their own verdict and leave the repository integrity and combined baseline gates blocked. The accepted direct controls are 43 Stage 5, six R0 IFC4D, 32 optimizer/integration fixture and two Speckle milestone tests in the documented environments. Also run `tests.test_reference_three_element_frame` in `.venv` as a separate frozen reference control. [Accepted baseline and exact commands](../../docs/test_baseline.md) · [Registered line endings](../../docs/line_endings_and_provenance.md)

## Independent oracles

- Read original Ahmed V1/V2/V3 independently of the candidate. Verify IFC project/storey and element identities, relevant normalized quantities, unit/coverage assumptions, and direction of change for V1→V2, V1→V3, V1→V1 and reverse. Reconcile distinct activity IDs and attribution rows separately. Historical evidence provides anchors, including V1/V2's 327 unique activities and 2,042 attributions in the reviewed R1 result. Recompute from the selected pair and explain discrepancies or changed coverage. [Ahmed comparison controls](../pmi_impact_verification_20261202/INDEPENDENT_VERIFICATION_REPORT.md) · [R1 verified results](../pmi_dec03_r1_independent_review/FINAL_R1_INDEPENDENT_VERIFICATION.md)
- Reuse pinned model fingerprints and independently reconstruct the live forward from the saved model and preprocessing. Match live historical, new manual and original/revised inputs to the request ID, model and descriptor hashes, prediction and trace. Confirm refusal for missing/out-of-domain data, structured HTTP 422 for Sl.no 12, no archived substitute and immediate valid recovery. Verify descriptions of 40 development rows from 39 project IDs, 32 fitting rows and eight validation rows, archived grouped-CV limits and unverified target unit. The live result concerns experimental whole-project duration only.
- Validate the engineering invariant at intake and after the closed loop. D13 stays active, all 88 approvals stay PENDING, AP-TOL is unset, M-A stays open, Option A stays compatibility-only, `scope: hypothetical_fixture_only` and `real_project_eligible: false`. Historical accepted tests use their controlled fixtures. The live workflow may not generate actual nine-element estimation, duration, cost, CPM, CP-SAT, environmental results, measured progress or structural adequacy. Keep controlled R0 evidence and production rules fixed. No RC-1 through RC-9 implementation, no engine access to Nandini's independent expected graph, no model training and no external publication.

## Evidence package

Create `ACCEPTANCE_RESULTS.csv` using the Phase A matrix IDs. Bind records to candidate fingerprint, fixture digest, viewport, role, project, revision, request ID, UTC time and exact action where applicable. Preserve relevant browser and API evidence, read-only record snapshots, launch/shutdown logs and before/after fingerprints under the case paths. Keep negative outcomes and first failures reproducible. Capture normal and expanded Gantt screenshots at each viewport and corresponding real-pointer evidence.

Summarize in `FINAL_WORKFLOW_INDEPENDENT_VERIFICATION.md` and supply `CLIENT_PM_PROFESSIONAL_WORKFLOW_EVIDENCE.md`, `LIFECYCLE_REVISION_VERIFICATION.md`, `PROJECT_MEMORY_PERSISTENCE_REPORT.md`, `RACI_VERIFICATION_REPORT.md`, `REGRESSION_RESULTS.md`, `OPEN_DEFECTS_REGISTER.md` and `VERIFIED_OPERATOR_GUIDE.md`. The open-defect register identifies first failing step, attributable build, impact, severity and recommended correction. Only independently verified operator routes belong in the operator guide.
