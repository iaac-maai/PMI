"""Untimed, fail-closed planning readiness. This module has no solver entry point."""

from contracts import APIError, S4


S4_GATES = {
    "geometry_ready": ("verified_existing", "Registered IFC solids and identity evidence."),
    "engineering_quantities_ready": ("hypothetical_only", "Net quantities, hypothetical formwork and synthetic reinforcement have distinct qualification."),
    "dependency_graph_ready": ("blocked", "Typed live seam loses confirmed links. Disposable previews do not authorize execution."),
    "workforce_ready": ("partial", "STRIP has a hypothetical crew. Remaining activities need approved input."),
    "resource_capacity_ready": ("unverified", "Crew consistency and missing labour/equipment pools remain unresolved."),
    "productivity_ready": ("partial", "STRIP reference exists. FORM and joint work lack qualified productivity."),
    "calendar_ready": ("unverified", "No approved S4 schedule calendar is established by this candidate."),
    "concrete_specification_ready": ("blocked", "Catalogue selection and specification fields remain unresolved."),
    "inspection_ready": ("blocked", "Positive inspection basis, effort, duration and criteria are unresolved."),
    "strength_release_ready": ("blocked", "Elapsed placeholder does not establish strength release."),
    "cost_inputs_ready": ("blocked", "Qualified prices and scope are unavailable."),
    "schedule_eligible": ("blocked", "D13 prohibits S4 scheduling and estimation."),
    "publication_eligible": ("blocked", "No accepted S4 schedule or IFC4D publication authorization."),
}


def s4_readiness(revision):
    if revision not in S4:
        raise APIError(404, "Unknown S4 revision.")
    return {
        "revision": revision,
        "source_sha256": S4[revision],
        "schedule_eligible": False, "publication_eligible": False,
        "gates": {key: {"state": state, "reason": reason} for key, (state, reason) in S4_GATES.items()},
    }
