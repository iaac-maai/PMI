<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 (T01 condition-closure
re-check), saved verbatim by the lead developer under docs/verification/ (storage approved by the
project lead on 2026-11-29). The lead has not edited the report body. After this report, the lead
applied V4 (step 5 wording, as prescribed in the V4 action) and N1/N3 (moved the "before the demo"
precaution and added the manual-walkthrough row to section 2). Those edits are recorded in
docs/development_handover.md and have not been re-reviewed.
-->

# T01 demo run-book: condition-closure re-check

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `0d60e44e9562aada2d8a1c673e4dd420cd1dea7a` (development/pmi-autonomous) · Mode: read-only. I returned this report as text and wrote no files. · Scope: `hypothetical_fixture_only`, evidence level 1 (synthetic fixture)

**Verdict: still CONDITIONAL PASS. One new documentation condition (V4) remains.**

V1, V2a, V2b, V2c, V3a, R2 and O2 are closed. V3b, the manual walkthrough in a normal GPU Edge window, stays open by design as the lead's action, and the run-book and the task queue both say so. V4 is a one-sentence scoping fix in step 5. Once it is made, the documentation conditions are closed. This is not engineering approval: all 88 approvals stay PENDING, AP-TOL is unset, and M3 and M4 have not been run.

## Artifacts under review

| File | SHA-256 | Change since the first review |
|---|---|---|
| `docs/demo_runbook_2026-12-03.md` (untracked) | `34f91202df604845e04406757b114d8c4d8afe466d323aa9e2d19b6ef70ace47` | edited (was `bfa11993…`) |
| `research/implementation/speckle_milestone/demo_rehearsal.py` | `460a6ba61adddc015e576d8319b11a6c8e878958ef7b8dd1168b80ccb7260a06` | unchanged |
| `research/implementation/speckle_milestone/fallback.py` | `4089a9d0f1e9422c1ed4edc784a0e8f7fed0130b61585df3c8f4f9b3905ddf9e` | unchanged |
| `research/implementation/speckle_milestone/application.py` | `721e526ac3a0b6e5f9e90f4ca57cd835141660315575e45d396cdf321fee833b` | reference only |
| `outputs/demo_rehearsal/20261129T130930Z/rehearsal_log.json` | read again in full | unchanged evidence |

## Claims checked

| Condition | Current run-book text | Evidence | Result |
|---|---|---|---|
| V1 port conflict | New §5 row "Before the demo": close every earlier viewer terminal; on Windows a second server may bind port 8771 without an error; if in doubt, use `--port 8772` and open exactly the address the new terminal prints. The `OSError` row is kept. | Matches my earlier finding (`allow_reuse_address = True`, then `SO_REUSEADDR`). The text says "may", which keeps the inference hedged. Port behaviour was not tested, as instructed. | CLOSED. Minor notes N1 and N2 below. |
| V2a status box | Step 1: "Status box with two lines: 'Engineering approval pending' and '88 pending · Real-project eligibility false'". | Log `header_status` = "Engineering approval pending 88 pending · Real-project eligibility false" (the line break collapses in innerText). This matches my earlier reading of screenshot 01. | CLOSED |
| V2b step 6 green | Step 6: press Clear selection first. Counters "0 active · 21 completed" are marked asserted. "…all three elements then show the green… colour is **not yet rehearsed**; confirm it in the manual walkthrough." The screenshot column says it was taken without clearing, with the Beam still selected. | Log step 06 shows the counters asserted, and identity still "Beam · IfcBeam · …" (no clearing). The run-book does **not** claim green-after-clear as observed. | CLOSED |
| V2c §4 header | "Counts and states (elements, rows, links, pressed buttons, highlighted rows, completion counter) were **asserted**. The screen texts … were **recorded** … Colours are visual only." | Each item maps to a log check: traces 3, buttons 3, rows 21, edges 26, pressed buttons 1, selected rows 1, related rows 7, CPM critical bars 1, active and completed counters. Texts are only in `screen_texts`. | CLOSED |
| V3a §8 heading | "Known presentation limits (non-blocking; recorded finding M9 and rehearsal observations)" | The heading no longer claims "not defects". | CLOSED |
| V3b GPU walkthrough | The §5 empty-3D row says GPU rendering in a normal Edge window was not rehearsed by script and to do one manual walkthrough on the demo machine. Step 6 points to "the manual walkthrough". `docs/task_queue.md:23` lists "a manual walkthrough by the lead" as T01 verification, and T01 is still "in progress". | It is stated and tracked. It is not listed in the §2 day-before checklist (N3). | OPEN by design (lead action) |
| R2 error strings | §5 now quotes `Fresh bundle digest mismatch`, `Unexpected viewer provenance or approval status`, `Viewer geometry and schedule links differ`, and `fresh milestone application run exited with 1` with `Expected a fresh output and the registered IFC source`. | See the R2 detail below. | CLOSED, verbatim |
| O2 / O-T01-1 | §7 calls it an "open observation" and says "one unverified hypothesis…". Task queue T10 exists. | No longer stated as fact. | CLOSED |
| New edits: overclaim scan | Step 5 CP-SAT note | See V4. | ONE SCOPING ISSUE |
| Milestone test | — | `Ran 2 tests in 8.808s OK` | PASS 2/2 |

**R2 detail.** Each quoted string matches the code:

- `fallback.py:22` is `f"Fresh bundle digest mismatch: {file}."`. The run-book quotes the prefix.
- `fallback.py:30` is "Unexpected viewer provenance or approval status."
- `fallback.py:44` is "Viewer geometry and schedule links differ."
- The G2 path starts at `application.py:45`: `ValueError("Expected a fresh output and the registered IFC source.")`. Line 98 passes it to `parser.exit(1, …)`, which writes it to stderr. `pmi_core/application.py:22` then raises `RuntimeError(f"{stage} exited with {returncode}: {stderr…}")` with stage = "fresh milestone application run" (`fallback.py:93`). The combined text is "fresh milestone application run exited with 1: Expected a fresh output and the registered IFC source."

Linking this message to a fresh clone follows from G2: the `-text` LF blob is `b3e61285…`, not `d06a3a78…`. I inferred this and did not reproduce it on a fresh clone.

## Findings

| ID | Severity | Owner | Finding | Action |
|---|---|---|---|---|
| V4 | **Condition** (new, documentation) | Lead | Step 5 says "In the reviewed bundle only one activity moves (column FRM-STRIP, 60 minutes later)" and scripts the spoken line "the switch moves one activity; the makespan is unchanged". (1) "Reviewed bundle" is not identified. The one-activity count comes from my check of `outputs/t03-bundle` (made by the T03 agent), **not** from the rehearsal `20261129T130930Z` named in the §4 header. That rehearsal bundle was not kept. Its log only shows `comparison` = "Switch between the CPM baseline and the resource-constrained schedule.", so at least one activity differed, but the number is unknown. Screenshots 03 and 05 are byte-identical and show no CPM to CP-SAT difference. (2) Every viewer start re-solves CP-SAT, and the run-book itself says dates can vary at equal makespan. On demo day the number of moved activities is therefore not established. If none moves, the page shows "CPM and CP-SAT dates coincide in this controlled run." instead. The "makespan unchanged" half holds for any run that shows "OPTIMAL · 20,295 min · bound 20,295 min" on screen, because CPM is 20,295. | Name the evidence (for example "in the review run `outputs/t03-bundle`, one activity moved…"). Make the spoken line conditional, for example "the switch moves at most a few activities here; the makespan is unchanged", or tell the presenter to check the comparison label and the bars on the day before saying how many moved. Do not change code. |
| V3b | Condition, open by design | Project lead | Manual walkthrough in a normal GPU Edge window on the demo machine, including the step 6 green-after-clear check. | Record it in `docs/development_handover.md` before T01 is marked done. |
| N1 | Non-blocking | Lead | "Before the demo" sits in the "Symptom" column of §5 and is a precaution, not a symptom. | Cosmetic. Optionally move it to §2 or §3. |
| N2 | Non-blocking | Lead | The `--port 8772` fallback has the same silent-bind caveat if a stale 8772 instance exists. "Close every earlier viewer terminal" covers this. The kept `OSError` row is harmless, because an error is still possible, for example against an exclusive-use socket. | None required. |
| N3 | Non-blocking | Lead | The V3b walkthrough is mentioned only in the §5 recovery row and step 6, not in the §2 "check the day before" table. `docs/development_handover.md` has no entry yet for the T01 run-book edits or V3b (Grep for "runbook", "GPU" and "O-T01" returned 0 matches). The T01 verifier-report preamble says those edits "are recorded in docs/development_handover.md". | Add a §2 row "Manual GPU Edge walkthrough done (date, who)" and a handover-log entry for the edits. |

Earlier findings R1 (rehearsal `shutdown()` guard) and R3 (private imports) are unchanged and non-blocking. O1 is now used in step 5; it is superseded by V4 for the wording.

## Scope

- `fallback.py` and `demo_rehearsal.py` are byte-identical to the first review. No code changed for T01.
- The working tree also has staged T02/T03 files (`guid_audit.py`, `test_guid_audit.py`, the M5 handover and two verifier reports). `git diff --stat 0d60e44` also lists `link_table.py`, `test_link_table.py` and `docs/contracts/m4_link_table_contract.md`. These are outside T01 and were not reviewed here.
- I saw no changes to the frozen R0 path, teammate deliverables or validation evidence.

## Commands run

| Command | Result |
|---|---|
| `git rev-parse HEAD` | `0d60e44e…` |
| `git status --short` | T02/T03 files staged; run-book, T01 report and `demo_rehearsal.py` untracked |
| `git diff --stat 0d60e44` | 10 files, all T02/T03 or the task queue; none in T01 code |
| `sha256sum` (run-book, `fallback.py`, `application.py`, `demo_rehearsal.py`) | as in the artifacts table |
| `ls outputs` | `t03-bundle` and `demo_rehearsal` present |
| `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_milestone` | Ran 2, OK (8.808 s) |

I also read the full current run-book, my earlier T01 report, the full `rehearsal_log.json`, all of `fallback.py` and `application.py`, `pmi_core/application.py:18-22` via Grep, `docs/task_queue.md` T01–T03, and Grep results from `docs/development_handover.md`. I did not run the full baseline or the provenance check, as instructed.

## Not checked / limits

- Port-conflict behaviour was not tested; V1 rests on the earlier standard-library reasoning.
- I did not view the screenshots again; I relied on my earlier viewing of 01, 02, 04 and 06 and on the `cmp` of 03 and 05.
- I did not recount moved activities in `outputs/t03-bundle` this time; the figure comes from my earlier O1 check.
- I did not run `demo_rehearsal.py`; it is not on my allow-list.
- The G2 fresh-clone error path is inferred from code, not reproduced on a fresh clone.
