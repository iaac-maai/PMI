# S4: Official Speckle viewer verification protocol (18 combinations, about 20 minutes)

**Status: NOT RUN.** This needs **your authenticated browser**. I cannot sign in or click in the official viewer, and I claim no programmatic control of it.

**Rules:**
- Use your own signed-in account.
- **Do not** create share links or embeds, change visibility, publish, or comment.

**Record sheet:** `S4_Viewer_Verification_Results.csv`. It has one row per combination, prefilled with the expected values.

**Evidence folder:** `viewer/evidence/`.

## Steps (for each version, then each of the 9 elements)

1. Open the version URL (from the CSV):
   - V1 https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@dc8f18a010
   - V2 https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@42e005c4d4
2. Check that the address bar ends in `@dc8f18a010` or `@42e005c4d4`, and that no "older version" banner offers a different version. Copy the version ID into `observed_url_version_id`.
3. Click the element once in the 3D view: C01, C02, C03, C04, B01, B02, B03, B04, S01. If needed, use the model tree path given in `expected_collection_path`.
4. In the selection/properties panel, record:
   - **`observed_name`**: the displayed name.
   - **`observed_properties`**: every `PMI_*` value shown. Compare against `expected_properties`.
   - **`observed_volume`**: if shown. Compare against `expected_volume_m3`.
   - **`observed_identifier_label` and `observed_identifier_verbatim`**: any identifier field the panel shows (e.g. "applicationId", "id"), with its label, copied **character for character**. If there is none, write `NOT_DISPLAYED`.
   - **`observed_highlighted_geometry`**: briefly describe what is highlighted. V1 column: one vertical 0.4 m prism from floor to slab top. V2 column: 0.5 m prism. Beam: horizontal member at the slab edge. Slab: plate.
   - **`observed_collection_path`**: the model-tree path.
5. Take one screenshot showing the address bar, the highlighted object and the properties panel. Save it as `viewer/evidence/<screenshot_file>` (e.g. `S4_OV_V2_C01.png`).
6. Fill `result`:

| Result | When |
|---|---|
| **PASS_IDENTITY_VERIFIED** | The name and properties match, **and** an identifier is displayed that equals `expected_application_id`. Also copy it into `viewer_object_id_verified` |
| **PASS_PROPERTIES_ONLY** | The name and properties match, but no identifier is displayed. `viewer_object_id_verified` stays empty, so the crosswalk keeps **UNVERIFIED** |
| **MISMATCH** | Anything differs. Describe it in the observed columns |
| **BLOCKED** | You could not open or select. Say why |

7. Fill in `tester` and `date_utc`.

**A matching PMI name is not proof of the internal viewer object identifier.** Only a displayed identifier equal to the crosswalk value counts.

## Expected values to watch

| Element | V1 | V2 |
|---|---|---|
| C01–C04 | `PMI_SECTION=400x400`, volume 0.56, `PMI_AUTHORED_VERSION=V1` | `500x500`, 0.875, `V2` |
| B01–B04 | `300x500`, 0.9 | unchanged; `PMI_AUTHORED_VERSION` stays **V1** (not edited) |
| S01 | `200 mm`, 8.192 | unchanged; stays **V1** |

The official viewer shows the **original Rhino geometry** (gross, overlapping). The computational IFC is **not** published to Speckle, and that would need authorization.

## Afterwards

```powershell
cd PMI_Architectural_Validation\15_S4_Computational_IFC
& $PY -I -B tools\s4_reports.py        # copies verified identifiers into reports/S4_Identity_Crosswalk.csv
& $PY -I -B tools\s4_package.py manifest
& $PY -I -B tools\s4_package.py zip
```

## PMI renderer (S4 app): manual mouse test (about 3 minutes)

The automated tests cover selection by API and by table. Mouse picking in WebGL needs a person.
1. Start the app (`S4_Launch_Instructions.md`) and open http://127.0.0.1:8766/.
2. In V1 and in V2, click C01, B01 and S01. Each must highlight, select its table row, and show its application ID in the panel. Compare with the CSV.
3. Ctrl+click C02 to multi-select. **Isolate** must leave only C01 and C02 visible. **Reset** must restore all nine and clear the selection.
4. Save `viewer/evidence/S4_PMI_renderer_V2_isolate.png`.
5. Add a row `PMI-MOUSE-1` to the CSV with `viewer = pmi_renderer` and the result.
