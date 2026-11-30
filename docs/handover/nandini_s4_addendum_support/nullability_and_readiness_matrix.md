# Nullability and readiness matrix

Evidence: `engineering_addendum.py` (importer), `engineering_input.py` (core validator), `s4_application.readiness_report` (preflight gates), `production_handoff.py` (production consumer), the current preflight reports `outputs/pmi_s4_preflight_V{1,2}.json` (28 core blockers per version), and the dry run in `importer_dry_run/`.

A null in the response is **skipped** by the importer. It writes no ledger entry and leaves the base value (MISSING or PLACEHOLDER) in place. A null is never converted to zero, false, `UNCONSTRAINED` or `NOT_APPLICABLE`.

Columns:

- **Schema**: what the contract accepts when the field is supplied.
- **Importer**: behaviour when the field is null and when it is supplied.
- **Computational readiness**: the core blocker or preflight gate.
- **Production**: what `production_handoff` requires.
- **Execution**: blocked for every row because D13 is active.
- **Approval**: PENDING for every row (AP-TOL unset).

| Field | Schema | Importer: null / supplied | Computational readiness | Production requirement | Execution | Approval |
|---|---|---|---|---|---|---|
| Inspection `hours_basis` | `inspector_working_time` or `elapsed_hold` | Null: hold stays MISSING. Supplied: wrapped PROVIDED with your provenance | MISSING ⇒ `INSPECTION_BASIS_MISSING` (UI17), 9 per version | **Only `inspector_working_time`** is consumed. `elapsed_hold` passes the importer but is refused by production | Blocked (D13) | PENDING |
| Inspection `duration` | `{"value": >0, "unit": "h"}` | Null: the 0 h PLACEHOLDER stays. Supplied 0: **refused** (positive required) | Placeholder is not a blocker, but carries no substantive evidence | Consumed as inspection hours | Blocked | PENDING |
| Inspection `criterion` | Non-empty string or object | Null: stays MISSING | **Not** a core blocker | Required PROVIDED, otherwise refused ("Missing inspection criterion") | Blocked | PENDING |
| STRIP `duration` or `productivity` | Hours `h` > 0, or productivity `m2/crew_h` > 0 with optional `area_basis` and `crew_pool_id`; not both | Null: stays MISSING | MISSING ⇒ `HOLD_DURATION_MISSING` (UI12), 9 per version. Productivity covers it in production | Productivity needs `area_basis = standard_and_bundled` and a 1-unit crew. See STRIP-F1 and STRIP-F2 | Blocked | PENDING |
| `curing_conditions` | Non-empty string or object, with provenance | Null: absent from accepted inputs | Preflight `engineering_addendum` gate blocked while absent | Not consumed. The 24 h CURE stays a PLACEHOLDER | Blocked | PENDING |
| `release_criterion` | Non-empty string or object | Null: absent | Same gate blocked | Not consumed. RELEASE timing still uses the 24/168 h PLACEHOLDER holds | Blocked | PENDING |
| Concrete delivery `supply` | `{"state": "FINITE", "throughput": {"value": >0, "unit": "m3/h"}}`, `{"state": "UNCONSTRAINED"}` or `{"state": "MISSING"}` | Null: absent. An explicit MISSING is recorded but still counts as missing. Throughput with UNCONSTRAINED is **refused** | Gate blocked while absent or MISSING | `FINITE` or `UNCONSTRAINED`. A finite rate must equal the scheduled pool demand | Blocked | PENDING |
| `staged_supply` | Non-empty string or object | Null: absent | Gate **stays blocked** while absent, by design | Not consumed by the current production path | Blocked | PENDING |
| Restart policy | **No dedicated field.** It can only appear inside a `staged_supply` value | Null: nothing recorded | Covered by the `staged_supply` gate only | The optimizer has restart parameters (`advanced.py`), but no addendum binding exists | Blocked | PENDING |
| `shared_specification` | See `concrete_specification_schema.json` | Null: spec stays MISSING. Individual sub-fields may be MISSING | Absent ⇒ `CONCRETE_SPECIFICATION_MISSING`; each MISSING sub-field ⇒ `CONCRETE_FIELD_MISSING` (UI08) | `catalogue_selection` PROVIDED and equal to the run catalogue | Blocked | PENDING |
| Element `specification_id` | Non-empty string equal to the spec ID | Null: stays absent | `ELEMENT_SPECIFICATION_MISSING`, 9 per version | Must equal the qualified spec | Blocked | PENDING |
| Link `lag_minutes` / `lag_basis` | ≥ 0 minutes; `elapsed` or `working` | One null ⇒ partial declaration; both null ⇒ nothing | `dependency_confirmation` gate blocked until **every** link is confirmed | Positive `working` lag refused; zero accepted | Blocked | PENDING |
| Joint fields | method, effort, inspection, dependencies, owner, resources, quantity | Null fields skipped | `joint_preparation` gate blocked while any interface is incomplete | All fields required per interface | Blocked | PENDING |

## Nandini's proposed positions, as executable values

| Position | Representation | Effect |
|---|---|---|
| Concrete supply UNCONSTRAINED as a software-test hypothesis | `operating_inputs.<V>.supply = {"value": {"state": "UNCONSTRAINED"}, "provenance": {... "evidence_ref": "Addendum 2026-11-30: software-test hypothesis, not a supplier fact; consistent with v5 Sequencing_Resources!B12"}}` | Accepted in the dry run. It satisfies the `supply` slot only |
| Staged supply and restart left null | `"staged_supply": null` | Accepted (skipped). The `engineering_addendum` gate stays blocked, which reports the absence honestly |
| Zero additional elapsed minutes after completed stop-end removal (four V2 links) | `lag_minutes: 0`, `lag_basis: "elapsed"`, in `links.V2` or a `link_rules` entry targeting the four identities | Accepted in the dry run: four confirmed V2 links, 16 others still unconfirmed. Physical stop-end removal stays inside column STRIP; the zero applies only to the gap after STRIP finishes |
