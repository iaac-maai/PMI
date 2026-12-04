"""S4 pre-authorization input matrix with explicit units and missing values."""

from contracts import S4, s4_evidence


FIELDS = [
    ("concrete.grade", "COL BEAM SLAB", "CONC", "grade", "Confirm grade and specification for each concrete family", "mix and catalogue eligibility"),
    ("concrete.catalogue_selection", "COL BEAM SLAB", "CONC", "catalogue code", "Select an applicable approved catalogue entry", "CONC rate and estimate remain blocked"),
    ("concrete.design_standard", "COL BEAM SLAB", "CONC", "standard reference", "Supply the design-code designation and edition", "unqualified concrete specification"),
    ("concrete.consistency", "COL BEAM SLAB", "CONC", "class", "Declare casting consistency class", "unqualified placement method and rate"),
    ("concrete.max_aggregate", "COL BEAM SLAB", "CONC", "mm", "Declare maximum aggregate size", "material and placement eligibility"),
    ("concrete.exposure", "COL BEAM SLAB", "CONC CURE", "class", "Declare environmental exposure class", "mix and curing eligibility"),
    ("concrete.catalogue_correspondence", "COL BEAM SLAB", "CONC", "evidence reference", "Reconcile design specification with selected catalogue", "no compatible estimate"),
    ("concrete.curing_method", "COL BEAM SLAB", "CURE RELEASE", "method", "Approve curing method for each exposure and mix", "strength release and holds remain blocked"),
    ("concrete.placement_method", "COL BEAM SLAB", "CONC", "method", "Approve access, pump and vibration method", "equipment and work rate unknown"),
    ("quantity.allocation", "COL BEAM SLAB", "CONC FORM STRIP", "approved convention", "Review hypothetical overlap allocation and measured faces", "quantity eligibility pending"),
    ("rebar.design_boq", "COL BEAM SLAB", "REBAR", "kg and specification", "Provide a qualified reinforcement design and BOQ", "synthetic reinforcement cannot inform authorized estimate"),
    ("rebar.continuity", "COL BEAM SLAB", "REBAR JOINT", "detail and quantity", "Declare dowels, laps or other continuity requirements", "joint prep scope and reinforcement quantities incomplete"),
    ("productivity.form", "COL BEAM SLAB", "FORM", "m2/crew_h", "Declare productivity for installation by face type", "FORM effort unknown"),
    ("productivity.rebar", "COL BEAM SLAB", "REBAR", "kg/crew_h", "Declare fixing rate and included operations", "REBAR effort unknown"),
    ("productivity.pour", "COL BEAM SLAB", "CONC", "m3/crew_h", "Declare placing rate separate from supply", "CONC effort unknown"),
    ("productivity.strip", "COL BEAM SLAB", "STRIP", "m2/crew_h", "Independently review hypothetical STRIP work content and attendance", "STRIP estimate remains unauthorized"),
    ("workforce.crew_composition", "COL BEAM SLAB", "FORM REBAR CONC STRIP JOINT", "person/crew by trade", "Confirm crew makeup for each operation", "resource and attendance calculation blocked"),
    ("workforce.pool_capacity", "COL BEAM SLAB", "FORM REBAR CONC STRIP JOINT INSPECTION", "complete crew or inspector count", "Resolve HYP-FORM headcount and complete crew units. Declare other pools", "parallel activity feasibility unknown"),
    ("equipment.capacity", "COL BEAM SLAB", "CONC FORM JOINT", "equipment count", "Declare pump, vibrator, lifting and joint-work equipment pools", "capacity constraints incomplete"),
    ("equipment.utilization", "COL BEAM SLAB", "CONC FORM JOINT", "equipment_h", "Declare demand and occupancy windows by operation", "equipment conflict and rate coverage unknown"),
    ("formwork.inventory", "COL BEAM SLAB", "FORM STRIP", "complete set count", "Confirm distinct finite pools by element family", "reusable-set capacity unknown"),
    ("formwork.occupancy", "COL BEAM SLAB", "FORM RELEASE STRIP", "events and set count", "Confirm installation through recovery, props and retention", "CP-SAT occupancy blocked"),
    ("formwork.stop_end_owner", "COL SLAB", "FORM STRIP", "set/pool id", "Authorize V2 bundled stop-end handling and capacity", "release-to-availability proof blocked"),
    ("joint.preparation_method", "JOINT", "JOINT", "method and specification", "Declare preparation method, cleaning and roughness criterion", "joint nodes stay untimed"),
    ("joint.preparation_effort", "JOINT", "JOINT", "crew_h or m2/crew_h", "Declare sourced effort and contact area basis for each orientation", "joint activity duration unavailable"),
    ("joint.sequencing", "JOINT", "JOINT INSPECTION FORM CONC", "typed event and lag", "Review 36 translations and 24 supersessions. Resolve horizontal prep order against other work", "dependency promotion blocked"),
    ("joint.resources", "JOINT", "JOINT INSPECTION", "crew/equipment/inspector count", "Confirm preparation and inspection resource pools", "unqualified joint feasibility"),
    ("inspection.time_basis", "COL BEAM SLAB JOINT", "INSPECTION", "working/elapsed", "Declare basis and relevant inspector calendar", "pre-pour gate unschedulable"),
    ("inspection.duration", "COL BEAM SLAB JOINT", "INSPECTION", "inspector_h", "Declare positive sourced duration and effort", "pre-pour timing unknown"),
    ("inspection.criteria", "COL BEAM SLAB JOINT", "INSPECTION", "protocol and acceptance", "Approve checks, criteria and who can release work", "inspection approval unavailable"),
    ("curing.conditions", "COL BEAM SLAB", "CURE RELEASE", "condition specification", "Declare exposure, moisture, temperature and protection", "hold basis unqualified"),
    ("curing.hold", "COL BEAM SLAB", "CURE RELEASE", "elapsed_h or working_h", "Declare applicable time basis and hold values where engineering permits", "placeholder time cannot authorize release"),
    ("release.strength", "COL BEAM SLAB", "RELEASE STRIP", "MPa or percent design strength", "Approve strength-based criteria, mix and form removal thresholds", "no STRIP or load release authorization"),
    ("release.evidence", "COL BEAM SLAB", "RELEASE STRIP", "test protocol and result", "Declare evidence method, maturity/test records and responsible sign-off", "release gate cannot be validated"),
    ("supply.staging", "COL BEAM SLAB", "CONC", "m3 and delivery window", "Declare staged batches, lead time and storage limits", "availability and calendar constraints unknown"),
    ("supply.throughput", "COL BEAM SLAB", "CONC", "m3/h", "Declare supplier throughput if modelled", "supply feasibility relies on unqualified assumption"),
    ("supply.restart", "COL BEAM SLAB", "CONC", "restart rule", "Confirm restart permission and cold-joint consequences", "split placement control unresolved"),
    ("calendar.work_and_holds", "COL BEAM SLAB JOINT", "ALL", "timezone, calendar ids and intervals", "Approve trade/site calendars, holidays, shifts and elapsed vs working lag", "CPM and CP-SAT timing unavailable"),
    ("cost.material_rates", "COL BEAM SLAB JOINT", "CONC REBAR FORM JOINT", "currency per material unit", "Supply rates, dates, currency, geography and coverage", "direct cost unavailable"),
    ("cost.labour_rates", "COL BEAM SLAB JOINT", "ALL", "currency/person_h or currency/crew_h", "Supply trade/crew rate basis and composite inclusions", "labour cost unavailable"),
    ("cost.equipment_formwork", "COL BEAM SLAB JOINT", "CONC FORM STRIP JOINT", "currency/equipment_h or currency/set_h", "Supply ownership, rental and occupancy rates with dates", "equipment/formwork cost unavailable"),
    ("cost.scope", "COL BEAM SLAB JOINT", "ALL", "coverage and price basis", "Align overhead, tax, scope exclusions and composite pricing", "cost comparison not qualified"),
    ("carbon.epd", "COL BEAM SLAB JOINT", "ALL", "kgCO2e per declared unit", "Supply applicable product EPD and comparable lifecycle modules", "carbon output unavailable"),
    ("carbon.transport", "COL BEAM SLAB JOINT", "ALL", "distance/load mode and boundary", "Declare transport scope and evidence", "environmental comparison unavailable"),
    ("authorization.approval_register", "COL BEAM SLAB JOINT", "ALL", "approval ids and decisions", "Resolve all applicable pending approvals and AP-TOL", "engineering/production acceptance blocked"),
    ("authorization.d13", "COL BEAM SLAB JOINT", "ALL", "separate signed authorization", "Review qualified inputs and authorize any S4 estimation/scheduling separately", "D13 remains active"),
]


def matrix(revision):
    evidence = s4_evidence("engineering", revision)
    graph = s4_evidence("dependencies", revision)
    workforce = evidence["workforce_arithmetic"]
    current = {
        "concrete.grade": evidence["concrete_specification"],
        "quantity.allocation": evidence["totals"],
        "productivity.strip": {"m2_per_crew_h": workforce["bottleneck_m2_per_crew_h"]},
        "workforce.crew_composition": evidence["workforce"],
        "joint.sequencing": {"candidate_edges": len(graph["cross_element_dependencies"]), "production_edges": 0},
        "release.strength": "Elapsed placeholder only. No verified strength criterion.",
        "supply.staging": "Unconstrained hypothetical supply. Staged description missing.",
        "supply.restart": "Hypothetical NOT_PERMITTED",
        "authorization.approval_register": "88 PENDING. AP-TOL unset. M-A open.",
        "authorization.d13": "Active",
    }
    rows = []
    for field, groups, operations, unit, decision, consequence in FIELDS:
        group_set = set(groups.split())
        known_value = current.get(field)
        rows.append({
            "required_field": field,
            "applicable_elements": [row["global_id"] for row in evidence["elements"] if row["family"] in group_set],
            "applicable_interfaces": [row["interface_id"] for row in evidence["contact_interfaces"]] if "JOINT" in group_set else [],
            "activities": operations.split(), "engineering_meaning": decision,
            "unit": unit, "current_value": known_value,
            "source_evidence": {"engineering": "../engineering/evidence.json",
                                "qualification_register": "S4_unresolved_inputs_register_2026-12-01.csv"},
            "qualification_status": "unresolved" if known_value is None else "recorded_unqualified",
            "responsible_person": "Chloe" if field.startswith("authorization.") else (
                "Nandini and Chloe" if field.startswith(("cost.", "carbon.", "calendar.")) else "Nandini"),
            "required_decision": decision, "downstream_consequence": consequence,
        })
    return {"schema_version": "pmi-s4-qualification-matrix/1", "revision": revision,
            "source_sha256": S4[revision], "execution_authorized": False, "requirements": rows,
            "source_missing_input_register": evidence["missing_input_register"]}
