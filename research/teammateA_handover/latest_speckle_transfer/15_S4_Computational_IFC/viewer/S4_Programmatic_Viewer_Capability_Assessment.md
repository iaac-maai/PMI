# S4: Programmatic Speckle viewer capability assessment

**Re-investigated 2026-11-29** against the current Speckle docs. Pages read:
- `developers/viewer`
- `developers/viewer/loading-bundles`
- `developers/viewer/viewer-api`
- `…/extensions/selection-extension-api`
- `…/extensions/filtering-extension-api`
- `3d-viewer/sharing`
- `3d-viewer/introduction`
- `llms.txt` index

The S2 limitations were **re-checked, not assumed**. Nothing in this document was tested against the live official viewer.

## Findings (with doc quotes)

| Capability | Documented support | Constraint for PMI (workspace-only privacy, no token in the browser) |
|---|---|---|
| Load explicit V1/V2 bundle versions in `@speckle/viewer` | "the published Viewer 2 package has no bundle loader and a bundle version renders nothing" | **Blocked with the published package** |
| Bundle route | Sample "bridge" code, "not a package … not supported the way a release is", pinned `@speckle/viewer@2.31.14` / `objectloader2@2.31.14`, "verified … as of October 2026" | Unsupported sample code plus a JS build |
| Authentication of the bridge | `loadBundleVersion({ tree, ref, token, project })`. Browser session use: "Not from another origin." Use a token | **Puts a token in the browser**, which is not allowed |
| Token-free alternative | The API index lists "List a Version's Bundle Files", which returns presigned GET URLs valid for one hour | **Not documented as a viewer route.** Presigned URLs are bearer links for 1 h. Possible future design: the local server fetches the bundle server-side and the bridge reads from 127.0.0.1. **Not implemented; would need review** |
| Object identity | "The object's identity is applicationId … the ids the viewer hands you in selection events … are applicationId values" (bridge sets `id = applicationId`) | Consistent with the S1 crosswalk, but **only through the bridge**. It is not proof of what the web app displays |
| Selection | `SelectionExtension.selectObjects(ids, multiSelect=false)`, `unselectObjects(ids?)`, `getSelectedObjects()`; automatic binding to `ViewerEvent.ObjectClicked` | Available only once a version can be loaded (blocked above) |
| Highlight / isolate / reset | `FilteringExtension.isolateObjects(ids, stateKey, includeDescendants=true, ghost=true)`, `unIsolateObjects(…)`, `hideObjects`, `showObjects`, `setUserObjectColors`, `resetFilters()` | Same |
| Selection events | `viewer.on(ViewerEvent.ObjectClicked, …)` with `hits[].node`; `FilteringStateSet`. **No dedicated "selection changed" event documented** | Same |
| Web-app embed | "Every share link and embed is a share token"; a share link allows viewing "without signing in"; the embed "shows the 3D scene only. The model tree, Filters, selection details, and toolbar do not appear" | **Not allowed**: anonymous access |
| Embed control (URL selection / postMessage) | NOT DOCUMENTED | n/a |
| Web-app URL parameters for version | Not in the pages read. In practice, S1/S2 links of the form `…/models/a23d927f70@<versionId>` open the version (used manually in S1); this is not documented as a stable API | Manual use only |
| Web-app selection panel content (does it show applicationId?) | NOT DOCUMENTED ("shows properties for the current pick") | **Must be observed manually** (protocol) |

## Decision

1. **Official Speckle viewer:**
   - **manual verification only** (`S4_Viewer_Verification_Protocol.md`);
   - **no programmatic control is claimed**;
   - no embed or share link was created; project visibility is unchanged.
2. **Equivalent interaction is implemented in PMI's own renderer** (`app/`, derived from S2):
   - It draws the Speckle display meshes retrieved server-side with `receive3`. The token never reaches the browser.
   - **Supported:** programmatic and mouse selection, multi-selection, highlight, isolate, reset, selection events, and V1/V2 switching.
   - Meshes are keyed by `application_id`; the key equals the S1/S3 crosswalk, and the S4 automated tests check this.
3. **Possible future official-viewer route**, not for 3 December, and only if Chloe approves the security review:
   - the local server proxies the presigned bundle files;
   - the pinned bridge sample renders them on 127.0.0.1;
   - `selectObjects` / `isolateObjects` take `application_id`.
   - **Risks:** unsupported sample code, a JS build chain, presigned-URL handling.

## Terminology used in every S4 report

| Term | Meaning |
|---|---|
| **Official Speckle viewer** | app.speckle.systems web app. Manual evidence only |
| **PMI renderer** | the S4 app's three.js view of Speckle-derived display meshes. Not the Speckle viewer |
| **Manually verified** | a person observed it, with a screenshot |
| **Programmatically verified** | an automated test asserted it |
