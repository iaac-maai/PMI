# Independent verification request: jury-plus candidate

Verifier: Codex (reserved for independent verification). Candidate: `outputs/pmi_dec03_jury_plus/` (fingerprint in `FREEZE_FINGERPRINT.txt` once frozen). Position to test: *Computational functionality is demonstrated; engineering validation is not yet achieved.* D13 active; 88 approvals pending.

Please verify independently (do not rely on my results):
1. R1 and the earlier releases are byte-unchanged (manifests in their folders).
2. Predict: R1 status-code policy intact; trace bound to request; actual weights (sha256 67eecf4e...95632c); numpy reference equivalence; Sl.no 12 rejected.
3. Project Memory: immutable revisions/decisions (triggers), content-addressed store, duplicate and reversion handling, restart recovery, concurrent GETs (earlier intermittent 500s were from one shared SQLite connection; now per-thread).
4. Roles: confirm they are labelled non-secure and that no route approves engineering items or changes D13.
5. Lifecycle: stage statuses and programme are operator-declared; invalid ranges, open-ended and overlapping stages; original baseline preserved; proposals need a reason; adoption explicit; identical files produce no recommendations; no fabricated dates (demonstration programme labelled).
6. Client: actual IFC meshes visible without re-upload at 1920x1080, 1600x900, 1366x768 (root cause in JURY_PLUS_HANDOVER.md).
7. Wording: MLP described as 40 development rows from 39 project IDs (32 fitting, 8 validation), unit unverified. The 39-ID figure should be recounted from the training file.
8. Authenticated R0 still loads and plays; scheduling remains unavailable for non-R0 models.

Known gaps and unauthorised decisions: see JURY_PLUS_HANDOVER.md and KNOWN_LIMITATIONS.md. Developer evidence: dev_controls/correction_suite.py, restart_verify.py, jury_plus_browser_suite.py, connector_checks.py, the unit suites (112 tests).
