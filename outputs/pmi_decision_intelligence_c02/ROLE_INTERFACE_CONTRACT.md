# Role interface contract (candidate c02)

**Role switching is a demonstration of interface modes, not security.** The `X-PMI-Demo-Role` header and actor names are self-declared;
there is no authentication. Anyone who can reach the loopback port can act as any role. Hidden navigation is not access control.

All three roles read and write one SQLite database and IFC store (`project_memory/`, or `PMI_MEMORY_DIR`). No role has its own copy.

## Navigation

| role | home | workspaces |
|---|---|---|
| professional | Model Intelligence | 01 Model, 02 Engineering, 03 Construction, 04 Lifecycle, 05 Memory, 06 AI Research, Assigned requests |
| project_manager | Dashboard | 01 Dashboard, Model, Construction, Lifecycle, Memory |
| client | Your project | Your project |

07 is reserved for Decision Intelligence (not built). Controlled Reference R0 is reached by AI Research → Validation Evidence →
Controlled Reference; its code, data, Gantt and playback are unchanged. A clean browser opened at `#pm` or `#client` takes that role.

## Interfaces

- **Client**: 3D view of the stored model (original, revised, changes, both), element/storey selection, change-request form with
  confirmation, request history and status, revised-proposal review and a further scope decision, declared stages and target dates.
- **Project manager**: overview (current stage, active revision, deadlines), request inbox (authorize, reject, clarify, assign,
  priority, target date), pending decisions and assigned reviews, revision review with per-stage impacts and responsibilities, stage
  records and programme, current-stage control, RACI, revision history.
- **Professional**: assigned-request inbox, 3D location of the element or storey, acknowledge, start, respond, upload a revised IFC
  bound to the request, open the normal comparison.

## Server permissions

| action | professional | project_manager | client |
|---|---|---|---|
| read, set active revision, comment | yes | yes | yes |
| create project, upload revision, compare, propose tasks, RACI, task status | yes | yes | no |
| lifecycle statuses, current stage, programme, stage records | **no (changed in c02)** | yes | no |
| revision_review and review_task decisions | yes | yes | no |
| client_scope decision | no | no | yes |
| submit change request | no | yes | yes |
| change-request events | per `CHANGE_REQUEST_WORKFLOW.md` | | |

There is no engineering-approval route or action.

## Behaviour changes from the previous jury-plus release

1. Lifecycle and programme edits are project-manager only (previously also professional).
2. Once a stored project exists, the client page shows that project, not files only loaded in the professional's browser session.
   With no stored project it still shows the session models.
3. The Controlled Reference tab is no longer in the main navigation.
4. The Construction comparison shows a plain-language report; raw records are under "technical" and export.
5. Stage review wording and rules changed (see `LIFECYCLE_STATUS_AND_REVISION_CONTRACT.md`).
