# Line endings and registered-hash provenance

Status: **documented dependency (option a, in force).** Option (b) is a proposal awaiting independent verification and has **not** been applied. Written 2026-11-29 at commit `1087229`.

## The rule

> **PMI's registered SHA-256 digests are digests of the files as checked out on Windows with Git's default `core.autocrlf=true`, which produces CRLF line endings.** Verify registered hashes only in such a checkout, or against the authoritative ZIP packages.

Never change a registered hash to match different bytes, and never re-save a canonical file to "fix" its hash.

## Why

Git for Windows sets `core.autocrlf=true` in its system configuration (`C:/Program Files/Git/etc/gitconfig`). Git therefore **stores** text files with LF endings and **checks them out** with CRLF. The registered digests were computed on the CRLF working copies. The repository contains no root `.gitattributes`, so the result depends on each clone's Git settings.

| Artifact | Registered (CRLF checkout) | Stored blob (LF) |
|---|---|---|
| `research/implementation/stage5_2/controlled_frame.ifc` | `8932ed0e…` | `9dc16e93…` |
| `research/implementation/stage5_4b_integration/r0_5_schedule.json` | `c892fe27…` | `73f514cb…` |
| `research/implementation/stage5_4b_integration/r0_15_schedule.json` | `04ad9df1…` | `6eac006e…` |
| `research/implementation/stage5_4c/scheduled.ifc` | `c50a585e…` | `bb3ad6c7…` |
| `research/implementation/stage5_4c/viewer.json` | `7714a978…` | `870f5865…` |
| `research/implementation/stage5_4c/round_trip.json` | `dff6b213…` | `8caa0bbc…` |
| `research/validation/engineering_approval_review/priority_approval_register.csv` | `d86a26ce…` | `bcdfaf6d…` |
| `research/validation/stage5_4a_independent_verification/engineering_approval_addendum.csv` | `fdc1e1ce…` | `e2ea1309…` |

**Who is affected:** any checkout on macOS, Linux or CI, and any Windows clone with `core.autocrlf=false` or `input`. In those checkouts every registered-hash gate fails, even though the content is identical apart from line endings.

**Not affected:**
- ZIP packages are binary, so they check out byte-identically everywhere. Example: `controlled_frame_R0_transfer.zip` is `803d8e37…` in every mode, and the IFC inside it is `8932ed0e…`. **The ZIPs are the authoritative transfer artifacts.**
- The R0 transfer copy `research/validation/teammate_b_handover_intake/v2_review/r0_transfer/controlled_frame.ifc` is the **same git blob** (`ae92db3`) as the canonical R0 IFC. It behaves identically and has no defect of its own.

**Special case:** `research/implementation/speckle_milestone/speckle_frame.ifc` is under a nested `.gitattributes` (`*.ifc -text`) and fails on every platform. See [handover/G2_speckle_frame_line_endings.md](handover/G2_speckle_frame_line_endings.md).

## How to verify a hash correctly

```powershell
git config core.autocrlf        # expect: true (Windows default)
Get-FileHash research/implementation/stage5_2/controlled_frame.ifc -Algorithm SHA256
```

The blob stored in Git (LF) can be read without a checkout:

```bash
git show HEAD:research/implementation/stage5_2/controlled_frame.ifc | sha256sum   # 9dc16e93…
```

On a non-Windows machine, either clone with `git -c core.autocrlf=true clone …`, or verify against the ZIP package.

## Option (b), proposed only: repository `.gitattributes`

**Proposal:** add a root `.gitattributes` that pins checkout line endings for the file types carrying registered hashes:

```gitattributes
*.ifc  text eol=crlf
*.json text eol=crlf
*.csv  text eol=crlf
```

**Evidence (disposable clone, 2026-11-29):** with `core.autocrlf=false`, simulating macOS or Linux, the R0 IFC, `r0_5_schedule.json` and the approval register checked out to their registered digests. `git status` showed no spurious modifications. No blob changes and no history rewrite are needed.

**Limits and risks:**
1. **It does not fix G2.** The nested `speckle_milestone/.gitattributes` (`-text`) takes precedence over a root rule for that directory. With the root rule in place, `speckle_frame.ifc` still checked out as `b3e61285…`.
2. It changes checkout behaviour for **every** `.ifc`, `.json` and `.csv` in the repository, including data under `data/`, teammate handovers and generated outputs. Python readers tolerate CRLF, but any tool that hashes or byte-compares other files must be reviewed.
3. Existing clones keep their current working files until they are re-checked out. Mixed states are possible during transition.
4. A narrower variant, limited to the registered artifact paths, reduces the blast radius but needs upkeep whenever a new artifact is registered.

**Required before applying:**
- An independent verifier reproduces the evidence above on a clean clone in each `autocrlf` mode.
- The Stage 5.4C and 5.4D verifiers and the full accepted regression set pass in a non-Windows-style checkout.
- The project lead decides between the repository-wide and path-limited variants.
