<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 (correction-closure
re-review of T09, T12 and the S3/S4 handover §6, as committed in defc09a), saved by the lead developer in
docs/verification/ (storage approved by the project lead). The verdict, findings table and limits are
verbatim; the evidence table is condensed. NF1–NF9 are routed to their owners before the Phase 1 tests
are written.
-->

# T09 / T12 / §6 correction closure: independent re-review

Reviewer: pmi-independent-verifier · 2026-11-29 · corrections reviewed at `defc09a` (branch HEAD at the time: `f45eb0c`; neither later commit touches the reviewed documents) · Mode: read-only · Scope: planning documents only, `hypothetical_fixture_only`, evidence level 1.

**Verdict: ALL BLOCKING CORRECTIONS CLOSED.** C1–C5 are closed. N1, N3, N4 and N5 are closed. N2 and N6 are partly closed. There are 9 new findings, all non-blocking; NF1 should be fixed before the §7 item 2a tests are written. This verdict concerns whether the evidence reproduces. It is not engineering acceptance: no tolerance is accepted, all 88 approvals stay PENDING and AP-TOL is unset.

## Evidence (condensed)

- **C1:** `classification.py:18` (FAMILIES = {COL, BEAM, SLAB}), `:47-54` and `:72-73`, and `engine.py:137-140` match T12. The explicit rule and test T-CM-12 are present.
- **N3:** branched CPM formulas re-derived from `engineering.py:178-188`; 14 activities and 17 edges confirmed.
- **N5:** S4 beam bodies 0.3 × 0.3 m; 0.504 and 0.495 m³ hand-checked.
- **C2:** every cited log number is present in `outputs/t09/logs/` (cube at 1e-6 is OVERLAP_SMALL with volume 1.0e-6; S4 at ±1e-6 has area 0.18; cube at 1e-5 with ε = 1e-5 is CONTACT). The §4 "Prototype limits" text matches `t09_narrow.py`. The float64 magnitudes were confirmed by hand.
- **N1:** `engineering.py:94` confirmed.
- **N2:** 8 of 8 script hashes match `scripts_sha256.txt`, and 7 of 7 spot-checked §3 results match their logs.
- **C3, C4, C5, N4:** closed in the handover §6.
- **D12 and D13** wording is intact, with no approval, AP-TOL or "validated" claims.

## Findings

| ID | Severity | Owner | Finding / action |
|---|---|---|---|
| C1–C5, N1, N3, N4, N5 | Closed | — | Evidence above. |
| N2 | Partly closed, non-blocking | BIM specialist | See NF4. |
| N6 | Partly closed, non-blocking | lead | See NF8. |
| NF1 | Non-blocking for the plan; resolve before the 2a tests are written | BIM specialist | T09 §7 item 2a: (a) "identical contact area across families" cannot hold, so it should read "identical classification; contact area equal to each family's analytic value"; (b) state the expected result at nominal d = ε_L, which evaluates to above ε_L in float64. Either apply the rule to the achieved d, or use representable test offsets. |
| NF2 | Non-blocking overclaim | BIM specialist | T09 §5.4: "Floating-point noise can therefore never create or hide a contact" contradicts §4 and R6. Qualify it as "except within float error of \|d\| = ε_L (R6)". |
| NF3 | Non-blocking | BIM specialist | T09 §5.4 lists the differences between tolerances incompletely: they also differ at d = 1e-5, and the area drop also occurs at ε_L = 1e-5. T09 §0 should cite N7b. |
| NF4 | Non-blocking | BIM specialist | `clash_intersection_many` is listed as V but not probed in any log; "logs reproduce every number" is too broad; the log shows 2.1 s, not "≤ 2 s", so write "about 2 s". |
| NF5 | Non-blocking, cosmetic | BIM specialist | T09 §4: the float expressions evaluate to negative values (write the absolute value). The values are not persisted; persist them or label them. |
| NF6 | Non-blocking (C3 residual) | lead | Handover §6 "matched the expected classification on all listed controls" is too broad: the face/edge split is not implemented and N7b is undefined. |
| NF7 | Non-blocking | construction-planning specialist | T12 clarity: "CR11 candidate" should read "CR11 foundation-name match"; state that CR11 + CR06 gets UI07 and not UI06 (chained conditional); the T-CM-12 IfcWall fixture must not match `FOUNDATION`; fix the test order. |
| NF8 | Non-blocking | lead | CLAUDE.md line 100 ("owner Agent 1, do not touch") contradicts line 110 and handover §6 P0.3; `docs/development_handover.md:96` still lists Agent 1 as the G2 owner. Reconcile, keeping the history rows. |
| NF9 | Info | BIM specialist | Code reading suggests the slab dz −1e-6 case should produce a thin intersection cell of about 2.0e-7 m³, but the prototype reports 0. The implementation must not inherit this; add it as an explicit 2a fixture. |

## Not checked / limits

- No script was run. The prototype was read only at its tolerance comparison sites and in `intersect`/`contact_area`; R1 still needs a full code review at implementation.
- The float64 values were derived by hand, not executed. `t09_facts.log` was spot-checked by grep only.
- T12 sections not touched by C1, N3 or N5 were not re-read.
- The baseline and the provenance check were not run. The logs are in a git-ignored scratch folder and are not registered evidence.
