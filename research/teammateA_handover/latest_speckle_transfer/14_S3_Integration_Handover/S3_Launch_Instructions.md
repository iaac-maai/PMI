# S3: S1/S2 reproduction and launch instructions

All paths are relative to the unpacked `14_S3_Integration_Handover/` folder. The commands are for Windows PowerShell; on macOS/Linux, use `/` and `bin/python`.

## 1. Python environment

Use a **clean CPython 3.12** (tested: 3.12.14 uv-managed). **Not Anaconda:** OR-Tools crashed under Anaconda in A5, and S1/S2 never used it. Keep the environment **outside** OneDrive and outside this folder.

```powershell
uv venv --python 3.12 $HOME\.venvs\pmi-speckle-s1        # or: py -3.12 -m venv $HOME\.venvs\pmi-speckle-s1
$PY = "$HOME\.venvs\pmi-speckle-s1\Scripts\python.exe"
uv pip install --python $PY -r requirements-s3-lock.txt   # or: & $PY -m pip install -r requirements-s3-lock.txt
& $PY -c "import specklepy, ifcopenshell, rhino3dm, pyarrow; print(ifcopenshell.version)"   # expect 0.9.0.post1
```

**Dependencies.** `requirements-s3-lock.txt` contains exactly 40 pinned packages, including:
- `specklepy==2026.9.3` (bundle support);
- `ifcopenshell==0.9.0.post1`;
- `pyarrow==26.0.1`;
- `rhino3dm==8.35.0`.

The original S1 lock (`source/12_S1…/audit/requirements-lock.txt`) **omits `rhino3dm`**. That line is needed only for live retrieval (`s1_retrieve.py`). The S1 lock is left unchanged.

**No compiler, Node or JS build is needed.** S2 vendors three.js 0.170.0, with its SHA-256 in `web/vendor/three-0.170.0/SHA256SUMS`.

## 2. Speckle authentication (no token in any file)

Live retrieval is needed only for steps 4 and 6 (*Refresh live*). Everything else runs offline.

- **Preferred:** install Speckle for Rhino 2026.9.x and sign in through the browser. specklepy then loads that account with `get_default_account()`.
- **Never** put a token in a file, a command line or this package. The S1 and S2 suites scan their files for the live token and fail if they find it.
- You need workspace access to project `ee5d87be2f`; anonymous requests are refused (401). **Do not change visibility or create share links.**
- Agent 1's `speckle_identity.py` reads `PMI_SPECKLE_TOKEN` from the environment. That is Agent 1's tool; it is not used by S1/S2.

## 3. Verify the package first

```powershell
& $PY -I -B tools\s3_verify.py                                       # folder vs S3_SHA256_Manifest.json
& $PY -I -B tools\s3_verify.py --zip _transfer\PMI_S3_Integration_Handover_20261129.zip
```

`s3_verify.py` uses only the standard library, so any Python 3.9+ works.

**After unzipping, run this once:**
```powershell
& $PY -I -B tools\s3_verify.py --restore-read-only
```
- Two frozen S1 sources are read-only by design: `model/PMI-Speckle-Structural-Test-01_V1.3dm` and `model/authored_V1.frozen.json`.
- Windows Explorer, `tar` and Python's `zipfile` do not restore that attribute.
- Without this step, S1's `test_v1_source_frozen` fails (11/12), even though the content hash is correct.

## 4. S1: explicit version retrieval (live; optional)

**Versions are never picked automatically.**

```powershell
cd source\12_S1_Speckle_Interoperability
& $PY -I scripts\s1_retrieve.py --project ee5d87be2f --model a23d927f70 --version dc8f18a010 --version 42e005c4d4
```

**Warning:** this rewrites `retrieved/<version>/` in place, which is validated S1 evidence. To check that live data still matches, run it on a **copy** of the S1 folder and compare `raw/raw_manifest.json` hashes. The S1 cached snapshot is what the tests use.

## 5. S1 validation (offline, 12 tests)

```powershell
cd source\12_S1_Speckle_Interoperability
& $PY -I -B -W ignore -m unittest discover -s tests -v
```

**Expected:** `Ran 12 tests … OK`. The credential test is skipped if no local Speckle account exists; it is not failed.

## 6. IFC4 conversion reproduction (without touching the accepted files)

`scripts/s1_ifc_prototype.py` writes into `ifc_prototype/`, so **never run it on the accepted copy.** Use the wrapper, which copies S1 to an empty scratch folder, rebuilds there and compares hashes:

```powershell
& $PY -I -B tools\s3_build.py reproduce-ifc --workdir $env:TEMP\s3_ifc_repro_<new-name>
```

**Expected:** `byte_identical: {V1: true, V2: true}` and `audit_json_identical: true`. Result: `evidence/S3_IFC_Reproduction_Check.json`.

## 7. S2: server launch

```powershell
cd source\13_S2_Interactive_Demo
& $PY -I -B src\s2_server.py
```

Open **http://127.0.0.1:8765/** in Chrome or Edge. The server binds to 127.0.0.1 only; stop it with Ctrl+C.

**Cached versus live data:**

| Mode | Source | Banner |
|---|---|---|
| Default | `data/cache/` snapshot of V1/V2 (retrieved 2026-11-26 14:20 UTC); works offline | **CACHED DEMONSTRATION SNAPSHOT** |
| After **Refresh live from Speckle** | `operations.receive3` with the explicit IDs, via the signed-in account; writes only `data/live/` | **LIVE API RETRIEVAL** + time |
| Live failure | previous data kept | message appended |

- **Rebuild the snapshot** (live): `& $PY -I -B src\s2_data.py build-cache`. This **overwrites `data/cache/`**, the validated S2 snapshot, so use a copy.
- **Deep link:** `http://127.0.0.1:8765/?v=V2&select=C01&ghost=1`.

## 8. Engineering configuration import (S2)

- Put Nandini's JSON at `source/13_S2_Interactive_Demo/data/engineering/nandini_configuration.json`, then reload the page.
- S2 validates the project, model, version, PMI ID and application ID identifiers it finds against S1.
- It **always displays the values as HYPOTHETICAL / NOT APPROVED** and passes nothing on.
- Without the file, the panel shows `NOT_RECEIVED`, which is the current state.
- `S3_Nandini_Engineering_Input_Request.csv` is the per-element template for the scheduler manifest fields.

**Adding the file changes the package.** Re-run:
```powershell
& $PY -I -B tools\s3_build.py manifest
& $PY -I -B tools\s3_build.py package
```

## 9. S2 automated tests (offline, 14 tests)

```powershell
cd source\13_S2_Interactive_Demo
& $PY -I -B -W ignore -m unittest discover -s tests -v
```

**Expected:** `Ran 14 tests … OK`.

## 10. Rebuilding the S3 analysis (read-only towards S1/S2)

```powershell
& $PY -I -B tools\s3_build.py analyze      # register, crosswalk, quantity reconciliation
& $PY -I -B tools\s3_build.py predicates   # static check against Agent 1 predicates
& $PY -I -B tools\s3_build.py manifest
& $PY -I -B tools\s3_build.py package
```

`s3_build.py copy` is used only once, inside the original `PMI_Architectural_Validation/` tree. It needs the sibling originals.

## 11. Known limitations

- **Official Speckle viewer:**
  - no programmatic control through documented APIs;
  - selection identity is UNVERIFIED (`S3_Viewer_Verification_Protocol.md`);
  - no embed or share link (it would break workspace privacy).
- **S2 mouse click selection** has not been exercised by a human yet (protocol part B).
- **EXPRESS-rule IFC validation was not run:** it needs `pytest`, which is not in the accepted environment.
- **IFC prototypes:**
  - GlobalIds are DERIVED;
  - storey GlobalIds change between V1 and V2;
  - header `FILE_NAME` is `/dev/null`;
  - `PredefinedType` is unset.
- **As they stand, the prototypes fail Agent 1's qualification:** two storeys, CR06 material name and overlapping solids (GAP-01 to GAP-03).
- **Grasshopper round trip is not tested.** It is deferred until the transfer and viewer verification are complete.
- **Scheduling:** none of this data is authorized for scheduling execution.
