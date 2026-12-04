# WP2 | Native IFC4 integration candidate

**Developer-tested, awaiting independent review.** The isolated [comparison worker](ifc/native_compare.py) accepts IFC2X3 or native IFC4 files in the same pair. It preserves the established IFC2X3 dispatch unchanged and returns the existing browser report shape. The upload host can invoke it with the same worker argument and exit-code contract. It exposes no scheduling path.

## CLI and frontend contract

The worker reads two local `.ifc` files, each limited to 12 MiB. It takes the original path, the revised path and optional `--names <original filename> <revised filename>`. It returns JSON on stdout and exits 0 on success or 2 with an `error` field on a rejected input. A native IFC4 upload retains `scope`, `real_project_eligible`, `gate`, `counts`, `channel_counts`, the original/revised receipt, case-sensitive GlobalId rows, original/revised property groups and optional diagnostics. `meshes.original` and `meshes.revised` map the exact GlobalId to world-space metre vertex triplets and zero-based faces. The removed category uses the original-side mesh. Unresolved geometry retains its row and diagnostics without requiring a mesh. The live worker identifies whether matching uses a shared IFC project GlobalId or the exact registered S4 byte pair. Connection and service context are owned by the integrated host.

Revisions associated through the exact S4 SHA pair have different exported `IfcProject.GlobalId` values. Their nine stable IFC element GlobalIds, application IDs and PMI element IDs match the pinned identity crosswalk. Other IFC4 pairs must share an IFC project GlobalId to compare through this candidate. This is a conservative association rule and does not infer a real-project identity from arbitrary files.

## Verified S4 source and observed changes

Both R2 IFC files in `research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc/` match the registered source fingerprints: `f142bef80476113fe75dba329df280b086e3d627e174397c38ac27fed7691109` (V1) and `bb97ad7012741bce0fb72627d82c0a6c989e6ae0a5c3831276b2d0da08319cbc` (V2). They declare IFC4, metre and cubic-metre units, two storeys and four columns, four beams and one slab each. The material association remains C30/37 concrete in the files. That material declaration does not qualify concrete specification or strength release.

| Evidence | V1 | V2 |
|---|---:|---:|
| IFC elements, crosswalk IDs and generated meshes | 9 | 9 |
| Geometry failures | 0 | 0 |
| Geometric contact register rows | 16 | 24 |
| Reported authored gross volume, m³ | 14.032 | 15.292 |
| Recomputed net computational solid volume, m³ | 12.320 | 13.510 |

The IFC quantity sets, recalculated mesh volumes and registered reconciliation agree per element within 1e-8 m³. All contact rows are reported as geometric contacts; they imply no construction support.

- Four columns progress from authored 400 × 400 mm to 500 × 500 mm sections. Computational volumes also reflect the overlap allocation and change from 0.528 to 0.8345 m³ each.
- Four beam bodies change from 0.504 to 0.495 m³ each while their authored gross volume remains 0.900 m³. The source reconciliation attributes the differences to computational trimming for overlap allocation, with unchanged authored section. The detector flags real body changes without treating them as independently authored changes.
- The slab remains 8.192 m³. The observed differences concern explicitly identified source version and prototype provenance, so it is classified metadata-only.

The [source evidence](ifc/evidence/s4_source_evidence.json) records per-element class, storey, application identity, material, raw representation type/items, authorized-scope source pins, exact source rows and totals. The [comparison export](ifc/evidence/s4_native_comparison.json) has 8 modified and 1 metadata-only with full meshes. Its bound-source rows also provide `s4_comparison_origin` labels. This extra provenance is derived from the verified S4 source reconciliation. Arbitrary live uploads keep the general body-change evidence.

## Tests and limitations

All 9 native worker tests passed with no skips. They cover native IFC4, unchanged IFC2X3 routing, unsupported or mixed schemas, unrelated projects, duplicate GlobalId, missing geometry, known provenance, material, STEP renumbering, opening addition/removal with a fixed box and a genuine 0.2 mm profile depth change. All 11 installed IFC2X3 reference tests passed with no skips, including the actual-byte self/reverse pair. The isolated candidate and these tests preserve the legacy and protected components.

The [pinned Ahmed IFC4 control export](ifc/evidence/ahmed_ifc4_controls_final.json) documents three paired observations. BASE_V1 → K10 produces an added opening, the modified host at 8.192 → 8.142 m³ and eight unchanged rows. K4a → K4b now gives nine metadata-only rows after explicitly identifying `PMI_Source.SpeckleVersionId` as provenance. BASE_V1 → K8 produces one S01 triangle-signature change and eight unchanged rows. The reported equivalent S01 body has an identical 8.192 m³ volume, so that one result remains uncertain. Different tessellations can change the fingerprint. Unknown property numbers still compare strictly. Complex IFC4 material set details are explicitly partial. Ahmed’s S1/S5 and legacy detector defects remain separate work.

### Reproduction

```powershell
& .\.venv\Scripts\python.exe -B -m unittest discover -s outputs/pmi_integrated_development_20261202/ifc -p test_native_compare.py -v
$env:PMI_IFC_DEMO_REAL_CONTROLS='1'
& .\.venv\Scripts\python.exe -B -m unittest discover -s outputs/dec03_ifc_upload_demo -p test_compare_ifc.py -v
& .\.venv\Scripts\python.exe -B outputs/pmi_integrated_development_20261202/ifc/s4_evidence.py --out outputs/pmi_integrated_development_20261202/ifc/evidence_rerun
& .\.venv\Scripts\python.exe -B outputs/pmi_integrated_development_20261202/ifc/ahmed_controls.py 'C:/Users/Chloe/Desktop/PMI_Ahmed_20261201/PMI_Defect_Reports_20261201.zip' --out outputs/pmi_integrated_development_20261202/ifc/evidence/ahmed_ifc4_controls_rerun.json
```

Independent review should verify the exact pins and upload path, compare browser mesh/row interaction with Claude's visual candidate, and evaluate equivalent encoding and quantity tolerance policy. This packet preserves D13 and all 88 pending engineering approvals. Working-tree integrity remains independently blocked by protected Stage 5.4c access.
