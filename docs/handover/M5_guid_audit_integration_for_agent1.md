# M5 handover: GUID audit integration (for Agent 1)

Status (2026-11-29): `guid_audit.py` exists as a **standalone offline checker**. It is **not** part of the `speckle_identity` inspection gate. Nothing in it has been run against a live Speckle version. `speckle_identity.py` was not modified.

- Module: `research/implementation/speckle_milestone/guid_audit.py` (standard library only; importable from Python 3.12 and 3.14)
- Tests: `research/implementation/speckle_milestone/test_guid_audit.py` (45 `unittest` tests, all fixtures labelled `FIXTURE_ONLY_shape_unverified_until_M3`)
- Plan: `docs/speckle_m4_m5_independent_work_plan.md`, section M5

## The gap it closes

`identity_map` skips every object whose GUID is not in the expected set (`if guid not in expected: continue`), so extra IFC elements in a received version go undetected. Acceptance needs set equality on the element classes: every expected GUID is received, and no unexpected element GUID is present.

## API

```python
FIXTURE_LABEL = "FIXTURE_ONLY_shape_unverified_until_M3"
GUID_PATTERN = re.compile(r"[0-3][0-9A-Za-z_$]{21}")   # same as speckle_identity.GUID

class GuidAuditError(ValueError)                        # base refusal
class ConflictingGuidError(GuidAuditError)              # .values; message "Conflicting IFC GlobalId properties."
class MalformedGuidError(GuidAuditError)                # .reason in {"type", "pattern"}, .value; message "Invalid IFC GlobalId (<reason>)."

extract_ifc_guid(properties) -> str | None
audit_guid_set(objects, expected, *, is_element) -> dict
fixture_is_element(obj) -> bool                         # FIXTURE ONLY
```

### `extract_ifc_guid(properties)`

It uses the same keys and precedence as `identity_map`: `"IFC GUID"`, `"IFC Attributes.GlobalId"`, and `"IFC Attributes"["GlobalId"]`, the last only when `"IFC Attributes"` is a `dict`. Falsy values count as absent. Values are not stripped or normalised.

- Returns `None` when no source carries a value.
- Raises `TypeError` when `properties` is not a mapping.
- Raises `ConflictingGuidError` when any two non-empty sources differ. This is checked before the pattern.
- Raises `MalformedGuidError` when the agreed value is not a `str` or does not fully match `GUID_PATTERN`.

The exception messages begin with `Conflicting ` or `Invalid `. **These messages are not shown by `speckle_identity.main()` today.** Its sanitiser shows a message only when `type(error) is ValueError` *exactly* and the message starts with an allowed prefix. `GuidAuditError` and its subclasses are `ValueError` subclasses, so they fail the exact-type test; `main()` would print only the class name (for example `ConflictingGuidError`), and the same applies to `TypeError`. Agent 1 has two options, and the choice is Agent 1's:

- **Option 1 (no sanitiser change).** At the integration point in `inspect_version`, catch `GuidAuditError` and `TypeError` and re-raise them as a plain `ValueError` whose message starts with an allowed prefix (for example `raise ValueError(str(error)) from None`, or `ValueError("Invalid ...")` for `TypeError`). Apply the same rule to the audit-FAIL refusal.
- **Option 2 (change Agent 1's own file).** Change the sanitiser in `speckle_identity.main()` to accept `isinstance(error, ValueError)`, or to name `GuidAuditError` explicitly. This widens what can be printed, so Agent 1 should check that no SDK exception subclassing `ValueError` can carry credentials or presigned URLs with one of the allowed prefixes.

`guid_audit` itself does not depend on either option.

### `audit_guid_set(objects, expected, *, is_element)`

- `objects` is any iterable of objects exposing `.properties`, and optionally `.application_id` (the shape `identity_map` assumes).
- `expected` is a non-empty collection of valid GUIDs with no duplicates. If it is empty, duplicated or malformed, the call raises `GuidAuditError` (or `MalformedGuidError`); this mirrors the check in `main()`. Entries are type-checked before `set()` is built, so non-string or unhashable entries also raise `GuidAuditError` rather than a bare `TypeError`.
- `is_element` is keyword-only and **required**; there is no default predicate.

Every object is passed to `is_element` and lands in exactly one GUID bucket: valid, `no_guid`, `malformed` or `conflicting`. The tests enforce `total_objects == with_valid_guid + no_guid + malformed + conflicting == element_objects + ignored_non_element`.

The report contains:

- labels: `fixture_label`, `shape_status: "unverified_until_M3"`, `live_validation: false`, `scope: "hypothetical_fixture_only"`, `real_project_eligible: false`
- `verdict`: `"PASS"` / `"FAIL"`
- `missing`, `unexpected`, `matched`, `ignored_non_element_guids`: sorted GUID lists
- `duplicates`: `[{"guid", "occurrences"}]`, sorted by GUID
- `malformed`: `[{"index", "application_id", "reason", "value"}]`, where `reason` is `type`, `pattern` or `properties_not_mapping`
- `conflicting`: `[{"index", "application_id", "values"}]`
- `elements_without_guid`: `[{"index", "application_id"}]`
- `counts`: one count for each of the above, plus `total_objects`, `element_objects`, `ignored_non_element`, `with_valid_guid`, `no_guid` and `expected`

The `application_id` is echoed only to locate an object. It is never compared with the GlobalId.

The verdict is `FAIL` if any of `missing`, `unexpected`, `duplicates`, `malformed`, `conflicting` or `elements_without_guid` is non-empty. Only element GUIDs are compared with `expected`. Duplicates, malformed GUIDs and conflicts fail **regardless of element status**, because an IFC GlobalId is unique per file.

## Integration recommendation (from the plan)

1. **Shared extractor.** Replace the GUID-reading lines of `identity_map` with `guid = extract_ifc_guid(obj.properties)`, imported from `guid_audit`, so that the two copies cannot drift. Note the stricter behaviour below.
2. **Audit before mapping.** In `inspect_version`, materialise `received.objects` once, call `audit_guid_set(objects, expected, is_element=<live predicate>)` before `identity_map`, and **refuse** on `verdict == "FAIL"`, in particular on any `unexpected`. Raise a **plain** `ValueError` (not a subclass) whose message starts with an allowed prefix such as `Invalid ` or `Missing ` (see Option 1 and Option 2 above). Do not print the report's raw values next to SDK errors.
3. **Live predicate only after M3.** Write the live `is_element` only after the first authorised receive has recorded the raw property shape: where the IFC class lives, and how spatial objects and Speckle collections appear. `fixture_is_element` reads a fixture-only attribute, `fixture_ifc_class`, which live objects do not have. **Never use it on live data.** With live objects it classifies everything as a non-element, so every expected GUID would be reported missing. It fails closed, but it is meaningless.
4. Until steps 1 to 3 are done, `guid_audit` stays a standalone checker outside the inspection gate.

## Differences from `identity_map`'s current behaviour

`extract_ifc_guid` is stricter than `identity_map` in the following ways. All of them are refusals, not relaxations.

- **Dotted key versus nested dict.** `identity_map` computes `nested = dotted or dict["GlobalId"]`, so it silently prefers the dotted key when the two differ. `extract_ifc_guid` raises `ConflictingGuidError` in that case. If Agent 1 adopts the shared extractor, this case changes from "dotted wins" to "refused".
- **Pattern and type.** `identity_map` does not validate the pattern of received values; they simply fail to match `expected`. `extract_ifc_guid` raises on a value that is not a string or does not match the pattern.
- **Properties that are not a `Mapping`** raise `TypeError`. `identity_map` needs only a `.get` method: it accepts any object that has one, and raises `AttributeError` on an object without `.get`. So a dict-like object that has `.get` but is not a `collections.abc.Mapping` is read by `identity_map` but refused by `extract_ifc_guid` (see the M3 checklist).

Parity is shown on 7 tested reading cases and 2 conflict cases, plus code reading of `identity_map`; it is not proven exhaustively. The parity tests (`SpeckleIdentityParityTests`) import `identity_map` directly. `speckle_identity` imports `specklepy` only inside `inspect_version`, so it is importable from `.venv` without the SDK, as `test_milestone` already relies on. The 7 reading cases are the direct key, the dotted key, the dict, two agreeing combinations, an empty direct value with the dict, and non-dict `IFC Attributes` ignored. On each of them both functions read the same GUID. Both functions also refuse a conflict between the direct value and the dotted value, and between the direct value and the dict value.

## M3 checklist (record on the first authorised receive, before writing the live predicate)

1. Is the live SpecklePy `obj.properties` a `collections.abc.Mapping`? If it is only dict-like (it has `.get` but is not a `Mapping`), `extract_ifc_guid` refuses it with `TypeError` while `identity_map` reads it. Decide whether to adapt it (for example with `dict(...)`) at the integration point. Do not loosen the check without evidence.
2. Which key spellings actually occur: `IFC GUID`, `IFC Attributes.GlobalId`, `IFC Attributes`/`GlobalId`, or others.
3. Are there **non-element objects without a properties mapping** (collections, root objects, proxies)? At present these **fail** the audit as `malformed` / `properties_not_mapping`, whatever `is_element` says. If they occur on a correct version, the integration must decide explicitly how to handle them, for example by classifying them before extraction or by an exemption with a recorded reason. Do not skip them silently.
4. Where the IFC class lives on live objects, and how IfcProject, IfcSite, IfcBuilding and IfcBuildingStorey appear.
5. **Live predicate rule:** a GUID-bearing object that the live predicate cannot classify must make the audit **FAIL** or become an explicit review item. It must never be treated quietly as a non-element. (The fixture predicate treats unclassified objects as non-elements; that is acceptable only for fixtures.)
6. Whether several objects can carry one IFC GlobalId (for example display instances). These currently fail as `duplicates`.
7. Whether `received.objects` can be iterated twice.

## What remains unverified

- The live Speckle property shape: `obj.properties` as a dict, the three key spellings, `obj.application_id`, and whether `received.objects` includes spatial objects, collections, or several objects per IFC entity (for example display instances, which would show up as `duplicates`). All of this waits for M3.
- The live `is_element` predicate, which does not exist yet.
- Whether `received.objects` can be iterated twice. Materialise it once before the audit and the mapping.
- Viewer object IDs (M4) are out of scope. `viewer_object_id` stays `None`.
- No claim of live validation is made anywhere. Outputs remain `hypothetical_fixture_only` and `real_project_eligible: false`.
