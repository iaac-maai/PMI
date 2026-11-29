# G2 handover: `speckle_frame.ifc` committed bytes ≠ registered hash

**For:** Agent 1, the owner of G2. **From:** lead developer, 2026-11-29. **Status:** open. The fix is proposed here and has **not** been implemented by the author of this note.

## Finding

| | SHA-256 | Size |
|---|---|---|
| Registered (`application.py` `SOURCE_SHA`, `manifest.json` `source_sha256`) | `d06a3a78649e0e40…` | 4,047 B (CRLF) |
| Working copy on the original Windows workspace | `d06a3a78…` | CRLF |
| Committed blob at `72d1f5d` (`git show HEAD:research/implementation/speckle_milestone/speckle_frame.ifc`) | `b3e61285…` | 3,965 B (LF) |

The LF blob was staged **before** `research/implementation/speckle_milestone/.gitattributes` (`*.ifc -text whitespace=cr-at-eol`) existed. That is why Git normalized it to LF on add.

## Why it fails everywhere

`-text` switches off end-of-line conversion for this directory. Git writes the stored LF bytes unchanged on **every** platform, Windows included. A fresh clone therefore contains `b3e61285…`, and the application's provenance gate rejects it.

The current workspace still holds the CRLF file because Git does not rewrite files that are already checked out. That is why `git status` looks clean.

## The nested `.gitattributes` behaviour

The attributes file in a deeper directory takes precedence over one at the repository root. So a root `*.ifc text eol=crlf`, as proposed in [../line_endings_and_provenance.md](../line_endings_and_provenance.md), **cannot** fix G2. This was checked: with the root rule present, the file still checked out as `b3e61285…`.

## Proposed correction (for Agent 1)

Commit the registered CRLF bytes under the existing `-text` attribute. No hash, manifest or code change is needed.

```powershell
# from the repository root, with the registered CRLF working copy present
(Get-FileHash research/implementation/speckle_milestone/speckle_frame.ifc).Hash  # must be D06A3A78…
git add -- research/implementation/speckle_milestone/speckle_frame.ifc
git show :research/implementation/speckle_milestone/speckle_frame.ifc | sha256sum  # must be d06a3a78…
git commit -m "Store registered CRLF bytes of speckle_frame.ifc (G2)"
```

If `git add` reports no change, which can happen because the index caches file stats, refresh first with `git add --renormalize -- <path>`, or `git rm --cached <path>` followed by `git add <path>`. Then re-check the staged hash.

**Evidence (disposable clone, 2026-11-29; repository untouched):** committing the CRLF working copy under the existing `.gitattributes` stored a `d06a3a78…` blob. Fresh checkouts with `core.autocrlf` set to `true`, `false` and `input` each produced `d06a3a78…`, with clean `git status`.

## Acceptance checks (for the independent verifier)

1. `git show HEAD:research/implementation/speckle_milestone/speckle_frame.ifc | sha256sum` gives `d06a3a78…`.
2. A fresh clone with each `autocrlf` mode checks out to `d06a3a78…`.
3. `& .\.venv\Scripts\python.exe -B -m unittest research.implementation.speckle_milestone.test_milestone` passes 2/2 on the fresh clone.
4. `SOURCE_SHA` and `manifest.json` are unchanged.
