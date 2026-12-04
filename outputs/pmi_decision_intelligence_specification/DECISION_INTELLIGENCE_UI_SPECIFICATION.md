# Decision Intelligence workspace specification

The workspace opens on a project brief and an original IFC revision. It lets project managers compare candidate revisions and construction methods, understand eligibility and trade-offs, and record a reasoned decision. Clients see a scoped comparison of released alternatives and the current decision.

## Workspace and view behavior

| Area | Behavior |
|---|---|
| Context and selection | Show project, original and selected alternatives, revision IDs and effective comparison snapshot. Offer an alternative picker and method variant selector. Keep stale data out of the selected context when switching projects or revisions. |
| Original and alternative models | Display actual IFC-derived geometry in paired views or a toggle. Optional camera synchronization keeps the same viewpoint. Provide storey and element selection, isolate/highlight changes, and indicate unmatched or ambiguous elements. Link highlighted geometry to ledger evidence. Meet real-pointer controls at 1920 × 1080, 1600 × 900 and 1366 × 768. |
| Quantities | Show original, alternative and signed deltas by concrete, reinforcement, formwork, work package and storey, with unit, takeoff basis and missing coverage. Separate geometry, authored quantities and assumed use when relevant. |
| Cost, environment and time | Show raw amounts, scope and clearly labeled unavailable values with a reason and evidence link. Break cost down by ledger category and carbon by module. Show declared dates, ordinal progression or qualified schedule in distinct views. Research predictions live in an explicitly labeled research panel. |
| Pareto visualization | Plot qualified alternatives on selectable labeled axes with units. Provide a third-metric filter or encoding, and an equivalent accessible table of points, ties, dominance witnesses and reasons for exclusions. Show uncertainty when available. Clearly label whether the view evaluates two or three objectives. |
| Priorities and explanation | Offer cost, environmental, time, balanced and custom profiles. Display effective weights and hard constraints separately. Provide numeric controls and keyboard access. Preview rank and sensitivity changes without writing a decision. Show actual metric deltas, decisive contributions, exclusions and qualified near alternatives. |
| Constraints and unavailable outputs | Keep engineering and project limits visible on candidate cards and in detailed receipts. Show fail, unresolved and in-scope pass as text. Disable recommendation or final selection in a context that requires unavailable or failed evidence, while allowing a scoped review note. |
| PM decision | Display final alternative, snapshot, objective evidence, acknowledged limits and rationale. Save through the authorized server endpoint, confirm the decision ID and show append-only history. Require reconfirmation when the displayed snapshot has become stale. |
| Client view | Present released models, the scope that changed, plain-language trade-offs and decision status. Provide sufficient rationale and coverage labels for the client without exposing restricted rate details or engineering records outside permission. Distinguish receipt of the proposal, scope decision and engineering authority. |

## State and accessibility

Support loading, empty, missing evidence, incompatible results, blocked qualification, stale snapshot, denied action and successful save. Preserve raw metric units, comparable scopes and explanatory evidence in exports. Use accessible labels and table alternatives for visualization, keep scenario navigation keyboard-operable, and pair color with text or patterns. At narrow viewports use a labeled model toggle and scrollable comparison table so essential actions remain reachable.

The saved record includes project and revision IDs/digests, scenario and snapshot versions, engine/rate/factor/schedule receipts, priority settings, actor, date and rationale. After refresh and restart retrieve the exact record and older choices independently. Permission checks govern downloads and historical receipts as well as button visibility.

For acceptance, capture screenshots and pointer recordings, reconcile figures with actual selected states, test older and stale snapshots, and verify persisted outcomes through both authorized views and an independent read path. Synthetic placeholders may support layout evaluation. Labels and disabled actions must prevent interpreting them as qualified engineering results.
