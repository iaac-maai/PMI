# S4 untimed dependency compiler candidate

**Status: DEVELOPER TESTED, awaiting Claude and Nandini review.** The isolated translator emits a working review graph. Production remains unchanged. The S4 schedule, estimate, IFC4D and executable joint activities remain gated.

- [Candidate translator](engineering/dependency.py), [dependency preview JSON](engineering/dependency_preview.json) and [shared tests](engineering/test_engineering_candidate.py)
- [Current-path reproduction](../dec03_codex_recovery_20261201/followup_v2/SUPPORT_EDGES.md), [prior horizontal receipt](../dec03_codex_recovery_20261201/followup_v2/horizontal_reachability.csv) and [vertical receipt](../dec03_ifc_upload_demo/vertical_supersession_controls.csv)

## Verified root cause and exact accounting

The V5 workbook projects physical support records separately from candidate directed links. `engineering_addendum._apply_intake` writes confirmed endpoints, lag and provenance to `intake.dependency_candidates`. `engineering_input._parse_support` validates optional nested dependencies on physical support records. Those support records contain no nested dependencies. `engineering_input.dependency_edges` therefore emits nothing cross-element. `multistorey.qualify_multistorey` propagates the empty typed list, which `production_handoff` consumes. Intake confirmation and typed graph validation refer to different structures.

| Count | V1 | V2 |
|---|---:|---:|
| Physical interface/contact instances | 16 | 24 |
| Physical support records | 16 | 16 |
| Qualification package-local edges | 49 | 49 |
| Prior untimed element-event chain edges | 27 | 27 |
| Prior emitted cross-element dependency edges | 0 | 0 |
| Confirmed directed links translated in this isolated candidate | 16 | 20 |
| Of those, RELEASE-to-FORM supports | 12 | 12 |
| Of those, slab STRIP-to-beam STRIP retention | 4 | 4 |
| Of those, column STRIP-to-slab FORM stop-end removal | 0 | 4 |
| Horizontal reachability prior → isolated | 0/8 → 8/8 | 0/8 → 8/8 |
| Vertical supersessions | 8 | 16 |
| Joint obligations projected for review | 16 | 24 |
| Executable joint activities emitted | 0 | 0 |

The 36 confirmed directed declarations are separate from 40 physical interface instances and 32 physical support records. Contact-only evidence creates no edge. Each horizontal candidate reachability path uses existing chain events and validated declared directed edges. All 16 are transitive. Prior actual reachability remains 0/16. Candidate reachability is 16/16 and the live seam remains unchanged.

## Contract and refusal behavior

The normalized dataclass binds the revision, source digest, exact typed element/event endpoints, role, relation, lag, calendar and two provenance records. Identity is stable under order changes and revision-bound. Only exact reviewed roles are admitted. Every existing declared lag is explicitly zero minutes and elapsed. Elapsed lag remains calendar-free. Working lag support is tested only with a disposable explicit calendar ID. Missing, duplicate, contradictory, wrong-source and cross-revision inputs refuse. Removed declarations are detected against the verified receipt. Regular graph and symbolic joint-order cycles refuse.

The preview retains all 24 reviewed supersession ledger entries, each replacing a former RELEASE-to-POUR joint bound with the exact source STRIP-to-FORM bound. It preserves the 16 horizontal RELEASE-to-POUR bounds. Every joint receives distinct review nodes for preparation and inspection in the sequence predecessor → preparation → inspection → successor. These are symbolic ordering obligations. Missing joint effort and inspection stay visible. The output field `executable_cross_element_dependencies` is empty and every joint has `execution_authorized: false`.

The candidate preserves L1–L4. Preparation and inspection remain unordered against slab reinforcement, RELEASE is a placeholder for a strength-based criterion, dowels and starter bars are excluded and joint timing is unresolved.

## Review and promotion

- **Nandini:** Check each direct role against the original construction method, especially reverse strip retention, V2 bundled stop-end sequencing and whether the 24 vertical accepted exposure classifications require any revision. Record the engineering basis for horizontal preparation, inspection and slab assembly sequencing. Provide effort, continuity, resources, inspection time basis and strength release evidence separately.
- **Claude:** Compare the typed sets against the pinned confirmed intake links, review endpoint and provenance bindings, verify all 16 transitive paths and 24 supersessions, challenge supported/unsupported lag and malformed inputs, and verify that hypothetical graph evidence cannot satisfy production authorization.
- **Promotion gate:** Obtain independent acceptance and exact replacement write authorization. Bind any future adapter to `engineering_input.dependency_edges` and downstream consumers using their existing field contracts, add a graph-to-projection equality gate, rerun frozen R0 and repository regression under an approved execution window and resolve the production integrity issue. Schedule and publication require separate engineering authorization and complete inputs. The 88 approvals remain pending.
- **Rollback:** No live seam was changed. To remove the candidate from a demonstration projection, revert that local route to the prior untimed/blocked view and retain this output for review. A future authorized production deployment must preserve exact pre-change bytes and define a rollback under the approved change plan.

Run the reproduction and test commands from the [contract report](03_ENGINEERING_CONTRACT.md). All 14 developer checks passed. The frozen R0 test here verifies the stored schedule SHA, proof minute count and activities read-only. Live planning compatibility and independent acceptance remain separate. Dependency preview SHA-256 is `da119fb5da4f953839a5c5f3ef641aa77879281d079e2f9884cf136a1096d6a5`.
