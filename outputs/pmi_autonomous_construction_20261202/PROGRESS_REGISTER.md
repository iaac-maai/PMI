# Progress and test register: autonomous construction candidate (2 December 2026)

Status: **release candidate `autonomous-0.1`, developer-verified, not independently accepted.** Untimed generation only; D13 active; 88 approvals pending; no commits.

## Milestones

| Step | Outcome |
|---|---|
| Handovers read; ownership; interface contract | `SPEC.md` (stage schemas, rules, ownership); 4 delegated agents with disjoint files |
| Stage 1 IFC understanding (Agent A) | Real ifcopenshell geometry; S4: 9 elements, 16 contacts, 8 support candidates, foundation absent |
| Stage 2 phases / WBS / activities / library (Agent B) | Data-driven phases; applicable activities only; deterministic uuid5 ids |
| Stage 3 dependencies / sequence / compare (Agent C) | Rule-derived + confirmed edges; Kahn layers; revision comparison with the "same structure, changed quantities" distinction |
| Fixtures (Agent E) | Three synthetic, S4-independent models (+ revised variants); unit bug found by Agent A and fixed |
| Orchestration, API, launcher (lead) | `generator.py`, `server.py` (8783), `launch_autonomous.py` |
| Frontend (lead) | Construction Intelligence workspace; Model (S4 load + authored/computational), Engineering (live API), R0 pane, AI (live status) |
| Sticky-header defect | Reproduced (4/9 and 7/9 rows not hit-testable), fixed, verified |

## Automated tests (unittest)

`.\.venv\Scripts\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p "test_*.py"` → **Ran 97 tests, OK** (understanding 15, phases/WBS/activities 26, dependencies/sequence/compare 27, fixtures 14, lead acceptance 15). The acceptance tests check: binding to uploaded bytes; phases differ across buildings (no foundation without footings; no roof/floor phases on a single level); every phase/activity/edge has rule, rationale, evidence; no duration/date/cost anywhere; timed scheduling blocked; acyclic, no duplicates, no missing endpoints, every activity sequenced once; contacts never "verified"; unsupported items listed, not invented; determinism (byte-identical output hash); meshes equal the uploaded geometry; S4 V1→V2 keeps the phase structure while quantities change; an added storey changes phases; engineering binding only for the registered bytes.

## Browser rehearsals (Edge, real pointer events; `rehearse_integrated.py`)

| Viewport | Result | Register |
|---|---|---|
| 1920 × 1080 | 32 / 32 | `evidence/register_1920x1080.json`, screenshots `evidence/integrated_1920x1080/` |
| 1600 × 900 | 32 / 32 | `evidence/register_1600x900.json` |
| 1366 × 768 | 32 / 32 | `evidence/register_1366x768.json` |

Covers: landing → animation (forward and reverse) → manual S4 uploads → comparison (counts from API; authored vs computational) → every register row by real click → scroll-edge hit-testing → 3D pointer selection → inspector → engineering evidence with selection preserved (API values, deltas, 0/16 vs 16/16) → revision switch → construction generation from uploaded files → phase selection → slider/Play → 3D element selection → graph/readiness/compare → V1/V2 switch → unrelated multistorey upload (different phase structure, project → external, Engineering "unavailable", stale S4 comparison cleared) → R0 banner and embedded viewer → AI status (results pending, official run not authorized) → GraphSAGE diagram; no external requests; no page or console errors; no clipped controls. Also `tools_legacy_check.py`: the updated UI works on Codex's preserved 8782 service and degrades clearly where construction routes are absent.

## Generation evidence

`evidence/GENERALIZATION_AND_S4_EVIDENCE.md`, `generalization_summary.json`, `comparisons.json`, `generation_*.json` (full outputs, deterministic). Summary: S4 V1 and V2 both 2 phases (Vertical, Horizontal), 81 activities, 108 edges (100 rule-derived candidate / 8 engineering-confirmed), 15 layers; multistorey core 8 phases / 481 activities / 618 edges / 27 layers; adding a storey → 10 phases; edge-case model → supported subset only, 4 unsupported listed.

## Open items (not done)

Independent verifier review of the engine and UI; engineering review of the rule library (all `proposed_requires_engineering_review`); a timed-schedule eligibility service (none exists); Option A v0.1 byte-exact backup was not kept; desktop PowerPoint/projector check; Codex acknowledgement of file ownership and the new port.
