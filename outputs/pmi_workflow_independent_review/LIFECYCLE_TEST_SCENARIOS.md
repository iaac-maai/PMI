# Lifecycle and revision-impact scenarios

Use separate disposable projects or clean snapshots for each scenario. Record the actor, event time and timezone, original IFC digests, revision IDs and project ID. Establish lifecycle and programme state through product controls. Capture before/after state and event history, rendered markers and the evidence behind each attribution. Dates below are verifier-declared planning inputs.

## Stage register

Verify the eight numbered stages against the [RIBA Plan of Work 2020 Overview](https://www.riba.org/media/syneeeto/2020ribaplanofworkoverviewpdf.pdf#page=40).

| Stage | Name | Planned start | Planned finish | Deadline |
|---|---|---|---|---|
| 0 | Strategic Definition | 2027-01-04 | 2027-01-29 | Fixed |
| 1 | Preparation and Briefing | 2027-02-01 | 2027-02-26 | Flexible |
| 2 | Concept Design | 2027-03-01 | 2027-04-30 | Fixed |
| 3 | Spatial Coordination | 2027-05-03 | 2027-06-25 | Flexible |
| 4 | Technical Design | 2027-06-28 | 2027-08-27 | Fixed |
| 5 | Manufacturing and Construction | 2027-08-30 | 2027-12-17 | Flexible |
| 6 | Handover | 2027-12-20 | 2028-01-14 | Fixed |
| 7 | Use | 2028-01-17 | 2028-03-31 | Flexible |

Use known test actors separately for Responsible and Accountable. For each stage enter distinct proposed revised dates and verify original and proposed values separately. Exercise Not started, In progress, On hold and Completed using the documented transitions, including direct completion via the PM workspace. Record actual start and completion where supplied, completion rationale, and ordered history. Use a valid historical date range for actual-date cases when the live clock precedes the sample programme. Omit optional actual dates in separate cases and expect them to remain absent. Verify independently with a refresh and a full process restart.

Submit an impossible date (2027-02-30), reversed planned/revised/actual ranges, missing documented required fields, an unsupported status and a disallowed transition using the published state machine. Test past deadlines with a stage still Not started and change the focal stage while preceding stages are incomplete. Expect explicit validation or documented handling, stable history, no inferred completion, and no effect on measured progress or engineering approvals.

## LC-01 · Change during Stage 2

Set 0 and 1 Completed, 2 In progress, and 3–7 Not started. Register Ahmed V1 and introduce genuine V2 while Stage 2 is current. Capture completion records before the upload. Verify V2's immutable Stage 2 binding, introduction timestamp and visible marker. Confirm the record identifies the change at Stage 2 and screens relevant downstream stages. Earlier reassessment needs a reason tied to evidence. Future stages retain their status and dates unless changed through a separate supported declaration.

## LC-02 · Change during Stage 5

Set 0–4 Completed and 5 In progress, leaving 6 and 7 Not started. Register V1 and then V3 at Stage 5. Use the added-storey inventory to check construction implications, any design reassessment and potential handover/use implications. Require evidence or an explicit unresolved status for each assertion. Verify completed design records remain present with their original actual dates and rationale. Keep sequence effects ordinal.

## LC-03 · Identical IFC control

Use two byte-identical copies of V1 under different filenames. Submit the comparison through the supported route even if identical upload deduplication reuses the same revision ID. Compare SHA-256 and independent inventories. Verify zero new architectural or construction revision impacts, and check that any standing engineering limitations are still identified as existing. Record the documented deduplication outcome separately.

## LC-04 · Historical introduction stage

Register V1, then introduce V2 at Stage 2. Capture its revision record and timeline marker. Change the current project stage to Stage 4 and register V3. Compare both revision records and markers after refresh and restart. Expect V2 at Stage 2 and V3 at Stage 4 with their own timestamps. Check that stage edits leave past status events and revision metadata intact.

## LC-05 · Deadline conflict

Save declared programme targets and capture the baseline. Introduce V3 over V1. Inspect the confirmed added geometry, potential impacts, reassessment recommendations, out-of-coverage or unresolved evidence and no-identified-impact classifications. Then use an explicit conflicting proposed date or documented dated dependency against a fixed target, and a nonconflicting case. Require a trace from any asserted deadline conflict to those dated inputs and the affected target. Unknown duration remains unknown. Compare with the untimed graph alone and require no derived numerical delay, date shifts or construction durations.

## LC-06 · Completed and affected

Record a completed design stage with actual completion and rationale, followed by a later revision with an explicit design reassessment reason tied to affected geometry or a declared review decision. Inspect the stage row, detail panel, history and stored state. Expect Completed and Reassessment required to coexist as distinct facts. If the scenario produces no evidence-supported reassessment, preserve that run and use a supported explicitly reasoned reassessment input for the positive case.

## Programme rendering and construction progression

For each viewport, start with the planned and proposed bars, actual-completion and revision markers, responsibility label and impact indicator visible in the appropriate state. Capture ordinary and expanded views. Exercise full-width, full-screen and exit, expand/collapse, 3D/programme resizing, zoom, fit and scale changes. Check stage selection details, the fixed name column and tick labels during scroll. Expand Stage 5 and reconcile its displayed phases with the revision-bound sequence, then operate the 3D progression and check that model state advances and resets. Confirm construction activities with no duration are presented in an ordinal sequence separate from dated programme bars.
