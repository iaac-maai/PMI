# PMI maintainer guide

How to set up, run, test and safely change PMI's research pipeline. It needs no AI tooling. Last reviewed 2026-11-29. For the original midterm prototype (`app.py`, `scripts/`), see the root `README.md`.

## Repository layout

| Path | Contents |
|---|---|
| `pmi_core/` | Production package. `bim/` and `validation/` cover IFC ingest and readiness. `construction/` builds Stage 5.2 work packages from rule CSVs. `estimation/` produces BCCA-based estimates. `scheduling/` holds the calendar, CPM and the R0 fixture adapter. `optimization/` holds the CP-SAT engine, registry, validation and supply reporting. `adapters/ifc4d.py` does the IFC4D export. Also `application.py` and `cli.py`. |
| `research/implementation/stage5_*` | Staged implementations, each with its report and tests. |
| `research/implementation/speckle_milestone/` | Current Speckle milestone; see its `README.md`. |
| `research/validation/` | Independent verification reports, benchmarks and corrections. **Read-only evidence.** |
| `research/teammateA_handover/`, `research/teammateB_handover/` | Team deliverables. Never delete, move or rewrite them. |
| `tests/` | Unit tests for `pmi_core` and earlier stages. |
| `docs/` | This guide, the [development handover](development_handover.md), [line endings and provenance](line_endings_and_provenance.md), and handovers in `docs/handover/`. |
| `outputs/` | Generated runs (git-ignored). |

## Python environments

There are three environments, built with `uv`. **Keep them separate.** Run the interpreter directly from the repository root:

| Environment | Python | Use for | Key packages |
|---|---|---|---|
| `.venv` | 3.14.7 | IFC/BIM, `pmi_core` non-solver code, ML, Streamlit, IFC4D, browser tests | ifcopenshell 0.9, pandas 3.1, torch 2.15 CPU, torch_geometric, streamlit, playwright 1.65.2 |
| `.venv-planning` | 3.12.14 | CPM and CP-SAT scheduling, Stage 5.4B tests, Speckle `application` | ortools 9.15, pandas, numpy, protobuf 6. It has no pip; use `uv pip`. |
| `.venv-speckle` | 3.14.7 | SpecklePy SDK only | specklepy 2026.9.0b3, pyarrow 26.0.1. Lock file: `research/implementation/speckle_milestone/requirements-speckle-lock.txt` |

```powershell
& .\.venv\Scripts\python.exe -B -m <module>
& .\.venv-planning\Scripts\python.exe -B -m <module>
& .\.venv-speckle\Scripts\python.exe -B -m <module>
```

Requirements files: `requirements.txt` and `requirements-test.txt` (legacy suite), `research/ifc4d/requirements-browser.txt` (Playwright), and the Speckle lock file above.

## Tests

PMI uses **`unittest`**; pytest is not installed. This is also why full IFC EXPRESS-rule validation has not been run. The accepted regression set, last run 2026-11-29 with 83/83 passing:

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_stage5_*.py'      # 43
& .\.venv\Scripts\python.exe -B -m unittest discover -s tests -p 'test_ifc4d_r0.py'      # 6
& .\.venv-planning\Scripts\python.exe -B -m unittest `
  research.implementation.stage5_4b.test_engine research.implementation.stage5_4b.test_advanced `
  research.implementation.stage5_4b.test_review research.implementation.stage5_4b.test_closure `
  research.implementation.stage5_4b_integration.test_integration                        # 32
& .\.venv\Scripts\python.exe -B -m unittest research.implementation.speckle_milestone.test_milestone  # 2
```

- When running `tests/test_stage5_*` modules individually, outside `discover -s tests`, set `PYTHONPATH="tests;."` because they use sibling imports.
- Browser tests drive the **installed Microsoft Edge** through Playwright (`channel="msedge"`). Playwright's bundled browsers are not needed.
- Tests write to temporary directories. A test run must leave `git status` unchanged.

## Integrity rules

These are research-integrity requirements, not style preferences.

1. **Approvals.** All 88 engineering approvals stay `PENDING`:
   - 75 in `research/validation/engineering_approval_review/priority_approval_register.csv`;
   - 13 AP-X rows in `research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv`.

   AP-TOL is unset. No code or document may mark an approval accepted.
2. **Scope.** Outputs carry `scope: hypothetical_fixture_only` and `real_project_eligible: false`. Real-project scheduling (Stage 5.5) is not authorized.
3. **Frozen R0 path.** The R0 path is frozen: `estimate_frame`, `pmi_core.scheduling.fixture.adapt`, `r0_worker`, the IFC4D R0 constants and allow-lists, and the Stage 5.4D server. Generalize only behind **new** entry points.
4. **Real IFC models.** MEN-RES, Restage, Schependomlaan and `models/test_case/*` are used only for ingest robustness and rejection tests. They are never estimated or scheduled.
5. **Registered hashes.** Never edit a registered hash to fit different bytes. Read [line_endings_and_provenance.md](line_endings_and_provenance.md) before verifying any hash.
6. **Hypothetical inputs.** Hypothetical inputs are declared as such, for example `hypothetical_fixture` in manifests.

## Benchmarks and known caveats

- **C01 v1.1 is the authoritative positive benchmark:** `research/validation/stage5_4a_independent_verification/corrections/C01_column_reservation_coverage/`. It gives 40,445 min (original), 41,885 min (holiday) and EUR 5,103.32664. The v1.0 demo fixtures are historical negative tests and must be rejected.
- **Do not modify or rerun the Task 6 builder.** It regenerates the obsolete v1.0 coverage.
- **RD01:** `controlled_resource_demo` schedule dates vary with `PYTHONHASHSEED`. Compare makespan, status, cost and feasibility, never those dates. More generally, equal CP-SAT makespans can come with different activity dates.
- The CP-SAT core supports finish-to-start (FS) links only, and is nondeterministic at 40 or more tasks.

## Git workflow

- Development happens on `development/pmi-autonomous`. Integration into `main` is the project lead's decision.
- Stage specific files only, never `git add .`. Inspect `git diff --cached` before committing.
- Don't commit credentials, virtual environments, local tool configuration or unrelated research evidence.
- Record commits and test results in [development_handover.md](development_handover.md).
- Secrets such as `PMI_SPECKLE_TOKEN` come from environment variables and must never be written to tracked files.
