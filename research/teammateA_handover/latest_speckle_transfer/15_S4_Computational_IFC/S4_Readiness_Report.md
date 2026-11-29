# S4: Remaining blockers and readiness assessment (2026-11-29)

## Readiness by deadline

| Date | Target | Status |
|---|---|---|
| 29 Nov | Computational geometry; Nandini inputs; viewer verification | **Geometry DONE and verified. Nandini geometry handover DONE** (not yet sent). Viewer: re-investigation **DONE**; manual verification **NOT RUN** (needs your browser) |
| 30 Nov | Architectural integration inputs ready | **READY on the architectural side**: IFC, hashes, crosswalk, contract and adapter. The engine-side blockers below are not architectural |
| 1 Dec | Connection to the existing engine, subject to authorization | **BLOCKED**: Chloe's authorization, Agent 1 registration and engine restrictions, Nandini's inputs |
| 2 Dec | Integrated testing and rehearsal | The app is ready to receive engine output (tested with synthetic fixtures only). It has no real schedule yet |
| 3 Dec | Review | Demonstrable today: computational geometry, the V1/V2 revision view, identity, and the PMI renderer interaction. Schedule playback depends on 1 Dec |

**Transfer and visualization readiness is not scheduling authorization.** No schedule was generated, executed or estimated.

## Blockers

| # | Blocker | Owner | Decision needed |
|---|---|---|---|
| B1 | Engine requires **one storey**; the model keeps two (by instruction) | Agent 1 / Chloe | Relax the engine check, or accept that it cannot run |
| B2 | "C30/37" classifies as CR06, so **no packages** | Nandini (construction-method statement) + Agent 1 / Chloe (where to carry it) | Classification route without renaming C30/37 |
| B3 | **V2 columns are non-convex**, so the importer returns `unsupported` | Agent 1 / Chloe | Relax convexity, or run V1 only |
| B4 | **Bbox overlap guard** flags V2 C0x–S01 although the solids are disjoint | Agent 1 | True intersection test |
| B5 | `HA-25/P/20/XC2` is the only accepted specification | Nandini / Chloe | Declared hypothetical, or engine change |
| B6 | S4 IFC hashes **not registered**; Agent 1 repo G2 still open | Agent 1 after Chloe | Authorization |
| B7 | Engineering manifest values missing (formwork, rebar, holds, links, crews, calendar) | Nandini | — |
| B8 | Official Speckle viewer identity **UNVERIFIED** (0/18) | Ahmed (manual) | — |
| B9 | Official viewer **programmatic control** blocked: published package can't load bundles, the bridge needs a browser token, embeds are anonymous share tokens | Chloe | Optional future: server-side bundle proxy plus pinned bridge sample (security review) |
| B10 | Computational IFC not published to Speckle (not authorized); the official viewer shows the original gross geometry | Chloe | Optional separate model |

**Resolving the intersections did not resolve B1, B2, B5, B6 or B7.** It also introduced B3 and B4 for V2, because the V2 columns extend beyond the unchanged slab edge.

## Required actions

**Ahmed**
1. Run the viewer protocol (18 combinations plus the mouse test) and add the evidence.
2. Re-run `s4_reports.py`, then `s4_package.py manifest` and `zip`.
3. Send `nandini/MESSAGE_TO_NANDINI.txt` with its files.
4. Send `agent1/S4_Agent1_Integration_Contract.md` to Agent 1 and Chloe.

**Chloe**
- Decide on B1–B4 (engine relaxations, or V1-only), authorize the registration and run, and decide on B10.

**Agent 1**
- Answer the 10 questions in the contract.
- Fix G2, then register the hashes once authorized.
- Deliver `schedule.json`, plus `viewer.json` if available, per version.

**Nandini**
- Engineering inputs per GlobalId (HYPOTHETICAL).
- Construction-method statement.
- Concrete variant as a declared hypothetical.

## Unchanged boundaries

- All 88 approvals and AP-TOL remain PENDING.
- All engineering values are hypothetical.
- No Speckle version was published.
- No project visibility was changed.
- No scheduler was run or modified.
- Nothing was committed or pushed.
- No message was sent to any teammate.
