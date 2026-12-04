# S4 engineering addendum response, version 2

`pmi-s4-engineering-addendum-response/2` is a strict superset of [version 1](s4_engineering_addendum_response.md). Version 1 is unchanged and remains accepted. The pinned [v1 template](s4_engineering_addendum_response_template.json) and its bindings stay valid for both versions.

## Migration

A valid `/1` document becomes a valid `/2` document by changing only `contract_version`. No existing declaration needs to be re-entered. Add the new fields only where you can support them; a null or absent field remains unresolved.

## Additions in /2

| Field | Shape | Rule |
|---|---|---|
| `workforce.<V>` | `pmi-workforce/1` declaration: `workers.<trade>.count`, `crews.<crew_pool_id>` with `composition` (workers per trade), `available_crews`, `working_method` (`trade_parallel` or `interchangeable`), and provenance on each | A worker headcount is never a crew count. Available crews may not exceed the complete crews the declared workers can form. Simultaneous crews may not share workers. Crew IDs must be declared crew pools of that version. |
| `strip.productivity.area_basis` | adds `standard_bundled_and_staged` | Production applies one formed area per element: F-B standard + staged column panel + bundled stop-end. `standard_and_bundled` remains valid only where the staged addition is zero. |
| `strip.productivity.catalogue_basis` | `{"code": "05HED00001", "coefficients": {"TO00400": 0.03, "TP00100": 0.15}}` | Optional. The code must be a registered BCCA stripping item in m², the coefficients must equal its decomposition, and the declared value must equal the derivation from the version's declared crew and working method. Without it, the declared value stands as evidence, as in /1. |
| `operating_inputs.<V>.restart_policy` | `{"value": {"state": "NOT_PERMITTED"}, "provenance": …}` or `{"state": "PERMITTED", "max_segments", "min_segment_minutes", "restart_overhead_minutes", "retention_during_gap", "same_mode_on_restart": true, "voluntary_pause", "cold_joint_authorization_ref"}` | Matches the existing optimizer split policy. Never inferred from `supply: UNCONSTRAINED`. Null keeps it unresolved and the preflight addendum gate blocked. |

## Validation changes affecting both versions

- **Catalogue applicability (C-F1).** Every selected or candidate concrete code must exist in the registered BCCA2023_V02 extraction, be a concrete-placement item in m³, match its family (`05HHP` columns, `05HHJ` beams, `05HHL` slabs) and have a resource decomposition. A pattern-valid but fabricated code is refused. A known item is not an engineering correspondence: HA-30 against C30/37 stays `NOT_ASSUMED` and PENDING.
- **Readiness reporting (O-F1).** Preflight reports `restart_policy` among the missing operating fields. A new `inspection_readiness` gate lists every inspection hold that the production path would refuse: missing criterion, missing basis or `elapsed_hold`, or placeholder hours. Importer acceptance of `elapsed_hold` is unchanged; it is schema-valid but not production-ready.

All declarations stay `hypothetical_fixture` and `PENDING`. D13 remains active.
