# R1 standby evidence findings

Checked December 2, 2026 on `development/pmi-autonomous` at `02233a8a23c827cbeb79c0740621bc6490f7d703`. Both release manifest hashes still match, as do the 92 registered R1 and 390 registered integrated payloads.

## Six unregistered connector IFC copies

Read-only SHA-256, byte length and IfcProject inspection identified all six files. All six match the bytes recorded at R1 intake.

| Path under R1 `connector_state/` | Bytes | Exact source match |
|---|---:|---|
| `34ad52b9c271f2122ac8f0427967ba09/baseline.ifc` | 155,465 | Ahmed multistorey V1 |
| `987cba206389caa937f8a31fcfcf96e5/baseline.ifc` | 155,465 | Ahmed multistorey V1 |
| `987cba206389caa937f8a31fcfcf96e5/REV-0001.ifc` | 155,188 | Ahmed multistorey V2 |
| `987cba206389caa937f8a31fcfcf96e5/REV-0002.ifc` | 202,506 | Ahmed multistorey V3 |
| `dc6ae0ba9ce66baafb11de0d6780ac53/baseline.ifc` | 155,465 | Ahmed multistorey V1 |
| `dc6ae0ba9ce66baafb11de0d6780ac53/REV-0001.ifc` | 2,380,763 | Repository `models/original.ifc`, SHA-256 `b347a2c8aa8fff6db896a4417a9c50c22ac0ccd7c5cfc22b99b8d29336c606ed` |

The five Ahmed copies share IfcProject GlobalId `2ZNw8w_GnVm8N0kL3M7ITZ`. The sixth has GlobalId `1xS3BCk291UvhgP2a6eflL`. The three directory patterns and their UTC modification timestamps on December 2 at 13:24:57–13:25:02 are consistent with the bundled baseline-only check, the different-project rejection test and the V1→V2→V3 browser connector test. The developer records reviewed do not tie these generated keys to an operator. The original source identity of each file is verified. Attribution to a specific test run remains an inference.

The R1 freeze builder explicitly skips `connector_state/`, while the generated manifest's `excluded` list omits that directory. The copies are runtime artifacts outside the 92 registered payloads. The R1 connector saves submitted bytes before background project-identity validation, so the presence of the mismatched file cannot establish that it was accepted or made active. Project and operation indexes in R1 are in memory. Leftover IFCs establish on-disk retention of raw bytes only. They provide no evidence of recoverable project history across restart.

[Original intake inventory with full digests](release_fingerprints.json) · [Independent connector rejection and active-revision evidence](connector_verification.json)

## Three registered provenance mismatches

The authorized provenance checker returned **6/9 worktree matches**, with no worktree digest for the three paths below. The checker reported zero fresh-clone defects under the registered Windows CRLF checkout rules.

| Path under `research/implementation/stage5_4c/` | Registered worktree SHA-256 | Current worktree |
|---|---|---|
| `scheduled.ifc` | `c50a585e4b88fedeea1ef11d6af67d504bcda24f63d33779c891c05c22d487b1` | Unavailable |
| `viewer.json` | `7714a97804333d26e962d39d26448418437e00c521b496c3d4b7f5d1d8b7c93d` | Unavailable |
| `round_trip.json` | `dff6b2138c09ef92d7373f019a388212a6f979d7f171ba15cac5502e9af88fc4` | Unavailable |

Both the authorized integrity check and combined baseline command exited 1 at `closure_report.md` with `PermissionError [Errno 13]`. A scoped Git diff also returned permission denied for `closure_report.md`, `field_mapping.csv`, `implementation_report.md`, `round_trip.json`, `scheduled.ifc`, `test_results.md` and `viewer.json`. Git's status lists these seven tracked paths as deleted while read attempts are denied. Their current worktree bytes and the cause of the access failure remain unverified.

The earlier direct baseline (83/83), frozen reference (17/17) and R1 candidate (64/64) tests remain separate passing results. The accepted manifest and protected evidence were preserved.

```powershell
& ./.venv/Scripts/python.exe -B .claude/skills/pmi-regression-runner/scripts/check_integrity.py --json
& ./.venv/Scripts/python.exe -B .claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
& ./.venv/Scripts/python.exe -B .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py --json
git --no-optional-locks diff --name-status -- research/implementation/stage5_4c
```

[Captured authorization and provenance checks](authorized_integrity_checks.log) · [Direct baseline log](baseline_direct.log)
