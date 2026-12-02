# Demo run-book: controlled frame programme (3 December 2026)

Status: prepared 2026-11-29 from a recorded Edge rehearsal. The **local fallback viewer** is the demonstration path. Live Speckle linking (M3/M4) is **not** part of this demo.

Everything shown is a **controlled hypothetical demonstration**. It uses a 3-element synthetic IFC frame, not Ahmed's model and not a real project. All 88 engineering approvals are PENDING, and real-project eligibility is false.

## 1. What the demo shows

A fresh pipeline run on the synthetic IFC4 frame `research/implementation/speckle_milestone/speckle_frame.ifc` (SHA-256 `d06a3a78…`) goes through IFC ingestion, construction work packages, BCCA-based estimation, CPM, CP-SAT and IFC4D. The result is shown in a linked 3D and Gantt view in Microsoft Edge.

## 2. Prerequisites (check the day before)

| Item | Check |
|---|---|
| Windows machine with this working copy | Run from **this** working copy. A fresh clone currently fails the provenance gate because of the open line-ending finding G2 (see `docs/handover/G2_speckle_frame_line_endings.md`). |
| Python environments | `.venv\Scripts\python.exe` and `.venv-planning\Scripts\python.exe` exist |
| Microsoft Edge | Installed at the default path (rehearsed on Edge 158.0.4370.33). **Present from an InPrivate window** (`Ctrl+Shift+N`), as recommended by the project lead after the 2026-11-29 walkthrough. In InPrivate the safety banner was confirmed visible; in a normal window it was missing from one screenshot, and the cause (a cropped capture or an extension) was not isolated. |
| Network | **Not needed.** The viewer is served on `127.0.0.1` only. |
| Manual walkthrough | Sections 3–4 done by hand in a normal Edge window on the demo machine, including the step 6 colour check after Clear selection. Record the date and who did it in `docs/development_handover.md`. Scripted runs use software WebGL, so GPU rendering has not been rehearsed. |
| Earlier viewer instances | **Close every earlier viewer terminal before starting.** On Windows a second server may bind port 8771 without an error, so an old instance could answer instead of the fresh one. If in doubt, start with `--port 8772` and open exactly the address the new terminal prints. |

Rehearse from the repository root:

```powershell
# 1. Accepted milestone tests, including the Edge browser test (expect: Ran 2 tests ... OK)
& .\.venv\Scripts\python.exe -B -m unittest research.implementation.speckle_milestone.test_milestone

# 2. Scripted rehearsal with screenshots (expect: "all 6 rehearsal steps passed", exit 0)
& .\.venv\Scripts\python.exe -B -m research.implementation.speckle_milestone.demo_rehearsal
#    Watch it in a visible window, slowed down:
& .\.venv\Scripts\python.exe -B -m research.implementation.speckle_milestone.demo_rehearsal --headed --slow-mo 600
```

The rehearsal writes six screenshots and `rehearsal_log.json` to `outputs\demo_rehearsal\<UTC timestamp>\`. **Keep the latest folder open on the demo machine as the backup** (see section 5).

## 3. Start the viewer (demo day)

```powershell
& .\.venv\Scripts\python.exe -B -m research.implementation.speckle_milestone.fallback
```

- Each start runs the whole pipeline afresh into a temporary folder and verifies four SHA-256 digests. Allow a few seconds. The viewer refuses to start if any check fails.
- When it prints `Controlled PMI viewer at http://127.0.0.1:8771`, open an **Edge InPrivate window** (`Ctrl+Shift+N`) and **type that exact address into its address bar by hand**: `http://127.0.0.1:8771/`. Before going on, confirm the yellow banner "CONTROLLED HYPOTHETICAL DEMONSTRATION — NOT AUTHORIZED FOR CONSTRUCTION USE." is visible at the top. Do not open it from a chat, e-mail or document link, which may append tracking parameters (such as `?utm_source=…`). The viewer serves only the exact paths and answers 404 to anything with a query string.
- To stop it, press `Ctrl+C` in the terminal.

## 4. Demonstration sequence

Each step was performed in the rehearsal of 2026-11-29 (`outputs\demo_rehearsal\20261129T130930Z\`, all 6 steps PASS). Counts and states (elements, rows, links, pressed buttons, highlighted rows, completion counter) were **asserted**. The screen texts quoted below were **recorded** in `rehearsal_log.json` and checked against the screenshots. Colours are visual only.

| # | Action | What appears | Screenshot |
|---|---|---|---|
| 1 | Open the page | Yellow banner: "CONTROLLED HYPOTHETICAL DEMONSTRATION — NOT AUTHORIZED FOR CONSTRUCTION USE". Title "Controlled frame programme", subtitle "Fresh controlled IFC run · Speckle link pending". Status box with two lines: "Engineering approval pending" and "88 pending · Real-project eligibility false". 3D model with 3 elements (Beam, Column, Slab); Gantt with 3 packages (COL, BEAM, SLAB), 21 activities, 26 dependency links. Header "OPTIMAL · 20,295 min · bound 20,295 min". | `01_loaded.png` |
| 2 | **Activity → element:** select the first Gantt row (COL-REBAR) | The Column is highlighted. Panel: "Column · IfcColumn · 0b56u5pCnRbe33Aez3hi2f · 7 activities", plus the activity's times. | `02_activity_to_element.png` |
| 3 | **Element → activities:** click the **Beam** button under the model. Use the name, not the position. | The Beam is highlighted, and its 7 BEAM activities are highlighted in the Gantt. Panel: "Beam · IfcBeam · 0ZZMJVbznS0AyFF$UNPOM7 · 7 activities". | `03_element_to_activities.png` |
| 4 | Click **CPM** | The Gantt shows the CPM baseline dates. | `04_cpm_mode.png` |
| 5 | Click **CP-SAT** | The Gantt shows the resource-constrained (CP-SAT) schedule. Every start re-solves CP-SAT, and its dates can vary between runs at equal makespan, so the number of activities that move is **not fixed**. In the review run `outputs/t03-bundle`, one activity moved (column FRM-STRIP, 60 minutes later); in rehearsal `20261129T130930Z`, screenshots 03 and 05 show no visible difference. Before speaking, check the comparison line under the CPM/CP-SAT buttons: if it reads "CPM and CP-SAT dates coincide in this controlled run.", say so. Otherwise say "the switch moves at most a few activities here; the makespan is unchanged". The makespan statement holds whenever the header shows "OPTIMAL · 20,295 min · bound 20,295 min". | `05_cpsat_mode.png` |
| 6 | Press **Clear selection**, then drag the **Simulated date** slider to the end (or press Play) | Counters read "0 active · 21 completed" (asserted). Without clearing, the selected element keeps its selection colour (screenshot 06). That all three elements then show the green "All activities completed" colour is **not yet rehearsed**; confirm it in the manual walkthrough. | `06_final_playback.png` (taken without clearing: Beam still selected) |

Use **Clear selection** between steps if needed.

## 5. Failure recovery

| Symptom | Action |
|---|---|
| Browser shows `Error response · 404 · Not Found` | The address contains extra text, most often a query string added by a link (observed in the 2026-11-29 walkthrough: `http://127.0.0.1:8771/?utm_source=chatgpt.com`). Type `http://127.0.0.1:8771/` by hand. The server is fine; do not restart it. |
| The yellow banner "CONTROLLED HYPOTHETICAL DEMONSTRATION — NOT AUTHORIZED FOR CONSTRUCTION USE." is missing | **Stop the demonstration.** Do not present the affected viewer as validated. Check the selected application and reference data. Use the previously validated fallback only if its safety banner is visible. |
| `OSError` / address already in use on start | Port 8771 is taken. Start with `--port 8772` and open that port instead. |
| `Fresh bundle digest mismatch`, `Unexpected viewer provenance or approval status` or `Viewer geometry and schedule links differ` | **Stop. Do not work around it.** This is the integrity gate. Switch to the backup screenshots. Afterwards, compare the registered digests as described in `docs/line_endings_and_provenance.md`. |
| `fresh milestone application run exited with 1`, with `Expected a fresh output and the registered IFC source` | The source IFC bytes do not match the registered hash. This is what a fresh clone currently produces (finding G2). Run from the reviewed working copy, and switch to the backup screenshots. |
| Pipeline error during start (missing interpreter, import error) | Check the two environments in section 2, then switch to the backup screenshots. |
| Edge shows an empty 3D panel | Reload once. If it is still empty, continue with the Gantt and switch to the screenshots for the 3D part. GPU rendering in a normal Edge window was not rehearsed by script; the scripted runs use software WebGL. Do one manual walkthrough on the demo machine. |
| Anything else during the demo | Use the latest `outputs\demo_rehearsal\<timestamp>\` screenshots 01–06, in order. They show the same sequence. |

## 6. What may be said, with evidence

| Claim | Evidence |
|---|---|
| A controlled synthetic IFC4 frame with 3 elements is processed end to end on every start, with hash-checked provenance | `fallback.py` (`workspace()` digest checks); `rehearsal_log.json` provenance; `test_milestone.py` |
| The programme has 3 packages, 21 activities and 26 dependencies | Rehearsal step 1; `test_milestone.py` (21 rows, 26 edges) |
| CPM and CP-SAT both give a 20,295-minute makespan for this fixture; CP-SAT reports OPTIMAL against a bound of 20,295 minutes | Rehearsal log (proof: OPTIMAL, 20,295, bound 20,295); milestone README |
| Selection is linked both ways in the local viewer: activity → element and element → activities, by IFC GlobalId | Rehearsal steps 2–3; `test_milestone.py` |
| Playback runs through all 21 activities | Rehearsal step 6 |
| All 88 engineering approvals are pending, and the outputs are not eligible for real projects | On-screen status box; `fallback.py` refuses any other state |

## 7. What must not be said

- That the viewer is **linked to Speckle** or that Speckle integration works. The live receive (M3) and viewer selection (M4) have not been run; the screen says "Speckle link pending".
- That this is **Ahmed's model** or a real building. It is a 3-element synthetic frame; Ahmed's overlap convention (M-A) is still pending.
- That durations, costs or the schedule are **validated, accurate or approved**. All inputs are hypothetical fixture declarations, and all 88 approvals are pending.
- That "OPTIMAL" means optimal for a real project. It is the solver status for this fixture only.
- That the CPM view shows **the critical path**. In this run the pipeline marks only 1 of 21 activities as CPM-critical (SLAB `FRM-STRIP`); the reason has not been investigated (open observation O-T01-1; one unverified hypothesis is that the weekend gap before the final slab activity gives every predecessor positive float). Show CPM mode only as "the unconstrained baseline dates".
- That playback shows **physical progress**. The screen says "Activity simulation · Physical progress unverified".

## 8. Known presentation limits (non-blocking; recorded finding M9 and rehearsal observations)

- Dates are shown without a year; the schedule runs from 4 to 18 January **2027**. The "CET" label is inherited (finding M9).
- The last date tick is clipped ("18 J") at the default window width.
- The model has no on-model labels; use the Beam, Column and Slab buttons.
