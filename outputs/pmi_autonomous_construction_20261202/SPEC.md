# PMI autonomous construction generation: interface specification (v1, 2 December 2026)

Candidate root: `outputs/pmi_autonomous_construction_20261202/` (git-ignored, isolated). Interpreter: `.venv\Scripts\python.exe -B` (Python 3.14, ifcopenshell 0.9.0.post1, numpy). Python 3.14, no new dependencies. **unittest only** (no pytest). Scope: `hypothetical_fixture_only`, `real_project_eligible: false`. D13 active; 88 approvals pending; **no timed schedule, no duration, no cost, no calendar date anywhere**. Reinforced-concrete cast-in-place only (classes IfcColumn, IfcBeam, IfcSlab, IfcFooting, IfcWall; others are listed as `unsupported`, never silently dropped, never invented).

Principle: every phase, work package, activity and dependency is DERIVED from the model and from a named rule in the knowledge library, carries a `rationale` and `evidence`, and is deterministic (same bytes in → byte-identical JSON out). Nothing is hard-coded to S4. Physical contact is never called verified structural support. No structural-safety inference. No arbitrary edges to make a graph connected.

Protected/owned: do NOT modify anything outside your own listed files. Read-only reuse of `pmi_core/**`, `outputs/pmi_integrated_development_20261202/**` (Codex), `research/**` is allowed. Never touch frozen C02, the launcher, approvals, integrity manifests.

## Stage 1: IFC understanding (module `engine/ifc_understanding.py`, owner: Agent A)

`understand(ifc_path: str, display_name: str | None = None) -> dict` (pure; reads the file; uses ifcopenshell + ifcopenshell.geom + ifcopenshell.util.element; world coordinates in metres, z up). Also `python engine/understand_worker.py <ifc> [--name N]` prints the JSON to stdout (used by the server in a subprocess with `-I -B`).

```
{ "schema_version": "pmi-ifc-understanding/1",
  "model": {"name", "sha256", "schema", "bytes", "ifc_project_global_id", "unit": "m"},
  "storeys": [{"global_id", "name", "elevation_m"}],              # as declared; NEVER trusted alone
  "elements": [{                                                   # supported structural elements only, sorted by (z_base, class, name, gid)
      "global_id", "ifc_class", "name", "short_id",                # short_id = Tag or Name
      "orientation": "vertical|horizontal|other",                  # from dims/class, e.g. height>=max(plan dims) -> vertical
      "material": {"names": [..], "category": "concrete|steel|timber|masonry|unknown", "supported": bool},
      "storey_global_id": str|null, "storey_name": str|null,       # spatial containment
      "bbox": {"min": [x,y,z], "max": [x,y,z]}, "dims_m": {"x","y","z"}, "z_base_m", "z_top_m",
      "quantities": {"net_volume_m3_authored": float|null, "authored_source": str|null,
                     "volume_m3_geometry": float|null, "surface_area_m2_geometry": float|null},
      "geometry": {"status": "ok|failed", "triangles": int, "mesh": {"vertices": [[x,y,z],..], "faces": [[i,j,k],..]}|null, "error": str|null}}],
  "unsupported": [{"global_id", "ifc_class", "name", "reason"}],  # other classes, non-concrete structural material, geometry failures
  "levels": {"tolerance_m": 0.05,
      "decks": [{"id", "z_base_m", "z_top_m", "element_ids": [gid..]}],    # clusters of HORIZONTAL elements by z_base within tolerance
      "lifts": [{"id", "z_base_m", "z_top_m", "element_ids": [gid..]}]},  # clusters of VERTICAL elements by (z_base, z_top)
  "foundation_present": bool,                                      # IfcFooting present, or elements wholly below the lowest vertical base
  "contacts": [{"id", "a", "b", "normal_axis": "x|y|z", "area_m2", "a_below_b": bool|null, "kind": "vertical_contact|horizontal_contact", "evidence": str}],   # face contact from bbox/mesh proximity (<= tolerance) with area > 1e-4 m2; ids deterministic
  "support_candidates": [{"id", "supporting", "supported", "contact_id", "basis": "vertical_contact", "verified": false,
                          "note": "geometric contact; not verified structural support"}],   # only: lower element top touches upper element base with plan overlap; plausible class pairs (footing->column|wall, column->beam|slab, wall->beam|slab, beam->slab|column? beam->slab only)
  "continuity": [{"id", "kind": "column_stack|wall_stack", "element_ids": [lower..upper]}],
  "diagnostics": [str..] }
```
Deterministic ids: `id = uuid5(NAMESPACE_URL, f"pmi/{model_sha256}/{kind}/{key}")` where key is built from sorted GlobalIds. No exceptions leaking: geometry failures are recorded per element.

## Stage 2: phases, WBS, activities (owner: Agent B)

Modules: `engine/knowledge_library.py` (`LIBRARY_VERSION = "pmi-rc-rules/0.1"`, `RULES` dict keyed by rule id, each `{id, title, applies_to, description, source}`; activity templates; required-input catalogue), `engine/phases.py`, `engine/wbs.py`, `engine/activities.py`.

* `generate_phases(und: dict) -> list[dict]`. Phase categories (data-driven, none mandatory): foundation, vertical structure per lift, horizontal structure per deck, structural core (walls forming a compact continuous group), roof/top deck (only when above the top lift), zones (plan-connected components of the contact graph within a deck when more than one), repeated structural cycles (same class multiset and plan footprint within tolerance across lifts) and construction-joint stages. Derive from geometry (elevations, classes, contacts), NOT from storey names alone; storeys are used only as labels/evidence and a disagreement between declared storey and geometry is recorded in `evidence`. **A model without footings must produce no foundation phase; a single-level model must not produce floor-by-floor phases.** Phase record:
  `{"id","name","category","element_ids","storeys":[names],"zone": str|null,"purpose","predecessors":[phase ids],"successors":[phase ids],"rationale","evidence":[str],"assumptions":[str],"qualification_status":"proposed_requires_engineering_review"}`. `predecessors/successors` are initially empty and filled by Stage 3 (`phase_graph.derive`).
* `build_wbs(und, phases) -> {"nodes": [ {id,parent_id,level:"project|phase|zone|work_package|element_group|activity",code,name,element_ids,grouping:"rule|proposed_requires_engineering_review",rationale} ], "tree": nested}` (activity leaves are added by `attach_activities`). Hierarchy adapts: Project -> Phase -> (Storey or zone, only when it distinguishes something) -> Work package (class + construction method) -> Element group -> Activity. Uncertain groupings are flagged `proposed_requires_engineering_review`.
* `generate_activities(und, phases, wbs, binding=None) -> list[dict]` selects applicable activities per element from the library (not every activity for every element): TEMP_SUPPORT (horizontal elements above grade), FORM, REBAR, INSPECT (pre-pour), POUR, CURE, RELEASE (strength verification/release), STRIP (formwork removal), TEMP_SUPPORT_REMOVE; JOINT_PREP and JOINT_INSPECT only at interfaces between elements cast in different phases (from `support_candidates`). Embedded items only if the model carries evidence (otherwise absent, not invented). Activity record:
  `{"id","type","name","phase_id","work_package_id","element_ids":[gid],"quantity":{"value","unit","basis","classification":"geometry_derived_preview|engineering_bound"}|null,"required_resources":[{"category","status":"unresolved"}],"required_inputs":[{"code","description","status":"missing|provided_hypothetical"}],"source_rule","rationale","qualification_status":"untimed_preview","duration":null,"schedulable":false}`.
  `binding` (optional, S4 only): `{"registered": "s4", "revision": "V1|V2", "engineering_status": str, "missing_input_codes": [..], "provided_inputs": {...}}`; when absent, required inputs are all `missing` and quantities are `geometry_derived_preview`. Never put S4 engineering quantities on a model without binding.

## Stage 3: dependencies, sequence, comparison (owner: Agent C)

Modules `engine/dependencies.py`, `engine/phase_graph.py`, `engine/sequence.py`, `engine/compare.py`.

* `infer(und, phases, activities, binding=None) -> {"edges": [...], "unresolved": [...], "potential_resource_dependencies": [...], "checks": {...}}`. Edge: `{"id","predecessor": activity id,"successor": activity id,"relation":"FS","kind":"intra_element|support|retention|joint|temporary_works","status":"engineering_confirmed|rule_derived_candidate","rule_id","rationale","evidence":[..],"lag": null}`. Sources: intra-element method chain (rule); support candidates (rule SUP: supporting element's RELEASE precedes supported element's FORM; marked `rule_derived_candidate`); retention (rule RET: supported slab STRIP precedes supporting beam STRIP where applicable); joints (JOINT_PREP, JOINT_INSPECT between supporting RELEASE/STRIP and supported POUR); temporary works. `engineering_confirmed` ONLY when `binding["confirmed_dependencies"]` (list of `{"predecessor": "gid:EVENT", "successor": "gid:EVENT"}`) contains the exact pair (`EVENT` = activity type). Contacts that are not support candidates (side contacts) go to `unresolved` with reason, never to `edges`. `checks`: `acyclic`, `no_duplicates`, `no_missing_endpoints`, `no_contradictions`, `deterministic_hash` (sha256 of canonical edges), counts by kind/status. Raise `ValueError` on a cycle (do not hide it).
* `phase_graph.derive(phases, activities, edges) -> phases` fills `predecessors/successors` only where an activity edge crosses phases (no other source).
* `sequence.generate(phases, activities, edges, und) -> dict`: `{"untimed": true, "layers": [{"index","activity_ids","element_ids","phase_ids"}], "order": [activity ids, Kahn with deterministic tie-break], "phase_spans": [{"phase_id","first_layer","last_layer"}], "parallel_groups": [{"layer","activity_ids"}] (logically parallel only; NOT resource-feasible), "element_timeline": {gid: {"first_layer","cast_layer","released_layer","last_layer"}}, "assumptions": [..], "interpretation": "Layers are dependency depth, not calendar time."}`. `cast_layer` = layer of the element's POUR; `released_layer` = layer of RELEASE (else last).
* `compare.compare(gen_a, gen_b) -> dict`: phases added/removed/modified/unchanged (match by category + overlap of GlobalId sets, never by id), work packages, element assignments (moved elements), activities added/removed (key = element gid + type), quantity changes (per element, geometry-derived), dependency changes (key = predecessor key + successor key + kind), resource requirements, readiness/qualification changes, and a `summary` with plain statements, including `"phase_structure_changed": bool` and an explanation when geometry changed but the phase structure did not.

`gen` (a full generation) = `{"phases","wbs","activities","dependencies":{edges,...},"sequence","readiness","unresolved_relationships","model": und["model"], "unsupported": und["unsupported"], "versions": {...}}` assembled by the lead (`engine/generator.py`).

## Deliverable rules for every agent
Own only your listed files plus your own `tests/test_<area>.py` (unittest). Tests must run with `.\.venv\Scripts\python.exe -B -m unittest discover -s outputs/pmi_autonomous_construction_20261202/tests -p "test_<area>*.py"` from the repo root. Add a short `docs/<area>.md` note (design, rules, limitations). Report: files, test counts, any interface deviations. No commits, no network, no destructive operations.
