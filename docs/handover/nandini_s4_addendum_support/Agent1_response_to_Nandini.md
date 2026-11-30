# Response to Nandini: S4 engineering addendum

Nandini, this package gives you the exact identifiers, accepted strings and structures for your response under `pmi-s4-engineering-addendum-response/1`. You do not need repository access. Every value below was exported from the pinned candidates or checked against the actual importer. Leave anything you cannot support as `null`.

## 1. Fill in the pinned envelope

Start from `pinned_contracts/s4_engineering_addendum_response_template.json`, a byte-identical copy. **Keep its `workbook_sha256` and both `bindings` unchanged.** These are the v5 workbook, the V1/V2 IFC digests and the candidate digests your declarations apply to. The importer refuses any mismatch.

## 2. What to declare, and where to find the identifiers

| Topic | Where it goes | Identifiers to use |
|---|---|---|
| Joint preparation (V1 16, V2 24) | `joints.<V>[]` with `interface_id`, or `joint_rules[]` for groups with one `orientation` | `joint_interfaces_V1/V2.csv`: `interface_id`, both GlobalIds and PMI IDs, area, the contact it came from, and the cast-later element named in your own Joint_Treatment rows |
| Links (V1 16, V2 20) | `links.<V>[]` or `link_rules[]` | `dependency_links_V1/V2.csv`: the four-part identity must match exactly |
| Events | Joint `dependencies.after/before` | `event_dictionary.md` |
| Concrete specification | `shared_specification` | `concrete_specification_schema.json` (structure) and `concrete_specification_example.json` (format only: **do not reuse its values**) |
| Element specification, inspection, STRIP | `element_declarations[]` with selector `family` (`COL`, `BEAM`, `SLAB`) or `global_ids` | GlobalIds in either register |
| Curing conditions, release criterion, supply, staged supply | `operating_inputs.<V>` | `nullability_and_readiness_matrix.md` |
| Provenance | every declaration | `provenance_example.json` |

**Joint owner.** For each interface, the owner is the element cast **later**. `owner_element_global_id` must equal `dependencies.before.element_global_id`, and `after` must be the other element. The registers show which side your Joint_Treatment rows describe as cast later, but this is still yours to confirm. PMI has not filled it in.

**Contact versus joint.** All 40 interfaces originate from geometric contact patches (`geometric_contact_only = true`, `NOT_A_SUPPORT_LINK`). They are joints only because your v5 Joint_Treatment sheet declares preparation for every interface between separately cast elements. Geometric contact alone creates no joint, support or dependency.

**V2 cap faces.** Each V2 column has two vertical 0.09 m² interfaces with the slab (for example J13 and J14 for C01). The candidates do not record which plane, X or Y, each one is. If their treatment is identical, a `joint_rules` entry covering both avoids the ambiguity.

## 3. Your proposed positions, ready to paste

Concrete supply as a software-test hypothesis, per version:

```json
"supply": {"value": {"state": "UNCONSTRAINED"},
           "provenance": {"declared_by": "Nandini Rathod", "declared_on": "2026-11-30",
                          "evidence_ref": "S4 engineering addendum response 2026-11-30: software-test hypothesis, not a supplier fact; consistent with v5 Sequencing_Resources!B12",
                          "input_state": "hypothetical_fixture", "approval_state": "PENDING", "approval_ids": []}}
```

Staged supply and restart: `"staged_supply": null`. There is no separate restart field. Leaving it null keeps the preflight's addendum gate blocked, which is the correct record of an unresolved input.

The four V2-only links (column STRIP finish → slab FORM start), with zero additional elapsed minutes **after the stop-end removal is complete** (the removal itself stays inside each column's STRIP work):

```json
"link_rules": [{"targets": {"V2": [
   {"predecessor_global_id": "1q9w92yLH2X9pK57tttiAJ", "predecessor_event": "STRIP", "successor_global_id": "1_XSb_$xrF_ecL9LBCzt20", "successor_event": "FORM"},
   {"predecessor_global_id": "3300177xbB3P5AOMkNew$$", "predecessor_event": "STRIP", "successor_global_id": "1_XSb_$xrF_ecL9LBCzt20", "successor_event": "FORM"},
   {"predecessor_global_id": "3iaIMNC$99zwYSETIMq3JB", "predecessor_event": "STRIP", "successor_global_id": "1_XSb_$xrF_ecL9LBCzt20", "successor_event": "FORM"},
   {"predecessor_global_id": "0FdNrAFPL18BaX$wvtF$nG", "predecessor_event": "STRIP", "successor_global_id": "1_XSb_$xrF_ecL9LBCzt20", "successor_event": "FORM"}]},
  "fields": {"lag_minutes": 0, "lag_basis": "elapsed"},
  "provenance": {"declared_by": "Nandini Rathod", "declared_on": "2026-11-30",
                 "evidence_ref": "S4 engineering addendum response 2026-11-30: hypothetical zero additional elapsed time after completed stop-end removal; v5 Release_vs_Strip!A8:E8",
                 "input_state": "hypothetical_fixture", "approval_state": "PENDING", "approval_ids": ["AP-DR09"]}}]
```

These are C01, C02, C03 and C04 → S01. All three positions were accepted by the importer in a dry run on a detached copy (`importer_dry_run/`). None has been imported as your declaration. PMI waits for your completed response.

## 4. STRIP productivity (05HED00001)

The item is **stripping only**: timber formwork for concrete that will be clad, including proportional cleaning and repair, measured on the useful formed area. Installation is in separate 05HEM items. Your coefficients (encofrador 0.03 h/m², peón especial 0.15 h/m²) are trade person-hours. Before converting, please note two points in `strip_productivity_guidance.md`:

1. **STRIP-F1.** v5 states HYP-FORM capacity = headcount (3). The production path treats one HYP-FORM unit as one crew. Please confirm with Chloe whether a unit is a worker or a crew.
2. **Working method.** Converting to m²/crew_h depends on whether the trades are interchangeable. For 2 + 1, the result is 6.67 or 16.7 m²/crew_h; the choice is yours to declare. Cite the item, coefficients, composition and method in `evidence_ref`. The contract has no structured field for them (an extension is proposed separately).

Also confirm whether each column's staged panel face (0.18 m², `ADD-COL-PANEL`) is formed and stripped with the column (STRIP-F2). The current area basis excludes it.

## 5. Boundaries

Everything remains `hypothetical_fixture`, `approval_state: PENDING` and `real_project_eligible: false`. No S4 duration, cost or schedule has been or will be calculated from your response until a separate authorization lifts D13. HA-30 (05HHP00103) remains a candidate only; no correspondence with C30/37 is assumed. Use the date you actually make each declaration.
