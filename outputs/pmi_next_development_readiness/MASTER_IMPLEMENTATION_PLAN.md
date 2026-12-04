# PMI next development implementation plan

3 December 2026 · Readiness package for the project lead and independent reviewer

Phase B workflow verification takes immediate priority on Claude's explicit release of ownership, frozen candidate path, manifest and independently checkable digest. Before then, use this package to review proposed interfaces, assign evidence owners and prepare implementation authorizations. The active workflow candidate and previous acceptance specifications retain their existing scope.

| Work package | Earliest useful work | Implementation gate | Acceptance owner |
|---|---|---|---|
| Cloud infrastructure | Review API, state transitions, identity policy and recovery criteria. Prepare an approved export fixture design. | Authorized paths and toolchain. Separate cloud approval for account actions, test identities and hosted deployment. | Independent verifier with security and platform reviewers |
| Cost calculation | Read registered BCCA records and compare BEDEC source inventory and catalogue semantics. Prepare unit, scope and missing-data oracles. | Qualified measurements, rates and method for each intended use. Keep historical fixture arithmetic isolated. | Independent verifier and quantity surveyor |
| Environmental calculation | Review retained source and factor mappings, floor-area and functional-equivalence rules. | Factor applicability, material quantities, method, coverage, rights and independent LCA review. | Independent verifier and LCA reviewer |
| Neural-network development | Review checkpoint inventory, source and leakage protocols. Identify needed data owners. | Explicit experiment authority, data rights, prediction-time evidence and preregistered held-out design. | Independent scientific reviewer |
| Decision integration | Define common receipts, finite synthetic ranking oracles and accessible client/PM states. | Authorized isolated prototype. Per-objective qualification and engineering authority before operational ranking. | Independent verifier and project/product owner |

## Reuse and proposed file boundaries

Use the [cloud direction](../pmi_future_development_specification/PRELIMINARY_ARCHITECTURE_AND_ACCEPTANCE_SPECIFICATION.md), [Decision Intelligence architecture](../pmi_decision_intelligence_specification/DECISION_INTELLIGENCE_ARCHITECTURE.md) and its [41-case matrix](../pmi_decision_intelligence_specification/INDEPENDENT_ACCEPTANCE_MATRIX.csv) as upstream contracts. The separate [48-case workflow review](../pmi_workflow_independent_review/WORKFLOW_TEST_MATRIX.csv) remains the Phase B authority. Review proposed schemas and file paths at implementation intake. Proposed paths in this package identify ownership and integration seams and carry no write permission for a future implementation task.

For each approved increment, pin source and dependency fingerprints, route versions, approved fixtures, new write paths and intended scope. Use branch `development/pmi-autonomous`, installed environments and applicable `unittest` controls. Record implementation test results separately from integrity, provenance and independent review. The branch is at `02233a8a23c827cbeb79c0740621bc6490f7d703` for this audit. Repository integrity is currently blocked by access to Stage 5.4c `closure_report.md`. A standalone passing suite does not resolve that gate. [Existing integrity and baseline findings](../pmi_workflow_independent_review/PRE_IMPLEMENTATION_FINDINGS.md)

## Owners and sequencing

The [team assignment matrix](TEAM_ASSIGNMENT_MATRIX.csv) proposes roles rather than assuming appointments. The lead approves paths, scope and release decisions. Claude or a lead-designated builder can take future implementation tasks after the workflow handover and new authorization. The current Codex verification assignment remains independent of candidate implementation. Data owners qualify inputs. A reviewer independent of the change verifies registered receipts and test outcomes. Resolve gates in the [blocker register](DEPENDENCY_AND_BLOCKER_REGISTER.csv) and follow the [December 14 critical path](DECEMBER_14_CRITICAL_PATH.md).

D13 remains active. All 88 engineering approvals stay PENDING, AP-TOL is unset, M-A is open and Option A is compatibility-only. Preserve `scope: hypothetical_fixture_only` and `real_project_eligible: false`. Real nine-element estimation, duration, cost, CPM, CP-SAT, protected rule changes, computational IFC publication, deployments and training remain outside the authorization for this package.
