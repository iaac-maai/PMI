# S2: Demonstration readiness (for 3 December)

## Decision

| Area | Status |
|---|---|
| **Interactive Speckle-to-PMI demo (Task 2)** | **READY.** Runs on localhost from a cached snapshot, with a working live refresh from Speckle |
| Viewer-selection verification (Task 1) | **PARTIAL.** PMI viewer selection works; manual evidence from the official Speckle viewer was **not supplied**; programmatic control of the official viewer is **not supported** by documented APIs |
| Grasshopper interoperability (Task 3) | **BLOCKED.** Needs your interactive Rhino session (see the Grasshopper results file) |
| Engineering integration (Task 4) | **WAITING.** Validator built and tested; Nandini's configuration not yet received |
| Scheduling boundary (Task 5) | **KEPT.** No scheduler import or run, no durations, costs or approvals; S1 and A1–A6.1 unchanged |

## Actually tested

| Test | Result |
|---|---|
| Automated suite `tests/test_s2.py` | **14/14 OK** |
| Live retrieval through the UI server (`POST /api/refresh`, explicit IDs `dc8f18a010`, `42e005c4d4`) | **PASS** in 6.4 s; labelled `LIVE_API_RETRIEVAL`; elements and inventory SHA-256 identical to the cached snapshot |
| Cached snapshot vs S1 evidence | **PASS:** identical geometry fingerprints and custom properties for all 9 elements in both versions |
| Revision classification | DIRECT C01–C04, INDIRECT B01–B04, UNCHANGED S01 |
| Quantities | V1 14.032 / 12.320 m³, V2 15.292 / 13.510 m³ (gross / net); Δ +1.260 / +1.190 m³ |
| Headless Chrome render (SwiftShader WebGL) | **PASS:** 3D colours, table, totals, selected-element panel with provenance (`?v=V2&select=C01`), V1 outline overlay |
| Security | Token never in any file or HTTP response (automated scan); server bound to 127.0.0.1; path traversal refused; anonymous Speckle API access refused (S1) |

## Not tested or incomplete

- **Mouse click selection:** implemented, but not exercised automatically, because a headless screenshot cannot click. Do a 2-minute manual check before the demo.
- **Official Speckle viewer selection evidence:** pending your screenshots or notes.
- **Speckle embed / `@speckle/viewer`:** deliberately not used. An embed requires a share link that makes the model viewable without sign-in, and the published viewer package cannot render bundle versions.
- **Grasshopper round trip:** not run.
- **Nandini's configuration:** not received. The demo shows "NOT_RECEIVED" and labels all engineering values HYPOTHETICAL / NOT APPROVED.

## Demo checklist (morning of 3 December)

1. Start the server (README), open http://127.0.0.1:8765/, and confirm the banner reads **CACHED**.
2. Click **Refresh live from Speckle** and confirm the banner turns green: **LIVE**, with the current time. Fallback if offline: stay on CACHED and say so.
3. Show V1 (all grey baseline), then V2: red columns, amber beams, green slab. Tick **V1 outline**.
4. Click C01, then B01: walk through the identity (PMI ID = custom metadata; `application_id` = Rhino GUID) and the gross vs net change (B01: geometry unchanged, net −0.009 m³ through the hypothetical allocation rule).
5. Use **Open version in Speckle** (signed in) to show the same version in the official viewer.

## Housekeeping

- The demo server started for testing is still running on port 8765 (a background Python process). Stop it with Ctrl+C in its window, or end the `python.exe` process that runs `s2_server.py`.
- A stray headless Rhino (PID 25752, "Load Plug-In" dialog) needs closing by you.
- Nothing was committed or pushed.
