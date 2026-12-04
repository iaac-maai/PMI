# Multi-objective comparison and optimization

The pilot compares a finite set of submitted alternatives. An alternative consists of an IFC revision and a declared construction method, resource and procurement scenario. Independent evidence establishes whether it satisfies the brief and engineering rules before preferences are applied. Later scenario generation requires separate authorization.

## Feasibility and objective qualification

Evaluate common functional scope, structural and temporary works requirements, access, method and supply constraints, and review authority using versioned constraint records. Define each constraint by ID, predicate, operands, units, evidence, applicability and reviewer. Budgets, completion dates and carbon caps can be hard project constraints when the brief explicitly classifies them that way. Results are pass, fail or unresolved. Failed and unresolved options remain visible with reasons and are excluded from recommendations. A feasible result applies to declared requirements within their evidence and qualification scope.

Use cost on the declared commercial basis, kg CO₂e for the agreed boundary, and elapsed completion time or qualified makespan on the agreed time basis. Each objective carries its raw value, confidence/coverage and provenance. Exclude an option from a policy if a required objective is unavailable, partial, incomparable, experimental or blocked. An optional single-objective view can still compare feasible, qualified alternatives for that objective while identifying unavailable dimensions and excluded options. Label any two-axis Pareto view by its evaluated dimensions. Never fill unavailable values or silently redistribute their weights.

## Pareto and priority calculations

For the same complete objective dimensions, alternative `a` dominates `b` if it is no worse on every objective and strictly better on at least one, in the declared direction. Start with a deterministic pairwise comparison of feasible alternatives. Preserve equal vectors and list dominated solutions with a witness. Use a published rounding/indifference policy for presentation ties, avoiding non-transitive pairwise tolerance in dominance. Store raw vectors. Show intervals separately from point estimates and label rank or dominance as sensitive when approved scenario variations change the result.

For weighted profiles, minimize `Σ wᵢ nᵢ`, where `nᵢ = (xᵢ − Lᵢ) / (Uᵢ − Lᵢ)` for a minimization objective, and `nᵢ = (Uᵢ − xᵢ) / (Uᵢ − Lᵢ)` for a maximization objective. Require finite nonnegative weights over positively ranged, selected objectives, with a positive sum and an explicit normalization step to unit sum. Use immutable, versioned project-approved best/worst scale anchors. If a reviewed analysis instead uses a frozen cohort's extrema, pin the cohort and recompute under a new snapshot when membership changes. A fixed scale with out-of-range values preserves their difference and flags extrapolation. Reject reversed anchors and treat a constant objective as nondiscriminating, with any exclusion and weight change explicit. Keep raw metrics alongside scores.

| Policy | Selection rule |
|---|---|
| Cost priority | Minimize qualified cost among eligible options. Apply only published, qualified secondary preferences or present ties. |
| Environmental priority | Minimize qualified upfront kg CO₂e under the agreed boundary. Show module coverage and any tied options. |
| Time priority | Minimize qualified completion time on the same origin/calendar basis. Preserve resource and deadline constraints. |
| Balanced | Equal weights over the three valid normalized objectives using the saved scales. Refuse to publish a balanced result if any required objective is unavailable. |
| Custom stakeholder priorities | Use validated weights or an explicit ordered preference with hard caps recorded separately. Publish the exact profile, membership, scores and sensitivity to approved variations. |

Show why a candidate leads by listing raw deltas, constraints passed, weighted contributions, uncertainty, close contenders and which preference change would alter the result. PM confirmation and rationale form a decision event with an immutable comparison snapshot. Tie display may use stable IDs for ordering. A stable display order does not resolve a substantive tie.

## Optimization strategy

- **Enumeration and Pareto filtering** is transparent and exact for the finite evaluated inventory. Start here and retain the independent enumeration as the oracle. Its completeness claim is limited to submitted qualified alternatives.
- **Normalized weighted objectives** express stakeholder preferences over unlike units. They can be sensitive to normalization and, when used to generate solutions, can miss unsupported points on discrete or nonconvex frontiers. Retain the separate Pareto view and sensitivity results.
- **Constrained optimization** can later generate methods, crews, shifts or logistics choices from qualified discrete domains. Apply hard engineering and project constraints first. Use an epsilon-constraint sweep, for example minimize one objective while bounding the other two, or use lexicographic objectives where priorities are ordinal. Disclose coverage of the sweep and record model, scaled integer precision, limits, solver status, incumbent, best bound and gap. CP-SAT supports integer formulations. The existing PMI makespan adapter stays frozen within its current scope, and any multi-objective adapter requires a new qualified entry point. [OR-Tools CP-SAT status and integer model](https://developers.google.com/optimization/cp/cp_solver)

Return no recommendation when the eligible set for a policy is empty. An unknown solver result cannot establish an infeasibility or optimum claim. The first independent tests use enumerated synthetic vectors with known dominance, ties, objective conflicts and disabled/unavailable cases. No optimization run on the actual nine-element project is authorized.

## Independent numerical oracle

The following dimensionless vectors are abstract test inputs in cost, carbon, time order. They carry no physical factors, rates or durations. With fixed anchors of 0 and 1, use A = (0.10, 0.60, 0.60), B = (0.60, 0.10, 0.60), C = (0.60, 0.60, 0.10) and D = (0.30, 0.30, 0.30). All four are feasible and nondominated. E = (0.70, 0.70, 0.70) is dominated. F = (0.01, 0.01, 0.01) fails an engineering constraint. A, B and C lead the three single priorities respectively. D leads equal-weight balanced with score 0.30. With weights (0.8, 0.1, 0.1), A leads at 0.20. Add a duplicate of D for a substantive tie and set one required metric on C to unavailable for a separate missing-data control.
