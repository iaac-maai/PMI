# Cost calculation implementation package

**Proposed owners** Cost adapter implementer and quantity surveyor. Engineering owner qualifies measurement and construction method, catalogue steward qualifies source rights and price applicability, and the independent verifier reconciles the ledger. Begin with read-only rate catalogue reconciliation and test design. Any executable costing uses only an explicitly authorized fixture until the real-project evidence and authority gates are met.

## Reusable files and contracts

| Existing file | Reuse decision |
|---|---|
| [IFC adapter](../../pmi_core/adapters/ifc.py), [quantity extraction](../../pmi_core/bim/quantities.py), [BIM schema](../../pmi_core/schemas/bim.py) | Consume existing typed quantity, unit, authored/reconciled basis and evidence records through the accepted interface. Keep source fields and unresolved overlaps. |
| [S4 quantities](../../pmi_core/construction/s4_v5_quantities.py), [formed area](../../pmi_core/construction/formed_area.py), [workforce](../../pmi_core/construction/workforce.py) | Reference the registered shape, face and rebar controls and person-hour interface. Verify approved versions at intake before reuse. An area, resource capacity or hypothesis alone does not establish a priced item. |
| [Stage 5.3 reference loader](../../pmi_core/estimation/references.py), [fixture estimator](../../pmi_core/estimation/engine.py), [fixture handover](../../research/implementation/stage5_3/scheduling_handover.json) | Reuse input/result conventions, operation decomposition and historical arithmetic as oracles. Keep the fixture entry point and protected estimator unchanged. |
| [BCCA catalogue registry](../../pmi_core/construction/catalogue_registry.py), [BC3 research parser](../../research/data_acquisition/stage4_0b/sections_B_E/scripts/parse_bc3.py), [Stage 5.2 reference mapping](../../research/construction_knowledge/stage5_2_preparation/bcca_reference_mapping.csv) | Reuse source validation and mapping logic after review. Known code, unit and operation checks establish catalogue applicability evidence only. Keep the research parser out of the operational request path. |

## Retained catalogue provenance

**BCCA reference tier.** The exact retained BC3 `data/raw/candidates/productivity/bcca_andalucia/extracted/BCCA2023_V02/BCCA2023_V02.bc3` is 4,376,644 bytes and SHA-256 `bee06981c4447c6b07a3434a6a4d934de11a7498687b0bf3462ba2ce36b7817d`. The three normalized-LF extracts in `data/processed/candidates/stage4_0b/bcca2023/` match the digests pinned in `catalogue_registry.py`. The source is Junta de Andalucía BCCA December 2023 V02, EUR, with mixed underlying concept dates. CERP v0.11.0 is a derivative under `data/raw/candidates/productivity/cerp/original/cerp-items-data_9db4fc9_v0.11.0.tar.gz`, useful for cross-reference and no substitute for the primary BC3. [BCCA publisher](https://www.juntadeandalucia.es/organismos/viviendajuventudyordenaciondelterritorio/areas/vivienda-rehabilitacion/planes-instrumentos/paginas/vivienda-bcca.html) · [Acquisition and catalogue coverage](../../research/data_acquisition/stage4_0b/sections_B_E/stage4_0b_report.md)

The [Stage 5.3 selection](../../research/validation/engineering_approval_review/stage5_3_reference_selection.csv) has 14 historical operation bindings. Every binding is PENDING. These codes are usable to reproduce the registered fixture with its existing price scope.

| Family | Reference codes and quantity basis | Qualification needed before another use |
|---|---|---|
| Concrete | Column `05HHP00003/05HHP00103`, beam `05HHJ00003/05HHJ00103`, slab `05HHL00003/05HHL00103`, m³ | Confirm mix, grade/exposure correspondence, method, throughput, included handling, supplier and rate date. Catalogue HA designation alone supplies no engineer-approved C30/37 correspondence. |
| Reinforcement | `05HAC00015` for all three families and `05HAM00010` slab alternative, kg | Confirm bar/mesh specification, bought/fabricated/installed basis, lap/waste treatment and trade rate. |
| Formwork | `05HEM00001`, `05HEM00051`, `05HEM00101` and separate strip option `05HED00001`, m² | Confirm face/system, supports, reuse, and whether stripping or joint work is included. |
| Labour/equipment and temporary works | Listed BCCA labour, material and vibrator decompositions for selected operations | No general hire or temporary-works pricing from this selection. Confirm labour scope, shifts, rental minimums, installation/removal, retention and mobilization. A method assumption does not create an equipment cost line. |

**BEDEC candidate tier.** `data/raw/BEDEC/2026-05.zip` SHA-256 is `6e03f13a7d5d4e1157e8723a0d5344b592ce20020222bbd4327b4fb18c7064b9`. All 22 `.bc3` files in `data/raw/BEDEC/2026-05/` matched their ZIP members byte-for-byte. Headers identify `ITeC-01052026-E-ES-1`, BEDEC-WEB 2026-05 and FIEBDC-3/2016. The retained root-item candidate groups are:

| Folder | File stems |
|---|---|
| concrete | `P4510-13337`, `P4510-1359X`, `P4510-N8SH`, `P4520-132PY`, `P4537-LWTL`, `P4590-122H2`, `P4591-12DGB`, `P45C1-10CRG` |
| reinforcement | `P4B3-FJX5`, `P4B8-D6QK`, `P4BC-43MU`, `P4BE-FIVO` |
| formwork | `P4D6-3UFS`, `P4DC-3UXZ`, `P4DG-3XP7`, `P4DH-DQDZ` |
| temporary_supports | `P4C1-4SK8` |
| curing and testing | `P45Z0-8G4Z`, `P45Z0-HP7D`, `P45V0-02A9`, `P45V0-02AA`, `P45V0-02AB` |

The earlier Stage 4.0B report predates this local inventory. The ZIP comparison establishes retained byte identity. Before project use the steward must record acquisition/export authority, allowed use and redistribution, source checksum or licensed export evidence, declared price region and project scale, effective dates, currency, encoding, decomposition and exact method-to-item mapping. Review `~V`, `~C`, `~D` and scope text across all roots and referenced items, and reconcile in the licensed source tool. No rate was imported or qualified here. [ITeC BEDEC export description](https://en.itec.cat/services/bedec/)

## Proposed implementation

New paths are `pmi_core/decision_cost/{contracts.py,rate_registry.py,ledger.py,comparison.py}`, `schemas/decision/cost_receipt_v1.json` and `tests/test_decision_cost.py`. Reuse the [approved cost direction](../pmi_decision_intelligence_specification/COST_DATA_CONTRACT.md). Step 1 validates immutable quantity receipts, rate version and mapping authority. Step 2 prices compatible lines with decimal arithmetic and exactly one bundle or approved decomposition. Step 3 emits covered subtotal, incomplete-line reasons and signed same-basis deltas.

Measure installed/ordered concrete m³ separately. Reconcile reinforcement kg to bar schedule and documented waste. Price formed area and later strip against supported method scopes. Price trade person-hours and paid/rental time only under their own reviewed basis. Keep temporary works counts, rental windows, minima and one-off costs distinct. Report original versus alternative quantities, common rate-basis delta, separately repriced effects and independently approved estimates of rework or abortive costs. Missing cells remain null. Include unit and conversion, geography/currency/date, uncertainty, source receipt, approval state and operation overlap checks.

**Acceptance** CO-01 replays the registered historical rate/decomposition arithmetic through a disposable benchmark. CO-02 verifies BEDEC parsing and quote applicability with licensed comparison, excluding unqualified entries. CO-03 exercises m³/kg/m²/person-hour and temporary works line boundaries. CO-04 rejects overlap, stale prices, wrong scope and absent quantities. CO-05 reconciles forward/reverse revision variance with additions, removals, uncertainty and unresolved items. Cross-reference Decision Intelligence DI-06–DI-14. This is deterministic cost calculation. The separate neural work package controls any future cost research.
