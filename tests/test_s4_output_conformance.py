"""Exercise the unmodified S4 adapter using untethered synthetic output payloads."""

import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from pmi_core.adapters.s4_conformance import schedule_issues, with_capacity_display

ROOT = Path(__file__).resolve().parents[1]
S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC"
R0 = "8932ed0e043a1fb1252e51b223166c5c15b81f4969018a7e18c49e2802282c2c"


class S4ConformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("s4_schedule_adapter", S4 / "app/src/s4_schedule_adapter.py")
        cls.adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.adapter)
        cls.identity = cls.adapter.load_identity(S4 / "reports/S4_Identity_Crosswalk.csv")
        cls.approvals = []
        for name in ("engineering_approval_review/priority_approval_register.csv",
                     "stage5_4a_independent_verification/engineering_approval_addendum.csv"):
            with (ROOT / "research/validation" / name).open(encoding="utf-8-sig") as source:
                cls.approvals.extend({"approval_id": row["approval_id"], "status": row["status"]}
                                     for row in csv.DictReader(source))

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        fixture = S4 / "app/tests/fixtures/synthetic_schedules/V1"
        self.schedule = json.loads((fixture / "schedule.json").read_bytes())
        self.schedule["pending_approvals"] = [dict(row) for row in self.approvals]
        self.schedule["capacity_checks"] = []
        self.schedule["cost"]["currency"] = "EUR"
        self.manifest = json.loads((fixture / "manifest.json").read_bytes())
        ident = self.identity["V1"]
        self.sha, = ident["expected_sha256"]
        self.known = set(ident["by_gid"])
        (self.folder / "SYNTHETIC_TEST_FIXTURE").touch()

    def review(self):
        return schedule_issues(self.schedule, self.manifest, source_sha256=self.sha,
                               approval_ids={row["approval_id"] for row in self.approvals},
                               known_global_ids=self.known)

    def adapt(self):
        for file, document in (("schedule.json", self.schedule), ("manifest.json", self.manifest)):
            (self.folder / file).write_text(json.dumps(document), encoding="utf-8")
        return self.adapter.adapt("V1", self.folder, self.identity)

    def test_pass_through_and_capacity_display_gap(self):
        self.assertEqual(self.review(), [])
        result = self.adapt()
        self.assertEqual(result["status"], "AVAILABLE")
        self.assertTrue(result["fixture"])
        self.assertEqual(result["summary"]["pending_approvals"], 88)
        cost = self.schedule["cost"]["total_direct_reference_eur"]
        self.assertEqual(result["summary"]["cost_total_direct_reference"], cost)
        self.assertEqual(result["summary"]["timezone"], self.manifest["scheduling"]["calendar"]["timezone"])
        self.assertNotIn("capacity_checks", result["summary"])
        del self.schedule["capacity_checks"]
        self.assertIn("CAPACITY_CHECKS_MISSING", self.review())

    def test_capacity_evidence_is_projected_into_a_matching_s4_summary(self):
        self.schedule["capacity_checks"] = [{"resource_id": "synthetic-forms", "peak": 1, "status": "PASS"}]
        self.assertEqual(self.review(), [])
        original = self.adapt()
        display = with_capacity_display(original, self.schedule)
        self.assertEqual(display["summary"]["capacity_checks"], self.schedule["capacity_checks"])
        self.assertNotIn("capacity_checks", original["summary"])
        self.schedule["source_ifc_sha256"] = R0
        self.assertIs(with_capacity_display(original, self.schedule), original)

    def test_constant_verified_capacity_fills_ahmeds_existing_display_field(self):
        self.schedule["capacity_checks"] = [
            {"resource_id": "forms", "status": "PASS", "capacity_periods": [{"capacity": 2}, {"capacity": 2}]},
            {"resource_id": "varying", "status": "PASS", "capacity_periods": [{"capacity": 1}, {"capacity": 2}]},
        ]
        display = with_capacity_display(self.adapt(), self.schedule)
        self.assertEqual(display["summary"]["resource_input"]["forms"]["capacity"], 2)
        self.assertNotIn("varying", display["summary"]["resource_input"])
        self.assertEqual(len(display["summary"]["capacity_checks"]), 2)

    def test_ahmed_renderer_displays_projected_capacity_for_synthetic_fixture(self):
        import mimetypes
        from urllib.parse import parse_qs, urlsplit

        from playwright.sync_api import expect, sync_playwright

        # Remove the fixture's original scalar so the displayed value can only come from the projection.
        self.schedule["resource_input"] = {}
        self.schedule["capacity_checks"] = [
            {"resource_id": "SYNTHETIC-CREW", "status": "PASS", "capacity_periods": [{"capacity": 4}]},
        ]
        self.assertEqual(self.review(), [])
        rendered = with_capacity_display(self.adapt(), self.schedule)
        self.assertTrue(rendered["fixture"])
        app = S4 / "app"
        with (S4 / "reports/S4_Identity_Crosswalk.csv").open(encoding="utf-8-sig") as source:
            identities = list(csv.DictReader(source))
        dataset = (app / "data/cache/demo_dataset.json").read_bytes()
        web = (app / "web").resolve()

        def route_fixture(route):
            target = urlsplit(route.request.url)
            if target.hostname != "pmi-s4-fixture.test" or route.request.method != "GET":
                return route.abort()
            if target.path == "/api/schedule":
                version = parse_qs(target.query).get("version", ["V1"])[0]
                return route.fulfill(json=rendered if version == "V1" else self.adapter.empty("V2"))
            if target.path == "/api/identity":
                return route.fulfill(json=identities)
            if target.path == "/api/dataset" and target.query == "source=cache":
                return route.fulfill(body=dataset, content_type="application/json")
            if target.path == "/api/engineering":
                return route.fulfill(json={"status": "NOT_AVAILABLE", "message": "Synthetic fixture"})
            if target.path == "/api/schedule/compare":
                return route.fulfill(json={"rows": []})
            file = (web / (target.path.lstrip("/") or "index.html")).resolve()
            if file.is_relative_to(web) and file.is_file():
                mime = "text/javascript" if file.suffix == ".js" else mimetypes.guess_type(file)[0]
                return route.fulfill(body=file.read_bytes(), content_type=mime)
            return route.fulfill(status=404, body="Fixture path unavailable")

        with sync_playwright() as tools:
            browser = tools.chromium.launch(channel="msedge", args=[
                "--disable-background-networking", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
            ])
            try:
                page = browser.new_page()
                page.route("**/*", route_fixture)
                page.goto("http://pmi-s4-fixture.test/?v=V1")
                row = page.locator('#resources tr[data-rid="SYNTHETIC-CREW"]')
                expect(row.locator("td").nth(1)).to_have_text("4", timeout=15000)
                expect(page.get_by_text("SYNTHETIC TEST FIXTURE", exact=False).first).to_be_visible()
            finally:
                browser.close()

    def test_local_producer_bundle_passes_through_existing_ahmed_adapter(self):
        from pmi_core.adapters.s4_handoff import load_renderer_bundle, offline_identity

        crosswalk = S4 / "reports/S4_Identity_Crosswalk.csv"
        identity = offline_identity(crosswalk.read_bytes(), {
            version: {"source_sha256": next(iter(row["expected_sha256"])),
                      "element_global_ids": row["by_gid"]}
            for version, row in self.identity.items()})
        fixture = S4 / "app/tests/fixtures/synthetic_schedules/V1/viewer.json"
        (self.folder / "viewer.json").write_bytes(fixture.read_bytes())
        self.adapt()
        result = load_renderer_bundle("V1", self.folder, crosswalk, identity,
                                      {approval["approval_id"] for approval in self.approvals}, self.adapter)
        self.assertEqual(result["status"], "CONFORMANT")
        self.assertEqual(result["viewer_payload"]["summary"]["capacity_checks"], [])
        self.assertEqual(result["official_speckle_viewer"], "not_run")

    def test_legacy_fixture_source_is_rejected_by_both_boundaries(self):
        self.schedule["source_ifc_sha256"] = R0
        self.assertIn("SOURCE_HASH_MISMATCH", self.review())
        self.assertEqual(self.adapt()["status"], "REJECTED")

    def test_empty_approval_list_is_rejected_by_pmi(self):
        self.schedule["pending_approvals"] = []
        self.assertIn("PENDING_APPROVAL_REGISTER_MISMATCH", self.review())
        self.assertEqual(self.adapt()["status"], "AVAILABLE")

    def test_naive_timestamp_is_rejected_by_both_boundaries(self):
        self.schedule["activities"][0]["optimized"]["start"] = "2027-01-04T08:00:00"
        self.assertTrue(any(issue.startswith("TIMESTAMP_WITHOUT_VALID_OFFSET") for issue in self.review()))
        self.assertEqual(self.adapt()["status"], "REJECTED")
