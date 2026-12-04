"""Low-resource startup contracts. No R0 generation or browser launch."""

import json
import unittest
from unittest.mock import patch

from services import R0_URL, SCHEDULE_HASH, matches_r0, planning_status, verify_r0_sources
from start import model_ready


def workspace():
    return {
        "contract_version": "pmi-r0-prototype/1",
        "origin": "Registered R0 replay · 5-minute resolution",
        "viewer": {"status": {"ScheduleSha256": SCHEDULE_HASH, "ApprovalStatus": "PENDING",
                              "PendingApprovalCount": 88, "RealProjectEligible": False},
                   "packages": [1, 2, 3], "activities_by_id": {str(i): i for i in range(21)}},
        "elements": {"a": 1, "b": 2, "c": 3},
        "proof": {"status": "OPTIMAL", "project_makespan_minutes": 14850, "lower_bound_minutes": 14850},
    }


class ServiceTests(unittest.TestCase):
    def test_registered_source_bytes(self):
        verify_r0_sources()

    def test_correct_readiness(self):
        with patch("services.read_local", return_value=json.dumps(workspace()).encode()):
            self.assertEqual(planning_status()["url"], R0_URL)

    def test_fallback_wrong_tick_and_wrong_hash_refused(self):
        for origin, bound in (("Fresh controlled IFC run", 20295), ("Registered R0 replay · 15-minute resolution", 14880)):
            data = workspace()
            data["origin"] = origin
            data["proof"]["lower_bound_minutes"] = bound
            self.assertFalse(matches_r0(data))
        data = workspace()
        data["viewer"]["status"]["ScheduleSha256"] = "0"*64
        self.assertFalse(matches_r0(data))

    def test_unavailable_and_wrong_service(self):
        with patch("services.read_local", side_effect=ConnectionRefusedError):
            self.assertIn("unavailable", planning_status()["message"])
        with patch("services.read_local", return_value=b"{}"):
            self.assertIn("without the expected", planning_status()["message"])

    def test_model_identity(self):
        with patch("start.read_local", return_value=b'{"service":"pmi-model-intelligence-rev3"}'):
            self.assertTrue(model_ready())
        with patch("start.read_local", return_value=b'{}'):
            self.assertFalse(model_ready())
