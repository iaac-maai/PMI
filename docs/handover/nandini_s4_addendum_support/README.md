# Nandini S4 engineering-addendum support package

Prepared 2026-11-30 on `development/pmi-autonomous` at `a483a666a84b79e80ba593bec01918282106e7a2`, for Nandini's response under `pmi-s4-engineering-addendum-response/1`. Scope: `hypothetical_fixture_only`, `real_project_eligible: false`, all approvals PENDING, D13 active. This is not independent acceptance and not engineering approval.

Start with `Agent1_response_to_Nandini.md`.

## Contents

| File | Purpose |
|---|---|
| `Agent1_response_to_Nandini.md` | What to declare, where, and paste-ready positions |
| `joint_interfaces_V1.csv/.json`, `joint_interfaces_V2.csv/.json` | All 16 V1 and 24 V2 interfaces: IDs, GlobalIds, PMI IDs, orientation, area, source contact, cast-later element named by Joint_Treatment, allowed events, current (null) declarations |
| `dependency_links_V1.csv/.json`, `dependency_links_V2.csv/.json` | All 16 V1 and 20 V2 candidate links, including the four V2-only `stop_end_removal` links |
| `event_dictionary.md` | Accepted event strings and their semantics |
| `concrete_specification_schema.json` | `shared_specification` structure (JSON Schema 2020-12, derived from the validators) |
| `concrete_specification_example.json` | Format-only example; values are labelled PLACEHOLDER and must not be reused |
| `strip_productivity_guidance.md` | 05HED00001 scope, units, conversion and findings STRIP-F1 and STRIP-F2 |
| `nullability_and_readiness_matrix.md` | Null behaviour versus readiness, execution and approval |
| `provenance_example.json` | Provenance structure plus workbook, catalogue and addendum examples |
| `pinned_contracts/` | Byte-identical copies of the response contract, the response template and the targeted decision register |
| `importer_dry_run/` | Dry-run response (**not a declaration**) and result with negative controls |
| `build/build_support_package.py` | Reproducible generator (`registers`, `dryrun`, `finalize`) |
| `MANIFEST.sha256` | SHA-256 of every file in the package |

## Pinned inputs

| Input | SHA-256 |
|---|---|
| Base candidate report `outputs/pmi_s4_v5_phase2/intake_report.json` | `20f74a9d766261223bd350d1ca8b36d49b532913d3280ad6f1de2b46c1826d96` |
| V1 candidate configuration (`document_digest`) | `2f60422176f0515ad4b3881917a68fc3ecfee61102e92c048b935214870064ed` |
| V2 candidate configuration | `2fc16e16cc0a540e7802114b6f85117deb005d8b620f2f4cf567772fec33abfb` |
| V1 IFC `S4_V1_computational_IFC4.ifc` | `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` |
| V2 IFC `S4_V2_computational_IFC4.ifc` | `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` |
| v5 workbook | `26d4bf437c0c42808f9977d0b957a51a612dd37efc2e343fc4dadc51daea18e6` |
| BCCA2023_V02.bc3 | `bee06981c4447c6b07a3434a6a4d934de11a7498687b0bf3462ba2ce36b7817d` |
| Identity crosswalk `S4_Identity_Crosswalk.csv` (Teammate A, read only) | `dc9b60ee949ee8044f821e0e78921dee5d71f804399fa1a1527daf8b129280b4` |
| Phase 2 review candidate fingerprint (JSON) | `16b7f160656ba0c8551b888a8425fa9e99dd77d163525be1ffbaad37ec7c0e19` |
| Importer `engineering_addendum.py` (LF), part of that candidate | `79250f769d42e334bc0c1a5821a938e3da17f57f20c03f0087ea4198c3ad1fd6` |

The candidate files were read only. Nothing in the base report, contracts, workbook, IFCs or review candidate was changed.

## Verified counts

| | V1 | V2 |
|---|---|---|
| Joint interfaces | 16 (8 vertical, 8 horizontal) | 24 (16 vertical, 8 horizontal) |
| Candidate links | 16 (12 support, 4 retention) | 20 (12 support, 4 retention, **4 stop-end removal**) |
| Core blockers before any response | 28 | 28 |

The counts match the expected 16/24 and 16/20.

## Findings for Chloe

- **STRIP-F1.** HYP-FORM capacity 3 means headcount in v5, while the production STRIP productivity treats one unit as one crew.
- **STRIP-F2.** The `standard_and_bundled` area basis excludes `ADD-COL-PANEL` (0.18 m² per column).
- **J-F1.** The eight V2 vertical cap-face interfaces cannot be bound to a specific X or Y contact plane, because the interfaces record no plane.
- **C-F1.** The core validator accepts any pattern-valid catalogue code (`05HHP99999` passed). Existence and applicability are not checked at import.
- **O-F1.** There is no restart-policy field. Inspection `criterion` is required by production but is not a core blocker.
