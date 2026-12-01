# Ahmed R2 intake review (lead review, not independent acceptance)

Scope: `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/`. Read only; no IFC regenerated. The previous delivery `15_S4_Computational_IFC/` is unchanged.

## Archive and integrity

| Check | Result |
|---|---|
| Archive SHA-256 | `66ddf316bf8ef2fbfdd105b2cecdd8c2f925d6ef2f3751849e49771adb3888dd`, matches the expected value |
| Entries, path safety, `testzip` | 175 entries, no unsafe paths, clean |
| Internal manifest / SHA256SUMS | 173/173 and 173/173 match |
| Extracted tree vs archive | identical, no extra files |
| Computational IFCs | V1 `f142bef8…`, V2 `bb97ad70…`, byte-unchanged from the registered sources |
| Against Nov 29 | 107 files unchanged, 23 changed, 45 added (viewer evidence, register, reconciliation, transcription, mapping, `tools/s4_viewer_evidence.py`, R2 message), 0 removed |
| Application (`app/`, 67 files) | byte-identical to Nov 29, so renderer behaviour is unchanged |

## Integration contract (`agent1/S4_Agent1_Integration_Contract.md`)

- Still **PROPOSED**. Sections 1–6 are unchanged from Nov 29.
- Section 7, the R2 note, adds three things:
  - the official viewer's application ID matches the crosswalk for 18/18 element/version combinations;
  - the internal Speckle object ID is unresolved and must not be replaced by the application ID;
  - the crosswalk gained eight `official_viewer_*` status columns with an unchanged join key, and `PMI_AUTHORED_VERSION` is element provenance, not the model version.
- **Superseded content.** Section 2's incompatibility table and the questions in section 6 refer to engine code at `72d1f5d`. Since then:
  - the repository has added multi-storey qualification;
  - non-convex qualification and true solid intersection (Phase 1);
  - the explicit cast-in-place method route;
  - the HA-30 candidate handling, with no assumed correspondence;
  - registered S4 sources (`s4_source_registration.json`).
  
  A written answer to Ahmed's 10 questions is recommended. It is not prepared here.
- **Renderer acceptance (contract section 4)** requires `proof.status == "OPTIMAL"`, complete-project scope, validated timestamps, the S4 source hash and all approvals PENDING. This matches the production publication rule in Candidate 02 (finding E). The adapter itself is unchanged.

## Identity and renderer compatibility

- The R2 crosswalk SHA-256 is `3e4fc3b96d173a5fc637894f9f7dc84fe0fb744d9be7355a3ff2e21486a8f56c`. `pmi_core/adapters/s4_handoff.CROSSWALK_SHA256` pins the Nov 29 crosswalk `dc9b60ee…`, so the R2 crosswalk is **refused**. That is correct fail-closed behaviour.
- With its own digest supplied, the R2 crosswalk yields identity rows identical to Nov 29 for both versions.
- **Required correction, kept outside Candidate 02:** to adopt R2, update `CROSSWALK_SHA256` (`s4_handoff.py`, not a Candidate 02 file) and point the identity source at R2. Deferred until Candidate 02 verification is coordinated.
- **Joint and face geometry:** all 40 interfaces agree across the interface records, contact evidence, contact register, face register, face-contact JSON, registered-IFC contact surfaces and identity crosswalk (`tests/test_joint_access.py`).

## Regression evidence (as reported by Ahmed)

- `reports/test_runs/S4_run_all_summary.json`: 13/13 gates true (geometry build, temporary rebuild, byte reproducibility, validation, validation gate, faces, diagrams, viewer evidence, reports, app tests, S1/S2 frozen regressions, S3 manifest).
- The test report states: 22/22 geometry gate checks per version; app self-test 26/26 on the synthetic fixture.
- Not re-executed here. Ahmed's scripts were not run in this environment.

## Historical preservation

- Ahmed reports his originals 597/597 identical before and after R2 (`S4_Originals_Unchanged_Check.txt`). That scope is his local `PMI_Architectural_Validation` working folder; it cannot be reproduced here.
- Independently, the repository's copy (`research/teammateA_handover/PMI_Architectural_Validation/`, 255 files) is in the integrity manifest, and `check_integrity.py` reports 0 changed and 0 missing for it.

## Manual Speckle evidence: kept as separate statuses

| Subject | Status | Basis |
|---|---|---|
| Manual application ID reconciliation | 18/18 matched to the crosswalk and Rhino GUID | screenshots plus operator list |
| Manual selection and highlighting | 18/18; the status bar is cropped in `V1_C01.png` | screenshots |
| Speckle model-version context | operator-provided, corroborated; **not independently verified** (address bar not visible) | badges, geometry, metadata |
| Internal Speckle object identity | **unresolved, 0/18** | not displayed |
| Official API selection and isolation | **not verified, not implemented** | — |
| PMI renderer mouse test | **open** | — |
| Offline identity reconciliation | PMI pipeline: crosswalk rows equal the IFC GlobalIds | `offline_identity` |

The screenshot values were transcribed by AI-assisted reading and compared with the source data. No second human reader was used. Application ID matching is not upgraded to full official identity verification.

## Open items

- Respond to the contract questions in section 6.
- `CROSSWALK_SHA256` / source-registration update to R2 (deferred, outside Candidate 02).
- PMI renderer mouse test.
- Official API control.
- The R2 paths are in the additive manifest proposal (not applied).
