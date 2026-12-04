# PMI December 3 presentation and contingency plan

**Readiness on 1 December 2026.** The local demo sequence and offline assets are ready for the presentation. The project lead's manual completion evidence and formal acceptance gates remain open. The live path is conditional on the expected safety banner and source/proof checks. Rehearsal was reviewed from saved evidence during this documentation pass.

## Three separate demonstrations

| Screen | What to say |
| --- | --- |
| **Controlled fallback viewer** | The controlled three-element synthetic fixture yields **20,295 minutes**, OPTIMAL with an equal bound. It shows local bidirectional IFC-to-Gantt selection and activity playback. |
| **Authenticated R0 replay** | The five-minute pre-generated reference replays **14,850 elapsed minutes**, OPTIMAL with an equal bound. CPM and CP-SAT dates coincide. The approved alternate 15-minute replay is **14,880 elapsed minutes**. |
| **S4 V1/V2 comparison** | Registered IFC geometry, quantities and untimed readiness only. Read the nine-row table below. D13 prohibits estimation and scheduling for the nine-element versions. |

## Presentation sequence

| Beat | Show and say |
| --- | --- |
| 1. Problem | PMI connects identifiable IFC elements, quantities and planning decisions in a traceable controlled workflow. |
| 2. IFC input | Show Beam, Column and Slab in the controlled fixture. Call out the IFC GlobalId shown when an element is selected. |
| 3. Quantities | Explain how quantities are extracted from IFC geometry and form the inputs to the work packages. Save the verified V1/V2 quantities for beat 9. |
| 4. Activities | Reveal the column, beam and slab packages and the 21 activities in the controlled fallback. Use COL-REBAR as the worked example. |
| 5. Dependencies | Point to the predecessor arrows. The controlled fallback's 26 edges are verified by the saved bundle and scripted check. The viewer has no numerical edge counter. |
| 6. Scheduling | Switch from CPM baseline dates to the CP-SAT resource-constrained view. Read the comparison line and use its actual finding. The fallback can yield alternative dates at the same makespan. Separately label the pre-generated R0 replay and its elapsed-minute value. |
| 7. Interactive linking | Click COL-REBAR to highlight the column and its seven activities. Read 04 Jan, 08:00?08:25 with CET in the date counter. Click **Beam** to show the reverse selection. |
| 8. Playback | Clear selection before scrubbing to the end. Show three green elements and 21 completed in the fallback. In the authenticated R0 replay show **0 active / 21 completed** and **14 Jan 2027, 15:30 CET**. Playback represents scheduled activities. |
| 9. Design revisions | Put V1 and V2 side by side. Explain the registered changes in concrete, staged formwork and stop-ends, then show untimed readiness. |
| 10. Limits and next work | Formal D8 and Phase 2 acceptance, unresolved engineering declarations, and live Speckle M3/M4 remain open. REO belongs on the post-demo roadmap once scoped. If asked about AI, show the Phase A design and independent-review status. C02 is frozen pending independent review and official training remains unauthorized. |

| Registered S4 quantity or readiness measure | V1 | V2 |
| --- | ---: | ---: |
| Elements / storeys | 9 / 2 | 9 / 2 |
| Net concrete, m? | 12.320 | 13.510 |
| Combined staged formwork, m? | 80.00 | 85.75 |
| Temporary stop-ends included in formwork, m? | 0.00 | 0.72 |
| Synthetic reinforcement, kg | 990.097171591 | 1007.143202002 |
| Untimed packages | 9 | 9 |
| Core readiness diagnostics | 28 | 28 |
| Unconfirmed dependency links | 16 | 20 |
| Blocked joint interfaces | 16 | 24 |

The recorded S4 table is the saved baseline comparison. The diagnostics count, unconfirmed links and blocked joints describe readiness. All 88 engineering approvals are PENDING, and real-project eligibility is false.

## Start and recovery

Close earlier viewer terminals before launching. Use Microsoft Edge InPrivate and type the exact loopback address from the new terminal by hand. Confirm the application title, proof header and hypothetical-use banner before speaking.

- Controlled fallback from the repository root ? `& .\.venv\Scripts\python.exe -B -m research.implementation.speckle_milestone.fallback`. Default **8771**, alternate `--port 8772`. This route regenerates only the controlled three-element fixture and checks its own pinned files. [Controlled run-book](../demo_runbook_2026-12-03.md)
- Authenticated R0 from the repository root ? `& .\.venv\Scripts\python.exe -B -m research.implementation.stage5_4d.server --tick 5 --port 8765`. Alternate **8766**. Serve the pre-generated run. [R0 launch notes](2026-12-03_PMI_fallback.md)

| Trigger | Decision |
| --- | --- |
| Viewer fails to load | See whether the new terminal printed an address. For HTTP 404, type the exact loopback address with no query string. If the selected application refuses startup or its interpreter is unavailable, use authenticated R0 if it starts and its banner is visible. Otherwise use the saved screenshots and PDF. |
| Port is occupied or an old server may be responding | Close prior viewer terminals with Ctrl+C. Start the intended route on its listed alternate port and type the newly printed address. Read the title, proof and banner from that instance. |
| Safety banner is missing | **Stop the affected live demo.** Check the selected application and reference data. Retest once in a new InPrivate window by typing the printed address. Use a previously validated local fallback only with the banner visible. If it is still missing, use saved captures showing the banner. |
| WebGL renders an empty panel | Reload once. If it persists and the banner and Gantt are readable, use the Gantt live and the saved image for 3D. Otherwise use the offline sequence. |
| Browser may be serving cached content | Open a fresh InPrivate window, type the exact address and recheck title, proof and banner. A hard reload is the next check if needed. Use stored evidence if the result still differs. |
| Live Speckle is unavailable | Continue with the local routes and stored S4 comparison. Live Speckle is outside the planned presentation. |
| Integrity checkpoint remains unresolved | Disclose the current integrity blocker and lead with **pre-generated authenticated R0**, saved fallback captures and the untimed S4 table. If a viewer reports a digest, provenance or approval mismatch, stop that route and use saved evidence. Leave the manifest and protected files to Claude's separate process. |

**Offline order.** Use the [latest controlled rehearsal images](../../outputs/demo_rehearsal/20261201T090855Z/) in order 01?06. Its final image retains a selected element; the lead's later manual observation is the evidence for the green-after-clear check. Then show [R0 linked selection](../../outputs/dec03_delivery_20261201/R0_linked_3D_Gantt.png), [R0 final playback](../../outputs/dec03_delivery_20261201/R0_playback_complete.png) and the [S4 geometry comparison](../../outputs/dec03_delivery_20261201/S4_V1_V2_geometry_and_quantities.png). Keep the [demo PDF](../../outputs/dec03_delivery_20261201/PMI_December_3_demo.pdf) open.

## Proposed task queue corrections

The queue is outside the authorized write scope of this pass. These are proposed edits for its owner.

| Item | Proposed status and wording |
| --- | --- |
| T01 | **In progress.** Documentation and 6/6 scripted rehearsal recorded. V4/N1/N3 independently closed. Manual V3b evidence remains open. M2 is closed by the lead. |
| V3b | **Open.** Record the actual mode with evidence and report the fallback `0 active` counter in an uncropped screenshot. Keep the 26 links as data/script-verified. |
| M2 | **Closed by the project lead, 1 December.** COL-REBAR direction, element, seven activities and timestamps are confirmed. |
| M3 | **Blocked.** Live receive awaits separately provided credentials, pinned IDs and explicit authorization. The offline harness is a separate task. |
| M4 | **Blocked for live selection.** Depends on M3, the hosted-viewer route decision and separate verification. Local linking is demonstrated independently. |
| D8 | **Integration target, acceptance withheld.** Retain Ahmed's S4 renderer as the conditional integration target. The December 3 operational paths are the local controlled fixture or authenticated R0, with S4 untimed comparison. |
| D13 | **Active.** Nine-element estimates, durations, costs and scheduling remain unauthorized. |
| Request A | **Independent review in progress with Claude.** Adapter bytes are frozen with Candidate 03 pending an independent verdict and separate registration. |
| Candidate 02 | **Rejected and preserved.** Retain fingerprint `1c52b9a0?` for historical reference. |
| Candidate 03 | **Frozen, acceptance withheld.** Retain `f5f832c1?`, pending independent outcomes including the detached renderer gap and engineering gates. |
| Manifest registration | **Blocked pending authorization.** Record 179 additions plus the one Request A delta. T1 deferred. Claude is preparing conditional T2. Execution awaits the independent Request A verdict and explicit authorization. T3 unauthorized, 2,400 excluded. |
| REO | **Proposed post-demo roadmap, waiting for scope and authorization.** Ask the lead to confirm boundaries, dependencies and owner before adding implementation tasks. No REO implementation or activation is part of the demo. |

## Readiness and human actions

- **Complete.** Saved rehearsal 6/6 and recorded checkpoint 83/83 test results reviewed, lead observations reconciled against revision 2, V4/N1/N3 decisions referenced, W2 incorporated, and offline assets checked for presence. No fresh browser rehearsal or regression suite was run for this documentation pass.
- **Demo-critical live checks.** The presenter needs an accessible loopback route, correct proof and visible banner. If any check fails, use the saved sequence. Open the PDF, rehearsal images and S4 comparison in advance.
- **Human confirmation.** The lead records the actual Edge window mode with evidence and captures the fallback `0 active` counter. Supply an uncropped screenshot and record the V3b disposition. The project lead has closed M2. The existing scripted assertions and manual R0 counter do not supply that manual fallback confirmation.
- **Non-blocking for the scoped offline demo.** Formal Phase 2 and D8 acceptance, live Speckle, S4 execution, C02 authorization and the integrity transaction. Claude completes the independent Request A review and, if its conditions are met, prepares T2 for explicit authorization. The presenter discloses the unresolved integrity checkpoint if it remains open.
- **Documentation proposals.** Have the queue owner apply the proposed status corrections. If separately released, reconcile the older run-book language on Edge version, walkthrough mode, step-6 colours, G2, and the distinction between the D8 target and the operational demo. Update the older demo sections' Candidate 02 status. This pass records the revised facts in the [development handover](../development_handover.md) and this plan.

Evidence ? [manual walkthrough revision 2](../verification/2026-12-01_manual_walkthrough_acceptance_record.md) ? [independent verifier](../../research/validation/autonomous_verifier/2026-12-01_T01_runbook_rereview.md) ? [manifest transaction preview](../proposals/2026-12-01_manifest_transaction_preview.md).
