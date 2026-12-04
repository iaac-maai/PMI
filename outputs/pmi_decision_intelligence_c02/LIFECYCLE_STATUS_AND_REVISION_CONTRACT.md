# Lifecycle status and revision contract (candidate c02)

Stages are RIBA Plan of Work 2020, 0-7. Everything here except the comparison itself is a **human-declared project record**. Nothing is
measured construction progress, a computed schedule or an engineering approval.

## Stage record

- Fields: planned_start, planned_finish, actual_start, actual_finish, deadline_type (fixed/flexible), open_ended, responsible_role,
  accountable_role, completion_rationale, depends_on, milestones, notes, provenance. Proposed revised dates are separate proposals
  bound to a revision, with a required reason; the original stays and nothing changes until explicit adoption.
- Status: not_started, in_progress, completed, on_hold, awaiting_review, not_applicable. Current (focal) stage is set separately.
- `POST projects/{id}/stages/{n}` body: `fields`, `status`, `note`, `actor`. Only the named stage changes.
- Declaring `completed` through this route needs a completion rationale of at least 3 characters.
- A passed date completes nothing. Changing the current stage completes nothing. Any status may follow any other (it is a declaration).
- Every change appends to the lifecycle and programme logs (`GET lifecycle/history`, `GET programme/history`).

**Limit:** the older bulk `POST lifecycle` route and the "Stage 2 demonstration scenario" button can set stages completed without a
rationale.

## Revision binding

Each revision keeps: IFC SHA-256, parent revision, UTC submission time, RIBA stage at introduction (the declared current stage, else 5,
unless `X-Riba-Stage` is given), change request and rationale where supplied, and actor. Revisions are immutable. The introduction
stage is not moved when the current stage later changes.

## Impact status (independent of completion status)

| status | when |
|---|---|
| Confirmed scope change | Stage 5 (the generated scope differs) and the introduction stage (revision record) |
| Reassessment recommended | an earlier stage with a rule for this kind of change |
| Potential impact | a later stage with a rule for this kind of change |
| No identified impact within current coverage | no rule is triggered; not proof of no impact |
| Unresolved evidence | flag on Stage 5 when the comparison reports unresolved items |
| Deadline conflict | only with evidence: actual finish after planned finish, or a proposed finish after a fixed deadline |

Rule coverage: a storey added or removed triggers stages 1, 2, 3, 4, 6, 7; an element-only change triggers 2, 3, 4. Identical files
trigger nothing. The previous Stage 0 storey rule was removed (no specific evidence supported it). Rules are deterministic developer
drafts, not contractual or verified obligations. No delay, duration or date shift is computed.

## Programme display

- Calendar view: declared planned bars, proposed bars, actual records, revision markers at the introduction date, stage badges,
  responsible/accountable, fit/month/quarter/year/custom scales, full screen (Esc), adjustable 3D/programme split in 4D mode.
  An unfinished actual record is drawn up to today.
- Ordinal view: the generated Stage 5 phases and activities. Untimed; never placed on a calendar axis.
- Dates are plain `YYYY-MM-DD` without time zone. Record timestamps and revision markers use the UTC date, which can differ from the
  local date near midnight.

## Storage migration

New tables (`change_requests`, `change_request_events`, `revision_context`) are created if missing; existing tables are not altered.
Opening an older store therefore adds tables in place. Copy a store before opening it with this candidate if you need the original.
