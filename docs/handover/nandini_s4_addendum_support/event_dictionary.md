# Event dictionary for the S4 addendum response

Source: `pmi_core/construction/engineering_input.py` (`EVENTS`, `DEPENDENCY_PREDECESSORS`, `DEPENDENCY_SUCCESSORS`), `joint_preparation.py` (`AFTER_EVENTS`, `BEFORE_EVENTS`) and `production_handoff.py` (`EVENTS`, hold activities) at base commit `a483a666` with the review candidate files fingerprinted in `README.md`. Event strings are case-sensitive.

## Element events

Each element (C01–C04, B01–B04, S01) is one construction package under the declared staged-pour strategy. Its events are:

| Event string | What it represents in the executable model | Duration type | Resources |
|---|---|---|---|
| `FORM` | Productive activity: formwork installation (standard area plus any bundled stop-end area). | Productive, estimated from quantity and catalogue | HYP-FORM crew, formwork set |
| `REBAR` | Productive activity: reinforcement fixing. | Productive | HYP-REBAR crew |
| `INSPECTION` | Inspection activity between FORM/REBAR and POUR (hold `<element>-inspection`, `after_event FORM`, `before_event POUR`). | Inspection hours (production path requires `hours_basis = inspector_working_time`) | None declared |
| `POUR` | Productive activity: concrete placement (`place` operation). | Productive | HYP-CONC crew, vibrator, ready-mix supply |
| `CURE` | Elapsed hold after POUR (24 h software-test PLACEHOLDER). | Elapsed time, no labour | None |
| `RELEASE` | Zero-duration milestone: the element is hypothetically able to carry the next supported activity. It is not work and not stripping. | Milestone (0) after the release hold (24 h columns, 168 h beam/slab soffit, PLACEHOLDER) | None |
| `STRIP` | Productive activity: physical removal of the element's formwork, and in V2 columns the bundled temporary stop-end. It frees the formwork set. | Productive; needs explicit hours **or** productivity | HYP-FORM crew |

Intra-element order: `FORM → POUR → RELEASE → STRIP` (columns: REBAR before FORM; beams and slab: FORM before REBAR). `RELEASE` and `STRIP` stay distinct: RELEASE elapsed time is never labour and never physical stripping.

## Which strings you may write, and where

| Response location | Field | Accepted strings | Meaning |
|---|---|---|---|
| `links.<V>[]` / `link_rules[].targets` | `predecessor_event` | Exactly as recorded in the candidate: `RELEASE` or `STRIP` | **Finish** of that activity or milestone |
| same | `successor_event` | Exactly as recorded: `FORM` or `STRIP` | **Start** of that activity |
| `joints.<V>[].fields.dependencies.after.event` | — | `POUR`, `RELEASE`, `STRIP` | Finish of the earlier-cast element's event, before joint preparation starts |
| `joints.<V>[].fields.dependencies.before.event` | — | `FORM`, `POUR` | Start of the later-cast (owner) element's event, after joint inspection finishes |
| `element_declarations[].fields.inspection` | — | (no event string) | Applies to the existing `<element>-inspection` hold (FORM → POUR) |
| `element_declarations[].fields.strip` | — | (no event string) | Applies to the existing `<element>-strip` hold (RELEASE → STRIP) |

Links cannot be created by the response. The importer accepts only the four-part identity `predecessor_global_id, predecessor_event, successor_global_id, successor_event` of a recorded candidate (see `dependency_links_V1/V2`). A link with any other identity is refused with `Unknown version-specific dependency`.

## Relationships

- Only finish-to-start (`FS`) is representable. SS, FF and SF are refused.
- Lag: `lag_minutes` is a finite number ≥ 0, in minutes. `lag_basis` is `elapsed` (continuous clock) or `working` (counted inside the hypothetical Europe/Madrid MON–FRI 08:00–16:00 calendar). The importer accepts both. The current production path refuses a **positive** working lag before solver handoff; a zero lag is accepted on either basis.
- A link is confirmed only when both `lag_minutes` and `lag_basis` are non-null. One null field leaves a partial declaration and the link stays unconfirmed.

## Joint preparation ownership

Each complete joint row creates two untimed candidate activities in the **owner** package: `JOINT-PREPARATION`, then `JOINT-INSPECTION`. They are ordered `after-endpoint → preparation → joint inspection → before-endpoint`. The `owner_element_global_id` must equal `dependencies.before.element_global_id`, and the two endpoints must be the two distinct elements of the interface. Resource requirements need at least one crew pool with positive whole `units`. A missing field blocks the whole joint graph for that version.

## Link roles in the candidates

| Role | Pattern | V1 | V2 | Source |
|---|---|---|---|---|
| `support` | column RELEASE → beam FORM (8); beam RELEASE → slab FORM (4) | 12 | 12 | Support_vs_Contact, Release_vs_Strip!A5:E6 |
| `resource_retention` | slab STRIP → beam STRIP | 4 | 4 | Release_vs_Strip!A7:E7 |
| `stop_end_removal` | column STRIP → slab FORM (V2 only) | 0 | 4 | Release_vs_Strip!A8:E8 |
