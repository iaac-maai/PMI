"""S2 automated tests.   <venv>/python -I -B -m unittest discover -s tests -v   (from 13_S2_Interactive_Demo/)

Offline: uses the cached snapshot and an in-process server on an ephemeral localhost port.
"""
import hashlib
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

S2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S2 / "src"))
import s2_data          # noqa: E402
import s2_engineering   # noqa: E402
import s2_server        # noqa: E402

# S4: S1 evidence is read from the original PMI_Architectural_Validation tree when present (skipped otherwise).
S1_ORIG = S2.parent.parent / "12_S1_Speckle_Interoperability"

DATA = json.loads((s2_data.CACHE / "demo_dataset.json").read_text(encoding="utf-8"))
IDS = ["B01", "B02", "B03", "B04", "C01", "C02", "C03", "C04", "S01"]


class Dataset(unittest.TestCase):
    def test_explicit_versions_and_nine_elements(self):
        self.assertEqual(DATA["source"]["versions"], {"V1": "dc8f18a010", "V2": "42e005c4d4"})
        for label, vid in s2_data.VERSIONS.items():
            v = DATA["versions"][label]
            self.assertEqual(v["version_id"], vid)
            self.assertEqual(v["referenced_object"], f"bundle.ee5d87be2f.a23d927f70.{vid}")
            self.assertEqual(sorted(e["pmi_element_id"] for e in v["elements"]), IDS)

    def test_revision_classes(self):
        st = {e["pmi_element_id"]: e["revision_status"] for e in DATA["versions"]["V2"]["elements"]}
        self.assertEqual({k for k, s in st.items() if s == "DIRECT"}, {"C01", "C02", "C03", "C04"})
        self.assertEqual({k for k, s in st.items() if s == "INDIRECT"}, {"B01", "B02", "B03", "B04"})
        self.assertEqual(st["S01"], "UNCHANGED")
        self.assertTrue(all(e["revision_status"] == "REFERENCE" for e in DATA["versions"]["V1"]["elements"]))

    def test_quantities_and_differences(self):
        v1, v2 = DATA["versions"]["V1"], DATA["versions"]["V2"]
        self.assertAlmostEqual(v1["gross_total_m3"], 14.032, places=6); self.assertAlmostEqual(v1["net_total_m3"], 12.320, places=6)
        self.assertAlmostEqual(v2["gross_total_m3"], 15.292, places=6); self.assertAlmostEqual(v2["net_total_m3"], 13.510, places=6)
        by = {e["pmi_element_id"]: e for e in v2["elements"]}
        self.assertAlmostEqual(by["C01"]["delta_gross_vs_v1_m3"], 0.315, places=6)
        self.assertAlmostEqual(by["C01"]["delta_net_vs_v1_m3"], 0.3065, places=6)
        self.assertAlmostEqual(by["B01"]["delta_gross_vs_v1_m3"], 0.0, places=6)
        self.assertAlmostEqual(by["B01"]["delta_net_vs_v1_m3"], -0.009, places=6)
        self.assertAlmostEqual(by["S01"]["delta_net_vs_v1_m3"], 0.0, places=6)

    def test_identity_and_provenance_visible(self):
        for v in DATA["versions"].values():
            for e in v["elements"]:
                self.assertEqual(e["application_id"], e["rhino_guid"])
                self.assertTrue(e["speckle_reference"].startswith(v["version_id"] + ":"))
                self.assertTrue(set(e["provenance"]) >= {"pmi_element_id", "application_id", "gross_m3", "net_m3", "revision_status", "ifc_global_id"})
                self.assertIn("HYPOTHETICAL", e["provenance"]["net_m3"])
                self.assertNotIn("ifc_global_id", e)
                self.assertEqual(len(e["geometry"]["triangles"]), 36)        # 12 triangles per box display mesh

    def test_cache_matches_s1_evidence(self):
        if not S1_ORIG.exists():
            self.skipTest("original S1 folder not next to this package")
        s1 = S1_ORIG / "retrieved"
        for vid in s2_data.VERSIONS.values():
            a = json.loads((s1 / vid / "inventory.json").read_text(encoding="utf-8"))
            b = json.loads((s2_data.CACHE / "retrieved" / vid / "inventory.json").read_text(encoding="utf-8"))
            fp = lambda inv: {e["application_id"]: s2_data.norm.geometry_fingerprint(e) for e in inv["elements"]}
            self.assertEqual(fp(a), fp(b))
            self.assertEqual({e["application_id"]: e["custom_properties"] for e in a["elements"]},
                             {e["application_id"]: e["custom_properties"] for e in b["elements"]})


class Engineering(unittest.TestCase):
    def test_not_received(self):
        r = s2_engineering.report(DATA, path=Path(tempfile.gettempdir()) / "does_not_exist_s2.json")
        self.assertEqual(r["status"], "NOT_RECEIVED")
        self.assertEqual(r["display"], "HYPOTHETICAL_NOT_APPROVED")

    def test_identifier_validation(self):
        good = {"project_id": "ee5d87be2f", "model_id": "a23d927f70", "versions": {"V1": "dc8f18a010", "V2": "42e005c4d4"},
                "elements": [{"pmi_element_id": i} for i in IDS]}
        self.assertTrue(s2_engineering.validate(good, DATA)["identifiers_valid"])
        bad = dict(good, model_id="ffffffffff", elements=[{"pmi_element_id": "C99"}])
        v = s2_engineering.validate(bad, DATA)
        self.assertFalse(v["identifiers_valid"])
        self.assertEqual(v["checks"]["model"]["status"], "MISMATCH")
        self.assertEqual(v["checks"]["element"]["unknown"], ["C99"])


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), s2_server.Handler)
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close()

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read()

    def test_endpoints(self):
        s, b = self.get("/api/dataset?source=cache")
        self.assertEqual(s, 200)
        d = json.loads(b)
        self.assertEqual(d["served_source"], "CACHED_SNAPSHOT")
        s, b = self.get("/")
        self.assertIn(b"importmap", b)
        s, b = self.get("/api/engineering")
        self.assertIn(json.loads(b)["status"], ("NOT_RECEIVED", "RECEIVED"))

    def test_no_path_traversal(self):
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.get("/../src/s2_server.py")
        self.assertEqual(cm.exception.code, 404)

    def test_binds_localhost_only(self):
        self.assertIn('("127.0.0.1", port)', (S2 / "src" / "s2_server.py").read_text(encoding="utf-8"))


class Boundaries(unittest.TestCase):
    def test_vendored_three_hashes(self):
        d = S2 / "web" / "vendor" / "three-0.170.0"
        for line in (d / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            digest, name = line.split(" *")
            self.assertEqual(hashlib.sha256((d / name).read_bytes()).hexdigest(), digest, name)

    def test_no_scheduler_and_not_authorized(self):
        for p in (S2 / "src").glob("*.py"):
            t = p.read_text(encoding="utf-8")
            self.assertNotIn("pmi_core", t); self.assertNotIn("ortools", t)
        self.assertEqual(DATA["scheduling"]["status"], "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION")
        self.assertEqual(DATA["engineering"]["approval_status"], "NOT_APPROVED")

    def test_s1_v1_source_unchanged(self):
        if not S1_ORIG.exists():
            self.skipTest("original S1 folder not next to this package")
        p = S1_ORIG / "model" / "PMI-Speckle-Structural-Test-01_V1.3dm"
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), "3f28fccfd5671359bc0c23abe0121b8be4467e5c5d0dae5db4405688c114d18d")

    def test_no_credential_in_s2_files(self):
        try:
            from specklepy.api.credentials import get_default_account
            token = get_default_account().token
        except Exception:
            self.skipTest("no local Speckle account")
        for p in S2.rglob("*"):
            if p.is_file() and p.suffix in {".json", ".py", ".js", ".html", ".md", ".css", ".csv", ".log", ".txt"}:
                self.assertNotIn(token, p.read_text(encoding="utf-8", errors="ignore"), p.name)


if __name__ == "__main__":
    unittest.main()
