"""Executable engineering input contract tests (T12, hypothetical synthetic fixtures only).

Nothing here estimates, schedules or costs anything (D13), and no value is approved: every
fixture value is an arbitrary placeholder and every approval stays PENDING.
"""
import ast
import copy
import inspect
import json
import unittest
from pathlib import Path

from pmi_core.construction import engineering_input as ei
from fixtures_engineering import builders as b

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "docs/contracts/engineering_input.schema.json"


def doc():
    return copy.deepcopy(b.valid_document())


def codes(result):
    return {issue.code for issue in result.issues}


def blockers(document):
    return {blocker.code for blocker in ei.assess(document).blockers}


def v1(document):
    return document["versions"]["V1"]


class StructureAndScopeTests(unittest.TestCase):
    def test_valid_synthetic_document_has_no_issues(self):
        result = ei.validate(b.valid_document())
        self.assertEqual(result.issues, [], result.issues)

    def test_scope_flags_and_input_state_are_enforced(self):
        for key, value in (("contract_version", "pmi-engineering-input/2"), ("scope", "real_project"),
                           ("real_project_eligible", True), ("real_project_eligible", 0),
                           ("input_state", "approved")):
            d = doc()
            d[key] = value
            self.assertTrue({"NOT_HYPOTHETICAL", "INVALID_VALUE"} & codes(ei.validate(d)), key)

    def test_unknown_fields_are_rejected_at_every_level(self):
        for mutate in (lambda d: d.update(extra=1),
                       lambda d: v1(d).update(extra=1),
                       lambda d: v1(d)["elements"][b.C1].update(kg_per_m3=120),
                       lambda d: d["calendar"].update(shift="night"),
                       lambda d: d["concrete_specification"].update(ha25_fallback=True)):
            d = doc()
            mutate(d)
            self.assertIn("UNKNOWN_FIELD", codes(ei.validate(d)))

    def test_non_dict_document_and_missing_required_keys_are_rejected(self):
        self.assertIn("INVALID_TYPE", codes(ei.validate([])))
        d = doc()
        del d["project_id"]
        del v1(d)["source_sha256"]
        self.assertEqual({i.path for i in ei.validate(d).issues if i.code == "MISSING_FIELD"},
                         {"project_id", "versions.V1.source_sha256"})

    def test_approved_or_validated_approval_state_is_refused_anywhere(self):
        for state in ("APPROVED", "VALIDATED", "approved", None):
            d = doc()
            v1(d)["support_relationships"][0]["provenance"]["approval_state"] = state
            self.assertIn("NOT_PENDING", codes(ei.validate(d)), state)
        d = doc()
        d["calendar"]["provenance"]["approval_state"] = "APPROVED"
        self.assertIn("NOT_PENDING", codes(ei.validate(d)))

    def test_provenance_requires_every_field_and_hypothetical_state(self):
        for key in ("declared_by", "declared_on", "evidence_ref", "input_state"):
            d = doc()
            del d["calendar"]["provenance"][key]
            self.assertTrue({"MISSING_PROVENANCE", "MISSING_FIELD"} & codes(ei.validate(d)), key)
        d = doc()
        d["calendar"]["provenance"]["declared_by"] = "  "
        self.assertIn("MISSING_PROVENANCE", codes(ei.validate(d)))
        d = doc()
        d["calendar"]["provenance"]["declared_on"] = "30/11/2026"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        d["calendar"]["provenance"]["input_state"] = "measured"
        self.assertIn("NOT_HYPOTHETICAL", codes(ei.validate(d)))

    def test_provided_value_requires_provenance_and_missing_never_carries_a_value(self):
        d = doc()
        del v1(d)["elements"][b.C1]["construction_method"]["provenance"]
        self.assertIn("MISSING_PROVENANCE", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["construction_method"] = {"state": "MISSING", "value": "cast_in_place"}
        self.assertIn("MISSING_WITH_VALUE", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["construction_method"] = {"state": "PROVIDED", "provenance": b.prov()}
        self.assertIn("PROVIDED_WITHOUT_VALUE", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["construction_method"]["state"] = "UNKNOWN"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_blank_or_zero_is_never_read_as_a_value(self):
        d = doc()
        d["concrete_specification"]["design_code_designation"] = b.provided("")
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        d["concrete_specification"]["max_aggregate_mm"] = b.provided(0)
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_numbers_reject_bool_nan_infinity_negative_and_text(self):
        for bad in (True, float("nan"), float("inf"), -1.0, "10", None):
            d = doc()
            v1(d)["elements"][b.C1]["formwork"]["F-A"]["standard_formwork_m2"] = b.provided(bad)
            self.assertTrue({"INVALID_TYPE", "INVALID_VALUE", "PROVIDED_WITHOUT_VALUE"} & codes(ei.validate(d)), bad)

    def test_absent_declared_field_stays_missing_and_reports_a_blocker(self):
        d = doc()
        del v1(d)["elements"][b.C1]["construction_method"]
        result = ei.validate(d)
        self.assertEqual(result.issues, [])
        self.assertEqual(result.model.versions["V1"].elements[b.C1].construction_method.state, "MISSING")
        self.assertIn("METHOD_MISSING", blockers(d))


class VersionAndStoreyTests(unittest.TestCase):
    def test_v1_and_v2_are_separate_and_unknown_version_labels_are_refused(self):
        result = ei.validate(b.valid_document())
        self.assertEqual(set(result.model.versions), {"V1", "V2"})
        d = doc()
        d["versions"]["V3"] = copy.deepcopy(d["versions"]["V1"])
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        d["versions"] = {}
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_changing_v1_does_not_change_v2(self):
        d = doc()
        v1(d)["elements"][b.C1]["support_boundary"] = b.missing()
        model = ei.validate(d).model
        self.assertEqual(model.versions["V1"].elements[b.C1].support_boundary.state, "MISSING")
        self.assertEqual(model.versions["V2"].elements[b.C1].support_boundary.state, "PROVIDED")

    def test_versions_must_bind_distinct_source_hashes(self):
        d = doc()
        d["versions"]["V2"]["source_sha256"] = d["versions"]["V1"]["source_sha256"]
        self.assertIn("DUPLICATE_SOURCE_SHA", codes(ei.validate(d)))
        d = doc()
        v1(d)["source_sha256"] = "ABC"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_multiple_storeys_are_supported_and_elements_resolve_to_their_storey(self):
        model = ei.validate(b.valid_document()).model
        version = model.versions["V1"]
        self.assertEqual(len(version.storeys), 2)
        self.assertEqual(version.elements[b.C1].storey_global_id, b.gid("V1L0"))
        self.assertEqual(version.elements[b.S1].storey_global_id, b.gid("V1L1"))

    def test_element_storey_must_belong_to_the_same_version(self):
        d = doc()
        v1(d)["elements"][b.C1]["storey_global_id"] = b.gid("V2L0")
        self.assertIn("UNKNOWN_STOREY", codes(ei.validate(d)))

    def test_duplicate_storey_and_malformed_global_ids_are_refused(self):
        d = doc()
        v1(d)["storeys"].append(copy.deepcopy(v1(d)["storeys"][0]))
        self.assertIn("DUPLICATE_ID", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"]["not-a-guid"] = v1(d)["elements"].pop(b.C1)
        self.assertIn("INVALID_GLOBAL_ID", codes(ei.validate(d)))

    def test_storey_global_ids_differ_between_versions_and_never_join_versions(self):
        model = ei.validate(b.valid_document()).model
        rows = ei.compare_storeys(model)
        self.assertEqual([r["name"] for r in rows], ["L0", "L1"])
        self.assertTrue(all(r["global_ids_equal"] is False for r in rows))
        joined = ei.join_versions(model)
        self.assertEqual(set(joined), {b.C1, b.C2, b.B1, b.S1})
        self.assertEqual(set(joined[b.C1]), {"V1", "V2"})
        for key in ("storey", "storey_name", "storey_global_id"):
            with self.assertRaises(ei.StoreyJoinRefused):
                ei.join_versions(model, key=key)

    def test_elevation_does_not_order_anything(self):
        d = doc()
        v1(d)["storeys"][0]["elevation_m"], v1(d)["storeys"][1]["elevation_m"] = 9.0, -1.0
        self.assertEqual(ei.validate(d).issues, [])
        self.assertEqual(ei.dependency_edges(ei.validate(d).model.versions["V1"]),
                         ei.dependency_edges(ei.validate(b.valid_document()).model.versions["V1"]))


class ConstructionMethodTests(unittest.TestCase):
    def element(self, **overrides):
        d = doc()
        v1(d)["elements"][b.C1].update(overrides)
        return ei.validate(d).model.versions["V1"].elements[b.C1]

    def test_explicit_cast_in_place_routes_to_cr05_and_keeps_the_strength_designation(self):
        routing = ei.route_construction_method(self.element())
        self.assertTrue(routing.candidate)
        self.assertEqual((routing.routing_rule_id, routing.evidence_rule_id), ("CR05", "CR06"))
        self.assertEqual(routing.strength_designation, "C30/37")
        self.assertEqual(routing.pending_approval_ids, ("AP-CR05", "AP-CR06"))
        self.assertEqual(routing.blockers, ())

    def test_strength_name_alone_never_supplies_the_method(self):
        element = self.element(construction_method=b.missing())
        routing = ei.route_construction_method(element)
        self.assertFalse(routing.candidate)
        self.assertEqual(routing.evidence_rule_id, "CR06")
        self.assertEqual([x.code for x in routing.blockers], ["METHOD_MISSING"])
        # a method-sounding name is also ignored: only the explicit declaration counts
        named = self.element(construction_method=b.missing(), material_name="Cast-in-place concrete")
        self.assertFalse(ei.route_construction_method(named).candidate)

    def test_material_name_is_not_modified_and_c30_37_is_not_a_method(self):
        element = self.element()
        self.assertEqual(element.material_name, "C30/37")
        self.assertNotEqual(element.construction_method.value, element.material_name)

    def test_precast_and_composite_are_declared_but_unsupported(self):
        for method in ("precast", "composite"):
            routing = ei.route_construction_method(self.element(construction_method=b.provided(method)))
            self.assertFalse(routing.candidate)
            self.assertEqual([x.code for x in routing.blockers], ["METHOD_UNSUPPORTED"])

    def test_unknown_method_value_is_refused(self):
        d = doc()
        v1(d)["elements"][b.C1]["construction_method"] = b.provided("monolithic")
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_declared_cast_in_place_conflicts_with_a_precast_or_non_concrete_name(self):
        for name in ("Precast C30/37", "Concrete masonry C30/37", "Steel S355"):
            d = doc()
            v1(d)["elements"][b.C1]["material_name"] = name
            self.assertIn("METHOD_NAME_CONFLICT", codes(ei.validate(d)), name)

    def test_family_outside_col_beam_slab_is_refused(self):
        d = doc()
        v1(d)["elements"][b.C1]["family"] = "FND"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_element_must_reference_a_declared_specification(self):
        d = doc()
        v1(d)["elements"][b.C1]["specification_id"] = "CS-OTHER"
        self.assertIn("UNKNOWN_SPECIFICATION", codes(ei.validate(d)))

    def test_cr05_cr06_routing_is_per_element(self):
        d = doc()
        v1(d)["elements"][b.B1]["construction_method"] = b.missing()
        model = ei.validate(d).model
        elements = model.versions["V1"].elements
        self.assertTrue(ei.route_construction_method(elements[b.C1]).candidate)
        self.assertFalse(ei.route_construction_method(elements[b.B1]).candidate)
        self.assertTrue(ei.route_construction_method(model.versions["V2"].elements[b.B1]).candidate)


class ConcreteSpecificationTests(unittest.TestCase):
    def test_missing_fields_are_preserved_and_each_one_is_a_blocker(self):
        d = doc()
        spec = ei.validate(d).model.concrete_specification
        for name in ("design_code_designation", "consistency", "max_aggregate_mm", "exposure_classes"):
            self.assertEqual(getattr(spec, name).state, "MISSING", name)
        paths = {x.path for x in ei.assess(d).blockers if x.code == "CONCRETE_FIELD_MISSING"}
        self.assertEqual(paths, {f"concrete_specification.{n}" for n in (
            "design_code_designation", "consistency", "max_aggregate_mm", "exposure_classes",
            "strength_correspondence_basis", "curing_method")})

    def test_candidate_is_never_a_selection_and_never_fills_the_designation(self):
        d = doc()
        result = ei.validate(d)
        spec = result.model.concrete_specification
        self.assertEqual(spec.candidates[0].code, "05HHP00103")
        self.assertEqual(spec.design_code_designation.state, "MISSING")
        self.assertEqual(spec.catalogue_selection.state, "MISSING")
        self.assertIn("CATALOGUE_NOT_SELECTED", blockers(d))

    def test_candidate_must_stay_candidate_only_without_equivalence(self):
        for key, value in (("status", "SELECTED"), ("equivalence_to_strength_designation", "ASSUMED")):
            d = doc()
            d["concrete_specification"]["candidates"][0][key] = value
            self.assertTrue({"INVALID_VALUE", "EQUIVALENCE_ASSUMED"} & codes(ei.validate(d)), key)
        d = doc()
        d["concrete_specification"]["candidates"][0]["equivalence_to_strength_designation"] = "ASSUMED"
        self.assertIn("EQUIVALENCE_ASSUMED", codes(ei.validate(d)))

    def test_ha25_substitution_is_refused(self):
        for patch in ({"designation": "HA-25"}, {"code": "05HHP00003"}, {"code": "05HHJ00003"},
                      {"designation": "HA-25/P/20/XC2"}):
            d = doc()
            d["concrete_specification"]["candidates"][0].update(patch)
            self.assertIn("HA25_SUBSTITUTION_REFUSED", codes(ei.validate(d)), patch)
        d = doc()
        d["concrete_specification"]["catalogue_selection"] = b.provided({"COL": "05HHP00003"})
        self.assertIn("HA25_SUBSTITUTION_REFUSED", codes(ei.validate(d)))

    def test_strength_designation_must_equal_the_element_material_name(self):
        d = doc()
        d["concrete_specification"]["strength_designation"] = "C25/30"
        self.assertIn("STRENGTH_MISMATCH", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["material_name"] = "C30/37 "
        self.assertIn("STRENGTH_MISMATCH", codes(ei.validate(d)))

    def test_candidate_code_shape_is_checked(self):
        d = doc()
        d["concrete_specification"]["candidates"][0]["code"] = "HA-30"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_complete_specification_clears_the_concrete_blockers_only(self):
        found = blockers(b.ready_document())
        self.assertNotIn("CONCRETE_FIELD_MISSING", found)
        self.assertNotIn("CATALOGUE_NOT_SELECTED", found)


class CalendarTests(unittest.TestCase):
    def test_hypothetical_madrid_calendar_is_accepted(self):
        calendar = ei.validate(b.valid_document()).model.calendar
        self.assertEqual(calendar.timezone, "Europe/Madrid")
        self.assertEqual(calendar.start_date, "2027-01-04")
        self.assertEqual(calendar.working_minutes_per_day, 480)
        self.assertEqual(calendar.holidays, ())

    def bad(self, **patch):
        d = doc()
        d["calendar"].update(patch)
        return codes(ei.validate(d))

    def test_calendar_refusals(self):
        self.assertIn("UNKNOWN_TIMEZONE", self.bad(timezone="Mars/Olympus"))
        self.assertIn("INVALID_VALUE", self.bad(start_date="2027-02-30"))
        self.assertIn("START_NOT_WORKING_DAY", self.bad(start_date="2027-01-02"))
        self.assertIn("INVALID_VALUE", self.bad(working_days=["MON", "FUNDAY"]))
        self.assertIn("INVALID_WINDOW", self.bad(working_windows=[{"start": "16:00", "end": "08:00"}]))
        self.assertIn("INVALID_WINDOW", self.bad(working_windows=[{"start": "08:00", "end": "12:00"},
                                                                  {"start": "11:00", "end": "16:00"}]))
        self.assertIn("INVALID_VALUE", self.bad(working_windows=[{"start": "8am", "end": "16:00"}]))
        self.assertIn("NOT_HYPOTHETICAL", self.bad(hypothetical=False))
        self.assertIn("INVALID_VALUE", self.bad(holidays=["2027-01-06", "bad"]))

    def test_declared_empty_holidays_differ_from_undeclared_holidays(self):
        d = doc()
        self.assertNotIn("CALENDAR_HOLIDAYS_NOT_DECLARED", blockers(d))
        del d["calendar"]["holidays"]
        result = ei.validate(d)
        self.assertEqual(result.issues, [])
        self.assertIsNone(result.model.calendar.holidays)
        self.assertIn("CALENDAR_HOLIDAYS_NOT_DECLARED", blockers(d))

    def test_missing_calendar_is_a_blocker_and_is_never_defaulted(self):
        d = doc()
        del d["calendar"]
        result = ei.validate(d)
        self.assertIsNone(result.model.calendar)
        self.assertIn("CALENDAR_MISSING", blockers(d))


class FormworkAndReinforcementTests(unittest.TestCase):
    def test_scenarios_and_categories_are_separate(self):
        model = ei.validate(b.valid_document()).model
        self.assertEqual({s.scenario_id for s in model.formwork_scenarios}, {"F-A", "F-B"})
        self.assertEqual([s.scenario_id for s in model.formwork_scenarios if s.primary], ["F-B"])
        quantity = model.versions["V1"].elements[b.C1].formwork["F-B"]
        self.assertEqual(quantity.standard_formwork_m2.value, 10.0)
        self.assertEqual(quantity.temporary_stop_end_m2.value, 0.0)

    def test_exactly_one_primary_scenario_and_known_ids_only(self):
        d = doc()
        d["formwork_scenarios"][1]["primary"] = True
        self.assertIn("FORMWORK_PRIMARY_COUNT", codes(ei.validate(d)))
        d = doc()
        d["formwork_scenarios"][0]["primary"] = False
        self.assertIn("FORMWORK_PRIMARY_COUNT", codes(ei.validate(d)))
        d = doc()
        d["formwork_scenarios"][0]["scenario_id"] = "F-C"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        d["formwork_scenarios"][1]["scenario_id"] = "F-B"
        self.assertIn("DUPLICATE_ID", codes(ei.validate(d)))

    def test_stop_end_is_never_merged_into_standard_formwork(self):
        d = doc()
        v1(d)["elements"][b.C1]["formwork"]["F-B"]["total_formwork_m2"] = b.provided(10.0)
        self.assertIn("UNKNOWN_FIELD", codes(ei.validate(d)))

    def test_quantity_for_an_undeclared_scenario_is_refused(self):
        d = doc()
        v1(d)["elements"][b.C1]["formwork"]["F-C"] = copy.deepcopy(v1(d)["elements"][b.C1]["formwork"]["F-A"])
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_missing_primary_quantity_blocks_but_explicit_zero_does_not(self):
        d = doc()
        v1(d)["elements"][b.C1]["formwork"]["F-B"]["temporary_stop_end_m2"] = b.missing()
        found = [x for x in ei.assess(d).blockers if x.code == "FORMWORK_QUANTITY_MISSING"]
        self.assertEqual(len(found), 1)
        self.assertIn("V1", found[0].path)
        self.assertNotIn("FORMWORK_QUANTITY_MISSING", blockers(doc()))
        d = doc()
        del v1(d)["elements"][b.C1]["formwork"]["F-B"]
        self.assertIn("FORMWORK_QUANTITY_MISSING", blockers(d))

    def test_secondary_scenario_may_be_incomplete(self):
        d = doc()
        v1(d)["elements"][b.C1]["formwork"]["F-A"]["standard_formwork_m2"] = b.missing()
        self.assertNotIn("FORMWORK_QUANTITY_MISSING", blockers(d))

    def test_reinforcement_boq_is_explicit_and_never_converted_from_volume(self):
        d = doc()
        v1(d)["elements"][b.C1]["reinforcement"]["kg_per_m3"] = 120
        self.assertIn("UNKNOWN_FIELD", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["reinforcement"]["total_kg"] = b.missing()
        self.assertIn("REINFORCEMENT_MISSING", blockers(d))
        d = doc()
        del v1(d)["elements"][b.C1]["reinforcement"]
        self.assertIn("REINFORCEMENT_MISSING", blockers(d))

    def test_reinforcement_items_must_sum_to_the_declared_total(self):
        d = doc()
        v1(d)["elements"][b.C1]["reinforcement"]["items"] = [
            {"mark": "L1", "mass_kg": 60.0}, {"mark": "S1", "mass_kg": 39.0}]
        self.assertIn("REINFORCEMENT_SUM_MISMATCH", codes(ei.validate(d)))
        v1(d)["elements"][b.C1]["reinforcement"]["items"][1]["mass_kg"] = 40.0
        self.assertEqual(ei.validate(d).issues, [])

    def test_reinforcement_per_version(self):
        d = doc()
        d["versions"]["V2"]["elements"][b.C1]["reinforcement"]["total_kg"] = b.provided(130.0, "SYNTHETIC_FIXTURE")
        model = ei.validate(d).model
        self.assertEqual(model.versions["V1"].elements[b.C1].reinforcement.total_kg.value, 100.0)
        self.assertEqual(model.versions["V2"].elements[b.C1].reinforcement.total_kg.value, 130.0)


class SequenceModeTests(unittest.TestCase):
    def test_staged_pours_is_the_supported_primary_mode(self):
        d = doc()
        self.assertNotIn("SEQUENCE_MODE_NOT_SUPPORTED", blockers(d))
        self.assertEqual(ei.validate(d).model.sequence_mode.value, "staged_pours")

    def test_monolithic_is_valid_input_but_blocks_because_the_core_is_fs_only(self):
        d = doc()
        d["sequence_mode"] = b.provided("monolithic_beam_slab")
        self.assertEqual(ei.validate(d).issues, [])
        self.assertIn("SEQUENCE_MODE_NOT_SUPPORTED", blockers(d))

    def test_unknown_or_missing_mode(self):
        d = doc()
        d["sequence_mode"] = b.provided("overlap")
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        del d["sequence_mode"]
        self.assertIn("SEQUENCE_MODE_MISSING", blockers(d))

    def test_package_sequence_refuses_overlap_and_blocks_when_missing(self):
        d = doc()
        v1(d)["elements"][b.C1]["package_sequence"] = b.provided("overlap")
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        v1(d)["elements"][b.C1]["package_sequence"] = b.missing()
        self.assertIn("PACKAGE_SEQUENCE_MISSING", blockers(d))


class SupportRelationshipTests(unittest.TestCase):
    def model(self, d):
        return ei.validate(d).model.versions["V1"]

    def test_explicit_relationships_become_exactly_the_declared_edges(self):
        edges = ei.dependency_edges(self.model(doc()))
        self.assertEqual(len(edges), 3)
        self.assertIn({"predecessor": f"{b.C1}:RELEASE", "successor": f"{b.B1}:FORM", "relation": "FS",
                       "lag_minutes": 0, "lag_basis": "elapsed", "relationship_id": "SR-1"}, edges)

    def test_contact_evidence_never_creates_support_or_a_boundary(self):
        d = doc()
        version = v1(d)
        version["support_relationships"] = []
        for element in version["elements"].values():
            element["support_boundary"] = b.missing()
        version["contact_evidence"] = [
            {"element_a": a, "element_b": c, "plane": "z=3.3", "area_m2": 0.16,
             "geometric_contact_only": True, "status": "NOT_A_SUPPORT_LINK"}
            for a, c in ((b.B1, b.C1), (b.B1, b.C2), (b.B1, b.S1), (b.C1, b.S1), (b.C2, b.S1))]
        result = ei.validate(d)
        self.assertEqual(result.issues, [])
        self.assertEqual(ei.dependency_edges(result.model.versions["V1"]), [])
        missing_boundaries = [x for x in ei.assess(d).blockers
                              if x.code == "SUPPORT_BOUNDARY_MISSING" and "V1" in x.path]
        self.assertEqual(len(missing_boundaries), 4)

    def test_ground_support_is_never_inferred_from_elevation_or_absent_contact(self):
        d = doc()
        v1(d)["elements"][b.C1]["support_boundary"] = b.missing()
        self.assertEqual(v1(d)["storeys"][0]["elevation_m"], 0.0)
        self.assertEqual(v1(d)["contact_evidence"], [])
        found = [x for x in ei.assess(d).blockers if x.code == "SUPPORT_BOUNDARY_MISSING"]
        self.assertEqual([x.path for x in found], [f"versions.V1.elements.{b.C1}.support_boundary"])

    def test_explicit_ground_assumption_is_accepted_only_as_a_declared_hypothesis(self):
        model = self.model(doc())
        boundary = model.elements[b.C1].support_boundary
        self.assertEqual(boundary.value, "ground_assumed_not_modelled")
        self.assertEqual(boundary.provenance.approval_state, "PENDING")
        d = doc()
        v1(d)["elements"][b.C1]["support_boundary"]["provenance"]["approval_state"] = "APPROVED"
        self.assertIn("NOT_PENDING", codes(ei.validate(d)))

    def test_contact_rows_must_be_marked_as_not_support(self):
        d = doc()
        v1(d)["contact_evidence"] = [{"element_a": b.B1, "element_b": b.C1, "plane": "x", "area_m2": 0.09,
                                      "geometric_contact_only": True, "status": "SUPPORT"}]
        self.assertIn("CONTACT_IS_NOT_SUPPORT", codes(ei.validate(d)))
        d = doc()
        v1(d)["contact_evidence"] = [{"element_a": b.B1, "element_b": b.C1, "plane": "x", "area_m2": 0.09,
                                      "geometric_contact_only": False, "status": "NOT_A_SUPPORT_LINK"}]
        self.assertIn("CONTACT_IS_NOT_SUPPORT", codes(ei.validate(d)))

    def test_relationship_refusals(self):
        cases = {
            "UNKNOWN_ELEMENT": lambda r: r.update(supporting_global_id=b.gid("NOPE")),
            "INVALID_VALUE": lambda r: r["dependency"].update(successor_event="STRIP"),
            "UNSUPPORTED_RELATION": lambda r: r["dependency"].update(relation="SS"),
            "MISSING_FIELD": lambda r: r["dependency"].pop("lag_minutes"),
            "NOT_PENDING": lambda r: r["provenance"].update(approval_state="APPROVED"),
        }
        for expected, mutate in cases.items():
            d = doc()
            mutate(v1(d)["support_relationships"][0])
            self.assertIn(expected, codes(ei.validate(d)), expected)

    def test_self_duplicate_and_negative_lag_are_refused(self):
        d = doc()
        v1(d)["support_relationships"][0]["supported_global_id"] = b.C1
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        v1(d)["support_relationships"][1]["relationship_id"] = "SR-1"
        self.assertIn("DUPLICATE_ID", codes(ei.validate(d)))
        d = doc()
        v1(d)["support_relationships"].append(copy.deepcopy(v1(d)["support_relationships"][0]))
        v1(d)["support_relationships"][-1]["relationship_id"] = "SR-9"
        self.assertIn("DUPLICATE_ID", codes(ei.validate(d)))
        d = doc()
        v1(d)["support_relationships"][0]["dependency"]["lag_minutes"] = -5
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))
        d = doc()
        v1(d)["support_relationships"][0]["dependency"]["lag_minutes"] = True
        self.assertIn("INVALID_TYPE", codes(ei.validate(d)))

    def test_release_and_strip_are_distinct_predecessor_events(self):
        d = doc()
        v1(d)["support_relationships"][0]["dependency"]["predecessor_event"] = "STRIP"
        edges = ei.dependency_edges(self.model(d))
        self.assertIn(f"{b.C1}:STRIP", {e["predecessor"] for e in edges})
        self.assertNotIn(f"{b.C1}:RELEASE", {e["predecessor"] for e in edges})
        d = doc()
        v1(d)["support_relationships"][0]["dependency"]["predecessor_event"] = "RELEASE_OR_STRIP"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_boundary_declarations_must_agree_with_relationships(self):
        d = doc()
        v1(d)["elements"][b.B1]["support_boundary"] = b.provided("ground_assumed_not_modelled")
        self.assertIn("SUPPORT_BOUNDARY_CONFLICT", codes(ei.validate(d)))
        d = doc()
        v1(d)["support_relationships"] = [r for r in v1(d)["support_relationships"]
                                          if r["supported_global_id"] != b.S1]
        self.assertIn("SUPPORT_BOUNDARY_CONFLICT", codes(ei.validate(d)))

    def test_support_relationships_are_per_version(self):
        d = doc()
        d["versions"]["V2"]["support_relationships"].pop()
        d["versions"]["V2"]["elements"][b.S1]["support_boundary"] = b.provided("ground_assumed_not_modelled")
        model = ei.validate(d).model
        self.assertEqual(len(ei.dependency_edges(model.versions["V1"])), 3)
        self.assertEqual(len(ei.dependency_edges(model.versions["V2"])), 2)

    def test_mutual_support_dependencies_are_a_cycle(self):
        d = doc()
        v1(d)["support_relationships"].append({
            "relationship_id": "SR-X", "supporting_global_id": b.S1, "supported_global_id": b.C1,
            "support_basis": "synthetic cycle", "provenance": b.prov(),
            "dependency": {"predecessor_event": "RELEASE", "successor_event": "FORM", "relation": "FS",
                           "lag_minutes": 0, "lag_basis": "elapsed"}})
        self.assertIn("DEPENDENCY_CYCLE", codes(ei.validate(d)))

    def test_relationship_without_a_dependency_orders_nothing(self):
        d = doc()
        del v1(d)["support_relationships"][0]["dependency"]
        result = ei.validate(d)
        self.assertEqual(result.issues, [])
        self.assertEqual(len(ei.dependency_edges(result.model.versions["V1"])), 2)


class HoldTests(unittest.TestCase):
    def hold(self, **patch):
        d = doc()
        version = v1(d)
        base = {"hold_id": "H-X", "hold_type": "elapsed_time_placeholder", "element_global_id": b.C1,
                "after_event": "POUR", "before_event": "RELEASE",
                "duration_hours": b.provided(168, "PLACEHOLDER")}
        base.update(patch)
        version["holds"].append({k: v for k, v in base.items() if v is not ...})
        return d

    def test_all_five_hold_types_are_accepted_with_their_own_fields(self):
        valid = [
            dict(hold_type="elapsed_time_placeholder"),
            dict(hold_id="H-S", hold_type="strength_based_release", duration_hours=...,
                 criterion=b.provided({"min_strength_mpa": 10.0}), after_event="POUR", before_event="RELEASE"),
            dict(hold_id="H-I", hold_type="inspection", after_event="FORM", before_event="POUR",
                 duration_hours=b.provided(2, "PLACEHOLDER"), hours_basis=b.provided("inspector_working_time")),
            dict(hold_id="H-T", hold_type="strip", after_event="RELEASE", before_event="STRIP",
                 duration_hours=b.provided(4, "PLACEHOLDER")),
            dict(hold_id="H-R", hold_type="resource_release", after_event="STRIP", before_event="STRIP",
                 duration_hours=b.provided(8, "PLACEHOLDER"), resource_pool_id="FORM-SETS"),
        ]
        for patch in valid:
            result = ei.validate(self.hold(**patch))
            self.assertEqual(result.issues, [], patch)

    def test_24_and_168_hours_must_be_labelled_as_arbitrary_placeholders(self):
        for hours in (24, 168):
            self.assertEqual(ei.validate(self.hold(duration_hours=b.provided(hours, "PLACEHOLDER"))).issues, [])
            self.assertIn("PLACEHOLDER_NOT_LABELLED",
                          codes(ei.validate(self.hold(duration_hours=b.provided(hours, "HYPOTHETICAL")))))

    def test_elapsed_placeholder_hours_must_be_positive(self):
        for bad in (0, -24):
            self.assertIn("INVALID_VALUE", codes(ei.validate(self.hold(duration_hours=b.provided(bad, "PLACEHOLDER")))))

    def test_strength_based_release_cannot_be_disguised_as_hours(self):
        result = ei.validate(self.hold(hold_type="strength_based_release", criterion=b.missing()))
        self.assertIn("HOLD_TYPE_MISMATCH", codes(result))

    def test_strength_criterion_missing_is_a_blocker_not_zero(self):
        d = self.hold(hold_id="H-S", hold_type="strength_based_release", duration_hours=..., criterion=b.missing())
        self.assertEqual(ei.validate(d).issues, [])
        self.assertIn("STRENGTH_CRITERION_MISSING", blockers(d))
        d = self.hold(hold_id="H-S", hold_type="strength_based_release", duration_hours=...)
        self.assertIn("STRENGTH_CRITERION_MISSING", blockers(d))

    def test_elapsed_placeholder_refuses_a_strength_criterion(self):
        d = self.hold(criterion=b.provided({"min_strength_mpa": 10.0}))
        self.assertIn("HOLD_TYPE_MISMATCH", codes(ei.validate(d)))

    def test_inspection_basis_must_be_stated(self):
        d = doc()
        version = v1(d)
        version["holds"][0]["hours_basis"] = b.missing()
        self.assertIn("INSPECTION_BASIS_MISSING", blockers(d))
        version["holds"][0]["hours_basis"] = b.provided("whenever")
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_inspection_hours_may_be_an_explicit_zero_placeholder(self):
        self.assertEqual(ei.validate(doc()).issues, [])
        self.assertNotIn("INSPECTION_BASIS_MISSING", blockers(doc()))

    def test_resource_release_hold_needs_an_existing_pool(self):
        d = self.hold(hold_id="H-R", hold_type="resource_release", resource_pool_id="NO-POOL",
                      after_event="STRIP", before_event="STRIP")
        self.assertIn("UNKNOWN_POOL", codes(ei.validate(d)))
        d = self.hold(hold_id="H-R", hold_type="resource_release", after_event="STRIP", before_event="STRIP")
        self.assertIn("MISSING_FIELD", codes(ei.validate(d)))

    def test_hold_vocabulary_and_references(self):
        self.assertIn("INVALID_VALUE", codes(ei.validate(self.hold(hold_type="curing"))))
        self.assertIn("INVALID_VALUE", codes(ei.validate(self.hold(after_event="RELEASE_OR_STRIP"))))
        self.assertIn("UNKNOWN_ELEMENT", codes(ei.validate(self.hold(element_global_id=b.gid("NOPE")))))
        self.assertIn("DUPLICATE_ID", codes(ei.validate(self.hold(hold_id="C1-insp".replace("C1", b.C1)))))

    def test_missing_required_holds_are_blockers_per_element(self):
        d = doc()
        v1(d)["holds"] = [h for h in v1(d)["holds"] if h["element_global_id"] != b.B1]
        found = [x for x in ei.assess(d).blockers if x.code == "HOLD_MISSING"]
        self.assertEqual(len(found), 2)
        self.assertTrue(all(b.B1 in x.path and "V1" in x.path for x in found))
        d = doc()
        v1(d)["holds"] = []
        self.assertEqual(len([x for x in ei.assess(d).blockers if x.code == "HOLD_MISSING"]), 8)

    def test_release_and_strip_holds_are_distinct_types_of_gate(self):
        d = doc()
        v1(d)["holds"] = [h for h in v1(d)["holds"] if h["hold_type"] != "elapsed_time_placeholder"]
        v1(d)["holds"].append({"hold_id": "only-strip", "hold_type": "strip", "element_global_id": b.C1,
                               "after_event": "RELEASE", "before_event": "STRIP",
                               "duration_hours": b.provided(24, "PLACEHOLDER")})
        gaps = {x.path for x in ei.assess(d).blockers if x.code == "HOLD_MISSING"}
        self.assertIn(f"versions.V1.elements.{b.C1}.holds.release_gate", gaps)


class ResourceCapacityTests(unittest.TestCase):
    def pools(self, document, version="V1"):
        return {p.category: p for p in ei.validate(document).model.versions[version].resources}

    def test_three_states_are_distinct(self):
        pools = self.pools(doc())
        self.assertEqual(pools["props"].capacity.state, "MISSING")
        self.assertEqual((pools["stop_end_sets"].capacity.state, pools["stop_end_sets"].capacity.count), ("FINITE", 0))
        self.assertEqual(pools["concrete_delivery"].capacity.state, "UNCONSTRAINED")
        self.assertIsNone(pools["concrete_delivery"].capacity.count)
        self.assertEqual(len({p.capacity.state for p in pools.values()}), 3)

    def test_missing_is_a_blocker_zero_without_demand_and_unconstrained_are_not(self):
        found = {(x.code, x.path) for x in ei.assess(doc()).blockers if "RESOURCE" in x.code}
        self.assertEqual({path for _, path in found}, {"versions.V1.resources.PROPS", "versions.V2.resources.PROPS"})
        self.assertEqual({code for code, _ in found}, {"RESOURCE_CAPACITY_MISSING"})

    def test_zero_capacity_with_demand_is_a_distinct_blocker(self):
        d = b.ready_document()
        for pool in v1(d)["resources"]:
            if pool["category"] == "formwork_sets":
                pool["capacity"] = b.capacity(0)
        found = {x.code for x in ei.assess(d).blockers}
        self.assertIn("RESOURCE_CAPACITY_ZERO_WITH_DEMAND", found)
        self.assertNotIn("RESOURCE_CAPACITY_MISSING", found)

    def test_zero_stop_end_capacity_blocks_only_when_stop_end_area_is_declared(self):
        d = b.ready_document()
        self.assertNotIn("RESOURCE_CAPACITY_ZERO_WITH_DEMAND", blockers(d))
        v1(d)["elements"][b.C1]["formwork"]["F-B"]["temporary_stop_end_m2"] = b.provided(0.72)
        self.assertIn("RESOURCE_CAPACITY_ZERO_WITH_DEMAND", blockers(d))

    def test_absent_props_pool_is_missing_not_zero_and_not_unconstrained(self):
        d = b.ready_document()
        v1(d)["resources"] = [p for p in v1(d)["resources"] if p["category"] != "props"]
        self.assertEqual(ei.validate(d).issues, [])
        found = [x for x in ei.assess(d).blockers if x.code == "RESOURCE_CAPACITY_MISSING"]
        self.assertEqual([x.path for x in found], ["versions.V1.resources.props"])

    def test_unconstrained_must_be_explicit_and_carry_no_count(self):
        d = doc()
        v1(d)["resources"][5]["capacity"]["count"] = 5
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][2]["capacity"] = {"state": "MISSING", "count": 0}
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][0]["capacity"] = {"state": "FINITE", "label": "HYPOTHETICAL", "provenance": b.prov()}
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][0]["capacity"] = {"state": "FINITE", "count": None, "provenance": b.prov()}
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(d)))

    def test_counts_must_be_whole_non_negative_numbers(self):
        for bad in (-1, 1.5, True, "2", float("nan")):
            d = doc()
            v1(d)["resources"][0]["capacity"] = b.capacity(bad)
            self.assertTrue({"INVALID_TYPE", "INVALID_VALUE"} & codes(ei.validate(d)), bad)

    def test_capacity_state_provenance_and_approval(self):
        d = doc()
        del v1(d)["resources"][0]["capacity"]["provenance"]
        self.assertIn("MISSING_PROVENANCE", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][5]["capacity"]["provenance"]["approval_state"] = "APPROVED"
        self.assertIn("NOT_PENDING", codes(ei.validate(d)))

    def test_bcca_price_fractions_are_not_a_physical_count(self):
        d = doc()
        v1(d)["resources"][2]["bcca_price_share"] = 0.104
        self.assertIn("UNKNOWN_FIELD", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][2]["capacity"] = b.capacity(0.104)
        self.assertTrue({"INVALID_TYPE", "INVALID_VALUE"} & codes(ei.validate(d)))

    def synthetic_props(self, **patch):
        d = b.ready_document()
        capacity = {"state": "SYNTHETIC_SET_PER_ELEMENT", "synthetic_option": True, "label": "SYNTHETIC_FIXTURE",
                    "element_sets": {b.B1: "PS-B1", b.S1: "PS-S1"}, "provenance": b.prov()}
        capacity.update(patch)
        for pool in v1(d)["resources"]:
            if pool["category"] == "props":
                pool["capacity"] = capacity
        return d

    def test_complete_prop_set_per_element_option_clears_the_props_blocker(self):
        d = self.synthetic_props()
        result = ei.validate(d)
        self.assertEqual(result.issues, [])
        found = ei.assess(d)
        self.assertNotIn("RESOURCE_CAPACITY_MISSING", {x.code for x in found.blockers if "V1" in x.path})
        capacity = {p.category: p for p in result.model.versions["V1"].resources}["props"].capacity
        self.assertIsNone(capacity.count)
        self.assertTrue(capacity.synthetic_option)

    def test_prop_set_option_is_opt_in_complete_and_has_no_physical_counts(self):
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(self.synthetic_props(synthetic_option=False))))
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(self.synthetic_props(count=4))))
        self.assertIn("PROP_SET_COVERAGE_INCOMPLETE",
                      codes(ei.validate(self.synthetic_props(element_sets={b.B1: "PS-B1"}))))
        self.assertIn("PROP_SET_COVERAGE_INCOMPLETE",
                      codes(ei.validate(self.synthetic_props(element_sets={b.B1: "PS-B1", b.S1: "PS-S1", b.C1: "x"}))))
        self.assertIn("PROP_SET_COVERAGE_INCOMPLETE",
                      codes(ei.validate(self.synthetic_props(element_sets={b.B1: "PS-1", b.S1: "PS-1"}))))
        d = self.synthetic_props()
        for pool in v1(d)["resources"]:
            if pool["category"] == "formwork_sets":
                pool["capacity"] = {"state": "SYNTHETIC_SET_PER_ELEMENT", "synthetic_option": True,
                                    "element_sets": {}, "provenance": b.prov()}
        self.assertIn("CAPACITY_STATE_CONFLICT", codes(ei.validate(d)))

    def test_default_document_never_enables_the_synthetic_option(self):
        text = json.dumps(b.valid_document())
        self.assertNotIn("SYNTHETIC_SET_PER_ELEMENT", text)

    def test_resource_pool_identifiers_and_categories(self):
        d = doc()
        v1(d)["resources"][1]["pool_id"] = "FORM-SETS"
        self.assertIn("DUPLICATE_ID", codes(ei.validate(d)))
        d = doc()
        v1(d)["resources"][0]["category"] = "magic"
        self.assertIn("INVALID_VALUE", codes(ei.validate(d)))

    def test_capacities_are_per_version(self):
        d = doc()
        d["versions"]["V2"]["resources"][0]["capacity"] = b.capacity(5)
        pools = {v: {p.category: p.capacity.count for p in m.resources}
                 for v, m in ei.validate(d).model.versions.items()}
        self.assertEqual((pools["V1"]["formwork_sets"], pools["V2"]["formwork_sets"]), (2, 5))


class ReadinessTests(unittest.TestCase):
    def test_synthetic_document_is_valid_but_not_ready_and_lists_each_gap(self):
        result = ei.assess(b.valid_document())
        self.assertTrue(result.validation.ok)
        self.assertFalse(result.ready)
        self.assertEqual({x.code for x in result.blockers},
                         {"CONCRETE_FIELD_MISSING", "CATALOGUE_NOT_SELECTED", "RESOURCE_CAPACITY_MISSING"})

    def test_resolved_synthetic_document_is_ready_without_filling_anything(self):
        result = ei.assess(b.ready_document())
        self.assertEqual(result.blockers, [])
        self.assertTrue(result.ready)

    def test_missing_element_specification_id_blocks_readiness(self):
        document = b.ready_document()
        element = v1(document)["elements"][b.C1]
        del element["specification_id"]
        assessment = ei.assess(document)
        self.assertTrue(assessment.validation.ok)
        self.assertFalse(assessment.ready)
        self.assertEqual([(x.code, x.path, x.input_id) for x in assessment.blockers],
                         [("ELEMENT_SPECIFICATION_MISSING",
                           f"versions.V1.elements.{b.C1}.specification_id", "UI08")])
        self.assertNotIn("specification_id", element)

    def test_invalid_document_is_never_ready(self):
        d = b.ready_document()
        d["scope"] = "real_project"
        result = ei.assess(d)
        self.assertFalse(result.ready)
        self.assertFalse(result.validation.ok)

    def test_blockers_are_deterministic_and_carry_code_path_and_message(self):
        first = ei.assess(b.valid_document()).blockers
        second = ei.assess(copy.deepcopy(b.valid_document())).blockers
        self.assertEqual(first, second)
        for blocker in first:
            self.assertTrue(blocker.code and blocker.path and blocker.message)

    def test_nothing_is_filled_by_assessment(self):
        d = b.valid_document()
        before = json.dumps(d, sort_keys=True)
        ei.assess(d)
        self.assertEqual(json.dumps(d, sort_keys=True), before)

    def test_report_is_labelled_and_never_claims_approval_or_eligibility(self):
        report = ei.assess(b.valid_document()).to_dict()
        self.assertEqual((report["scope"], report["real_project_eligible"]), ("hypothetical_fixture_only", False))
        self.assertEqual(report["approval_state"], "ALL_PENDING")
        self.assertFalse(report["ready"])
        text = json.dumps(report)
        for word in ("APPROVED", "VALIDATED"):
            self.assertNotIn(f'"{word}"', text)
        self.assertEqual(len(report["missing_input_register"]), len(report["blockers"]))

    def test_missing_input_register_groups_by_version_when_scoped(self):
        register = ei.assess(b.valid_document()).to_dict()["missing_input_register"]
        self.assertEqual({row["version"] for row in register}, {None, "V1", "V2"})


class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads(SCHEMA.read_text(encoding="utf-8"))

    def test_schema_is_machine_readable_and_closed(self):
        self.assertEqual(self.schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(self.schema["additionalProperties"])
        self.assertEqual(set(self.schema["required"]), set(ei.TOP_LEVEL_REQUIRED))
        self.assertEqual(set(self.schema["properties"]), set(ei.TOP_LEVEL_FIELDS))

    def test_every_definition_is_closed_to_unknown_fields(self):
        for name, definition in self.schema["$defs"].items():
            if definition.get("type") == "object" and "properties" in definition:
                self.assertIs(definition.get("additionalProperties"), False, name)

    def test_enumerations_match_the_validator_constants(self):
        defs = self.schema["$defs"]
        self.assertEqual(set(defs["family"]["enum"]), set(ei.FAMILIES))
        self.assertEqual(set(defs["construction_method"]["enum"]), set(ei.CONSTRUCTION_METHODS))
        self.assertEqual(set(defs["hold_type"]["enum"]), set(ei.HOLD_TYPES))
        self.assertEqual(set(defs["lifecycle_event"]["enum"]), set(ei.EVENTS))
        self.assertEqual(set(defs["capacity_state"]["enum"]), set(ei.CAPACITY_STATES))
        self.assertEqual(set(defs["resource_category"]["enum"]), set(ei.RESOURCE_CATEGORIES))
        self.assertEqual(set(defs["label"]["enum"]), set(ei.LABELS))
        self.assertEqual(set(defs["scenario_id"]["enum"]), set(ei.SCENARIO_IDS))
        self.assertEqual(set(defs["sequence_mode"]["enum"]), set(ei.SEQUENCE_MODES))
        self.assertEqual(defs["approval_state"]["const"], "PENDING")
        self.assertEqual(self.schema["properties"]["scope"]["const"], "hypothetical_fixture_only")
        self.assertIs(self.schema["properties"]["real_project_eligible"]["const"], False)

    def test_fixture_keys_are_known_to_the_schema(self):
        document = b.valid_document()
        self.assertLessEqual(set(document), set(self.schema["properties"]))
        version = self.schema["$defs"]["version"]["properties"]
        self.assertLessEqual(set(document["versions"]["V1"]), set(version))
        element = self.schema["$defs"]["element"]["properties"]
        self.assertLessEqual(set(document["versions"]["V1"]["elements"][b.C1]), set(element))

    def test_schema_documents_that_missing_is_a_state_and_not_a_default(self):
        declared = self.schema["$defs"]["declared"]
        self.assertEqual({"MISSING", "PROVIDED"}, set(declared["properties"]["state"]["enum"]))


class ModuleBoundaryTests(unittest.TestCase):
    def test_no_solver_estimation_or_scheduler_imports(self):
        tree = ast.parse(inspect.getsource(ei))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported |= {alias.name for alias in node.names}
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
        for name in imported:
            self.assertFalse(name.startswith(("ortools", "pmi_core.estimation", "pmi_core.scheduling",
                                              "pmi_core.optimization", "research")), name)

    def test_module_exposes_no_estimation_or_scheduling_entry_point(self):
        public = {name for name in dir(ei) if not name.startswith("_")}
        for forbidden in ("estimate", "schedule", "run_cpm", "solve", "estimate_frame"):
            self.assertNotIn(forbidden, public)


if __name__ == "__main__":
    unittest.main()
