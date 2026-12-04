import sys
from pathlib import Path
from threading import Event
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fixtures import fixture
from interfaces import Calibration, Context, ProjectJobs, inference_backend, operation_key
from prediction_contract import Feature, Request, Result
from spatial import Box, all_pairs, compare, extract, features, spatial_pairs


KWARGS = {"units": "m", "engine": "test/1", "schema": "test-result/1"}
SOURCE = "1" * 64


class Geometry(unittest.TestCase):
    def test_revision_and_submission_features_on_unseen_fixture(self):
        original = extract(fixture(4))
        revised = extract(fixture(4, revision=True))
        contacts = spatial_pairs(original.boxes)
        change = compare(original, revised, contacts, same_scope=True)
        self.assertEqual(len(change["geometry_changed"]), 1)
        self.assertEqual(len(change["added"]), 1)
        self.assertEqual(len(change["removed"]), 1)
        self.assertEqual(change["contacts"], all_pairs(revised.boxes))
        self.assertEqual(features(revised)["supported_volume_m3"], 8.25)
        self.assertIsNone(features(revised)["prediction"]["value"])
        self.assertNotEqual(original.digest, revised.digest)
        self.assertEqual(original.digest, extract(fixture(4)).digest)

    def test_metadata_only_and_foreign_namespace(self):
        data = fixture(4)
        old = extract(data)
        revised = extract(data.replace(b"Lower 0", b"Label 0"))
        changes = compare(old, revised, all_pairs(old.boxes), same_scope=True)
        self.assertFalse(changes["geometry_changed"])
        self.assertEqual(len(changes["metadata_changed"]), 1)
        self.assertEqual(changes["contacts"], all_pairs(old.boxes))
        with self.assertRaises(ValueError):
            compare(old, extract(fixture(4, family="different-project")), (), same_scope=True)
        with self.assertRaises(ValueError):
            compare(old, revised, (), same_scope=False)

    def test_spatial_index_keeps_tolerance_boundary_and_rejects_corner_only(self):
        a = Box("a", "IfcColumn", "", (0, 0, 0), (1, 1, 1), 1)
        b = Box("b", "IfcColumn", "", (1.0000005, 0, 0), (2, 1, 1), 1)
        c = Box("c", "IfcColumn", "", (1, 1, 1), (2, 2, 2), 1)
        self.assertEqual(spatial_pairs((a, b, c)), all_pairs((a, b, c)))
        self.assertEqual(len(spatial_pairs((a, b, c))), 1)

    def test_partial_geometry_and_unit_change_fail_closed(self):
        baseline = fixture(4)
        converted = baseline.replace(b"IFCCOLUMN(", b"IFCBUILDINGELEMENTPROXY(", 1)
        partial = extract(converted)
        self.assertEqual(features(partial)["coverage"], "partial")
        self.assertEqual(features(partial)["unsupported_elements"], 1)
        self.assertIsNone(features(partial)["prediction"]["value"])
        with self.assertRaises(ValueError):
            compare(extract(baseline), partial, (), same_scope=True)
        with self.assertRaises(ValueError):
            extract(baseline.replace(b".LENGTHUNIT.,$,.METRE.", b".LENGTHUNIT.,.MILLI.,.METRE."))


class Interfaces(unittest.TestCase):
    def test_cache_scoping_order_and_weight_separation(self):
        a = Context("a", "revision", "acl")
        b = Context("b", "revision", "acl")
        config = {"assumptions": "qualified-input-digest"}
        geometry_key = operation_key("quantity", a, [SOURCE, "2" * 64], config, **KWARGS)
        for context, sources in ((b, [SOURCE, "2" * 64]), (a, ["2" * 64, SOURCE])):
            self.assertNotEqual(geometry_key, operation_key("quantity", context, sources, config, **KWARGS))
        other_policy = dict(KWARGS, units="mm")
        self.assertNotEqual(geometry_key, operation_key("quantity", a, [SOURCE, "2" * 64], config, **other_policy))
        for weights in ({"carbon": 1}, {"cost": 1}):
            ranked = operation_key("rank", a, [SOURCE, "2" * 64], {"weights": weights}, **KWARGS)
            self.assertNotEqual(ranked, geometry_key)

    def test_revocation_cancellation_and_shared_work(self):
        current = {"epoch": "v1"}
        ctx = Context("p", "v1", "acl")
        service = ProjectJobs(lambda caller, c: caller in ("Ada", "Sam") and c.revision_epoch == current["epoch"])
        ready = Event()
        self.addCleanup(service.close)
        self.addCleanup(ready.set)
        def delayed():
            ready.wait(timeout=2)
            return b"expected"
        a = service.submit("Ada", ctx, "geometry", [SOURCE], {}, delayed, **KWARGS)
        b = service.submit("Sam", ctx, "geometry", [SOURCE], {}, lambda: b"miss", **KWARGS)
        with self.assertRaises(LookupError):
            service.inspect("Sam", a)
        service.cancel("Ada", a)
        self.assertEqual(service.inspect("Ada", a)["state"], "cancelled")
        ready.set()
        for _ in range(100):
            result = service.inspect("Sam", b)
            if result["state"] == "ready":
                break
            time.sleep(.005)
        self.assertEqual(result["result"], b"expected")
        current["epoch"] = "v2"
        with self.assertRaises(PermissionError):
            service.inspect("Sam", b)

    def test_adaptive_dispatch_fails_closed_for_unmeasured_context(self):
        c = Calibration("torch", "synthetic-64-256", .7, .3, True)
        requested = {"runtime": "torch", "workload": "synthetic-64-256", "cuda_ready": True,
                     "gpu_slot": True, "device_resident": True}
        self.assertEqual(inference_backend(c, **requested), "cuda")
        self.assertEqual(inference_backend(c, **(requested | {"device_resident": False})), "cpu")
        self.assertEqual(inference_backend(c, **(requested | {"workload": "registered-mlp"})), "cpu")
        req = Request("duration", SOURCE, SOURCE, "whole_project_duration", "typed/1",
                      (Feature("TowerFlr", None, "missing", None),), "p", SOURCE)
        response = Result(req, "unavailable", None, None, "unsupported IFC mapping", "manual research descriptors")
        self.assertIsNone(response.value)


if __name__ == "__main__":
    unittest.main()
