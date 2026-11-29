# PMI project reference: requirements, architecture and dataset provenance

This is an index of **confirmed** project facts, with their authoritative sources. It summarizes; it does not replace the sources. When this page and a source disagree, the source wins; fix this page. Last reviewed 2026-11-29.

## Confirmed requirements and constraints

Each item is confirmed by the project lead or by an accepted, independently verified stage. Nothing here is a proposal.

| # | Requirement or constraint | Source |
|---|---|---|
| R1 | All outputs are `hypothetical_fixture_only` with `real_project_eligible: false`. Real-project scheduling (Stage 5.5) is not authorized. | Stage 5.4D acceptance report; I04 next-stage recommendation (`research/validation/engineering_resource_input_independent/next_stage_recommendation.md`, untracked) |
| R2 | All 88 engineering approvals stay PENDING (75 register rows plus 13 AP-X addendum rows), and AP-TOL is unset. | `research/validation/engineering_approval_review/priority_approval_register.csv`; `research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv` |
| R3 | The R0 path is frozen. Generalization happens behind new entry points. | I04 next-stage recommendation |
| R4 | C01 v1.1 is the authoritative positive benchmark. v1.0 fixtures are negative tests. The Task 6 builder is never rerun. RD01: demo dates are never compared. | `research/validation/stage5_4a_independent_verification/corrections/C01_column_reservation_coverage/`; `stage5_4b_readiness.md` |
| R5 | The accepted 83/83 regression suites must not regress without an explanation. | [test_baseline.md](test_baseline.md) |
| R6 | Registered digests are CRLF Windows-checkout digests and are never edited to fit other bytes. | [line_endings_and_provenance.md](line_endings_and_provenance.md) |
| R7 | Real IFC models are used only for ingest robustness and rejection tests. | I04 next-stage recommendation |
| R8 | Controlled I04 development uses registered synthetic fixtures only. Input-service and frontend capture of project data stay out of scope until conditions A1–A6 are accepted. | `research/validation/engineering_resource_input_independent/` |
| R9 | The 3 December 2026 demo uses the preserved local fallback viewer as its reliable path. No live Speckle integration is claimed without proof. | Project lead decision; [development_handover.md](development_handover.md) |
| R10 | PMI must run, be maintained and be deployed without AI tooling or services. | Project lead decision |
| R11 | Secrets come from environment variables only, and no external Speckle access happens without explicit authorization. | Project lead decision |

## Current architecture (as implemented)

The design intent is in `research/architecture/stage5_0/`. What is implemented and accepted:

```
IFC4 (registered, SHA-256)
  └─ pmi_core.adapters.ifc.import_ifc ─► BIM records + validation/readiness          [.venv]
       └─ pmi_core.construction (Stage 5.2 library, 8 source CSVs) ─► packages, dependencies
            └─ pmi_core.estimation (BCCA Andalucía Dec-2023) ─► demands, durations, costs
                 └─ pmi_core.scheduling.cpm ─► CPM baseline (FS-only, calendars)    [.venv-planning]
                 └─ pmi_core.optimization ─► CP-SAT resource-feasible schedule (OPTIMAL required)
                      └─ pmi_core.adapters.ifc4d ─► scheduled.ifc (R0)  /  speckle_milestone/ifc4d.py
                           └─ viewer.json ─► Stage 5.4D viewer / milestone fallback viewer (Edge-tested)
pmi_core.application.run_controlled_pipeline orchestrates both runtimes via subprocesses,
binding outputs to SHA-256 provenance and re-import verification.
```

- **Accepted stages:** 5.4B.3 PASS (`e14057e`), 5.4C PASS (`1342ca6`), 5.4D PASS (2026-11-22, research demo of authenticated R0 bundles only).
- **The Speckle milestone** processes a 3-element synthetic frame. It is not yet accepted, and its open findings are G2, M3, M4 and M-A (`research/validation/speckle_milestone_independent/progress_findings_01.md`).
- **The legacy midterm prototype** (`app.py`, `scripts/`) is separate and frozen; see the root `README.md`.

## Dataset provenance

| Source | What it records |
|---|---|
| `research/data_acquisition/stage4_0b/consolidated/master_dataset_inventory.csv` | Every acquired dataset, with licence, provenance, local path and source URL |
| `research/data_acquisition/stage4_0b/consolidated/source_provenance_issues.csv` | Known provenance problems |
| `research/data_acquisition/stage4_0b/consolidated/remaining_blockers.md` | Data gaps that block later stages |
| `research/datasets/`, `research/gnn/new_dataset_inventory.csv` | Candidate and alternative datasets |
| `.gitignore` | Restricted data that never leaves this computer: `/data/raw/`, e-verse P6 (rights unclear), Cambridge raw JSON, model checkpoints |

Rules:
- Check a dataset's inventory row (licence, attribution, status) before use.
- New datasets need a provenance row and the lead's approval.
- Teammate B's measurement evidence (`research/teammateB_handover/`) is preserved as delivered. That workstream is closed at computational-verification level, not engineering acceptance.
