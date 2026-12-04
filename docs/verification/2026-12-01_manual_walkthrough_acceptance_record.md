# Manual walkthrough acceptance record, 1 December 2026 (verifier condition V3b, M2)

The project lead carried out the walkthrough by hand on the demo machine. This record transcribes the lead's reported observations and screenshots and compares them with existing evidence.

- The lead developer has not marked any check as passed on their own authority and has not reproduced anything in a browser.
- Revision 2 (2026-12-01): adds the lead's R0 and fallback screenshot evidence, the complete S4 table, and the data/script verification of the 26 dependency links.

Boundaries:
- **Scope:** `hypothetical_fixture_only`, real-project eligibility false.
- **Approvals:** all 88 engineering approvals are PENDING and AP-TOL is unset.
- **D13** is in force: no nine-element schedule and no fresh S4 generation was executed.
- **Not approved by this record:** Candidate 02 or 03, D8 and nine-element scheduling.
- **Not human or engineering acceptance:** this record does not constitute either.

Status values:
- **CONFIRMED (lead)**: observed by the lead, consistent with the existing evidence.
- **DATA/SCRIPT-VERIFIED**: verified from data and scripted runs, not counted by hand.
- **OUTSTANDING**: not yet confirmed.

## Environment

| Item | Reported | Evidence comparison | Status |
|---|---|---|---|
| Browser | Microsoft Edge for Business 158.0.4370.45, official build, 64-bit | Equals `edge_version` in the scripted rehearsal `outputs/demo_rehearsal/20261201T090855Z/rehearsal_log.json`. The run-book (§2) still says 158.0.4370.33 (W3, deferred). | CONFIRMED (lead) |
| Window mode **actually used** for this walkthrough (W1) | **Not reported.** There is no evidence of either normal or InPrivate mode for the 1 December walkthrough. | Recorded separately from the intended mode. Neither mode is inferred to have been tested on 1 December. | **OUTSTANDING** |
| **Intended** presentation mode (W1) | InPrivate, with the address typed by hand (run-book §2/§3) | The only mode-specific evidence is from 2026-11-29: the banner was visible in InPrivate; in one normal-window screenshot it was missing (cause not isolated). Run-book §2 still asks for the walkthrough in a normal window. | Documented, not a test result |
| Rendering | Manual run on the demo machine | This is the first manual GPU-rendered pass recorded after the 2026-11-29 M1 pass. The scripted runs use software WebGL. | CONFIRMED (lead) |

## A. Fallback viewer (3-element controlled synthetic frame)

| Check | Lead's observation | Evidence comparison | Status |
|---|---|---|---|
| Server start | Startup PASS; HTTP 200 | Consistent with run-book §3 | CONFIRMED (lead) |
| 3D model | Three IFC elements rendered | Run-book §4 step 1 | CONFIRMED (lead) |
| Proof header | OPTIMAL, 20,295 min, bound 20,295 min (screenshot) | Accepted milestone value 20,295 min | CONFIRMED (lead) |
| Activity → element (M2) | COL-REBAR row selected; linked column highlighted turquoise; seven related activities (screenshot) | Run-book §4 step 2. This resolves the 2026-11-29 open point on the selection direction. | CONFIRMED (lead) |
| COL-REBAR times (M2) | Tooltip "04 Jan, 08:00 – 04 Jan, 08:25" (screenshot) | Matches rehearsal log line 107: `COL-REBAR · Construction · 04 Jan, 08:00 – 04 Jan, 08:25 CET · active`. This resolves the 2026-11-29 open point on timestamps. | CONFIRMED (lead) |
| Time-zone label | "CET" displayed in the simulated date counter (screenshot); absent from the hover tooltip | The counter appends "CET" (`stage5_4d/app.js:161`), as does the information-panel text (`app.js:184`). **Lead decision 2026-12-01:** the existing CET display is accepted. No viewer change is authorized; Stage 5.4D is not modified. | CONFIRMED (lead) |
| Clear selection + final playback (run-book step 6, never rehearsed before) | All three elements green; no element still selected; 21 completed (screenshot) | Closes the step-6 colour check that the run-book marked "not yet rehearsed". Colour is visual only. | CONFIRMED (lead) |
| "0 active" counter | Cropped in the screenshot | Run-book step 6 expects "0 active · 21 completed". The scripted rehearsals assert it, but this has not been confirmed by hand. | **OUTSTANDING** |
| Disclaimer | Hypothetical-use disclaimer visible | Banner requirement (M1, run-book §3) | CONFIRMED (lead) |
| Dependency links (26) | The lead found no numerical link counter in the interface. | See the details below the table. | **DATA/SCRIPT-VERIFIED** (not manually counted) |

### Dependency links: why the count is data/script-verified

- **No counter exists.** The viewer has none:
  - `stage5_4d/index.html` has only the active and completed counters (line 24) and a "Dependency" legend entry (line 40);
  - `app.js:139-145` draws one arrow path (`.edge`) per dependency, with no count displayed.
- **The data holds 26.** Read-only count on 2026-12-01 of `outputs/t03-bundle` (the fallback review bundle): `schedule.json`, `viewer.json` and `round_trip.json` each hold **26** dependencies, all 26 unique predecessor → successor pairs.
- **The tests assert 26.** `research/implementation/speckle_milestone/test_milestone.py`:
  - line 49 asserts 26 schedule dependencies;
  - line 77 asserts 26 rendered `#gantt .edge` elements in Edge.
- **The scripted rehearsals rendered 26.** The check `dependency edges` was observed at 26 = expected 26, PASS, in both `outputs/demo_rehearsal/20261129T130930Z/` and `20261201T090855Z/`.
- **Limits.**
  - Each viewer start re-runs the pipeline; dependencies are structural, but the dates can vary at equal makespan (RD01).
  - The fallback instance the lead used on 1 December was not itself inspected.
  - Per the lead's decision, the viewer is not modified to expose the count.

## B. Authenticated R0 reference replay (pre-generated; 5-minute resolution)

| Check | Lead's observation (screenshot) | Evidence comparison | Status |
|---|---|---|---|
| Server start and rendering | PASS | `outputs/dec03_delivery_20261201/replay_checks.json` | CONFIRMED (lead) |
| Safety banner | Hypothetical-use banner visible | Run-book §3 | CONFIRMED (lead) |
| Approval status | "Engineering approval pending"; 88 pending; real-project eligibility false | Integrity rules | CONFIRMED (lead) |
| Model | Three IFC elements | `R0_packages`: 3 | CONFIRMED (lead) |
| Proof header | OPTIMAL, 14,850 min, bound 14,850 min | `R0_tick_5`: OPTIMAL 14,850 / 14,850. This is **elapsed** minutes, not working time (`docs/handover/2026-12-03_demo_sections.md`). The 15-minute alternate shows 14,880. | CONFIRMED (lead) |
| Final simulated date | 14 Jan, 15:30 CET | Consistent: R0 start Mon 04 Jan 2027 08:00 + 14,850 min (10 d 7 h 30 min) = Thu 14 Jan 15:30. | CONFIRMED (lead) |
| CPM vs CP-SAT | Dates coincide | Comparison text shown by the viewer | CONFIRMED (lead) |
| Final state | 0 active, 21 completed; all three elements green | `R0_browser_completed`: 21 | CONFIRMED (lead) |
| No fresh S4 generation | None executed | D13 respected | CONFIRMED (lead) |

## C. S4 comparison (registered, untimed; documentation only)

Checked against `docs/handover/2026-12-03_PMI_fallback.md` lines 22–32 and `outputs/dec03_delivery_20261201/S4_verified_quantities.csv`. The lead visually confirmed all nine rows.

| Row | V1 → V2 | Status |
|---|---|---|
| Elements / storeys | 9 / 2 → 9 / 2 | CONFIRMED (lead) |
| Net concrete, m³ | 12.320 → 13.510 | CONFIRMED (lead) |
| Combined staged formwork, m² | 80.00 → 85.75 | CONFIRMED (lead) |
| Temporary stop-ends, m² | 0.00 → 0.72 | CONFIRMED (lead) |
| Synthetic reinforcement, kg | 990.097171591 → 1007.143202002 | CONFIRMED (lead) |
| Untimed packages | 9 → 9 | CONFIRMED (lead) |
| Core readiness diagnostics | 28 → 28 | CONFIRMED (lead) |
| Unconfirmed dependency links | 16 → 20 | CONFIRMED (lead) |
| Blocked joint interfaces | 16 → 24 | CONFIRMED (lead) |

These are registered geometric and quantity results, not schedules. Nothing in this section is engineering acceptance.

## Lead decisions recorded 2026-12-01

- Accept the reported closure of V4, N1 and N3.
- V3b and formal M2 closure stay pending the human confirmations below.
- CET: the existing display in the date counter and information panel is accepted. No viewer changes are authorized.
- W1: actual and intended modes are documented separately; neither is inferred.
- W2: accepted. A documentation-only §5 row was added to `docs/demo_runbook_2026-12-03.md`; all other run-book content is unchanged.
- W3–W6 are deferred unless a finding becomes demo-critical.
- Dependency links: no counter exists, so the count is recorded as data/script-verified; the viewer is not modified.

## Outstanding confirmations

1. The window mode actually used (normal or InPrivate), reported with evidence (W1).
2. The fallback "0 active" counter, in an uncropped screenshot or by direct reading.

Current status:
- **M2: CLOSED** (formal closure authorized by the project lead, 2026-12-01). Every element of the check (selection direction, linked element, seven activities, start and finish times) is confirmed by the lead. The demonstration preparation checkpoint is accepted by the lead.
- **V3b:** OPEN until items 1–2 are confirmed.

## Related evidence and status

- **Independent verifier:** the run-book re-review `research/validation/autonomous_verifier/2026-12-01_T01_runbook_rereview.md` gives PASS for V4/N1/N3 only. No independent review of this walkthrough has been run.
- **Manifest transaction preview:** `docs/proposals/2026-12-01_manifest_transaction_preview.md`. Lead decision: T1 deferred, T2 preferred subject to the independent Request A review and explicit execution authorization, T3 not authorized, 2,400 excluded. The manifest and constant are unchanged (`b321a33e…`).
