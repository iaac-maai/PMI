# PMI autonomous construction intelligence: operator guide (candidate `autonomous-0.1`, 2 December 2026)

Upload an IFC building and PMI **generates** its construction phases, work breakdown structure, activities, dependencies and an
untimed construction sequence from that building's own data, then shows the uploaded geometry building up in the generated order.
Nothing is a predefined list: a model without footings gets no foundation phase; a single level gets no floor-by-floor phases; a
multistorey model with a wall core gets foundation, core, per-lift and roof phases.

Scope: `hypothetical_fixture_only`, `real_project_eligible: false`. D13 active; all 88 engineering approvals pending. **Untimed only:**
no duration, calendar date, cost or schedule is produced. The timed-schedule action stays disabled. No LLM and no neural network is
involved: classification, geometry, rules and graph algorithms only. Frozen C02 and the launcher are untouched.

## Start (single command, from `C:\Users\Chloe\PMI\PMI`)

```powershell
& .\.venv\Scripts\python.exe -B .\outputs\pmi_autonomous_construction_20261202\launch_autonomous.py
```

Verifies the registered R0 bytes, authenticates (or starts) the unchanged R0 viewer on 8765, starts the service on **8783** and opens
Edge. Add `--check-only` to validate startup without opening a browser. Ctrl+C stops what it started. Codex's launcher
(`pmi_integrated_development_20261202\launch_demo.py`, port 8782) and the REV3 launcher (8780/8781) are unchanged and can run beside it.

## Demonstration path

1. Landing page → scroll or press Enter → **01 Model Intelligence**. Upload `S4_V1_computational_IFC4.ifc` and `S4_V2_computational_IFC4.ifc`
   (in `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc/`), or press **Load S4 reference pair**.
   Nine meshes per revision; 8 modified (4 authored changes, 4 computational consequences) and 1 metadata-only slab, all read from the API.
2. Select an element in the register or in 3D → **Open engineering evidence →** (selection is preserved).
3. **02 Engineering Intelligence**: V1/V2 net concrete (calculated), formwork (hypothetical) and reinforcement (synthetic) with absolute and
   percentage differences, element evidence, activity packages, workforce assumptions, dependency declarations, missing inputs,
   readiness gates, source provenance. Production graph 0/16 horizontal bounds versus isolated candidate 16/16 (not promoted, not independently accepted).
4. Press **Generate construction phases →** (or open **03 Construction Intelligence** and generate from files). The hierarchy, phase strip,
   activities, dependency graph, readiness and V1/V2 comparison are outputs. Use the slider or Play: completed = cobalt, active =
   vermilion, started and waiting = pale vermilion, upcoming = powder. Select a phase, a work package, an activity or an element in 3D.
5. Upload `fixtures/multistorey_core.ifc` in the same workspace: a different building gives a different, larger phase structure and **no**
   S4 engineering evidence (Engineering Intelligence says “unavailable”).
6. **04 Controlled Reference R0**: the authenticated reference schedule, explicitly not the plan of any model. **05 AI Research**: C02 status from the versioned API (official results pending), GraphSAGE diagrams on an illustrative toy graph.

## Versioned construction API (port 8783)

All JSON are `{context, data}`; every resource is bound to the model SHA-256, project, revision, rule-library version (`pmi-rc-rules/0.1`),
generation version (`pmi-construction-generation/1`), output hash and qualification status (`untimed_preview_requires_engineering_review`).

| Method / route | Purpose |
|---|---|
| `POST /api/v1/construction/generate` (raw IFC, `X-Model-Name`) | Generate phases, WBS, activities, dependencies, sequence, readiness, element assignments (+ meshes) |
| `GET /api/v1/construction/registered/s4/{V1,V2}` | Same, for the byte-verified registered S4 file, with engineering binding |
| `GET /api/v1/construction/{sha}/{summary,phases,wbs,activities,dependencies,sequence,elements,readiness,unresolved,evidence,meshes}` | Retrieve a generated resource; unknown fingerprints → 404 (no cross-model contamination) |
| `GET /api/v1/construction/compare?a={sha}&b={sha}` | Construction-intelligence comparison of two generations |

Codex's routes (`/api/v1/compare`, `/api/v1/projects/...`, `/api/v1/research`, R0 readiness) are served unchanged by the same process.
S4 engineering evidence is attached only to the byte-exact registered files (SHA-256 `f142bef8…` and `bb97ad70…`).

## How the engine works (all rules named, versioned, explained)

`understand` (ifcopenshell geometry, classes, materials, containment, bbox contacts, support candidates, continuity) → `phases`
(elevation/geometry-driven clustering; storey names are labels only) → `wbs` → `activities` (rule library; applicable activities only)
→ `dependencies` (intra-element chain, support, retention, joint, temporary-works; `engineering_confirmed` only for exact declared pairs
of a registered model, otherwise `rule_derived_candidate`; side contacts stay *unresolved*) → `phase_graph` → `sequence` (Kahn layers).
Physical contact is never presented as verified structural support. Details: `docs/*.md`, `SPEC.md`.

## Tests and evidence

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p "test_*.py"   # 97 tests
& .\.venv\Scripts\python.exe -B .\outputs\pmi_autonomous_construction_20261202\rehearse_integrated.py --viewport 1600x900      # 32 browser checks
```

`evidence/` holds the S4 V1/V2 generation outputs, comparisons, generalization summary, the three-resolution browser registers and screenshots.
