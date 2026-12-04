# Project Memory persistence

The browser workflow recovered requests, decisions, programme and IFC revisions after a full process restart. The independent probe compared each of the three download responses and content-addressed backing files to the registered originals, reported SHA-256 and length, and checked stored stage, author, request and parent metadata. A separate probe reopened four known ordered comparisons after restart and confirmed payload hash, engine fingerprint and summary. Same-name uploads with different bytes, byte-duplicate handling, separate projects and invalid parent references were tested.

An append-only trigger refused an event rewrite in the disposable SQLite backup. A deliberate rewrite in that copied database, performed after removing its own copied triggers, invalidated the response's chain verification. The live test store and the candidate were preserved. The hash chain is unsigned and the local store has a self-declared role boundary.

See [byte and restart evidence](phaseb_evidence_20261203/phaseb_independent_probe.json) and [comparison provenance](phaseb_evidence_20261203/phaseb_comparison_probe.json).
