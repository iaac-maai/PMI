# Proposed handover entry for Codex (to review and integrate into `docs/development_handover.md`)

Prepared by the Claude Code lead session on 2026-12-01 (revision 2). `docs/development_handover.md` was **not** modified, because ownership belongs to Codex. Paste the section below after review.

---

### 2026-12-01: manual walkthrough record, W2 run-book row, Request A independent review, manifest transaction status (uncommitted)

- **Manual walkthrough (V3b/M2).** Record (rev. 2): `docs/verification/2026-12-01_manual_walkthrough_acceptance_record.md`. Lead, Edge for Business 158.0.4370.45.
  - **Fallback, confirmed by the lead (screenshots):**
    - OPTIMAL 20,295/20,295;
    - COL-REBAR → column, 7 activities, 04 Jan 08:00–08:25;
    - CET in the date counter;
    - Clear selection then all green and 21 completed.
  - **26 dependency links: data/script-verified, not counted by hand.** The viewer has no link counter. The data holds 26 (`outputs/t03-bundle`: schedule, viewer and round-trip each 26 unique pairs). `test_milestone.py` lines 49/77 assert 26, and rehearsals 20261129/20261201 rendered 26 `.edge` elements.
  - **R0 5-minute replay, confirmed by the lead (screenshot):** banner, 88 pending, eligibility false, 3 elements, OPTIMAL 14,850/14,850 elapsed min, final 14 Jan 15:30 CET, CPM = CP-SAT, 0 active / 21 completed, all green.
  - **S4 table:** all 9 rows confirmed.
  - **Outstanding (V3b OPEN):** the window mode actually used (not inferred), and an uncropped fallback "0 active" counter.
  - **M2:** all elements confirmed; formal closure is the lead's call.
- **Lead decisions:**
  - V4, N1 and N3 closure accepted.
  - The existing CET display is accepted; no viewer change and Stage 5.4D is unmodified.
  - W1: actual and intended modes are documented separately.
  - W2 accepted: a documentation-only §5 row in `docs/demo_runbook_2026-12-03.md` (banner missing → stop; do not present as validated; check application and reference data; use the validated fallback only with its banner visible).
  - W3–W6 deferred.
- **Request A independent review:** `research/validation/autonomous_verifier/2026-12-01_request_A_independent_review.md` (`040ca21d…`, Opus verifier). **Verdict CONDITIONAL PASS**, for technical correctness for registration only.
  - **Reproduced by the verifier:**
    - adapter `2939b05f…` = Candidate 03 snapshot;
    - rollback `f6565431…` = manifest entry = HEAD blob modulo CRLF;
    - diff +160/−24;
    - baseline 83/83, with FAIL only on integrity drift;
    - integrity: 1 CHANGED + 179 ADDED;
    - provenance 9/9;
    - `test_generalized_production` 19/19;
    - pre/post R0 digest files identical, with the 5-minute values equal to the registered ones;
    - demo helpers unchanged, milestone 2/2 in Edge;
    - the R0 code path is unchanged by reading.
  - **Not reproduced:** the regeneration of the six R0 artifacts, the 131 targeted tests, and the multi-segment control script.
  - **Conditions:**
    - **V1 (blocking):** regenerate the six R0 artifacts (5- and 15-minute) with `2939b05f…` into a fresh temp dir and match them to `r0_pre_edit.json` and the registered 5-minute digests.
    - **V2:** registration only as an authorized atomic transaction, followed by a baseline COMPLETE_BASELINE_PASS and 9/9; the review is void if the adapter bytes change.
  - **Findings:**
    - **RA-02:** generalized-path segment timestamps are unvalidated, and the re-import check is tautological.
    - **RA-03:** `KeyError` instead of `ValueError`, still fail-closed.
    - **RA-04:** the in-process receipt is an integrity control, not a security control.
    - **RA-05 / RA-08:** departure from spec revision 2, and `development_handover.md:313` still says "Not modified". **Codex: please correct that line.**
    - **RA-06:** export-gate test gaps.
    - **RA-07, RA-09–RA-11:** info only.
- **Manifest transaction:** preview `docs/proposals/2026-12-01_manifest_transaction_preview.md`; additions list `docs/proposals/2026-12-01_manifest_additions_179.sha256` (`96524753…`).
  - **Lead decision:** T1 DEFER; T2 preferred, conditional on an unconditional independent Request A PASS and explicit execution authorization; T3 NOT AUTHORIZED; 2,400 excluded; `apply_atomic.py` not to be run; Candidate 03a / constant separately unauthorized.
  - **Status:** Request A is CONDITIONAL, so **the revised T2 preview was not prepared**.
  - **Constant scope:** `MANIFEST_SHA256` is read only by `prepare_preflight` (S4 preflight CLI, `s4_application.py:200`). No baseline suite, activation check, integrity/provenance script, guard or test reads it; the tests inject the evidence.
  - Nothing applied. Manifest 2,218 / `b321a33e…`.
- **Unchanged:** manifest, constant, adapter, source and configuration. No commits or pushes. Candidate 02/03, Request A/B and D8 are not approved. D13 is active, and all 88 approvals are PENDING.
