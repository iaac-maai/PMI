# S1: Speckle interoperability handover for Nandini

**Model:** PMI-Speckle-Structural-Test-01. This is a hypothetical research model: **not** a structural design and **not** engineering-approved.
**Authored in:** Rhino 8.36. **Published by:** Speckle for Rhino + Grasshopper 2026.9.6. **Retrieved with:** specklepy 2026.9.3 (`operations.receive3`), using explicit version IDs.

## 1. Live model

| | V1 (baseline) | V2 (columns 500 × 500) |
|---|---|---|
| Version ID | `dc8f18a010` | `42e005c4d4` |
| Published (UTC) | 2026-11-26 13:22:22 | 2026-11-26 14:06:26 |
| Reference | `bundle.ee5d87be2f.a23d927f70.dc8f18a010` | `bundle.ee5d87be2f.a23d927f70.42e005c4d4` |
| Viewer | https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@dc8f18a010 | https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@42e005c4d4 |
| Source `.3dm` SHA-256 | `3f28fccf…d18d` (read-only, frozen) | `d8f635d3…6633` |

- **Server:** `https://app.speckle.systems`
- **Workspace:** TestPMI (`85ec7d4191`)
- **Project:** IAAC RESEARCH STUDIO TRIAL (`ee5d87be2f`)
- **Model:** `a23d927f70`; all versions at https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70
- **Access:** workspace visibility only. You and Chloe are workspace members; Chloe is the project owner. Anonymous API requests and bundle downloads are refused (401). **Please confirm that you can open both links with your own account.** That has not been tested from your side.
- **Format:** both versions use the 2026.9 **bundle** format, not the legacy object graph.

## 2. Files in this folder

| File | Content |
|---|---|
| `S1_Live_Speckle_Model_Manifest.json` | IDs, links, access, connector, raw bundle file hashes, source hashes. No credentials. |
| `S1_Element_Identity_Crosswalk.csv` | PMI ID ↔ Rhino GUID ↔ Speckle `application_id` ↔ version-specific reference, V1 and V2 |
| `S1_Element_Property_Mapping.csv` | 28 fields × 9 elements × 2 versions, each classified PRESERVED / TRANSFORMED / MISSING / DERIVED / CUSTOM_METADATA / NOT_APPLICABLE / UNVERIFIED |
| `S1_V1_V2_Comparison.csv` | Actual retrieved changes, with geometry, metadata and serialization kept separate |
| `S1_Quantity_Reconciliation.csv` | Reference vs Rhino vs Speckle (connector and mesh) vs derived net vs your totals |
| `S1_Engineering_Configuration.json` | Geometry, material, conventions, overlap verification, missing inputs. **HYPOTHETICAL, NOT_APPROVED.** |
| `S1_A6_Compatibility_Assessment.csv` | Which A6 adapter parts carry over to the Speckle route |

## 3. Identity

| Identifier | Stable from V1 to V2? | Notes |
|---|---|---|
| PMI ID (C01–C04, B01–B04, S01) | **Yes**, 9/9 | Rhino user text `PMI_ID`, which is custom metadata, plus the object name |
| Rhino object GUID | **Yes**, 9/9 | The V2 columns were edited in place with `doc.Objects.Replace`; no delete and recreate |
| Speckle `application_id` | **Yes**, 9/9 | Equals the Rhino GUID; it is the only identity a bundle object has |
| Version-specific reference `<version>:<application_id>` | No, by design | Use it to cite a specific version |
| Object ID inside the embedded `.3dm` | **No**, 9/9 regenerated | Created fresh by the connector on every publish; never use it as identity |
| IFC GlobalId | Not applicable | Not present in the Rhino/Speckle route and not fabricated |

## 4. What changed between V1 and V2 (as retrieved)

| Elements | Geometry | Custom metadata | Serialization | Net volume | PMI status |
|---|---|---|---|---|---|
| C01–C04 | Changed: 0.4 → 0.5 m section, same centres, z 0–3.5 | `PMI_SECTION` 400x400 → 500x500; `PMI_AUTHORED_VERSION` V1 → V2 | Changed | +0.3065 m³ each | DIRECT |
| B01–B04 | Unchanged | Unchanged | **Changed** (embedded `.3dm` regenerated) | −0.009 m³ each (wider columns) | INDIRECT |
| S01 | Unchanged | Unchanged | **Changed** (same reason) | 0 | UNCHANGED |

There are no added, removed or unresolved elements. A byte-level comparison would wrongly flag all 9 elements as changed, so change detection must use geometry fingerprints, not raw bytes.

## 5. Quantities (m³)

| Version | Reference gross | Rhino Brep | Speckle connector | Speckle display mesh | Derived net from Speckle | Your gross / net |
|---|---:|---:|---:|---:|---:|---:|
| V1 | 14.032 | 14.032 | 14.032 | 14.0320006 | 12.320 | 14.032 / 12.320 |
| V2 | 15.292 | 15.292 | 15.292 | 15.2920027 | 13.510 | 15.292 / 13.510 |

All 18 element rows and both totals are **RECONCILED**. The exact methods agree to about 10⁻¹² m³. Every display mesh is closed and consistently oriented (Euler characteristic 2), and mesh volumes are within 3×10⁻⁶ m³ of the reference, consistent with single-precision vertex storage.

Per element (gross / net): columns V1 0.560 / 0.528, V2 0.875 / 0.8345; beams 0.900 / 0.504 → 0.495; slab 8.192 / 8.192.

Volume provenance:
- **Gross:** DERIVED by the connector from the Brep.
- **Mesh:** DERIVED by the PMI audit.
- **Net:** DERIVED by PMI from the retrieved solids using the hypothetical allocation rule.

Rhino has no authored quantity takeoff, so authored quantities are NOT_APPLICABLE.

## 6. Overlap convention: confirmed against source and retrieved geometry

- **Columns** run z = 0.0 → 3.5 m, through the slab to its top face. Confirmed in V1 and V2.
- **Beams** run z = 3.0 → 3.5 m and are 6.0 m long, column centre to column centre. Confirmed.
- **Slab** runs z = 3.3 → 3.5 m, with plan [−0.2, 6.2]², flush with the V1 column outer faces. In V2 the 500 × 500 columns stand 0.05 m outside the slab edge. Confirmed.
- **Intersections:** slab ∩ column, slab ∩ beam, column ∩ beam, and beam ∩ beam (only inside the column cores). There are 20 pairwise intersections per version (`reference/S1_Reference_Intersections.csv`).
- **Net allocation priority:** **SLAB > COLUMN > BEAM**. It is stated in the model definition and implemented identically in the reference register and the Speckle normalisation.

**This convention is a hypothetical PMI choice. It is not engineering-approved, and it is not claimed to reproduce Revit join behaviour.**

## 7. What Speckle preserves and what it doesn't (Rhino → bundle)

- **PRESERVED:**
  - Rhino GUID (as `application_id`);
  - object name;
  - the Brep (embedded `.3dm`, closed, 6 faces);
  - world coordinates (no transforms);
  - units (m);
  - layer path (as the collection path).
- **CUSTOM_METADATA** (carried only because PMI added it as Rhino user text):
  - PMI ID, structural class, storey, section, material designation C30/37, model, status.
- **TRANSFORMED:** the Rhino object material "Concrete C30/37" ends up on the display geometry; the element's own material field is empty.
- **DERIVED:** the display mesh, plus connector `area` and `volume`.
- **MISSING:** a native storey or level (the bundle's `levels` list is empty) and any native structural class (`speckle_type` is the generic `Objects.Geometry.BrepX`).
- **NOT_APPLICABLE:** IFC GlobalId; authored quantities.

## 8. Speckle → PMI mapping and A6

- **Mapping:** `normalized/S1_PMI_Normalized_<version>.json` (`scripts/s1_speckle_to_pmi.py`) carries for each element:
  - platform, project, model and version IDs;
  - PMI ID and source `application_id`, plus the version-specific reference;
  - class and storey, each with its provenance;
  - geometry and quantity provenance;
  - material;
  - the proposed package `S1-WP-<storey>-<class>-Z01` (PROPOSED_NOT_APPROVED);
  - revision status;
  - missing engineering inputs.

  It is marked `NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION`.
- **A6:**
  - **Reusable:** the fingerprinting, hashing, authorisation guard, revision-status idea and sidecar pattern.
  - **Coupled to IFC or the A3 files:** the input loader, the A5 field matrix and four transformers (IFC hash, IFC class, storey GlobalId, element GlobalIds).
  - **Not available on the Speckle route:** the crosswalk to the scheduler's own candidate packages. The scheduler only builds those from an IFC import, and running it on new inputs is Chloe's decision (A6.1 OD-C08).

## 9. Optional IFC conversion investigation

- specklepy has **no** Speckle → IFC exporter. The bundled `speckleifc` converts IFC → Speckle only. Rhino 8 has no native IFC export plug-in installed.
- **Prototype:** `scripts/s1_ifc_prototype.py` builds IFC4 from the retrieved data with IfcOpenShell 0.9.0.post1, as IfcColumn, IfcBeam and IfcSlab extrusions with material C30/37.
- **Results:**
  - 0 schema errors in V1 and V2;
  - IfcOpenShell geometry volumes equal the gross volumes (2×10⁻¹⁴ m³);
  - byte-reproducible across processes;
  - element GlobalIds are stable from V1 to V2.
- **GlobalIds in this route are DERIVED** from the Speckle `application_id` and labelled as such in `PMI_Speckle_Source.GlobalIdProvenance`. They are not source GlobalIds, and they are never mixed into the direct Speckle route.
- The prototype files are **not** canonical and were **not** given to the scheduler.

## 10. Viewer-selection tests: manual protocol (INCOMPLETE)

This session has no signed-in browser, so these tests were **not run**. Done:
- an anonymous privacy check (API 401, bundle files 401);
- viewer links generated from the actual IDs.

Please run these and note pass/fail:

1. Open the V1 link. Click C01: the selection should show name **C01** and properties `PMI_ID=C01`, `PMI_CLASS=COLUMN`, `PMI_SECTION=400x400`, `PMI_MATERIAL=C30/37`, `volume≈0.56`.
2. Repeat for B01 (`300x500`, volume 0.9) and S01 (`200 mm`, volume 8.192).
3. Open the V2 link. C01 should show `500x500` and volume 0.875; B01 should be unchanged.
4. Use the version history (or the viewer's version comparison, if it's offered) to check whether the viewer highlights only C01–C04, or also B01–B04 and S01 because of the serialization change.
5. Check whether the collection tree shows `PMI-Speckle-Structural-Test-01 › Level 00 › Columns` and `› Level 01 › Beams / Slab`.

## 11. Blockers and incomplete tests

| Item | Status |
|---|---|
| Your and Chloe's own access to both versions | **Not confirmed by you** (membership and visibility verified from my account only) |
| Viewer-selection tests | **Not run**: needs an interactive browser; protocol in section 10 |
| Revit connector route (Speckle → Revit → IFC) | **Not tested**: Revit connector not installed |
| Object-graph (legacy) receive path | **Not exercised**: both versions are bundles |
| Scheduler use of S1 data | **Not authorised** (fixture-only scope, no approvals, missing engineering inputs) |
| Engineering inputs (rebar, formwork, durations, crews, calendar, dependencies) | Missing; all values here are hypothetical |
| Rhino lock file `model/PMI-Speckle-Structural-Test-01_V1.3dm.rhl` | Created by Rhino while V1 was open; harmless; delete once Rhino is closed |
