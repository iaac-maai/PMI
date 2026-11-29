# A6 Task 1: V4 Revit provenance

**Finding:** the current `PMI_Frame_V4_Beams.rvt` is a **manual re-save with no evidence of a model change**. A byte-exact copy of the frozen original survives as Revit backup `PMI_Frame_V4_Beams.0003.rvt`. The frozen V4 IFC is unchanged.

**Status:** `PROVENANCE_RECOVERED_FROM_BACKUP`. The original RVT bytes are recoverable. The current file's content equivalence is supported by journal evidence only; no element-level comparison was made.

Evidence: `evidence/A6_revit_provenance_evidence.json`, produced by `adapter/a6_revit_provenance.py`, which is read-only. No Revit file was opened, overwritten, reverted or re-saved.

## Hashes and timestamps

| File | Size (bytes) | Modified (local) | SHA-256 | Equals frozen A3 hash |
|---|---:|---|---|---|
| `PMI_Frame_V4_Beams.0001.rvt` (backup) | 8,183,808 | 2026-11-20 15:46:02 | `ad9712a9…8b1904` | no |
| `PMI_Frame_V4_Beams.0002.rvt` (backup) | 8,187,904 | 2026-11-20 15:49:43 | `2bd3695a…a493eb` | no |
| **`PMI_Frame_V4_Beams.0003.rvt` (backup)** | 8,187,904 | 2026-11-20 15:51:46 | `908758bac0070c07751a3117010ee288ed9adb2f7233536943087f0a26142378` | **yes** |
| `PMI_Frame_V4_Beams.rvt` (current) | 8,192,000 | 2026-11-20 17:16:31 | `84aee23e22602cdafc150473dcadb4600bfbbf68922b1c126fb46291d49266a3` | no |

- **Frozen (A3 manifest, generated 2026-11-20 15:35 UTC):** `908758bac0070c07751a3117010ee288ed9adb2f7233536943087f0a26142378`, 8,187,904 bytes.
- **V4 IFC4:** `a9b8f2f6c1c07fb75ceb2b97b8aaf0ba7d74f93039dead5e4e476ab636caf7fa`, modified 15:51:48. It equals the frozen value and is **unchanged**.
- **V1, V2 and V3 RVT:** each equals its frozen hash.

V4 is the only model with a third backup. That fits exactly one extra save after the 15:51:46 scripted build, which rotated the frozen file into `.0003`.

## Revit journal evidence

Source: `%LOCALAPPDATA%\Autodesk\Revit\Autodesk Revit 2027\Journals\journal.0004.txt` (read-only).

| Line | Time | Event |
|---:|---|---|
| 5803 | 15:51:44 | `updateDITforSave … 604 (+1) episodes`: scripted build save. Every scripted save shows `+1`. |
| 5830 | 15:51:46 | `[Jrn.Content.SaveAs] … AddInName: PMI Build Frame V1-V4`: the frozen V4 state |
| 5868-8440 | 15:53-17:16 | Only view navigation: 249 `Jrn.Scroll`, 247 `ProjToPage` directives, 11 wheel events, 6 mouse moves, 6 `VK_CONTROL` key events, 1 tooltip. **No `Jrn.Command`.** |
| 8441 | 17:16:30 | `Jrn.Command "Ribbon", "Save the active project, ID_REVIT_FILE_SAVE"` |
| 8461 | 17:16:30 | `Element Count: 8465`, identical to the count at the build saves |
| 8462 | 17:16:30 | `updateDITforSave increment 12C has 604 (+0) episodes`: **no new model episode** |
| 8504 | 17:16:31 | `[Jrn.Content.Save] … RevitCore` |
| 8554 | 17:16:35 | `ID_APP_EXIT`, then the journal closes at 17:16:44 |

**Interpretation.** One manual ribbon Save was made just before closing Revit. No modelling command was journalled between the build and that save, the element count is unchanged, and the document-increment tracker recorded zero new episodes. The byte difference (+4,096 bytes) fits Revit re-serialising the file on save.

**Limit.** A6 did not compare elements in Revit. Opening the file risks another save and is outside A6's restrictions. "No substantive change" therefore rests on the journal, not on a model diff.

## Actions taken and recommended

- **Taken:** the backup was copied to `evidence/rvt_preserved/PMI_Frame_V4_Beams.0003.rvt`; its SHA-256 equals the frozen value (test `test_preserved_v4_backup_copy_equals_frozen_hash`). This protects the original against Revit's backup rotation. No file under `02_Revisions/` was changed.
- **Recommended (owner decision):**
  - Either restore the frozen bytes as the canonical V4 RVT, or keep the current file and record the re-save in the A3 provenance.
  - Make the frozen folders read-only.
- **Downstream effect:** none. A2-A6 consume only the V4 IFC, which is unchanged.
