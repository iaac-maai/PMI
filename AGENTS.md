# PMI working rules

- Work only on `development/pmi-autonomous`. Verify the branch, working-tree status and integrity before editing. Preserve all pre-existing unstaged and untracked work. Branch changes, changes to `main`, destructive Git operations, remote operations and pushes are prohibited.
- Require explicit authorized write paths for each implementation task. Check them against the protection policy in `.claude/hooks/pmi_guard.py` and the accepted integrity manifest. Protected files, frozen R0 and reference outputs, datasets, models, teammate and verifier evidence, Claude safeguards and Git hooks are read-only. Automatic manifest recording is prohibited. Any manifest recording requires separate explicit authorization.
- Extend PMI through new or already approved qualified entry points. Use the installed environments and unittest. Dependency installation, credential access, external publication and computational IFC publication are prohibited.
- Keep all 88 engineering approvals PENDING, AP-TOL unset, M-A open, Option A for compatibility testing only, `scope: hypothetical_fixture_only` and `real_project_eligible: false`. D13 prohibits actual nine-element estimation, duration or cost calculations, CPM and CP-SAT.
- Run the applicable targeted tests, frozen reference, integrity, provenance and baseline checks. Report test results and integrity verdicts separately. Record scope and results and obtain independent review before claiming closure.
- Staging and commits require separate user authorization. If authorized, stage named files only and inspect the staged diff. Preserve all unrelated work.
- This file provides working instructions. Enforcement comes from the applicable tooling and verification checks.
