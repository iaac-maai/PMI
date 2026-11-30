"""Acceptance tests (written first) for ``pmi_core/bim/solid_intersection.py`` (T09 Phase 1).

Written before the module existed (test-first); the module now exists. The API contract is documented in ``tests/geometry_fixtures.py``; the specification is
sections 5.3, 5.4, 6 and 7 of docs/proposals/T09_geometry_assessment_and_proposal.md (rule C).

Rule C: a signed offset s is exactly 0 if |s| <= eps_L; s is computed in float64 from the BUILT
coordinates (N4). The class is decided by topology alone (inside-both cell, coplanar face overlap, touching
boundaries); a volume or area threshold never decides it. eps_L = 1e-6 m is a computational tolerance, NOT
AP-TOL, and nothing here is an engineering approval. Contacts are evidence, never support or dependency.

Run from the repository root with the .venv interpreter:
    .venv/Scripts/python.exe -B -m unittest discover -s tests -p "test_solid_intersection.py"
"""
import csv
import dataclasses
import importlib
import inspect
import json
from pathlib import Path
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import geometry_fixtures as gf  # noqa: E402

EPS = gf.EPS
D_ACH_RECORD = []     # (case label, achieved offset s, expected class, observed class): printed at module teardown
FORBIDDEN_WORDS = ("support", "formwork", "dependen", "predecessor", "successor", "precedence")


def si():
    return importlib.import_module("pmi_core.bim.solid_intersection")


def classify(a, b, **kw):
    return si().classify_pair(a, b, **kw)


def volume_tolerance(expected):
    """Volumes must equal the analytic volume to 1e-12 relative or 1e-14 m3, whichever is larger."""
    return max(1e-12 * abs(expected), 1e-14)


def tearDownModule():
    if D_ACH_RECORD:
        sys.stderr.write("\nT09 boundary table (achieved signed gap s from BUILT coordinates; eps = 1e-6 unless noted)\n")
        for label, s, expected, got in D_ACH_RECORD:
            sys.stderr.write(f"  {label:78s} s={s!r:26} expected={expected:22s} got={got}\n")


def check_case(test, case, **kw):
    """Assert one boundary-table case (class from rule C on d_ach, analytic volume/area) and record d_ach."""
    result = classify(case.a, case.b, eps_len=case.eps, **kw)
    D_ACH_RECORD.append((case.label, case.s, case.expected, result.classification))
    test.assertEqual(result.classification, case.expected, case.label)
    test.assertFalse(result.refused, case.label)
    if case.expected == "OVERLAP":
        test.assertGreater(result.volume_m3, 0.0, case.label)
        test.assertLessEqual(abs(result.volume_m3 - case.analytic_volume), volume_tolerance(case.analytic_volume),
                             (case.label, result.volume_m3, case.analytic_volume))
        test.assertIn(result.overlap_band, ("OVERLAP_SMALL", "OVERLAP_LARGE"))
    else:
        test.assertEqual(result.volume_m3, 0.0, case.label)              # measured volume kept apart from the class
        test.assertIsNone(result.overlap_band)
        if case.analytic_area is not None:
            test.assertLessEqual(abs(result.contact_area_m2 - case.analytic_area), 1e-9,
                                 (case.label, result.contact_area_m2, case.analytic_area))
        if case.expected in ("DISJOINT", "CONTACT_EDGE_OR_POINT"):
            test.assertEqual(result.contact_area_m2, 0.0, case.label)
    return result


class ApiTests(unittest.TestCase):
    def test_constants_and_entry_points_exist(self):
        m = si()
        self.assertEqual(m.EPS_L, 1e-6)
        for name in ("broad_phase", "classify_pair", "qualify_model_pairs"):
            self.assertTrue(callable(getattr(m, name)), name)

    def test_pair_result_fields(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 0, 0]))
        self.assertTrue(dataclasses.is_dataclass(r))
        names = {f.name for f in dataclasses.fields(r)}
        self.assertTrue({"classification", "refused", "volume_m3", "contact_area_m2", "cells", "flags",
                         "overlap_band", "tau_v", "diagnostics"} <= names, names)

    def test_acute_tip_limit_is_documented(self):
        limit = si().ACUTE_TIP_LIMIT
        # Phase 1 closure: an unresolvable tip deeper than eps is refused (fail closed), no longer a contact.
        # Previously: self.assertIn(limit["behaviour"], ("OVERLAP", "CONTACT_EDGE_OR_POINT"))
        self.assertEqual(limit["behaviour"], "UNRESOLVED_PENETRATION")
        self.assertIsInstance(limit["min_resolvable_tip_width_m"], float)
        self.assertGreaterEqual(limit["min_resolvable_tip_width_m"], 0.0)
        self.assertTrue(limit["description"])
        # the documented limit may not hide the 54.7 degree sliver of the proposal (width sqrt(6) d ~ 2.7e-6 at 1.1 eps)
        self.assertLessEqual(limit["min_resolvable_tip_width_m"], 1.1 * EPS * np.sqrt(6.0))


class BroadPhaseTests(unittest.TestCase):
    def test_touching_pair_is_a_candidate(self):
        self.assertEqual(si().broad_phase({"a": gf.cube([0, 0, 0]), "b": gf.cube([1, 0, 0])}), [("a", "b")])

    def test_rule_c_axis_test_uses_the_built_gap(self):
        for factor in (0.9, 1.0, 1.1):
            case = gf.cube_case("gap", factor)
            with self.subTest(factor=factor, s=case.s):
                got = si().broad_phase({"a": case.a, "b": case.b})
                self.assertEqual(got, [("a", "b")] if case.s <= EPS else [])      # rule C: gap <= eps is coincident

    def test_large_gap_is_not_a_candidate(self):
        self.assertEqual(si().broad_phase({"a": gf.cube([0, 0, 0]), "b": gf.cube([1.001, 0, 0])}), [])

    def test_n11_bbox_false_positive_is_a_candidate_even_though_the_solids_are_disjoint(self):
        a, b = gf.n11_pair()
        self.assertTrue(gf.overlap_box_guard_trips(a, b))           # the milestone bbox guard trips ...
        self.assertEqual(si().broad_phase({"a": a, "b": b}), [("a", "b")])   # ... so the narrow phase must decide

    def test_pairs_are_sorted_and_independent_of_insertion_order(self):
        meshes = {"c": gf.cube([0.5, 0, 0]), "a": gf.cube([0, 0, 0]), "b": gf.cube([9, 9, 9])}
        self.assertEqual(si().broad_phase(meshes), [("a", "c")])
        self.assertEqual(si().broad_phase(dict(reversed(list(meshes.items())))), [("a", "c")])

    def test_eps_len_is_a_parameter(self):
        meshes = {"a": gf.cube([0, 0, 0]), "b": gf.cube([1.0 + 5e-4, 0, 0])}
        self.assertEqual(si().broad_phase(meshes), [])
        self.assertEqual(si().broad_phase(meshes, eps_len=1e-3), [("a", "b")])


class NarrowPhaseSyntheticTests(unittest.TestCase):
    def test_n3_touching_face_is_contact_face_with_area_one(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 0, 0]))
        self.assertEqual(r.classification, "CONTACT_FACE")
        self.assertAlmostEqual(r.contact_area_m2, 1.0, delta=1e-12)
        self.assertEqual(r.volume_m3, 0.0)
        self.assertIsNone(r.overlap_band)

    def test_partial_face_contact_area(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 0.5, 0.25]))
        self.assertEqual(r.classification, "CONTACT_FACE")
        self.assertAlmostEqual(r.contact_area_m2, 0.5 * 0.75, delta=1e-12)

    def test_n4_touching_edge_is_contact_edge_or_point(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 1, 0]))
        self.assertEqual((r.classification, r.contact_area_m2, r.volume_m3), ("CONTACT_EDGE_OR_POINT", 0.0, 0.0))

    def test_n4_touching_vertex_is_contact_edge_or_point(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 1, 1]))
        self.assertEqual((r.classification, r.contact_area_m2, r.volume_m3), ("CONTACT_EDGE_OR_POINT", 0.0, 0.0))

    def test_n8_gap_of_one_millimetre_is_disjoint(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1.001, 0, 0]))
        self.assertEqual((r.classification, r.volume_m3, r.contact_area_m2), ("DISJOINT", 0.0, 0.0))

    def test_n9_containment_is_overlap_with_the_contained_volume(self):
        r = classify(gf.cube([0, 0, 0], 3.0), gf.cube([1, 1, 1]))
        self.assertEqual(r.classification, "OVERLAP")
        self.assertLessEqual(abs(r.volume_m3 - 1.0), volume_tolerance(1.0))
        self.assertEqual(r.overlap_band, "OVERLAP_LARGE")
        self.assertEqual(classify(gf.cube([1, 1, 1]), gf.cube([0, 0, 0], 3.0)).classification, "OVERLAP")   # symmetric

    def test_half_overlap_volume(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0]))
        self.assertEqual(r.classification, "OVERLAP")
        self.assertLessEqual(abs(r.volume_m3 - 0.5), volume_tolerance(0.5))

    def test_n5_overlap_of_1e_5_metres_is_detected_with_its_analytic_volume(self):
        case = gf.cube_case("overlap", 10.0)            # nominal depth 1e-5
        self.assertAlmostEqual(case.d_ach, 1e-5, delta=1e-12)
        r = check_case(self, case)
        self.assertEqual(r.overlap_band, "OVERLAP_SMALL")      # 1e-5 <= 1e-3 * 1 m3 (informational only)

    def test_n6_slab_two_micrometres_into_the_column(self):
        case = gf.slab_case("overlap", 2.0)
        self.assertAlmostEqual(case.d_ach, 2e-6, delta=1e-12)
        r = check_case(self, case)
        self.assertLessEqual(abs(r.volume_m3 - 4.05e-7), 1e-12)

    def test_n7_sub_tolerance_overlaps_are_contacts_by_definition(self):
        for depth in (1e-9, 1e-7):
            with self.subTest(family="cube", depth=depth):
                r = classify(gf.cube([0, 0, 0]), gf.cube([1.0 - depth, 0, 0]))
                self.assertEqual(r.classification, "CONTACT_FACE")
                self.assertAlmostEqual(r.contact_area_m2, 1.0, delta=1e-12)
                self.assertEqual(r.volume_m3, 0.0)
            with self.subTest(family="slab", depth=depth):
                case = gf.slab_case("overlap", depth / EPS)
                r = classify(case.a, case.b)
                self.assertEqual(r.classification, "CONTACT_FACE")
                self.assertAlmostEqual(r.contact_area_m2, 0.3825, delta=2e-6)    # area kept (0.3825 - 0.9 d)

    def test_n10_rotated_overlap_matches_the_analytic_polygon_area(self):
        a, b = gf.n10_pair()
        analytic = gf.n10_analytic_volume()
        self.assertAlmostEqual(analytic, 0.2625833, places=7)          # figure quoted in the proposal
        r = classify(a, b)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertLessEqual(abs(r.volume_m3 - analytic), 1e-11)
        self.assertEqual(r.overlap_band, "OVERLAP_LARGE")

    def test_n11_rotated_bbox_overlap_but_disjoint(self):
        a, b = gf.n11_pair()
        r = classify(a, b)
        self.assertEqual((r.classification, r.volume_m3, r.contact_area_m2), ("DISJOINT", 0.0, 0.0))

    def test_nonconvex_l_prism_overlap_with_a_cube_matches_shapely(self):
        from shapely.geometry import Polygon
        l_shape = Polygon([(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)])
        square = Polygon([(0.5, 0.5), (1.5, 0.5), (1.5, 1.5), (0.5, 1.5)])
        analytic = l_shape.intersection(square).area * 0.7             # z overlap [0, 0.7]
        r = classify(gf.l_prism(0.7), gf.box((0.5, 0.5, 0.0), (1.5, 1.5, 1.0)))
        self.assertEqual(r.classification, "OVERLAP")
        self.assertLessEqual(abs(r.volume_m3 - analytic), volume_tolerance(analytic))
        self.assertAlmostEqual(analytic, 0.525, places=12)

    def test_cube_in_the_notch_of_the_l_prism_touches_two_walls(self):
        r = classify(gf.l_prism(0.7), gf.box((1.0, 1.0, 0.0), (2.0, 2.0, 1.0)))
        self.assertEqual(r.classification, "CONTACT_FACE")
        self.assertAlmostEqual(r.contact_area_m2, 2 * 1.0 * 0.7, delta=1e-12)

    def test_cube_floating_in_the_notch_is_disjoint_although_the_bboxes_overlap(self):
        a, b = gf.l_prism(0.7), gf.box((1.2, 1.2, 0.0), (1.8, 1.8, 0.5))
        self.assertTrue(gf.overlap_box_guard_trips(a, b))
        self.assertEqual(classify(a, b).classification, "DISJOINT")

    def test_small_cube_inside_an_l_arm_is_contained(self):
        r = classify(gf.l_prism(0.7), gf.box((0.1, 1.2, 0.1), (0.4, 1.5, 0.4)))
        self.assertEqual(r.classification, "OVERLAP")
        self.assertLessEqual(abs(r.volume_m3 - 0.027), volume_tolerance(0.027))

    def test_eps_len_is_a_parameter_of_the_coincidence_rule(self):
        a, b = gf.cube([0, 0, 0]), gf.cube([1.0 - 1e-6, 0, 0])             # depth ~1e-6
        self.assertEqual(classify(a, b, eps_len=1e-5).classification, "CONTACT_FACE")
        self.assertEqual(classify(a, b, eps_len=1e-7).classification, "OVERLAP")

    def test_unqualified_operand_is_refused_not_classified_and_does_not_raise(self):
        bad, _ = gf.bad_meshes()["M1_open"]
        r = classify(bad, gf.cube([1, 0, 0]))
        self.assertEqual(r.classification, "UNQUALIFIED_OPERAND")
        self.assertTrue(r.refused)
        r = classify(gf.cube([1, 0, 0]), gf.bad_meshes()["M7_poke"][0])
        self.assertEqual(r.classification, "UNQUALIFIED_OPERAND")

    def test_result_is_deterministic_and_symmetric_in_class_and_volume(self):
        a, b = gf.n10_pair()
        r1, r2, r3 = classify(a, b), classify(a, b), classify(b, a)
        self.assertEqual(r1, r2)
        self.assertEqual((r1.classification, r1.contact_area_m2), (r3.classification, r3.contact_area_m2))
        self.assertLessEqual(abs(r1.volume_m3 - r3.volume_m3), 1e-14)

    def test_inputs_are_not_mutated(self):
        a, b = gf.n10_pair()
        a0, b0 = (a[0].copy(), a[1].copy()), (b[0].copy(), b[1].copy())
        classify(a, b)
        np.testing.assert_array_equal(a[0], a0[0]); np.testing.assert_array_equal(a[1], a0[1])
        np.testing.assert_array_equal(b[0], b0[0]); np.testing.assert_array_equal(b[1], b0[1])


class RuleCBoundaryTableTests(unittest.TestCase):
    """Section 7 item 2a: three families x {0.9, 1.0, 1.1} eps x {overlap, gap}; the expected class is derived
    from the achieved offset (built coordinates) under rule C and d_ach is recorded (see tearDownModule)."""

    FACTORS = (0.9, 1.0, 1.1)

    def run_family(self, name):
        for side in ("overlap", "gap"):
            for factor in self.FACTORS:
                case = gf.FAMILIES[name](side, factor)
                with self.subTest(case=case.label):
                    check_case(self, case)

    def test_family_unit_cubes(self):
        self.run_family("unit_cube")

    def test_family_s4_slab_shift_on_the_in_code_replica(self):
        self.run_family("s4_slab")

    def test_family_oblique_sliver(self):
        self.run_family("oblique_sliver")

    def test_nominal_values_reproduce_the_float64_facts_of_the_proposal(self):
        # N4 note: the achieved offsets, not the nominal literals, define the expected class.
        self.assertEqual(gf.cube_case("overlap", 1.0).s, -1.0000000000287557e-06)
        self.assertEqual(gf.cube_case("gap", 1.0).s, 9.999999999177334e-07)
        self.assertEqual(gf.slab_case("overlap", 1.0).s, -1.000000000139778e-06)
        self.assertEqual(gf.slab_case("gap", 1.0).s, 1.000000000139778e-06)
        self.assertGreater(abs(gf.cube_case("overlap", 1.0).s), EPS)       # overlap rounds above eps
        self.assertLessEqual(gf.cube_case("gap", 1.0).s, EPS)              # cube gap rounds BELOW eps
        self.assertGreater(gf.slab_case("gap", 1.0).s, EPS)                # slab gap rounds above eps

    def test_nf9_s4_slab_shifted_by_1e_6_is_an_overlap_not_a_contact(self):
        case = gf.slab_case("overlap", 1.0)
        r = check_case(self, case)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertAlmostEqual(r.volume_m3, 2.025e-7, delta=1e-12)         # the prototype wrongly reported volume 0
        self.assertAlmostEqual(case.analytic_volume, 0.45 * 0.45 * case.d_ach, delta=1e-20)

    def test_nf9_at_eps_1e_5_slab_shifted_by_1e_5_is_an_overlap(self):
        case = gf.slab_case("overlap", 1.0, eps=1e-5)
        self.assertEqual(case.s, -1.0000000000065512e-05)
        self.assertGreater(abs(case.s), 1e-5)
        r = check_case(self, case)
        self.assertAlmostEqual(r.volume_m3, 2.025e-6, delta=1e-11)
        self.assertEqual(r.classification, "OVERLAP")

    def test_cube_boundary_at_eps_1e_5(self):
        for side in ("overlap", "gap"):
            for factor in self.FACTORS:
                case = gf.cube_case(side, factor, eps=1e-5)
                with self.subTest(case=case.label):
                    check_case(self, case)

    def test_oblique_sliver_boundary_at_eps_1e_5(self):
        for side in ("overlap", "gap"):
            for factor in self.FACTORS:
                case = gf.sliver_case(side, factor, eps=1e-5)
                with self.subTest(case=case.label):
                    check_case(self, case)

    def test_classification_level_is_identical_across_families_away_from_the_float_boundary(self):
        def level(case):
            r = classify(case.a, case.b, eps_len=case.eps)
            return "OVERLAP" if r.classification == "OVERLAP" else "CONTACT_OR_DISJOINT" \
                if r.classification == "DISJOINT" else "CONTACT"
        for side, factor, expected in (("overlap", 0.9, "CONTACT"), ("overlap", 1.1, "OVERLAP"), ("gap", 0.9, "CONTACT")):
            with self.subTest(side=side, factor=factor):
                levels = {name: level(fn(side, factor)) for name, fn in gf.FAMILIES.items()}
                self.assertEqual(set(levels.values()), {expected}, levels)

    def test_contact_sub_class_per_family_is_face_for_cubes_and_slab_and_edge_or_point_for_the_sliver(self):
        cube, slab, sliver = gf.cube_case("overlap", 0.9), gf.slab_case("overlap", 0.9), gf.sliver_case("overlap", 0.9)
        self.assertEqual(classify(cube.a, cube.b).classification, "CONTACT_FACE")
        self.assertEqual(classify(slab.a, slab.b).classification, "CONTACT_FACE")
        self.assertEqual(classify(sliver.a, sliver.b).classification, "CONTACT_EDGE_OR_POINT")

    def test_gap_beyond_eps_is_per_family(self):
        self.assertEqual(classify(*[getattr(gf.cube_case("gap", 1.1), k) for k in "ab"]).classification, "DISJOINT")
        self.assertEqual(classify(*[getattr(gf.sliver_case("gap", 1.1), k) for k in "ab"]).classification, "DISJOINT")
        slab = gf.slab_case("gap", 1.1)
        r = classify(slab.a, slab.b)
        self.assertEqual(r.classification, "CONTACT_FACE")                 # vertical notch walls (offset 0) still touch
        self.assertAlmostEqual(r.contact_area_m2, 0.18, delta=2e-6)

    def test_contact_area_is_continuous_within_the_tolerance_band(self):
        for factor in (0.0, 0.25, 0.5, 0.75, 0.9):
            for side in ("overlap", "gap"):
                cube, slab = gf.cube_case(side, factor), gf.slab_case(side, factor)
                with self.subTest(side=side, factor=factor):
                    self.assertEqual(classify(cube.a, cube.b).classification, "CONTACT_FACE")
                    self.assertAlmostEqual(classify(cube.a, cube.b).contact_area_m2, 1.0, delta=1e-12)
                    r = classify(slab.a, slab.b)
                    self.assertEqual(r.classification, "CONTACT_FACE")
                    self.assertAlmostEqual(r.contact_area_m2, 0.3825, delta=0.9 * EPS * 1.5 + 1e-12)
                    self.assertAlmostEqual(r.contact_area_m2, slab.analytic_area, delta=1e-9)

    def test_acute_tip_sliver_asserts_the_documented_limit(self):
        base, needle, s, width = gf.needle_case(1.5)
        self.assertLess(s, -EPS)                       # the apex IS deeper than eps ...
        self.assertLess(width, EPS)                    # ... but the tip is narrower than eps at that depth
        limit = si().ACUTE_TIP_LIMIT
        r = classify(base, needle)
        # Phase 1 closure: the unresolved tip is refused (fail closed). Previously: self.assertFalse(r.refused)
        self.assertTrue(r.refused)
        self.assertEqual(r.classification, limit["behaviour"], limit)
        # Previously guarded by `if limit["behaviour"] == "CONTACT_EDGE_OR_POINT":`; now unconditional
        self.assertLess(width, limit["min_resolvable_tip_width_m"])
        # a wide enough tip (the 54.7 degree sliver) is always resolved
        wide = gf.sliver_case("overlap", 1.1)
        self.assertGreater(np.sqrt(6.0) * wide.d_ach, limit["min_resolvable_tip_width_m"])
        self.assertEqual(classify(wide.a, wide.b).classification, "OVERLAP")


@unittest.skipUnless(gf.REGISTERED["S4_V2"][0].is_file(), "S4 V2 IFC absent from this checkout")
class RuleCBoundaryOnRealS4MeshesTests(unittest.TestCase):
    """The same C01 / S01 slab family on the tessellated S4 V2 file meshes (hash-checked first)."""

    @classmethod
    def setUpClass(cls):
        gf.require_registered("S4_V2")
        cls.meshes = gf.world_meshes(gf.REGISTERED["S4_V2"][0])

    def case(self, side, factor, eps=EPS):
        return gf.slab_case(side, factor, eps=eps, column=self.meshes["C01"], slab=self.meshes["S01"])

    def test_boundary_table(self):
        for side in ("overlap", "gap"):
            for factor in (0.9, 1.0, 1.1):
                case = self.case(side, factor)
                with self.subTest(case=case.label):
                    check_case(self, case)

    def test_underside_and_shaft_top_levels_are_the_documented_ones(self):
        self.assertEqual(sorted(set(np.unique(self.meshes["C01"][0][:, 2]).tolist())), [0.0, 3.0, 3.3, 3.5])
        self.assertEqual(self.meshes["S01"][0][:, 2].min(), 3.3)
        self.assertEqual(self.case("overlap", 1.0).s, -1.000000000139778e-06)

    def test_nf9_on_the_file_meshes_at_both_tolerances(self):
        r = classify(self.case("overlap", 1.0).a, self.case("overlap", 1.0).b)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertAlmostEqual(r.volume_m3, 2.025e-7, delta=1e-12)
        case = self.case("overlap", 1.0, eps=1e-5)
        r = classify(case.a, case.b, eps_len=1e-5)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertAlmostEqual(r.volume_m3, 2.025e-6, delta=1e-11)


class TauVAndThresholdIndependenceTests(unittest.TestCase):
    def test_tau_v_is_eps_times_the_largest_face_of_the_overlap_box(self):
        slab = gf.slab_case("overlap", 1.1)
        self.assertAlmostEqual(classify(slab.a, slab.b).tau_v, EPS * 0.45 * 0.45, delta=1e-15)     # ~2.0e-7 m3
        cube = gf.cube_case("overlap", 10.0)
        self.assertAlmostEqual(classify(cube.a, cube.b).tau_v, EPS * 1.0, delta=1e-15)
        cube5 = gf.cube_case("overlap", 1.1, eps=1e-5)
        self.assertAlmostEqual(classify(cube5.a, cube5.b, eps_len=1e-5).tau_v, 1e-5, delta=1e-14)

    def test_thin_overlap_below_tau_v_is_still_overlap_and_is_flagged_never_reclassified(self):
        sliver = gf.sliver_case("overlap", 1.1)
        r = classify(sliver.a, sliver.b)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertGreater(r.volume_m3, 0.0)
        self.assertLess(r.volume_m3, r.tau_v * 1e-6)           # volume is ~1e-18 against tau_v ~ 1e-6 x area
        self.assertIn("thin_overlap_below_tau_v", r.flags)

    def test_flag_is_present_exactly_when_volume_is_at_or_below_tau_v(self):
        cases = [gf.sliver_case("overlap", 1.1), gf.sliver_case("overlap", 1.0), gf.slab_case("overlap", 1.1),
                 gf.cube_case("overlap", 1.1), gf.cube_case("overlap", 10.0), gf.cube_case("overlap", 1000.0)]
        for case in cases:
            with self.subTest(case=case.label):
                r = classify(case.a, case.b)
                self.assertEqual(r.classification, "OVERLAP")
                self.assertEqual("thin_overlap_below_tau_v" in r.flags, r.volume_m3 <= r.tau_v)

    def test_plain_overlaps_and_contacts_carry_no_thin_flag(self):
        for a, b in ((gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0])), (gf.cube([0, 0, 0]), gf.cube([1, 0, 0]))):
            self.assertNotIn("thin_overlap_below_tau_v", classify(a, b).flags)

    def test_class_does_not_change_with_the_measured_volume(self):
        classes = set()
        volumes = []
        for depth in (1.1e-6, 1e-5, 1e-4, 1e-3, 1e-2, 0.25, 0.9):
            r = classify(gf.cube([0, 0, 0]), gf.cube([1.0 - depth, 0, 0]))
            classes.add(r.classification)
            volumes.append(r.volume_m3)
        sliver = classify(*[getattr(gf.sliver_case("overlap", 1.1), k) for k in "ab"])
        classes.add(sliver.classification)
        volumes.append(sliver.volume_m3)
        self.assertEqual(classes, {"OVERLAP"})
        self.assertGreater(max(volumes) / min(volumes), 1e17)    # 17 orders of magnitude, one class

    def test_overlap_band_is_informational_and_follows_one_per_mille_of_the_smaller_volume(self):
        small = classify(gf.cube([0, 0, 0]), gf.cube([1.0 - 5e-4, 0, 0]))
        large = classify(gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0]))
        self.assertEqual((small.classification, small.overlap_band), ("OVERLAP", "OVERLAP_SMALL"))
        self.assertEqual((large.classification, large.overlap_band), ("OVERLAP", "OVERLAP_LARGE"))

    def test_measured_volumes_are_kept_separate_from_classes(self):
        for case in (gf.cube_case("overlap", 0.9), gf.cube_case("gap", 1.1), gf.sliver_case("overlap", 0.9)):
            r = classify(case.a, case.b)
            self.assertNotEqual(r.classification, "OVERLAP")
            self.assertEqual(r.volume_m3, 0.0)

    def test_source_never_compares_a_volume_with_tau_v_to_decide_a_class(self):
        # Heuristic source inspection (the behavioural tests above are the real proof): any statement that
        # compares a volume with tau_v may only set the diagnostic flag, never a class or a return.
        source = inspect.getsource(si())
        lines = source.splitlines()
        pattern = re.compile(r"(vol\w*)\s*(<=|<|>=|>)\s*[\w.]*tau|[\w.]*tau\w*\s*(<=|<|>=|>)\s*(vol\w*)")
        hits = [i for i, line in enumerate(lines) if pattern.search(line) and not line.lstrip().startswith("#")]
        for i in hits:
            window = " ".join(lines[i:i + 2])
            self.assertNotRegex(window, r"CONTACT|DISJOINT|\bOVERLAP\b|classification|\breturn\b", lines[i])
            self.assertIn("flag", window.lower(), lines[i])


class CellBudgetTests(unittest.TestCase):
    def test_budget_overflow_refuses_the_pair_fail_closed(self):
        a, b = gf.n10_pair()
        self.assertEqual(classify(a, b).classification, "OVERLAP")                  # default budget is enough
        r = classify(a, b, max_cells=1)
        self.assertEqual(r.classification, "CELL_BUDGET_EXCEEDED")
        self.assertTrue(r.refused)
        self.assertEqual(r.volume_m3, 0.0)

    def test_budget_overflow_refuses_the_model(self):
        a, b = gf.n10_pair()
        ok = si().qualify_model_pairs({"a": a, "b": b})
        self.assertFalse(ok.qualified)                         # an overlap refuses on its own ...
        r = si().qualify_model_pairs({"a": a, "b": b}, max_cells=1)
        self.assertFalse(r.qualified)
        self.assertEqual(r.counts.get("CELL_BUDGET_EXCEEDED"), 1)
        self.assertNotIn("OVERLAP", r.counts)                  # ... but is reported as budget overflow, not a guess

    def test_budget_overflow_on_a_nonconvex_operand(self):
        a, b = gf.l_prism(0.7), gf.box((0.5, 0.5, 0.0), (1.5, 1.5, 1.0))     # L walls at x = 1, y = 1 split the clip box
        self.assertEqual(classify(a, b).classification, "OVERLAP")
        self.assertEqual(classify(a, b, max_cells=1).classification, "CELL_BUDGET_EXCEEDED")


class ModelGateTests(unittest.TestCase):
    def test_touching_and_gapped_bodies_qualify(self):
        meshes = {"g1": gf.cube([0, 0, 0]), "g2": gf.cube([1, 0, 0]), "g3": gf.cube([5, 0, 0])}
        r = si().qualify_model_pairs(meshes)
        self.assertTrue(r.qualified)
        self.assertEqual(set(r.pairs), {("g1", "g2"), ("g1", "g3"), ("g2", "g3")})   # every unordered pair, sorted ids
        self.assertEqual(dict(r.counts), {"CONTACT_FACE": 1, "DISJOINT": 2})
        self.assertEqual(r.pairs[("g1", "g3")].cells, 0)
        self.assertEqual(set(r.operands), set(meshes))
        self.assertTrue(all(o.qualified for o in r.operands.values()))

    def test_any_overlap_refuses_the_model(self):
        r = si().qualify_model_pairs({"a": gf.cube([0, 0, 0]), "b": gf.cube([0.5, 0, 0]), "c": gf.cube([9, 0, 0])})
        self.assertFalse(r.qualified)
        self.assertEqual(r.counts["OVERLAP"], 1)

    def test_an_unqualified_operand_refuses_the_model_with_its_own_refusal_code(self):
        bad, _ = gf.bad_meshes()["M1_open"]
        r = si().qualify_model_pairs({"ok": gf.cube([0, 0, 0]), "bad": bad})
        self.assertFalse(r.qualified)
        self.assertEqual(r.pairs[("bad", "ok")].classification, "UNQUALIFIED_OPERAND")
        self.assertEqual(r.operands["bad"].refusal_code, "OPEN_OR_NONMANIFOLD_EDGE")

    def test_element_ids_are_opaque_and_unchanged(self):
        ids = ("1jDfy2fQH9nBXjhIVyA3uV", "24tlOXPMzBDvZ1gGEvOkty$")           # IFC GlobalId-shaped keys
        r = si().qualify_model_pairs({ids[0]: gf.cube([0, 0, 0]), ids[1]: gf.cube([1, 0, 0])})
        self.assertEqual(list(r.pairs), [tuple(sorted(ids))])

    def test_model_report_is_json_serialisable_and_labelled(self):
        r = si().qualify_model_pairs({"a": gf.cube([0, 0, 0]), "b": gf.cube([1, 0, 0])})
        document = r.to_dict()
        json.dumps(document)
        self.assertEqual(document["scope"], "hypothetical_fixture_only")
        self.assertIs(document["real_project_eligible"], False)
        self.assertEqual(document["tolerance"]["eps_len_m"], 1e-6)
        self.assertEqual(document["tolerance"]["rule"], "C")
        self.assertIn("not AP-TOL", document["tolerance"]["label"])

    def test_contacts_never_produce_support_formwork_or_dependency_fields(self):
        r = si().qualify_model_pairs({"a": gf.cube([0, 0, 0]), "b": gf.cube([1, 0, 0])})
        names = [f.name for f in dataclasses.fields(r)] + [f.name for f in dataclasses.fields(r.pairs[("a", "b")])]

        def keys(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    yield str(k)
                    yield from keys(v)
            elif isinstance(node, (list, tuple)):
                for v in node:
                    yield from keys(v)
        names += list(keys(r.to_dict()))
        for name in names:
            for word in FORBIDDEN_WORDS:
                self.assertNotIn(word, name.lower(), name)
        for flag in r.pairs[("a", "b")].flags:
            for word in FORBIDDEN_WORDS:
                self.assertNotIn(word, flag.lower())


class KernelCrossCheckTests(unittest.TestCase):
    """OpenCASCADE IfcBooleanResult(INTERSECTION) as an independent cross-check (ifcopenshell 0.9.0.post1)."""

    @classmethod
    def setUpClass(cls):
        try:
            cls.scratch = gf.Scratch()
        except Exception as exc:    # noqa: BLE001
            raise unittest.SkipTest(f"ifcopenshell scratch model unavailable: {exc}")

    def occ(self, a, b, library="opencascade"):
        return self.scratch.intersection_volume(a, b, library)

    def test_deep_overlaps_agree_with_opencascade_within_1e_9(self):
        n10 = gf.n10_pair()
        pairs = {"cube 1e-3 deep": (gf.cube([0, 0, 0]), gf.cube([1 - 1e-3, 0, 0])),
                 "cube half": (gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0])),
                 "containment N9": (gf.cube([0, 0, 0], 3.0), gf.cube([1, 1, 1])),
                 "rotated N10": n10,
                 "nonconvex L with cube": (gf.l_prism(0.7), gf.box((0.5, 0.5, 0.0), (1.5, 1.5, 1.0))),
                 "S4-like slab 1 mm into column": (gf.s4_like_column(),
                                                   (gf.s4_like_slab()[0] + [0, 0, -1e-3], gf.s4_like_slab()[1]))}
        for name, (a, b) in pairs.items():
            with self.subTest(pair=name):
                r = classify(a, b)
                self.assertEqual(r.classification, "OVERLAP")
                self.assertLessEqual(abs(r.volume_m3 - self.occ(a, b)), 1e-9)

    def test_contacts_report_zero_volume_in_opencascade_and_are_not_overlaps_in_pmi(self):
        pairs = {"cubes face": (gf.cube([0, 0, 0]), gf.cube([1, 0, 0])),
                 "cubes edge": (gf.cube([0, 0, 0]), gf.cube([1, 1, 0])),
                 "S4-like column / slab": (gf.s4_like_column(), gf.s4_like_slab()),
                 "L notch": (gf.l_prism(0.7), gf.box((1.0, 1.0, 0.0), (2.0, 2.0, 1.0)))}
        for name, (a, b) in pairs.items():
            with self.subTest(pair=name):
                self.assertTrue(classify(a, b).classification.startswith("CONTACT"))
                self.assertLessEqual(self.occ(a, b), 1e-12)

    def test_opencascade_is_blind_to_1e_5_overlaps_but_the_pmi_narrow_phase_is_not(self):
        a, b = gf.cube([0, 0, 0]), gf.cube([1 - 1e-5, 0, 0])
        self.assertLessEqual(self.occ(a, b), 1e-9)                 # recorded kernel limitation (R5): OCC reports 0
        r = classify(a, b)
        self.assertEqual(r.classification, "OVERLAP")
        self.assertAlmostEqual(r.volume_m3, 1e-5, delta=1e-12)

    def test_cgal_dilation_bias_is_recorded_so_a_kernel_change_is_noticed(self):
        try:
            touching = self.occ(gf.cube([0, 0, 0]), gf.cube([1, 0, 0]), "cgal")
            deep = self.occ(gf.cube([0, 0, 0]), gf.cube([1 - 1e-3, 0, 0]), "cgal")
        except Exception as exc:    # noqa: BLE001
            self.skipTest(f"cgal geometry library unavailable: {exc}")
        sys.stderr.write(f"\nCGAL bias (ifcopenshell 0.9.0.post1): touching cubes -> {touching!r} m3; "
                         f"overlap 1e-3 -> excess {deep - 1e-3!r} m3\n")
        self.assertTrue(5e-6 <= touching <= 5e-5, touching)       # systematic positive bias ~1e-5 per m2 of contact
        self.assertTrue(5e-6 <= deep - 1e-3 <= 5e-5, deep)


class S4IntegrationTests(unittest.TestCase):
    """Read-only integration on the teammate S4 / S1 files (hash-checked first; skip if absent)."""

    @classmethod
    def load(cls, key):
        gf.require_registered(key)
        meshes = gf.world_meshes(gf.REGISTERED[key][0])
        return meshes, si().qualify_model_pairs(meshes)

    @staticmethod
    def register(version):
        if not gf.CONTACT_REGISTER.is_file():
            raise unittest.SkipTest(f"contact register absent: {gf.CONTACT_REGISTER}")
        with gf.CONTACT_REGISTER.open(encoding="utf-8") as handle:
            rows = [r for r in csv.DictReader(handle) if r["version"] == version]
        areas = {}
        for r in rows:
            key = tuple(sorted((r["element_a"], r["element_b"])))
            areas[key] = areas.get(key, 0.0) + float(r["contact_area_m2"])
        return rows, areas

    def check_s4(self, key, version, area_total, register_rows):
        meshes, model = self.load(key)
        rows, areas = self.register(version)
        self.assertEqual(len(rows), register_rows)                  # register surface rows (V1 16, V2 24)
        self.assertEqual(len(areas), 16)                            # ... aggregated to 16 element pairs in both versions
        self.assertTrue(model.qualified)
        self.assertEqual(model.counts.get("OVERLAP", 0), 0)
        self.assertEqual(dict(model.counts), {"CONTACT_FACE": 16, "DISJOINT": 20})
        self.assertEqual(len(model.pairs), 36)
        self.assertTrue(all(o.qualified for o in model.operands.values()))
        contacts = {k: v for k, v in model.pairs.items() if v.classification == "CONTACT_FACE"}
        self.assertEqual(set(contacts), set(areas))                 # the same 16 pairs as Nandini's register
        for pair, expected in areas.items():
            self.assertLessEqual(abs(contacts[pair].contact_area_m2 - expected), 1e-9, pair)
            self.assertEqual(contacts[pair].volume_m3, 0.0)
        self.assertLessEqual(abs(sum(p.contact_area_m2 for p in contacts.values()) - area_total), 1e-9)
        for pair in contacts.values():
            self.assertFalse(pair.refused)
        return meshes, model

    def test_p1_s4_v1_qualifies_with_16_face_contacts_and_no_overlap(self):
        self.check_s4("S4_V1", "V1", 8.08, 16)

    def test_p2_s4_v2_qualifies_with_16_contact_pairs_24_register_rows_and_no_overlap(self):
        meshes, model = self.check_s4("S4_V2", "V2", 8.85, 24)
        for column in ("C01", "C02", "C03", "C04"):
            pair = model.pairs[(column, "S01")]
            self.assertEqual(pair.classification, "CONTACT_FACE")
            self.assertAlmostEqual(pair.contact_area_m2, 0.3825, delta=1e-9)       # 0.09 + 0.09 + 0.2025
            self.assertTrue(gf.overlap_box_guard_trips(meshes[column], meshes["S01"]))   # the bbox guard's false positive

    def test_n1_s1_v1_is_refused_with_exactly_20_overlaps_summing_to_1_853(self):
        self.check_s1("S1_V1", "V1", 1.853)

    def test_n2_s1_v2_is_refused_with_exactly_20_overlaps_summing_to_1_947(self):
        self.check_s1("S1_V2", "V2", 1.947)

    def check_s1(self, key, version, total):
        meshes, model = self.load(key)
        self.assertFalse(model.qualified)
        self.assertEqual(model.counts.get("OVERLAP"), 20)
        overlaps = {k: v for k, v in model.pairs.items() if v.classification == "OVERLAP"}
        self.assertLessEqual(abs(sum(v.volume_m3 for v in overlaps.values()) - total), 1e-9)
        self.assertTrue(all(v.overlap_band == "OVERLAP_LARGE" for v in overlaps.values()))
        self.assertTrue(all(o.qualified for o in model.operands.values()))      # each S1 body is a valid box
        for pair in model.pairs.values():
            if pair.classification != "OVERLAP":
                self.assertIn(pair.classification, ("DISJOINT", "CONTACT_FACE", "CONTACT_EDGE_OR_POINT"))
        if gf.PAIRWISE_REPORT.is_file():                                          # Ahmed's per-pair original volumes
            expected = {}
            with gf.PAIRWISE_REPORT.open(encoding="utf-8") as handle:
                report_rows = list(csv.DictReader(handle))
            for row in report_rows:
                if row["version"] == version and float(row["original_intersection_m3"]) > 0:
                    expected[tuple(sorted(row["pair"].split("-")))] = float(row["original_intersection_m3"])
            self.assertEqual(set(overlaps), set(expected))
            for pair, volume in expected.items():
                self.assertLessEqual(abs(overlaps[pair].volume_m3 - volume), 1e-9, pair)

    def test_s1_overlaps_agree_with_opencascade_pair_by_pair(self):
        try:
            scratch = gf.Scratch()
        except Exception as exc:    # noqa: BLE001
            self.skipTest(f"ifcopenshell scratch model unavailable: {exc}")
        for key in ("S1_V1", "S1_V2"):
            meshes, model = self.load(key)
            for (a, b), pair in model.pairs.items():
                if pair.classification == "OVERLAP":
                    with self.subTest(file=key, pair=(a, b)):
                        self.assertLessEqual(abs(pair.volume_m3 - scratch.intersection_volume(meshes[a], meshes[b])), 1e-9)

    def test_s4_contacts_are_zero_in_opencascade(self):
        try:
            scratch = gf.Scratch()
        except Exception as exc:    # noqa: BLE001
            self.skipTest(f"ifcopenshell scratch model unavailable: {exc}")
        meshes, model = self.load("S4_V1")
        for (a, b), pair in model.pairs.items():
            if pair.classification == "CONTACT_FACE":
                with self.subTest(pair=(a, b)):
                    self.assertLessEqual(scratch.intersection_volume(meshes[a], meshes[b]), 1e-12)


class VerifierAdditionsTests(unittest.TestCase):
    """Appended after the independent verifier's CONDITIONAL PASS (V3, N1, N2)."""

    def test_v3_s4_v2_file_contacts_are_zero_in_opencascade(self):
        try:
            scratch = gf.Scratch()
        except Exception as exc:    # noqa: BLE001
            self.skipTest(f"ifcopenshell scratch model unavailable: {exc}")
        gf.require_registered("S4_V2")
        meshes = gf.world_meshes(gf.REGISTERED["S4_V2"][0])
        model = si().qualify_model_pairs(meshes)
        contacts = [k for k, p in model.pairs.items() if p.classification.startswith("CONTACT")]
        self.assertEqual(len(contacts), 16)
        for a, b in contacts:
            with self.subTest(pair=(a, b)):
                self.assertLessEqual(scratch.intersection_volume(meshes[a], meshes[b]), 1e-12)

    def test_n1_sub_tolerance_face_strip_is_not_a_face_contact(self):
        a, b = gf.sub_tolerance_face_strip_pair()
        r = classify(a, b)
        self.assertEqual((r.classification, r.contact_area_m2, r.volume_m3), ("CONTACT_EDGE_OR_POINT", 0.0, 0.0))

    def test_n1_offset_exactly_eps_in_float64_is_coincident(self):
        a, b = gf.exact_eps_offset_pair()
        s = float(b[0][:, 0].min() - a[0][:, 0].max())
        self.assertEqual(s, EPS)                                   # exactly eps in the built coordinates
        self.assertEqual(si().broad_phase({"a": a, "b": b}), [("a", "b")])
        r = classify(a, b)
        self.assertEqual(r.classification, "CONTACT_FACE")
        self.assertAlmostEqual(r.contact_area_m2, 1.0, delta=1e-12)

    def test_n1_one_element_model_with_a_refused_mesh_is_not_qualified(self):
        bad, _ = gf.bad_meshes()["M1_open"]
        r = si().qualify_model_pairs({"only": bad})
        self.assertFalse(r.qualified)
        self.assertEqual(r.pairs, {})
        self.assertEqual(r.operands["only"].refusal_code, "OPEN_OR_NONMANIFOLD_EDGE")

    def test_n2_acute_tip_limit_follows_eps_len(self):
        for eps in (1e-6, 1e-5, 1e-7):
            with self.subTest(eps=eps):
                self.assertEqual(si().acute_tip_limit(eps)["min_resolvable_tip_width_m"], eps)
        self.assertEqual(si().ACUTE_TIP_LIMIT, si().acute_tip_limit(si().EPS_L))
        document = si().qualify_model_pairs({"a": gf.cube([0, 0, 0])}, eps_len=1e-5).to_dict()
        self.assertEqual(document["tolerance"]["acute_tip_limit"]["min_resolvable_tip_width_m"], 1e-5)

    def test_n3_plane_sign_is_canonical_for_tilted_normals(self):
        # a cube rotated 45 degrees has near-tied normal components; the touching contact must still merge
        a = gf.cube([-0.5, -0.5, 0.0])
        a = (a[0] @ gf.rotation_z(45).T, a[1])
        b = (a[0] + [np.sqrt(0.5), np.sqrt(0.5), 0.0], a[1])     # translated by one face width along (1, 1)
        r = classify(a, b)
        self.assertEqual(r.classification, "CONTACT_FACE")
        self.assertAlmostEqual(r.contact_area_m2, 1.0, delta=1e-9)


# ============================================================================= Phase 1 closure (appended)
HARMLESS = ("CONTACT_FACE", "CONTACT_EDGE_OR_POINT", "DISJOINT")


def penetration(result):
    return result.diagnostics.get("penetration") or {}


class FourOutcomeTests(unittest.TestCase):
    """Task 1: (a) contact within rule C, (b) measured positive volume, (c) numerically unresolved penetration,
    (d) unsupported geometry. Each is reported explicitly; (c) and (d) are refused and fail the model gate."""

    def test_outcomes_and_class_sets_are_declared(self):
        m = si()
        self.assertIn("UNRESOLVED_PENETRATION", m.REFUSED_CLASSES)
        self.assertNotIn("UNRESOLVED_PENETRATION", m.ALLOWED_CLASSES)
        self.assertEqual(set(m.OUTCOMES), {"CONTACT_OR_DISJOINT_WITHIN_RULE_C", "MEASURED_POSITIVE_INTERSECTION",
                                           "UNRESOLVED_PENETRATION", "UNSUPPORTED_GEOMETRY"})

    def test_each_outcome_is_reported_on_the_pair_and_in_the_model_report(self):
        base, needle, _ = gf.needle_pair(1e-4, 3e-8)
        bad, _ = gf.bad_meshes()["M1_open"]
        cases = {"CONTACT_OR_DISJOINT_WITHIN_RULE_C": (gf.cube([0, 0, 0]), gf.cube([1, 0, 0])),
                 "MEASURED_POSITIVE_INTERSECTION": (gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0])),
                 "UNRESOLVED_PENETRATION": (base, needle),
                 "UNSUPPORTED_GEOMETRY": (bad, gf.cube([1, 0, 0]))}
        for outcome, (a, b) in cases.items():
            with self.subTest(outcome=outcome):
                r = classify(a, b)
                self.assertEqual(r.outcome, outcome)
                self.assertEqual(r.to_dict()["outcome"], outcome)
                self.assertEqual(r.refused, outcome in ("UNRESOLVED_PENETRATION", "UNSUPPORTED_GEOMETRY"))
        self.assertEqual(classify(gf.cube([0, 0, 0]), gf.cube([5, 0, 0])).outcome, "CONTACT_OR_DISJOINT_WITHIN_RULE_C")
        self.assertEqual(classify(*gf.n10_pair(), max_cells=1).outcome, "UNSUPPORTED_GEOMETRY")


class UnresolvedPenetrationTests(unittest.TestCase):
    """Task 1 negative controls: a penetration deeper than eps that rule C cannot resolve into an inside-both cell
    must never be reported as a harmless contact."""

    def assert_unresolved(self, a, b, depth, label):
        r = classify(a, b)
        self.assertEqual(r.classification, "UNRESOLVED_PENETRATION", label)
        self.assertTrue(r.refused, label)
        self.assertEqual((r.volume_m3, r.contact_area_m2, r.overlap_band), (0.0, 0.0, None), label)
        info = penetration(r)
        self.assertTrue(info["detected"], label)
        self.assertLessEqual(abs(info["max_penetration_depth_m"] - depth), 1e-12, (label, info))
        self.assertGreater(info["max_penetration_depth_m"], EPS, label)
        self.assertEqual(info["rule_c_inside_both_cells"], 0, label)
        self.assertTrue(info["search_complete"], label)
        self.assertEqual(len(info["deepest_point_m"]), 3, label)
        return r

    def test_needle_width_3e_8_depth_1e_4_is_unresolved_penetration(self):
        base, needle, s = gf.needle_pair(1e-4, 3e-8)
        self.assertEqual(s, -1e-4)
        r = self.assert_unresolved(base, needle, 1e-4, "needle 3e-8 / 1e-4")
        width = penetration(r)["unresolved_section_width_m"]
        self.assertIsNotNone(width)
        self.assertLess(width, EPS)                     # the tip is genuinely narrower than eps ...
        self.assertGreater(width, 0.0)
        self.assertGreater(penetration(r)["unresolved_volume_estimate_m3"], 0.0)   # ... and has positive volume
        self.assertEqual(classify(needle, base).classification, "UNRESOLVED_PENETRATION")   # symmetric

    def test_deep_narrow_needles_at_several_widths_and_angles_are_never_harmless(self):
        for width in (3e-8, 3e-7, 9e-7):
            for tilt in (0.0, 30.0, 60.0):
                base, needle, s = gf.needle_pair(1e-4, width, tilt_deg=tilt)
                label = f"needle width={width} tilt={tilt} s={s!r}"
                with self.subTest(case=label):
                    self.assertLess(s, -EPS)
                    r = classify(base, needle)
                    self.assertNotIn(r.classification, HARMLESS, label)
                    self.assertIn(r.classification, ("OVERLAP", "UNRESOLVED_PENETRATION"), label)
                    if r.classification == "UNRESOLVED_PENETRATION":
                        self.assert_unresolved(base, needle, -s, label)

    def test_untilted_needles_narrower_than_eps_are_all_unresolved(self):
        for width in (3e-8, 3e-7, 9e-7):
            base, needle, s = gf.needle_pair(1e-4, width)
            with self.subTest(width=width):
                self.assert_unresolved(base, needle, -s, f"needle width={width}")

    def test_vertex_penetrating_by_0_9_1_0_and_1_1_eps(self):
        for eps in (1e-6, 1e-5):
            for factor, expected in ((0.9, "CONTACT_EDGE_OR_POINT"), (1.0, "CONTACT_EDGE_OR_POINT"),
                                     (1.1, "UNRESOLVED_PENETRATION")):
                base, needle, s, width = gf.needle_case(factor, eps=eps)
                label = f"needle vertex {factor} eps (eps={eps:g}) s={s!r}"
                with self.subTest(case=label):
                    if factor == 1.0:
                        self.assertEqual(s, -eps)                      # exactly eps in the built coordinates
                    self.assertEqual(gf.rule_c_sign(s, eps), -1 if factor > 1.0 else 0)
                    r = classify(base, needle, eps_len=eps)
                    D_ACH_RECORD.append((label, s, expected, r.classification))
                    self.assertEqual(r.classification, expected)
                    self.assertEqual(r.refused, expected == "UNRESOLVED_PENETRATION")
                    depth = penetration(r)["max_penetration_depth_m"]
                    self.assertLessEqual(abs(depth - (-s)), 1e-15 + 1e-9 * eps, (label, depth))
                    self.assertEqual(penetration(r)["detected"], factor > 1.0)

    def test_thin_ridge_sliver_crossing_with_no_vertex_inside(self):
        for rotation in (0.0, 30.0):
            for depth, width in ((1e-5, 2e-7), (1e-4, 3e-8), (1.1e-6, 1e-8)):
                base, wedge, s = gf.ridge_wedge_pair(depth, width, plan_rotation_deg=rotation)
                label = f"ridge depth={depth} width={width} rotation={rotation}"
                with self.subTest(case=label):
                    self.assertEqual(s, -depth)
                    r = self.assert_unresolved(base, wedge, depth, label)
                    point = penetration(r)["deepest_point_m"]
                    self.assertFalse(any(np.allclose(point, v, atol=1e-9) for v in wedge[0]), point)  # an edge point

    def test_ridge_within_eps_stays_a_contact(self):
        for factor in (0.5, 0.9, 1.0):
            base, wedge, s = gf.ridge_wedge_pair(factor * EPS, 1e-8)
            with self.subTest(factor=factor):
                r = classify(base, wedge)
                self.assertEqual(r.classification, "CONTACT_EDGE_OR_POINT")
                self.assertFalse(r.refused)
                self.assertLessEqual(penetration(r)["max_penetration_depth_m"], EPS)

    def test_unresolved_penetration_fails_the_model_gate(self):
        base, needle, _ = gf.needle_pair(1e-4, 3e-8)
        r = si().qualify_model_pairs({"base": base, "needle": needle, "far": gf.cube([20, 0, 0])})
        self.assertFalse(r.qualified)
        self.assertEqual(r.counts, {"DISJOINT": 2, "UNRESOLVED_PENETRATION": 1})
        document = r.to_dict()
        json.dumps(document)
        self.assertEqual(document["outcome_counts"], {"CONTACT_OR_DISJOINT_WITHIN_RULE_C": 2,
                                                      "UNRESOLVED_PENETRATION": 1})
        row = next(p for p in document["pairs"] if p["classification"] == "UNRESOLVED_PENETRATION")
        self.assertTrue(row["refused"])
        self.assertGreater(row["diagnostics"]["penetration"]["max_penetration_depth_m"], EPS)

    def test_incomplete_depth_search_fails_closed(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 0, 0]), max_depth_evaluations=1)
        self.assertEqual(r.classification, "UNRESOLVED_PENETRATION")
        self.assertTrue(r.refused)
        self.assertIn("penetration_search_incomplete", r.flags)
        self.assertFalse(penetration(r)["search_complete"])

    def test_legitimate_contacts_keep_their_class_and_report_depth_within_eps(self):
        pairs = {"face": (gf.cube([0, 0, 0]), gf.cube([1, 0, 0])), "edge": (gf.cube([0, 0, 0]), gf.cube([1, 1, 0])),
                 "vertex": (gf.cube([0, 0, 0]), gf.cube([1, 1, 1])),
                 "S4-like column / slab": (gf.s4_like_column(), gf.s4_like_slab()),
                 "L notch": (gf.l_prism(0.7), gf.box((1.0, 1.0, 0.0), (2.0, 2.0, 1.0))),
                 "sub-tolerance strip": gf.sub_tolerance_face_strip_pair(), "exact eps gap": gf.exact_eps_offset_pair(),
                 "sliver 0.9 eps": (gf.sliver_case("overlap", 0.9).a, gf.sliver_case("overlap", 0.9).b),
                 "slab 0.9 eps": (gf.slab_case("overlap", 0.9).a, gf.slab_case("overlap", 0.9).b)}
        for name, (a, b) in pairs.items():
            with self.subTest(pair=name):
                r = classify(a, b)
                self.assertIn(r.classification, ("CONTACT_FACE", "CONTACT_EDGE_OR_POINT"))
                self.assertFalse(r.refused)
                self.assertFalse(penetration(r)["detected"])
                self.assertLessEqual(penetration(r)["max_penetration_depth_m"], EPS)
                self.assertTrue(penetration(r)["search_complete"])

    def test_overlaps_are_not_relabelled(self):
        for a, b in (gf.n10_pair(), (gf.cube([0, 0, 0]), gf.cube([1 - 1e-5, 0, 0])),
                     (gf.sliver_case("overlap", 1.1).a, gf.sliver_case("overlap", 1.1).b)):
            r = classify(a, b)
            self.assertEqual(r.classification, "OVERLAP")
            self.assertNotIn("penetration", r.diagnostics)      # the depth search runs only when no cell is resolved

    def test_acute_tip_limit_documents_the_fail_closed_behaviour(self):
        limit = si().acute_tip_limit(1e-5)
        self.assertEqual(limit["behaviour"], "UNRESOLVED_PENETRATION")
        self.assertIs(limit["refused"], True)
        self.assertEqual(limit["min_resolvable_tip_width_m"], 1e-5)
        self.assertIn("not AP-TOL", limit["description"])
        self.assertIn("UNRESOLVED_PENETRATION", limit["description"])
        self.assertIn("never", limit["description"])


class ContactSurfaceTests(unittest.TestCase):
    """Task 2: per-surface face-contact records (additive field; the pair class and total area are unchanged)."""

    def test_single_face_contact_has_one_surface_record(self):
        r = classify(gf.cube([0, 0, 0]), gf.cube([1, 0, 0]))
        self.assertEqual(len(r.contact_surfaces), 1)
        s = r.contact_surfaces[0]
        self.assertEqual((s["plane_axis"], s["plane_coordinate_m"]), ("X", 1.0))
        self.assertAlmostEqual(s["area_m2"], 1.0, delta=1e-12)
        self.assertEqual(s["outward_normal_of_first_operand"], [1.0, 0.0, 0.0])
        self.assertEqual(s["patches"], 1)
        self.assertEqual(s["bbox_min_m"], [1.0, 0.0, 0.0])
        self.assertEqual(s["bbox_max_m"], [1.0, 1.0, 1.0])
        swapped = classify(gf.cube([1, 0, 0]), gf.cube([0, 0, 0])).contact_surfaces[0]
        self.assertEqual(swapped["outward_normal_of_first_operand"], [-1.0, 0.0, 0.0])
        self.assertEqual(swapped["area_m2"], s["area_m2"])

    def test_s4_like_column_and_slab_have_three_surfaces(self):
        r = classify(gf.s4_like_column(), gf.s4_like_slab())
        got = sorted((gf.plane_label(s["plane_axis"], s["plane_coordinate_m"]), round(s["area_m2"], 12))
                     for s in r.contact_surfaces)
        self.assertEqual(got, [("X = -0.2", 0.09), ("Y = -0.2", 0.09), ("Z = 3.3", 0.2025)])
        self.assertAlmostEqual(sum(s["area_m2"] for s in r.contact_surfaces), r.contact_area_m2, delta=1e-15)

    def test_l_notch_has_two_surfaces_and_non_face_classes_have_none(self):
        r = classify(gf.l_prism(0.7), gf.box((1.0, 1.0, 0.0), (2.0, 2.0, 1.0)))
        self.assertEqual(len(r.contact_surfaces), 2)
        self.assertEqual({s["plane_axis"] for s in r.contact_surfaces}, {"X", "Y"})
        for a, b in ((gf.cube([0, 0, 0]), gf.cube([1, 1, 0])), (gf.cube([0, 0, 0]), gf.cube([0.5, 0, 0])),
                     (gf.cube([0, 0, 0]), gf.cube([3, 0, 0])), gf.sub_tolerance_face_strip_pair()):
            self.assertEqual(classify(a, b).contact_surfaces, ())

    def test_oblique_plane_has_no_axis_label(self):
        a = gf.cube([-0.5, -0.5, 0.0])
        a = (a[0] @ gf.rotation_z(45).T, a[1])
        b = (a[0] + [np.sqrt(0.5), np.sqrt(0.5), 0.0], a[1])
        s = classify(a, b).contact_surfaces
        self.assertEqual(len(s), 1)
        self.assertIsNone(s[0]["plane_axis"])
        self.assertAlmostEqual(s[0]["area_m2"], 1.0, delta=1e-9)

    def test_model_level_surface_records_and_forbidden_words(self):
        r = si().qualify_model_pairs({"a": gf.cube([0, 0, 0]), "b": gf.cube([1, 0, 0]), "c": gf.cube([0, 1, 0])})
        records = r.contact_surface_records()
        self.assertEqual([(x["element_a"], x["element_b"], x["plane_axis"]) for x in records],
                         [("a", "b", "X"), ("a", "c", "Y")])
        for record in records:
            for key in record:
                for word in FORBIDDEN_WORDS:
                    self.assertNotIn(word, key.lower())
        self.assertEqual(r.to_dict()["contact_surface_records"], records)


@unittest.skipUnless(gf.CONTACT_REGISTER.is_file(), "S4 contact register absent from this checkout")
class S4PerSurfaceReconciliationTests(unittest.TestCase):
    """Task 2: per-surface comparison with the S4 contact register (16 V1 rows, 24 V2 rows), by element name and
    by IFC GlobalId (the register's ``ifc_global_id``). Read-only; files are hash-checked first."""

    @staticmethod
    def register(version):
        with gf.CONTACT_REGISTER.open(encoding="utf-8") as handle:
            rows = [r for r in csv.DictReader(handle) if r["version"] == version]
        return sorted((tuple(sorted((r["element_a"], r["element_b"]))), r["contact_plane"],
                       round(float(r["contact_area_m2"]), 9)) for r in rows)

    @staticmethod
    def engine(model):
        return sorted(((r["element_a"], r["element_b"]), gf.plane_label(r["plane_axis"], r["plane_coordinate_m"]),
                       round(r["area_m2"], 9)) for r in model.contact_surface_records())

    def check(self, key, version, rows):
        path = gf.require_registered(key)
        model = si().qualify_model_pairs(gf.world_meshes(path))
        expected, got = self.register(version), self.engine(model)
        self.assertEqual(len(expected), rows)
        self.assertEqual(got, expected)
        self.assertTrue(model.qualified)
        self.assertEqual(model.counts.get("UNRESOLVED_PENETRATION", 0), 0)
        for pair in model.pairs.values():
            if pair.classification.startswith("CONTACT"):
                self.assertLessEqual(penetration(pair)["max_penetration_depth_m"], EPS)
        return model

    def test_s4_v1_sixteen_surface_records(self):
        self.check("S4_V1", "V1", 16)

    def test_s4_v2_twenty_four_surface_records_and_the_eight_extra_are_column_slab_edge_faces(self):
        model = self.check("S4_V2", "V2", 24)
        v1 = {(p, plane) for p, plane, _ in self.register("V1")}
        extra = [(p, plane, area) for p, plane, area in self.register("V2")
                 if p[0].startswith("C") and p[1] == "S01" and not plane.startswith("Z")]
        self.assertEqual(len(extra), 8)
        self.assertTrue(all(area == 0.09 for _, _, area in extra))
        self.assertTrue(all(p in {q for q, _ in v1} for p, _, _ in extra))    # same element pairs as in V1
        self.assertEqual(len({p for p, _, _ in self.engine(model)}), 16)

    def test_global_id_keyed_report_gives_the_same_surfaces(self):
        from pmi_core.bim.geometry_qualified import qualify_ifc_model
        register = json.loads(gf.CONTACT_REGISTER.with_name("S4_Face_Contact_Register.json").read_text(encoding="utf-8"))
        for key, version in (("S4_V1", "V1"), ("S4_V2", "V2")):
            with self.subTest(version=version):
                report = qualify_ifc_model(gf.require_registered(key), include_pairs=True)
                names = {g: row["name"] for g, row in report["elements"].items()}
                guid_of = {e["pmi_element_id"]: e["ifc_global_id"] for e in register["elements"]
                           if e["version"] == version}
                self.assertEqual({names[g]: g for g in names}, guid_of)            # identities agree by GlobalId
                got = sorted((tuple(sorted((names[r["element_a"]], names[r["element_b"]]))),
                              gf.plane_label(r["plane_axis"], r["plane_coordinate_m"]), round(r["area_m2"], 9))
                             for r in report["pairs"]["contact_surface_records"])
                self.assertEqual(got, self.register(version))


if __name__ == "__main__":
    unittest.main()
