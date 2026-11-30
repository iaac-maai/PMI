# S4 V1 and V2 geometry qualification

**Verdict:** Both pinned IFCs pass the T09 geometry gate on the working tree at `d0744d0` with the existing four-file patch. This is a Codex cross-agent review. The original verifier’s formal closure remains pending. Scope is hypothetical fixture only, with real-project eligibility false. All 88 approvals remain PENDING, AP-TOL is unset, M-A is open, and Option A is used only for compatibility testing. D13 remained active throughout.

## Inputs and reproduced results

| Input | SHA-256 | Element gate | Pair gate |
|---|---|---|---|
| S4 V1 computational IFC4 | `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` | 9/9 | Pass |
| S4 V2 computational IFC4 | `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` | 9/9 | Pass |
| S1 V1 original IFC4 | `769f9f07912f042a192e62c54703a0cd0119222c3207cbfef12dc795a8864a86` | 9/9 | Refused |
| S1 V2 original IFC4 | `21e38e147b3e357fb16c790de39475ee1f5701b378c0e1341fa47e1704e59f46` | 9/9 | Refused |

The geometry entry point read each IFC directly after byte-hash verification. The same element GlobalIds occur in both S4 versions.

| Name | IFC class | GlobalId | V1 m³ | V2 m³ |
|---|---|---|---:|---:|
| B01 | IfcBeam | `0zxRDM5ED8AxdTswzzoyhG` | 0.504 | 0.495 |
| B02 | IfcBeam | `2USON08CPAZuDsNPCYG6me` | 0.504 | 0.495 |
| B03 | IfcBeam | `1TfS0F2fP69P_MghhltJby` | 0.504 | 0.495 |
| B04 | IfcBeam | `0yu823q8TCXRmHtxVGiqct` | 0.504 | 0.495 |
| C01 | IfcColumn | `1q9w92yLH2X9pK57tttiAJ` | 0.528 | 0.8345 |
| C02 | IfcColumn | `3300177xbB3P5AOMkNew$$` | 0.528 | 0.8345 |
| C03 | IfcColumn | `3iaIMNC$99zwYSETIMq3JB` | 0.528 | 0.8345 |
| C04 | IfcColumn | `0FdNrAFPL18BaX$wvtF$nG` | 0.528 | 0.8345 |
| S01 | IfcSlab | `1_XSb_$xrF_ecL9LBCzt20` | 8.192 | 8.192 |
| **Total** | | | **12.320** | **13.510** |

| Input | Disjoint pairs | Face-contact pairs | Contact surfaces | Contact area m² | Overlap pairs | Sum of pair overlap volumes m³ |
|---|---:|---:|---:|---:|---:|---:|
| S4 V1 | 20 | 16 | 16 | 8.08 | 0 | 0 |
| S4 V2 | 20 | 16 | 24 | 8.85 | 0 | 0 |
| S1 V1 | 16 | 0 | 0 | 0 | 20 | 1.853 |
| S1 V2 | 16 | 0 | 0 | 0 | 20 | 1.947 |

There were zero edge/point-only or unresolved pairs in these four files. The S1 overlap sums count intersections pairwise. All 40 S1 overlaps agreed with OpenCASCADE within 1e-9 m³. OpenCASCADE reported intersection volumes at or below 1e-12 m³ for all 32 S4 face-contact pairs checked. These kernel comparisons apply to the tested bodies and controls.

## Surface reconciliation

The full output matched Ahmed’s `S4_Contact_Surface_Register.csv` as a multiset keyed by unordered element pair, contact plane and area rounded to nine decimal places. The register SHA-256 is `b9382b7b1bd347a6fc3786579e9d55a5a582edeb7f852391573dede7263a1d1f`. The GlobalId-keyed output also passed the register identity comparison. In V2 each column–slab pair has a horizontal patch of 0.2025 m² and two lateral patches of 0.09 m². Four pairs therefore contribute eight extra surfaces and 0.72 m² of lateral contact. Contacts describe geometry only. Engineering support must be explicitly declared.

## Cross-agent closure checks

| Finding | Executed evidence |
|---|---|
| V1 | IFC entry point and pair-gate tests refuse invalid operands, including a refused model containing a single element. |
| V2 | Tests cover length unit, declared precision, coordinate extent and rigid placement, plus duplicate and missing GlobalIds. |
| V3 | All 16 S4 V2 face-contact pairs were cross-checked with OpenCASCADE. |
| Thin penetration | Needle and ridge controls pass, including a ridge crossing with no interior vertex and refusal on search-budget exhaustion. A needle with 1e-4 m depth and approximately 3e-8 m section width is refused. Its approximately 3e-20 m³ fine-cell estimate is retained in the diagnostic. |
| Measured overlap | Positive resolved volumes survive classification, including NF9 at approximately 2.025e-7 m³. The volume threshold is diagnostic only. |
| Rule C | At the achieved signed offsets, the tests exercise 0.9×, exactly 1× where representable, and 1.1× tolerance. The geometry uses the inclusive coincidence band at 1e-6 m. |

Executed with Python 3.14.7 and IfcOpenShell 0.9.0.post1. Geometry suites passed **157/157**, and the frozen three-element reference passed **17/17**, with zero skips. The four geometry patch files were reviewed in place and preserved. NF14–NF16 are unavailable historical evidence. Their original wording could not be recovered from the repository or the Git history searched, so their status is unverified.

## Limits and registration

The qualified domain is a closed, oriented, single-shell, genus-zero planar mesh. The depth search samples vertices and mesh edges, uses a finite resolution of 1e-9 m at the default tolerance, and refuses on budget exhaustion. A search that reaches its resolution may retain an upper bound above the largest sampled depth. These controls establish the exercised cases. Extending the result to arbitrary microscopic penetrations or larger models requires further evidence. Fine-cell volume estimates document refused cases separately from resolved intersection volume.

The S4 source bytes match their accepted artifact fingerprints. B6 application registration remains open pending G2 and byte-exact reproducibility. No nine-element estimate, duration, cost, CPM or CP-SAT output was generated.
