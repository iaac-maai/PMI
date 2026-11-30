"""Exercise the unmodified S4 adapter using untethered synthetic output payloads."""

import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from pmi_core.adapters.s4_conformance import schedule_issues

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
