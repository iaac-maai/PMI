# S2 Task 1: Viewer-selection verification

## A. Manual evidence in the official Speckle viewer: PENDING

The S2 brief refers to "manual viewer evidence supplied by the user", but **none was included**. The S1 five-step protocol (`12_S1…/handover/S1_Nandini_Handover.md` §10) therefore remains **NOT VERIFIED**.

When the evidence arrives (screenshots or notes of the selection panel for C01, B01, S01 in V1 and V2), it will be checked against these expected values:

| Element | Speckle `application_id` = Rhino GUID | Expected panel (V1 → V2) |
|---|---|---|
| C01 | `7427a242-f154-4284-9cd4-147df7dec293` | `PMI_SECTION` 400x400 → 500x500; volume 0.56 → 0.875 |
| B01 | `3dedb356-14e3-482b-b9dd-dbaf7dcbcad0` | 300x500, volume 0.9 in both |
| S01 | `7e85c97e-ffbd-4ffa-8995-2552ccf77080` | 200 mm, volume 8.192 in both |

The full table for all nine elements is `12_S1…/handover/S1_Element_Identity_Crosswalk.csv`.

## B. Programmatic selection: what the supported Speckle APIs allow (official docs, read 2026-11-26)

| Route | Finding | Consequence |
|---|---|---|
| `@speckle/viewer` (published Viewer 2) | "the published Viewer 2 package has no bundle loader and a bundle version renders nothing" ([viewer](https://docs.speckle.systems/developers/viewer)). A bundle path exists only as **sample code** ("not a package") with pinned `@speckle/viewer` / `objectloader2` 2.31.14 ([loading bundles](https://docs.speckle.systems/developers/viewer/loading-bundles)). | Not used for 3 December. It needs a JS build and a browser-side token. |
| Bundle object identity in the viewer | "The object's identity is applicationId"; the sample bridge sets `id = applicationId`. | Consistent with S1: selection keys = `application_id` = Rhino GUID. |
| SelectionExtension / FilteringExtension methods | **Not documented** on the pages read. | No programmatic selection was claimed or tested. |
| Web-app embed | Embeds show "the 3D scene only… model tree, Filters, selection details, and toolbar do not appear". Every embed is a share token: "Anyone with this link can view the model without signing in" ([sharing](https://docs.speckle.systems/3d-viewer/sharing)). No postMessage or URL selection API is documented. | **Not created.** A share link would remove the workspace-only privacy, and the embed offers no external selection. |
| URL parameters / diff | Not documented; "The viewer has no dedicated diff view" ([intro](https://docs.speckle.systems/3d-viewer/introduction)). | The prototype computes the revision classification itself. |

## C. What was tested programmatically (PMI prototype viewer)

The S2 prototype renders the Speckle display meshes retrieved with `receive3` and keys every mesh by `application_id`, carrying the PMI ID.

| Test | Result |
|---|---|
| Headless Chrome render of the page (SwiftShader WebGL) | **PASS:** 9 meshes drawn and coloured DIRECT/INDIRECT/UNCHANGED; table and totals correct (screenshot inspected) |
| Mesh ↔ table ↔ properties use the same key (`application_id` → `pmi_element_id`) | **PASS** (automated dataset tests) |
| Click selection in the 3D view | **Implemented; not exercised automatically** (headless screenshot cannot click). Check by hand before the demo. |
| Official Speckle viewer selection driven from PMI | **NOT POSSIBLE** with documented APIs (section B). Not claimed. |
