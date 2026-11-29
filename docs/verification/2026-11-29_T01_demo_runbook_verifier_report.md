<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 for task T01,
saved verbatim by the lead developer. The subagent's own Write to
research/validation/autonomous_verifier/2026-11-29_T01_demo_runbook/report.md was refused twice by
the Claude Code harness ("Subagents should return findings as text, not write report files"), and
the local guard reserves that folder for the verifier, so the lead may not write there. The lead has
not edited the report body. The run-book changes made in response to V1–V3 come after this report
and are recorded in docs/development_handover.md.
-->

# T01 demo run-book and fallback rehearsal — independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `26b414ab3fee8d31c067b6c457bfa94e4a7070e6` (development/pmi-autonomous) · Mode: read-only (the report could not be written to disk; returned as text) · Scope: `hypothetical_fixture_only`, evidence level 1 (synthetic fixture)

**Verdict: CONDITIONAL PASS (conditions V1–V3)**

The run-book's substantive claims reproduce. The rehearsal script binds to loopback only, uses the installed Edge, needs no network and does not depend on Claude tooling. Section 7 ("what must not be said") is sound and conservative. The conditions concern wording and recovery accuracy; they do not affect the integrity of any result. This is **not** engineering approval: all 88 approvals remain PENDING, AP-TOL is unset, and M3 and M4 have not been run.

## Artifacts under review

| File | SHA-256 |
|---|---|
| `docs/demo_runbook_2026-12-03.md` (untracked) | `bfa119933a31a09bed75fae0ee8c5fd8d8b430f2d4b7d64a6f05e825ffa6e8a6` |
| `research/implementation/speckle_milestone/demo_rehearsal.py` (untracked) | `460a6ba61adddc015e576d8319b11a6c8e878958ef7b8dd1168b80ccb7260a06` |
| `outputs/demo_rehearsal/20261129T130930Z/rehearsal_log.json` (git-ignored by `.gitignore:10 outputs/`) | `ff4be19705ecb0c3bfbabfeda6bfbfd03af1cdb02b0e49f577cf9357a9e6cb4f` |
| `fallback.py` / `stage5_4d/app.js` / `index.html` (unchanged, for reference) | `4089a9d0…ddf9e` / `d6949858…a1ca36` / `2bdd4568…249392` |

## Claims checked

| # | Claim (run-book section) | Independent evidence | Result |
|---|---|---|---|
| 1 | Follows the existing README commands (§2, §3) | README lines 19–21 (`fallback`, `test_milestone`) are used unchanged. `demo_rehearsal` is added as a new command. | PASS |
| 2 | Milestone test passes | My own run: `Ran 2 tests in 9.719s OK` | PASS 2/2 |
| 3 | Banner text (§4.1) | Log and screenshot 01 read "…NOT AUTHORIZED FOR CONSTRUCTION USE." The run-book drops the final period, which is cosmetic. | PASS |
| 4 | Title "Controlled frame programme" and subtitle "Fresh controlled IFC run · Speckle link pending" | Log `heading`/`origin` match verbatim (`fallback.py` lines 50 and 58) | PASS |
| 5 | Status box "Engineering approval pending · 88 pending · Real-project eligibility false" | Screenshot 01 shows two lines, "Engineering approval pending" and "88 pending · Real-project eligibility false", with no "·" after the first line | MINOR MISMATCH (V2) |
| 6 | "OPTIMAL · 20,295 min · bound 20,295 min" | Log `proof_text_on_page` and screenshot 01 match. t03 `schedule.json` has `proof.status` OPTIMAL, makespan 20295, `lower_bound` 20295, gap 0.0. | PASS verbatim |
| 7 | 3 elements, 3 packages (COL/BEAM/SLAB), 21 activities, 26 links | Log asserts 3 traces, 3 buttons, 21 rows and 26 edges. My count in t03 `viewer.json`: 21 activities, 26 `"relation": "FS"`, 3 packages, 3 GlobalId keys. The package headers are visible in screenshot 01. | PASS |
| 8 | 7 activities per element | t03 `viewer.json`: Beam `0ZZMJVbznS0AyFF$UNPOM7`, Column `0b56u5pCnRbe33Aez3hi2f` and Slab `1VYC9IiFjLyO3arc872xsK` each have 7; the log's related-row count is 7 | PASS |
| 9 | Step 2 panel "Column · IfcColumn · 0b56u5pCnRbe33Aez3hi2f · 7 activities" plus times | Log matches verbatim, with the activity text "COL-REBAR · Construction · 04 Jan, 08:00 – 04 Jan, 08:25 CET · active". Screenshot 02 agrees. The rehearsal pressed Enter; a mouse-click handler also exists (`app.js:128`). | PASS |
| 10 | Step 3 "Beam · IfcBeam · 0ZZMJVbznS0AyFF$UNPOM7 · 7 activities" | Log matches. The rehearsal clicked the first button, which is "Beam", consistent with the run-book's instruction to click by name. | PASS |
| 11 | Steps 4–5 mode switching | CPM: button pressed, 1 critical bar, 21 rows. CP-SAT: button pressed, 0 critical bars, 21 rows. Screenshot 04 shows the red slab FRM-STRIP bar. Screenshots 03 and 05 are byte-identical (`cmp`). | PASS (see O1) |
| 12 | Step 6 "All elements turn green; 0 active · 21 completed" | The counters match verbatim. In screenshot 06 the Beam stays selected-teal because the step 3 selection was never cleared. | PARTIAL (V2) |
| 13 | Only 1 activity is CPM-critical, slab FRM-STRIP (§7) | t03 `viewer.json`: 1 of 21 `cpm_critical: true`, id `5c87c6d4…`, which is FRM-STRIP on the slab GlobalId. `schedule.json` `cpm.critical_activity_ids` holds that one id; `critical_edges` is empty. | PASS |
| 14 | Schedule runs 4–18 January 2027 (§8) | 84 of 84 start/finish values (CPM and CP-SAT) fall between 2027-01-04 and 2027-01-18; nothing outside 2027-01. Earliest start 04 Jan 08:00+01:00, latest finish 18 Jan 10:15+01:00. Hand check: 14 × 1440 + 135 = 20,295. | PASS |
| 15 | CPM and CP-SAT both 20,295 min | `schedule.json`: `cpm.makespan_minutes` 20295 and `proof.project_makespan_minutes` 20295 | PASS |
| 16 | Four digests are verified and the viewer refuses to start on failure (§3) | `fallback.workspace` lines 18–22 check four digests and lines 25–30 check approval status, raising `ValueError`, which `main` does not catch | PASS |
| 17 | Start message and default port 8771 | `fallback.py` lines 88 and 97 | PASS |
| 18 | No network needed | Binds `127.0.0.1`; Plotly is served locally. The 5.4D html/js/css contain no URLs other than the SVG namespace. | PASS |
| 19 | Edge 158.0.4370.33 | Log `edge_version` | PASS |
| 20 | "Each step was performed and asserted" (§4 header) | Counts and states were asserted. Banner, title and status texts were only recorded in `screen_texts`. "Highlighted" and "green" are visual-only. | WORDING (V2) |
| 21 | Port conflict shows `OSError`; recover with `--port 8772` | `--port` exists. But stdlib HTTPServer sets `allow_reuse_address = True` (`Lib/http/server.py:143`), and `socketserver.py:469–470` then sets `SO_REUSEADDR`. On Windows that normally allows a silent second bind. Not tested. | UNSUPPORTED SYMPTOM (V1) |
| 22 | Integrity-gate error strings | Both quoted strings match `fallback.py` lines 22 and 30. Two others are missing: "Viewer geometry and schedule links differ." (line 44), and the G2 fresh-clone failure ("Expected a fresh output and the registered IFC source.", milestone `application.py:45`, raised through `RuntimeError: fresh milestone application run exited with 1`). | PASS, incomplete (R2) |
| 23 | §7 prohibitions | Consistent with the on-screen labels ("Speckle link pending", "Physical progress unverified") and with M3, M4 and M-A | PASS, no overclaim |

**Overclaim scan:** "validated", "live", "Speckle-linked" and "approved" appear only inside prohibitions. "Critical path" is prohibited and "OPTIMAL" is limited to the fixture. "Linked 3D and Gantt view" (§1) refers to local GlobalId linking, which line 3 makes clear. The §8 heading "not defects of the accepted code" overreaches mildly, because M9 is a recorded finding (V3).

## Findings

| ID | Severity | Owner | Finding | Action |
|---|---|---|---|---|
| V1 | Condition | Lead | The §5 port-conflict row expects an `OSError`. Because of Windows `SO_REUSEADDR`, a silent second bind or a stale instance answering on 8771 is the more likely failure. | Reword: close any earlier fallback terminal before the demo; if in doubt, start with `--port 8772` and open the exact URL it prints. Or test two concurrent starts by hand. Do not change `fallback.py`. |
| V2 | Condition | Lead | (a) Status box is two lines with no "·". (b) Step 6: tell the presenter to press Clear selection first, or say "non-selected elements turn green". (c) §4 header: "counts and states asserted; screen texts recorded". | Edit the run-book, then re-quote from the log or re-run the rehearsal. |
| V3 | Condition | Lead | (a) Rename §8 to "Known presentation limits (non-blocking; M9 and observations)". (b) Do the T01 manual walkthrough in a normal GPU Edge window, which has not been rehearsed. | Record the walkthrough in `docs/development_handover.md`. |
| O1 | Observation | Lead | In the t03 bundle, CPM and CP-SAT differ for one activity only: column FRM-STRIP (CPM 05 Jan 09:50–10:40, CP-SAT 10:50–11:40, +60 min). The other 20 coincide, so the visible change on switching is tiny. CP-SAT dates can vary between runs at equal makespan (RD01-type caveat), so this applies to the t03 bundle only. | Optional presenter note: "the switch moves one activity; the makespan is the same". |
| O2 | Observation (hypothesis, not verified) | Lead (O-T01-1) | The slab predecessors finish Friday 15 Jan 2027 at 14:15, and the 135-minute slab FRM-STRIP does not fit before the 16:00 day end seen in the late-finish dates. It therefore starts Monday 18 Jan at 08:00. The weekend gap would give every predecessor positive elapsed float, leaving only that final activity critical. | Investigate under O-T01-1 before any "critical path" wording is used. |
| R1 | Non-blocking | Frontend engineer | If the loopback check raised after `build_server` but before `serve_forever` started, `server.shutdown()` in `finally` would hang. This cannot happen today because `build_server` hard-codes 127.0.0.1. | Optional: call `shutdown()` only if the thread was started. |
| R2 | Non-blocking | Lead | §5 is missing two error strings: the geometry/links mismatch and the G2 fresh-clone failure (see row 22). | Optionally add both. |
| R3 | Non-blocking | Frontend engineer | Imports the private `_read` and `_run` from `pmi_core.application`, the same pattern as `fallback.py`. | Note only. |

## Code review: demo_rehearsal.py

- **Loopback only:** uses `fallback.build_server` (`127.0.0.1`, port 0) and asserts the host. PASS.
- **No changes to `fallback.py` or 5.4D assets:** they are only imported and read; `git diff --stat 26b414a` shows only `docs/task_queue.md`. PASS.
- **Edge:** launched with `channel="msedge"` and the same SwiftShader arguments as `test_milestone`. PASS.
- **Network:** none; the pipeline runs as a local subprocess. PASS.
- **Writes:** only under `outputs/demo_rehearsal/<UTC>/` (git-ignored, `exist_ok=False`) plus a temporary bundle that is deleted afterwards. PASS.
- **Cleanup:** browser, Playwright, server shutdown, thread join (10 s) and `server_close`, each guarded inside `finally`; the log is always written. PASS, apart from R1.
- **Exit codes:** 0 only when exactly 6 steps ran and all passed; 1 otherwise or on any exception. PASS.
- **Maintainer independence:** no Claude, `.claude` or Anthropic references; needs only the standard library, `pmi_core`, the milestone modules and Playwright, all already in `.venv`. PASS.
- **Labels:** `scope: hypothetical_fixture_only`, `real_project_eligible: false`, `live_speckle: false`, and a note that this is not engineering approval. PASS.

## Scope

- **Tracked changes:** only `docs/task_queue.md` (the lead's edit, expected). `docs/development_handover.md` was not modified at review time.
- **Under review:** the run-book and `demo_rehearsal.py`.
- **Noted, not reviewed (T02/T03):** `guid_audit.py`, `test_guid_audit.py`, `test_link_table.py`, `docs/handover/M5_guid_audit_integration_for_agent1.md`. No `docs/contracts/` existed yet.
- **Unchanged:** the frozen R0 path, teammate deliverables and validation evidence.

## Commands run

| Command | Result |
|---|---|
| `git status --short` | as described under Scope |
| `git rev-parse HEAD` | `26b414ab…` |
| `git diff --stat 26b414a` | 1 file, `docs/task_queue.md` (+3/−3) |
| `git check-ignore -v outputs/demo_rehearsal/20261129T130930Z/rehearsal_log.json` | ignored by `.gitignore:10` |
| `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_milestone` | Ran 2, OK |
| `./.venv/Scripts/python.exe -I .claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py` | exit 1: 9/9 working-tree matches; 1 fresh-clone defect, the known G2 (blob `b3e61285`) |
| `sha256sum` on the reviewed files | digests as listed; `speckle_frame.ifc` = `d06a3a78…`, matching run-book §1 |
| `cmp` on screenshots 03 and 05 | identical |
| `cat .venv/pyvenv.cfg`, then Grep of stdlib `socketserver.py` and `http/server.py` | `allow_reuse_address = True` |

I viewed screenshots 01, 02, 04 and 06 and read the full `rehearsal_log.json`. I also read the t03 `viewer.json` (with Grep counts 21 / 1 / 26 / 84 of 84), the CPM and proof sections of `schedule.json`, `fallback.py`, `test_milestone.py`, the README, the `app.js` handlers and the `_run` and raise sites in both application modules. I did not run the full baseline, as you instructed.

## Not checked / limits

- I did not run `demo_rehearsal.py` myself because it is not in my allow-list. The rehearsal evidence is the implementer's run; I cross-checked it against my own `test_milestone` run (same Edge sequence) and the screenshots.
- The rehearsal's own bundle was not kept. I confirmed counts and dates on a different fresh bundle (`outputs/t03-bundle`, made by the T03 agent). Its schedule digest differs from the rehearsal's (`fae4baf…` vs `9a43f5aa…`), which fits per-run fields such as `runtime_seconds`; I did not establish the byte-level cause.
- V1 is inferred from the standard-library source and documented Windows socket behaviour, not tested.
- GPU rendering in a normal Edge window is untested (run-book §5 says so).
- Screenshots 03 and 05 were compared with `cmp` only, not viewed.
- The 83/83 baseline was not run.
