<!--
Provenance: text returned by the pmi-independent-verifier subagent on 2026-11-29 for task T03,
saved verbatim by the lead developer. The Claude Code harness refuses report-file writes by
subagents ("Subagents should return findings as text"), and the local guard reserves
research/validation/autonomous_verifier/ for the verifier. The lead has not edited the report body.
-->

# T03 M4-A link-table contract and validator: independent verification

Reviewer: pmi-independent-verifier · 2026-11-29 · HEAD `26b414ab3fee8d31c067b6c457bfa94e4a7070e6` (`development/pmi-autonomous`); the files under review are untracked · Mode: read-only (the report could not be written) · Scope: `hypothetical_fixture_only`, evidence level 1 (synthetic fixtures plus the fresh 3-element synthetic milestone bundle)

**Verdict: CONDITIONAL PASS (condition V1)**

- **V1:** Add a test that fails if the row-level `viewer_object_id` check for `viewer_selection_verified` (`link_table.py` lines 248-249) is removed. For example, use a selection row where the row and the record `viewer_object_id` are both `"  "`, or both null. Confirm it by mutation. See F01.

This verdict only says whether the evidence reproduces. It is not engineering acceptance. All 88 approvals stay PENDING and AP-TOL is unset. M3 live receive and M4 live selection have not been run.

## Claims checked

| # | Claim | Evidence | Result |
|---|---|---|---|
| C1 | 75 tests pass in `.venv`, 0 skips, real-bundle test included | My run: "Ran 75 tests … OK"; `RealBundleTest … ok`, not skipped | Reproduced |
| C2 | 75 tests pass in `.venv-planning`, 0 skips | My run: "Ran 75 … OK" | Reproduced |
| C3 | The offline table is built from `viewer.json` `activity_ids_by_element_global_id` | Hand reconstruction below, compared with `build_link_table` (lines 148-172) | Matches |
| C4 | Provenance digests are correct | See the digest list below. The builder hashes raw bytes (`_read_json` → `_sha256(data)`), the same input `sha256sum` reads | Matches |
| C5 | The rejection rules work | Mutation reading, next section | Met, except the F01 test gap |
| C6 | Schema `pmi-m4-link-table/1`, the status ladder, and the PROPOSED marker | Constants at lines 21-29. The exact `evidence_schema_status` is enforced at line 301 and tested | Confirmed |
| C7 | The builder never invents Speckle or viewer IDs | Lines 152-159 hard-code None / None / `local_only` / []. No other code path sets these fields | Confirmed |
| C8 | The CLI refuses to overwrite | `exists()` pre-check plus `open(..., "xb")`, with `FileExistsError` handled. It does not create a missing parent directory and writes only the named file. Covered by 3 CLI tests | Confirmed |
| C9 | Standard library only, no network, no Claude-tooling dependency | Only stdlib imports. A grep for claude, anthropic, urllib, http, socket, requests and specklepy found 0 matches. `subprocess` only re-runs this module's CLI with `-B` | Confirmed |
| C10 | Tests write only to temp directories | `git status --porcelain` identical before and after. Bundle mtimes (14:07:21-14:07:24) are older than the runs. `outputs/` is git-ignored (`.gitignore:10`) | Confirmed |

Provenance digests (C4):

- `viewer.json`: `0e02fdad496bc367e796bf0c4eadd3234b15af5d5651cf36558482eb9f00dfdd`. This equals `viewer_sha256` in `provenance.json`.
- `ifc_identities.json`: `7ab3c3a5dcacdd7a6564e065ffde2542c775816e55304570c4f3cc8809015c25`.
- `source.ifc`: `d06a3a78649e0e401be7faeaf148321a317dcfb8aa11ba13211a38fc2680b467`. This equals the identities `source_ifc_sha256`, the viewer `status.SourceIfcSha256`, and the registered working-tree digest of `speckle_frame.ifc`.

### Hand reconstruction of `outputs/t03-bundle`

What I read in the bundle:

- **Identities:** 3 valid 22-character GUIDs.
- **Viewer status:** contract `pmi-ifc4d-viewer/1`, `InputState` is `hypothetical_fixture`, `RealProjectEligible` is false.
- **Activities:** `activities_by_id` has 21 keys.
- **Mapping:** its keys are exactly the 3 identity GUIDs. Each lists 7 unique activities. The three sets do not overlap and together cover all 21, each one present in `activities_by_id` (checked by hand).
- **Sort order:** by code point, `0ZZ…` < `0b5…` < `1VY…`, because 'Z' (0x5A) < 'b' (0x62) and '0' < '1'.

Expected rows. Every row has `link_status` `local_only`, null `speckle_application_id` and `viewer_object_id`, and evidence []. Activity IDs are shown sorted, by their first 8 hex characters.

| global_id | activity_ids |
|---|---|
| `0ZZMJVbznS0AyFF$UNPOM7` | 16ee2993, 44c6c0a7, a280ffa4, bcfb8e84, bfa8855c, ce3d33d3, daa3d8f3 |
| `0b56u5pCnRbe33Aez3hi2f` | 0197897f, 4426a450, 6df6e08c, 7e0f62ce, 8526e539, c74d94ba, f80c6f92 |
| `1VYC9IiFjLyO3arc872xsK` | 03ea0fd7, 374f6baf, 5c87c6d4, adf8a541, c3a3ed3e, e76957d0, fa6ed5b5 |

The builder logic produces exactly this table, with the provenance digests above and viewer contract `pmi-ifc4d-viewer/1`.

Limit: the guard allows only reviewed commands, so I could not run the builder myself and diff its JSON output.

### Would each test fail if its rule were removed?

`assertRejected` passes when any error contains the test's text fragment. So a test only catches removal of its rule if no other error also contains that fragment.

**Caught (the test would fail without the rule):**

- Unknown GUID (line 344): its fragment differs from the "missing" and "sorted" errors.
- Missing GUID (369).
- Duplicate `global_id` (340): without it, `[A,A,B,C]` passes the non-strict sort check, so the test does catch removal.
- Duplicate non-null `speckle_application_id` and duplicate `viewer_object_id` (361-368).
- Activity mismatch (355).
- `local_only` with an ID or with evidence (237-240): 3 tests.
- `speckle_identity_verified` needs a non-empty application ID (243). The obvious test is masked by the record-mismatch error, but `test_blank_application_id` catches it.
- `speckle_identity_verified` needs identity evidence, must not have a viewer ID, and must not have a selection record.
- `viewer_selection_verified` needs both records, the same Speckle project/model/version, and both directions.
- Wrong scope.
- `real_project_eligible` set to true or to 0.
- Viewer, identities and source provenance digest mismatches, including a table built from a modified bundle.

**Survives removal (F01):** the line 248 rule that `viewer_selection_verified` needs a non-empty `viewer_object_id`. `test_selection_verified_without_viewer_id` sets the row ID to None but leaves the record at `fx-view-A`. Line 222 then also emits "viewer_object_id does not match the row", which satisfies the fragment. With lines 248-249 removed, a selection row with null in both row and record would be accepted and the suite would still pass. The current code rejects it.

## Overclaim review

- The contract (§0, §4, §5) and the module docstring say:
  - the evidence schema is PROPOSED;
  - it has not been checked against live Speckle or the hosted viewer;
  - "nothing in this document is evidence that Speckle or viewer linking works".
- §5 repeats the plan's "not claimable offline" list, and approvals stay PENDING.
- §3 says offline output is always `local_only`, which matches the code.
- Test fixtures are labelled synthetic or structural.
- No overclaim found. F04 covers one wording point.

## Findings

| ID | Severity | Owner | Finding | Action |
|---|---|---|---|---|
| F01 | Blocking for V1 (test-only) | pmi-data-backend-engineer | No test isolates lines 248-249 | Add a test with matching blank or null row and record IDs, and confirm it by mutation |
| F02 | Non-blocking | pmi-data-backend-engineer | `validate_link_table` can raise `TypeError` instead of returning errors (details below). Found by reading Python dict and set semantics; not executed | Add `isinstance` str guards and tests |
| F03 | Non-blocking | pmi-data-backend-engineer | Four rules have no dedicated test (listed below) | Add one test each |
| F04 | Non-blocking | lead / doc author | Contract §3 says "The validator rejects any row that claims more". That holds only for the structure of the evidence records; a fabricated record passes. §4's Limitation discloses this. §3's "Live values fill the same schema later" also sits slightly against §7, which needs `/2` for an evidence-schema change | Qualify §3: "…claims more than its evidence records structurally support (see §4)" |
| F05 | Informational | — | Reverse consistency (`activities_by_id[a].element_global_ids` containing the row GUID) is not checked. It is outside T03 acceptance | Note for T04 |

F02 cases. Each one fails closed (no table is accepted), but it breaks the documented `-> list[str]` interface:

- A list or object `speckle_application_id` or `viewer_object_id` raises at line 365 (`value in owners`).
- A list or object evidence `kind` raises at line 254.
- A list-valued `speckle_*_id` in a row with two records raises when building the set at line 269.

F03 untested rules:

- bundle `InputState` (line 125);
- a viewer mapping value that is not a list, or has duplicates (lines 140-142);
- a mismatched `source_ifc_sha256` in `provenance.json` (lines 96-98);
- a mismatched `provenance.viewer_contract_version` in the table.

Both of your decisions are respected: there is no rule that `speckle_application_id` must differ from `global_id`, and hashing of evidence files is deferred. Neither is a finding.

## Scope and safety

- **Tracked changes:** `git diff --stat 26b414a` shows only `docs/task_queue.md` (lead-owned, 3+/3-).
- **Files under review:** the three are new and untracked, and `docs/contracts/` holds only the contract.
- **Untouched:**
  - no Agent 1 file (`speckle_identity.py`, `application.py`, `fallback.py`, `test_milestone.py`);
  - no frozen R0 file;
  - no teammate handover;
  - no validation evidence.
- **Not reviewed:** other untracked task files such as `guid_audit.py` and `demo_rehearsal.py`.

## Commands run

1. `git status`; later `git status --porcelain` (same content).
2. `git rev-parse HEAD`
3. `./.venv/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_link_table` → Ran 75, OK, 0 skipped.
4. `./.venv-planning/Scripts/python.exe -B -m unittest -v research.implementation.speckle_milestone.test_link_table` → Ran 75, OK, 0 skipped.
5. `sha256sum` on the bundle's `viewer.json`, `ifc_identities.json`, `source.ifc` and `provenance.json`.
6. `ls -la` and `ls -la --time-style=full-iso` on `outputs/t03-bundle`; `ls -la docs/contracts research/validation/autonomous_verifier`.
7. `git diff --stat 26b414a`; `git check-ignore -v outputs/t03-bundle/viewer.json`.

My first attempts at 3 and 4, with `-v` placed after the module name, were denied by the guard and did not run.

## Not checked / limits

- Per your instruction, I did not run the baseline or the provenance script.
- I ran no builder, CLI or ad-hoc mutation myself, because the guard forbids it. F01 and F02 come from reading the code.
- The evidence schema cannot be checked against reality until M3 and M4 live results exist. This review says nothing about live Speckle IDs, viewer selection or whether evidence is genuine.
- The bundle is a synthetic 3-element frame (level 1). Behaviour on Ahmed's model is unknown (M-A pending).
