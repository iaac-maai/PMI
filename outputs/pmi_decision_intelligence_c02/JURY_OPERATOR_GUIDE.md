# Operator guide (candidate c02, 3 December 2026)

## Start

PowerShell, from `C:\Users\Chloe\PMI\PMI\outputs\pmi_dec03_jury_plus_c02`:

```
..\..\.venv\Scripts\python.exe -B launch_impact.py --port 8799
```

Opens an InPrivate Edge window at `http://127.0.0.1:8799/` (use `127.0.0.1`, not `localhost`) and starts the authenticated R0 service
on 8765 if free. If 8799 is occupied, 8800 is tried: **read the printed URL**. `--check-only` verifies readiness and exits.
Stop with Ctrl+C. Fallbacks, unchanged: `outputs/pmi_dec03_jury_plus` and the frozen R1 release.

## Storage

Records persist in `project_memory\` inside the candidate (it starts empty). For an isolated store (rehearsal, review):

```
$env:PMI_MEMORY_DIR = "C:\Temp\pmi_rehearsal_store"      # absolute path, any empty folder
..\..\.venv\Scripts\python.exe -B launch_impact.py --port 8799
```

To restart on the same records: stop with Ctrl+C, then run the same command with the **same** `PMI_MEMORY_DIR` (or leave it unset
both times). `Remove-Item Env:PMI_MEMORY_DIR` returns to the default. To bring over records from the previous release, copy its
`project_memory` folder to a new location and point `PMI_MEMORY_DIR` at the copy; never point two running servers at one store.

## Demonstration path (three roles, one project)

Files: `PMI_Multistorey_V1.ifc`, `_V2.ifc`, `_V3.ifc` (Ahmed).

1. **Project manager** (demo role) → Dashboard: create a project.
2. Professional → Project Memory: register V1.
3. Project manager → Stages & programme: declare Stages 0 and 1 completed (a rationale is required), Stage 2 in progress, set the
   current stage to 2. Type any target dates you want shown; none are assumed.
4. **Client**: choose storey L01, write the change and the reason, submit. Note the confirmation and request ID.
5. Project manager → Request inbox: Authorize (with rationale), then Assign a named professional; priority and target date optional.
6. **Professional** → Assigned requests: locate in 3D, Acknowledge, Start, upload V2 as the revised model, compare, request review.
7. Project manager → Revision review: per-stage impacts and responsibilities; record the review decision.
8. **Client**: compare original and revised, record a decision. Project manager closes the request.
9. Project Lifecycle: revision marker, completed/ongoing summary, full-screen programme (Esc exits), ordinal construction detail.
10. Project Memory: the full activity history.
11. Professional → AI Research → Validation Evidence → Controlled Reference for the authenticated R0.
12. Separate scope-change story: compare V1 with V3 (added storey). Do it in a second project.

Click through steps in order and let each page finish loading. After switching to Project Memory, wait for the page to settle before
choosing a file (a late redraw can clear the chooser).

## What not to say

- Not "validated", "approved", "on schedule" or "delayed". No completion percentages, costs or environmental results exist.
- V2 is a demonstration revision; it is **not** shown to satisfy the first-floor request.
- Roles are a demonstration, not security. "Authorized for professional review" is not engineering approval.
- The MLP was fitted offline on 40 development rows from 39 project IDs (32 fitting, 8 validation); its unit is unverified and it
  never produces dates or stage durations.
