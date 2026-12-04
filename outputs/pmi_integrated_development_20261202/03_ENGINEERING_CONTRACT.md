# S4 engineering evidence contract

**Status: DEVELOPER TESTED, awaiting Claude and Nandini review.** Read-only evidence for hypothetical Option A compatibility. Real-project eligibility is false. D13 is active and all 88 engineering approvals remain pending.

- [Engineering evidence JSON](engineering/evidence.json), [JSON Schema](engineering/engineering.schema.json) and [builder](engineering/build.py)

The builder hashes both registered IFC sources and Ahmed R2 copies. It pins the identity crosswalk, V5 workbook, Decision Log V7, R1 rev2, R2, DRAFT2, intake, prior graph, contact and face registers and developer receipts. It reruns the reviewed merge in memory with the 24 explicit supersession addresses and requires exact equality with the preserved merged document and ledger. Each revision has nine rows. The IFC and PMI application identities are stable across the two revisions.

| Quantity | V1 | V2 | Source and classification |
|---|---:|---:|---|
| Overlap-resolved computational net concrete | 12.320 m³ | 13.510 m³ | Registered IFC NetVolume and stored mesh-volume receipt, calculated |
| Staged F-B formed area | 80.00 m² | 85.75 m² | V5 formed area components and face-register recheck, hypothetical |
| Reinforcement mass | 990.097 kg | 1007.143 kg | Synthetic V5 BOQ and arithmetic receipt, synthetic |

Element IFC QTO reconciles to the stored geometry-derived package volume. The formed-area basis sums F-B standard area, staged column panel and bundled temporary stop-end where applicable. Independent developer arithmetic receipts corroborate the formed-area and synthetic reinforcement totals. Geometry was not regenerated. The volume uses the documented hypothetical overlap allocation.

The pending workforce declaration is one complete HYP-FORM crew of two encofradores and one peon especial, with one job at a time under the trade-parallel method. The evidence reports the catalogue effort of 9/50 person-hour/m² separately from the 20/3 m²/crew-hour rate, the 3/20 crew-hour/m² full-attendance duration per unit, and the 9/20 attended person-hour/m². These dimensional quantities do not establish an element/package duration. Equipment hours and strength release remain unqualified.

## View contract

Top-level `schema_version` is `pmi-s4-engineering-evidence-v1`. Envelope fields include project ID `s4`, `evidence_version` as canonical merged addendum hash and `source_inputs` with paths and SHA-256 values. Bind a selected model to `versions.V1.source_sha256` or `versions.V2.source_sha256` before using its engineering view. External uploads need their own provenance.

| Path | Intended display |
|---|---|
| `versions.<revision>.elements[]` | Exact GlobalId, PMI element and application IDs, IFC class, storey and recorded representation, authored material designation, dimensional quantities and source references |
| `elements[].activity_package` | Existing untimed package ID and activity associations. Durations are null and schedulable is false. |
| `elements[].contact_interfaces`, `elements[].dependency_declarations` | Join to the same-version physical contact register or isolated typed dependency preview. |
| `elements[].resource_requirements`, `elements[].missing_inputs` | Show unresolved resource qualification, declared stop-end owner where applicable, applicable holds and shared unresolved concrete fields. |
| `versions.<revision>.workforce`, `workforce_arithmetic`, `source_resource_register` | Hypothetical crew declaration, dimension-specific effort factors and original resource declarations |
| `revision_impact_register` | Match V1 and V2 by stable PMI identity. Show quantity deltas, changed channels, incidence count changes and corresponding qualification rechecks. |
| `versions.<revision>.readiness` | Available geometry and quantities for preview. Production graph, inspection, strength release, resource, cost and authorization gates stay blocked. |
| `nandini_unresolved_input_register`, `versions.<revision>.missing_input_register` | Preserved Nandini register and current merged contract diagnostics. Source registers may differ in blocker granularity. |

Example selection from the repository root:

```powershell
$evidence = Get-Content -Raw 'outputs/pmi_integrated_development_20261202/engineering/evidence.json' | ConvertFrom-Json
$evidence.versions.V2.elements | Where-Object pmi_element_id -eq C01
$evidence.revision_impact_register.C01
```

Rebuild into a fresh directory:

```powershell
$scratch = Join-Path $env:TEMP ('pmi-s4-engineering-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $scratch | Out-Null
& ./.venv/Scripts/python.exe -I -B outputs/pmi_integrated_development_20261202/engineering/build.py --output $scratch
& ./.venv/Scripts/python.exe -B -m unittest discover -s outputs/pmi_integrated_development_20261202/engineering -p test_engineering_candidate.py -v
```

The [shared tests](engineering/test_engineering_candidate.py) ran 14/14 with no skips. Source pins, deterministic export, JSON Schema validation, all 18 version-bound identity rows, units and aggregate reconciliation passed. Engineering evidence SHA-256 is `6f7ff406641d7156368dff21ce10442959a7e296adbdd4657b5b110124eb20c5`.
