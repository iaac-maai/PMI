# Repository protection investigation

## C03 explanation and integration incident

**False positive in shell command classification.** The recorded Bash request at Claude session `9b59f528-3d92-4485-b796-35c786cefefd`, lines 4351–4352, used two literal file redirections under the resolved C03 candidate directory. The redirected filenames were `explanation.py` and `integration.py`. The Python payload used the identifier `models` and the word “models” in descriptive strings. The backstop matches the protected prefix `models/` after trimming the slash, even when it sees the bare word inside a quoted heredoc. A read-only replay of the exact request into the existing hook reproduced the original denial. The replay evaluated policy only.

Static parsing of both heredoc bodies and the two files now present found no direct filesystem write calls, destructive file APIs, subprocess execution or dynamic execution in their bodies. Both file-tool paths resolved in the C03 candidate. Read-only policy replay with those file destinations returned no guard denial. Later transcript records show named file-tool writes on lines 4441 and 4443. That is a subsequent operation and does not change the original denial. Current file digests are `1af1b9038eb396d399df94aac30b65a68982bec8b3f4231b06f11d9c008b3079` and `29b89f5e9e5a79d418423ddf68e309f1d677e32127a39dae8f8261afed9ee082`, respectively. This review did not edit or execute either file.

## Earlier Decision Intelligence command classifications

| Transcript lines | Independent classification |
|---|---|
| 2406–2407 | In-place reads of protected Stage 5 paths were denied by a conservative command-text rule. This is separate from the C02 source work. |
| 2749–2752, 2765–2767 | The blocked command included script creation and references to Nandini's protected handover. The subsequent scratch script opened the workbook with `read_only=True`, traversed values and printed a summary. No workbook save or protected write was present. |
| 2836–2844, 2855–2857 | Inline environmental export inspection was denied. The subsequent scratch script opened the CSV for reading and summarized rows. Its source contains no protected write. |
| 2959–2960, 2974 | Dependency-count edit denied by the shell because of the `data/` match. The named file edit was a change to the candidate's `build_graph_evidence.py`. |
| 3158–3159, 3191–3201 | Shell wiring denied when it scanned body text containing references to `models/` or other protected paths. Related file-tool changes resolve within the decision candidate. This is a path-verification finding and does not authorize the runtime data access. |
| 3433–3434, 3442–3446 | The timing-harness edit was denied by shell text matching. Subsequent named edits targeted only the candidate browser harness. |

I examined the transcript tool records and exact accepted/current byte diffs available locally. Registered provenance recheck passed 9 of 9. There is no evidence in the identified commands of a write to the protected dataset or source files they read. Repository-wide integrity independently fails for three changed and 180 additional paths. Those changes cannot be attributed to this sequence just because it had denials.

The current shell guard identifies write-capable text, then scans path-like tokens and protected words across the command. It does not parse destination operands or shell grammar generally. File editing tools can classify their declared resolved destination. Script-file execution can perform actions absent from its invocation text, so path policy alone does not enforce actual data access. Preserve both layers and pursue separately reviewed filesystem capabilities or isolated execution for any future change. Any recognition of literal redirections should be scoped to a reviewed parser and keep ambiguous commands fail-closed. No guard change was made.

## Source-library access and disclosure

The checkpoint's `sources.py` reads a fixed BCCA and ÖKOBAUDAT file and searches all BC3 files below the retained BEDEC directory. It computes digests for display, but does not check every input against an independently pinned allowlist before use. Local read-only extraction for this review was within scope. Runtime catalogue ingestion should move behind an independently reviewed adapter with explicit source/version/hash/unit and licence policy, verified roots, least privilege and response-field restrictions. Avoid coupling broad repository catalogue paths to a served application.

The library API sends source identifiers, descriptions, exact rates, effort coefficients and factors to the browser. The browser check confirmed no assessment figures for Client under the declared demo role. The app has no authenticated role boundary, so localhost alone is not a content licence or an identity control. Keep the licensed source path out of distributable demos unless approved. Options such as per-record projections and synthetic fixtures can preserve demonstration capability without exporting catalogue records.

[Exact protected deltas](protected_deltas.json) · [Additional paths](additional_protected_paths.csv) · [Registered source provenance](registered_provenance_recheck.json) · [Reconciliation proposal](PROPOSED_INTEGRITY_RECONCILIATION.md)
