"""Resource lifecycle and release-event graph tests (T12, hypothetical synthetic fixtures only).

Feasibility is decided by precedence and resource-holding reasoning (cycle detection, a counting
bound over forced-overlap reservations, and an exhaustive search over event orders). No duration,
cost, calendar or scheduler is used, and nothing here is the nine-element pipeline (D13).
"""
import unittest

from pmi_core.construction import resource_lifecycle as rl
from pmi_core.construction.resource_lifecycle import (
    LifecycleGraph, Reservation, ResourcePool, element_event, find_cycles)
from fixtures_engineering.lifecycle_frames import frame_graph

CODES = lambda issues: {issue.code for issue in issues}


class CycleDetectionTests(unittest.TestCase):
    def test_acyclic_graph_has_no_cycle(self):
        self.assertEqual(find_cycles([("a", "b"), ("b", "c"), ("a", "c")]), [])

    def test_self_loop_is_a_cycle(self):
        self.assertEqual(find_cycles([("a", "a")]), [["a", "a"]])

    def test_two_node_and_three_node_cycles_are_reported_with_their_nodes(self):
        two = find_cycles([("a", "b"), ("b", "a")])
        self.assertEqual(len(two), 1)
        self.assertEqual(set(two[0]), {"a", "b"})
        three = find_cycles([("a", "b"), ("b", "c"), ("c", "a"), ("c", "d")])
        self.assertEqual(len(three), 1)
        self.assertEqual(set(three[0]), {"a", "b", "c"})
        self.assertEqual(three[0][0], three[0][-1])

    def test_cycle_report_is_deterministic(self):
        edges = [("x", "y"), ("y", "x"), ("p", "q"), ("q", "p")]
        self.assertEqual(find_cycles(edges), find_cycles(list(reversed(edges))))

    def test_cyclic_support_dependency_makes_analysis_infeasible_before_any_search(self):
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        looped = LifecycleGraph(graph.events, graph.edges + ((element_event("S1", "RELEASE"),
                                                              element_event("C1", "FORM")),),
                                graph.pools, graph.reservations)
        result = rl.analyze(looped)
        self.assertEqual((result.status, result.method), ("INFEASIBLE", "PRECEDENCE_CYCLE"))
        self.assertTrue(result.certificate["cycles"])
        self.assertIsNone(result.witness_order)


class GraphValidationTests(unittest.TestCase):
    def test_valid_frame_graph_has_no_issues(self):
        self.assertEqual(rl.validate_graph(frame_graph()), [])

    def test_unknown_event_in_edge_and_reservation_is_rejected(self):
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        bad = LifecycleGraph(graph.events, graph.edges + (("ghost", "C1:FORM"),), graph.pools,
                             graph.reservations + (Reservation("r", "BEAM-FORM-SETS", 1, "C1:FORM", "ghost2"),))
        self.assertEqual(CODES(rl.validate_graph(bad)), {"UNKNOWN_EVENT"})

    def test_unknown_pool_duplicate_ids_and_bad_units_are_rejected(self):
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        extra = (Reservation("C1-forms", "NO-POOL", 1, "C1:FORM", "C1:STRIP"),
                 Reservation("r2", "BEAM-FORM-SETS", 0, "C2:FORM", "C2:STRIP"),
                 Reservation("r3", "BEAM-FORM-SETS", True, "C2:FORM", "C2:STRIP"))
        bad = LifecycleGraph(graph.events, graph.edges, graph.pools + (ResourcePool("BEAM-FORM-SETS", 1),),
                             graph.reservations + extra)
        self.assertEqual(CODES(rl.validate_graph(bad)),
                         {"UNKNOWN_POOL", "DUPLICATE_ID", "INVALID_UNITS"})

    def test_capacity_must_be_a_non_negative_integer_or_none(self):
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        for capacity in (-1, 1.5, True, "2"):
            bad = LifecycleGraph(graph.events, graph.edges, (ResourcePool("BEAM-FORM-SETS", capacity),),
                                 ())
            self.assertEqual(CODES(rl.validate_graph(bad)), {"INVALID_CAPACITY"}, capacity)

    def test_release_must_be_reachable_after_acquire(self):
        events = ("a", "b")
        graph = LifecycleGraph(events, (), (ResourcePool("P", 1),), (Reservation("r", "P", 1, "a", "b"),))
        self.assertEqual(CODES(rl.validate_graph(graph)), {"RESERVATION_NOT_ORDERED"})
        reverse = LifecycleGraph(events, (("b", "a"),), (ResourcePool("P", 1),),
                                 (Reservation("r", "P", 1, "a", "b"),))
        self.assertEqual(CODES(rl.validate_graph(reverse)), {"RESERVATION_NOT_ORDERED"})

    def test_release_and_strip_are_distinct_events(self):
        self.assertNotEqual(element_event("B1", "RELEASE"), element_event("B1", "STRIP"))
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        self.assertIn(("B1:RELEASE", "B1:STRIP"), graph.edges)
        with self.assertRaises(ValueError):
            element_event("B1", "RELEASE_OR_STRIP")

    def test_release_dependency_does_not_wait_for_strip(self):
        graph = frame_graph(columns=2, beams=1, beam_sets=1)
        # the slab form waits for beam RELEASE; it must not be forced after beam STRIP
        self.assertIn(("B1:RELEASE", "S1:FORM"), graph.edges)
        self.assertNotIn(("B1:STRIP", "S1:FORM"), graph.edges)
        reach = rl.reachability(graph)
        self.assertNotIn("B1:STRIP", reach["S1:FORM"]["before"])


class FeasibleFrameTests(unittest.TestCase):
    def test_columns_2_sets_beams_4_sets_slab_1_set_is_feasible(self):
        result = rl.analyze(frame_graph(column_sets=2, beam_sets=4, slab_sets=1))
        self.assertEqual(result.status, "FEASIBLE")
        self.assertEqual(result.method, "TOPOLOGICAL_RESOURCE_SEARCH")
        self.assertEqual(result.deadlocks, [])

    def test_witness_order_respects_precedence_and_capacity(self):
        graph = frame_graph()
        result = rl.analyze(graph)
        order = result.witness_order
        self.assertEqual(sorted(order), sorted(graph.events))
        position = {event: index for index, event in enumerate(order)}
        for left, right in graph.edges:
            self.assertLess(position[left], position[right], (left, right))
        capacities = {pool.pool_id: pool.capacity for pool in graph.pools}
        open_units = {}
        for event in order:
            for reservation in graph.reservations:
                if reservation.release_event == event:
                    open_units[reservation.pool_id] -= reservation.units
            for reservation in graph.reservations:
                if reservation.acquire_event == event:
                    open_units[reservation.pool_id] = open_units.get(reservation.pool_id, 0) + reservation.units
            for pool_id, used in open_units.items():
                self.assertLessEqual(used, capacities[pool_id])

    def test_result_does_not_depend_on_edge_order(self):
        graph = frame_graph()
        shuffled = LifecycleGraph(graph.events, tuple(reversed(graph.edges)), graph.pools, graph.reservations)
        self.assertEqual(rl.analyze(shuffled).status, "FEASIBLE")

    def test_without_retention_two_beam_sets_are_enough(self):
        graph = frame_graph(beam_sets=2, retain_beam_forms_until_slab_strip=False)
        self.assertEqual(rl.analyze(graph).status, "FEASIBLE")
        self.assertEqual(rl.analyze(graph, exhaustive=True).status, "FEASIBLE")

    def test_columns_with_one_set_are_feasible_by_reuse(self):
        self.assertEqual(rl.analyze(frame_graph(column_sets=1)).status, "FEASIBLE")


class DeadlockTests(unittest.TestCase):
    """Beam soffit forms are retained until slab STRIP, but slab FORM needs every beam RELEASE."""

    def test_beams_2_sets_is_infeasible_by_counting_argument(self):
        result = rl.analyze(frame_graph(beam_sets=2))
        self.assertEqual((result.status, result.method), ("INFEASIBLE", "COUNTING_BOUND"))
        cert = result.certificate
        self.assertEqual(cert["pool_id"], "BEAM-FORM-SETS")
        self.assertEqual(cert["capacity"], 2)
        self.assertEqual(cert["required_units"], 4)
        self.assertEqual(sorted(cert["reservation_ids"]),
                         [f"B{i}-soffit-forms" for i in range(1, 5)])

    def test_exhaustive_search_agrees_and_reports_the_deadlocked_holders(self):
        result = rl.analyze(frame_graph(beam_sets=2), exhaustive=True)
        self.assertEqual((result.status, result.method), ("INFEASIBLE", "TOPOLOGICAL_RESOURCE_SEARCH"))
        self.assertTrue(result.deadlocks)
        for stuck in result.deadlocks:
            held = [r for r in stuck["open_reservations"] if r.endswith("-soffit-forms")]
            self.assertEqual(len(held), 2, stuck)
            self.assertNotIn("S1:FORM", stuck["executed"])
            self.assertTrue(any(w["pool_id"] == "BEAM-FORM-SETS" for w in stuck["waiting"]))

    def test_three_beam_sets_is_still_infeasible_and_four_is_the_threshold(self):
        self.assertEqual(rl.analyze(frame_graph(beam_sets=3)).status, "INFEASIBLE")
        self.assertEqual(rl.analyze(frame_graph(beam_sets=4)).status, "FEASIBLE")

    def test_shared_pool_of_four_cannot_hold_four_beams_and_the_slab(self):
        result = rl.analyze(frame_graph(shared_beam_slab_pool=4))
        self.assertEqual((result.status, result.method), ("INFEASIBLE", "COUNTING_BOUND"))
        self.assertEqual(result.certificate["required_units"], 5)
        self.assertEqual(rl.analyze(frame_graph(shared_beam_slab_pool=5)).status, "FEASIBLE")

    def test_zero_capacity_with_a_reservation_is_infeasible_but_unused_zero_is_not(self):
        self.assertEqual(rl.analyze(frame_graph(slab_sets=0)).status, "INFEASIBLE")
        graph = LifecycleGraph(("a", "b"), (("a", "b"),), (ResourcePool("UNUSED", 0),), ())
        self.assertEqual(rl.analyze(graph).status, "FEASIBLE")

    def test_unconstrained_pool_never_deadlocks(self):
        self.assertEqual(rl.analyze(frame_graph(beam_sets=None)).status, "FEASIBLE")

    def test_missing_capacity_is_not_accepted_as_zero_or_unconstrained(self):
        graph = frame_graph()
        pools = tuple(ResourcePool(p.pool_id, rl.MISSING) if p.pool_id == "BEAM-FORM-SETS" else p
                      for p in graph.pools)
        result = rl.analyze(LifecycleGraph(graph.events, graph.edges, pools, graph.reservations))
        self.assertEqual((result.status, result.method), ("INVALID", "INVALID_GRAPH"))
        self.assertEqual(CODES(result.issues), {"CAPACITY_MISSING"})

    def test_state_limit_returns_undecided_never_a_guess(self):
        result = rl.analyze(frame_graph(), exhaustive=True, state_limit=5)
        self.assertEqual((result.status, result.method), ("UNDECIDED", "STATE_LIMIT"))


class BeamSoffitRetentionTests(unittest.TestCase):
    def test_beam_soffit_forms_are_released_only_after_slab_strip(self):
        graph = frame_graph()
        reach = rl.reachability(graph)
        beams = [r for r in graph.reservations if r.reservation_id.startswith("B")]
        self.assertEqual(len(beams), 4)
        for reservation in beams:
            beam = reservation.reservation_id.split("-")[0]
            self.assertEqual(reservation.release_event, f"{beam}:STRIP")
            self.assertIn("S1:STRIP", reach[reservation.release_event]["before"])
            self.assertNotIn(reservation.release_event, reach["S1:FORM"]["before"])

    def test_beam_release_event_does_not_free_the_beam_forms(self):
        graph = frame_graph()
        for reservation in graph.reservations:
            self.assertNotEqual(reservation.release_event.split(":")[1], "RELEASE")

    def test_removing_retention_lets_beam_forms_free_before_slab_strip(self):
        graph = frame_graph(retain_beam_forms_until_slab_strip=False)
        reach = rl.reachability(graph)
        self.assertNotIn("S1:STRIP", reach["B1:STRIP"]["before"])
        self.assertNotIn("B1:STRIP", reach["S1:STRIP"]["before"])

    def test_a_beam_cannot_be_stripped_before_the_slab_when_retained(self):
        graph = frame_graph(beam_sets=4)
        order = rl.analyze(graph).witness_order
        self.assertLess(order.index("S1:STRIP"), order.index("B1:STRIP"))
        self.assertLess(order.index("B1:RELEASE"), order.index("S1:FORM"))


class ModuleBoundaryTests(unittest.TestCase):
    def test_module_imports_only_the_standard_library_and_no_solver_or_scheduler(self):
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(rl))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name.split(".")[0] for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add((node.module or "").split(".")[0])
        self.assertLessEqual(imported, {"__future__", "dataclasses", "collections", "itertools", "typing"})


if __name__ == "__main__":
    unittest.main()
