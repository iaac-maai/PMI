# Computational integration contracts (Phase A)

## 1. Engine and adapter

`decision_engine/` holds Codex's modules **unmodified**; `PROVENANCE.json` records each SHA-256 and the source archive. They are treated as a provisional handover. `decision_core.py` is the only caller.

| Result | Computed by |
|---|---|
| Cost, carbon, working-hour bound | `cost_calculation`, `carbon_calculation`, `duration_calculation` |
| Feasibility gate, exclusion reasons, Pareto, weighted score, leaders | `objectives.compare` through `synthetic_alternatives.evaluate` |
| Hard limits and preferences | **Adapter** `check_constraints` (a predicate before ranking). Not in the engine |
| Sensitivity | **Adapter**: repeated engine ranking over a 10% weight grid. Not in the engine |
| Percent difference against the reference method, wording | Adapter |

Consequences to review:

- The non-dominated set is computed **after** hard limits remove alternatives, over alternatives that have all three objectives.
- A custom weight of 0 removes that objective from the ranking criteria, so an alternative lacking it becomes eligible. This is a user's explicit choice, not imputation.
- A hard limit whose value cannot be checked (unavailable objective, completion date) excludes the alternative.

## 2. Synthetic scenario

`scenarios/synthetic_demo_v1.json` (`SYN-DI-001` v1). Currency `XXX`; all sources `synthetic:…`; fixed anchors declared in the file; results carry `scope: hypothetical_fixture_only`, `real_project_eligible: false`. Feasibility values in it are **declared fixtures**, not engineering judgements.

## 3. Real revisions

Every objective is a `Receipt` with status `MISSING` and a reason; feasibility is `unresolved` with no trusted binding. No `grants` or `feasible_bindings` are ever created, so the engine cannot rank a real alternative. A professional's acceptance in the workflow is a project record and creates neither.

## 4. API (`/api/v1/decision`, loopback, demo roles via `X-PMI-Demo-Role`)

| Method and path | Roles | Writes |
|---|---|---|
| `GET /meta` | any | no |
| `GET /projects/{p}/context?a=&b=` | professional, PM | no |
| `POST /projects/{p}/preview` | professional, PM | no |
| `POST /projects/{p}/snapshots` · `GET …/snapshots[/{id}]` | write: PM | immutable snapshot |
| `GET/POST /projects/{p}/proposals` | write: professional | immutable proposal |
| `GET /projects/{p}/decisions` | professional, PM | no |
| `POST /projects/{p}/decisions` | per action | hash-chained event |
| `GET /projects/{p}/client` | any | no; submitted proposals only, without rates or breakdowns |

Evaluation body: `{kind: "synthetic"|"revision", a?, b?, policy: cost|environment|time|balanced|custom, weights?: {cost,environment,time: 0..100}, constraints?: {id: {value, mode: "hard"|"preference"}}}`.

`client_token`: the same key and same request returns the first result; the same key with a different request is `409 idempotency_conflict`.

## 5. Records (append-only; UPDATE and DELETE are refused by triggers)

- `decision_snapshots`: the whole evaluation result (values, priorities, constraints, explanations, engine file hashes), its SHA-256, and a context digest.
- `decision_proposals`: title, description, decision variables, answered revision, optional geometry revision and IFC digest.
- `decision_events`: actor, role, UTC, action, from/to, rationale, alternative digest and values; at selection also the acknowledged limitations and every rejected alternative with its reason.

Workflow: `select → assign_verification → professional_accept | professional_reject → submit_to_client → client_approve | client_request_changes`; `reject_alternative`, `withdraw`; a new selection in the same context appends `superseded` to the earlier one.

Refusals: `stale_snapshot` (selecting from a snapshot that is no longer current), `stale_evidence` (advancing after inputs changed or a newer revision), `not_selectable`, `limitations_not_acknowledged`, `invalid_transition`, `role_not_permitted`.

## 6. Inbound contract needed for Phase C (not implemented)

Per objective and alternative, matching Codex's `Receipt`: objective, revision SHA-256, basis, unit, value, source SHA-256, qualification reference, reviewer; plus a server-side trusted store that issues `grants` and `feasible_bindings`. The browser must never supply them. Source requirements are those of `COST_DATA_CONTRACT.md`, `ENVIRONMENTAL_DATA_CONTRACT.md`, `TIME_INTELLIGENCE_CONTRACT.md` and `NANDINI_ENGINEERING_INPUT_REQUEST.txt`.

## 7. Neural-network interface

`context.neural_interface` returns `unavailable`. Future input: revision-pair IFC and generated-graph digests. Future output: an experimental estimate with model identity, domain check and unit, displayed apart from calculated results and never used as an objective without separate qualification. No model was trained or changed.
