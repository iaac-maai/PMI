# A6 Task 2: Scheduling repository reproducibility

## Reference commit

| Item | Value |
|---|---|
| Repository | `https://github.com/iaac-maai/PMI.git` (local clone `researchstudio/PMI ai`, ref `origin/main`) |
| Short hash | `d05e284` |
| **Full hash** | **`d05e284b2bcdb61dd0dd455c0925d20fe1288504`** |
| Tree | `caca473269e43838bbdf091ee0ee3f8f8f0fa718` |
| Author, date | Chloe Hraibeh, 2026-11-22T15:11:37+01:00 |
| **Status** | **`PENDING_OWNER_CONFIRMATION`**. A5 chose this commit because the brief left the hash blank; Chloe has not yet confirmed it. |

Method: `git cat-file` on committed objects only (`adapter/a6_repo_eol_audit.py`). No checkout was made, and the working tree, refs, git configuration and frozen manifests were not modified.

## The line-ending issue

The commit has no `.gitattributes`. Its frozen manifests record SHA-256 values taken from the **working-tree bytes on the author's machine**, not from the committed bytes. The author's checkout converted some files to CRLF and left others as LF.

### Correction to A5

A5 described this as a "67-file" issue. The complete figure is **73 recorded hash entries covering 69 unique files**. Four files are listed in both `deliverable_manifest.json` and the C01 `correction_manifest.json`: two `fixture_inputs.json` files and two `resource_feasible_schedule.csv` files. A5's 67 was the 66 deliverable-manifest entries plus the Stage 5.3A fixture. It left out the 6 C01 entries.

### Classification (all 73 entries)

| Manifest | Entries | Exact bytes in git object | Exact bytes after LF→CRLF checkout | Normalised content only | No match |
|---|---:|---:|---:|---:|---:|
| `stage5_4a_independent_verification/deliverable_manifest.json` | 66 | 16 | 50 | 0 | 0 |
| `…/corrections/C01_column_reservation_coverage/correction_manifest.json` | 6 | 0 | 6 | 0 | 0 |
| `stage5_4_preparation/reference_calculation.json` (`agent1_fixture_sha256`) | 1 | 1 | 0 | 0 | 0 |
| **Total entries** | **73** | **17** | **56** | **0** | **0** |
| **Unique files** | **69** | **17** | **52** | **0** | **0** |

Per-file detail: `evidence/A6_repository_eol_audit.csv`.

### Exact-byte verification vs content equivalence

- **Exact-byte verification (17 files):** the recorded hash equals the SHA-256 of the committed blob. These are 7 `.py`, 5 `.md`, 3 `.csv` and 2 `.json` files. They verify from git alone, and only on a checkout that does **not** convert line endings.
- **Exact bytes reproduced by a deterministic transformation (52 files):** no committed blob contains a CR. The recorded hash equals the blob after converting every LF to CRLF, which is what `core.autocrlf=true` produces on checkout. The bytes are reproducible but **not stored in git**. This is stronger than content equivalence, because the transformation is fully specified and every file matches it.
- **Content equivalence only:** none. A5's phrase "match after line-ending normalisation" understated the result; every file reaches an exact byte match through one of the two rules above.

### Consequence

No single global setting reproduces all 69 recorded hashes from a fresh clone:
- `core.autocrlf=true` converts the 17 LF-hashed files as well, so they fail;
- `core.autocrlf=false` leaves the 52 CRLF-hashed files as LF, so they fail.

A5 reproduced this: 16 manifest failures and 4 R0 errors with `autocrlf=true`. The Stage 5.4B tests pass (27 + 5) only after per-file alignment, which A5 did in a scratch copy.

### Recommendation (repository owner)

One of:
- add a `.gitattributes` that fixes the end-of-line form per path to match the manifests;
- re-record the manifests from committed blob bytes and say so in the manifests.

A6 changes neither.
