"""Frozen reference test for the Speckle-milestone 3-element synthetic frame (task P0.2).

One fresh pipeline run is made into a temporary directory and compared with
``tests/reference_outputs/three_element_frame/reference_hashes.json``. Negative controls mutate
in-memory copies (and one on-disk copy) of that fresh run, one property at a time, and assert that the
comparison fails with a specific message. Nothing is written inside the repository.

Run from the repository root:
    .venv/Scripts/python.exe -B -m unittest tests.test_reference_three_element_frame -v
"""
from datetime import datetime, timedelta
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "tests" / "reference_outputs" / "three_element_frame"
PLANNING_PYTHON = ROOT / ".venv-planning" / "Scripts" / "python.exe"
MODULE = "research.implementation.speckle_milestone.application"

_spec = importlib.util.spec_from_file_location("reference_normalization", FOLDER / "reference_normalization.py")
rn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rn)

# Order matters: each referent may contain the digests of the ones before it.
RESEAL_CHAIN = (("canonical_bim_sha256", "construction/import.json"),
                ("construction_sha256", "construction/construction.json"),
                ("handover_sha256", "engineering_handover.json"),
                ("schedule_sha256", "schedule.json"), ("ifc4d_sha256", "scheduled.ifc"),
                ("round_trip_sha256", "round_trip.json"), ("viewer_sha256", "viewer.json"))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git_status():
    return subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout


def dump_like(original: bytes, document) -> bytes:
    """Serialize ``document`` exactly like ``original`` was serialized (indent 2, CRLF, ascii choice)."""
    source = json.loads(original)
    for ascii_only in (True, False):
        for newline in ("\r\n", "\n"):
            render = lambda value: json.dumps(value, ensure_ascii=ascii_only, indent=2).replace("\n", newline)
            if render(source).encode("utf-8") == original:
                return render(document).encode("utf-8")
    raise AssertionError("could not reproduce the original JSON serialization")


def edit_json(files, rel, change):
    document = json.loads(files[rel])
    change(document)
    files[rel] = dump_like(files[rel], document)


def reseal(files):
    """Recompute derived digests after a content mutation, as a consistent (but wrong) pipeline would."""
    for key, rel in RESEAL_CHAIN:
        old = json.loads(files["provenance.json"])[key]
        new = sha256(files[rel])
        if old != new:
            for name in files:
                if name != rel:
                    files[name] = files[name].replace(old.encode(), new.encode())
    return files


def shift_cpsat(files, activity_id, minutes):
    """Move one activity's CP-SAT dates consistently in schedule.json, viewer.json and scheduled.ifc."""
    delta = timedelta(minutes=minutes)
    moved = lambda text: (datetime.fromisoformat(text) + delta).isoformat(timespec="minutes")
    schedule = json.loads(files["schedule.json"])
    row = next(item for item in schedule["activities"] if item["activity_id"] == activity_id)
    block = row["optimized"]
    block.update(start=moved(block["start"]), finish=moved(block["finish"]),
                 segments=[[moved(a), moved(b)] for a, b in block["segments"]])
    for item in schedule["resource_occupancy"]:
        if item["holder_id"] == activity_id:
            item.update(start=block["start"], finish=block["finish"])
    files["schedule.json"] = dump_like(files["schedule.json"], schedule)
    edit_json(files, "viewer.json",
              lambda viewer: viewer["activities_by_id"][activity_id]["cp_sat"].update(block))
    ifc = files["scheduled.ifc"]
    number = dict((key.decode(), value) for key, value in rn.IFC_TASK.findall(ifc))[activity_id]
    pattern = re.compile(rb"^(#" + number + rb"=IFCTASKTIME\(\$,\.PREDICTED\.,\$,\$,\$,)'[^']*','[^']*'", re.M)
    start, finish = (datetime.fromisoformat(block[key]).isoformat().encode() for key in ("start", "finish"))
    files["scheduled.ifc"], count = pattern.subn(rb"\1'" + start + rb"','" + finish + rb"'", ifc)
    assert count == 1
    return reseal(files)


class ThreeElementReferenceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.status_before = git_status()
        cls.temporary = TemporaryDirectory(prefix="pmi_p02_")
        cls.output = Path(cls.temporary.name) / "fresh"
        run = subprocess.run([str(PLANNING_PYTHON), "-B", "-m", MODULE, "--output", str(cls.output)],
                             cwd=ROOT, capture_output=True, text=True)
        if run.returncode:
            cls.temporary.cleanup()
            raise RuntimeError(f"fresh pipeline run failed: {run.stderr}")
        cls.fresh = rn.read_bundle(cls.output)
        cls.reference = rn.load_reference()

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()
        if git_status() != cls.status_before:
            raise AssertionError("git status changed during the reference test")

    def copy(self):
        return dict(self.fresh)

    def check(self, files, classification, *fragments):
        report = rn.compare(files, self.reference)
        self.assertEqual(report.classification, classification, report.message())
        text = report.message()
        for fragment in fragments:
            self.assertIn(fragment, text)
        return report

    # ----------------------------------------------------------------------------- positive controls
    def test_fresh_run_matches_frozen_reference(self):
        report = rn.compare(self.fresh, self.reference)
        self.assertEqual(report.classification, "MATCH", report.message())

    def test_reference_metadata_and_modes(self):
        files = self.reference["files"]
        self.assertEqual(sorted(entry["path"] for entry in files), sorted(rn.EXPECTED_FILES))
        self.assertEqual(sum(entry["mode"] == "byte_exact" for entry in files), 13)
        self.assertEqual(sum(entry["mode"] == "normalized" for entry in files), 14)
        frozen = self.reference["frozen_key_values"]
        self.assertEqual((frozen["cpsat_makespan_minutes"], frozen["cpsat_lower_bound_minutes"], frozen["status"]),
                         (20295, 20295, "OPTIMAL"))
        self.assertEqual((frozen["activities"], frozen["dependencies"], frozen["elements"],
                          frozen["cpm_critical_activities"]), (21, 26, 3, 1))
        self.assertEqual(frozen["cost_total_direct_reference_eur"], 1312.32992)
        self.assertEqual(self.reference["source_model"]["sha256"], rn.SOURCE_SHA)
        self.assertFalse(self.reference["real_project_eligible"])
        self.assertIn("distinct from the R0 controlled-frame reference", self.reference["statement"])
        by_path = {entry["path"]: entry for entry in files}
        self.assertEqual(by_path["source.ifc"]["sha256"], rn.SOURCE_SHA)
        for rel in rn.CPSAT_MASKED_FILES:
            self.assertIn("cpsat_dates_masked_sha256", by_path[rel])

    def test_runtime_diagnostics_are_the_only_removed_values(self):
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["proof"].update(
            runtime_seconds=9.5, primary_runtime_seconds=4.0, secondary_runtime_seconds=5.5))
        self.check(reseal(files), "MATCH")
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["proof"].update(runtime_seconds=-1.0))
        self.check(reseal(files), "MISMATCH", "R2_RUNTIME_FIELD_UNEXPECTED")

    def test_disk_copy_with_missing_file_fails(self):
        with TemporaryDirectory(prefix="pmi_p02_copy_") as directory:
            copy = Path(directory) / "copy"
            shutil.copytree(self.output, copy)
            self.check(rn.read_bundle(copy), "MATCH")
            (copy / "viewer.json").unlink()
            self.check(rn.read_bundle(copy), "MISMATCH", "FILE_MISSING", "viewer.json")

    # ----------------------------------------------------------------------------- negative controls
    def test_quantity_value_change_fails(self):
        files = self.copy()
        before = files["construction/quantities.csv"]
        files["construction/quantities.csv"] = before.replace(b",0.544,m3,0.544,", b",0.545,m3,0.545,", 1)
        self.assertNotEqual(before, files["construction/quantities.csv"])
        self.check(files, "MISMATCH", "HASH_MISMATCH: construction/quantities.csv")
        files = self.copy()
        edit_json(files, "construction/import.json",
                  lambda bim: next(q for q in bim["quantities"] if q["value"] == 0.544).update(value=0.545))
        report = self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: construction/import.json")
        self.assertNotIn("R3_DIGEST_MISMATCH", report.message())

    def test_cost_change_fails(self):
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["cost"].update(total_direct_reference_eur=1312.33992))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json",
                   "KEY_VALUE_MISMATCH: cost_total_direct_reference_eur")
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["activities"][0].update(direct_reference_cost_eur=57.0))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json")

    def test_dependency_removal_or_alteration_fails(self):
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["dependencies"].pop(0))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json", "KEY_VALUE_MISMATCH: dependencies")
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["dependencies"][0].update(lag_minutes=5))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json")
        files = self.copy()
        files["construction/dependencies.csv"] = files["construction/dependencies.csv"].replace(b"DR05", b"DR09", 1)
        self.check(files, "MISMATCH", "HASH_MISMATCH: construction/dependencies.csv (byte_exact)")

    def test_resource_capacity_change_fails(self):
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["resource_input"]["VIBRADOR"].update(capacity=2))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json")

    def test_cpm_date_change_fails_as_regression_not_drift(self):
        files = self.copy()
        edit_json(files, "schedule.json",
                  lambda s: s["activities"][0]["baseline"].update(late_start="2027-01-07T11:55+01:00"))
        self.check(reseal(files), "MISMATCH", "HASH_MISMATCH: schedule.json")

    def test_approval_status_change_fails(self):
        files = self.copy()
        edit_json(files, "schedule.json", lambda s: s["pending_approvals"][0].update(status="APPROVED"))
        self.check(reseal(files), "MISMATCH", "KEY_VALUE_MISMATCH: approvals_all_pending",
                   "HASH_MISMATCH: schedule.json")

    def test_makespan_bound_or_status_change_fails(self):
        for key, value, frozen_key in (("project_makespan_minutes", 20300, "cpsat_makespan_minutes"),
                                       ("lower_bound_minutes", 20290, "cpsat_lower_bound_minutes"),
                                       ("status", "FEASIBLE", "status")):
            with self.subTest(key=key):
                files = self.copy()
                edit_json(files, "schedule.json", lambda s: s["proof"].update({key: value}))
                self.check(reseal(files), "MISMATCH", f"KEY_VALUE_MISMATCH: {frozen_key}",
                           "HASH_MISMATCH: schedule.json")

    def test_wrong_derived_digest_fails_verification(self):
        bogus = "0" * 64
        cases = (
            ("provenance.json", lambda f: edit_json(f, "provenance.json", lambda p: p.update(schedule_sha256=bogus)),
             "R3_DIGEST_MISMATCH: provenance.json schedule_sha256"),
            ("viewer.json", lambda f: edit_json(f, "viewer.json", lambda v: v["model"].update(sha256=bogus)),
             "R3_DIGEST_MISMATCH: viewer.json model/sha256"),
            ("scheduled.ifc", lambda f: f.update({"scheduled.ifc": re.sub(
                rb"(ScheduleSha256',\$,IFCTEXT\(')[0-9a-f]{64}", rb"\g<1>" + bogus.encode(), f["scheduled.ifc"])}),
             "R3_DIGEST_MISMATCH: scheduled.ifc ifc:ScheduleSha256"),
            ("schedule.json", lambda f: edit_json(f, "schedule.json",
                                                  lambda s: s["evidence"].update(canonical_bim_sha256=bogus)),
             "R3_DIGEST_MISMATCH: schedule.json evidence/canonical_bim_sha256"),
        )
        for rel, mutate, message in cases:
            with self.subTest(rel=rel):
                files = self.copy()
                mutate(files)
                self.check(files, "MISMATCH", message, f"HASH_MISMATCH: {rel}")
        files = self.copy()  # referent changed, digest left stale
        files["viewer.json"] = files["viewer.json"] + b" "
        self.check(files, "MISMATCH", "R3_DIGEST_MISMATCH: provenance.json viewer_sha256")

    def test_dangling_evidence_reference_fails(self):
        files = self.copy()
        edit_json(files, "construction/import.json", lambda bim: bim["elements"][0]["evidence_ids"].__setitem__(
            0, "00000000-0000-5000-8000-000000000000"))
        self.check(reseal(files), "MISMATCH", "R1_DANGLING_EVIDENCE_REFERENCE: construction/import.json "
                                              "/elements[0]/evidence_ids -> 00000000-0000-5000-8000-000000000000")

    def test_removed_evidence_record_fails(self):
        files = self.copy()
        bim = json.loads(files["construction/import.json"])
        removed = bim["evidence"][2]["id"]
        edit_json(files, "construction/import.json", lambda b: b["evidence"].pop(2))
        lines = files["construction/evidence.csv"].split(b"\n")
        files["construction/evidence.csv"] = b"\n".join(line for line in lines if not line.startswith(removed.encode()))
        self.check(reseal(files), "MISMATCH", "R1_DANGLING_EVIDENCE_REFERENCE", f"-> {removed}")

    def test_orphan_or_rewired_evidence_fails(self):
        files = self.copy()
        edit_json(files, "construction/import.json", lambda bim: bim["model_version"].update(evidence_ids=[]))
        self.check(reseal(files), "MISMATCH", "R1_ORPHAN_EVIDENCE")
        files = self.copy()  # swap the element evidence of two elements consistently in JSON and CSV
        bim = json.loads(files["construction/import.json"])
        first, second = (row["evidence_ids"][0] for row in bim["elements"][:2])
        for rel in ("construction/import.json", "construction/elements.csv"):
            files[rel] = (files[rel].replace(first.encode(), b"@@").replace(second.encode(), first.encode())
                          .replace(b"@@", second.encode()))
        report = self.check(reseal(files), "MISMATCH", "R1_EVIDENCE_CSV_INCONSISTENT")
        self.assertNotIn("R1_DANGLING", report.message())
        files = self.copy()  # an evidence record whose inputs were rewired no longer matches its id
        edit_json(files, "construction/import.json", lambda b: next(
            e for e in b["evidence"] if e["kind"] == "derivation")["input_ids"].reverse())
        self.check(reseal(files), "MISMATCH", "R1_EVIDENCE_ID_UNVERIFIABLE")

    # ----------------------------------------------------------------------------------- CP-SAT drift
    def test_cpsat_date_drift_valid_alternative_is_classified_and_fails(self):
        schedule = json.loads(self.fresh["schedule.json"])
        frozen = self.reference["frozen_key_values"]
        chosen = None
        for row in schedule["activities"]:
            if row["kind"] == "elapsed_hold":
                continue
            files = shift_cpsat(self.copy(), row["activity_id"], 5)
            if not rn.validate_cpsat_alternative(files, frozen):
                chosen = files
                break
        self.assertIsNotNone(chosen, "no activity could be shifted into a valid alternative")
        self.assertNotEqual(chosen["schedule.json"], self.fresh["schedule.json"])
        self.check(chosen, rn.VALID_ALTERNATIVE, "lead review required", "HASH_MISMATCH: schedule.json")

    def test_cpsat_date_drift_regression_is_classified_and_fails(self):
        schedule = json.loads(self.fresh["schedule.json"])
        edge = schedule["dependencies"][0]
        files = shift_cpsat(self.copy(), edge["successor_id"], -5)
        self.check(files, rn.DRIFT_REGRESSION, f"dependency {edge['rule_id']}", "violated")
        last = max(schedule["activities"], key=lambda row: row["optimized"]["finish"])
        files = shift_cpsat(self.copy(), last["activity_id"], 5)
        self.check(files, rn.DRIFT_REGRESSION, "latest CP-SAT finish gives 20300 min")
        night = shift_cpsat(self.copy(), last["activity_id"], -12 * 60)
        self.check(night, rn.DRIFT_REGRESSION, "outside the working calendar")


if __name__ == "__main__":
    unittest.main()
