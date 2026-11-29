# M4-A link-table contract (`pmi-m4-link-table/1`)

Status: **draft contract, offline only** (2026-11-29). The table shape and the offline validator are implemented and unit-tested. The evidence-record schema in section 4 is **PROPOSED, pending M3/M4 live results**. It has not been checked against a live Speckle version or the hosted viewer, and nothing in this document is evidence that Speckle or viewer linking works.

- Implementation: `research/implementation/speckle_milestone/link_table.py` (standard library only; runs in `.venv` and `.venv-planning`).
- Tests: `research/implementation/speckle_milestone/test_link_table.py` (`unittest`, temporary directories only).
- Plan reference: `docs/speckle_m4_m5_independent_work_plan.md`, section M4, component A. Task: `docs/task_queue.md` T03.

## 1. Purpose and inputs

The link table has one row per IFC GlobalId of a fresh milestone bundle. Each row links the GlobalId to its schedule activities and, once evidence exists, to a Speckle application ID and a viewer-selectable object ID.

Inputs from the bundle directory:

| File | Used fields |
|---|---|
| `ifc_identities.json` | `source_ifc_sha256`, `global_ids` |
| `viewer.json` | `contract_version` (must be `pmi-ifc4d-viewer/1`), `activities_by_id`, `activity_ids_by_element_global_id`, `status.SourceIfcSha256`, `status.InputState` (must be `hypothetical_fixture`), `status.RealProjectEligible` (must be `false`) |
| `provenance.json` (optional) | if present, `viewer_sha256` must equal the SHA-256 of `viewer.json` bytes and `source_ifc_sha256` must equal the identities value |

The bundle is refused when a GlobalId is malformed or duplicated, when the identity set and the viewer mapping keys differ, or when a mapped activity is missing from `activities_by_id`.

## 2. Table schema

Top-level object. The fields are exact: missing or extra fields are rejected.

| Field | Type | Rule |
|---|---|---|
| `contract_version` | string | `pmi-m4-link-table/1` |
| `scope` | string | `hypothetical_fixture_only` |
| `real_project_eligible` | boolean | must be the boolean `false` (`0` or `null` are rejected) |
| `evidence_schema_status` | string | `PROPOSED_pending_M3_M4_live_results`. It changes only through a new contract version after M3/M4 live results are reviewed |
| `provenance.viewer_json_sha256` | hex SHA-256 | of the exact `viewer.json` bytes |
| `provenance.ifc_identities_json_sha256` | hex SHA-256 | of the exact `ifc_identities.json` bytes |
| `provenance.source_ifc_sha256` | hex SHA-256 | copied from `ifc_identities.json` |
| `provenance.viewer_contract_version` | string | copied from `viewer.json` |
| `rows` | array | one row per GlobalId, sorted by `global_id` |

Row fields (exact):

| Field | Type | Rule |
|---|---|---|
| `global_id` | string | 22-character IFC GUID `[0-3][0-9A-Za-z_$]{21}`; must be in `ifc_identities.json`; unique across rows; every identity GlobalId must have a row |
| `activity_ids` | array of strings | sorted, unique, all present in `viewer.json` `activities_by_id`, and equal as a set to `activity_ids_by_element_global_id[global_id]` |
| `speckle_application_id` | string or `null` | `null` unless evidence supports it (section 3); non-null values are non-empty, contain no whitespace or control characters, are at most 256 characters, and are unique across rows |
| `viewer_object_id` | string or `null` | same rules as above, unique across rows |
| `link_status` | string | one of `local_only`, `speckle_identity_verified`, `viewer_selection_verified` |
| `evidence` | array of evidence records | empty for `local_only` (section 4) |

Serialization (`dumps_link_table`): UTF-8 JSON, ASCII-escaped, sorted keys, 2-space indent, LF, trailing newline. The table has no timestamps, so the same bundle bytes always produce the same table bytes.

## 3. Status ladder

A status may never be higher than its evidence supports. The validator rejects any row that claims more than its evidence records structurally support (see §4). That is a structural check, not proof that the evidence is genuine.

| `link_status` | `speckle_application_id` | `viewer_object_id` | Required evidence records | Allowed evidence kinds |
|---|---|---|---|---|
| `local_only` | `null` | `null` | none (empty list) | none |
| `speckle_identity_verified` | non-null | `null` (no selection proof yet) | exactly one `speckle_identity` | `speckle_identity` |
| `viewer_selection_verified` | non-null | non-null | exactly one `speckle_identity` and exactly one `viewer_selection`, both pinned to the same Speckle project/model/version | `speckle_identity`, `viewer_selection` |

**Offline output is always `local_only`.** `build_link_table` never fills `speckle_application_id` or `viewer_object_id` and never adds evidence. Live values are expected to fill the same row fields later, through a separate, reviewed step. If the live M3/M4 results require any change to the PROPOSED evidence-record schema (§4), that change is a new contract version (`/2`; see §7), not an in-place edit of `/1`.

## 4. Evidence records: PROPOSED, pending M3/M4 live results

These fields are the minimum the validator requires today. They are a proposal. They are **not validated** against real M3 receive output or an M4 live selection proof, and they may change when those results are recorded. Fixtures in the tests that use these records are structural only and are labelled as such.

Common fields (exact set per kind; missing or extra fields are rejected):

| Field | Rule |
|---|---|
| `kind` | `speckle_identity` or `viewer_selection` |
| `recorded_at` | ISO 8601 timestamp with a timezone offset |
| `speckle_project_id`, `speckle_model_id`, `speckle_version_id` | pinned identifiers matching `[a-zA-Z0-9_-]{1,100}` (the same rule as the existing read-only inspector) |
| `source_ifc_sha256` | must equal the bundle `source_ifc_sha256`, which binds the Speckle version to the same IFC bytes |
| `artifact_sha256` | hex SHA-256 of the immutable recorded artifact (for example the raw inspection output or the browser test log) |

Kind-specific fields:

| Kind | Extra fields | Rule |
|---|---|---|
| `speckle_identity` | `speckle_application_id` | equals the row value |
| `viewer_selection` | `viewer_object_id`, `directions` | `viewer_object_id` equals the row value; `directions` contains exactly `activity_to_element` and `element_to_activity` |

**Limitation:** the validator checks structure and consistency only. It cannot confirm that `artifact_sha256` refers to a real, retained artifact, or that the artifact shows what the record claims. A reviewer must check that until an artifact-verification step is agreed.

**Robustness:** the validator always returns error strings. Malformed JSON value types (lists or objects where strings are expected) are reported as errors and never raise.

## 5. Not claimable offline

A `local_only` table, and any test in this module, does **not** support any statement that:

- Speckle object IDs map to viewer-selectable nodes;
- selection works in the hosted viewer;
- Speckle or viewer integration is validated.

Those claims wait for M3 (live receive on the pinned version, with the raw property shape recorded) plus a live selection proof on that pinned version (M4). All outputs keep `scope: hypothetical_fixture_only` and `real_project_eligible: false`. All 88 engineering approvals remain PENDING, and this contract approves nothing.

## 6. Interfaces

```text
build_link_table(bundle_dir) -> dict                 # raises LinkTableError on an unusable bundle
validate_link_table(table, source) -> list[str]       # source: bundle dir or load_bundle(...) Bundle; [] = valid
load_bundle(bundle_dir) -> Bundle(viewer, identities, viewer_sha256, identities_sha256)
dumps_link_table(table) -> bytes
```

CLI (refuses an existing output file and a missing output directory; writes only the named file; exits non-zero if the bundle is refused or validation fails):

```powershell
& .\.venv\Scripts\python.exe -B -m research.implementation.speckle_milestone.link_table --bundle <dir> --output <new-file.json>
```

## 7. Versioning

- `pmi-m4-link-table/1` is this draft. Any change to fields, status rules or evidence requirements needs a new version string, updated tests and a verifier review. A validator for version N rejects other versions.
- Replacing the PROPOSED evidence schema with one based on recorded M3/M4 results is a version change (`/2`). It also changes `evidence_schema_status`.
- The supported input contract is `pmi-ifc4d-viewer/1`. A new viewer contract version must be added explicitly after review.

## 8. Open items (not implemented in `/1`)

- **Reverse consistency (verifier finding F05, out of scope for T03):** the bundle check does not confirm that each activity mapped to a GlobalId lists that GlobalId in `activities_by_id[activity].element_global_ids`. Only the forward mapping `activity_ids_by_element_global_id` is checked.
- **Artifact verification:** there is no check that the artifact behind `artifact_sha256` exists and matches (§4 limitation).
- **ID conventions:** the validator does not require `speckle_application_id` to differ from `global_id` or `viewer_object_id`, because the real Speckle convention is unknown until M3.
