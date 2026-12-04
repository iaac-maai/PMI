# Production integrity recovery | December 2

**BLOCKED.** The current integrity checker aborts on a binary read of `research/implementation/stage5_4c/closure_report.md` with `PermissionError [Errno 13]`. Registered working-tree provenance reproduced **6/9**, with zero reported fresh-clone defects. The combined baseline is blocked at its pre-test integrity gate. The earlier **83/83 individual baseline tests** are preserved as a separate test result. Zero baseline suite tests were run for this checkpoint. The combined runner calls the same integrity verifier before any suite, so another run is deferred until the access outcome changes.

Development branch `development/pmi-autonomous`, HEAD `5e6efccf5e4bf75ccb822b405a26b6743c093f5c`, integrity manifest SHA-256 `b321a33e82cc261f9f9aef3557e5208a85911cca4f511b7cb495dc4fc3bcbbde`. The stage index has seven entries at stage 0. No rename, restoration, access change, or manifest edit was made. [December 2 native receipt](integrity/stage54c_read_only_20261202.json)

## Exact files and diagnosis

Every file below returned Win32 5 for attributes, ACL query and even a zero-access handle with all share flags. Python stat returned Win32 5 and binary read returned errno 13. Whether a working file exists and what it contains remain undetermined. Each path resolves from HEAD and is present in the Git index. The displayed `D` entries therefore carry an access-denied caveat. They provide no independent evidence of deletion.

| Checkout path | HEAD bytes with CRLF versus manifest | Additional provenance gate |
|---|---|---|
| `research/implementation/stage5_4c/closure_report.md` | Differs | Manifest only |
| `research/implementation/stage5_4c/field_mapping.csv` | Differs | Manifest only |
| `research/implementation/stage5_4c/implementation_report.md` | Matches | Manifest only |
| `research/implementation/stage5_4c/round_trip.json` | Matches | Currently unreadable |
| `research/implementation/stage5_4c/scheduled.ifc` | Matches | Currently unreadable |
| `research/implementation/stage5_4c/test_results.md` | Matches | Manifest only |
| `research/implementation/stage5_4c/viewer.json` | Matches | Currently unreadable |

The [native receipt](integrity/stage54c_read_only_20261202.json) includes every full expected and reconstructed hash, the index object IDs, and per-operation failure codes. It reproduces the previous [native receipt](../dec03_codex_recovery_20261201/followup_v2/integrity_native.json).

The directory is visible to the parent as attributes `0x10`, without a reparse-point flag. Enumeration, explicit owner/group/DACL queries, and opens fail with error 5. The same operations work for the neighboring Stage 5.4d control file. ACL ownership and inheritance on Stage 5.4c remain unreadable in this execution context. For comparison Stage 5.4d returned an inheriting DACL. There is no observed lock violation code 32 or 33 even with read, write and delete sharing allowed. No evidence currently attributes the denial to antivirus, synchronization, a security descriptor entry, or a token restriction. The conclusion is localized access denial with the mechanism still open.

Git for Windows reports `core.autocrlf=true` from its system configuration. For all seven paths, attributes `text`, `eol` and `filter` are unspecified. Binary Git object reads succeed. CRLF reconstruction matches five manifest hashes, including all three inaccessible provenance references. This establishes recoverability of those byte representations from Git and gives no current checkout hash. Both `closure_report.md` and `field_mapping.csv` differ from the manifest in raw HEAD and reconstructed CRLF form. The only commit on the current HEAD history that touched those paths is `1342ca6`. Any verified recovery needs their actual original checkout bytes or a source matching the accepted manifest.

## Coordinator recovery plan

1. Reproduce in the coordinator's normal, already authorized local Windows account. The commands below are read-only and use the exact allow-list. Keep receipts local. If the owner/group or DACL is visible, retain the SDDL for independent review and compare with the directory's documented intended policy. Repeat for the reference sibling. Identify the owner of any management policy before proposing an ACL change.

```powershell
Set-Location -LiteralPath 'C:/Users/Chloe/PMI/PMI'
$target = Join-Path (Get-Location) 'research/implementation/stage5_4c'
$peer = Join-Path (Get-Location) 'research/implementation/stage5_4d'
$names = 'closure_report.md','field_mapping.csv','implementation_report.md',
         'round_trip.json','scheduled.ifc','test_results.md','viewer.json'
$paths = $target, $peer
$paths += $names | ForEach-Object { Join-Path $target $_ }
foreach ($path in $paths) {
    Get-Item -LiteralPath $path -ErrorAction Continue |
        Select-Object FullName, Attributes, LinkType, Target
    try {
        $acl = Get-Acl -LiteralPath $path -ErrorAction Stop
        $acl | Select-Object Path, Owner, Group, AreAccessRulesProtected, Sddl
    } catch { Write-Output $_ }
}
foreach ($name in $names) {
    Get-FileHash -LiteralPath (Join-Path $target $name) -Algorithm SHA256 -ErrorAction Continue
}
& ./.venv/Scripts/python.exe -I -B ./outputs/pmi_integrated_development_20261202/integrity/diagnose_stage54c.py
```

2. Expected consequence of step 1 is either live file hashes or a second exact failure receipt. No rollback is needed. If a normal local read succeeds and the managed tool session still denies, record the execution-context difference and use the approved independent verification context. If both deny, refer the checked paths and inheritance evidence to the filesystem owner or administrator. Avoid broad grants and changes to inheritance, ownership, or endpoint protection. A specific access change requires separate coordinator approval. Before an approved owner action, capture the complete original per-path access state and test the change on an isolated copy. The rollback is restoration of the original reviewed security descriptor by the same owner, with a second before/after probe. An inaccessible or unrecorded original access state blocks that action.
3. If access returns but a live SHA-256 differs, preserve the current bytes and their original hashes under an approved recovery backup path first. Validate proposed replacements in that isolated directory using the manifest SHA-256 values. Prioritize a byte-exact authoritative local transfer receipt or backup. For the five reconstructions, use HEAD-derived bytes only if that specific source and replacement are approved and the reconstructed digest matches. Do not copy `closure_report.md` or `field_mapping.csv` from current HEAD as substitutes. Obtain accepted originals for those two paths and compare any differing file with the owner. Prior review reports support provenance but are not replacement file contents. [Stage 5.4c independent reconfirmation](../../research/validation/stage5_4c_independent/stage5_4c_reconfirmation_report.md)
4. An explicitly authorized human repair would be confined to identified, resolved child paths. Before any replacement, verify that each target and parent are within the intended checkout and are not reparse points, capture raw bytes and local permissions, then stage verified replacements separately. If a replacement changes unrelated state or the verification fails, stop and restore only the modified file's captured pre-change bytes and original recorded access state, and rehash. Work-tree files without a viable pre-change receipt need a separate recovery decision. No worktree or Git rollback command is used at this stage.
5. After readable hashes exist for all seven paths, run the checker and provenance report in the approved environment. Review every other protected artifact reported if the checker can now proceed. Then run the combined baseline in a clear execution window. Archive stdout, exit status, manifest SHA and before/after checkout fingerprints. Closure needs a reviewed matching manifest, verified provenance, a combined baseline verdict and independent confirmation.

```powershell
& ./.venv/Scripts/python.exe -I -B ./.claude/skills/pmi-regression-runner/scripts/check_integrity.py --json
& ./.venv/Scripts/python.exe -I -B ./.claude/skills/pmi-provenance-check/scripts/check_registered_hashes.py
& ./.venv/Scripts/python.exe -I -B ./.claude/skills/pmi-regression-runner/scripts/run_baseline.py --json
```

Protection remains in force. This route creates no alternate accepted manifest, leaves T2 blocked, and has no bearing on D13, the 88 pending engineering approvals, or the paused scientific experiment.
