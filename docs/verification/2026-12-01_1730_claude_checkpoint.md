# Claude verification checkpoint, 2026-12-01 17:30

Branch `development/pmi-autonomous`, HEAD `5e6efccf5e4bf75ccb822b405a26b6743c093f5c`. No commits, pushes, merges or main-worktree changes. D13 active. All 88 approvals PENDING. No official execution, no approval files (`research/implementation/ai_track_c02/approvals/` and `outputs/ai_track_c02/` both absent, MEASURED 17:30).

## 1. Recovered state

| Item | State |
|---|---|
| Phase 1b rev2 report (`research/validation/autonomous_verifier/2026-12-01_c02_launcher_review_phase1b_rev2.md`) | **Does not exist yet.** Independent verifier launched in background. Nothing is consumed until it reports. |
| Launcher manifest rev2 (complete, `sha256sum`) | `b76ee8f75a144d66822130edf9ee2e6f9f9b861cc7827d8db30f1d651a504253` (matches abbreviated `b76ee8f7…4253`). Rev1 manifest preserved in `history/LAUNCHER_MANIFEST_rev1.json`. |
| Launcher fingerprint rev2 | Claimed `877d32d3…2b`. **Not yet independently recomputed**: pending phase 1b. Phase-1 fingerprint `ec6b6419…` belongs to rev1. |
| Launcher files (rev2, measured) | launcher.py `fdc1c99b…`, launcher_classify.py `4483e189…`, launcher_constants.py `b7363373…`, launcher_preflight.py `b27228c2…`, launcher_receipt.py `a7c70e52…`, launcher_threads.py `03b73928…`, launcher_winjob.py `d8ea9934…`, README.md `e84257ae…`, DEV_TEST_RESULTS.md `4d74cc2b…` |
| Frozen C02 `c656aa36…` | Claimed; recompute pending (phase 1b). |
| Phase 2 scratch scripts | Exist at `%TEMP%\pmi_verifier\scripts`: vc01–vc07, vpayload, snapshot. Not executed, not hash-pinned. Written against rev1; re-inspect against rev2 before any pin. |
| Codex handover | Read: `outputs/dec03_codex_recovery_20261201/CODEX_1730_HANDOVER.md`. |

## UPDATE 17:3x: independent runtime controls complete (verifier-executed; I inspected every script and diff, pinned hashes, and read the reports)

Reports (verifier): `research/validation/autonomous_verifier/2026-12-01_c02_launcher_phase2_rev2.md` + `_addendum_r2_reruns.md`, `2026-12-01_O4_A5_results.md` (failed first attempt, kept) and `2026-12-01_O4_A5_results_r2.md`. RV-01: guard regression 70 tests OK (1 skipped); allow-list route check 0 mismatches (exact commands only; extra args, missing `-I`, chaining, substitution, traversal, unpinned scripts, `-c` refused). The guard is not an OS sandbox; vc01–vc05 have no write tripwire (residual risk, disclosed).

### U1. Phase 2, control by control (launcher rev2 `877d32d3…`, C02 `c656aa36…`; all MEASURED by the verifier unless stated)

| Control | Result |
|---|---|
| Developer tests from repo root | 74 run, 73 passed, **1 skipped (symlink, WinError 1314: UNEXECUTED)**; not 74/74 |
| Decimal 4,000,000,000 B limit, effective read-back | vc01 34/34: 3,999,997,952 in the receipt and read from INSIDE the Job; flags job-memory + kill-on-close, no breakaway |
| Low-limit refusal; zero-allocation; below-limit no false positive | vc01 34/34 (256 MiB under 128 MiB refused, classed MEMORY_BREACH_CONFIRMED) |
| Nested Job, suspended assignment, verify before resume, no-breakaway | vc02 original 32/35 (script race), **r2 37/37**; leaf in outer Job; breakaway attempts failed except through the venv redirector (see O-1) |
| O-1 redirector breakaway | A breakaway from the base interpreter succeeded; the launcher's sampler saw that child in the outer Job and the Job ended empty. Closed for this topology and run |
| Strict outer deadline, sequential stages, tree kill, no orphans | vc03 25/25 (dev-mode short deadlines run the same code; official pin 2,700 s checked in vc06). **Untested: a real 2,700 s run.** False-kill window from startup overhead not measured |
| Thread telemetry, env equality vs independent self-reports, >15 label, consequence text | vc04 46/46; consequence text verbatim equal to §4.9 item 4 |
| Markers, publication refusal, exit code not the success signal | vc05 57/57 |
| Official refusal paths | vc06 original 92/93 (shell had `PYTHONSTARTUP`: launcher correctly refused), **r2 93/93** with PYTHON* scrubbed. **Runbook: official launch only from a shell with no `PYTHON*` variables** |
| Traversal, UNC, drive-relative, junction/reparse rejection, receipts for forbidden destinations | vc07 78/78 |
| Symlink control | **UNEXECUTED.** Residual risk judged low (reparse attribute checked on path and ancestors; junction control passed; realpath must land in an allowed root); no privilege elevation |
| Protected state before/after | launcher, C02, protocol, errata hashes unchanged; `approvals/`, `outputs/ai_track_c02`, receipts root absent; no `__pycache__`; stray-process check not possible with permitted tools (indirect evidence clean) |

Failed first attempts (vc02, vc06, vo4) were control-script defects, not launcher or C02 defects; all kept as evidence.

### U2. O4 scratch regression (mirror of C02 + original `ai_track`; real trees unchanged)
`vo4r2`: 26/26 checks, **Ran 101, failures 0, errors 0, skipped 0, final line `OK`**, 56.3 s, log SHA-256 `7d7bf94c0ef5b87fddc0d8e03b4467fddbc665a17c8f575a305408ec428d2dc3`. Supplementary `--audit-run`: 27/27, Ran 101, OK, no write outside the evidence tmp. Candidate and mirror bytes unchanged; no approvals, no `outputs/ai_track_c02`. Note: the log parser counted 89 of 101 verbose result lines (12 tests print on the result line); `Ran 101` and `OK` are the authority. Not run in the real tree by decision. This is the required pre-approval run; the earlier successful runs are not substituted. It must remain before any `approvals/` exists; repeat at launch if bytes change.

### U3. A5 thread-equivalence control (authorized; MEASURED within the tested configuration only)
Smoke seed, 3 train and 3 validation samples, 3 epochs, arm A5, one seed, one host. A = V4-style setters (intra 1, inter 1, no policy variables). B = official external environment (nine variables, no setters): intra 1, **inter-op reported 24**. Result in both runs: initial and final `state_dict` hashes identical (`19becfb4…`, `6f5eaf00…`), all 28 tensors bitwise equal, predictions, batch losses and validation MAE identical (max abs diff 0.0). Run 4 (children `-B`, `PYTHONHASHSEED=0` effective) equals run 3 (`-I`), so the hash seed did not change results here. Thread observation: A, with no policy variables, reached 30 OS threads (34 incl. stub); **B reached 8 (12 incl. stub) despite inter-op 24**, consistent with the inter-op pool not being materialized. So a B-like process meets the ≤15 criterion; an A-like one would not. Caveats: tiny graphs may never start parallel regions, so this is weak evidence on sensitivity; sampler median interval was about 62 ms, not 50 ms; the official stage children also run HGB/OpenMP and Ridge, not exercised here. Not universal equivalence; no A-vs-A repeat was needed because A and B matched.

### U4. Scientific vs production blockers (evidence for independence)
- **Independent by evidence:** every C02 / launcher / protocol / errata / O4 / A5 hash and control reads only `ai_track_c02`, `ai_track`, the launcher tree, `.venv`, and `%TEMP%\pmi_verifier`. None reads `stage5_4c`, the production integrity manifest, the S4 intake or `pmi_core`. The stage5_4c access denials, 6/9 provenance and the S4 support-edge defect therefore do not change any measured scientific prerequisite.
- **Coupling that remains:** shared host and `.venv` interpreter; the guard infrastructure; Codex CPU use (suspended during controls). Not waived: the production integrity verdict stays BLOCKED; the support-edge defect stays OPEN (I confirmed the loss point by code reading: `dependency_edges` emits only nested `dependency` records, the addendum writes confirmed links only into `intake.dependency_candidates`; I have not re-run Codex's probe). No S4 scheduling authorized; D13 active.

### U5. Updated O1–O6 register

| Gate | Status | Independent acceptance |
|---|---|---|
| **O1** launcher, fingerprint, independent review, low-limit and zero-allocation controls through the launcher | Phase 1b static CONDITIONAL PASS; Phase 2 executed (above), all controls pass after control-script fixes; symlink UNEXECUTED with residual-risk note | **Executed and passed with disclosed limits. Final independent acceptance report pending** |
| **O2** thread policy | **APPROVED by the coordinator**, §4.9 rev. 1 verbatim, external route, C02 frozen | Coordinator decision recorded; A5 measured equivalence supports it within the tested configuration |
| **O3** attestation (a)(b)(c), ≤15 criterion, consequence text | Implemented; vc04 46/46 against independent self-reports; real official stage children (PEB reads, four stages) first exercised in the official run | Executed and passed on disposable payloads; final report pending |
| **O4** 101-test scratch regression | **Done** (U2): 101/101, 0 skipped, OK, bytes unchanged | Done, verifier-executed; I confirm the encoded criteria match R2 §7 O4 |
| **O5** re-verify fingerprints, absence of approvals/outputs, external launcher hash | Satisfied as of now (checked before and after every control) | **Must be repeated immediately before launch** |
| **O6** unconditional acceptance of O1–O5, then separate authorization of run `phasea-c02-official-01` | **NOT AUTHORIZED** | Pending: final independent acceptance report, O5 repeat, coordinator authorization |

### U6. Remaining before an authorization request
1. Verifier's final consolidated acceptance report for O1–O5 (static + Phase 2 + O4 + A5), with all limits.
2. Three inert approval templates prepared (`REVIEW_ATTESTATION.json`, `COORDINATOR_AUTHORIZATION.json`, `C7_LEAKAGE_ATTESTATION.json`), bound to C02 `c656aa36…`, protocol `fb8da0e3…`, errata `d47aee69…`; never placed in `approvals/` before authorization.
3. Optional, recommended, not run: the first real exercise of the launcher with real C02 stage children (PEB reads, four-stage expectation, `pipeline.py status`) exists only as mocks and refusals. A launcher dev-mode run of C02 in **smoke** mode inside a scratch mirror would test that without touching the official gate (it must not use the real repo, because C02 would create `outputs/ai_track_c02`). Needs the coordinator's decision; not required by O1–O6.
4. Shell hygiene and quiet host at launch: no `PYTHON*` variables, no other heavy workloads (Codex, geometry, tests).

### U7. Proposed official launch command and prerequisites (NOT executed; not authorized)
From the repository root, in a shell with no `PYTHON*` variables and nothing else running:
`.venv/Scripts/python.exe -B research/implementation/ai_track_c02_launcher/launcher.py --mode official --run-id phasea-c02-official-01 --thread-policy-revision1-approved --expect-launcher-fp 877d32d3617432b2de6304fb16011e00a1bc791a8d7b6ed3121953d051f72b2b`
The launcher then runs, inside its Job: `.venv/Scripts/python.exe -B research/implementation/ai_track_c02/pipeline.py run --mode official --run-id phasea-c02-official-01`.
Prerequisites: explicit coordinator authorization (O6); the three real approval files created only then, with the live fingerprints; O5 repeated and external `sha256sum` of the launcher files just before; deadline 2,700 s strict (false-kill risk accepted); receipts under `outputs/ai_track_c02_launcher_receipts/`; official outputs under `outputs/ai_track_c02/`. Outcomes: incomplete or timed-out runs are reported as they are; no automatic relaunch; thread label per §4.9 item 4; no repeat held-out evaluation.

## SCIENTIFIC CHECKPOINT AT UI/UX REASSIGNMENT (coordinator decisions recorded; scientific work PAUSED; O6 NOT AUTHORIZED)

- **Smoke control DEFERRED, unexecuted.** Script `vsmoke_launcher_c02.py` (SHA-256 `9e84032df1d4bdee37e28431ca0d349e0ac229b3cc1e26d47b3e6338ee73f226`, authored, never run, **not pinned**), design note `research/validation/autonomous_verifier/2026-12-01_smoke_integration_design.md`. Limitations: **L1** the launcher's dev token screen refuses the literal inner command (path contains `ai_track_c02/`); **L2** dev `--run-dir` is refused inside C02/`outputs/ai_track_c02`, so the launcher cannot judge C02 markers or publication in dev mode. The proposed `-m ai_track_c02.pipeline` invocation needs separate review and authorization; **D1–D5 not authorized**; no launcher change or new revision. Consequence: the real C02 stage-child path has **not** been exercised through the external launcher, and the official completion/publication logic (markers, `pipeline.py status`, four-stage expectation) remains unexercised through that route. Not a mandatory O1–O6 requirement.
- **Inert approval templates: DONE** (`research/validation/autonomous_verifier/approval_templates_inert/`): REVIEW_ATTESTATION `c2eb3644…9eec`, COORDINATOR_AUTHORIZATION `6b05e52f…991f`, C7_LEAKAGE_ATTESTATION `67ced1c2…0388`; fingerprint-bound, every claim a refused placeholder; C7 items 8–10 are attestations of procedure.
- **Consolidated O1–O5 independent acceptance report: OUTSTANDING** (not written). **Verifier-executed evidence:** phase 2 (vc01–vc07, with r2 reruns), O4 101/101 (log `7d7bf94c…2dc3`), A5 bitwise equal. **Static evidence:** phase 1b code reading. **Developer evidence:** 74-test suite logs.
- **Frozen fingerprints:** launcher `877d32d3617432b2de6304fb16011e00a1bc791a8d7b6ed3121953d051f72b2b`; C02 `c656aa3677b4ebcb92a9e6a4ccb12a7e9963bc4017bf49c46f0a9f45bd18b3f5`; protocol `fb8da0e3…124a`; errata `d47aee69…e57c`; launcher manifest `b76ee8f75a144d66822130edf9ee2e6f9f9b861cc7827d8db30f1d651a504253`.
- **Proposed official command, unchanged and NOT authorized:** see U7 below.
- **Open O1–O6:** O1/O3 executed-and-passed with disclosed limits, final acceptance report pending; O2 approved; O4 done; O5 repeat at launch; O6 not authorized.
- **Not executed anywhere:** official training, held-out access, active approvals. D13 active; 88 approvals pending.

## UPDATE 17:3x: independent runtime controls complete (verifier-executed; I inspected every script and diff, pinned hashes, and read the reports)

### 1a. Update: phase 1b rev2 landed (independent verifier hand-back; I have not yet read the full report)

Report: `research/validation/autonomous_verifier/2026-12-01_c02_launcher_review_phase1b_rev2.md`. Verdict **CONDITIONAL PASS (static)**; runtime controls **NOT VERIFIABLE**; no blocker found.
- MEASURED by the verifier: launcher fingerprint `877d32d3…f72b2b` reproduced from a hand-built preimage; manifest `b76ee8f7…` matches; C02 `c656aa36…`, protocol `fb8da0e3…`, errata `d47aee69…` reproduced; `approvals/`, `outputs/ai_track_c02` and the receipts root absent; L-N5 consequence text word-for-word equal to §4.9 item 4.
- ESTIMATED (code reading and developer logs, not verifier runs): L-B1, L-B2, strict 2,700 s deadline from before Job creation, redaction. Developer logs 74 run / 73 pass / 1 skip; tests not re-run by the verifier (the guard blocked the interpreter route from `research/implementation`; not worked around).
- Symlink control (WinError 1314) NOT EXECUTED; reparse points fail closed by code, junction control passed in developer logs. Declined L-N7 and L-N12–L-N15 accepted with that label.
- vc01–vc07 inspected, pins listed in the report, not run.
- Conditions V1–V5: re-run tests from repo root; decide whether to authorize phase 2; accept 2,700 s false-kill risk; repeat hash check before launch; re-review after any launcher edit.
- Effect on O1/O3: static part satisfied conditionally; independent execution still open. Neither is closed.

### 1b. Coordinator decisions recorded (received in this session; the coordinator's own messages)

- **O2 APPROVED:** §4.9 revision 1 exactly as in §2 below, without amendment. Frozen C02 preserved; the in-code alternative is not implemented. Accepted limitations: external monitoring does not establish PyTorch internal settings; threads shorter than 50 ms may be unobserved; ≤15 is a heuristic; equivalence is ESTIMATED from code inspection and proxy measurement; no bitwise identity with V4. Accepted consequence (item 4): no retry, no suppression, label "thread policy not confirmed", V4 runtime comparability withdrawn; not to be modified after results.
- **Strict 2,700 s outer deadline and false-kill risk: APPROVED.**
- **RV-01 route: AUTHORIZED with restrictions.** Guard regression 70 tests OK (1 skipped); allow-list route check 0 mismatches (VC01–VC07 accepted; extra arguments, missing `-I`, chaining, substitution, traversal, unpinned scripts, `-c` refused).
- **A5 equivalence control: AUTHORIZED** (smoke seed, minimal non-official configuration, two fresh processes: A V4-style explicit intra/inter-op 1/1; B official external environment, intra-op 1, default inter-op).
- Phase 2, O1/O3 execution and O4 scratch regression continue. **O6 NOT AUTHORIZED.** No official training, held-out access or active approvals.

## 2. Exact §4.9 thread policy, revision 1 (verbatim from R2 report §4.9; **O2 not approved**)

> **Phase A C02 official thread policy (revision 1, replaces the "identical thread configuration between V4 and the official run" condition and the in-child thread-recording condition of `docs/verification/2026-12-01_phaseA_C02_conditional_closure.md`).**
> 1. All numerical compute pools of every official C02 process are single-threaded. The outer launcher establishes this by setting, in the environment passed to the root process before the interpreter starts: `OMP_NUM_THREADS=1`, `OMP_THREAD_LIMIT=1`, `MKL_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1`, `NUMEXPR_NUM_THREADS=1`, `VECLIB_MAXIMUM_THREADS=1`, `BLIS_NUM_THREADS=1`, `OMP_DYNAMIC=FALSE`, `MKL_DYNAMIC=FALSE`. C02 itself sets `CUDA_VISIBLE_DEVICES=""` and `PYTHONHASHSEED=0`. No startup module, `sitecustomize`, `.pth` file, venv change or C02 change is used.
> 2. **Documented deviation.** The V4 rehearsal also called `torch.set_num_threads(1)` and `torch.set_num_interop_threads(1)` inside each stage. Frozen C02 `c656aa36…` does not. In official stage children, Torch therefore reports its default inter-op pool size (24 on this host) instead of 1. This deviation is accepted because:
>    - the registered execution path is eager PyTorch with no TorchScript, `torch.jit.fork`, `torch.futures`, `torch.compile`, DataLoader workers or pin-memory threads, so no work is submitted to the inter-op pool;
>    - the intra-op count, which governs kernel parallelism and reduction order, is 1 in both the rehearsal and the official run.
>
>    No numerical or runtime effect is expected. Bitwise identity with the rehearsal is not claimed.
> 3. **Attestation.** In-child Torch and `threadpoolctl` counts are not available from frozen C02. The launcher records instead:
>    - (a) the exact environment passed to the root;
>    - (b) the thread variables in each stage child's environment, read externally at first sample;
>    - (c) each stage child's OS thread count at every 50 ms sample, with its maximum.
> 4. **Pre-declared criterion.** The policy is confirmed for the run if (b) equals (a) for every stage child and the maximum sampled OS thread count of every stage child is ≤ 15. The threshold is about twice the 7 threads measured in the env-only probe, and well below the roughly 30 that a materialized 24-thread pool would produce. If the criterion fails, the run is not retried and its scientific results are not suppressed. The result is reported with the label "thread policy not confirmed", and runtime comparability with V4 is withdrawn. This consequence is fixed before execution and may not be changed after results are seen.
> 5. Thread settings are not part of `environment_fp`. The launcher receipt is the authoritative thread record.

**Equivalence assessment (from the verifier's R2 analysis; limits stated).**
- Intra-op is 1 in both rehearsal and official run, so kernel parallelism and reduction order match. Inter-op only executes work submitted via `at::launch` (TorchScript fork, futures); the registered path is eager with `num_workers=0`. Expected numerical and runtime effect: nil (ESTIMATED).
- Corroboration: a proxy probe (SAGEConv training plus HGB) showed inter-op 24 but 7 OS threads, against 99 with default env (MEASURED, proxy only, not C02 code).
- Not verified against the installed PyTorch 2.15.0 binary: lazy creation of the inter-op pool, and absence of an env variable for inter-op size.
- Limitations: external OS thread counts do not prove PyTorch settings; they bound what ran. Env variables configure BLAS/OpenMP pools, not Torch inter-op. Threads shorter than 50 ms can escape sampling. The ≤15 threshold is a heuristic (about twice 7). The optional non-official control (fit A5 twice with and without `set_num_interop_threads(1)`, compare state_dict hashes and OS thread counts) has not been run.
- Alternative if rejected (§4.10): a separately reviewed new candidate adding `torch.set_num_threads(1)`, `torch.set_num_interop_threads(1)` and in-child telemetry; new fingerprint, repeat of the 101 tests, re-bound templates; V4 need not repeat.

**Coordinator decision O2 required.** Approving the thread policy is not authorization to train.

## 3. O1–O6 register (R2 report §7; statuses as of 17:30)

| Gate | Exact requirement | Verdict now | Evidence | Blocker | Decision needed | Independent acceptance |
|---|---|---|---|---|---|---|
| **O1** (V3M-1) | Launcher implemented, fingerprinted, independently reviewed, with launcher-level low-limit and zero-allocation controls | Developer-satisfied (rev2: 74 tests, 73 pass, 1 skip WinError 1314). Phase 1 on rev1 found L-B1, L-B2 (blocking). Rev2 not yet independently reviewed | `outputs/c02_launcher_dev_20261201/`, phase 1 report | Phase 1b rev2; phase 2 controls through the launcher (VC01 low-limit and zero-allocation, VC02 nested Job); guard route RV-01 | RV-01 route; outer deadline policy (§4) | **No** |
| **O2** (V3T-1) | Lead approves §4.9 text verbatim, or chooses §4.10 | Awaiting coordinator | §2 | Approval | Exact wording | **No** (policy decision) |
| **O3** (V3T-2) | Launcher implements attestation in policy items 3–4 | Developer-implemented; L-N5 reported fixed, unverified | Phase 1 §2.4 | Phase 1b confirm L-N5; phase 2 VC04 | Depends on O2 | **No** |
| **O4** | Pre-approval 101-test run in a disposable scratch mirror of C02, C01 and original trees. From scratch root: `C:\Users\Chloe\PMI\PMI\.venv\Scripts\python.exe -I -B -m unittest discover -s research/implementation/ai_track_c02/tests -v`. Requires 101/101, 0 skipped, unchanged candidate bytes, logs and hashes preserved, run before `approvals/` exists | **Not done.** Earlier runs do not count | none | Execution route and prerequisite gates | RV-01 route | **No** |
| **O5** | Re-verify `c656aa36…`, protocol `fb8da0e3…`, errata `d47aee69…`; `outputs/ai_track_c02/` and `approvals/` absent; external `sha256sum` of launcher files (L-N7) immediately before launch | Absence MEASURED 17:30. Fingerprint recompute pending; repeat at launch | this file | Repeat at launch | none | **No** |
| **O6** | Unconditional independent acceptance of O1–O5, then distinct explicit user authorization of run ID `phasea-c02-official-01` and procedure | Not met | none | O1–O5 | One final authorization | **No** |

A developer PASS is not counted as independent acceptance.

## 4. Coordinator decisions: PROPOSED, pending confirmation

I found no authorization record with the exact wording, so these are recorded as proposed only:
- Strict 2,700 s outer deadline from before Job creation; startup counts; no 120 s allowance; workload termination before cleanup and receipt; cleanup time recorded separately; deadline never reset between stages. This differs from the verifier's phase-1 recommendation (≥2,820 s backstop). **Risk:** C02's internal clock starts at its first ledger entry, so an internally compliant run may be killed externally. The outcome would be an incomplete single attempt, not retried. It is an additional conservative execution constraint, not a protocol change; frozen protocol and errata untouched.
- Unique non-overwriting attempt directories; receipts under `outputs/ai_track_c02_launcher_receipts/`; redaction of unrelated env values keeping policy variables; stray temp folders kept as defect evidence; no deletion of history.
- Skipped symlink test acceptable in principle only if the reviewer establishes fail-closed reparse-point behaviour, junction controls pass and residual risk is acceptable. It stays UNEXECUTED; no privilege elevation.

## 5. Production and integrity blockers (Codex-reported; independent disposition pending)

- The unreadable `stage5_4c` paths and 6/9 registered provenance concern the production (S4/IFC4D) tree. They do not appear to touch C02, the launcher or the official-experiment gates, but that is a hypothesis: phase 1b and O5 recompute the C02, protocol, errata and launcher hashes directly. They are **not waived**: they block T2 and any combined baseline or integrity verdict.
- Zero support edges: confirmed by Codex's intake report (caveat C1). Its acyclicity and "16 endpoints redundant" claims rest on a **reconstructed** graph, not the repository-compiled graph.
- Request A, Request B, Candidate 03, T2: unaccepted. Runtime verification NOT VERIFIABLE until the execution route exists. T2 needs an accepted inventory; do not apply.

## 6. Nandini horizontal joints: provisional verdict

Developer evidence (Codex; not independent): original R1 refused; rev2 differs only by two added `contract_version` leaves; R2 accepted; 24 supersessions; 36 links (16 V1, 20 V2); 176 traceable facts; 16 horizontal RELEASE→POUR orderings redundant and acyclic on a reconstructed graph. I read the report; I have **not** re-run it.

Provisional position: **CONDITIONAL**. The declaration content is acceptable as a hypothetical, untimed declaration. The compiled-graph verdict is **open** because the repository projection emits 0 support edges. On the reconstruction, Nandini's point holds: the endpoint ordering adds nothing, and the preparation and inspection nodes carry the obligation, untimed (L4) and unordered against slab FORM (L1). No REBAR endpoint; no dependency removed; L1–L4 retained. An independent re-run of the reconstruction is not started. The prepared message (`2026-12-01_message_to_Nandini_rev2.md`) can go if it says "declaration accepted as hypothetical input; compiled-graph review open".

## 7. Next actions

1. Consume the phase 1b report; re-inspect vc01–vc07 against rev2; list hash pins and isolation gaps.
2. Phase 2 and O4 only after the guard route is confirmed; otherwise NOT VERIFIABLE.
3. Independent compiled-graph review for Nandini; presentation review and Q&A guide (not started).

## 8. Decisions needed from the coordinator

O2 exact wording; confirmation of the strict 2,700 s policy; the RV-01 execution route. A single official authorization comes later, only after O1–O5.
