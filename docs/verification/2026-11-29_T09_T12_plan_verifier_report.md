<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 (review of the T09 and
T12 proposals and §6 of the S3/S4 integration handover), saved by the lead developer in
docs/verification/ (storage approved by the project lead). This copy is condensed: the verdict,
findings and limits are verbatim; the 32-row citation table is summarized as stated in the report.
Corrections C3, C4, C5 and N4 were applied by the lead developer to §6 afterwards; C1 (T12) and C2 (T09)
were returned to their authors.
-->

# T09 / T12 / §6 implementation plan: independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD 74227b1 (development/pmi-autonomous) · Mode: read-only; no file was created or modified. · Scope: planning documents only, `hypothetical_fixture_only`, evidence level 1.

**Verdict: ACCEPTABLE WITH CORRECTIONS (C1–C5).** This verdict concerns whether the evidence in the documents reproduces. It is not engineering acceptance, and it accepts no tolerance or approval.

## Claims checked (summary)

1. **Code citations:** 32 checked against the source; 30 confirmed. The two errors are T09 §2.5 `engineering.py:92` (the setting is at line 94, N1) and T12 §1.3 `classification.py:72-73` granting `candidate` to FND (wrong, C1). The confirmed citations include geometry.py:17-59, 55-58 and 68-73 (sha `109ac59e…`); engineering.py:61-74, 103, 110-116, 154-155, 178-204; classification.py:7-17, 22-43, 69; construction/engine.py:131-155 and 228-229; dependencies.py:39-68; estimation/engine.py:22-91 and 259-260; elements.py:46-50; library.py; references.py:58; quantities.py:253; application.py:15-22; manifest.json; the KB CSV rows (DR09/DR10/DR15, AP rows, UI06/UI08); the HA-30 alternatives 05HHP/J/L00103; the integrity-manifest coverage; `.gitignore:10`.
2. **T09 numbers against `outputs/t09/*.json`:** the S4 SHA-256 values match (`f142bef8…`, `bb97ad70…`). The facts (CRLF counts; V2 C01–C04 non-convexity with a 0.45 m violation; totals 12.320 / 13.510 / 14.032 / 15.292 m³; bbox-guard hits 0 / 4 / 20) are confirmed, and the hand checks of volumes, cap volume, S1 overlap sums and contact areas are consistent. Controls N1–N6, N8–N11 and M1–M8 match the document. The largest OpenCASCADE per-pair difference is ≤ 1.1e-14 m³. The superseded `t09_controls.json` is cited nowhere. **Contradiction (C2):** the unit-cube overlap at depth exactly ε_L = 1e-6 is OVERLAP_SMALL, which contradicts N7 and §5.4; and the S4 shift at ±1e-6 keeps volume 0 but loses contact area (0.3825 → 0.18).
3. **Overclaims and constraints:** no approval, validated-geometry, AP-TOL or eligibility claims. D13 is stated in all three documents. D12 is labelled in T09, but §6 omitted the pending-review qualifier (C5). D2 (contact is never support) is satisfied. No Nandini values are fabricated. C30/37 → HA-30 is labelled inferred and unverified. No edit is proposed to frozen R0, Agent 1's or Ahmed's files.
4. **§6 consistency:** numbers, Phase 1/2 designs, the 14/17/16 counts, about 50 tests (54 enumerated) and the Nandini gate are faithful. §6 overstated the prototype (C3) and the demonstration fallback (C4).

## Findings

| ID | Severity | Owner | Finding / action |
|---|---|---|---|
| C1 | Correction (blocking for T12 as design input) | construction-planning specialist | T12 §1.3 says `classification.py:72-73` grants `candidate` to FND. Wrong: FND and family None are always `classification_only`; engine.py:138 adds UI07 only for CR11, not CR12. Fix the citation; add a rule that `classify_with_method` promotes CR06 to candidate only for family ∈ {COL, BEAM, SLAB}, with a test. |
| C2 | Correction | BIM/Speckle specialist | T09 §6 N7 and §5.4 are contradicted at d = ε_L. Restate N7 as d < ε_L; define one inclusive/exclusive rule for plane merge, cell split, τ_V and contact tests; test d = ε_L and ε_L ± 10 %. |
| C3 | Correction | lead developer | §6 overstated the scratch prototype as exact on all controls. It emits only CONTACT, and its boundary behaviour at ε_L is inconsistent. Reword. |
| C4 | Correction | lead developer | The §6 demonstration fallback listed items that do not exist yet (qualified geometry, renderer output, intake report). Make each conditional on its gate; without them the verified fallback is the 3-element programme plus T09's assessment-level facts. |
| C5 | Correction | lead developer | §6 Phase 1 presented 1e-6 m as settled; add "proposed; pending G-Q1, verifier review and negative controls (D12)". |
| N1 | Non-blocking | BIM specialist | T09 §2.5 should cite engineering.py:94. |
| N2 | Non-blocking | BIM specialist | T09 §3 kernel results labelled V have no persisted output; persist logs or relabel. |
| N3 | Non-blocking | construction-planning specialist | T12 §3.7 CPM chain: the link starts from column RELEASE only; CURE → STRIP is a parallel branch. |
| N4 | Non-blocking | lead developer | The §6 decision table omitted T09 Q5/Q7 and T12 Q6, and merged two Q10s. |
| N5 | Non-blocking | construction-planning specialist | T12 §2.2 "300×500" beams is the S1 section; S4 beam bodies are 0.3 × 0.3 m. |
| N6 | Non-blocking | lead | CLAUDE.md still said Agent 1 implements G2; reconcile with the roles decision. |
| N7 | Info | — | 40 contact-register data rows, 18 NOT_RECEIVED request rows and 0 `IfcRelConnectsElements` confirmed. |

## Not checked / limits

- The T09 scratch scripts were not run; the prototype's correctness rests on the JSON outputs and hand calculation. `t09_narrow.py` was not reviewed as code; the T09 R1 risk (same method family as Ahmed's) still needs code-level review at implementation.
- The workbook correction (`Open_items` says MISSING) was not verified (openpyxl is outside the verifier's allow-list); only the file's existence was confirmed.
- T12's classifier probe table was checked by regex reasoning, not execution.
- EXPRESS, the IFC4 `Precision` wording, Ahmed's 1e-9 m snapping, `cpm.py:34` and `s2_engineering.py:35-51` were not checked.
- Regression baseline and provenance check: not run, by instruction.
