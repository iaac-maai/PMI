# Phase A C02: closure of conditions V1–V4 (lead session, 2026-12-01)

This report supplements the static independent review `research/validation/autonomous_verifier/2026-12-01_phaseA_C02_independent_review.md` (`b4e71c42…`; CONDITIONAL PASS, conditions V1–V4). That report was not edited, because the guard reserves its folder for the verifier. The evidence for this closure is in `outputs/verifier_c02_20261201/`; file hashes are listed at the end.

Boundaries:
- No official training, no held-out generation, no approval or authorization files.
- C02, the production files, the manifest and its constant are unchanged.
- No commits.
- D13 is active, and all 88 engineering approvals remain PENDING.

## Independence disclosure

- These checks were executed by the **Claude Code lead session**. The restricted verifier was denied copying and script writing, and no other agent was used to get around that.
- This session designed the original Phase A track and froze C01, through a delegated subagent. The following C02 files are byte-identical to that earlier work, so the checks below are **not independent validation** of them:
  - `simulator.py`, `graph.py`, `models.py`, `baselines.py`;
  - the protocol and both errata files;
  - the inventory;
  - six test files.
- The checks **are** a verification of Codex's C02 changes: `stage_authority.py`, the C02 changes to `pipeline.py`, `supervisor.py`, `generator.py`, `train.py` and `evaluate.py`, and `test_c02_authority.py`. This session did not author any of them.

## Fingerprints

Method: compact sorted JSON of relative `.py` paths → LF-normalized SHA-256 (packet step 1, installed layout). Script: `c02_fp.py`.

| Tree | Before | After |
|---|---|---|
| `outputs/ai_track_c02_frozen_c656aa36` (21 files; `evidence/` excluded) | `c656aa3677b4ebcb92a9e6a4ccb12a7e9963bc4017bf49c46f0a9f45bd18b3f5` | identical |
| `research/implementation/ai_track_c02` (installed) | `c656aa36…` | identical |
| Isolated copy | `c656aa36…` (`diff -rq` against the archive: empty) | identical |
| C01 preserved `outputs/ai_track_c01_frozen_7732aa81` | `7732aa81…` | identical |

Other hashes:
- `CANDIDATE_C02.json`: `d1eefc2d…`.
- `PROTOCOL.md`: `fb8da0e3…`, the original.
- The candidate's own `provenance.implementation_fp()` gives `1f582154…` on the **archive**, because the archive also contains `evidence/*.py`. It gives `c656aa36…` on the installed tree. This difference is explained and is not a defect.

The real official root `outputs/ai_track_c02` and `research/implementation/ai_track_c02/approvals/` do **not** exist, before or after the review.

## V1: independent test execution (CLOSED)

The isolated copy lives in the session scratchpad, `c02verify/research/implementation/{ai_track_c02, ai_track (original fb8da0e3 snapshot), ai_track_c01}`.

```
cd <scratch>/c02verify
C:\Users\Chloe\PMI\PMI\.venv\Scripts\python.exe -I -B -m unittest discover -s research/implementation/ai_track_c02/tests -v
```

- **First run:** 101 tests, 1 error (`test_c01_stages.test_neg_modified_code`), a `PermissionError` on appending to a temporary copy.
  - Cause: the frozen archive's files carry the read-only attribute, `cp -r` kept it, and the test's own `shutil.copy` propagates it.
  - This is an environment artifact, not a candidate defect.
- **Re-run** after `chmod -R u+w` on the isolated copy only (bytes and fingerprint unchanged): **Ran 101 tests … OK** (0 failures, 0 errors, 0 skips; `v1_unittest_rerun.log`).
- New non-blocking finding **N-C02-1:** that test assumes writable sources. Running the suite against a read-only frozen copy fails it. Document this in the run procedure.

## V2: independent bypass controls (CLOSED)

### Own controls: `v2_controls.py`, 29/29 PASS

Run with `python -B v2_controls.py` inside the isolated copy; results in `v2_controls_result.json`.

- The official output root resolves inside the isolated copy, and no approvals directory exists (both asserted).
- Official work bodies were replaced by tripwires; **0 tripwires reached**.

| ID | Control | Result |
|---|---|---|
| D1–D3 | Official-seed generation called directly (held-out family, train family, float-valued seed) | Refused: "Official data requires an admitted official stage" |
| D4 | `fit_nn` with the FULL config called directly | Refused before fitting |
| D5 / D6 | `stage_select` / `evaluate_heldout` called directly | Refused: no admitted context |
| D7 | Smoke config carrying the official seed | Refused |
| R1, R1b | Official `init_run` without approvals | Refused (SystemExit); no single-run register written |
| R2 | Forged official run (self-consistent binding and ledger), no registration, `_execute(select)` | Refused: registration missing |
| R3 | Forged registration with the real `require_review` | Refused: no external review |
| R4 | Registration accepted (review mocked), no ledger `stage_start` | Refused: no open ledger transition |
| R5 | Forged `stage_start`: wrong token, no Job, wrong limits | Refused: invalid official job limits |
| R6 | **Module entry** `python pipeline.py stage …` with a forged receipt frame on stdin | Exit 1, refused |
| R7 / R8 | `run_supervised` / `finalize` without the live registering process | Refused |
| R9 | Forged official runs contain only the binding and ledger (no checkpoint, receipt or marker) | PASS |
| C1–C3 | **Real** `leakage.c7_status` (no mocks) on an absent attestation, a wrong-fingerprint attestation and a self-claimed "VERIFIED" | UNVERIFIED / INVALID / INVALID |
| C4, C5 | Official `evaluation_evidence` on a real frozen smoke run (registration mocked only) | Refused before any marker; `TEST_OPENED` not created |
| T1 | Tampered checkpoint artifact (`scaler.npz`) | Refused |
| T2 / T3 | Repeated stage / skipped stage | Refused: stage order |
| T4 | One arm/seed fit removed from the final-fit evidence | Refused |
| T5 | Evaluation replay with an existing `TEST_OPENED` | Refused |
| J1, J2 | Forged official stage under the non-owner `supervise` | Refused before launch; no receipt |

### Real supervised path, and C01 regression

- **`evidence/c02_live_supervision_stubs.py`**, run in the isolated copy (author's script, executed here; `v2_live_supervision.log`, exit 0):
  - all four stages ran under **real Windows Job Objects** with inert stubs: select 4.9 s, final_fit 5.3 s, freeze 6.8 s, evaluate 7.5 s, peak job commit ≈ 1.16 × 10⁹ bytes;
  - a changed result was refused at publication.
  - This is the real supervised authorization-path control.
- **`evidence/c01_failure_controls.py`**, run in the isolated copy against preserved C01 (`v2_c01_controls.log`, exit 0): both C01 failures **reproduce on C01**. The controls detect the original defects, and the equivalent C02 paths refuse (D/R/C/T controls and the developer tests).

### Limitation (non-blocking)

The official-mode C7 → marker path was not executed end to end without mocks.
- Control C4 refused on an earlier check (manifest mode), before reaching the C7 line.
- The ordering is verified by reading the code: `pipeline.evaluation_evidence` checks C7 before it returns, and `stage_authority.heldout_context` creates `TEST_OPENED` only afterwards.
- The real C7 function is verified directly (C1–C3).

## V3: resource-budget interpretation

**Wall clock:** the lead accepted (2026-12-01) one maximum 45-minute (2,700 s) budget covering the complete official run, including evaluation. This equals ER-C01-08 as implemented: `FULL.budget_s = 2700`, deadline = first ledger entry + 2,700 s, checked by the supervisor and at held-out admission. The frozen protocol is not modified.

| Item | Finding |
|---|---|
| Registered memory limit | `FULL.mem_bytes = 4 × 1024³ = 4,294,967,296` bytes (**4 GiB**). Job `JobMemoryLimit` = 4 GiB − supervisor private bytes at launch. |
| GB vs GiB (**N-C02-2**, decision needed) | The protocol says "≤ 4 GB RAM". 4 GiB is 7.4 % **more permissive** than a decimal 4 GB (4,000,000,000 bytes). Under the conservative principle adopted for the wall clock, either explicitly accept GiB, or require the V4 rehearsal's peak commit and sampled RSS to stay ≤ 4.0 × 10⁹ bytes. |
| Process limits | `ActiveProcessLimit = 1` (one stage child), `KILL_ON_JOB_CLOSE`. Supervisor plus one child is a documented deviation from "one process" (ER-C01-08), required for tree-wide enforcement. Verified live: `supervised_job()` checks the flags, limit and membership. |
| Polling and termination | Memory is a **kernel-enforced** Job commit cap, with the psutil RSS sample as a secondary check. Time is polled every 0.05 s, then the job is terminated and `RUN_INCOMPLETE.json` written. The monotonic deadline is anchored in the hash-chained ledger. Polled time enforcement is adequate for a 2,700 s budget. |
| Thread policy (**N-C02-3**) | No `torch.set_num_threads`, `OMP_NUM_THREADS` or `MKL_NUM_THREADS` setting exists anywhere in C02 or its probe script. The runtime estimate's "single-CPU-thread" basis is therefore **not what an official run will use**: torch defaults to all cores. It is likely faster, but multi-threaded CPU kernels are not bitwise reproducible across thread counts. Not a code correction for C02, but **the V4 rehearsal must run under exactly the official thread configuration and record it**. |

## V4: timing rehearsal (OPEN, Codex to execute)

Acceptance requirements for the rehearsal evidence:
1. Non-official mode, smoke seed only; no official seed, held-out families, approvals or registration.
2. Official scale: 60 bases per family, full epochs and patience, all arms, seeds and grids.
3. Measures the **complete** workload, including evaluation and reporting, under the same supervisor and Job.
4. The same interpreter and thread configuration as the official run, recorded.
5. Reports total wall time, peak job commit and peak sampled RSS.
6. The C02 fingerprint is unchanged afterwards.

**Pass criterion (proposed):** total ≤ 80 % of 2,700 s (≤ 36 min), leaving margin for a single, non-repeatable official run, and peak memory within the accepted N-C02-2 limit. The rehearsal is **not** scientific evidence.

The reported 15–40 minute estimate is an extrapolation, with roughly 10 minutes of margin at its upper end, before unmeasured evaluation.

## Additional limitations: blocker or accepted limitation?

| Limitation | Assessment |
|---|---|
| A test fails once `approvals/` exists (F4) | **Procedural, not scientific.** Run and record the 101-test suite **before** the approvals files are placed, then do not re-run it. State this in the execution procedure. |
| Unsigned authorization JSON (F1) | **Accepted limitation** of the controlled research environment. The files are bound by exact hashes in the single-run registration; the trust boundary (local operator controls writes) is documented. Signatures are not needed to enforce the registered protocol. |
| Procedure-only held-out separation (F2) | **Accepted limitation.** The held-out data is synthetic and deterministic from a public seed, so its secrecy cannot be cryptographic. What protects the result is that the code and protocol are frozen and fingerprinted **before** the single-use marker. This is enforced. |
| Mocked launch receipts in developer tests (F3) | **Mitigated.** A real Job and pipe chain was executed here, and forged receipt, module-entry and non-owner launches were refused unmocked (R5, R6, J1). |
| Polling-based time enforcement (F5) | **Accepted limitation.** Memory is kernel-enforced; 50 ms polling against a 2,700 s budget is adequate. |

None of these is a genuine scientific-integrity blocker.

## Verdict

**CONDITIONAL PASS** for C02 `c656aa36…`. V1 and V2 are closed; V3 is closed except for decision N-C02-2; V4 is open.

**Official training: NOT yet authorizable.** The remaining blockers are exactly:
1. **V4:** Codex's non-official timing rehearsal, meeting requirements 1–6 above and the pass criterion.
2. **N-C02-2:** a lead decision: accept 4 GiB, or require peak ≤ 4.0 × 10⁹ bytes in V4.
3. **N-C02-3:** the official thread configuration fixed and recorded, identical between V4 and the official run.

When all three are closed, the procedure documented by the candidate (for reference; not executed) is:
1. Re-run the fingerprint check: `c656aa36…`.
2. Run and record the 101 tests **before** placing approvals.
3. Place the three external files in `research/implementation/ai_track_c02/approvals/` (independent review, coordinator decision naming the run ID, C7 attestation), bound to the live fingerprints.
4. Obtain the user's distinct explicit authorization.
5. Run `.venv\Scripts\python.exe -B research/implementation/ai_track_c02/pipeline.py run --mode official --run-id <ID>`.

## Addendum: lead resource decisions and their verification (2026-12-01)

V1 and V2 were accepted as closed by the lead within the disclosed independence scope.

### N-C02-2: memory

**Lead decision:** the scientific limit is **4 GB = 4,000,000,000 bytes**. The C02 Job limit of 4 GiB (4,294,967,296 bytes) is kept as an outer safety ceiling only.

**Can it be enforced without modifying C02? Yes, by an external outer Job.** This is a design finding, not yet executed.

- `FULL.mem_bytes` is hash-bound in the official configuration. Changing it would change C02, so the stricter limit must come from outside.
- C02's supervisor launches the stage child with `CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP` and **no** `CREATE_BREAKAWAY_FROM_JOB`. The environment is inherited through `env=dict(os.environ, …)`.
- Consequently, if the top-level `pipeline.py run …` process is started inside an outer Windows Job, the supervisor and every stage child stay in it. Windows 8 and later nest C02's own per-stage Job beneath it, so `supervised_job()` membership checks are unaffected.

Required external procedure (to be implemented by Codex as a separate, reviewed wrapper outside C02):
1. The wrapper creates an outer Job with `JobMemoryLimit = 4,000,000,000`, `KILL_ON_JOB_CLOSE`, and no process limit. It starts `pipeline.py run` suspended, assigns it, then resumes it.
2. It records, after exit:
   - `PeakJobMemoryUsed` of the outer Job, which is the **measurement definition**: peak committed private memory of the whole tree, supervisor included. This is identical for the rehearsal and the official run;
   - the job-limit-violation notification;
   - C02's own ledger peaks.
3. **Breach behaviour.** The kernel refuses the allocation, the stage fails, and C02 terminates the job and writes `RUN_INCOMPLETE.json`. Publication then stays blocked, because it requires `RUN_COMPLETE`. If the supervisor itself is the process refused, the ledger lacks `stage_end`, and publication is still blocked. Either way the result is fail-closed, recorded as budget-exceeded.
4. **Caveat (ERRATA_C01 measurement notes).** Windows has reported a `PeakJobMemoryUsed` equal to a *refused* allocation's size. A reported peak above 4.0 × 10⁹ bytes together with a limit-violation notification therefore means "breach", not a valid measurement.
5. **Verification required before acceptance:**
   - the V4 rehearsal must run under this same wrapper;
   - one short low-limit negative control must show the outer breach ends in `RUN_INCOMPLETE` and is not published;
   - the wrapper's own fingerprint must be recorded.

**Remaining blocker:** the wrapper does not exist yet and has not been demonstrated. Until it is, the stricter limit is measured only after the fact, not enforced.

### N-C02-3: threads

The lead proposes one computational thread. Effective values were verified with `outputs/verifier_c02_20261201/thread_probe.py`, which imports no C02 code. It ran a SAGEConv fit and a HistGradientBoosting fit in `.venv` (torch 2.15.0+cpu, 32 logical CPUs).

| Setting | Default | With `OMP_NUM_THREADS=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1` |
|---|---|---|
| `torch.get_num_threads()` (intra-op) | 24 | **1** |
| `torch.get_num_interop_threads()` | 24 | 24 (reported pool size) |
| OpenBLAS (two copies) | 24 | **1** |
| OpenMP `libiomp` | 24 / 1 | **1 / 1** |
| OpenMP `vcomp` (scikit-learn HGB) | 32 | **1** |
| OS threads in the process after the work | 99 | **7** |

Findings:
- The three environment variables make every **compute** pool effectively single-threaded. C02 passes the environment through to the stage child.
- The inter-op pool *reports* 24, but no inter-op workers were created in this workload (7 OS threads). It cannot be set to 1 without code, which would be a C02 change.
- **Acceptance condition:** the rehearsal and the official run must record, **inside the stage child**, the intra-op count, the threadpoolctl pools and the OS thread count. They must also show no inter-op workers in the measured workload. The probe values above are not a substitute for in-child evidence.
- Thread settings are **not** part of C02's `environment_fp` (`provenance.environment()` holds versions only). The configuration must therefore be recorded externally, by the wrapper, and compared between the rehearsal and the official run.

### V4: rehearsal design

Codex reports that the literal V4 is infeasible. The FULL train and validation families (F1–F5, F7, F8) overlap every legal smoke held-out family, and the official held-out F6/F9/F10 are forbidden in smoke mode. Codex proposes a split surrogate:
- (a) `select` + `final_fit` under real supervision, with FULL train/validation, `n_base` 60, full epochs, patience and seeds, the smoke seed, and no held-out data;
- (b) `freeze` + `evaluate` benchmarked separately on a legal disjoint smoke configuration of comparable load.

Assessment: acceptable as the "explicitly justified equivalent workload", provided that:
1. (a) contains all 38 planned fits (the 47 neural fit calls, plus tabular arms);
2. (b) evaluates the same number of held-out projects and nodes as Test-A + Test-B at `n_base` 60, three variants, all arms × seeds × both targets, and `boot_n` 2000;
3. the total is reported as (a) + (b) + measured stage gaps, judged against **36 min**, with the memory peak as the maximum of both runs under the outer Job;
4. any unmeasured gap is reported explicitly.

A rehearsal above 36 min needs further review. Above 45 min, above 4.0 × 10⁹ bytes, or an incomplete workload is insufficient.

### Telemetry: closed

Mandatory protocol outputs (§10 and C1–C7):
- primary and secondary metrics per arm, raw and post-processed, per seed with mean and SD: `evaluate.SCALAR` = MAE, RMSE, MedAE, R², P90AE, MAE_zero, MAE_pos, neg_frac, macro-project MAE, aggregate error;
- `by_variant` and `by_contention`;
- paired group bootstrap with `boot_n` 2000;
- C1–C7.

All of these are produced by the single evaluation. **Status: available.**

- **Epoch histories / learning curves.** Not required by the protocol or errata. C02 does not store them, and they are **not reconstructable without refitting**, which is not authorized. They must not be fabricated.
- **Individual per-project rows and per-node predictions.** Not required: only per-project *macro* MAE and project-level bootstrap are required, and both are computed. They are not saved, and **not reconstructable**, because recomputing them needs a second held-out access, which the single-use marker forbids by design.
- Adding either would be a new candidate (C03) and must be decided before the single official run. Recommendation: **not required; close as "not produced".**
- Not checked here: whether the simulator diagnostics `hold_extension_cal` / `nonworking_in_wait_cal` (protocol lines 30–31) appear in the reported outputs.

### C02 status after this addendum

**CONDITIONAL PASS** (unchanged). Official training is **not authorizable** until:
1. the outer-Job wrapper exists, is reviewed, and its negative control is demonstrated (N-C02-2);
2. the V4 surrogate is completed under that wrapper with in-child thread evidence (N-C02-3), meeting ≤ 36 min and ≤ 4.0 × 10⁹ bytes.

## Evidence files (`outputs/verifier_c02_20261201/`)

| File | SHA-256 |
|---|---|
| `c02_fp.py` | `8801dcd50687d9d1fa32cf48ca92e444d99e444641df134f010f64f00af11b53` |
| `v1_unittest.log` (first run, environment error) | `da26be3177bdcee035317d03591e2f9be076b0b84e7d389a1507dbdd860b3780` |
| `v1_unittest_rerun.log` (101 OK) | `a7d591af832e617887fd2fe1fab74f773d72d6f9140fec5c7c74dac28e27d3db` |
| `v2_controls.py` | `0584511c846e0495d9f669b581655beec782c757489a94464fcb87460eef5537` |
| `v2_controls.log` | `d08b657f04efe0c71d1f91927f629b1eb01aa27d65ed95b28dfb05b8a88c3fc8` |
| `v2_controls_result.json` | `65caa454a25d3b843f4a18670f7c97d5a898a28652fe4330ed58e3f46fca79bd` |
| `v2_live_supervision.log` | `1471b27f72612524cc7b6fff5f325aa72f0c51241ddeda65b0a341101d304f05` |
| `v2_c01_controls.log` | `b1379c1d239f72d46d5c7b5a736726046b248c6a773a4c8873c8c1e9325c068d` |
