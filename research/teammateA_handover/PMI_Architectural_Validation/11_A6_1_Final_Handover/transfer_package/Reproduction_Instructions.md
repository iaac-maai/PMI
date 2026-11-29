# Reproduction instructions

All commands are read-only with respect to the frozen evidence unless stated otherwise. Paths are relative to `PMI_Architectural_Validation/`. Use `-B` so that no bytecode caches are written into frozen folders.

## Environments used

| Purpose | Interpreter | Packages |
|---|---|---|
| A1 validation, A2–A4, A6, A6.1 | CPython 3.12.4 (Anaconda) | ifcopenshell 0.9.0.post1, pytest 7.4.4 (A2–A4 tests only). A6 and A6.1 use only the standard library. |
| A1 model build | Autodesk Revit 2027 + C# add-in | `scripts/revit_addin/build_addin.ps1` builds the add-in. **Do not rebuild over the frozen models.** |
| A5 scheduler probes | CPython 3.12 (not Anaconda) | ortools 9.15.6755, tzdata, plus a `git archive` snapshot of the scheduler at d05e284. OR-Tools crashed under Anaconda. |

## 1. Verify the handover (fast, about 10 s)

```
cd 11_A6_1_Final_Handover
python -I -B tools/verify_handover.py                     # checks transfer_package/
python -I -B tools/verify_handover.py --root ..           # checks the original research tree
```

Expected: `[1] 97/97`, `[2] 5/5`, `[3] … refused: True`, `[4] 4/4`, `RESULT: PASS`.

Inside a copied transfer package, run `python -I -B tools/verify_handover.py` from the package root.

## 2. Reproduce the A6 adapter outputs

```
cd 10_A6_Integration_Adapter_Design
python -I -B adapter/a6_build.py                          # rewrites the 5 outputs, evidence and A6_Input_Manifest.json
python -I -B -m unittest discover -s tests -v             # 32 tests
```

- The five outputs are byte-deterministic. `A6_Input_Manifest.json` changes only in `generated_utc`.
- `a6_build.py` also re-reads the local Revit journal and the scheduler clone (`../../PMI ai`) for the evidence files. If they are missing, use `verify_handover.py` instead, which rebuilds the outputs in memory.
- Inside the transfer package, 30/32 tests pass. Two fail **by design**: the package leaves out the A6 RVT copy and the non-integration files covered by the frozen-snapshot test. `T2 test_source_hash…` and `T9 test_ifc_and_rvt…` read absolute paths recorded on the original machine; on another machine run them against the original tree.

## 3. Reproduce A2–A4 (writes only to pytest temporary directories)

```
set PYTHONDONTWRITEBYTECODE=1
python -B -m pytest -q -p no:cacheprovider 06_A2_IFC_Revision_Audit/tests    # 26 passed
python -B -m pytest -q -p no:cacheprovider 07_A3_Work_Package_Mapping/tests  # 23 passed
python -B -m pytest -q -p no:cacheprovider 08_A4_Engineering_Handover/tests  # 15 passed
```

The A3 and A4 test fixtures rebuild their outputs twice in temporary folders and check that the runs are identical. **Do not run** `a2_ifc_audit.py`, `a3_mapping.py` or `a4_handover.py` directly in the research tree: their default output folders are the frozen evidence folders.

## 4. Reproduce A1 IFC validation (run on a copy only)

`scripts/validate_ifc.py` **overwrites** `<version>/evidence/*_validation.json`, `04_Documentation/IFC_Validation_Report.md` and its log. It has no output-folder option, so never run it in the research tree.

1. Copy `01_Baseline_V1/`, `02_Revisions/` (IFC files and `evidence/` are enough), `04_Documentation/` and `scripts/validate_ifc.py` into an empty folder, keeping the same layout.
2. In the copy, run `python -B scripts/validate_ifc.py`.
3. Compare the regenerated JSON files with the originals. The checks, counts and volumes should be identical.

## 5. Reproduce A5 (optional; needs the scheduler)

1. `git -C "PMI ai" archive d05e284 | tar -x -C <scratch>/sched`. No checkout or config change.
2. Create a CPython 3.12 venv with `ortools==9.15.6755 tzdata`.
3. Run `09_A5_…/scripts/a5_eol_align.py <scratch>/sched` (scratch copy only), then the Stage 5.4B suites as listed in `A5_Repository_Provenance.json` (27 + 5 tests).
4. Run `09_A5_…/scripts/a5_contract_probes.py` (16 probes) and `a5_construction_probe.py`.

These run the scheduler only in its own fixture scope (probes) and run its Stage 5.2A construction builder on the A3 IFCs (`project_id A5-PROBE`). Re-running the construction builder under another `project_id` changes every scheduler ID (decision OD-C08).

## 6. Rebuild this handover folder

```
cd 11_A6_1_Final_Handover
python -I -B tools/a61_build.py
```

This rewrites the manifest, the three CSV registers and `transfer_package/`, and refreshes `frozen_research_reference/`. It reads the original tree only.
