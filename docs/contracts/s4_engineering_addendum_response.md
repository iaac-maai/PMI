# S4 engineering addendum response

The [response envelope](s4_engineering_addendum_response_template.json) is the import format for engineering decisions returned against the [targeted decision register](s4_engineering_addendum_template.json). It is pinned to the accepted v5 workbook, the registered V1 and V2 IFC digests, and their original canonical configuration digests. Retain the binding for each declared version. Empty collections and null fields carry no new decisions.

| Field | Declaration |
| --- | --- |
| `shared_specification` | One object with `versions`, a concrete specification in `value` using the existing core engineering fields, and `provenance`. Declare catalogue correspondence and applicability explicitly. |
| `element_declarations` | A list of rules with `versions`, `selector`, `fields` and `provenance`. A selector has exactly one of `family` or `global_ids`. Each rule is expanded to its matching elements and all changes retain element identity. |
| Element fields | `specification_id`, `inspection` or `strip`. Inspection accepts `hours_basis`, `duration` and `criterion`. STRIP accepts either `duration` or `productivity`. Measures have `value` and `unit`. Units are `h` for duration and `m2/crew_h` for productivity. STRIP productivity is preserved as evidence. A production consumer still needs to resolve it against the confirmed area basis. |
| `links` | Lists under each version. Identify the recorded candidate using `predecessor_global_id`, `predecessor_event`, `successor_global_id` and `successor_event`. Include `lag_minutes`, `lag_basis` and `provenance`. Lag basis is `elapsed` or `working`. Both lag fields must be supplied for confirmation. |
| `joints` | Lists under each version. Each entry has `interface_id`, `fields` and `provenance`. Fields are `quantity` in `m2`, `method`, `effort`, `inspection`, `dependencies`, `resource_requirements` and `owner_element_global_id`. A complete row identifies the two bounding events, the successor package owner, and declared crew or equipment pool demands. |
| `operating_inputs` | Per-version `curing_conditions`, `release_criterion`, `supply` and `staged_supply`. Each is wrapped in `value` and `provenance`. Supply has state `FINITE` with positive `throughput` in `m3/h`, `UNCONSTRAINED`, or `MISSING`. Include the staged batching and restart policies when applicable. |

Use the existing core provenance object with a declarer, date and source reference and a hypothetical PENDING approval state. The importer produces a deterministic change ledger ordered by version and field path. It applies decisions to detached candidates and rejects conflicts, version mismatches, unknown identities and invalid values. The v5 workbook and base candidates remain the evidence of record.
