# Speckle M4 / M5: work that can proceed without live Speckle access

Status: **plan only; no implementation yet** (2026-11-29). Nothing here has been validated against a live Speckle version. Live receive (M3) is blocked until the project lead provides credentials, identifiers and authorization. Ahmed's overlap convention (M-A) is a pending dependency and is not assumed anywhere.

**Demo safety:** the local fallback viewer (`research/implementation/speckle_milestone/fallback.py`, tested by `test_milestone.py`, 2/2 on 2026-11-29) stays the reliable demonstration path for 3 December 2026. No work below modifies it, or the accepted Stage 5.4D assets it reuses.

## M5: unexpected IFC GUID validation (separate module)

**Gap:** `speckle_identity.identity_map` skips any object whose GUID is not in the expected set (`if guid not in expected: continue`). As a result, extra IFC elements in a Speckle version go undetected. Acceptance needs **set equality**: expected ⊆ received, and nothing unexpected in the element classes.

**Plan:** add a new module, `research/implementation/speckle_milestone/guid_audit.py`. It does not modify `speckle_identity.py`.
- `extract_ifc_guid(properties)`: the same rule as `identity_map`. It reads `"IFC GUID"`, `"IFC Attributes.GlobalId"` or `"IFC Attributes"["GlobalId"]`, rejects conflicts, and validates the 22-character IFC GUID pattern.
- `audit_guid_set(objects, expected, *, is_element)`: returns a report with `missing`, `unexpected`, `duplicates`, `malformed` and `conflicting`, plus a pass/fail verdict. It never silently skips an object.
- **Element filter is required.** Spatial-structure objects (`IfcProject`, `IfcSite`, `IfcBuilding`, `IfcBuildingStorey`) also carry GlobalIds. A naive "every GUID must be expected" check would fail on them. The `is_element` predicate is injected. Its live implementation depends on the **unverified** Speckle property shape (M3 finding), so the module ships with a fixture predicate only.
- **Tests (`unittest`, `.venv`):** labelled fixtures `FIXTURE_ONLY_shape_unverified_until_M3`. They cover the exact match, a missing GUID, an extra element GUID, spatial objects ignored, a duplicate, a malformed GUID, conflicting direct and nested values, and the `"IFC Attributes"` dict and dotted-key variants.

**Integration recommendation (for coordination with Agent 1):**
1. Agent 1 extracts the GUID-reading lines of `identity_map` into a shared `extract_ifc_guid`, or imports it from `guid_audit`. This prevents two copies drifting apart.
2. `inspect_version` calls `audit_guid_set` on the full `received.objects` **before** `identity_map`, and refuses on any `unexpected`.
3. The live `is_element` predicate is written only after M3 records the raw property shape.
4. Until both steps are done, `guid_audit` is a standalone checker. It is not part of the inspection gate.

## M4: linked viewer components that are testable offline

| # | Component | Offline basis | Depends on live Speckle? |
|---|---|---|---|
| A | **Link-table contract**: one row per IFC GlobalId with `activity_ids` (from `viewer.json` `activity_ids_by_element_global_id`), `speckle_application_id` and `viewer_object_id`, plus a `link_status` of `local_only` / `speckle_identity_verified` / `viewer_selection_verified`. Includes a validator. | Fresh milestone bundle; labelled fixtures | No. Live values fill the same schema later. |
| B | **Selection-adapter interface** (JS): `select(globalIds)`, `isolate(globalIds)`, `onSelect(callback)`. Implemented first by a local adapter over the existing Plotly view, in a **new** file. The accepted `stage5_4d/app.js` is not modified. | Fallback viewer, Edge via Playwright | No |
| C | **Bidirectional selection tests**: activity → elements and element → activities through the adapter interface, run in Edge. | Fallback viewer | No. The Speckle adapter must later pass the same tests. |
| D | **Labelled Speckle response fixture**: a synthetic object list in the shape `speckle_identity` currently assumes. It is labelled as assumption-based and replaced by recorded M3 output. | Assumptions in `speckle_identity.py` | Shape is **unverified** |
| E | **Architecture decision record**: hosted embed (iframe) vs `@speckle/viewer` npm package. The npm route needs Node.js, which is not installed by decision; the embed may not allow programmatic two-way selection. | Documentation review | Final choice needs a live proof |

**Not claimable offline:** any statement that Speckle object IDs map to viewer-selectable nodes, that selection works in the hosted viewer, or that integration is validated. Those wait for M3 plus a live proof on the pinned version.

## Sequencing (after setup is complete and implementation is authorized)

1. M5 module and tests (test-first).
2. M4-A link-table contract and validator.
3. M4-B/C adapter interface and Edge tests against the fallback.
4. M4-E decision record. Node.js only if approved.
5. After authorization: M3 live receive on the pinned version, record the property shape, then the live `is_element`, M4-D replacement and the Speckle adapter.
