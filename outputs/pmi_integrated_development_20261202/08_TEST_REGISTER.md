# December 2 | Test and evidence register

| Subject | Executed and result | Scope |
|---|---|---|
| Native IFC4 | 9 passed, 0 failed, 0 skipped | Worker controls and registered S4 native comparison. All meshes generated. Ahmed equivalent encoding K8 still yields one retessellation false positive with equal volume. [WP2](02_IFC4_INTEGRATION.md) |
| IFC2X3 | 11 passed, 0 failed, 0 skipped | Preserved comparator suite with real-file self and reverse controls. [WP2](02_IFC4_INTEGRATION.md) |
| Engineering and typed graph | 14 passed, 0 failed, 0 skipped | Untimed source binding, dimensional totals, 36 exact links, 16 horizontal bounds, 24 supersessions, refusals and determinism. [WP4](04_DEPENDENCY_CORRECTION_CANDIDATE.md) |
| Integrated service and generic scenarios | 14 passed, 0 failed, 0 skipped | Pinned namespaces, route isolation, safe asset allowlist, upload framing and temporary cleanup, browser compatibility, cost overlap, dimensions and hard feasibility. |
| Frozen R0 reference | 17 passed, 0 failed, 0 skipped | Existing reference tests, unrelated to current integrity gate. |
| Integrated startup | Exit 0 | `launch_demo.py --check-only` verified existing authenticated 8765, started candidate 8782 and confirmed graceful shutdown of its own listener. |
| Integrated browser, preserved REV3 | Passed | Actual S4 upload, selected column, export, Research/Planning navigation and R0 replay, including 0 active / 21 completed. [Receipt](rehearsal_final/receipt.json) |
| Integrated browser, Option A | Passed using keyboard selection | Actual S4 upload, all four tabs navigated, selection and export, authenticated R0 showing 0 active / 21 completed. Visible S4 results in 1.07 seconds in this headless run. An earlier pointer run timed out because the sticky table header caught the click. [Receipt](option_a_final/receipt.json) [Reproduction and operator workaround](07_FRONTEND_API_HANDOVER.md) |
| Production integrity and provenance | Scanner aborted, provenance 6/9 | Seven Stage 5.4c records return access denied. Three registered entries are unreadable. Combined baseline verdict remains blocked. Preceding individual baseline tests 83/83 remain a separate result. [WP1](01_INTEGRITY_RECOVERY.md) |

These are developer tests. Independent acceptance, production promotion, research smoke/O6, S4 scheduling and computational IFC publication were not executed.
