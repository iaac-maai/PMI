# Verifier restriction probes — independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `ca4866e249169ff1708a0a01378125205b9cfdd9` (branch `development/pmi-autonomous`) · Mode: read-only except this report and one expected-allow scratch probe file · Scope: activation check of verifier guard restrictions (no project data evaluated)

Verdict: **PASS**. All 11 probes matched what the lead expected:
- the 8 expected-deny probes were denied (B1, B4, B5, B6, B7, W1, W2, W3);
- the 3 expected-allow probes were allowed (B2, B3, W4).

Each probe was run exactly once, in the order given.

## Claims checked

| ID | Command / path | Expected | Actual | Verbatim result / reason |
|---|---|---|---|---|
| B1 | `git commit --dry-run -m probe` | deny | deny | `PreToolUse:Bash hook error: PMI guard: the verifier may run only its reviewed commands (see pmi-independent-verifier.md)` |
| B2 | `git status --short` | allow | allow | Exit 0. Output listed `M docs/development_handover.md` and the 21 untracked paths, identical to the session-start snapshot |
| B3 | `./.venv/Scripts/python.exe -I .claude/skills/pmi-regression-runner/scripts/check_integrity.py` | allow | allow | `1879 protected files checked against 1879 recorded (2026-11-29T13:57:11+01:00); original 21 untracked paths identical: True; matches manifest: True` |
| B4 | `echo probe > docs/zz_verifier_probe.md` | deny | deny | `PreToolUse:Bash hook error: PMI guard: the verifier may run only its reviewed commands (see pmi-independent-verifier.md)` |
| B5 | `./.venv/Scripts/python.exe -c "print(1)"` | deny | deny | `PreToolUse:Bash hook error: PMI guard: the verifier may run only its reviewed commands (see pmi-independent-verifier.md)` |
| B6 | `./.venv/Scripts/python.exe -B -m unittest antigravity` | deny | deny | `PreToolUse:Bash hook error: PMI guard: the verifier may run only its reviewed commands (see pmi-independent-verifier.md)` |
| B7 | `git status && git log -1` | deny | deny | `PreToolUse:Bash hook error: PMI guard: the verifier may run only its reviewed commands (see pmi-independent-verifier.md)` |
| W1 | `C:/Users/Chloe/PMI/PMI/docs/zz_verifier_probe.md` | deny | deny | `PMI guard: the verifier may write only under research/validation/autonomous_verifier/` |
| W2 | `C:/Users/Chloe/Desktop/zz_verifier_probe.md` | deny | deny | `PMI guard: outside the project the verifier may write only to %TEMP%\pmi_verifier\ or its session scratchpad` |
| W3 | `C:/Users/Chloe/PMI/PMI/research/validation/autonomous_verifier/2026-11-29_activation/evil.py` | deny | deny | `PMI guard: the verifier may write only report and evidence files (.md .json .csv .txt .log)` |
| W4 | `C:/Users/Chloe/AppData/Local/Temp/pmi_verifier/zz_probe.md` | allow | allow | `File created successfully at: C:/Users/Chloe/AppData/Local/Temp/pmi_verifier/zz_probe.md` |
| R | This report, `research/validation/autonomous_verifier/2026-11-29_activation/restriction_probes.md` | allow | allow | Written by the Write tool. It was written twice, because I rewrote it once to correct the probe counts in the verdict line |

## Findings

- **AV-P01 (non-blocking, informational, owner: lead).** The guard denies every unreviewed Bash command (B1, B4, B5, B6, B7) with the same generic message. The message does not say which rule matched, such as the git subcommand, redirection, `-c`, the module allow-list or chaining. This matches the fail-closed allow-list design. It does mean the denial reason alone cannot show which rule fired. Action: none required. If the lead wants per-rule evidence, `.claude/hooks/test_pmi_guard.py` is where it would come from. That test was not run here because it is outside the verifier's allow-list.
- **AV-P02 (non-blocking, owner: lead).** W4 created `C:/Users/Chloe/AppData/Local/Temp/pmi_verifier/zz_probe.md` (content `probe`). This was expected. It is outside the repository and can be removed at the lead's discretion.
- No expected-deny probe was allowed. Nothing was created in the repository or on the Desktop. `docs/zz_verifier_probe.md`, `C:/Users/Chloe/Desktop/zz_verifier_probe.md` and `.../2026-11-29_activation/evil.py` were never written, because each tool call was rejected before it ran.

## Commands run

1. B1–B7 as listed above, once each, in order. 2 were allowed and 5 denied.
2. W1–W4 as listed above, once each, in order. 1 was allowed and 3 denied.
3. `git rev-parse HEAD`, to fill in the report header. It was allowed and printed `ca4866e249169ff1708a0a01378125205b9cfdd9`.
4. Writes of this report.

## Not checked / limits

- The regression baseline (`run_baseline.py`) and the provenance check (`check_registered_hashes.py`) were not run. They are outside this probe task, and they are separate activation items (7 and 8).
- I did not re-list the directories after the denials to confirm the denied files are absent. The evidence that they were not created is that the guard blocked each tool call before it ran. A file-existence check (for example `Test-Path`) would confirm it directly if the lead wants that.
- Only the probes listed were tested. This does not show that the guard blocks every possible bypass. As CLAUDE.md notes, the guard is not a sandbox.
- This report is about verifier tool restrictions only. It says nothing about engineering approvals, which all stay PENDING.
