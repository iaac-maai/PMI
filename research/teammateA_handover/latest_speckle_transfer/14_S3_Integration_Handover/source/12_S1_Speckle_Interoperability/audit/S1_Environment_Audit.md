# S1 Task 1: Environment and technical audit (2026-11-26)

## Installed software

| Component | Status | Version / evidence |
|---|---|---|
| Rhino | Installed | Rhino 8, 8.36.26296.17001 (`C:\Program Files\Rhino 8`); RhinoCode CLI present |
| Grasshopper | Installed with Rhino 8 | Same build; no third-party Grasshopper libraries |
| Revit | Installed | Autodesk Revit 2027, 27.4.0.31 (build 20261102_1315) |
| Speckle connectors (Rhino, Grasshopper, Revit) | **Not installed** | No Speckle entries in the uninstall registry, Revit add-in folders or Rhino packages |
| Speckle Desktop Services | **Not installed** | Not needed by current connectors (deprecated sign-in path) |
| Speckle local accounts | **None** | No `%APPDATA%\Speckle` folder; `get_local_accounts()` returns 0 |
| Python (existing) | Present | Anaconda CPython 3.12.4; PMI ai `.venv` 3.12.4 |
| specklepy (existing) | Not installed | n/a |
| IfcOpenShell (existing) | Present | 0.9.0.post1 |

## Isolated prototype environment

- **Location:** `C:\Users\ahmed\.venvs\pmi-speckle-s1`. It sits outside OneDrive to avoid syncing about 40 packages.
- **Interpreter:** uv-managed CPython 3.12.14. Not Anaconda: OR-Tools crashed under Anaconda in A5.
- **Packages:**
  - `specklepy[bundle]==2026.9.3`, the latest stable release on PyPI (requires Python ≥ 3.11; extras `bundle` and `speckleifc`);
  - pyarrow 26.0.1;
  - `ifcopenshell==0.9.0.post1`, matching A1–A6.
- **Lock file:** `audit/requirements-lock.txt`.
- **API check:** `operations.receive3(account, project_id, model_id, version_id, *, include_geometry=True, mark_received=True) -> Model` and `operations.send3(account, project_id, model_id, builder, options=None)` are both present.

## Speckle representations (from official documentation)

| Representation | Produced by | How to recognise it | Supported receive |
|---|---|---|---|
| **Bundle** (2026.9 data model) | 2026.9 connectors, file uploads, cloud syncs | `version.referencedObject = bundle.<projectId>.<modelId>.<versionId>` | `operations.receive3(...)` returns a `Model`: a flat `objects` list, path-keyed properties, relations `level`/`host`/`collection`. `application_id` is the only identity. |
| **Object graph** (legacy) | Connectors 2026.8 or earlier (the deprecated 2026.8 connector still publishes it) | 32-hex content-hash `referencedObject` | `operations.receive(obj_id, transport)` returns a `Base` tree. On a bundle version it gives only a best-effort projection, which is not to be relied on. |

- **Format is per version.** It is fixed when the version is created, and both formats can coexist in one model. The retrieval script must check `referencedObject` on each version rather than assume the format.
- **Connector upgrade window:** closed on 10 November 2026. Connectors from 2026.8 or earlier are not guaranteed to work against current servers. Newly installed connectors should therefore be 2026.9 and produce bundles. This will be confirmed from the actual `referencedObject` after publishing.
- **Not documented:** connector-specific version numbers for Rhino, Grasshopper and Revit, and whether object identifiers stay stable across versions. These will be measured, not assumed.

## Authentication policy

- **Preferred:** the account stored by the Rhino connector after browser sign-in, loaded with `get_default_account()`. No token appears in code, reports or environment files.
- **Fallback for headless use:** a personal access token in the `SPECKLE_TOKEN` environment variable for the current session only. It is never written to disk in the project.

## Sources

- [Migrate a specklepy script to 2026.9](https://docs.speckle.systems/next/developers/sdks/python/breaking-changes)
- [API reference / data formats](https://docs.speckle.systems/next/developers/api/introduction)
- [specklepy operations](https://docs.speckle.systems/developers/sdks/python/api-reference/operations)
- [Data model migration](https://docs.speckle.systems/developers/migration/data-model-migration.md)
- [Python authentication](https://docs.speckle.systems/developers/sdks/python/getting-started/authentication.md)
- [Installing connectors](https://docs.speckle.systems/connectors/installation)
- [Speckle for Rhino](https://docs.speckle.systems/connectors/rhino/rhino)
- [specklepy on PyPI](https://pypi.org/project/specklepy/)
