"""Response contract /2 (O-F1, STRIP-F1, C-F1) and inspection readiness, on synthetic candidates only."""

from copy import deepcopy
import unittest

from fixtures_engineering import builders as b
from pmi_core.construction import s4_application
from pmi_core.construction.engineering_addendum import VERSION, VERSION_2, apply_addendum
from tests.test_s4_application_integration import candidate_report, request

PROV = b.prov()
PERMITTED = {"state": "PERMITTED", "max_segments": 2, "min_segment_minutes": 30, "restart_overhead_minutes": 15,
             "retention_during_gap": "retain", "same_mode_on_restart": True, "voluntary_pause": False,
             "cold_joint_authorization_ref": "synthetic cold-joint declaration"}


def workforce():
    return {"contract_version": "pmi-workforce/1",
            "workers": {"TO00400": {"count": 2, "provenance": PROV}, "TP00100": {"count": 1, "provenance": PROV}},
            "crews": {"CREWS": {"composition": {"TO00400": 2, "TP00100": 1}, "available_crews": 1,
                                "working_method": "trade_parallel", "provenance": PROV}}}


def strip(value, **extra):
    return {"versions": ["V1"], "selector": {"global_ids": [b.C1]}, "provenance": PROV,
            "fields": {"strip": {"productivity": {"value": value, "unit": "m2/crew_h", "crew_pool_id": "CREWS",
                                                  "area_basis": "standard_bundled_and_staged", **extra}}}}


BASIS = {"code": "05HED00001", "coefficients": {"TO00400": 0.03, "TP00100": 0.15}}


class ResponseV2Tests(unittest.TestCase):
    def setUp(self):
        self.base = candidate_report()

    def v2(self):
        response = request(self.base)
        response["contract_version"] = VERSION_2
        return response

    def test_v1_documents_remain_valid_and_v1_rejects_v2_fields(self):
        apply_addendum(self.base, request(self.base))
        apply_addendum(self.base, self.v2())
        response = request(self.base)
        response["operating_inputs"] = {"V1": {"restart_policy": {"value": {"state": "NOT_PERMITTED"},
                                                                    "provenance": PROV}}}
        with self.assertRaisesRegex(ValueError, "Invalid addendum fields"):
            apply_addendum(self.base, response)
        response = request(self.base)
        response["workforce"] = {"V1": workforce()}
        with self.assertRaisesRegex(ValueError, "Invalid addendum fields"):
            apply_addendum(self.base, response)

    def test_restart_policy_null_missing_invalid_and_supported(self):
        response = self.v2()
        response["operating_inputs"] = {"V1": {"restart_policy": None,
                                               "supply": {"value": {"state": "UNCONSTRAINED"}, "provenance": PROV}}}
        accepted = apply_addendum(self.base, response)["candidates"]["V1"]["intake"]["accepted_addendum_inputs"]
        self.assertNotIn("restart_policy", accepted)  # null stays unresolved; UNCONSTRAINED implies nothing
        for bad in ({"state": "UNKNOWN"}, {**PERMITTED, "same_mode_on_restart": False},
                    {k: v for k, v in PERMITTED.items() if k != "cold_joint_authorization_ref"}, "no restart"):
            response["operating_inputs"]["V1"]["restart_policy"] = {"value": bad, "provenance": PROV}
            with self.subTest(policy=bad), self.assertRaises(ValueError):
                apply_addendum(self.base, response)
        for good in ({"state": "NOT_PERMITTED"}, PERMITTED):
            response["operating_inputs"]["V1"]["restart_policy"] = {"value": good, "provenance": PROV}
            result = apply_addendum(self.base, response)["candidates"]["V1"]["intake"]["accepted_addendum_inputs"]
            self.assertEqual(result["restart_policy"]["value"], good)

    def test_fabricated_or_misapplied_catalogue_code_refused_in_both_versions(self):
        for contract in (VERSION, VERSION_2):
            for selection in ({"COL": "05HHP99999"}, {"BEAM": "05HHP00103"}, {"COL": "05HED00001"}):
                response = request(self.base)
                response["contract_version"] = contract
                spec = deepcopy(b.ready_document()["concrete_specification"])
                spec["catalogue_selection"]["value"] = selection
                response["shared_specification"] = {"versions": ["V1"], "value": spec, "provenance": PROV}
                with self.subTest(contract=contract, selection=selection):
                    with self.assertRaisesRegex(ValueError, "Catalogue applicability refused"):
                        apply_addendum(self.base, response)

    def test_workforce_and_catalogue_derived_strip_productivity(self):
        response = self.v2()
        response["workforce"] = {"V1": workforce()}
        response["element_declarations"] = [strip(20 / 3, catalogue_basis=BASIS)]
        stored = apply_addendum(self.base, response)["candidates"]["V1"]["intake"]["accepted_addendum_inputs"]
        self.assertEqual(stored["strip_productivity"][b.C1]["catalogue_basis"], BASIS)
        self.assertEqual(stored["workforce"]["crews"]["CREWS"]["available_crews"], 1)
        cases = {"headcount as crews": ("available_crews", 3, "HEADCOUNT_NOT_CREW_COUNT"),
                 "missing composition": ("composition", None, "CREW_COMPOSITION_MISSING")}
        for name, (field, value, message) in cases.items():
            bad = deepcopy(response)
            bad["workforce"]["V1"]["crews"]["CREWS"][field] = value
            with self.subTest(case=name), self.assertRaisesRegex(ValueError, message):
                apply_addendum(self.base, bad)
        for name, (value, basis, message) in {
                "value not derived": (50 / 3, BASIS, "differs from the declared derivation"),
                "altered coefficients": (20 / 3, {**BASIS, "coefficients": {"TO00400": 0.03, "TP00100": 0.1}},
                                         "differ from the catalogue"),
                "installation item": (20 / 3, {**BASIS, "code": "05HEM00001"}, "Catalogue applicability")}.items():
            bad = deepcopy(response)
            bad["element_declarations"] = [strip(value, catalogue_basis=basis)]
            with self.subTest(case=name), self.assertRaisesRegex(ValueError, message):
                apply_addendum(self.base, bad)
        bad = self.v2()
        bad["element_declarations"] = [strip(20 / 3, catalogue_basis=BASIS)]
        with self.assertRaisesRegex(ValueError, "needs a declared crew composition"):
            apply_addendum(self.base, bad)

    def test_missing_inspection_criterion_is_a_readiness_gap(self):
        candidate = candidate_report()["candidates"]["V1"]
        gaps = s4_application.inspection_readiness(candidate)
        holds = [h for h in candidate["configuration"]["versions"]["V1"]["holds"] if h["hold_type"] == "inspection"]
        self.assertEqual(len(gaps), len([h for h in holds if (h.get("criterion") or {}).get("state") != "PROVIDED"
                                         or (h.get("hours_basis") or {}).get("value") != "inspector_working_time"
                                         or (h.get("duration_hours") or {}).get("label") == "PLACEHOLDER"
                                         or not (h.get("duration_hours") or {}).get("value")]))
        response = request(self.base)
        response["element_declarations"] = [{"versions": ["V1"], "selector": {"family": "COL"}, "provenance": PROV,
                                             "fields": {"inspection": {"hours_basis": "elapsed_hold",
                                                                       "duration": {"value": 1, "unit": "h"}}}}]
        projected = apply_addendum(self.base, response)["candidates"]["V1"]
        problems = {g["hold_id"]: g["problems"] for g in s4_application.inspection_readiness(projected)}
        column_holds = [h["hold_id"] for h in projected["configuration"]["versions"]["V1"]["holds"]
                        if h["hold_type"] == "inspection" and h["element_global_id"] == b.C1]
        self.assertTrue(column_holds)
        for hold_id in column_holds:
            self.assertIn("hours_basis_not_consumed_by_production", problems[hold_id])
            if "criterion_missing" not in problems[hold_id]:
                self.fail("A hold without a declared criterion must be reported before production")


if __name__ == "__main__":
    unittest.main()
