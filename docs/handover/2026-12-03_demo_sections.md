# December 3 demonstration: four separate evidence sections

The operational path remains [the R0 fallback runbook](2026-12-03_PMI_fallback.md), which is unchanged. Present each section separately. Never carry a figure from one section into another.

## A. Accepted R0 end-to-end scheduling

- **Launch:** `& .\.venv\Scripts\python.exe -B -m research.implementation.stage5_4d.server --tick 5 --port 8765`, then open `http://127.0.0.1:8765/` in Edge. If the port is busy, use `--port 8766`.
- **Expected:** 3 IFC elements, 3 packages, 21 activities, CPM and CP-SAT views, linked Gantt and 3D selection, playback, and the hypothetical-use banner.
- **Proof:** OPTIMAL, `project_makespan_minutes = 14850` = lower bound, complete project. Smoke-tested 2026-11-30 on a spare port: HTTP 200, OPTIMAL, 3 elements, 3 packages, 21 activities.
- **How to state it:** "14,850 elapsed minutes from Monday 4 January 2027 08:00 to Thursday 14 January 2027 15:30 (+01:00). That is about 10.3 calendar days including nights and the weekend, and **not working time**." The tick-15 replay is 14,880 elapsed minutes. CPM equals CP-SAT for this case.
- **Recovery:**
  - port busy: use the other port;
  - server error: stop with Ctrl+C and relaunch;
  - browser issue: hard-reload Edge with WebGL enabled;
  - if the environment fails: show the stored screenshots in `research/implementation/stage5_4d/screenshots/` and say the live run is unavailable.

## B. Actual S4 V1/V2 geometry and quantities (no schedule)

| | V1 | V2 |
|---|---:|---:|
| Elements / storeys | 9 / 2 | 9 / 2 |
| Net concrete, m³ | 12.320 | 13.510 |
| Staged formwork, m² (F-B + column panels + stop-ends) | 80.00 | 85.75 (incl. 0.72 stop-ends) |
| Synthetic reinforcement, kg | 990.097 | 1007.143 |
| Untimed packages | 9 | 9 |
| Joint interfaces (geometric contact, declared joint candidates) | 16 | 24 |

Say explicitly:
- No S4 estimate, duration, cost or schedule exists (D13).
- All approvals are PENDING.
- Manual Speckle verification covers selection, highlighting and application ID (18/18). Official API control is not verified.

## C. Seven-element synthetic generalized planning evidence

- **Results:** 7 packages, 51 activities, OPTIMAL. 3.76 m³ concrete, 700 kg reinforcement, 71 m² FORM and 71 m² STRIP, €1,692.32 synthetic direct cost.
- **Negative controls:** the two-beam-set control is INFEASIBLE, and the corrective negative controls A–E and JA-F1 all refuse.
- **Label:** "registered synthetic test fixture, not S4 and not a real project".
- **Status:** Corrective Candidate 02 is under Codex verification and not accepted.

## D. AI research experiment (only if results exist by then)

- Synthetic simulator labels only.
- State the frozen protocol, its review status, and every result including negative ones.
- No production integration. Not real construction outcomes.
