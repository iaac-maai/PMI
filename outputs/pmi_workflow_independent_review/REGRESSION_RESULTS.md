# Phase B regression and integrity

| Check | Result |
|---|---|
| Candidate unittest | 119 passed |
| Primary three-role browser replay | 83 passed |
| Inherited viewport controls | 60/60 at 1920×1080, 59/59 at 1600×900, 59/59 at 1366×768 |
| Inherited negative control and jury-plus | 3/3 and 102/102 |
| Connector controls | API 15/15, browser 7/7 |
| Ordered comparison browser control | V1→V3 and V3→V1 sign inversions for counts and preview volume |
| Authenticated R0 | 6/6, 21 activities, plotted model, advancing playback |
| Standalone baseline | 83/83 across 43 Stage 5, 6 IFC4D, 32 optimizer/integration and 2 Speckle tests |
| Frozen three-element reference | 17/17 |
| Registered source provenance | 9/9 with approved read-only access |
| Combined official baseline | FAIL from repository-wide integrity |
| Accepted integrity manifest | 3 changed, 180 additional, 0 missing |
| R1 fallback | 92 payload hashes and six previously recorded extras verified |

The MLP used frozen CPU weights and preprocessing. Fresh forwards and independently reconstructed NumPy inference were checked. The comparison includes experiment-only claims, 40 development rows from 39 project IDs, 32 fitting rows and 8 validation rows, and an unverified target unit. The independently replayed archive gives mean grouped CV R² of −0.278 for MLP and −0.182 for Ridge.

See [official baseline JSON](phaseb_evidence_20261203/baseline.json), [candidate unittest](phaseb_evidence_20261203/candidate-unittest.log), [ancillary runs](phaseb_evidence_20261203/ancillary-results.json), [R0](phaseb_evidence_20261203/phaseb_r0.log), [inference evidence](phaseb_evidence_20261203/model_reproduction.json) and [R1 recheck](phaseb_evidence_20261203/r1_recheck.json).
