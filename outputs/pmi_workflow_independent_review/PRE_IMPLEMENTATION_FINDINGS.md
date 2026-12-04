# Pre-implementation findings

3 December 2026 · Phase A · `development/pmi-autonomous` · HEAD `02233a8a23c827cbeb79c0740621bc6490f7d703`

## F-01 · High · Historical client request rejected by the backend

The report applies to the older immutable Jury Plus checkpoint `pmi_dec03_jury_plus_checkpoint_cf56cba5`. Its client selector offers **request changes** and **defer** and submits both to the project decisions endpoint with `scope: client_scope`. The checkpoint's backend accepts only `approve_scope_change`, `decline_scope_change` and `defer_scope_change` under that scope. `request_changes` belongs to `revision_review`. The historical API tests include successful client scope approval and role restrictions. Those controls cover a different path from the failing client action. [Client handler](../pmi_dec03_jury_plus_checkpoint_cf56cba5/ui/js/client.js#L150) · [Decision vocabulary and validation](../pmi_dec03_jury_plus_checkpoint_cf56cba5/project_memory.py#L31) · [Historical API tests](../pmi_dec03_jury_plus_checkpoint_cf56cba5/test_memory_api.py#L66)

**Reproduction CR-01.** Instantiate the checkpoint's `project_memory.Memory` with a fresh temporary directory. Call `create_project`, then `submit_revision` with original Ahmed V1 bytes and `riba_stage="2"`. Use the returned project and revision IDs to call `record_decision(project_id, revision_id, "client_scope", "request_changes", "not happy with first floor", actor="client")`. The backend raised status 422 and code `invalid_decision` with the exact operator message. Repeating with `defer` returned the same rejection. A direct read of `SELECT COUNT(*) FROM decisions` returned zero after both rejections. Using `defer_scope_change` as a positive control produced the accepted decision and one decision row. This control used the historical backend method in-process with isolated storage. HTTP transport and the corrected browser journey are Phase B cases.

The recommended correction is a supported client request operation that creates a persistent project/revision/stage-bound request visible in the PM inbox, with documented duplicate handling. Keep scope disposition distinct from request submission. Replay the revised browser operation and independently recover the resulting request after restart. Check the defer control separately.

## Existing evidence and limitations

- R1 retains its independently verified conditional jury scope. The prior review documents live experimental inference, three viewport checks, authenticated R0 playback, and an isolated connector restart. It reports an Observatory node-picking limitation, native Rhino outside the executed scope, and the MLP card's conflation of 40 development rows and 39 project IDs. These are historical findings. Candidate behavior remains to be evaluated. [R1 independent verification](../pmi_dec03_r1_independent_review/FINAL_R1_INDEPENDENT_VERIFICATION.md)
- Prior Ahmed comparison evidence includes independent input inventory and V1/V2, V1/V3 and identical controls. The additional-storey case can verify revision linkage. Satisfaction of a first-floor request requires its own geometry oracle. [Independent comparison evidence](../pmi_impact_verification_20261202/INDEPENDENT_VERIFICATION_REPORT.md)
- Phase A confirmed the current original IFC digests against prior independent evidence.

| Source | SHA-256 |
|---|---|
| Ahmed V1 | `279c053900f2571efa1ccc0683e04c9e03d82f5b238309e6dd94ee826ad4d4e7` |
| Ahmed V2 | `ada8b3415024541c45f5cd80d2a703c60a511928dd5a1cdcaf836ec4b48d132c` |
| Ahmed V3 | `e88b3d057599a0df9f2d06b6da4ff03036d482bcf343ee8b3d44a849565d5077` |
| Historical Jury Plus checkpoint manifest | `cf56cba566c4d6ac4eda38d1e6b59d8933e20427bdddafc63ce733dafc1e8a6f` |
| R1 fallback manifest | `9a2032c5584a8ea50dc22e6f5d961b164c5b7e03b83d6d8fce8bb0d7d7466329` |
| Accepted repository integrity manifest | `b321a33e82cc261f9f9aef3557e5208a85911cca4f511b7cb495dc4fc3bcbbde` |

Phase A matched 156/156 historical checkpoint checksum entries and 93/93 R1 checksum entries. This check covered the two listed inventories. It did not intake a new candidate or repeat the earlier full dependency and ZIP verification.

## Regression results and integrity verdicts

| Check | Result | Observation |
|---|---|---|
| Standalone accepted baseline | **PASS · 83/83** | Stage 5 43/43, R0 IFC4D 6/6, optimizer/integration frozen fixtures 32/32, Speckle milestone 2/2. All exited 0 with no skips reported. |
| Frozen three-element reference | **PASS · 17/17** | `tests.test_reference_three_element_frame` exited 0 with no skips reported. |
| Official repository integrity | **BLOCKED** | Exit 1, `PermissionError` on Stage 5.4c `closure_report.md`, no complete manifest verdict. |
| Official combined baseline | **BLOCKED** | Exit 1 on the same integrity preflight error, before combined execution. |
| Official registered provenance | **BLOCKED** | Exit 1, `PermissionError` on Stage 5.4c `scheduled.ifc`. Read-only per-path check matched 6/9, with access denied for `scheduled.ifc`, `viewer.json` and `round_trip.json`. |
| Corrected candidate runtime and inherited tests | **NOT EVALUATED** | Pending explicit ownership release and frozen handover. |

At intake Git showed pre-existing tracked and untracked work and an inaccessible Stage 5.4c directory. Git reported seven Stage 5.4c paths as deleted while directory access was denied. Treat their worktree bytes as unverified. The authorized reports directory was absent at intake. Its five report paths resolve within the workspace, have no protection classification and have no corresponding accepted manifest entries. The directory is ignored by Git. Phase A report writes are confined there. The frozen releases and integrity manifest were read without modification.

## Readiness

The acceptance specification, execution matrix, lifecycle scenarios and regression plan are prepared. Phase B requires Claude's explicit ownership release, the frozen path, manifest and independently checkable digest, plus the launch, isolated persistence and fixture configuration described in the specification. Repository integrity access remains a separate gate.
