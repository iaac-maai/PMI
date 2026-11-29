<!--
Provenance: two condensed reports returned by the pmi-independent-verifier subagent on 2026-11-29 and
saved by the lead developer in docs/verification/ (storage approved by the project lead). Verdicts and
findings are verbatim in substance; evidence tables are condensed. The fixes applied by the lead after
the second report (V1, V2, V3/NF13, N1, N5) have not been re-reviewed.
-->

# T09 boundary rule: final verifier reviews

## Review 1: b3e1bba (NF1–NF9 closure)

Reviewer: pmi-independent-verifier · HEAD `b3e1bba` · read-only.

**Verdict: CONDITIONAL PASS.** NF2, NF3, NF4, NF5, NF7 and NF9 are closed; NF1 is mostly closed.

- **Reproduced:** all six float64 values were derived by hand (IEEE-754) and match `outputs/t09/logs/t09_probe_extra.log`. The 9 script hashes match. The contact area 0.3825 = 0.45² + 2 × 0.45 × 0.2 (notch floor plus two notch walls) is cross-checked against the V2 total of 8.85 m². The thin-overlap volumes ≈ 2.025e-7 and 2.025e-6 m³ are correct.
- **NF10 (blocking for the §7 item 2a classifier):** two class-deciding rules remained: volume versus τ_V in §5.3, and depth in 2a. For the NF9 fixture the margin is 2.8e-17 m³, below the 1.1e-14 m³ volume accuracy, and for oblique slivers the two rules genuinely diverge.
- **NF11 (non-blocking):** gap-side rows and wording; the S4 +1e-6 gap should be CONTACT with area 0.18.
- **NF12 (info):** compute d_ach from the built coordinates.

## Review 2: NF10–NF12 closure (uncommitted edit on b3e1bba)

**Verdict:** NF12 is closed. NF10 and NF11 are closed in substance; three text edits are needed.
- **V1 (blocking for the 2a spec text):** line 367 still listed "Area: ε_L²".
- **V2 (blocking for writing the 2a tests):** "classification identical across families" contradicted the sliver rows; it should read "identical at the OVERLAP versus CONTACT_* level".
- **V3 / NF13 (blocks implementation, not test writing):** rule C was not applied to the clip-box walls or to the inside test, so the cube and the sliver at 0.9 ε_L would come out OVERLAP. Add a fifth application point.
- **Non-blocking:** N1 (duplicate §5.3 numbering), N2 (R6 indentation), N3 (assert the implementation's s == d_ach at nominal ε_L, or report those rows as boundary diagnostics), N4 (cube d_ach must be recomputed from the built fixture), N5 (stale "once that rule is fixed").

The 2a table rows were re-derived from rule C and found consistent. The oblique-sliver d is well defined (tip width √6·d ≈ 2.449·d). D12 and D13 are intact, and there are no overclaims.

**Lead follow-up (not re-reviewed):** V1, V2, V3/NF13, N1 and N5 were fixed in `docs/proposals/T09_geometry_assessment_and_proposal.md`. N2, N3 and N4 are carried into the Phase 1 test design.
