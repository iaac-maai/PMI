# STRIP productivity guidance (BCCA 05HED00001)

Status: guidance only. No S4 STRIP duration, cost or schedule is calculated here or anywhere in this package. The worked numbers in section 4 convert catalogue coefficients for a crew composition; they apply no S4 area.

## 1. What the catalogue item covers

| Field | Value (from the repository extraction of the catalogue) |
|---|---|
| Source | `BCCA2023_V02.bc3`, SHA-256 `bee06981c4447c6b07a3434a6a4d934de11a7498687b0bf3462ba2ce36b7817d` (Junta de Andalucía, BCCA 2023) |
| Extraction | `data/processed/candidates/stage4_0b/bcca2023/bcca2023_{concepts,decompositions,texts}.csv` |
| Code, unit | `05HED00001`, m² |
| Summary | DESENCOFRADO ELEM. HORM. A REVESTIR ENC. CON MADERA |
| Full text | "Desencofrado de elementos estructurales varios de hormigón para revestir, encofrados con madera, incluso p.p. de limpieza y reparación; según Código Estructural. Medida la superficie de encofrado útil." |
| Decomposition | `TO00400` OF. 1ª ENCOFRADOR **0.03 h/m²**; `TP00100` PEÓN ESPECIAL **0.15 h/m²** |
| PMI catalogue flags | `includes_stripping = True`, `includes_formwork = False` (`outputs/pmi_phase2_reference/construction/catalogue_options.csv`, work item FRM-STRIP) |

Your figures (0.03 and 0.15 h/m²) match the source exactly.

**Scope: stripping only, not combined.** The item is a removal item (*desencofrado*). It includes a proportional allowance for cleaning and repairing the formwork. Installation is priced in separate items that do not include stripping, for example `05HEM00001` (timber column formwork, 0.25 + 0.10 h/m²) and `05HEM00051` (timber beam formwork, 0.35 + 0.15 h/m²). The 05HED00001 coefficients therefore apply to STRIP, not to FORM, and must not be split between FORM and STRIP.

**Applicability conditions to confirm.** The item applies to timber-formed concrete that will be clad or rendered (*para revestir*). For metal panels the catalogue has `05HED00051` (peón 0.10 h/m² only); for exposed-finish timber it has `05HED00101` (0.05 + 0.20 h/m²). The S4 formwork material and finish class are not declared in the candidates, so the choice of item is your engineering declaration.

**Measurement basis.** *Superficie de encofrado útil* (useful formed surface), m².

## 2. Units

The coefficients are **person-hours per m² per trade**. The total is 0.18 person-h/m², and its reciprocal is 5.556 m² per person-hour. That is **not** m² per crew-hour.

## 3. What the response contract can carry

`element_declarations[].fields.strip.productivity` accepts exactly:

```json
{"value": <number > 0>, "unit": "m2/crew_h", "area_basis": "standard_and_bundled", "crew_pool_id": "HYP-FORM"}
```

The dry run accepted this shape (`importer_dry_run/dry_run_result.json`, `strip_productivity_type_probe`). The importer stores it, with your provenance, under `intake.accepted_addendum_inputs.strip_productivity.<GlobalId>`.

The contract has **no field for the per-trade coefficients, the crew composition or the working method**. It cannot preserve the original coefficients and derive crew productivity itself. If you declare a productivity, you derive the value and cite the derivation (item, coefficients, composition, method) in `provenance.evidence_ref`. The alternative is `strip.duration` (`{"value": h, "unit": "h"}`), which is explicit effort per element. Declare one of the two per element, never both.

How the production consumer uses it (`pmi_core/construction/production_handoff.py`): STRIP hours = (F-B `standard_formwork_m2` + `temporary_stop_end_m2`) / productivity, with a demand of **exactly 1 unit** of `crew_pool_id` on the STRIP activity. A crew-hour is therefore one working hour of one unit of the HYP-FORM pool.

## 4. Conversion, if you choose productivity

Definitions: a crew-hour is one hour of working time of one complete HYP-FORM crew working together on one element's STRIP. *n_e* = encofradores and *n_p* = peones especiales in that crew.

| Working-method assumption | Formula (m²/crew_h) | Worked value for the v5 composition 2 + 1 |
|---|---|---|
| A. Trades not interchangeable, working in parallel: the slower trade governs | P = min(*n_e* / 0.03, *n_p* / 0.15) | min(66.7, 6.67) = **6.67** |
| B. Labour fully interchangeable: total person-hours governs | P = (*n_e* + *n_p*) / 0.18 | 3 / 0.18 = **16.7** |

The two assumptions differ by a factor of 2.5. Neither is assumed by PMI. Method A leaves the two encofradores largely idle at the catalogue's trade ratio; method B assumes that encofradores do peón work. The choice is a working-method declaration and belongs to you.

## 5. Blocking ambiguities (not resolved here)

**STRIP-F1: pool unit versus crew.** v5 `Sequencing_Resources` (Crews row) declares HYP-FORM = 2 encofrador + 1 peón especial with "**Capacity = headcount**", and the candidates encode HYP-FORM capacity = 3. The production path requires a demand of 1 HYP-FORM unit per STRIP and divides by m²/crew_h. If one unit is one worker, a "crew-hour" would be one worker-hour and section 4 would not apply. If one unit is one crew, the pool count 3 does not match a single 2 + 1 crew. **Chloe and you need to decide** whether HYP-FORM units are workers or crews before any productivity value means what its unit says. Until then, explicit STRIP hours per element (`strip.duration`) avoid the ambiguity only if you state the crew they assume in `evidence_ref`.

**STRIP-F2: formed-area basis (software finding for Chloe).** `area_basis: standard_and_bundled` uses the per-element F-B standard area plus the bundled stop-end area. The staged column panels `ADD-COL-PANEL` (0.18 m² per column in V1 and V2, recorded in `intake.column_panels_by_global_id`, Face_Category rows) are **not** part of that basis:

| Version | Σ F-B standard (m²) | Σ stop-end (m²) | ADD-COL-PANEL (m²) | `fb_staged_m2` |
|---|---|---|---|---|
| V1 | 79.28 | 0 | 0.72 | 80.00 |
| V2 | 84.31 | 0.72 | 0.72 | 85.75 |

These are workbook quantities, not durations. Please state whether the column face that later receives the beam end is formed and stripped with the column. If it is, the area basis needs an extension (proposal below). Do not add it to another field to compensate.

**Other checks (pass).** Each area is counted once: FORM and STRIP both use the same standard + stop-end area per element, and no element appears twice. In V2, each column's 0.18 m² stop-end is bundled with COLUMN-FORMS (4 bundles). There is no `stop_end_sets` pool, so ownership is not duplicated, and the column STRIP includes stop-end removal (`required_events: FORM, STRIP`). Stop-end effort is undeclared (`effort: null`).

## 6. Minimal contract extension (proposal only, not implemented)

Optional key `catalogue_basis` inside `strip.productivity`, preserved as evidence and checked for consistency:

```json
"catalogue_basis": {"code": "05HED00001", "source_sha256": "bee06981…",
  "labour_lines": [{"resource": "TO00400", "h_per_m2": 0.03}, {"resource": "TP00100", "h_per_m2": 0.15}],
  "crew_composition": {"TO00400": 2, "TP00100": 1}, "method": "trade_parallel | interchangeable"}
```

A second option would add `area_basis` value `standard_bundled_and_column_panels` for STRIP-F2. Both change `engineering_addendum.py`, which is in the frozen review candidate. They need Chloe's authorization and a new contract version, and they must not be applied while Agent 2 reviews the candidate.
