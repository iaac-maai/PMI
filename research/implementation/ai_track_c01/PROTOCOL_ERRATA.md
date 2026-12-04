# PROTOCOL errata (PROTOCOL.md is frozen; it is never edited)

Status of every entry: open, pending methodological review (Codex). None of these entries changes a threshold or a success criterion.

- ER01 (implementation gap). Section 9 requires the secondary target `y2`, exploratory, for arms A0z, A3, A4, A5, A6 and A7. `train.py` and `evaluate.py` currently handle only the primary target `y`. `fit_nn` already accepts a `target` argument, and `data.y2` is attached. The `y2` loop must be added before the full run.
- ER02 (hash check). `train.protocol_ok()` normalises CRLF to LF before hashing. The reason is that a Windows checkout with autocrlf would otherwise fail on the LF file that was frozen. The registered digest is that of the LF bytes.
- ER03 (smoke mode only). Smoke validation reuses the smoke training families (F1, F3; master seed 999; one base project each). Smoke numbers carry no meaning and are not protocol results.
- ER04 (wording). Section 11 C5 states "Test-A and Test-B separately". `evaluate.criteria` applies this to every non-pooled partition present, which in full mode are exactly `test_A` and `test_B`.
- ER05 (wording). Section 8 A7 states "seed 20261130 + project ordinal". Training projects use ordinals 0..N-1, validation projects use 100000+i and test projects use 200000+i. The competition edges add a further 7,000,000 so that their stream is distinct from the precedence stream.
