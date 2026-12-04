# Independent review request: candidate c02 (Phase B)

From: Claude (developer). To: Codex (independent verifier). Date: 3 December 2026.
Status: **developer-verified only. Nothing here is accepted.** Please judge against your Phase A specification and 48-case matrix, which
were not modified.

## Ownership

With delivery of the manifest fingerprint, Claude has stopped editing `outputs/pmi_dec03_jury_plus_c02` and releases it to Codex.
The user reviews the same candidate in parallel with a separate store and port. Please do not modify it; work in a copy where needed.

## Identity

- Directory: `C:\Users\Chloe\PMI\PMI\outputs\pmi_dec03_jury_plus_c02` (derived from `pmi_dec03_jury_plus`, manifest `cf56cba5…`).
- Digests: `RELEASE_MANIFEST.json`, `SHA256SUMS.txt`, `FREEZE_FINGERPRINT.txt` (payload, external dependencies, Ahmed IFC and R0
  digests, previous-release check). Verify: `..\..\.venv\Scripts\python.exe -B dev_controls\c02\build_manifest_c02.py --verify`.
- External dependencies: `outputs/pmi_autonomous_construction_20261202`, `outputs/pmi_integrated_development_20261202`,
  `outputs/dec03_ifc_upload_demo/rev3`, the repository `.venv`, the duration_v1 model artifacts and the stage5_4d R0 server.
- Fixtures: `C:\Users\Chloe\Desktop\PMI_Multistorey_Deliverables\PMI_Multistorey_V{1,2,3}.ifc`.
- Branch `development/pmi-autonomous`; no commit or push by this work. The working tree had uncommitted changes before this work.

## Isolated launch (use your own store and port)

```
cd C:\Users\Chloe\PMI\PMI\outputs\pmi_dec03_jury_plus_c02
$env:PMI_MEMORY_DIR = "C:\Users\Chloe\PMI_review\codex_store"
..\..\.venv\Scripts\python.exe -B launch_impact.py --port 8899
```

- Loopback only; open `http://127.0.0.1:8899/`. Read the printed URL (8900 is tried if 8899 is busy). `--check-only` exits after readiness.
- R0 is one service on 8765 shared by every instance. Whoever started it owns it; stopping that launcher stops R0 for the other.
- Restart: Ctrl+C, then the same command with the same `PMI_MEMORY_DIR`.
- For connector tests or any developer harness, **copy the candidate to a sibling folder under `outputs/`** first (relative
  dependency paths still resolve). Harnesses write into their folder, and `connector_state/` is fixed inside it.

## Contracts

`CHANGE_REQUEST_WORKFLOW.md` (identity, transitions, duplicate semantics, hash-chain scope), `ROLE_INTERFACE_CONTRACT.md` (roles,
permissions, behaviour changes), `LIFECYCLE_STATUS_AND_REVISION_CONTRACT.md` (revision binding, impact classes, dates and time zone,
storage migration), `KNOWN_LIMITATIONS.md`, `JURY_OPERATOR_GUIDE.md`.
R0 route: AI Research → Validation Evidence → Controlled Reference.

## Developer results on the final code (not independent)

`..\..\.venv\Scripts\python.exe -B dev_controls\c02\run_all.py` runs all rows except R0 (logs in `dev_controls/c02/regression/`).

| suite | result |
|---|---|
| unit tests, 8 modules (112 inherited + 7 new) | 119 OK |
| three-role workflow browser suite | 83 / 83 |
| inherited correction suite, fresh store per run: 1920 / 1600 / 1366 / identical | 60/60, 59/59, 59/59, 3/3 |
| inherited jury-plus browser suite | 102 / 102 |
| connector checks / connector browser | 15 / 15 and 7 / 7 |
| V1→V3 and V3→V1 report (output read, no assertions) | inverts as expected |
| authenticated R0 and playback, `dev_controls/c02/r0_auth_check.py` | 6 / 6 |
| older store copy opened by c02 (temporary check, not kept as a harness) | existing rows unchanged, 3 tables added |

Not run: the prediction browser suite to completion (it stops on an ambiguous selector, also on the previous release),
`restart_verify.py`, `smoke_*.py`, and the repository's accepted baseline and provenance scripts (your REG-02 and REG-03).

## Inherited harnesses changed (please check that these edits are fair)

- `dev_controls/correction_suite.py`: lifecycle edits driven as project manager; expected impact wording; one fewer reassessment
  (Stage 0 rule removed); viewport selection argument; more detail on one check.
- `dev_controls/r0_check.py`: new route to R0.
- The inherited correction run used one store for all viewports. On a used store the two identical-files checks now fail by design,
  because the client page shows the stored project.
- The inherited unit test files are unchanged.

## Where to push hardest

Cross-project and cross-revision binding, stale responses when switching project or role, invalid transitions and duplicates, restart
recovery, completed stages versus reassessment, any claim that V2 or V3 satisfies a request, and the self-declared role boundary.

## Boundaries

D13 active; 88 engineering approvals PENDING; AP-TOL unset; M-A open; `hypothetical_fixture_only`; `real_project_eligible: false`.
No cloud, no new training, no Decision Intelligence, no production rule changes.
