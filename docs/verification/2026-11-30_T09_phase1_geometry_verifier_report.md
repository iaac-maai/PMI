<!--
Provenance: condensed from the report returned by the pmi-independent-verifier subagent (Opus) on 2026-11-30.
The subagent could not write the file; the lead developer saved this condensed copy. Verdict and findings are verbatim in substance.
-->

# T09 Phase 1 geometry: independent verification (condensed)

Reviewer: pmi-independent-verifier · HEAD `ed21343` · implementation uncommitted at review time · scope `hypothetical_fixture_only`, `real_project_eligible: false`.
Not an engineering acceptance. 88 approvals PENDING, AP-TOL unset, ε_L = 1e-6 m is a computational tolerance, D13 untouched.

**Verdict: CONDITIONAL PASS (V1–V3).**

Reviewed: `pmi_core/bim/{geometry_qualified,solid_intersection,_geom_cells}.py`, `tests/{geometry_fixtures,test_geometry_qualified,test_solid_intersection}.py`.

## Reproduced
- New suites 48 + 72 = 120/120 (also under another hash seed); frozen 3-element reference 17/17; baseline 83/83; provenance 9/9 (G2 known).
- `git diff HEAD` empty: only the 6 new files; protected core files untouched; no module references the new ones or the basis name.
- S4 V1 12.320 m³ and V2 13.510 m³ (column 0.8345 m³), 16 contact pairs each (8.08 / 8.85 m²), 0 overlaps, re-derived by hand from the IFC text. S1: 20 overlaps each (1.853 / 1.947 m³).
- Rule C applied uniformly; class decided by topology only; τ_V only a flag; 40 boundary-table rows match rule C on the achieved offsets; NF9 = OVERLAP 2.025e-7 m³. Tests not tautological; no hash-seed dependence.

## Findings
- **V1 (blocking for `include_pairs`):** refused elements were dropped from the pair report, so `qualified` could be True for a model with a refused element.
- **V2:** no tests for the four `PRECONDITION_*` codes or `DUPLICATE_OR_MISSING_GLOBALID`.
- **V3:** OpenCASCADE contact check ran on S4 V1 only; V2 required.
- Non-blocking: N1 three missing fixtures (sub-ε strip, offset exactly ε, one-element refused model); N2 acute-tip limit documented as a width, ignores `eps_len`, fail-open for narrow deep tips by design; N3 plane sign canonicalisation threshold; N4 greedy plane merge (document); N5 test hygiene; N6 mutations analysed by reading only (guard blocked scripts); N7 vocabulary; N8 NF14–NF16 not defined anywhere in the repo; N9 baseline prints FAIL only because of the untracked teammate-B `workbooks/v3/PMI_S4_Hypothetical_Engineering_Config_v3.xlsx` (not from this work).

## Limits
No own scripts or executed mutations; `import.json` not regenerated (structural argument only); scaling beyond S4 not checked.
