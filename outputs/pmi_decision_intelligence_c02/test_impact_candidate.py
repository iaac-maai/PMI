"""Developer controls for the isolated engine and real local IFC upload API."""

from copy import deepcopy
from hashlib import sha256
from http.client import HTTPConnection
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import quote, urlencode

import impact_server as api
from engineering import graph_path, index_graph
from impact import assess, DIRECT, NO_IMPACT
from matching import classify_changes, compare_graphs, opening_hosts

FIXTURES = api.AUTONOMOUS / "fixtures"
EVIDENCE = api.HERE / "evidence"


def load_fixture_builders():
    spec = spec_from_file_location("impact_fixture_builders", FIXTURES / "make_fixtures.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LiveUploadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = api.service.IntegrationServer(("127.0.0.1", 0), api.Handler)
        cls.server.assessments = api.Assessments()
        cls.server.ui_mode = "option-a"
        cls.thread = Thread(target=cls.server.serve_forever)
        cls.thread.start()
        cls.addClassCleanup(cls.close_server)
        cls.workspace = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
        cls.sources = [api.autonomous.S4_DIR / f"S4_{version}_computational_IFC4.ifc" for version in ("V1", "V2")]

    @classmethod
    def close_server(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def request(self, method, route, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=180)
        try:
            conn.request(method, route, body=body, headers=headers or {})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def upload(self, original, revised, *, workspace=None, epoch=1):
        a, b = original.read_bytes(), revised.read_bytes()
        content = len(a).to_bytes(4, "big") + a + b
        return self.request("POST", api.API + "/assess", content, {
            "Content-Type": "application/octet-stream", "X-Original-Name": quote(original.name),
            "X-Revised-Name": quote(revised.name), "X-PMI-Workspace": workspace or self.workspace,
            "X-PMI-Upload-Sequence": str(epoch),
        })

    def resource(self, ctx, kind="export", workspace=None, project=None):
        parameters = urlencode({"a": ctx["baseline_sha256"], "b": ctx["revised_sha256"],
                                "project": project or ctx["project_id"]})
        path = f"{api.API}/{ctx['assessment_id']}/{kind}?{parameters}"
        return self.request("GET", path, headers={"X-PMI-Workspace": workspace or ctx["workspace_id"]})

    def save_evidence(self, name, ctx):
        if os.environ.get("PMI_IMPACT_RECORD_EVIDENCE") != "1":
            return
        EVIDENCE.mkdir(exist_ok=True)
        status, report = self.resource(ctx)
        self.assertEqual(status, 200)
        self.assertNotIn("generations", report["data"])
        (EVIDENCE / name).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def test_s4_actual_bytes_and_engineering_bound(self):
        status, output = self.upload(*self.sources, workspace="11111111111111111111111111111111")
        self.assertEqual(status, 200, output.get("error"))
        ctx, data = output["context"], output["data"]
        self.assertEqual(ctx["project_id"], "s4")
        self.assertEqual((ctx["baseline_sha256"], ctx["revised_sha256"]), tuple(api.contracts.S4.values()))
        self.assertEqual(data["counts"]["new_phases"], 0)
        self.assertTrue(all(phase["impact_ids"] for phase in data["phases"] if DIRECT in phase["statuses"]))
        self.assertTrue(any("computational_geometry" in row["categories"] for row in data["architectural_changes"]))
        for side in ("baseline", "revised"):
            g = data["generations"][side]
            self.assertEqual((len(g["generation"]["activities"]), len(g["generation"]["dependencies"]["edges"])), (81, 108))
            self.assertEqual(len(g["meshes"]), 9)
            coverage = data["joint_coverage_summary"][side]
            self.assertEqual(coverage["horizontal"]["endpoint_reachable"], 8)
            self.assertEqual(coverage["horizontal"]["strict_pair_chains"], 4)
            self.assertEqual(coverage["horizontal"]["interface_specific_chains"], 0)
            self.assertEqual(coverage["vertical"]["endpoint_reachable"], 0)
            self.assertEqual(coverage["horizontal"]["pair_chains_with_unique_declared_interface"], 4 if side == "baseline" else 0)
            receipt = data["autonomous_validation_evidence"][side]
            self.assertEqual(receipt["generation_output_sha256"], g["generation"]["binding"]["output_sha256"])
            match = data["engineering_declaration_matches"][side]
            self.assertEqual((match["matched_count"], match["declared_count"]), (8, 16 if side == "baseline" else 20))
        candidate_paths = [row["path"] for row in data["impacts"] if row.get("path") and row["path"]["candidate_edge_ids"]]
        self.assertTrue(candidate_paths)
        for path in candidate_paths:
            self.assertEqual(path["graph_coverage"], "INCOMPLETE")
            self.assertTrue(all(edge["id"] in data["path_edge_records"][path["revision"]] for edge in path["edges"]))
        self.assertTrue(all(row["source_record_id"] in data["source_records"] for row in data["impacts"]))
        self.assertFalse(data["readiness"]["timed_schedule_eligible"])
        for resource in sorted(api.SECTIONS):
            code, response = self.resource(ctx, kind=resource)
            self.assertEqual(code, 200, resource)
            self.assertEqual(response["context"], ctx, resource)
        self.save_evidence("s4_v1_v2_impact.json", ctx)

    def test_identical_keeps_readiness_and_has_no_new_revision_impact(self):
        status, output = self.upload(self.sources[0], self.sources[0], workspace="22222222222222222222222222222222")
        self.assertEqual(status, 200, output.get("error"))
        data = output["data"]
        self.assertTrue(data["identical_bytes"])
        self.assertEqual(data["impacts"], [])
        self.assertTrue(all(p["status"] == NO_IMPACT for p in data["phases"]))
        self.assertTrue(data["readiness"]["coverage"]["baseline"]["issues"])
        self.save_evidence("negative_identical_s4_v1.json", output["context"])

    def test_small_frame_keeps_removed_work(self):
        with TemporaryDirectory(prefix="pmi-impact-small-") as folder:
            updated = Path(folder) / "small_frame_revised.ifc"
            load_fixture_builders().small_frame_revised(str(updated))
            status, out = self.upload(FIXTURES / "small_frame.ifc", updated, workspace="33333333333333333333333333333333")
        self.assertEqual(status, 200, out.get("error"))
        self.assertTrue(out["context"]["project_id"].startswith("upload-"))
        self.assertIsNone(out["context"]["engineering_evidence_version"])
        self.assertTrue(out["data"]["graph_changes"]["activities"]["removed"])
        self.assertTrue(out["data"]["graph_changes"]["activities"]["added"])
        self.assertTrue(any("removed" in row["categories"] for row in out["data"]["architectural_changes"]))

    def test_added_and_removed_storey(self):
        with TemporaryDirectory(prefix="pmi-impact-storey-") as folder:
            updated = Path(folder) / "multistorey_extra.ifc"
            load_fixture_builders().multistorey_core_extra_storey(str(updated))
            baseline = FIXTURES / "multistorey_core.ifc"
            status, out = self.upload(baseline, updated, workspace="44444444444444444444444444444444")
            self.assertEqual(status, 200, out.get("error"))
            self.assertGreater(out["data"]["counts"]["new_phases"], 0)
            self.assertTrue(out["data"]["graph_changes"]["storeys"]["added"])
            self.assertIsNone(out["context"]["engineering_evidence_version"])
            self.save_evidence("multistorey_added_storey_impact.json", out["context"])
            status, reverse = self.upload(updated, baseline, workspace="55555555555555555555555555555555")
            self.assertEqual(status, 200, reverse.get("error"))
            self.assertGreater(reverse["data"]["counts"]["removed_phases"], 0)
            self.assertTrue(reverse["data"]["graph_changes"]["storeys"]["removed"])

    def test_stale_cross_workspace_and_cross_project(self):
        code, result = self.upload(self.sources[0], self.sources[0], epoch=2)
        self.assertEqual(code, 200, result.get("error"))
        ctx = result["context"]
        self.assertEqual(self.resource(ctx, workspace="bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")[0], 404)
        self.assertEqual(self.resource(ctx, project="another-project")[0], 409)
        newer = self.upload(self.sources[1], self.sources[1], epoch=3)
        self.assertEqual(newer[0], 200, newer[1].get("error"))
        self.assertEqual(self.resource(ctx)[0], 404)
        self.assertEqual(self.upload(self.sources[0], self.sources[0], epoch=2)[0], 409)

    def test_unauthorized_timed_request_is_refused(self):
        code, result = self.request("POST", api.API + "/schedule", b"{}", {"Content-Type": "application/json"})
        self.assertEqual(code, 404)
        self.assertIn("Timed planning is unavailable", result["error"])

    def test_unrelated_ifc_projects_are_rejected(self):
        status, result = self.upload(FIXTURES / "small_frame.ifc", FIXTURES / "multistorey_core.ifc",
                                     workspace="66666666666666666666666666666666")
        self.assertEqual(status, 422, result)
        self.assertIn("project", result["error"].lower())


class ImpactSemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = api.AUTONOMOUS / "evidence/generation_S4_V1.json"
        cls.baseline = json.loads(cls.original.read_text(encoding="utf-8"))
        cls.revised = deepcopy(cls.baseline)
        cls.revised["binding"]["model_sha256"] = "4" * 64
        cls.column = next(row for row in cls.baseline["elements"] if row["ifc_class"] == "IfcColumn")
        cls.beam = next(row for row in cls.baseline["elements"] if row["ifc_class"] == "IfcBeam")
        cls.slab = next(row for row in cls.baseline["elements"] if row["ifc_class"] == "IfcSlab")

    def comparison(self, element, category="modified", **channels):
        return {"rows": [{"global_id": element["global_id"], "ifc_class": element["ifc_class"], "category": category,
                         "changes": {key: [{"field": field, "before": 1, "after": 2}] for key, field in channels.items()}}]}

    def test_dimensions_map_only_to_changed_supported_elements(self):
        for item, axis in ((self.column, "x"), (self.beam, "y"), (self.slab, "z")):
            with self.subTest(element=item["ifc_class"]):
                result = assess(self.comparison(item, geometry=f"body_axis_{axis}_m"), self.baseline, self.revised)
                target = [x for x in result["impacts"] if x["classification"] == DIRECT and x["category"] == "dimensional"]
                self.assertEqual(len(target), 1)
                self.assertEqual(target[0]["element_ids"], [item["global_id"]])
                self.assertTrue(target[0]["phase_ids"])
                self.assertTrue(all(p["schedule_risk"] == "NOT_ASSESSED" for p in result["phases"]))

    def test_metadata_only_produces_no_impact(self):
        report = self.comparison(self.column, "metadata_only", metadata="SpeckleVersionId")
        out = assess(report, self.baseline, self.revised)
        self.assertEqual(out["impacts"], [])

    def test_material_maps_to_material_review(self):
        out = assess(self.comparison(self.column, material="declared_material"), self.baseline, self.revised)
        direct = [row for row in out["impacts"] if row["category"] == "material" and row["classification"] == DIRECT]
        self.assertEqual(len(direct), 1)
        self.assertIn("strength-release", direct[0]["recommended_review_action"])

    def test_unknown_geometry_or_identity_remains_unresolved(self):
        out = assess(self.comparison({"global_id": "unbound", "ifc_class": "IfcColumn"}, "unresolved"), self.baseline, self.revised)
        self.assertTrue(any(r["classification"] == "UNRESOLVED" for r in out["impacts"]))
        self.assertFalse(any(r["classification"] == DIRECT for r in out["impacts"]))

    def test_changed_contact_does_not_invent_new_interface_identity(self):
        revised = deepcopy(self.revised)
        revised["contacts"][0]["area_m2"] *= 2
        diff = compare_graphs(self.baseline, revised)
        self.assertEqual(len(diff["interfaces"]["modified"]), 1)
        changes = classify_changes({}, self.baseline, revised, graph_diff=diff)
        self.assertTrue(all("physical_interface" in item["categories"] for item in changes))
        self.assertTrue(changes)

    def test_changed_and_missing_dependency_are_visible(self):
        revised = deepcopy(self.revised)
        removed = revised["dependencies"]["edges"].pop()
        modified = revised["dependencies"]["edges"][0]
        modified["status"] = "control_changed_qualification"
        diff = compare_graphs(self.baseline, revised)["dependencies"]
        self.assertEqual([x["id"] for x in diff["removed"]], [removed["id"]])
        self.assertEqual([x["after"]["id"] for x in diff["modified"]], [modified["id"]])

    def test_invalid_graph_refuses_paths(self):
        revised = deepcopy(self.revised)
        edge = revised["dependencies"]["edges"][0]
        revised["dependencies"]["edges"].append({**edge, "id": "control-cycle", "successor": edge["predecessor"], "predecessor": edge["successor"]})
        index = index_graph(revised)
        self.assertTrue(any("cycle" in x for x in index["errors"]))
        self.assertEqual(graph_path(index, [edge["predecessor"]], [edge["successor"]]), [])

    def test_opening_host_identity_is_read_from_actual_ifc(self):
        import ifcopenshell
        import ifcopenshell.util.element

        f = ifcopenshell.open(str(FIXTURES / "small_frame.ifc"))
        slab = f.by_type("IfcSlab")[0]
        opening = f.create_entity("IfcOpeningElement", GlobalId=ifcopenshell.guid.new(), Name="Control opening")
        f.create_entity("IfcRelVoidsElement", GlobalId=ifcopenshell.guid.new(), RelatingBuildingElement=slab, RelatedOpeningElement=opening)
        found = opening_hosts(f.to_string().encode("latin-1"))
        self.assertEqual(found[opening.GlobalId], [slab.GlobalId])


if __name__ == "__main__":
    unittest.main()
