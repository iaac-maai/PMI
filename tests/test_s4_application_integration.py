"""Isolated tests for the S4 addendum, joint packages, handoff and D13 gate."""

from copy import deepcopy
import csv
from hashlib import sha256
from io import StringIO
import unittest
from unittest.mock import patch

from fixtures_engineering import builders as b
from pmi_core.adapters.s4_handoff import offline_identity, renderer_handoff
from pmi_core.construction import engineering_input as core, s4_application
from pmi_core.construction.engineering_addendum import VERSION, apply_addendum, document_digest
from pmi_core.construction.joint_preparation import package_joint_preparation


def joint_record():
    return {
        "interface_id": "V1:J01", "surface_ref": "synthetic-surface-A",
        "element_global_ids": [b.C1, b.B1], "orientation": "vertical",
        "quantity": {"value": 0.4, "unit": "m2"}, "requirement_source": "engineering_declaration",
        "method": "synthetic preparation", "effort": {"basis": "productivity", "value": 2, "unit": "m2/crew_h"},
        "inspection": {"condition": "synthetic surface check", "evidence_ref": "test inspection"},
        "dependencies": {"after": {"element_global_id": b.C1, "event": "STRIP"},
                         "before": {"element_global_id": b.B1, "event": "POUR"}},
        "owner_element_global_id": b.B1,
        "resource_requirements": [{"pool_id": "CREWS", "units": 1}], "provenance": b.prov(),
    }


def candidate_report():
    all_versions = b.valid_document()
    envelopes = {}
    for version, section in all_versions["versions"].items():
        cfg = {**deepcopy(all_versions), "versions": {version: deepcopy(section)}}
        doc = cfg["versions"][version]
        for element in doc["elements"].values():
            element.pop("specification_id")
        for gid in doc["elements"]:
            doc["holds"].append({"hold_id": f"{gid}-strip", "element_global_id": gid, "hold_type": "strip",
                                 "after_event": "RELEASE", "before_event": "STRIP", "duration_hours": b.missing()})
        rows = [{"interface_id": f"{version}:J01", "element_global_ids": [b.C1, b.B1],
                 "orientation": "vertical", "quantity": {"value": 0.4, "unit": "m2"},
                 "requirement_source": "engineering_declaration", "provenance": b.prov(),
                 "method": None, "effort": None, "inspection": None, "dependencies": None}]
        envelopes[version] = {"configuration": cfg, "intake": {
            "joint_preparation": {"interfaces": rows},
            "dependency_candidates": [{"predecessor_global_id": b.C1, "predecessor_event": "RELEASE",
                                       "successor_global_id": b.B1, "successor_event": "FORM"}]}}
        del cfg["concrete_specification"]
    return {"workbook_sha256": "c" * 64, "candidates": envelopes}


def request(base):
    return {"contract_version": VERSION, "workbook_sha256": base["workbook_sha256"],
            "bindings": {
                v: {"source_sha256": x["configuration"]["versions"][v]["source_sha256"],
                    "candidate_sha256": document_digest(x["configuration"])}
                for v, x in base["candidates"].items()},
            "element_declarations": []}


def rule(fields, *, versions=None, selector=None):
    return {"versions": versions or ["V1"], "selector": selector or {"global_ids": [b.C1]},
            "fields": fields, "provenance": b.prov()}


class AddendumTests(unittest.TestCase):
    def test_shared_specification_and_typed_group_preserve_base_and_provenance(self):
        base = candidate_report()
        before = deepcopy(base)
        response = request(base)
        response["shared_specification"] = {
            "versions": ["V2", "V1"], "value": b.ready_document()["concrete_specification"], "provenance": b.prov()}
        response["element_declarations"] = [
            rule({"specification_id": "CS-SYN-01", "inspection": {
                "duration": {"value": 1, "unit": "h"}, "hours_basis": "elapsed_hold", "criterion": "test"}},
                 versions=["V1", "V2"], selector={"family": "COL"})]
        projected = apply_addendum(base, response)
        self.assertEqual(base, before)
        self.assertEqual(apply_addendum(base, response), projected)
        for v, row in projected["candidates"].items():
            self.assertIs(row["execution_authorized"], False)
            self.assertEqual(row["configuration"]["versions"][v]["elements"][b.C2]["specification_id"], "CS-SYN-01")
            self.assertNotIn("specification_id", row["configuration"]["versions"][v]["elements"][b.B1])
            self.assertEqual(row["intake"]["accepted_addendum_inputs"]["element_evidence"][b.C2]
                             ["specification_id"]["approval_state"], "PENDING")

    def test_wrong_evidence_or_applicability_are_refused(self):
        base = candidate_report()
        for field, error in (("source_sha256", "IFC source"), ("candidate_sha256", "Candidate digest")):
            response = request(base)
            response["bindings"]["V1"][field] = "0" * 64
            with self.assertRaisesRegex(ValueError, error):
                apply_addendum(base, response)
        response = request(base)
        response["workbook_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Workbook digest"):
            apply_addendum(base, response)
        response = request(base)
        response["element_declarations"] = [rule({"specification_id": "A"}, selector={"global_ids": ["wrong"]})]
        with self.assertRaisesRegex(ValueError, "element applicability"):
            apply_addendum(base, response)

    def test_conflicting_declarations_and_wrong_units_are_refused(self):
        base = candidate_report()
        response = request(base)
        response["element_declarations"] = [rule({"specification_id": "A"}), rule({"specification_id": "B"})]
        with self.assertRaisesRegex(ValueError, "Conflicting declarations"):
            apply_addendum(base, response)
        response["element_declarations"] = [rule({"strip": {"duration": {"value": 3, "unit": "min"}}})]
        with self.assertRaisesRegex(ValueError, "Expected h"):
            apply_addendum(base, response)

    def test_common_joint_link_and_productivity_rules_expand_per_identity(self):
        base = candidate_report()
        for version, candidate in base["candidates"].items():
            records = candidate["intake"]["joint_preparation"]["interfaces"]
            records.append({**records[0], "interface_id": f"{version}:J02", "orientation": "horizontal"})
        response = request(base)
        response["element_declarations"] = [rule(
            {"strip": {"productivity": {"value": 2, "unit": "m2/crew_h", "area_basis": "standard_and_bundled"}}},
            versions=["V1", "V2"], selector={"family": "COL"})]
        response["joint_rules"] = [
            {"targets": {v: [f"{v}:{identifier}"] for v in ("V1", "V2")}, "orientation": orientation,
             "fields": {"method": method}, "provenance": b.prov()}
            for identifier, orientation, method in (("J01", "vertical", "vertical method"),
                                                    ("J02", "horizontal", "horizontal method"))]
        response["link_rules"] = [{"targets": {v: row["intake"]["dependency_candidates"]
                                               for v, row in base["candidates"].items()},
                                  "fields": {"lag_minutes": 30, "lag_basis": "working"}, "provenance": b.prov()}]
        output = apply_addendum(base, response)
        self.assertEqual(output, apply_addendum(base, response))
        for candidate in output["candidates"].values():
            intake = candidate["intake"]
            self.assertEqual(set(intake["accepted_addendum_inputs"]["strip_productivity"]), {b.C1, b.C2})
            self.assertEqual([row["method"] for row in intake["joint_preparation"]["interfaces"]],
                             ["vertical method", "horizontal method"])
            self.assertEqual(intake["dependency_candidates"][0]["confirmed_declaration"]["lag_minutes"], 30)
        response["joint_rules"][0]["orientation"] = "horizontal"
        with self.assertRaisesRegex(ValueError, "orientation conflict"):
            apply_addendum(base, response)

    def test_partial_link_and_joint_updates_stay_scoped(self):
        base = candidate_report()
        response = request(base)
        row = base["candidates"]["V1"]["intake"]["dependency_candidates"][0]
        response["links"] = {"V1": [{**row, "lag_minutes": 0, "lag_basis": "elapsed", "provenance": b.prov()}]}
        response["joints"] = {"V1": [{"interface_id": "V1:J01",
                                      "fields": {"method": "synthetic method", "effort": None}, "provenance": b.prov()}]}
        result = apply_addendum(base, response)["candidates"]["V1"]["intake"]
        self.assertEqual(result["dependency_candidates"][0]["confirmed_declaration"]["lag_minutes"], 0)
        record = result["joint_preparation"]["interfaces"][0]
        self.assertEqual(record["method"], "synthetic method")
        self.assertIsNone(record["effort"])
        response["joints"]["V1"][0]["fields"]["effort"] = {"basis": "productivity", "value": 0, "unit": "m2/crew_h"}
        with self.assertRaisesRegex(ValueError, "Invalid joint declaration"):
            apply_addendum(base, response)


class JointPackageTests(unittest.TestCase):
    def test_joint_ownership_resources_and_inspection_edges(self):
        version = core.validate(b.valid_document()).model.versions["V1"]
        packages = [{"id": "beam-package", "element_global_id": b.B1}]
        for orientation in ("vertical", "horizontal"):
            record = joint_record()
            record["orientation"] = orientation
            result = package_joint_preparation([record], version, packages, required_interface_ids=["V1:J01"])
            self.assertEqual(result["issues"], [])
            activity, = result["activities"]
            self.assertEqual(activity["package_id"], "beam-package")
            self.assertEqual(activity["resource_requirements"], [{"pool_id": "CREWS", "units": 1}])
            self.assertEqual(activity["quantity"], {"value": 0.4, "unit": "m2"})
            self.assertEqual(activity["approval_state"], "PENDING")
            self.assertEqual([edge["successor"] for edge in result["dependencies"]],
                             [activity["id"], activity["inspection_activity_id"], f"{b.B1}:POUR"])

    def test_reciprocal_joint_or_missing_inputs_block_the_graph(self):
        version = core.validate(b.valid_document()).model.versions["V1"]
        packages = [{"id": "beam-package", "element_global_id": b.B1}]
        original = joint_record()
        reverse = {**joint_record(), "interface_id": "V1:J02", "element_global_ids": [b.B1, b.C1]}
        result = package_joint_preparation([original, reverse], version, packages)
        self.assertIn("DUPLICATE_JOINT_SURFACE", {row["code"] for row in result["issues"]})
        self.assertEqual(result["dependencies"], [])
        original.update(method=None, effort=None, resource_requirements=[])
        result = package_joint_preparation([original], version, packages)
        self.assertEqual(result["activities"][0]["status"], "blocked")
        self.assertIsNone(result["activities"][0]["effort"])
        self.assertEqual(result["dependencies"], [])


class ExecutionAndIdentityTests(unittest.TestCase):
    def test_zero_core_diagnostics_does_not_enable_s4_execution(self):
        candidate = candidate_report()["candidates"]["V1"]
        evidence = {"integrity": {"passed": True}, "provenance": {"passed": True}}
        report = s4_application.readiness_report("V1", candidate, {"blockers": []}, {}, evidence,
                                                 base_candidate_sha256="a" * 64)
        self.assertEqual(report["gates"]["core_readiness"], "pass")
        self.assertEqual(report["gates"]["d13_authorization"], "blocked")
        self.assertFalse(report["execution_authorized"])
        candidate["intake"]["accepted_addendum_inputs"] = {
            "curing_conditions": {}, "release_criterion": {}, "staged_supply": {},
            "supply": {"value": {"state": "MISSING"}},
        }
        report = s4_application.readiness_report("V1", candidate, {"blockers": []}, {}, evidence,
                                                 base_candidate_sha256="a" * 64, addendum_sha256="b" * 64)
        # O-F1: restart policy is reported separately and never inferred from the supply state.
        self.assertEqual(report["missing_operating_fields"], ["restart_policy", "supply"])
        self.assertEqual(report["gates"]["engineering_addendum"], "blocked")
        self.assertEqual(report["gates"]["inspection_readiness"], "blocked")
        self.assertTrue(report["inspection_gaps"])
        with patch("pmi_core.application.run_controlled_pipeline") as engine:
            with self.assertRaisesRegex(ValueError, "D13_ACTIVE"):
                s4_application.execute_s4()
            engine.assert_not_called()

    def test_crosswalk_preserves_offline_only_evidence_and_refuses_duplicate_ids(self):
        stream = StringIO()
        writer = csv.writer(stream)
        writer.writerow(("version_label", "computational_ifc_sha256", "ifc_global_id_computational",
                         "pmi_element_id", "speckle_application_id"))
        writer.writerow(("V1", "a" * 64, b.C1, "C01", "offline-id"))
        data = stream.getvalue().encode("utf-8")
        bindings = {"V1": {"source_sha256": "a" * 64, "element_global_ids": [b.C1]}}
        identity = offline_identity(data, bindings, expected_sha256=sha256(data).hexdigest())
        self.assertEqual(identity["official_speckle_viewer"], "not_run")
        self.assertEqual(identity["versions"]["V1"]["rows"][0]["pmi_element_id"], "C01")
        duplicate = data + data.splitlines(keepends=True)[1]
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            offline_identity(duplicate, bindings, expected_sha256=sha256(duplicate).hexdigest())

    def test_synthetic_renderer_handoff_refuses_unknown_viewer_identity(self):
        source = "a" * 64
        identity = {"versions": {"V1": {"source_ifc_sha256": source,
                                        "rows": [{"ifc_global_id_computational": b.C1}]}}}
        approvals = {f"AP-{i}" for i in range(88)}
        schedule = {"contract_version": "pmi-schedule/1", "source_ifc_sha256": source, "real_project_eligible": False,
                    "internal_timestamp_validated": True, "proof": {"status": "OPTIMAL", "schedule_scope": "complete_project"},
                    "pending_approvals": [{"approval_id": x, "status": "PENDING"} for x in approvals],
                    "activities": [{"activity_id": "synthetic-work", "ifc_global_id": b.C1}],
                    "cost": {"currency": "EUR", "total_direct_reference_eur": 1}, "capacity_checks": []}
        manifest = {"scheduling": {"calendar": {"timezone": "UTC"}}}
        viewer = {"contract_version": "pmi-ifc4d-viewer/1",
                  "activities_by_id": {"synthetic-work": {"element_global_ids": [b.C1]}}}
        adapted = {"status": "AVAILABLE", "version": "V1", "fixture": True,
                   "summary": {"source_ifc_sha256": source}}
        self.assertEqual(renderer_handoff("V1", schedule, manifest, viewer, identity, approvals, adapted)["status"],
                         "CONFORMANT")
        viewer["activities_by_id"]["synthetic-work"]["element_global_ids"] = [b.B1]
        result = renderer_handoff("V1", schedule, manifest, viewer, identity, approvals, adapted)
        self.assertEqual(result["issues"], ["VIEWER_IDENTITY_MISMATCH"])
        self.assertIsNone(result["viewer_payload"])
