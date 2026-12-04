# CANDIDATE_C01: frozen corrective candidate for AI track Phase A

- Generated: 2026-12-01, branch `development/pmi-autonomous`, uncommitted.
- Status: **frozen, pending independent review (Codex) and coordinator authorization. Not self-approved.** There is no `REVIEW_APPROVED` and no `approvals/` folder.
- Mode: implementation and non-training tests only. No official training, no official held-out evaluation and no full run were executed. The tests use tiny smoke-seed processes (seed 999; families F1, F3, F5, F7; one base project; 2 epochs) and child processes with reduced limits.
- Scope: `hypothetical_fixture_only`, `real_project_eligible: false`, evidence level 1. Stage 5.6 ML remains NO-GO. No checkpoint is fit for use.
- Machine-readable record: `CANDIDATE_C01.json`. It contains the per-file inventory, the full test list and the correction matrix. This file is never edited after freezing; later fixes go into a new note.

## Fingerprints

| Item | Value |
|---|---|
| **Candidate implementation fingerprint**: compact-JSON `{relpath: LF sha256}` over all 19 `.py` files, tests included | `7732aa81c396b8fc4303ca3c2fdce6d7ce2984ad5223986a8b26e277b1565c6d` |
| `PROTOCOL.md`, byte-identical copy of the frozen original | `fb8da0e3de7422a91fa43cc479a5120aa773b87e4b1f3200e8e7ab8359bb124a` |
| `ERRATA_C01.md` (LF) | `d47aee69c3433c9a49654064262318cf49683af852ed59c7ee561e82e3a8e57c` |
| Environment fingerprint: Python 3.14.7, torch 2.15.0+cpu, torch_geometric 2.8.1, scikit-learn 1.9.1, numpy 2.5.4, psutil 7.2.2, Windows AMD64 | `43fddd74e4503b642cf40fcf6cba0cc7455b38e5c3511e336445ca139bf1b6a9` |
| Original candidate, 10 `.py` files: recomputed, unchanged | `e4587fa739cba19a2a0d8239f5a5d0e2235b99fb351ef91188f9bf91fcd45684` |

## Files and line counts

Files byte-identical to the original:

| File | Lines |
|---|---|
| `generator.py` | 213 |
| `simulator.py` | 189 |
| `graph.py` | 137 |
| `models.py` | 63 |
| `baselines.py` | 90 |
| `PROTOCOL.md` | 210 |
| `PROTOCOL.sha256` | 1 |
| `PROTOCOL_ERRATA.md` | 9 |
| `EXPERIMENT_INVENTORY.md` | 23 |
| `tests/test_data_pipeline.py` | 117 |
| `tests/test_models_and_gates.py` | 93 |
| `tests/test_simulator.py` | 111 |

Changed files:

| File | Lines |
|---|---|
| `train.py` | 340 |
| `evaluate.py` | 232 |

New files:

| File | Lines |
|---|---|
| `provenance.py` | 160 |
| `supervisor.py` | 325 |
| `leakage.py` | 147 |
| `pipeline.py` | 342 |
| `tests/c01_fixture.py` | 41 |
| `tests/test_c01_stages.py` | 294 |
| `tests/test_c01_metrics.py` | 92 |
| `tests/test_c01_budget.py` | 115 |
| `tests/test_c01_equivalence.py` | 111 |
| `ERRATA_C01.md` | 145 |
| `SMOKE_PROVENANCE.md` | 61 |

## Tests

- Command: `PYTHONHASHSEED=0 .venv\Scripts\python.exe -B -m unittest discover -s research/implementation/ai_track_c01/tests -v`
- Result: **84/84 OK**, 0 skipped, about 35 s. Log: `outputs/ai_track_c01/candidate_c01_test_log.txt`; its SHA-256 is in the JSON record.
- Breakdown:
  - 34 original tests: 12 simulator, 11 data pipeline, 11 models and gates;
  - `test_c01_stages`: 26;
  - `test_c01_budget`: 9;
  - `test_c01_metrics`: 8;
  - `test_c01_equivalence`: 7.

## Correction matrix

| Finding | Change | Tests |
|---|---|---|
| P1 / ER01 | `y2` arms A0z, A3, A4, A5, A6 and A7 × seeds 0-2, using the configurations selected on `y` (`final_fit_plan`, `stage_final_fit`). `y2` is reported with paired comparisons and has no criteria. Targets and diagnostics are kept separate. | `Y2Tests` (4): arm coverage, seed coverage, configuration reuse with no `y2` tuning, target separation |
| P2 stages | Stages select → final_fit → freeze → evaluate, each a supervised child process. The run binding covers protocol, errata, implementation, environment, config, generator/splits and seeds. `FROZEN_MANIFEST` holds the hashes of the scaler, baseline pickles and checkpoints. The evaluator only loads artefacts. `TEST_OPENED` is single-use. | `StageSeparationTests` (14), `GateTests` (5) |
| P2 raw scale | Code unchanged. ER-C01-07 proposes keeping raw scale, citing the invariance argument and smoke evidence. | none (documentation) |
| P2 C7 | 12-item automated checklist plus external attestation bound to the candidate fingerprint. C7 is VERIFIED, UNVERIFIED or INVALID; `positive` requires VERIFIED. | `AttestationTests` (4), C7 tests |
| P2 negative controls | Refusals for modified code, errata or protocol; a missing artefact; a mismatched scaler; incomplete selection; contradictory configuration; an incomplete run; a tampered ledger; wrong stage order; a second evaluation. Missing attestation gives `UNVERIFIED`. | `test_neg_*`, `test_stage_order_enforced`, `test_second_evaluation_refused` |
| P3 | Project metrics use individual project IDs. The bootstrap uses base groups. Reports cover pooled, per partition, per seed with mean and SD, variant, contention, family, zero-wait and positive-wait. `CI_SCOPE` is stated. | `test_c01_metrics` (8), with hand values for unequal sizes and related variants |
| P4 | Windows Job Object via ctypes: memory limit over the process tree and kill-on-terminate. A wall clock runs from run creation. The ledger is hash-chained, `RUN_INCOMPLETE` is persistent, and the official register allows one run. | `test_c01_budget` (9): 2 s timeout, 50 MB memory, grandchild killed, restart, crash, tamper; one supervised 4-stage chain |
| P5 | Documentation only (ER-C01-06, -09, -10). No index or dispatch feature was added. | `DocumentedLimitTests` (2) |
| P6 | `SMOKE_PROVENANCE.md`. Run directories are created exclusively and never reused. | `test_fresh_run_dir_never_reused`, `RunDirectoryTests` |
| P7 | The 34 original tests are byte-identical and pass. Generator, simulator and graph outputs match the original for every family across 3 seeds/indices. | `EquivalenceTests` (3) |

## Reproduction, proposed full run, approval

- Reproduce: the test command above. No other command was run in official mode.
- **Proposed full run (NOT executed; requires the approvals below):**

  ```
  .venv\Scripts\python.exe -B research/implementation/ai_track_c01/pipeline.py run --mode official --run-id <run_id>
  ```

  It writes only to `outputs/ai_track_c01/runs/<run_id>/` and registers in `outputs/ai_track_c01/official_runs.jsonl`.
- **Proposed approval mechanism (external; code only reads these files):** three files in `research/implementation/ai_track_c01/approvals/`.
  - `REVIEW_ATTESTATION.json`, from the independent reviewer.
  - `COORDINATOR_AUTHORIZATION.json`, from the coordinator. This file and `REVIEW_ATTESTATION.json` bind `implementation_fp`, `protocol_fp` and `errata_fp`, with `decision` = `approved_for_single_full_run`.
  - `C7_LEAKAGE_ATTESTATION.json`, from the independent reviewer. Its schema is in ER-C01-04.
  - Adding these files does not change the candidate fingerprint, which covers `.py` files only.

## Remaining limitations

- No full run was executed, so full-scale wall time and memory are unknown. Because evaluation is inside the 45-minute budget, the run fails closed if fitting uses most of it.
- The Codex report and its 17 simulator control specifications were not available. They were not invented.
- The A1/A3 raw-scale equivalence was shown on one smoke sample only.
- Information limit from symmetric activities. A7 can produce self-loops and duplicate edges. The experiment does not isolate individual graph mechanisms.
- The budget uses `time.time()`. The job memory counter measures commit, not RSS; RSS sampling is secondary.
- The official held-out families are all labelled `mixed`, so the contention breakdown is uninformative.
- Smoke provenance is partially UNRESOLVED: the commands and the code fingerprint at run time are unknown. The artefacts are excluded from every claim.
- Every ERRATA_C01 entry is pending review.
