<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 for task T02,
saved verbatim by the lead developer. The Claude Code harness refuses report-file writes by
subagents ("Subagents should return findings as text"), and the local guard reserves
research/validation/autonomous_verifier/ for the verifier. The lead has not edited the report body.
-->

# T02 M5 offline unexpected-GUID audit: independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `26b414ab3fee8d31c067b6c457bfa94e4a7070e6` (development/pmi-autonomous) · Mode: read-only. No files were modified, and the report file could not be written (harness refusal). · Scope: `hypothetical_fixture_only`, evidence level 1 (synthetic fixtures). No live Speckle data was used.

**Verdict: CONDITIONAL PASS (conditions V1, V2)**

This verdict is about whether the evidence reproduces. It is not an engineering approval: all 88 approvals stay PENDING and AP-TOL is unset.

## Files under review (untracked, new)

| File | SHA-256 (working tree) |
|---|---|
| `research/implementation/speckle_milestone/guid_audit.py` | `d94b655e8b91c0e4077f04f9ca0aeb848b35eef8e30710739d7527f325e4b0a4` |
| `research/implementation/speckle_milestone/test_guid_audit.py` | `47034984969abfb3c17b184efb588b91dc74cc2d90beaeed1261b099f5d9e1c9` |
| `docs/handover/M5_guid_audit_integration_for_agent1.md` | `ed7b8d6db29b3e90174fb938dbe3cbc75b592c752a5d33cb0b20f0c34bd4ed95` |

## Claims checked

| # | Claim | Evidence | Result |
|---|---|---|---|
| C1 | 40 tests pass in `.venv` and in `.venv-planning` | Both runs report `Ran 40 tests ... OK`. Hand count: 12 Extract + 2 Parity + 23 Audit + 3 Predicate = 40. | Reproduced |
| C2 | Same keys as `identity_map` | Both read `"IFC GUID"`, `"IFC Attributes.GlobalId"`, and `"IFC Attributes"["GlobalId"]` only when the latter is a `dict`. Both treat falsy values as absent. | Reproduced |
| C3 | Same precedence when there is no conflict | `identity_map` returns `direct or (dotted or dict)`. `extract_ifc_guid` requires exactly one distinct truthy value. So for any valid string GUID without a conflict, both return the same value. Both compare with `==`. | Reproduced by reading the code (plus 7 parity subtests) |
| C4 | Same GUID pattern | Both use `[0-3][0-9A-Za-z_$]{21}` with `fullmatch`. | Reproduced |
| C5 | The three stricter behaviours are documented | (a) A dotted key that conflicts with the nested value raises; `identity_map` silently keeps the dotted value. (b) A non-string value, or one that fails the pattern, raises. (c) Properties that are not a mapping raise `TypeError`. All three are in the handover. | Reproduced, but (c) is worded incompletely (N3) |
| C6 | Each object is counted exactly once | Every loop iteration ends in exactly one bucket: malformed, conflicting, no_guid or occurrences. Element and non-element counts add up to the total by construction. | Reproduced |
| C7 | FAIL on any of the six conditions | `failed = any((missing, unexpected, duplicates, malformed, conflicting, elements_without_guid))` | Reproduced; test coverage gap in V2 |
| C8 | Duplicates are counted across all objects | The Counter is updated for both elements and non-elements. Covered by `test_duplicate_across_element_and_spatial_is_refused`. | Reproduced |
| C9 | Labels and scope are always present | There is a single return path, and it always sets `fixture_label`, `shape_status`, `live_validation: False`, `scope: hypothetical_fixture_only` and `real_project_eligible: False`. | Reproduced |
| C10 | Handover line 37: "the sanitiser already passes those prefixes through" | `speckle_identity.main()` lines 76-77 pass a message through only when `type(error) is ValueError`. `ConflictingGuidError` and `MalformedGuidError` are subclasses, so the user sees only the class name. A `TypeError` would show as `TypeError`. The result is safe, but the claim is false. | Not reproduced (V1) |
| C11 | Importable on Python 3.12 and 3.14 | The suite passes in both environments. | Reproduced |

## Test adequacy (mutation reasoning; the module was not edited)

For each piece of logic: what would happen if it were removed, and which test would catch it.
- **Missing:** removing it from the verdict or inverting it is caught by `test_missing_guid` (missing is the only FAIL cause there) and `test_empty_objects_report_all_missing`.
- **Unexpected:** caught by `test_extra_element_guid_is_unexpected` (only FAIL cause).
- **Duplicates:** removing them from the verdict is caught by `test_duplicate_guid` (only FAIL cause). Counting duplicates among elements only is caught by `test_duplicate_across_element_and_spatial_is_refused`.
- **Malformed, pattern check:** caught by `test_malformed_values_raise` and `test_malformed_guid`.
- **Malformed, type check:** caught by `test_malformed_values_raise` (`12345` would raise TypeError instead).
- **Malformed in the verdict:** caught by `test_malformed_guid`, `test_malformed_on_spatial_object_still_fails` and `test_object_without_properties_mapping_is_malformed`.
- **Conflict detection:** caught by the three `test_conflicting_*_raises` tests and `test_conflicting_direct_vs_nested`.
- **Conflict checked before pattern:** caught by `test_conflict_is_checked_before_pattern`.
- **Conflicting in the verdict: NOT CAUGHT.** In `test_conflicting_direct_vs_nested` the conflicting object is COLUMN, so `missing == [COLUMN]` already forces FAIL. See V2.
- **Elements without a GUID:** caught by `test_element_without_guid_fails` (only FAIL cause).
- **Spatial objects excluded via the predicate:**
  - a hard-coded class filter is caught by `test_spatial_objects_ignored_only_via_predicate` (`is_element=lambda o: True` must report 4 unexpected);
  - ignoring the predicate is caught by `test_exact_match_passes`;
  - a default for the predicate is caught by `test_is_element_is_keyword_only_and_required`;
  - treating unclassified objects as elements is caught by `test_unclassified_objects_are_not_elements`.
- **Nested-dict variant:** removing it is caught by `test_nested_dict_variant` and the slab in `test_exact_match_passes`. Removing the `isinstance(dict)` guard is caught by `test_non_dict_ifc_attributes_is_ignored_like_identity_map` (AttributeError).
- **Dotted-key variant:** caught by `test_dotted_key_variant` and the beam in `test_exact_match_passes`.
- **Falsy treated as absent:** changing `if value:` to `is not None` is caught by the third assertion of `test_no_guid_returns_none` and by the parity case with `""`.
- **Bucket accounting:** caught by `test_every_object_is_accounted_for`.
- **Labels:** caught by `test_report_carries_fixture_scope_labels`.

Only one acceptance item has no test that would catch its removal: the conflicting term in the verdict (V2).

## Edge cases (by reasoning)

- **Case sensitivity:** GUIDs are compared exactly, which is correct for IFC base64. A case change would show as missing + unexpected and fail closed. No test covers this.
- **`$` and `_`:** `$` is exercised (COLUMN contains it). No fixture contains `_`, so removing `_` from the pattern would go unnoticed (N1). Rejections of `-`, a leading space, a trailing `\n`, 23 characters and a first character of `4` are all tested.
- **`properties` is None or absent:** the object is recorded as malformed (`properties_not_mapping`) and the verdict is FAIL, whether or not it is an element. This is tested. At M3 it could make every live audit fail if Speckle collections lack properties (N4).
- **Generator `objects`:** consumed in a single `enumerate` pass, so it is safe. Not tested. `expected` is likewise read once with `list()`.
- **`expected` with duplicates:** refused with `GuidAuditError` (tested).
  - An unhashable entry raises a plain `TypeError` from `set()`, before the type check runs (N2).
  - A non-string entry is refused, but untested (N2).
  - A bare string splits into characters and is refused, which is fail-safe.
- **Non-element with a malformed GUID:** FAIL (`test_malformed_on_spatial_object_still_fails`).
- **Element without properties:** recorded as malformed (`properties_not_mapping`) and FAIL. This is tested.
- **Expected GUID present only on a non-element:** reported as missing and the verdict is FAIL, which fails closed.
- **Unclassified objects that carry a GUID:** the fixture predicate ignores them; they are listed but do not cause FAIL. That is acceptable for a fixture-only predicate, but the live design must handle it (N5).

## Findings

**V1 — blocking for PASS (documentation). Owner: lead / pmi-bim-speckle-specialist.**
- Problem: handover line 37's claim about the sanitiser is false. Because of `type(error) is ValueError`, the messages of `GuidAuditError` subclasses and of `TypeError` reach the user only as class names.
- Action: correct the handover. Tell Agent 1 to either re-raise as a plain `ValueError` with an allowed prefix, or adjust the sanitiser, which is Agent 1's file.

**V2 — blocking for PASS (test adequacy). Owner: specialist.**
- Problem: no test fails if `conflicting` is dropped from the verdict.
- Action: add a test where a conflict is the only FAIL cause. Use either the full frame plus a conflicting spatial object, or the full frame plus an extra `IfcWall` whose two values are both not expected. Assert `verdict == "FAIL"` and `missing == unexpected == []`.

**N1 — non-blocking. Owner: specialist.** No fixture GUID contains `_`. Add one.

**N2 — non-blocking. Owner: specialist.** A non-string expected entry is untested, and an unhashable entry raises `TypeError` instead of `GuidAuditError`. Optionally add a test, or run the type check before calling `set()`.

**N3 — non-blocking (documentation). Owner: specialist.**
- Problem: handover line 75 says `identity_map` "would raise AttributeError or skip". In fact `identity_map` only needs a `.get` method, so a non-Mapping object with `.get` works there but is refused by `extract_ifc_guid`.
- Unknown: whether live SpecklePy `properties` is a Mapping. That stays unknown until M3.
- Action: reword the line, and add this to the M3 checklist.

**N4 — non-blocking (M3 dependency). Owner: Agent 1, post-M3.** Non-element objects without a properties mapping fail the audit, and live collections may be such objects (unknown). Put this on the M3 shape-capture checklist.

**N5 — non-blocking (M3 dependency). Owner: Agent 1, post-M3.** The fixture predicate ignores unclassified objects that carry a GUID. The live predicate should treat a GUID it cannot classify as FAIL or as an explicit review item.

**N6 — non-blocking (wording). Owner: specialist.** "Parity for every case where identity_map is defined" is shown by only 7 tested cases. General parity rests on code reading, so reword the claim.

**Overclaims:** none. Every "live" or "validation" mention in the code, docstrings, report fields and handover is a negation (for example, `live_validation: False`, "not observed on a live Speckle version").

**Scope:**
- `git status` shows `speckle_identity.py` and every tracked file in `speckle_milestone/` unmodified, and `git diff --stat HEAD` on that directory is empty.
- The only tracked modification in the repo is `docs/task_queue.md`, which is outside this review.
- The module imports only `collections`, `collections.abc` and `re`: no network, no file I/O, no Claude tooling.
- The tests import `json`, `random`, `types` and `unittest`, plus `speckle_identity.identity_map`. specklepy is imported lazily inside `inspect_version`, which the tests never call.

## Commands run

| Command | Result |
|---|---|
| `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_guid_audit` | 40 tests OK |
| `./.venv-planning/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_guid_audit` | 40 tests OK |
| `git status --porcelain=v1 --untracked-files=all research/implementation/speckle_milestone` | 5 untracked, 0 modified |
| `git status --porcelain=v1` | 1 tracked modification (`docs/task_queue.md`) |
| `git diff --stat HEAD -- research/implementation/speckle_milestone` | empty |
| `git rev-parse HEAD` | `26b414ab…` |
| `sha256sum` on the 3 reviewed files | digests in the table above |

## Not checked / limits

- **Regression baseline and provenance check:** not run, as you instructed; the lead runs them.
- **`speckle_identity.py` digest:** the PMI guard denied `sha256sum` on that file, so its unchanged state rests on `git status` and `git diff` only.
- **`identity_map` was executed:** I only read it, as instructed, but the parity tests in the suite you asked me to run import and call it. It ran offline and used no SDK.
- **Mutations:** the test-adequacy analysis is by reasoning only. Writing mutated code copies is outside my permissions.
- **No live Speckle check:** the live property shape is unknown until M3.
