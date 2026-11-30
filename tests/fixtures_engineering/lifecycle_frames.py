"""Isolated synthetic lifecycle graphs for the deadlock tests (T12 resource lifecycle).

Columns C1..Cn, beams B1..Bm and one slab S1. Each element has the events FORM, POUR, RELEASE
and STRIP (RELEASE and STRIP are distinct). Support dependencies are explicit synthetic
declarations: column RELEASE -> FORM of the beams it carries, beam RELEASE -> slab FORM.
No duration, cost, calendar or scheduler is involved: only precedence and set counts.
"""
from pmi_core.construction.resource_lifecycle import (
    LifecycleGraph, Reservation, ResourcePool, chain_edges, element_event)


def frame_graph(*, columns=4, column_sets=2, beams=4, beam_sets=4, slab_sets=1,
                retain_beam_forms_until_slab_strip=True, shared_beam_slab_pool=None):
    """Build the graph. `shared_beam_slab_pool` (an int) merges beam and slab sets into one pool."""
    col_ids = [f"C{i + 1}" for i in range(columns)]
    beam_ids = [f"B{i + 1}" for i in range(beams)]
    elements = col_ids + beam_ids + ["S1"]
    events = [element_event(e, name) for e in elements for name in ("FORM", "POUR", "RELEASE", "STRIP")]
    edges = [edge for e in elements for edge in chain_edges(e)]
    for index, beam in enumerate(beam_ids):
        for column in sorted({col_ids[index % columns], col_ids[(index + 1) % columns]}):
            edges.append((element_event(column, "RELEASE"), element_event(beam, "FORM")))
        edges.append((element_event(beam, "RELEASE"), element_event("S1", "FORM")))
        if retain_beam_forms_until_slab_strip:
            edges.append((element_event("S1", "STRIP"), element_event(beam, "STRIP")))
    if shared_beam_slab_pool is None:
        pools = [ResourcePool("COLUMN-FORM-SETS", column_sets), ResourcePool("BEAM-FORM-SETS", beam_sets),
                 ResourcePool("SLAB-FORM-SETS", slab_sets)]
        beam_pool = slab_pool = None
    else:
        pools = [ResourcePool("COLUMN-FORM-SETS", column_sets),
                 ResourcePool("BEAM-SLAB-FORM-SETS", shared_beam_slab_pool)]
        beam_pool = slab_pool = "BEAM-SLAB-FORM-SETS"
    reservations = []
    for column in col_ids:
        reservations.append(Reservation(f"{column}-forms", "COLUMN-FORM-SETS", 1,
                                        element_event(column, "FORM"), element_event(column, "STRIP")))
    for beam in beam_ids:
        reservations.append(Reservation(f"{beam}-soffit-forms", beam_pool or "BEAM-FORM-SETS", 1,
                                        element_event(beam, "FORM"), element_event(beam, "STRIP")))
    reservations.append(Reservation("S1-forms", slab_pool or "SLAB-FORM-SETS", 1,
                                    element_event("S1", "FORM"), element_event("S1", "STRIP")))
    return LifecycleGraph(tuple(events), tuple(edges), tuple(pools), tuple(reservations))
