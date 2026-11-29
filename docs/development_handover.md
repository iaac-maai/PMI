# PMI development handover

A running record of development on the `development/pmi-autonomous` branch: commits, changes, test results and open dependencies. It is ordinary project documentation. Any developer can maintain PMI from it without Claude-specific tooling.

- **Branch:** `development/pmi-autonomous`. It is local only, with no upstream, and was branched from `main` at `72d1f5d` on 2026-11-29.
- **Git rules:** commit only completed, tested and verified changes, staging specific files. No push, merge, force-push or history rewrite without the project lead's approval. Untracked research evidence, credentials, virtual environments and local tool configuration are never committed.

## Commit log

| Date | Commit | Files | Summary | Verification |
|---|---|---|---|---|
| 2026-11-29 | `1087229` | `.gitignore` | Split the merged `~$*/.venv-speckle/` line into `~$*` and `.venv-speckle/` (finding G1). Ignore local Claude Code files (`.claude/`, `CLAUDE.md`, `CLAUDE.local.md`, `.mcp.json`); none were tracked. | `git check-ignore -v` matched each pattern, including nested `CLAUDE.md` and `~$*.xlsx`. The 21 untracked paths were unchanged, and the staged diff was inspected before commit. |

Note: `1087229` carries a `Co-Authored-By` trailer from before attribution was disabled. It was left as is, because removing it would rewrite history.

## Test results

Baseline on 2026-11-29, at `1087229`, Windows 11, run from the repository root:

| Suite | Interpreter | Command | Result |
|---|---|---|---|
| Stage 5 suite | `.venv` | `-B -m unittest discover -s tests -p 'test_stage5_*.py'` | 43/43 OK |
| R0 IFC4D | `.venv` | `-B -m unittest discover -s tests -p 'test_ifc4d_r0.py'` | 6/6 OK |
| Optimizer and integration | `.venv-planning` | `-B -m unittest research.implementation.stage5_4b.test_engine …test_advanced …test_review …test_closure research.implementation.stage5_4b_integration.test_integration` | 32/32 OK |
| Speckle milestone, including Edge | `.venv` | `-B -m unittest research.implementation.speckle_milestone.test_milestone` | 2/2 OK |

Total: 83/83, with no skips. The working-tree status was identical before and after the run. These counts match those recorded in `research/implementation/speckle_milestone/README.md`.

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
| 2026-11-29 | **Roles.** The lead developer role replaces the earlier independent-verifier role. A separate independent verifier subagent reviews the work. Other agents' work and earlier verified results are preserved. |
| 2026-11-29 | **Git.** Local checkpoint commits are allowed for completed, tested and verified work, with specific files staged and the staged diff inspected. No push, merge, force-push, rebase, stash or history rewrite without approval. No Claude attribution in commits. Claude-specific configuration stays local and git-ignored. |
| 2026-11-29 | **G2.** Assigned to Agent 1. Registered hashes, canonical files and authoritative ZIPs are preserved. |
| 2026-11-29 | **Line endings.** Option (a) is documented. Option (b) is prepared for verification and not applied. |
| 2026-11-29 | **Speckle M3.** The lead supplies credentials and identifiers separately. No upload and no external Speckle access until explicitly authorized. Tokens are never stored in tracked files. |
| 2026-11-29 | **Speckle M4/M5.** M5 becomes a separate module with tests; Agent 1's `speckle_identity.py` is not modified without coordination. M4 uses offline components only, and no live integration is claimed. Plan: [speckle_m4_m5_independent_work_plan.md](speckle_m4_m5_independent_work_plan.md). |
| 2026-11-29 | **Demo and dependencies.** The fallback viewer is preserved as the 3 December demo path. Ahmed's overlap convention (M-A) is pending and not invented. The 88 approvals stay PENDING. |
| 2026-11-29 | **Tooling.** No Node.js until the M4 architecture is confirmed. No GitHub MCP. Playwright stays on Edge. |
| 2026-11-29 | **Sequencing.** No application implementation until autonomous permissions, specialized skills and subagents are configured. |

## Documentation index

- [maintainer_guide.md](maintainer_guide.md): setup, environments, tests, integrity rules and Git workflow.
- [line_endings_and_provenance.md](line_endings_and_provenance.md): the CRLF dependency and the option (b) proposal.
- [handover/G2_speckle_frame_line_endings.md](handover/G2_speckle_frame_line_endings.md): G2 handover for Agent 1.
- [speckle_m4_m5_independent_work_plan.md](speckle_m4_m5_independent_work_plan.md): offline M4/M5 plan.

## Open dependencies

| ID | Item | Owner | Status (2026-11-29) |
|---|---|---|---|
| G2 | `speckle_frame.ifc` committed bytes do not match the registered hash | Agent 1 | Open. The handover note is written. Do not modify the registered hash. |
| R0 copy | Line-ending dependence of the registered hashes (see above) | Project lead | Option (a) documented; option (b) awaits verification |
| M5 | Unexpected IFC GUID check | Lead developer | Planned as a separate module. Implementation waits until setup is complete. |
| M3 | Live Speckle receive | Lead developer | Blocked until the lead supplies credentials and identifiers and explicitly authorizes access. No upload or external access before then. |
| M4 | Linked Speckle viewer | Lead developer | Blocked on M3. The local fallback viewer is the demo path for 3 December 2026. |
| M-A | Overlap convention for Ahmed's model | Ahmed / lead | Waiting for his file; no convention assumed |

Standing constraints: all 88 engineering approvals stay PENDING (75 register rows plus 13 AP-X addendum rows), AP-TOL is unset, and outputs are not eligible for real projects. Teammate B's measurement workstream is closed at computational-verification level. That is not engineering acceptance.
