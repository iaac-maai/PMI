# S2 Task 3: Grasshopper interoperability results

**Status: BLOCKED. Not tested. No Grasshopper data was published.**

## What was verified

| Item | Result |
|---|---|
| Connector installed | `Speckle.Connectors.Grasshopper8.gha` **2026.9.6**, shipped with `Speckle.Connectors.Rhino8.rhp` 2026.9.6 in `%APPDATA%\McNeel\Rhinoceros\8.0\Plug-ins\Speckle.Connectors.Rhino8 (2153799A-…)\` (file version read from the binaries) |
| Component inventory (`grasshopper/s2_gh_probe.py`) | **Not obtained.** The script was run in a *separate* headless Rhino 8 instance (`/runscript`) so that your open Rhino session was not touched. That instance stopped on a modal **"Rhino 8 – Load Plug-In"** dialog and never reached Grasshopper. No output was written. |
| Accepted Rhino V1/V2 history | **Untouched.** No model was created and nothing was published from Grasshopper. |

## Why the test cannot be completed unattended

Grasshopper must be loaded in an interactive Rhino session. Publishing from Grasshopper also needs a manual trigger on the Speckle publish component. Neither can be done reliably from the command line on this machine.

## Protocol to complete it (about 15 minutes, in your Rhino session)

1. In Rhino, run `_-RunPythonScript "<S2>\grasshopper\s2_gh_probe.py"`. It writes `grasshopper/gh_speckle_components.json` (component names, GUIDs, inputs and outputs). With that file I can build the test definition against the real component interface instead of guessing it.
2. Create a **separate** model in project `ee5d87be2f`, e.g. `PMI-Speckle-GH-Test-01`. Do **not** use model `a23d927f70`.
3. In Grasshopper, make the same nine boxes from `12_S1…/model/PMI-Speckle-Structural-Test-01_definition.json` (V1 sections). Attach `PMI_ID`, `PMI_CLASS`, `PMI_STOREY`, `PMI_SECTION`, `PMI_MATERIAL` as Speckle properties, and publish V1 to the GH test model. Change the four columns to 500 × 500 and publish V2.
4. I then retrieve both GH versions by explicit ID, using the same S1 retrieval and normalisation, and compare against Rhino.

What will be tested:
- geometry and units;
- custom metadata;
- connector volume versus the reference (14.032 / 15.292 m³ gross);
- `application_id` behaviour across V1 → V2.

## Expected identity limitation (to be measured, not assumed)

- In the Rhino route, `application_id` = the Rhino object GUID, which stays stable because the objects are edited in place.
- Grasshopper geometry has **no persistent document object**. Whatever `application_id` the connector assigns may be regenerated on each solve or publish.
- Rhino GUIDs and Grasshopper identifiers are **not equivalent**. Cross-application identity must rely on the custom `PMI_ID`, which is CUSTOM_METADATA, not on Speckle identity.

## Action needed from you

There is a stray headless Rhino instance (**PID 25752**, a window titled "Rhino 8 Load Plug-In") from the probe attempt. Please close that dialog, or end that Rhino process in Task Manager. My attempt to close it was blocked by the permission policy. Your own session (PID 7960, `PMI-Speckle-Structural-Test-01_V1` / V2) is unaffected.
