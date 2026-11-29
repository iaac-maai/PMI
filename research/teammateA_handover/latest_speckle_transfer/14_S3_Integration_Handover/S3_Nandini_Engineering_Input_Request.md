# Request to Nandini: engineering inputs for the nine-element model

**From:** Ahmed
**Status:** draft for Ahmed to send. **No communication with Nandini about S3 has taken place.**

**All values you provide stay HYPOTHETICAL and NOT_APPROVED** unless they are separately authorized through the existing review process. No values have been filled in or assumed on your behalf.

## 1. Exact references

| | V1 | V2 |
|---|---|---|
| Speckle | `https://app.speckle.systems`, project `ee5d87be2f`, model `a23d927f70` | same |
| Version | `dc8f18a010` | `42e005c4d4` |
| Viewer (needs your sign-in) | https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@dc8f18a010 | https://app.speckle.systems/projects/ee5d87be2f/models/a23d927f70@42e005c4d4 |
| IFC4 prototype | `source/12_S1_Speckle_Interoperability/ifc_prototype/S1_V1_prototype_IFC4.ifc` (`769f9f07…`) | `…/S1_V2_prototype_IFC4.ifc` (`21e38e14…`) |
| Gross / net (m³) | 14.032 / 12.320 | 15.292 / 13.510 |

- **Change from V1 to V2:** only C01–C04, from 400×400 to 500×500. The beams change net volume only (−0.009 m³ each). The slab is unchanged.
- **Identity:** use `ifc_global_id` as the key (it is what Agent 1's manifest uses). The crosswalk is `S3_Identity_Crosswalk.csv`.
- **Quantity reconciliation:** `S3_Quantity_Reconciliation.csv`, all RECONCILED. Your USDZ totals match.

## 2. Two different documents. Please don't confuse them

| Document | What it is |
|---|---|
| `source/12_S1_…/handover/S1_Engineering_Configuration.json` | **Ahmed's architectural configuration template:** geometry, coordinates, material name, quantity conventions and a list of missing inputs. It contains **no** engineering values and is **not** your configuration. |
| **Your engineering configuration** | **Not received.** S2 shows `NOT_RECEIVED`. When you have it, use the CSV below or a JSON at `source/13_S2_Interactive_Demo/data/engineering/nandini_configuration.json`. S2 will validate its identifiers and display it as HYPOTHETICAL. |

## 3. What is needed (template: `S3_Nandini_Engineering_Input_Request.csv`, 18 rows = 9 elements × V1/V2)

The rows are per version because the V2 columns change size, so formwork area and rebar may differ.

| Topic | Field(s) | Unit | Notes |
|---|---|---|---|
| Reinforcement | `reinforcement_kg`, `reinforcement_boq` (basis text) | kg | UI09 |
| Formwork | `formwork_m2`, `formwork_rule` (basis text) | m² | UI10; used for FORM and STRIP |
| Activity packages | none to fill | | The engine forms 1 element = 1 package with FORM, REBAR, inspection, CONC, CURE, release and STRIP. Please confirm this is acceptable as a hypothetical |
| Sequence inside a package | `sequence` | | The engine accepts only `cage_first` for columns and `formwork_first` for beams and slab. Say whether that is acceptable; do not just copy it |
| Construction sequence between elements | support links: column RELEASE → beam FORM, beam RELEASE → slab FORM (pairs to state) | | DR09; AP-DR09 is PENDING |
| Inspection | `inspection_elapsed_hours`, `inspection_hours_basis`, `inspection_condition` | h | The engine uses this as **inspector working time** (finding M6). Please state the basis |
| Curing | `curing_elapsed_hours`, `curing_condition` | h | UI12 |
| Strength release / striking | `striking_elapsed_hours_from_pour`, `striking_condition` | h | UI13 |
| Supply | `manual_handling_and_staged_supply` | true/false | |
| Concrete | one value for the model | | The engine accepts only `HA-25/P/20/XC2`. If you choose it, it must be a **declared hypothetical**, not "derived from C30/37" (UI08). Alternatively, ask Agent 1 for another variant |
| Construction method | one value | | Needed so the material can be classified as cast-in-place (GAP-02, UI06). This is your statement, not Ahmed's |
| Resources and crew productivity | crews (trade → count), crew per operation (FORM/REBAR/CONC/STRIP), equipment, capacities | | UI14. Productivity comes from the BCCA catalogue items; please name the codes per work item, or confirm Agent 1's |
| Calendar | working days and hours, timezone, exceptions | | UI15. The final decision is Chloe's |
| Cost | BCCA catalogue codes only | | Costs are reference values computed from the catalogue, not approved |
| Evidence | `evidence_ref` per row | | Where each value comes from |

## 4. Open decision that affects your numbers

**Overlap convention (Chloe).**
- The current model has gross overlapping solids. The engine rejects them (GAP-03).
- If Chloe chooses Option A (disjoint solids), element volumes will change to the net-like split. Formwork contact areas may then change too.
- Consider waiting for that decision before computing formwork m².
