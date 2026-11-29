# S2: Interactive Speckle-to-PMI demonstration

A working localhost prototype for the 3 December review. It shows the live Rhino → Speckle → PMI connection and the V1 → V2 revision on the controlled test frame:
- Speckle project `ee5d87be2f`, model `a23d927f70`;
- V1 `dc8f18a010`, V2 `42e005c4d4`.

## Run it (about 30 seconds)

```
cd PMI_Architectural_Validation\13_S2_Interactive_Demo
C:\Users\ahmed\.venvs\pmi-speckle-s1\Scripts\python.exe -I -B src\s2_server.py
```

Open http://127.0.0.1:8765/ in Chrome or Edge.

- **Starts offline:** the page opens on the **CACHED DEMONSTRATION SNAPSHOT** (`data/cache`), so it works without network or Speckle access.
- **Refresh live from Speckle:** the local server calls `operations.receive3` with the two explicit version IDs, using the Rhino connector's signed-in account. The banner turns green and reads **LIVE API RETRIEVAL** with the retrieval time. If the live call fails, the page keeps the previous data and says so.
- **Token handling:** the token stays inside the Python process. The server binds to 127.0.0.1 only.

## What the screen shows

| Area | Content |
|---|---|
| Header | Version selector V1/V2 (explicit IDs), V1 column outline overlay, live refresh, "Open version in Speckle" (needs Speckle sign-in) |
| Source bar | Cached vs live, retrieval time, method, version ID, bundle reference, inventory SHA-256 |
| 3D view | Display meshes retrieved from Speckle, coloured by revision: **red** direct (C01–C04), **amber** indirect (B01–B04), **green** unchanged (S01), **grey** V1 baseline. Click to select. |
| Table | 9 elements: class, section, revision, gross, net, Δ gross and Δ net vs V1, totals |
| Properties | IDs (PMI, Speckle `application_id`, Rhino GUID, version reference), storey, section, material, gross, mesh and net volume, with the provenance of each value |
| Engineering | Nandini's configuration: `NOT_RECEIVED` until `data/engineering/nandini_configuration.json` exists; then its identifiers are validated. Always displayed as HYPOTHETICAL / NOT APPROVED. |
| Boundary | Scheduling NOT AUTHORIZED; the net rule SLAB > COLUMN > BEAM is a PMI convention |

**Rendering note.** The 3D view is a PMI viewer (three.js 0.170.0, vendored with SHA-256) drawing the Speckle display meshes. It is **not** the Speckle web viewer. See `S2_Viewer_Selection_Results.md` for why.

## Reproduce

```
set PY=C:\Users\ahmed\.venvs\pmi-speckle-s1\Scripts\python.exe
%PY% -I -B src\s2_data.py build-cache                  :: live receive3 of V1+V2 -> data\cache (rebuilds the snapshot)
%PY% -I -B -W ignore -m unittest discover -s tests -v  :: 14 tests
```

- **Environment:** CPython 3.12.14, specklepy 2026.9.3 [bundle], `C:\Users\ahmed\.venvs\pmi-speckle-s1`.
- **Shared code:** S2 imports the S1 modules `s1_retrieve` and `s1_speckle_to_pmi` read-only. Their output is redirected into S2, so S1 evidence is never written.

## Layout

```
src/        s2_server.py (HTTP + live refresh), s2_data.py (retrieval + dataset), s2_engineering.py (Task 4 validation)
web/        index.html, app.js, style.css, vendor/three-0.170.0 (+ SHA256SUMS)
data/cache  snapshot: raw bundle files, inventories, display geometry, demo_dataset.json
data/live   written only by "Refresh live from Speckle"
grasshopper/ Task 3 probe script and results
tests/      test_s2.py
```
