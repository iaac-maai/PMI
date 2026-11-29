# S4: Launch and reproduction instructions

Paths are relative to `15_S4_Computational_IFC/`. Commands are for Windows PowerShell.

## 1. Environments

```powershell
uv venv --python 3.12 $HOME\.venvs\pmi-speckle-s1                 # skip if it exists (same as S1-S3)
$PY = "$HOME\.venvs\pmi-speckle-s1\Scripts\python.exe"
uv pip install --python $PY -r requirements-s4-lock.txt            # specklepy 2026.9.3, ifcopenshell 0.9.0.post1, rhino3dm, pyarrow, numpy

# optional, only for EXPRESS-rule validation (kept separate from the accepted environment):
uv venv --python 3.12 $HOME\.venvs\pmi-s4-express
uv pip install --python $HOME\.venvs\pmi-s4-express\Scripts\python.exe -r requirements-s4-express-lock.txt
```

**Browser tests:** they use Microsoft Edge in headless mode (the default Windows install path) and are skipped if Edge is absent. No Node or JS build is needed; three.js 0.170.0 is vendored, with SHA-256.

**Speckle authentication:** only needed for **Refresh live from Speckle**.
- The account comes from the Speckle Rhino connector sign-in (`get_default_account()`).
- The token stays inside the Python server process. It is never written to disk or sent to the browser.
- Never put a token in a file or command.

## 2. Verify the package

```powershell
& $PY -I -B tools\s4_package.py verify
& $PY -I -B tools\s4_package.py verify --zip _transfer\PMI_S4_Computational_IFC_20261129.zip
```

## 3. Rebuild and re-verify everything (about 1 minute)

```powershell
& $PY -I -B tools\s4_run_all.py --express-python $HOME\.venvs\pmi-s4-express\Scripts\python.exe
```

It builds and validates the IFC, then the register, diagrams, reports and app tests. When the package sits inside the original `PMI_Architectural_Validation/` tree, it also runs read-only regressions of S1, S2 and S3.

Inputs are the accepted prototypes in `inputs/accepted_prototypes/`, which are hash-checked. **The build rewrites only `ifc/`, `reports/`, `nandini/`.** It never touches S1, S2 or S3.

**Individual steps:**

| Command | What it does |
|---|---|
| `tools\s4_geometry.py build` | Computational IFC4 V1/V2 |
| `tools\s4_validate.py --express-python …` | Independent validation |
| `tools\s4_faces.py` | Face and contact register |
| `tools\s4_diagrams.py` | Interface diagrams (SVG) |
| `tools\s4_reports.py` | Pairwise, reconciliation and crosswalk CSVs |

## 4. Start the S4 application

```powershell
cd app
& $PY -I -B src\s2_server.py                      # http://127.0.0.1:8766/  (S2 itself still runs on 8765)
```

**Open:** http://127.0.0.1:8766/ in Chrome or Edge. Deep link: `?v=V1&select=C01,B01`.

| Feature | How |
|---|---|
| V1/V2 switching | Header buttons; the explicit version IDs are shown |
| Cached vs live data | Starts on the CACHED snapshot; **Refresh live from Speckle** runs `receive3` with the explicit IDs |
| Selection, highlighting, multi-select | Click, or Ctrl+click for several, in the 3D view, table or Gantt |
| Isolate / Reset | Header buttons |
| Programmatic control | `window.PMI.select([...])`, `.isolate()`, `.reset()`, `.setVersion()`, `.selectActivities()`, `.setTime()`, `.on(fn)` |
| Schedule, Gantt, playback, comparison | Empty, with **"Schedule data not available — awaiting authorized PMI engine output."**, until Agent 1's output files are placed in `app/data/schedules/<V1|V2>/` (see the README there) |

**Rendering:** the 3D view is **PMI's renderer** of the Speckle display meshes (original Rhino geometry). It is **not the official Speckle viewer**.

**Test-only mode:** `--schedule-root tests\fixtures\synthetic_schedules`. It shows a red **SYNTHETIC TEST FIXTURE** banner and is **never** for demonstration.

## 5. Tests

```powershell
cd app; & $PY -I -B -W ignore -m unittest discover -s tests -v      # 26 tests: 14 inherited S2 + 12 S4 (incl. 2 headless-Edge self-tests)
```

## 6. Known limitations

- The official Speckle viewer: manual verification only (`viewer/S4_Viewer_Verification_Protocol.md`). Programmatic control is blocked by bundle support and token exposure.
- Mouse picking in the PMI renderer needs a short manual check. Selection by API and by table is tested automatically.
- V2 computational columns are non-convex. The current engine is expected to reject them (`reports/S4_Scheduler_Compatibility.md`).
- No schedule exists until Agent 1 runs the authorized engine.
