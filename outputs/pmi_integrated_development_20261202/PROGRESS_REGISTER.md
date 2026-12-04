# Persistent progress register | December 2

| WP | Status | Owner | Files and evidence | Next |
|---|---|---|---|---|
| 1 | IN PROGRESS | Integrity | Existing Windows diagnostics and fresh scanner abort | Diagnose and document recovery |
| 2 | IN PROGRESS | IFC | `ifc/`, `02_IFC4_INTEGRATION.md` | Native comparison and regression |
| 3 | IN PROGRESS | Engineering | `engineering/`, `03_ENGINEERING_CONTRACT.md` | Build and test normalized source-bound data |
| 4 | IN PROGRESS | Engineering | `engineering/`, `04_DEPENDENCY_CORRECTION_CANDIDATE.md` | Translate exact declarations and verify graph controls |
| 5–8 | IN PROGRESS | Codex lead | Root service, readiness, scenario and test files | Integrate outputs and verify loopback |
| 9 | IN PROGRESS | Integrity | `10_DECEMBER_14_ROADMAP.md` | Dependency-driven roadmap and fixture spec |

Opening checkpoint. Existing source and delivery candidates are preserved. Fresh scanner stopped at Stage 5.4c, before a verdict. No implementation tests executed at this checkpoint.

## Integrated candidate checkpoint

| WP | Status | Created files and evidence | Executed results | Ownership and next action |
|---|---|---|---|---|
| 1 | BLOCKED | WP1 report, `integrity/` diagnostic and receipt | Fresh scanner abort, 6/9 provenance, seven Win32 error 5 results | Coordinator and authorized Windows verifier review proposed recovery. Preserve evidence and manifest |
| 2 | DEVELOPER TESTED | Native worker, source receipt, report, Ahmed fixture controls and test suite | 9/9 native, 11/11 existing IFC2X3, no skips. One Ahmed equivalent-encoding case records an open false positive | Claude independent review of native comparison and normalization |
| 3 | DEVELOPER TESTED | `engineering/evidence.json`, schema, builder and WP3 report | Shared 14/14 WP3/4 tests, no skips. 18 source-bound records | Nandini engineering qualification and independent provenance review |
| 4 | AWAITING INDEPENDENT REVIEW | Isolated translator, `engineering/dependency_preview.json`, WP4 report and matrix | Same 14/14 shared tests, all 36 exact links, 16 horizontal checks and 24 vertical supersessions | Claude and Nandini review. No live promotion |
| 5 | DEVELOPER TESTED | `planning.py`, readiness sample and WP5 contract | 17/17 frozen R0 tests, no skips. Existing live R0 verified. S4 schedule and publication branches blocked | Workflow/authorization review |
| 6 | DEVELOPER TESTED | `scenarios.py`, tests and design | Four tests included in integrated suite, all pass | Qualify future prices and life-cycle inputs before use |
| 7 | DEVELOPER TESTED | Loopback service, launcher, API schema, examples and frontend integration handover | Readiness launcher exit 0. Option A and REV3 tests exercised actual upload and R0. Engineering and AI tab content still uses Claude's static source | Claude binds API where desired and reviews sticky-header pointer issue |
| 8 | DEVELOPER TESTED | Test register, operator card, receipts and 24-file offline ZIP | 14/14 integrated tests, no skips, two browser runs passed after keyboard selection was applied on Option A. Archive digests, CRC and links verified | Day-of desktop playback and independent review |
| 9 | IMPLEMENTED | WP9 roadmap and fixture specification | Reviewed against user gates. No new multistorey model generated | Coordinator scopes the December 14 queue |

Candidate files are under the named ignored output directory. In-progress protected and frontend-owned references were preserved. No production files were modified. [Final handover](FINAL_HANDOVER.md)
