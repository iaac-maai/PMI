"""Builders for isolated synthetic engineering-input documents (hypothetical_fixture only).

The synthetic frame has two columns (storey L0), one beam and one slab (storey L1). It is NOT
the nine-element pipeline and no estimate, duration, cost, CPM or CP-SAT run is based on it.
Every value is an arbitrary placeholder chosen to exercise the validator.
"""
import copy

SHA_V1 = "1" * 64
SHA_V2 = "2" * 64


def gid(label):
    """Invented 22-character IFC-GUID-shaped identifier (never a real GlobalId)."""
    return ("0SYNTH" + label).ljust(22, "0")[:22]


C1, C2, B1, S1 = gid("COL1"), gid("COL2"), gid("BEAM1"), gid("SLAB1")


def prov(evidence="synthetic_fixture:tests/fixtures_engineering/builders.py"):
    return {"declared_by": "synthetic test fixture", "declared_on": "2026-11-30",
            "evidence_ref": evidence, "input_state": "hypothetical_fixture",
            "approval_state": "PENDING"}


def provided(value, label="HYPOTHETICAL"):
    return {"state": "PROVIDED", "value": value, "label": label, "provenance": prov()}


def missing(reason="not supplied"):
    return {"state": "MISSING", "reason": reason}


def capacity(count, label="HYPOTHETICAL"):
    return {"state": "FINITE", "count": count, "label": label, "provenance": prov()}


def unconstrained(label="HYPOTHETICAL"):
    return {"state": "UNCONSTRAINED", "label": label, "provenance": prov()}


def _element(family, storey, *, sequence, boundary, props):
    scenario = {"standard_formwork_m2": provided(10.0), "temporary_stop_end_m2": provided(0.0)}
    return {
        "storey_global_id": storey, "family": family, "material_name": "C30/37",
        "construction_method": provided("cast_in_place"),
        "specification_id": "CS-SYN-01",
        "support_boundary": provided(boundary),
        "package_sequence": provided(sequence),
        "requires_props": provided(props),
        "formwork": {"F-A": copy.deepcopy(scenario), "F-B": copy.deepcopy(scenario)},
        "reinforcement": {"total_kg": provided(100.0, "SYNTHETIC_FIXTURE"),
                          "boq_ref": "synthetic BOQ row", "synthetic_fixture": True},
    }


def _holds(element):
    return [
        {"hold_id": f"{element}-insp", "hold_type": "inspection", "element_global_id": element,
         "after_event": "FORM", "before_event": "POUR",
         "duration_hours": provided(0, "PLACEHOLDER"), "hours_basis": provided("elapsed_hold")},
        {"hold_id": f"{element}-rel", "hold_type": "elapsed_time_placeholder",
         "element_global_id": element, "after_event": "POUR", "before_event": "RELEASE",
         "duration_hours": provided(24, "PLACEHOLDER")},
    ]


def _version(sha, storeys):
    l0, l1 = storeys
    return {
        "source_sha256": sha,
        "storeys": [{"storey_global_id": l0, "name": "L0", "elevation_m": 0.0},
                    {"storey_global_id": l1, "name": "L1", "elevation_m": 3.5}],
        "elements": {
            C1: _element("COL", l0, sequence="cage_first", boundary="ground_assumed_not_modelled", props=False),
            C2: _element("COL", l0, sequence="cage_first", boundary="ground_assumed_not_modelled", props=False),
            B1: _element("BEAM", l1, sequence="formwork_first", boundary="supported_by_relationships", props=True),
            S1: _element("SLAB", l1, sequence="formwork_first", boundary="supported_by_relationships", props=True),
        },
        "support_relationships": [
            {"relationship_id": "SR-1", "supporting_global_id": C1, "supported_global_id": B1,
             "support_basis": "synthetic: beam end bears on column head",
             "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM",
                            "relation": "FS", "lag_minutes": 0, "lag_basis": "elapsed"},
             "provenance": prov()},
            {"relationship_id": "SR-2", "supporting_global_id": C2, "supported_global_id": B1,
             "support_basis": "synthetic: beam end bears on column head",
             "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM",
                            "relation": "FS", "lag_minutes": 0, "lag_basis": "elapsed"},
             "provenance": prov()},
            {"relationship_id": "SR-3", "supporting_global_id": B1, "supported_global_id": S1,
             "support_basis": "synthetic: slab bears on beam top",
             "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM",
                            "relation": "FS", "lag_minutes": 0, "lag_basis": "elapsed"},
             "provenance": prov()},
        ],
        "contact_evidence": [],
        "holds": [h for element in (C1, C2, B1, S1) for h in _holds(element)],
        "resources": [
            {"pool_id": "FORM-SETS", "category": "formwork_sets", "capacity": capacity(2)},
            {"pool_id": "STOP-ENDS", "category": "stop_end_sets", "capacity": capacity(0)},
            {"pool_id": "PROPS", "category": "props", "capacity": missing("no prop design or count")},
            {"pool_id": "CREWS", "category": "crew", "capacity": capacity(1)},
            {"pool_id": "EQUIPMENT", "category": "equipment", "capacity": capacity(1)},
            {"pool_id": "READY-MIX", "category": "concrete_delivery", "capacity": unconstrained()},
        ],
    }


def valid_document():
    """A structurally valid document that is NOT ready (props pool and concrete fields MISSING)."""
    return {
        "contract_version": "pmi-engineering-input/1",
        "scope": "hypothetical_fixture_only", "real_project_eligible": False,
        "input_state": "hypothetical_fixture", "project_id": "synthetic-frame-01",
        "calendar": {
            "timezone": "Europe/Madrid", "start_date": "2027-01-04",
            "working_days": ["MON", "TUE", "WED", "THU", "FRI"],
            "working_windows": [{"start": "08:00", "end": "16:00"}],
            "holidays": [], "hypothetical": True, "provenance": prov()},
        "concrete_specification": {
            "specification_id": "CS-SYN-01", "strength_designation": "C30/37",
            "design_code_designation": missing(), "consistency": missing(),
            "max_aggregate_mm": missing(), "exposure_classes": missing(),
            "strength_correspondence_basis": missing(), "curing_method": missing(),
            "catalogue_selection": missing("candidate only, not selected"),
            "candidates": [{"code": "05HHP00103", "designation": "HA-30", "family": "COL",
                            "status": "CANDIDATE_ONLY", "equivalence_to_strength_designation": "NOT_ASSUMED",
                            "provenance": prov()}],
        },
        "sequence_mode": provided("staged_pours"),
        "formwork_scenarios": [
            {"scenario_id": "F-B", "primary": True, "description": "synthetic: slab edge counted"},
            {"scenario_id": "F-A", "primary": False, "description": "synthetic: sensitivity"}],
        "versions": {"V1": _version(SHA_V1, (gid("V1L0"), gid("V1L1"))),
                     "V2": _version(SHA_V2, (gid("V2L0"), gid("V2L1")))},
    }


def ready_document():
    """valid_document() with every blocker resolved by explicit synthetic declarations.

    Used only to prove that readiness can be reached; the values are arbitrary placeholders.
    """
    doc = valid_document()
    spec = doc["concrete_specification"]
    spec["design_code_designation"] = provided("HA-30/P/20/XC2", "CANDIDATE_ONLY")
    spec["consistency"] = provided("P")
    spec["max_aggregate_mm"] = provided(20)
    spec["exposure_classes"] = provided(["XC2"])
    spec["strength_correspondence_basis"] = provided("synthetic placeholder statement, not an engineering basis")
    spec["curing_method"] = provided("synthetic curing placeholder")
    spec["catalogue_selection"] = provided(
        {"COL": "05HHP00103", "BEAM": "05HHJ00103", "SLAB": "05HHL00103"}, "CANDIDATE_ONLY")
    for version in doc["versions"].values():
        for pool in version["resources"]:
            if pool["category"] == "props":
                pool["capacity"] = capacity(2)
    return doc
