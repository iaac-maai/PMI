<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 (condition-closure
re-check of T02 and T03), saved verbatim by the lead developer. Subagent report-file writes are
refused by the Claude Code harness; storage under docs/verification/ was approved by the project
lead on 2026-11-29. The lead has not edited the report body.
-->

# T02 / T03 condition-closure re-check: independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `26b414ab3fee8d31c067b6c457bfa94e4a7070e6` (development/pmi-autonomous); the reviewed files are untracked · Mode: read-only, nothing modified; the report is returned as text for the lead to save verbatim · Scope: `hypothetical_fixture_only`, evidence level 1 (synthetic fixtures). No live Speckle access.

**Verdicts**
- **T02 (guid_audit): PASS.** V1 and V2 are closed. N1–N6 are addressed.
- **T03 (link_table): PASS.** V1/F01 is closed. F02–F05 are addressed. One new informational note (T03-N7).

These verdicts say the evidence reproduces. They are not engineering acceptance: all 88 approvals stay PENDING, AP-TOL is unset, and M3/M4 have not been run live.

## Reviewed file digests (working tree)

| File | SHA-256 |
|---|---|
| `research/implementation/speckle_milestone/guid_audit.py` | `598bc09f659d0ef6bc38c7c28121e29e1011578f5e092d531cdb4312d21f5162` |
| `research/implementation/speckle_milestone/test_guid_audit.py` | `7b028ad9523e88b99f4615bc3b47278e9583c2d40989789763994637a4dbbcd6` |
| `docs/handover/M5_guid_audit_integration_for_agent1.md` | `06f85ac53e1f2fea49994418970eda7fa549589fd6f7b93158da1e8ff1a2492f` |
| `research/implementation/speckle_milestone/link_table.py` | `22d9729a71a3e0b6d7a06407906da9e6e6e6252ec22be02ba9bf84acd8422731` |
| `research/implementation/speckle_milestone/test_link_table.py` | `c317e668d7748d3632588a744016bec71294085e935ea441bd50a04b7ffe5d17` |
| `docs/contracts/m4_link_table_contract.md` | `21757a1ff94228e2f7f305be0ad2fc58eb6c2c660193412e79f4f4ca9f82323a` |

All six differ from the digests in the earlier T02 report, as expected after the fixes.

## Claims checked

| # | Claim | Evidence | Result |
|---|---|---|---|
| 1 | T02: 45/45 pass in both environments | `.venv`: Ran 45, OK. `.venv-planning`: Ran 45, OK | Reproduced |
| 2 | T03: 91/91 pass, 0 skipped, in both environments | `.venv`: Ran 91, OK. `.venv-planning`: Ran 91, OK. No "skipped" in either run; `RealBundleTest ... ok` | Reproduced |
| 3 | T02 V2: conflict is the only FAIL cause in the new test | Reasoning below | Closed |
| 4 | T02 V1: handover sanitiser text is now correct | Compared with `speckle_identity.py` lines 76-77 below | Closed |
| 5 | T03 F01: the two new tests isolate lines 248-249 | Reasoning below | Closed |
| 6 | Only `docs/task_queue.md` changed among tracked files; Agent 1's files untouched | `git diff --stat HEAD` shows only `docs/task_queue.md` (3+/3-). Porcelain for `speckle_milestone/` lists only untracked new files, with no `M` entries | Confirmed |

### T02 V2: `test_conflict_alone_fails_the_verdict` (test lines 279-291)

The input is the full matching frame (3 elements and 4 spatial objects) plus one `IfcWall` whose `IFC GUID` is EXTRA and whose `IFC Attributes.GlobalId` is OTHER. Both values are valid-pattern GUIDs, they differ from each other, and neither is expected. Tracing `audit_guid_set`:

- `extract_ifc_guid` raises `ConflictingGuidError` (the conflict is checked before the pattern).
- The `except` branch appends to `conflicting` and then hits `continue`. So the wall adds nothing to `occurrences`, `element_guids`, `no_guid` or `elements_without_guid`.
- As a result `missing`, `unexpected`, `duplicates`, `malformed` and `elements_without_guid` are all empty. The test asserts each of them explicitly.

Removing `conflicting` from `failed` (line 165) would therefore turn the verdict into PASS, and the test would fail. Nothing else can produce the asserted FAIL. This reproduces the implementer's mutation result, by reasoning only (I cannot run mutated copies).

### T02 V1: handover sanitiser text (handover line 37 and Options 1/2)

- **What the code does.** `speckle_identity.main()` lines 76-77 pass a message through only when `type(error) is ValueError` and the message starts with one of `PMI_`, `Invalid `, `Expected `, `Missing `, `Ambiguous ` or `Conflicting `. In every other case it prints `type(error).__name__`.
- **What the handover says.** `GuidAuditError` subclasses fail the exact-type test and print only their class name, and so does `TypeError`. This matches the code.
- **Option 1 works.** `str(ConflictingGuidError)` is "Conflicting IFC GlobalId properties.", `str(MalformedGuidError)` is "Invalid IFC GlobalId (...)", and the base-class messages are "Invalid expected GlobalId set: ...". All three start with an allowed prefix. The `TypeError` message ("Speckle object properties must be a mapping.") does not, so the handover correctly says to use `ValueError("Invalid ...")` for it.
- **Option 2's caution is appropriate.** It warns that SDK `ValueError` subclasses might carry credentials.

The claim is now accurate.

### T03 F01: the two new selection tests (test lines 478-493)

In `promote_selection`, row G_A gets `speckle_application_id` "fx-app-A" and status `viewer_selection_verified`. Its evidence is a valid identity record plus a selection record. The tests then set the row's `viewer_object_id` and the record's `viewer_object_id` to the same value: null in one test, `"   "` in the other. Walking through the checks:

- **Line 243:** the application ID is a valid opaque ID, so no error.
- **Line 245:** applies only to identity-verified rows.
- **Line 248:** `_opaque_id_ok` fails for None and for whitespace, so this produces the one error.
- **Evidence loop:** both kinds are allowed, with one record each.
- **`_check_record`, identity record:** fields, timestamp, pins, source, artifact digest and application ID all match.
- **`_check_record`, selection record:** the record's viewer ID equals the row's (None == None, or "   " == "   "), so line 222 is silent, and the directions are exact. Nothing in `_check_record` checks the format of the record's `viewer_object_id`.
- **Pins:** they are equal.
- **Duplicate tracking:** None is skipped. `"   "` occurs once and "fx-app-A" is unique, so no duplicate errors.
- **Other rows:** G_B and G_C are valid `local_only` rows. Provenance and order are unchanged.

So the only error is line 249's. Its fragment "requires a non-empty viewer_object_id" is unique (line 244 says "...speckle_application_id"). Both tests also assert `len(errors) == 1`. With lines 248-249 removed, `errors == []` and `assertRejected` fails. Closed.

## Non-blocking items (spot-check)

**T02**
- **N1 (closed).** `UNDERSCORE = "2Ab_cdEF_hIJ$lMNopQR_9"` has 22 characters and contains `_` and `$`. `test_underscore_and_dollar_are_valid_alphabet` would catch `_` being removed from the pattern.
- **N2 (closed).** `_expected_set` now type-checks and pattern-checks entries before `set()` (lines 101-108). `test_unhashable_expected_entry_is_refused` and `test_non_string_expected_entry_is_refused` cover it; both raise `MalformedGuidError`, a `GuidAuditError`.
- **N3 (closed).** Handover line 80 now says correctly that `identity_map` needs only `.get`, and that a dict-like object that is not a `Mapping` is refused by `extract_ifc_guid`. This is item 1 of the M3 checklist.
- **N4 (closed as a documented M3 dependency).** It is item 3 of the M3 checklist ("do not skip them silently").
- **N5 (closed as a documented M3 dependency).** Item 5 of the M3 checklist requires an unclassifiable GUID-bearing object to FAIL or become an explicit review item.
- **N6 (closed).** Handover line 82 now reads "7 tested reading cases and 2 conflict cases ... not proven exhaustively". The 7 cases it lists match `test_parity_with_identity_map` exactly.

**T03**
- **F02 (closed).**
  - `value in owners` is now guarded by `isinstance(value, str)` (line 364).
  - The evidence `kind` check requires `str` before the dict lookup (line 254).
  - The pin comparison uses list equality instead of `set()` (lines 268-273).
  - I found no remaining hash or ordering operation on unchecked JSON values. `activity_ids`, `global_id`, `link_status` and the mapping lists are all type-checked first, and tuple `in` uses equality.
  - `test_every_field_with_list_or_dict_returns_errors` sweeps every table, provenance, row, identity-record and selection-record field with a list and a dict, and passes.
- **F03 (closed).** Each formerly untested rule now has a dedicated test, and each fragment can only come from its own rule:
  - `InputState`: `test_viewer_input_state_not_hypothetical`.
  - Mapping value not a list: `test_viewer_mapping_value_not_a_list`. Its dict case has string keys that are valid activity IDs, so only the list rule rejects it.
  - Mapping value with duplicates: `test_viewer_mapping_value_with_duplicates`.
  - `provenance.json` source digest: `test_bundle_provenance_source_digest_mismatch`.
  - Table `viewer_contract_version`: `test_viewer_contract_version_mismatch`, which also asserts `len == 1`.
- **F04 (closed).** §3 now says "claims more than its evidence records structurally support (see §4). That is a structural check, not proof that the evidence is genuine". §3 also routes any change to the evidence schema through `/2` (§7), which removes the earlier tension.
- **F05 (closed as recorded).** It is listed in §8 Open items as out of scope for T03.

## New finding

**T03-N7: non-blocking (wording). Owner: doc author.**
- Problem: contract §4 says the validator "always returns error strings ... never raise". Within the JSON value domain this matches the code and the sweep test. But it does not hold for inputs outside that domain:
  - a `source` that is neither a path nor a `Bundle` (for example None makes `Path(None)` raise `TypeError`);
  - a pathologically deep JSON file, where `json.loads` raises `RecursionError` and `_read_json` does not catch it.
- Found by reading the code; not executed.
- Action (optional): qualify the sentence as "for any JSON-decoded table and a valid bundle path or Bundle".

## Overclaims

None found. In the four modules, every match for "validated", "approved" or "live" is either a negation or a rejection fixture. The same holds in the handover and the contract. Examples: `live_validation: False`; "not observed on a live Speckle version"; `link_status = "validated"` and `evidence_schema_status = "validated"` used as rejected test inputs; §5 "not claimable offline". The test docstrings label the evidence records as structural fixtures for a PROPOSED schema.

## Commands run

1. `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_guid_audit` → Ran 45, OK
2. `./.venv-planning/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_guid_audit` → Ran 45, OK
3. `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_link_table` → Ran 91, OK, 0 skipped
4. `./.venv-planning/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_link_table` → Ran 91, OK, 0 skipped
5. `git status --porcelain` (before the review) and `git status --porcelain=v1 --untracked-files=all research/implementation/speckle_milestone docs` → 1 tracked modification (`docs/task_queue.md`); the reviewed files are untracked
6. `git diff --stat HEAD` → `docs/task_queue.md | 6 +++---` only
7. `git rev-parse HEAD` → `26b414ab…`
8. `sha256sum` on the 6 reviewed files → digests in the table above

## Not checked / limits

- As instructed, I did not run the regression baseline or the provenance check.
- I ran no mutations. V2 and F01 closure rests on code tracing, which agrees with the implementers' reported mutation results.
- `speckle_identity.py`: read only. Its unchanged state rests on `git status` and `git diff` (no `M` entry), not on a digest.
- Nothing here bears on the live SpecklePy property shape, the live `is_element` predicate, real Speckle or viewer IDs, or whether evidence records are genuine. Those all wait for M3/M4 and need lead authorisation.
- Other untracked task files (`demo_rehearsal.py`, the demo runbook) were not reviewed.
