# Frozen reference: Speckle-milestone 3-element synthetic frame

This folder freezes the 27 output files of one run of the Speckle-milestone application on the
3-element synthetic frame. `tests/test_reference_three_element_frame.py` makes a fresh run and checks it
against this reference, so an unexplained change in any output is detected.

**Scope.** This is the Speckle-milestone 3-element reference only. It is separate from the R0
controlled-frame reference (`research/implementation/stage5_2/controlled_frame.ifc` `8932ed0e…`,
`r0_5_schedule.json` `c892fe27…`, `r0_15_schedule.json` `04ad9df1…`). That reference is not covered here
and is still protected by the registered-hash provenance check.

| File | Purpose |
|---|---|
| `reference_hashes.json` | The frozen reference: one entry per file (path, mode, sha256, rules applied, plus a CP-SAT-masked hash for three files), the frozen key values and the metadata |
| `reference_normalization.py` | Verifier, normalizer, comparator, CP-SAT drift validator and freeze tool (standard library only) |
| `README.md` | This document |

## Source, configuration and environment

| Item | Value |
|---|---|
| Source model | `research/implementation/speckle_milestone/speckle_frame.ifc`, sha256 `d06a3a78649e0e401be7faeaf148321a317dcfb8aa11ba13211a38fc2680b467` (Windows CRLF working-tree digest; the committed blob differs, open finding G2, owner Agent 1) |
| Configuration | `research/implementation/speckle_milestone/manifest.json`, sha256 `56548a7559656c8885dbbee4bbeea18ea73a768504cbd4443fb487a3b0468379` |
| Pipeline command | `.venv-planning/Scripts/python.exe -B -m research.implementation.speckle_milestone.application --output <fresh folder>` |
| Orchestrator | `.venv-planning`: Python 3.12.14, ortools 9.15.6755 |
| IFC side | `.venv`: Python 3.14.7, ifcopenshell 0.9.0.post1 (the orchestrator starts it as a subprocess) |
| Planning side | `.venv-planning` (the orchestrator starts it as a subprocess) |
| Platform | Windows 11, `core.autocrlf=true` checkout |
| Frozen | 2026-11-29 at commit `540482f`, from three fresh runs: `outputs/p02_reference_run1`, `outputs/p02_reference_run2` and `outputs/t03-bundle` |

Frozen key values (also checked one by one):

| Key | Value |
|---|---|
| CP-SAT status | OPTIMAL |
| Makespan | 20,295 min |
| Lower bound | 20,295 min |
| Gap | 0 |
| CPM makespan | 20,295 min |
| Activities | 21 |
| Dependencies | 26 |
| Elements | 3 |
| CPM-critical activities | 1 |
| Placed concrete | 0.544, 0.8 and 2.4 m³ |
| Direct reference cost | EUR 1,312.32992 |
| Approvals | 88, all PENDING |
| `real_project_eligible` | false |
| Hand-over scope | `hypothetical_fixture_only` |
| IFC round trip | PASS, 73 original instances verified |

## Commands

Run the test from the repository root. It takes a few seconds and writes only to a temporary directory:

```powershell
& .\.venv\Scripts\python.exe -B -m unittest tests.test_reference_three_element_frame -v
```

To compare an existing output folder by hand (read-only):

```powershell
& .\.venv\Scripts\python.exe -B tests\reference_outputs\three_element_frame\reference_normalization.py compare <folder>
```

**Expected result:** 17 tests, `OK`. The fresh run is classified `MATCH`, and every negative control fails with the message it asserts. `git status` is unchanged.

### Re-freezing (only with the project lead's approval)

Re-freeze only when the lead has accepted an intended output change. Never re-freeze to make a failing test pass.

1. Make at least two fresh runs into new folders under `outputs/`, using the pipeline command above.
2. Write a metadata JSON in `outputs/`. Copy the metadata keys of the current `reference_hashes.json` (everything except `files`, `frozen_key_values` and `normalization_rules`) and update the date, commit and runs.
3. Build a candidate. The freeze tool refuses to overwrite a file, stops if any run fails verification, and stops if the runs disagree after normalization. Normalization is never widened to make runs agree.

   ```powershell
   & .\.venv\Scripts\python.exe -B tests\reference_outputs\three_element_frame\reference_normalization.py freeze <run1> <run2> [<run3>] --metadata outputs\<meta>.json --output outputs\<candidate>.json
   ```

4. The lead reviews the diff against the current `reference_hashes.json`. If accepted, the lead replaces the file and records the change in `docs/development_handover.md`.

## Normalization policy

Each file has one of two modes.

- **`byte_exact` (13 files).** The SHA-256 of the raw bytes must match: `activities.csv`, `catalogue_options.csv`, `dependencies.csv`, `diagnostics.csv`, `geometry.csv`, `graph_issues.csv`, `packages.csv`, `readiness.csv`, `report.html`, `engineering_handover.json`, `ifc_identities.json`, `manifest.json` and `source.ifc`.
- **`normalized` (14 files).** The SHA-256 of the normalized bytes must match.

Normalization replaces values in the raw bytes. It does not re-serialize anything, so formatting, line endings, BOMs and number spelling are still compared exactly. Which rules apply to which file is fixed in `FILE_RULES`; it is never inferred from content. Every replacement is preceded by verification. If verification fails, the value is left in place, so the file hash fails too.

### R1: evidence identity

**Files:**
- `construction/import.json` and `construction/construction.json`;
- `construction/evidence.csv`, `classifications.csv`, `elements.csv`, `materials.csv`, `quantities.csv`, `quantity_requirements.csv` and `spatial.csv`.

**Why it is needed.** Evidence ids are `uuid5` values built from a locator that contains the random temporary bundle folder, for example `file:///…/outputs/tmpXXXX/bundle/source.ifc#step-15`. This was observed in two fresh runs and the older `t03-bundle`.

**Verification, before any change:**
1. `model_version.source_uri` is a `file:///…/bundle/source.ifc` URI.
2. Every evidence id is recomputed from its own record, and must equal it. The scheme is a re-statement of `pmi_core.schemas.bim.stable_id` and `pmi_core.validation.bim.Evidence`:
   - source root: `stable_id(model_version_id, "source", uri)`, with no inputs and `sha256 = source.ifc`;
   - entities: `stable_id(root, step)`, citing only the root;
   - derivations: `stable_id(identifier, "derivation", *input_ids)`.
3. Ids are unique.
4. Every reference resolves to exactly one record. References are `*evidence_ids` anywhere in `import.json`; `evidence_ids`, `element_evidence_ids` and `material_evidence_ids` in `construction.json`; the matching CSV columns; and `input_ids`.
5. No record is orphaned (unreferenced).
6. `evidence.csv` reproduces the `import.json` evidence list row by row.
7. Each mirrored CSV carries the same references as its JSON collection.
8. The raw byte count of every id and of the URI equals the number of accounted positions.
9. No other file contains an evidence id or the bundle URI.

**Re-labelling rule.** Each id becomes `<evidence:Ennn>`, where `nnn` is the 1-based position of its record in the `import.json` `evidence` list. The URI becomes `<bundle>/source.ifc`, which also covers the `#step-N` suffixes. The list order is produced deterministically by the pipeline, and it was identical across all three runs. The relabelled relationship structure (which record cites which, and which element, material, quantity or classification cites which record) is therefore part of the frozen hashes. A missing record, a dangling or rewired reference, or a reordered list fails.

**Not touched.** `schedule.json` `engineering_quantity.evidence_ids`, which hold quantity ids (stable). They were not normalized, unlike the earlier draft.

### R2: solver runtime

**Field:** `schedule.json` `proof.runtime_seconds`, `primary_runtime_seconds`, `secondary_runtime_seconds` and `diagnostic_runtime_seconds`. The value is replaced by `"<removed:R2>"`; the key stays.

**Why:** wall-clock timing. `diagnostic_runtime_seconds` was 0.0 in all runs, but it is the same kind of field.

**Verification:** every `*runtime_seconds` key in the file sits directly under `proof`, and every value is a finite, non-negative number.

### R3: derived digests

Each value is recomputed from the referent's bytes. Only a value that matches is replaced by `<verified:referent>`. Any other 64-hex string in an R3 file that is not a registered site fails (`R3_UNREGISTERED_DIGEST`).

Each digest site and its referent (all established by recomputation on the three runs):

| Site | Referent | Treatment |
|---|---|---|
| `provenance.json` `canonical_bim_sha256` | `construction/import.json` | verified, then normalized |
| `provenance.json` `construction_sha256` | `construction/construction.json` | verified, then normalized |
| `provenance.json` `schedule_sha256` | `schedule.json` | verified, then normalized |
| `provenance.json` `ifc4d_sha256` | `scheduled.ifc` | verified, then normalized |
| `provenance.json` `viewer_sha256` | `viewer.json` | verified, then normalized |
| `provenance.json` `round_trip_sha256` | `round_trip.json` | verified, then normalized |
| `schedule.json` `evidence.canonical_bim_sha256` | `construction/import.json` | verified, then normalized |
| `schedule.json` `evidence.construction_sha256` | `construction/construction.json` | verified, then normalized |
| `round_trip.json` `output_ifc_sha256` | `scheduled.ifc` | verified, then normalized |
| `round_trip.json` `provenance.ScheduleSha256` | `schedule.json` | verified, then normalized |
| `viewer.json` `model.sha256` | `scheduled.ifc` (and `model.uri` is `scheduled.ifc`) | verified, then normalized |
| `viewer.json` `status.ScheduleSha256` | `schedule.json` | verified, then normalized |
| `scheduled.ifc` `IFCPROPERTYSINGLEVALUE('ScheduleSha256',…)` | `schedule.json` | verified, then normalized |
| `provenance.json` and `schedule.json` `source_ifc_sha256`, and the `SourceIfcSha256` fields in `round_trip.json`, `viewer.json` and `scheduled.ifc` | `source.ifc` | verified, kept |
| `provenance.json` and `schedule.json` `manifest_sha256` | `manifest.json` | verified, kept |
| `provenance.json` and `schedule.json` `handover_sha256` | `engineering_handover.json` | verified, kept |
| `approval_sha256` (2 entries, in both files) | the repository approval register and AP-X addendum | verified against the working-tree files, kept |

`canonical_bim_sha256` and `construction_sha256` vary between runs only because `import.json` and `construction.json` contain R1 evidence ids. The schedule, IFC, viewer and round-trip digests vary because they cascade from those files and from the R2 runtimes.

## CP-SAT date-drift policy

CP-SAT dates are never normalized. Any difference fails the strict test.

When the only hash mismatches are in `schedule.json`, `viewer.json` or `scheduled.ifc`, the tool checks one more thing for each mismatched file. It masks only the CP-SAT date fields and compares the result with the frozen `cpsat_dates_masked_sha256`. The masked fields are:
- `activities[].optimized.start`, `.finish` and `.segments`, and `resource_occupancy[].start` and `.finish`;
- the viewer `cp_sat` dates;
- the `IfcTaskTime` schedule dates.

The masked view is re-serialized, and it is used only for this classification, never to accept a run.

If the masked hashes match, the alternative is validated explicitly. It must have:
- status and solver status OPTIMAL, with makespan equal to the frozen makespan and to the bound;
- every elapsed and working duration unchanged and realized by the dates;
- segments consistent, on the 5-minute tick, and inside the project start and horizon;
- productive and inspection segments inside the Europe/Paris working windows, and not interrupted during working time;
- every FS dependency, with its elapsed lag, satisfied;
- the latest finish equal to the makespan;
- occupancy equal to the activity dates, and every resource capacity respected;
- viewer and IFC dates equal to `schedule.json`.

The result is reported as `CPSAT_DATE_DRIFT_VALID_ALTERNATIVE` or `CPSAT_DATE_DRIFT_REGRESSION`, with the reasons. The strict test fails in both cases, and the lead must review the drift. Any other mismatch, such as a CPM date, is reported as `MISMATCH`.

## Limitations and open items

- **Research scope only.** Everything here is `hypothetical_fixture_only`, with `real_project_eligible: false`. All 88 engineering approvals (75 register rows and 13 AP-X) remain PENDING, and AP-TOL is unset. **Passing this test is not an engineering approval or validation.** It shows only that the outputs did not change.
- **Not verified independently.** The constant digests kept verbatim were not recomputed by this framework: `manifest.json` `reference_sha256` (`5dcab26e…`, the estimation references, checked by the pipeline itself), the BCCA `bc3_sha256`/`source_sha256` (`bee06981…`) in `engineering_handover.json`, `catalogue_options.csv` and `construction.json`, and `construction.json` `library_hashes`. Any change to them still fails the byte-exact or normalized hash.
- **Platform.** The reference assumes a Windows CRLF checkout, because of the registered source digest. The validator handles `date_exceptions` only by failing (`date_exceptions` is empty here). It uses `zoneinfo` for Europe/Paris.
- **Coupling to `pmi_core`.** The R1 id recomputation copies the current `pmi_core` evidence-id scheme. If that scheme changes, the test fails with `R1_EVIDENCE_ID_UNVERIFIABLE` and needs review. It does not adapt silently.
- **Temporary paths.** URIs are matched literally. A temporary directory path that needs percent-encoding in a file URI would fail loudly (`R1_UNEXPECTED_EVIDENCE_REFERENCE`), not silently.
- **Drift fixture.** The CP-SAT drift tests use mutated copies of the fresh run. In the three freeze runs and in the test runs so far, CP-SAT dates have been identical.
- **Legacy discovery.** `discover -s tests` also collects this module, which starts one pipeline run. It is not part of the 83-test accepted baseline.
D13: Nine-element scheduling execution is not authorized. This reference covers only the Speckle-milestone 3-element synthetic frame and authorizes nothing beyond it.