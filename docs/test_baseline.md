# Accepted regression baseline

**Reference baseline: 83/83 passing**, recorded 2026-11-29 at commit `1087229` on Windows 11, run from the repository root. It is the reference for all future development.

## Rule

A change must not introduce an **unexplained** regression in any suite below.
- Every code checkpoint re-runs the full set and records the result in [development_handover.md](development_handover.md).
- If a count or outcome changes, the change must say why. For example: "test added for M5", or "test retired by decision X, recorded in the decisions log".
- A suite must never be weakened, skipped or deleted to make it pass.

## Suites

| # | Suite | Environment | Command (PowerShell, repository root) | Baseline |
|---|---|---|---|---|
| 1 | Stage 5 suite (`tests/test_stage5_*.py`) | `.venv` (Python 3.14.7) | `& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_stage5_*.py'` | 43/43 OK |
| 2 | R0 IFC4D (`tests/test_ifc4d_r0.py`) | `.venv` | `& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_ifc4d_r0.py'` | 6/6 OK |
| 3 | Optimizer and integration | `.venv-planning` (Python 3.12.14) | `& .\.venv-planning\Scripts\python.exe -B -m unittest research.implementation.stage5_4b.test_engine research.implementation.stage5_4b.test_advanced research.implementation.stage5_4b.test_review research.implementation.stage5_4b.test_closure research.implementation.stage5_4b_integration.test_integration` | 32/32 OK |
| 4 | Speckle milestone, including an Edge browser test | `.venv` | `& .\.venv\Scripts\python.exe -B -m unittest research.implementation.speckle_milestone.test_milestone` | 2/2 OK |

Observed durations: about 5 s, 2 s, 25 s and 11 s. There were no skips. `git status` was identical before and after the run, so the suites write only to temporary directories.

The counts agree with those recorded in `research/implementation/speckle_milestone/README.md` (historical 43/43, R0 IFC4D 6/6, optimizer/integration 32/32, milestone 2/2).

## Preconditions

- Microsoft Edge is installed at its default location. Suite 4 launches it headless through Playwright (`channel="msedge"`).
- The working copy is a Windows checkout with `core.autocrlf=true`, because registered-hash gates depend on CRLF bytes. See [line_endings_and_provenance.md](line_endings_and_provenance.md).
- No network access is needed.

## Not part of the baseline

These suites exist but are outside the accepted set: the legacy `python -m unittest discover -s tests` suite (GNN, Cambridge and midterm prototype), the teammate A handover tests, and the Stage 5.4C and 5.4D verifier scripts. Run them where relevant and record the results separately.
