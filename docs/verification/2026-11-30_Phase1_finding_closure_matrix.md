# Phase 1 (T09 geometry) finding-closure matrix

Prepared by the lead developer on 2026-11-30. This is **technical correction evidence only. Formal independent closure remains outstanding.** The original verdict is CONDITIONAL PASS (V1–V3), in [the T09 Phase 1 verifier report](2026-11-30_T09_phase1_geometry_verifier_report.md). The geometry engine was not reopened.

Re-run on 2026-11-30: `tests.test_geometry_qualified` + `tests.test_solid_intersection` 157/157, plus `tests.test_reference_three_element_frame` 17/17, for **174/174 OK** with no skips. This matches the 157 geometry tests Codex reported in [the S4 geometry qualification report](2026-11-30_S4_geometry_qualification.md).

## Findings

| ID | Finding (original) | Correction evidence (tests in `tests/`) | Technical status | Formal closure |
|---|---|---|---|---|
| **V1** | Refused elements dropped from the pair report; `qualified` could be True | `test_geometry_qualified`: `test_a_refused_element_makes_the_pair_report_unqualified`, `test_a_single_refused_element_model_is_not_qualified`; `test_solid_intersection`: `test_unqualified_operand_is_refused_not_classified_and_does_not_raise`, `test_an_unqualified_operand_refuses_the_model_with_its_own_refusal_code` | Corrected, tests pass | Pending independent re-review |
| **V2** | No tests for the four `PRECONDITION_*` codes or `DUPLICATE_OR_MISSING_GLOBALID` | `test_precondition_length_unit_missing_or_ambiguous`, `…declared_precision_missing_or_coarser_than_1e_4_m`, `…coordinate_extent_beyond_1e4_m`, `…rigid_placement`, `test_duplicate_global_id_is_refused_for_every_carrier` | Corrected | Pending |
| **V3** | OpenCASCADE contact check only on S4 V1 | `test_v3_s4_v2_file_contacts_are_zero_in_opencascade`, `test_s4_contacts_are_zero_in_opencascade`, `test_deep_overlaps_agree_with_opencascade_within_1e_9`, `test_s1_overlaps_agree_with_opencascade_pair_by_pair` | Corrected (16 V2 face-contact pairs) | Pending |
| **N1** | Missing fixtures: sub-ε strip, offset exactly ε, one-element refused model | `test_n1_sub_tolerance_face_strip_is_not_a_face_contact`, `test_n1_offset_exactly_eps_in_float64_is_coincident`, `test_a_single_refused_element_model_is_not_qualified`, `test_vertex_penetrating_by_0_9_1_0_and_1_1_eps` | Corrected | Pending |
| **N2** | Acute-tip limit documented as a width, ignores `eps_len`, fail-open for narrow deep tips | `test_acute_tip_limit_is_documented`, `test_acute_tip_sliver_asserts_the_documented_limit`, needle and ridge controls (`test_needle_width_3e_8_depth_1e_4_is_unresolved_penetration`, `test_deep_narrow_needles_…_are_never_harmless`, `test_untilted_needles_narrower_than_eps_are_all_unresolved`, `test_thin_ridge_sliver_crossing_with_no_vertex_inside`) | Mitigated. Narrow deep needles now refuse as unresolved penetration (fail-closed); the depth search refuses on budget exhaustion. Limitation retained: finite search resolution (1e-9 m); the computational tolerance is not AP-TOL. | Pending |
| **N3** | Plane sign canonicalisation threshold | `test_n3_plane_sign_is_canonical_for_tilted_normals` | Corrected | Pending |
| **N4** | Greedy plane merge (document) | Documented in the `solid_intersection.py` module header (normals within 1e-9, offsets within ε) and in the `_merge` docstring (representative-based greedy merge); exercised by the rotated-cube case in `test_n3_…` | Documented; no dedicated order-independence test | Pending; an order-permutation test is recommended |
| **N5** | Test hygiene | Suites run without skips under the documented commands; previously reported under another hash seed | Addressed as reported; no fresh second-seed run in this session | Pending |
| **N6** | Mutations analysed by reading only (the guard blocked scripts) | None executed by the lead | **Open.** Executed mutation testing has not been done. | Open |
| **N7** | Vocabulary | Rule C and outcome vocabulary in the module headers (`CONTACT_OR_DISJOINT_WITHIN_RULE_C`, the classification list) | Addressed in text | Pending |
| **N8** | NF14–NF16 cited but defined nowhere | See the next section | **Unresolved; criteria unrecoverable** | Requires the formal process below |
| **N9** | Baseline printed FAIL only because of the untracked teammate B `v3` workbook | Explained. Later integrity drift is evidence arrival only: 179 ADDED; the additive proposal is pending. The 83/83 unit baseline is unaffected. | Explained; not a software defect | Closes when the manifest update is applied and accepted |

## NF14–NF16: evidence searched

- **Repository text.** Every `*.md`, `*.py`, `*.json`, `*.csv`, `*.txt` outside the virtual environments was searched. NF1–NF13 are defined in `docs/verification/2026-11-29_T09_final_boundary_rule_verifier_reports.md`, `…T09_T12_correction_closure_verifier_report.md` and `docs/proposals/T09_geometry_assessment_and_proposal.md`. NF14–NF16 occur only as **citations**:
  - `docs/development_handover.md` line 149, "carried into the tests as acceptance criteria";
  - line 191 (N8);
  - the T09 Phase 1 verifier report (N8);
  - the S4 geometry qualification report (Codex: "unavailable historical evidence … status unverified");
  - the candidate documents.
- **Git history.** `git log --all -S NF14` and `-S NF16` find only `ed21343` (the handover citation), `d0744d0` and `17d5691`. No commit introduces their wording.
- **Verifier folder.** `research/validation/autonomous_verifier/` contains only `2026-11-29_activation`; NF14–NF16 are not in it.
- **Not searched:** the original verifier subagent transcripts from 2026-11-29 and 2026-11-30, which are not stored in the repository, and Codex's own session history.

**Conclusion.** The original NF14–NF16 criteria cannot be recovered from the repository or its history. They are not invented here and are not waived.

## Proposed formal resolution of NF14–NF16

1. Chloe or Codex check the stored chat or agent transcripts of the 2026-11-29 and 2026-11-30 verifier sessions for the original wording. If found, store them verbatim in `docs/verification/` with provenance and map each to tests in this matrix.
2. If they are not found, the independent verifier records a formal **criteria-unrecoverable** disposition. That has two parts:
   - restate the intended acceptance scope as new, explicitly new-numbered criteria (for example `NF14R`–`NF16R`), derived only from documented open geometry risks: N2 tolerance limits, N4 merge order and N6 executed mutations;
   - define a test for each, and close against those.
3. Until either step completes, Phase 1 stays **CONDITIONAL PASS**, with N6 and N8 open.

## Preserved limitations

- `import.json` was not regenerated; the structural argument only.
- No scaling evidence beyond S4.
- Genus-zero, planar, single-shell domain.
- Finite depth-search resolution.
- Kernel comparisons apply only to the tested bodies.
