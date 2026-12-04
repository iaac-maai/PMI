# PMI Option A: UI/UX candidate (versioned `option-a-0.1`, 2 December 2026)

Working interactive frontend for the December 3 jury. Plain HTML, CSS and JavaScript, **no build step, no CDN, no new dependency**. Everything is served from `outputs/dec03_uiux_option_a/` (git-ignored, like the other candidates). Nothing in the preserved REV3 demonstration, Codex's server code, frozen C02, the launcher, protected production components or integrity manifests was modified.

## Launch

From the repository root:

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\dec03_uiux_option_a\serve.py            # candidate on http://127.0.0.1:8790/
& .\.venv\Scripts\python.exe -B .\outputs\dec03_ifc_upload_demo\rev3\start.py      # Codex's REV3 launcher: starts authenticated R0 on 8765 (and REV3 on 8780/8781)
```

Open `http://127.0.0.1:8790/`. Deep links skip the introduction: `#model`, `#eng`, `#plan`, `#ai`. The candidate's server runs on its own port and re-uses Codex's existing, unmodified upload handler (`/analyze`, `/plotly.js`, same-origin and Host checks) and R0 readiness probe, so the REV3 reference keeps working next to it. The Construction Planning pane is live only while authenticated R0 is running on 8765; otherwise it says so.

Stop with Ctrl+C. Preserved references: `outputs/dec03_ifc_upload_demo/rev3/` (REV3), `PMI_December_3_Offline_Demo.pdf`, the controlled fallback and the portable offline package.

Verify (Edge, headless; uploads the V1/V3 pair through the live route and writes screenshots):

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\dec03_uiux_option_a\tools\shoot.py
& .\.venv\Scripts\python.exe -B .\outputs\dec03_uiux_option_a\tools\check_routes.py 8790
```

## Using it (operator)

| Action | How |
|---|---|
| Scrub the introduction | Scroll; scrolling back reverses it. Phases: Gantt modules → spatial transformation → assembly → workspace |
| Step by keyboard | ↓ / → / PageDown / Space next phase; ↑ / ← / PageUp back; Home / End; **Enter** or **S** goes straight in |
| Phase buttons | Bottom right |
| Skip | “Skip introduction” (top right) or ENTER ↗ |
| Reduced motion | The operating-system setting removes motion and scroll control; a static composition and direct entry remain |
| Back to the introduction | Click the PMI. wordmark in the platform |
| Compare models | 01 Model Intelligence → choose the original and revised IFC2X3 (primary demo: `models/original.ifc` and `models/revised_v3.ifc`, V1/V3) → Analyze revisions. Click summary counts, rows or the 3D model; Isolate changes; Fit Model; Export JSON; Clear uploads |
| Planning | 03 → “Check R0 again” if it was not running; drag the hatched handle to resize |

## Design system

`css/tokens.css` (palette, type, space, borders, grid, motion, status), `css/components.css` (buttons, controls, panels, chips, notices, tables), `css/landing.css`, `css/app.css`. Reference page: `/docs/design-system.html`. Exact palette: cobalt `#173CCB`, vermilion `#EF382D`, warm white `#FAF9F5`, powder `#C8D6FF`, soft red `#FFC6BF`. Status colours are separate from the brand (ochre, green, deep red, grey), always paired with a glyph shape and a word. Typeface: Helvetica Neue / Helvetica / Arial (system, no download).

## Animation technology (why)

Canvas 2D with a small orthographic axonometric projection written for the page (`js/intro.js`, about 200 lines). Three **persistent** boxes (cobalt, powder, vermilion) are interpolated between three poses: thin Gantt bars seen from above → stacked horizontal planes as the camera rotates to isometric → blocks on a platform. Three more volumes appear late. Reasons: no dependency to fail offline, deterministic frame-by-frame reversibility, a handful of polygons so it stays light, and it matches the reference storyboard exactly. Three.js is not installed locally and was not introduced. The building is a brand identity model, not an uploaded IFC.

## Honesty boundaries kept in the interface

- Model Intelligence displays only the values returned by `/analyze`; nothing is hard-coded. It is labelled an architectural comparison, with the engineering-qualification gate visible. Uploaded IFC2X3 models are never presented as schedules.
- Engineering Intelligence shows **recorded** figures from the 1 December intake and support-edge reports and labels them developer-reported: 24 supersessions, 36 links (16 V1, 20 V2), 16 horizontal declarations, **0 / 16 compiled vs 16 / 16 reconstructed**, the four blocker classes, limitations L1–L4. The open compiled-graph defect is shown as open. No S4 duration, cost or schedule appears.
- Construction Planning embeds the unmodified authenticated R0 viewer and names it a controlled reference; the separate controlled fallback is described, never merged.
- AI Research explains the design on an **illustrative toy graph** labelled as such. C01 is retained as a historical failure. C02 verification status is shown as recorded (launcher review executed, thread policy approved, 101/101 scratch regression, equivalence control matched, consolidated report pending, official run **not authorized**, results **pending**). No metric, curve or prediction is shown.
- The status bar always carries: hypothetical fixtures only, not eligible for real projects, 88 approvals pending, D13 active, official experiment pending.
- The revision selector changes only the Engineering Intelligence figures; the live upload and R0 are independent of it and say so.

## File ownership register

| Path | Owner | Rule |
|---|---|---|
| `outputs/dec03_uiux_option_a/**` (HTML, CSS, JS, docs, tools, screenshots, `serve.py`) | Claude (UI/UX lead) | New; Codex does not edit. Proposed through the shared handover, confirmation pending from Codex |
| `outputs/dec03_ifc_upload_demo/server.py`, `compare_ifc.py`, `rev3/**` | Codex | Read-only imports from this candidate; never edited here. Reference SHA-256 values in `FRONTEND_INTEGRATION_HANDOFF.md` |
| Authenticated R0 service (8765), frozen R0 resources | Frozen, read-only | Embedded only |
| Frozen C02, launcher revision 2, verification scripts, integrity manifests, approvals | Protected | Untouched |

## Rollback

Delete or ignore `outputs/dec03_uiux_option_a/`; nothing else changed. Stop the 8790 process. Use the REV3 launcher (`rev3/start.py`) exactly as before, or the offline PDF/ZIP.

## Known limitations

- Desktop layouts tested at 1600×900 on Edge; a 1920×1080 and projector check on the presentation machine is still advised. Below about 1100 px the layouts stack, not tuned for tablets or phones.
- The R0 pane is the original viewer in an iframe; its internal layout cannot be restyled without touching the frozen module, so it keeps its own look inside the PMI frame.
- Model Intelligence requires the candidate server (the upload route lives there); a static `file://` open shows the platform shell but cannot analyse.
- Plotly mesh selection is unchanged from the REV3 viewer (hover picking, pointer-distance check). Very large models were not stress-tested beyond the V1/V3 pair (7.7 s, 14 modified, 3 unresolved, 251 unchanged).
- Desktop PowerPoint rendering and the manual V3b evidence remain pending on Codex's side.
- Engineering Intelligence figures are static transcriptions of recorded reports, not a live API; update them if the reports change.

## December 14 visual backlog

Essential: a live evidence feed for Engineering Intelligence (replacing transcribed values); side-by-side original/revised viewports; per-activity ↔ element highlighting that PMI controls (needs an authorised data contract with the R0 viewer); presentation-grade print/PDF stylesheet; contrast and keyboard audit. Conditional on engineering evidence: scenario comparison, cost and carbon panels with explicit qualification gates. Optional: richer assembly camera orbit, sound-free guided tour mode, GraphSAGE diagram bound to the real C02 feature schema once results exist. Not achievable by December 14 without new authorisations: real-project schedules, validated predictions.
