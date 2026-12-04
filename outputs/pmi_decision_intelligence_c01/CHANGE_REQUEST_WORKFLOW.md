# Change-request workflow (candidate c02)

A change request is a project record, separate from engineering approvals. Authorizing one only permits a professional to review it.
No action in this workflow approves an engineering item, changes D13 or accepts a revision. All 88 approvals stay PENDING.

## The original defect and its cause

The client page sent `scope: "client_scope"` with `decision: "request_changes"` or `"defer"`. The server accepts only
`approve_scope_change`, `decline_scope_change` or `defer_scope_change` for that scope (`request_changes` belongs to `revision_review`),
so it answered HTTP 422 and recorded nothing. It was a frontend/backend contract mismatch. Server validation was **not** weakened:
a change request is now its own record type with its own routes, and the client decision list is read from the server's `decision_scopes`.
Reproduction: `dev_controls/repro_client_request.py`; screenshot `dev_controls/c02/before_client_request_error.png`.

## Record

Immutable at submission: `request_id` (`CR-0001-<6 hex>`), project, revision and that revision's IFC SHA-256, target
(`whole_model`, `storey` by name, or `element` by GlobalId, each checked against the exact stored IFC), description (3-2000),
rationale (3-2000), actor, submitting role, timestamp (UTC), RIBA stage at submission (declared current stage, else empty), client token.

Folded from the append-only event list: status, assignee, assignee role, priority, target response date, acknowledged, revised revision.
Each event holds timestamp, actor, demo role, action, from/to status, rationale, data and a SHA-256 chain (`prev_hash`, `entry_hash`).
Database triggers refuse UPDATE and DELETE. The chain shows accidental or naive edits; it is not signed and does not stop someone
with file access from rebuilding it.

## States and transitions

`submitted → awaiting_pm_review → authorized_for_review → assigned → in_progress → revised_model_submitted → awaiting_review → closed`,
with `clarification_requested`, `rejected` and `withdrawn`. `closed`, `rejected` and `withdrawn` are terminal.

| action | role | valid from | result | rationale |
|---|---|---|---|---|
| submit (POST change-requests) | client, project_manager | - | submitted, then awaiting_pm_review | required |
| authorize | project_manager | awaiting_pm_review | authorized_for_review | required |
| reject | project_manager | awaiting_pm_review, clarification_requested, authorized_for_review | rejected | required |
| request_clarification | project_manager | awaiting_pm_review | clarification_requested | required |
| request_clarification | professional | assigned, in_progress | clarification_requested | required |
| provide_clarification | client, project_manager | clarification_requested | status before the question | required |
| withdraw | client | awaiting_pm_review, clarification_requested, authorized_for_review, assigned | withdrawn | required |
| assign | project_manager | authorized_for_review, assigned, in_progress | assigned | optional |
| set_priority | project_manager | any open | unchanged | optional |
| acknowledge | professional | assigned | unchanged | optional |
| start | professional | assigned | in_progress | optional |
| respond | professional | assigned, in_progress, revised_model_submitted, awaiting_review | unchanged | required |
| link_revision | professional | in_progress | revised_model_submitted | optional |
| request_review | professional | revised_model_submitted | awaiting_review | optional |
| client_feedback | client | awaiting_review | unchanged | required |
| return_for_rework | project_manager | revised_model_submitted, awaiting_review | in_progress | required |
| close | project_manager | awaiting_review | closed | required |
| client_decision | client | awaiting_review, closed | unchanged | required |

`client_decision` also appends a `client_scope` decision bound to the revised revision and this request.

## Linking a revised model

`link_revision` is refused (422 `invalid_revision_binding`) unless the revision is later than the requested one, has different bytes,
descends from it, was registered after the request, and was not registered for another request. This checks provenance only. **It does
not check that the model actually does what the request asks.** Ahmed's V2 and V3 are demonstration revisions; neither is claimed to
satisfy a first-floor request.

## Errors and duplicates

- Repeated `client_token`: HTTP 200 with the original request; nothing new recorded.
- Identical open request (same revision, target and description): 409 `duplicate_request`.
- Wrong role: 403 `role_not_permitted`. Wrong status: 409 `invalid_transition`. Unknown action: 422 `invalid_action`.
- Unknown fields: 422 `unknown_field`. Missing text: 422 `invalid_<field>`. Another project's request: 404.
- Upload with `X-Change-Request`: unknown id 404; terminal request 409; bytes identical to the latest revision 409 `duplicate_revision`.

## Routes (under `/api/v1/memory/projects/{project}`)

| method and path | body |
|---|---|
| GET `change-requests`, GET `change-requests/{id}` | - (returns history, `chain_valid`, `valid_actions` for the role) |
| POST `change-requests` | revision_id, target_kind, element_gid, storey_name, description, rationale, actor, client_token |
| POST `change-requests/{id}/events` | action, actor, rationale, assignee, assignee_role, priority, target_date, revision_id, decision |
| POST `revisions` (raw IFC) | headers `X-File-Name`, `X-Change-Request`, `X-Revision-Rationale`, `X-Riba-Stage`, `X-Parent-Revision`, `X-Author` |
| GET `activity` | - (all project records in time order) |

Priorities: low, normal, high, urgent. Dates are `YYYY-MM-DD`. Event timestamps are UTC.

## Known gap

An upload can be tagged to any open request, including one not yet authorized. The tag does not change the request's status;
`link_revision` still requires `in_progress`.
