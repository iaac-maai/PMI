"""A6 validation suite.   python -I -m unittest discover -s tests -v   (run from the A6 folder)

Expected values are re-derived from the raw A3/A4/A5 files wherever possible rather than from adapter
internals. No test imports or executes the scheduler.
"""
import csv
import hashlib
import io
import json
import sys
import unittest
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

A6 = Path(__file__).resolve().parent.parent
ROOT = A6.parent
sys.path.insert(0, str(A6 / "adapter"))

import a6_adapter as ad      # noqa: E402
import a6_build as build     # noqa: E402

A3 = ROOT / "07_A3_Work_Package_Mapping"
RAW = json.loads((A3 / "A3_Scheduling_Handover.json").read_text(encoding="utf-8"))
A5_MATRIX = list(csv.DictReader((ROOT / "09_A5_Scheduler_Contract_Compatibility/A5_Scheduler_Contract_Compatibility.csv").open(encoding="utf-8")))
A5_MISSING = list(csv.DictReader((ROOT / "09_A5_Scheduler_Contract_Compatibility/A5_Missing_Engineering_Inputs.csv").open(encoding="utf-8")))
MANIFEST = json.loads((A6 / "A6_Input_Manifest.json").read_text(encoding="utf-8"))
INPUTS = ad.Inputs(ROOT, build.RUN2)
FILES = build.build_outputs(build.RUN2)


def rows(name):
    return list(csv.DictReader(io.StringIO(FILES[name].decode("utf-8"))))


PAYLOAD = json.loads(FILES["A6_Candidate_Integration_Payload.json"])
SIDECAR = json.loads(FILES["A6_Unsupported_Field_Sidecar.json"])
CROSSWALK = rows("A6_Work_Package_Crosswalk.csv")
REGISTER = rows("A6_Cross_Version_Identity_Register.csv")
TEMPLATE = rows("A6_Engineering_Input_Template.csv")


def walk(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield path, k, v
            yield from walk(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}/{i}")


class T1_Coverage(unittest.TestCase):
    def test_123_elements_per_version_in_crosswalk_and_register(self):
        for v in ad.VERSIONS:
            raw = {g for wp in RAW["versions"][v]["work_packages"] for g in wp["verified_ifc_facts"]["element_global_ids"]}
            self.assertEqual(len(raw), 123)
            self.assertEqual({r["global_id"] for r in CROSSWALK if r["version"] == v}, raw)
            self.assertEqual({r["identity_key"] for r in REGISTER if r["version"] == v}, raw)
        self.assertEqual(len(CROSSWALK), 492)
        self.assertEqual(len(REGISTER), 492)

    def test_every_element_maps_to_exactly_one_scheduler_package_and_its_activities(self):
        for v in ad.VERSIONS:
            sub = [r for r in CROSSWALK if r["version"] == v]
            self.assertEqual(len({r["scheduler_package_id"] for r in sub}), 123)
            self.assertTrue(all(r["scheduler_package_element_count"] == "1" for r in sub))
            total = sum(int(r["scheduler_activity_count"]) for r in sub)
            self.assertEqual(total, len(INPUTS.scheduler[v]["construction"]["activities"]))
            self.assertEqual(sum(int(r["scheduler_activities_schedulable"]) for r in sub), 0)


class T2_PackageIdentity(unittest.TestCase):
    def test_nine_packages_preserved_everywhere(self):
        for v in ad.VERSIONS:
            raw = {wp["work_package_id"]: wp["membership_fingerprint"] for wp in RAW["versions"][v]["work_packages"]}
            self.assertEqual(len(raw), 9)
            pay = {w["a3_work_package_id"]: w["transformed_fields"]["membership_fingerprint"]["value"]
                   for w in PAYLOAD["versions"][v]["work_packages"]}
            self.assertEqual(pay, raw)
            self.assertEqual(set(SIDECAR["versions"][v]), set(raw))
            cw = {(r["a3_work_package_id"], r["a3_membership_fingerprint"]) for r in CROSSWALK if r["version"] == v}
            self.assertEqual(cw, set(raw.items()))

    def test_fingerprints_recompute_from_global_ids(self):
        for v in ad.VERSIONS:
            for wp in RAW["versions"][v]["work_packages"]:
                gids = wp["verified_ifc_facts"]["element_global_ids"]
                self.assertEqual(hashlib.sha256("\n".join(sorted(gids)).encode()).hexdigest()[:16], wp["membership_fingerprint"])

    def test_architectural_grouping_kept_distinct_from_scheduler_grouping(self):
        for r in CROSSWALK:
            self.assertTrue(r["a3_grouping"].startswith("ARCHITECTURAL_MANY_TO_ONE"))
            self.assertTrue(r["scheduler_grouping"].startswith("SCHEDULER_ONE_TO_ONE"))
            self.assertNotEqual(r["a3_work_package_id"], r["scheduler_package_id"])

    def test_transformer_set_equals_a5_transformable_fields(self):
        expected = {r["a3_field"] for r in A5_MATRIX if r["compatibility_class"] in ad.TRANSFORMABLE}
        self.assertEqual(len(expected), 8)
        self.assertEqual(set(PAYLOAD["a5_matrix_fields_transformed"]), expected)
        for v in ad.VERSIONS:
            for w in PAYLOAD["versions"][v]["work_packages"]:
                self.assertEqual(set(w["transformed_fields"]), expected)
                for field, t in w["transformed_fields"].items():
                    for key, value in t.items():
                        if key.startswith("verified"):
                            self.assertIs(value, True, f"{v} {w['a3_work_package_id']} {field}.{key}")

    def test_source_hash_is_direct_and_matches_frozen_ifc(self):
        for v in ad.VERSIONS:
            ifc = Path(MANIFEST["inputs"]["ifc"][v]["path"])
            actual = hashlib.sha256(ifc.read_bytes()).hexdigest()
            self.assertEqual(PAYLOAD["versions"][v]["source_ifc_sha256"], actual)
            self.assertEqual(RAW["inputs"][v], actual)


class T3_Quantities(unittest.TestCase):
    def test_element_volumes_reconcile_with_scheduler_import(self):
        self.assertTrue(all(r["volume_reconciled_with_scheduler_import"] == "true" for r in REGISTER))

    def test_package_totals_equal_sum_of_elements(self):
        for v in ad.VERSIONS:
            sums = defaultdict(Decimal)
            for r in REGISTER:
                if r["version"] == v:
                    sums[r["a3_work_package_id"]] += Decimal(r["verified_net_volume_m3"])
            for wp in RAW["versions"][v]["work_packages"]:
                self.assertEqual(ad.q3(sums[wp["work_package_id"]]), ad.q3(wp["verified_ifc_facts"]["net_volume_m3"]))

    def test_deltas_match_a3_revision_register(self):
        for imp in RAW["revision_impacts"]:
            v = imp["comparison"].split("->")[1]
            sub = [r for r in REGISTER if r["version"] == v]
            if imp["level"] == "package":
                sub = [r for r in sub if r["a3_work_package_id"] == imp["id"]]
            elif imp["level"] == "class":
                cls = {r["global_id"]: r["ifc_class"] for r in CROSSWALK if r["version"] == v}
                sub = [r for r in sub if cls[r["identity_key"]] == imp["ifc_class"]]
            delta = sum((Decimal(r["quantity_delta_vs_v1_m3"]) for r in sub), Decimal(0))
            self.assertEqual(ad.q3(delta), ad.q3(imp["delta_m3"]), imp)

    def test_no_quantity_is_invented(self):
        for r in TEMPLATE:
            self.assertEqual(r["value"], "", r["row_id"])


class T4_CrossVersion(unittest.TestCase):
    def test_same_global_ids_and_stable_a3_package_in_all_versions(self):
        by_version = {v: {r["identity_key"]: r for r in REGISTER if r["version"] == v} for v in ad.VERSIONS}
        base = by_version["V1"]
        for v in ad.VERSIONS:
            self.assertEqual(set(by_version[v]), set(base))
            for g, r in by_version[v].items():
                self.assertEqual(r["a3_work_package_id"], base[g]["a3_work_package_id"])
                self.assertEqual(r["a3_work_package_id_stable_vs_v1"], "true")

    def test_scheduler_ids_are_marked_and_are_not_permanent(self):
        base = {r["identity_key"]: r for r in REGISTER if r["version"] == "V1"}
        for r in REGISTER:
            self.assertEqual(r["scheduler_id_permanence"], "VERSION_SPECIFIC_NOT_PERMANENT")
            if r["version"] != "V1":
                self.assertNotEqual(r["scheduler_element_id"], base[r["identity_key"]]["scheduler_element_id"])
                self.assertNotEqual(r["scheduler_package_id"], base[r["identity_key"]]["scheduler_package_id"])

    def test_revision_classes_match_a3_element_map(self):
        counts = Counter((r["version"], r["revision_class"]) for r in REGISTER)
        raw = Counter((r["version"], ad.revision_class(r["a2_revision_status"])) for r in INPUTS.element_map)
        self.assertEqual(counts, raw)
        self.assertEqual(counts[("V2_Columns", "DIRECT")], 48)
        self.assertEqual(counts[("V4_Beams", "DIRECT")], 72)

    def test_unchanged_elements_have_zero_delta(self):
        for r in REGISTER:
            if r["revision_class"] in ("UNCHANGED", "REFERENCE"):
                self.assertEqual(Decimal(r["quantity_delta_vs_v1_m3"]), 0)


class T5_MissingInputs(unittest.TestCase):
    NOT_TEMPLATED = {"SC-01": "scheduler code change (owner)", "SC-02": "scheduler code change (owner)",
                     "SC-10": "covered by A_APPROVAL rows"}

    def test_every_a5_missing_input_is_templated_or_explicitly_excluded(self):
        ids = {part for r in TEMPLATE for part in r["input_id"].split("/")}
        for m in A5_MISSING:
            self.assertTrue(m["input_id"] in ids or m["input_id"] in self.NOT_TEMPLATED, m["input_id"])

    def test_quantity_rows_equal_scheduler_unavailable_requirements(self):
        for v in ad.VERSIONS:
            req = {(r["element_id"], r["basis"]) for r in INPUTS.scheduler[v]["construction"]["quantity_requirements"]
                   if r["status"] not in ("available", "not_required")}
            got = [r for r in TEMPLATE if r["section"] == "Q_ELEMENT_QUANTITY" and r["version"] == v]
            self.assertEqual(len(got), len(req))
            self.assertEqual(len(req), 368)

    def test_template_leaves_states_evidence_and_approvals_unset(self):
        for r in TEMPLATE:
            for col in ("value", "input_state", "evidence_ref", "quantity_provenance", "provided_by"):
                self.assertEqual(r[col], "", (r["row_id"], col))
            self.assertIn(r["approval_status"], {"NOT_GRANTED", "PROPOSED_NOT_APPROVED", "PENDING"})


class T6_UnsupportedPreservation(unittest.TestCase):
    def test_all_26_fields_accounted_for(self):
        non = {r["a3_field"] for r in A5_MATRIX if r["compatibility_class"] in ad.NON_TRANSFORMABLE}
        self.assertEqual(len(non), 18)
        self.assertEqual(set(SIDECAR["fields"]), non)
        self.assertEqual(non | set(PAYLOAD["a5_matrix_fields_transformed"]), {r["a3_field"] for r in A5_MATRIX})
        for f, cls in SIDECAR["fields"].items():
            self.assertEqual(cls, next(r["compatibility_class"] for r in A5_MATRIX if r["a3_field"] == f))

    def test_sidecar_values_equal_raw_a3(self):
        loc = {"id_status": lambda w: w["id_status"], "storey_name": lambda w: w["verified_ifc_facts"]["storey_name"],
               "element_tags": lambda w: w["verified_ifc_facts"]["element_tags"],
               "element_type_names": lambda w: w["verified_ifc_facts"]["element_type_names"],
               "material_names": lambda w: w["verified_ifc_facts"]["material_names"],
               "net_volume_m3": lambda w: w["verified_ifc_facts"]["net_volume_m3"],
               "grid_refs": lambda w: w["derived_geometry"]["grid_refs"],
               "trade": lambda w: w["proposed_grouping"]["trade"], "storey_code": lambda w: w["proposed_grouping"]["storey_code"],
               "zone_id": lambda w: w["proposed_grouping"]["zone_id"],
               "candidate_activity_categories": lambda w: w["proposed_grouping"]["candidate_activity_categories"],
               "engineering_assumptions": lambda w: w["engineering_assumptions"],
               "engineering_approval_status": lambda w: w["engineering_approval_status"],
               "validation_warnings": lambda w: w["validation_warnings"],
               "unsupported_or_missing": lambda w: w["unsupported_or_missing"]}
        for v in ad.VERSIONS:
            for wp in RAW["versions"][v]["work_packages"]:
                entry = SIDECAR["versions"][v][wp["work_package_id"]]
                self.assertEqual(len(entry), 18)
                for f, get in loc.items():
                    self.assertEqual(entry[f]["a3_value"], get(wp), (v, wp["work_package_id"], f))
                self.assertEqual(entry["bbox_min_m / bbox_max_m"]["a3_value"]["bbox_min_m"], wp["derived_geometry"]["bbox_min_m"])
                self.assertEqual(entry["phase"]["a3_value"]["phase"], wp["proposed_grouping"]["phase"])
                impacts = [r for r in RAW["revision_impacts"] if r["level"] == "package" and r["id"] == wp["work_package_id"]
                           and r["comparison"] == f"V1->{v}"]
                self.assertEqual(entry["revision_impact_type"]["a3_value"], impacts)

    def test_payload_references_sidecar_by_hash(self):
        self.assertEqual(PAYLOAD["sidecar"]["sha256"], hashlib.sha256(FILES["A6_Unsupported_Field_Sidecar.json"]).hexdigest())


class T7_Determinism(unittest.TestCase):
    def test_rebuild_is_byte_identical_and_matches_published_outputs(self):
        again = build.build_outputs(build.RUN2)
        self.assertEqual(again, FILES)
        for name, data in FILES.items():
            self.assertEqual(hashlib.sha256(data).hexdigest(), MANIFEST["outputs"][name], name)
            self.assertEqual((A6 / name).read_bytes(), data, name)

    def test_independent_scheduler_run_gives_identical_outputs(self):
        self.assertEqual(build.build_outputs(build.RUN1), FILES)


class T8_ExecutionRejected(unittest.TestCase):
    def test_export_for_scheduler_always_raises(self):
        with self.assertRaises(ad.SchedulingNotAuthorized):
            ad.export_for_scheduler(PAYLOAD)
        forged = json.loads(json.dumps(PAYLOAD))
        forged["authorization"]["scheduling_execution_authorized"] = True
        with self.assertRaises(ad.SchedulingNotAuthorized):
            ad.export_for_scheduler(forged)

    def test_payload_declares_not_authorized(self):
        auth = PAYLOAD["authorization"]
        self.assertEqual(auth["status"], "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION")
        self.assertIs(auth["scheduling_execution_authorized"], False)
        self.assertIs(auth["real_project_eligible"], False)
        self.assertIs(auth["fixture_scope_requested"], False)
        self.assertEqual(auth["scheduler_reference"]["commit_status"], "PENDING_OWNER_CONFIRMATION")

    def test_no_scheduler_execution_fields_or_fixture_flags(self):
        forbidden = {"scope", "fixture_exceptions", "duration_minutes", "reference_cost_eur", "capacity", "project_calendar",
                     "resources", "dependencies", "deadlines", "project_start", "horizon_end", "crew_mode", "input_state"}
        for path, key, value in walk(PAYLOAD):
            self.assertNotIn(key, forbidden, path)
            if isinstance(value, str) and path.find("blockers") < 0:
                self.assertNotEqual(value, "hypothetical_fixture_only", path)

    def test_no_pending_approval_converted(self):
        statuses = {v for _, k, v in walk(PAYLOAD) if k in ("status", "engineering_approval_status") and isinstance(v, str)}
        self.assertLessEqual(statuses, {"PROPOSED_NOT_APPROVED", "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION"})
        self.assertEqual(len(PAYLOAD["pending_approvals"]), 11)
        self.assertTrue(all(p["status"] == "PROPOSED_NOT_APPROVED" for p in PAYLOAD["pending_approvals"]))

    def test_adapter_does_not_import_scheduler(self):
        for name in ("a6_adapter.py", "a6_build.py", "a6_repo_eol_audit.py", "a6_revit_provenance.py"):
            text = (A6 / "adapter" / name).read_text(encoding="utf-8")
            self.assertNotIn("import pmi_core", text)
            self.assertNotIn("from pmi_core", text)
            self.assertNotIn("ortools", text)
        self.assertFalse(any(m == "pmi_core" or m.startswith(("pmi_core.", "ortools")) for m in sys.modules))


class T9_FrozenSources(unittest.TestCase):
    def test_ifc_and_rvt_match_a3_manifest_except_documented_v4_rvt(self):
        for v, rec in MANIFEST["inputs"]["ifc"].items():
            self.assertEqual(ad.sha256_file(rec["path"]), rec["sha256_a3"], v)
        for v, rec in MANIFEST["inputs"]["rvt"].items():
            current = ad.sha256_file(rec["path"])
            if v == "V4_Beams":
                self.assertEqual(current, "84aee23e22602cdafc150473dcadb4600bfbbf68922b1c126fb46291d49266a3")
                backup = Path(rec["path"]).with_name("PMI_Frame_V4_Beams.0003.rvt")
                self.assertEqual(ad.sha256_file(backup), rec["sha256_a3"])
            else:
                self.assertEqual(current, rec["sha256_a3"], v)

    def test_preserved_v4_backup_copy_equals_frozen_hash(self):
        frozen = MANIFEST["inputs"]["rvt"]["V4_Beams"]["sha256_a3"]
        self.assertEqual(ad.sha256_file(A6 / "evidence/rvt_preserved/PMI_Frame_V4_Beams.0003.rvt"), frozen)

    def test_a3_a4_a5_outputs_match_their_own_manifests(self):
        refs = MANIFEST["frozen_references"]
        for folder, key in (("07_A3_Work_Package_Mapping", "a3_manifest_outputs"),
                            ("08_A4_Engineering_Handover", "a4_manifest_outputs"),
                            ("09_A5_Scheduler_Contract_Compatibility", "a5_provenance_deliverables")):
            self.assertTrue(refs[key], key)
            for name, digest in refs[key].items():
                self.assertEqual(ad.sha256_file(ROOT / folder / name), digest, f"{folder}/{name}")

    def test_frozen_snapshot_unchanged_since_build(self):
        self.assertTrue(MANIFEST["frozen_snapshot_unchanged_during_build"])
        self.assertEqual(build.frozen_snapshot(), MANIFEST["frozen_snapshot_sha256"])


if __name__ == "__main__":
    unittest.main()
