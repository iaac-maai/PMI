import csv
from copy import deepcopy
from hashlib import sha256
import json
from math import fsum
from pathlib import Path
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from build import HERE, ROOT, build, materialize_inputs
from dependency import compile_preview, path, translate_links


class EngineeringCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence, cls.preview = build()
        cls.inputs = materialize_inputs()
        cls.supersessions = {row["address"]: row for row in cls.inputs["merge_ledger"]["entries"]
                             if row["action"] == "superseded"}

    def fixture(self, revision="V1"):
        candidate = self.inputs["configured"]["candidates"][revision]
        section = candidate["configuration"]["versions"][revision]
        observation = next(row for row in self.inputs["prior_graph"]["results"] if row["version"] == revision)
        return deepcopy((revision, section["source_sha256"], section, candidate["intake"], observation, self.supersessions))

    def test_api_contracts_and_saved_exports_are_deterministic(self):
        schema = json.loads((HERE / "engineering.schema.json").read_bytes())
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema)
        for name, result in (("evidence.json", self.evidence), ("dependency_preview.json", self.preview)):
            with self.subTest(name=name):
                validator.validate(result)
                self.assertEqual(result, json.loads((HERE / name).read_bytes()))
        self.assertEqual((self.evidence, self.preview), build())

    def test_all_18_identity_rows_bind_to_source_and_shared_ids(self):
        by_revision = {}
        for revision, version in self.evidence["versions"].items():
            self.assertEqual(len(version["elements"]), 9)
            by_revision[revision] = {row["pmi_element_id"]: (row["global_id"], row["pmi_application_id"])
                                     for row in version["elements"]}
            self.assertEqual(len(by_revision[revision]), 9)
            self.assertEqual({row["revision"] for row in version["elements"]}, {revision})
            self.assertEqual({row["source_sha256"] for row in version["elements"]}, {version["source_sha256"]})
            self.assertEqual({row["global_id"] for row in version["elements"]},
                             {row["global_id"] for side in version["contact_interfaces"] for row in side["elements"]})
        self.assertEqual(by_revision["V1"], by_revision["V2"])

    def test_version_quantities_remain_dimensioned_and_derived(self):
        for revision, version in self.evidence["versions"].items():
            expected = self.inputs["v5_intake"]["quantities"][revision]
            for key, unit, kind, expected_key in (
                ("net_concrete", "m3", "calculated", "concrete_m3"),
                ("formed_area", "m2", "hypothetical", "fb_staged_m2"),
                ("reinforcement", "kg", "synthetic", "reinforcement_kg"),
            ):
                with self.subTest(revision=revision, key=key):
                    quantities = [row["quantities"][key] for row in version["elements"]]
                    self.assertAlmostEqual(fsum(item["value"] for item in quantities), expected[expected_key], places=8)
                    self.assertEqual({(item["unit"], item["classification"], item["approval_state"])
                                      for item in quantities}, {(unit, kind, "PENDING")})

    def test_element_register_exposes_real_unresolved_inputs_and_no_durations(self):
        for version in self.evidence["versions"].values():
            self.assertTrue(version["readiness"]["geometry_ready"])
            self.assertFalse(version["readiness"]["schedule_eligible"])
            self.assertFalse(version["readiness"]["publication_eligible"])
            for row in version["elements"]:
                self.assertIn("CONCRETE_FIELD_MISSING", {item["code"] for item in row["missing_inputs"]})
                self.assertIn("INSPECTION_BASIS_MISSING", {item["code"] for item in row["missing_inputs"]})
                self.assertTrue(all(activity["duration"] is None and not activity["schedulable"]
                                    for activity in row["activity_package"]["activities"]))

    def test_source_pins_and_wrong_revision_refused(self):
        version, source, section, intake, observed, ledger = self.fixture()
        with self.assertRaisesRegex(ValueError, "different source"):
            compile_preview(version, "f" * 64, section, intake, observed, ledger)
        with self.assertRaisesRegex(ValueError, "different source"):
            compile_preview("V2", source, section, intake, observed, ledger)

    def test_exact_36_edges_and_no_inferred_contacts(self):
        for revision, expected_edges, expected_contacts in (("V1", 16, 16), ("V2", 20, 24)):
            *_, observed, _ = self.fixture(revision)
            result = self.preview["versions"][revision]
            self.assertEqual(result["inventory"]["physical_contact_instances"], expected_contacts)
            self.assertEqual(result["inventory"]["physical_support_relationship_records"], 16)
            self.assertEqual(len(result["cross_element_dependencies"]), expected_edges)
            self.assertEqual({(e["predecessor"], e["successor"], e["role"]) for e in result["cross_element_dependencies"]},
                             {(e["from"], e["to"], e["role"]) for e in observed["confirmed_intake_links"]})
            self.assertEqual(result["executable_cross_element_dependencies"], [])

    def test_all_16_horizontal_bounds_with_verified_source_endpoints(self):
        file = ROOT / "outputs/dec03_codex_recovery_20261201/followup_v2/horizontal_reachability.csv"
        with file.open(encoding="utf-8", newline="") as stream:
            expected = {row["interface_id"]: row for row in csv.DictReader(stream)}
        actual = {bound["interface_id"]: bound for version in self.preview["versions"].values()
                  for bound in version["horizontal_reachability"]}
        self.assertEqual(len(expected), 16)
        self.assertEqual(actual.keys(), expected.keys())
        for name, bound in actual.items():
            with self.subTest(interface=name):
                prior = expected[name]
                self.assertEqual((bound["source"], bound["destination"]), (prior["source_id"], prior["destination_id"]))
                self.assertIsNone(bound["previous_untimed_path"])
                self.assertFalse(bound["isolated_candidate_direct"])
                self.assertEqual(bound["isolated_candidate_path"][0], bound["source"])
                self.assertEqual(bound["isolated_candidate_path"][-1], bound["destination"])

    def test_all_24_vertical_supersessions_preserve_source_and_joint_order(self):
        matched = set()
        for revision, version in self.preview["versions"].items():
            for obligation in version["joint_obligations"]:
                if obligation["orientation"] != "vertical":
                    continue
                address = f"joints/{revision}/{obligation['interface_id']}/dependencies"
                matched.add(address)
                supersession = self.supersessions[address]
                self.assertEqual(obligation["supersession"], supersession)
                self.assertEqual(obligation["declared_bounds"], supersession["after"])
                self.assertEqual(supersession["before"]["after"]["event"], "RELEASE")
                self.assertEqual(supersession["before"]["before"]["event"], "POUR")
                self.assertEqual(supersession["after"]["after"]["event"], "STRIP")
                self.assertEqual(supersession["after"]["before"]["event"], "FORM")
                prepare, inspect = obligation["preview_nodes"]
                self.assertEqual((prepare["kind"], inspect["kind"]), ("joint_preparation", "inspection"))
                self.assertEqual(path(obligation["preview_order"], obligation["predecessor"], obligation["successor"]),
                                 [obligation["predecessor"], prepare["id"], inspect["id"], obligation["successor"]])
                self.assertFalse(obligation["execution_authorized"])
        self.assertEqual(len(matched), 24)
        self.assertEqual(matched, self.supersessions.keys())

    def test_missing_and_duplicate_declarations_fail(self):
        version, source, section, intake, observed, ledger = self.fixture()
        entries = intake["dependency_candidates"]
        missing = entries.pop()
        with self.assertRaisesRegex(ValueError, "exactly the verified"):
            compile_preview(version, source, section, intake, observed, ledger)
        entries.extend([missing, deepcopy(missing)])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            compile_preview(version, source, section, intake, observed, ledger)
        entries.pop()
        del entries[-1]["confirmed_declaration"]
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            compile_preview(version, source, section, intake, observed, ledger)

    def test_foreign_endpoint_and_contradiction_fail(self):
        revision, source, section, intake, *_ = self.fixture()
        entries = intake["dependency_candidates"]
        row = entries[0]
        row["confirmed_declaration"]["predecessor_global_id"] = "FOREIGN"
        with self.assertRaisesRegex(ValueError, "contradict"):
            translate_links(revision, source, section["elements"], entries)
        row["predecessor_global_id"] = "FOREIGN"
        with self.assertRaisesRegex(ValueError, "revision-scoped"):
            translate_links(revision, source, section["elements"], entries)

    def test_elapsed_and_working_lag_require_explicit_meaning(self):
        revision, source, section, intake, *_ = self.fixture()
        row = intake["dependency_candidates"][0]
        declaration = row["confirmed_declaration"]
        declaration["lag_basis"] = "working"
        with self.assertRaisesRegex(ValueError, "registered calendar"):
            translate_links(revision, source, section["elements"], [row], ["R0-SYNTHETIC"])
        declaration["calendar_id"] = "R0-SYNTHETIC"
        translated, = translate_links(revision, source, section["elements"], [row], ["R0-SYNTHETIC"])
        self.assertEqual(translated.calendar_id, "R0-SYNTHETIC")
        declaration["lag_basis"] = "elapsed"
        with self.assertRaisesRegex(ValueError, "no calendar"):
            translate_links(revision, source, section["elements"], [row])

    def test_symbolic_cycle_refused(self):
        inputs = self.fixture()
        good = compile_preview(*inputs)
        obligation = good["joint_obligations"][0]
        obligation["preview_order"].append([obligation["successor"], obligation["predecessor"]])
        with patch("dependency.compile_joint_obligations", return_value=[obligation]):
            with self.assertRaisesRegex(ValueError, "Cycle in the symbolic"):
                compile_preview(*inputs)

    def test_stable_ids_and_same_order_on_input_reordering(self):
        inputs = self.fixture()
        original = compile_preview(*inputs)
        inputs[3]["dependency_candidates"].reverse()
        inputs[3]["joint_preparation"]["interfaces"].reverse()
        self.assertEqual(original, compile_preview(*inputs))

    def test_reference_is_distinct_and_frozen_bytes_still_match(self):
        raw = (ROOT / "research/implementation/stage5_4b_integration/r0_5_schedule.json").read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), "c892fe2756b943eb186bb7676ab0f3161b388e06c6df41b2a9ef9e850a22a9e0")
        reference = json.loads(raw)
        self.assertEqual(reference["proof"]["project_makespan_minutes"], 14850)
        self.assertEqual(len(reference["activities"]), 21)
        self.assertFalse(self.evidence["execution_authorized"])
        self.assertNotEqual(reference["source_ifc_sha256"], self.evidence["versions"]["V1"]["source_sha256"])
