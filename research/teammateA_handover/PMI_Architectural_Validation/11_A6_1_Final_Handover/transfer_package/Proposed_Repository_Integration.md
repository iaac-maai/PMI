# Proposed integration into iaac-maai/PMI (proposal only)

**Status:** PROPOSAL. Nothing was added, committed or pushed to the shared repository. Placement and policies are Chloe's decisions (OD-C06, OD-C07).
**Inspected:** commit `d05e284b2bcdb61dd0dd455c0925d20fe1288504`, read with `git ls-tree` / `git show` only.

## 1. What the repository looks like at d05e284

| Area | Observed convention |
|---|---|
| Production code | `pmi_core/` (BIM, construction, estimation, scheduling, optimization). The architecture map states: "The production optimizer imports no research modules." |
| Staged research | `research/implementation/stage5_*`, `research/validation/stage5_*_independent`, `research/architecture/stage5_0`, `research/planning/stage5_4_preparation`. Stage tests sit **next to the code** and run as modules (e.g. `python -m unittest research.implementation.stage5_4b.test_engine`). |
| Repository tests | `tests/test_*.py`, run with `python -m unittest discover -s tests` (`requirements-test.txt`). No pytest in the requirements. |
| IFC files | Committed directly, without Git LFS: `models/*.ifc` (the midterm app), `data/processed/ifc4d/stage3_8b_v1/*/*.ifc`. |
| Large files | Plain git; the largest blob is 72 MB (`data/processed/stage2/...`). |
| `.gitattributes` | **None** (see the line-ending finding). |
| `.gitignore` | Ignores `.venv/`, `.venv-planning/`, `__pycache__/`, `outputs/`, `/data/raw/`, `*.joblib`, model checkpoints. |
| Activity | Last commits on 2026-11-20 and 2026-11-22 by Chloe (Stage 5.4B/5.4C/5.4D); active development continues in `research/implementation/stage5_4*`. |

## 2. Proposed layout (new folders only; no existing file touched)

```
research/architectural_validation/              <- new; avoids the existing research/architecture/ (stage5_0)
  .gitattributes                                 <- "* -text" : keeps bytes exact so recorded SHA-256 values survive core.autocrlf
  README.md                                      <- this handover README, with relative paths
  a1_models/
    validate_ifc.py, revit_addin/ (sources only, no bin/), logs/, evidence/*_validation.json, IFC_Validation_Report.md
  a2_ifc_revision_audit/                         <- code, tests, reports
  a3_work_package_mapping/                       <- code, tests, A3_* outputs
  a4_engineering_handover/                       <- code, tests, A4_* outputs (A4 matrix/gates marked superseded)
  a5_scheduler_contract/                         <- reports, matrix, missing inputs, probe scripts, evidence
  a6_integration_adapter/                        <- adapter/, tests/, outputs, specification, evidence (no RVT copy)
    inputs/scheduler_construction_run1|run2/     <- 42 MB; see decision below
  a6_1_handover/                                 <- manifest, registers, verify_handover.py, readiness report
data/controlled_ifc/pmi_frame_v1_v4/            <- new
  .gitattributes                                 <- "*.ifc -text"
  PMI_Frame_V1_IFC4.ifc … PMI_Frame_V4_Beams_IFC4.ifc  (4 × ≈0.4 MB)
  Canonical_IFC_Input_Register.csv
```

- **Tests** stay next to their code, like Stage 5.4B. An optional thin wrapper, `tests/test_architectural_handover.py`, could call `verify_handover.py` so that `unittest discover -s tests` covers the package. It needs no OR-Tools and no pytest.
- **Not committed:**
  - RVT models and backups (8 MB binaries each, no LFS);
  - IFC2X3 companions;
  - `NotImplementedError` stubs and compiled add-in DLLs;
  - caches and virtual environments;
  - the A6 preserved RVT copy.

  RVT provenance stays in the manifest as hashes. The frozen V4 original stays in a research archive (decision OD-A01).

## 3. Conflicts and risks

| # | Conflict | Where | Effect | Proposed mitigation |
|---|---|---|---|---|
| C1 | **Line endings.** No `.gitattributes`; `core.autocrlf=true` on Windows checkouts | Repository-wide | Committed CSV/JSON/MD/PY/IFC bytes would change on checkout and break every A2–A6 SHA-256 record, the same failure already seen in the Stage 5.4B manifests (52 vs 17 files) | Nested `.gitattributes` with `-text` **inside the new folders only**; no change to the root or to existing frozen manifests. The 5.4B manifest fix is separate (OD-C07). |
| C2 | Folder name `research/architecture/` already exists (stage5_0 scheduling architecture) | `research/` | Confusing ownership | Use `research/architectural_validation/` |
| C3 | "V1/V2" names collide with the midterm app's `models/uploads/V1_*.ifc`, `data/revision_log_v3.csv` | `models/`, `data/` | The app and `run_pipeline.py --restore` use `models/` | Do not place files in `models/`; use `data/controlled_ifc/pmi_frame_v1_v4/` with the `PMI_Frame_` prefix |
| C4 | Production/research boundary | `pmi_core/` | Putting the adapter in `pmi_core` would breach "production imports no research modules" and would sit beside the gated optimizer | The adapter stays in `research/`; it never imports `pmi_core` and has no scheduler entry point |
| C5 | Frozen scheduler manifests and the controlled registry (88 PENDING) | `research/validation/*`, `pmi_core/optimization/registry.py` | Any edit invalidates Stage 5.4 evidence or tests | No edits; EA/TX approvals are not added to the registry (OD-C03) |
| C6 | Active Stage 5.4C/5.4D development | `research/implementation/stage5_4*`, `pmi_core/` | Merge conflicts or behaviour drift | Separate branch; new folders only; rebase onto Chloe's latest commit; no shared file touched (root README link only if Chloe wants one) |
| C7 | Test framework | `tests/`, `requirements-test.txt` | A2–A4 tests use pytest, which is not in the requirements; A6 uses unittest | Keep the pytest suites local to their stage, or add `pytest` to a stage-specific requirements file (owner decision) |
| C8 | Scheduler IDs depend on the import `project_id` (`A5-PROBE`) | A6 inputs, crosswalk, register | Re-running construction under another project_id changes every scheduler ID | Keep the captured inputs with their hashes, or regenerate under an agreed project_id and rebuild A6 (OD-C08). GlobalIds remain the permanent key either way. |
| C9 | Repository size | A6 inputs (42 MB JSON) | Acceptable next to the existing 72 MB blobs, but adds history weight | Commit as is, compress, or regenerate on demand (OD-C06) |
| C10 | **Absolute local paths** (`C:\Users\<user>\…`) inside the A3/A5/A6 manifests and the scheduler `import.json` `source_uri` | Evidence JSON | Not portable; exposes local user paths | In the repository copy, relativise paths and re-record the manifests, with a mapping note. Originals stay frozen (OD-A02). |
| C11 | `.gitignore` patterns `outputs/`, `/data/raw/` | Repository-wide | Files under such names would be silently ignored | The proposed names avoid them |
| C12 | Unconfirmed reference commit | All A5/A6 conclusions | A different confirmed commit requires re-running A5 probes and the A6 build | Merge only after OD-C01 |

## 4. Suggested merge sequence (for Chloe)

1. Confirm the reference commit (OD-C01).
2. Agree on placement, the size policy and the nested `.gitattributes` (OD-C06).
3. Teammate A prepares the branch with relativised paths and regenerated manifests (OD-A02). `verify_handover.py` must pass on a fresh clone with `core.autocrlf=true` **and** `false`.
4. Chloe reviews; nothing touches `pmi_core/` or the Stage 5.4 folders.
5. Scheduling integration (A7) remains a separate, explicitly authorised step.
