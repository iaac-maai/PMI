# PMI Decision Intelligence architecture

3 December 2026 · Research specification

PMI Decision Intelligence compares architectural and construction alternatives against a common project brief. It preserves engineering constraints, estimates cost and carbon only from qualified inputs, and compares time only on a common scheduling basis. The project manager records a selection and rationale against the exact IFC revisions, engineering evidence and stakeholder preference version considered.

## Components and data flow

```mermaid
flowchart LR
    A[Original and alternative IFC revisions] --> Q[Quantity and semantic match receipts]
    Q --> E[Engineering feasibility assessment]
    Q --> C[Cost ledger]
    Q --> L[Carbon ledger]
    Q --> T[Time evidence]
    E --> G[Eligibility and hard constraints]
    C --> G
    L --> G
    T --> G
    G --> R[Pareto comparison and priority views]
    R --> D[Project manager decision event]
    M[Experimental model evidence] --> V[Research and validation workspace]
```

Keep the accepted cloud architecture as the direction for a separately approved pilot. Private object storage holds IFC bytes and immutable result artifacts. Transactional metadata binds tenant, project, revision, scenario, evidence receipt and event. The interactive API resolves identity, membership and assignment scope, then submits bounded jobs. Pinned native Python services handle IFC and numerical workloads. The Decision Intelligence layer consumes verified receipts through versioned interfaces. The release manifest identifies compatible engine and adapter versions. [Preliminary cloud architecture](../pmi_future_development_specification/PRELIMINARY_ARCHITECTURE_AND_ACCEPTANCE_SPECIFICATION.md)

## Data contracts

| Record | Required fields and behavior |
|---|---|
| Comparison brief | Tenant/project, original revision ID and digest, defined function and scope, coverage, cost basis, carbon assessment boundary, time basis, engineering obligations, hard project limits and reviewer policy. Version the brief. |
| Alternative | Immutable IFC revision and digest, parent revision and rationale, agreed functional equivalence or explicit scope variance, construction method and resource option IDs, applicant and timestamp. Multiple method alternatives may reference the same IFC. |
| Quantity and match receipt | Ordered revision and geometry hashes, match map with ambiguities, IFC GUIDs, class/zone/package, units, measurement convention, raw and reconciled quantities, coverage, source and approval record hashes. |
| Engineering feasibility receipt | Evaluated constraint IDs and status, assumptions, evidence and reviewer authority, versions and expiry. Preserve failed, unresolved and in-scope pass dispositions. |
| Objective receipt | Metric, value or null, compatible unit and boundary, uncertainty method/range, qualified scope, dependencies, exclusions, source hashes and engine version. |
| Comparison snapshot | Ordered alternatives and receipts, rejected and unavailable reasons, independently reviewable objective vector, decision policy and anchors, Pareto membership and priority results. Freeze the snapshot before showing a recommendation. |
| Decision event | Exact snapshot, chosen alternative and IFC digest, actor and role, UTC timestamp, priority profile and rationale, acknowledged limitations, any prior decision superseded. Preserve previous events and citations. |

Maintain per-objective states `qualified`, `partial`, `unavailable`, `blocked` and `experimental`. Record the reason independently of the numeric value. Partial ledgers can show a clearly scoped subtotal. Only qualified values enter a matching priority calculation. A supported zero requires an explicit validated result. Feasibility is independently recorded as passed, failed or unresolved and assessed before ranking. RACI and PM selection are project decisions, while engineering release requires its own authority.

## Execution and provenance

- Validate tenant and project ownership for every referenced revision, job and result. Require version checks on mutable pointers. Retrying the same idempotency key and payload returns the same comparison or decision identity. Modified inputs create new evidence and invalidate reuse of a stale result.
- Include ordered model hashes, graph and quantity digests, rule and model fingerprints, rate and factor versions, schedule receipts, assumptions, policies and reviewer state in the result provenance. Key caches by the applicable inputs and access scope. Use an atomic metadata write for an accepted snapshot or decision and only publish after all referenced artifacts exist.
- Use a small registry of permitted entry points. Evaluate qualification at job submission, execution and decision publication so expired or superseded evidence cannot pass via a cached score. Mechanical checks such as geometric reconciliation never confer structural adequacy.
- Preserve the frozen workflow, R0 and R1 paths. D13 stays active, all 88 approvals stay PENDING, AP-TOL is unset, M-A stays open, Option A stays compatibility-only, `scope: hypothetical_fixture_only` and `real_project_eligible: false`. Real nine-element estimation, duration, cost, CPM and CP-SAT, protected rule changes, computational IFC publication and training are outside this specification's authorization. Keep independent expected graphs out of production inputs.

Use the [capability audit](EXISTING_CAPABILITIES_AUDIT.md) to select adapters and the [acceptance matrix](INDEPENDENT_ACCEPTANCE_MATRIX.csv) to record results. The [December 14 roadmap](DECEMBER_14_IMPLEMENTATION_ROADMAP.md) separates experiments, independent acceptance and later activation decisions.
