"""Tests for the M4-A link-table contract and validator (standard library only).

Fixtures here are SYNTHETIC and labelled as such. Evidence records used in the
positive "verified" tests are structural fixtures only: they exercise the
PROPOSED evidence schema and are NOT live Speckle or viewer results.
Every test writes only to temporary directories.
"""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from research.implementation.speckle_milestone import link_table as lt

REPO_ROOT = Path(__file__).resolve().parents[3]
REAL_BUNDLE = REPO_ROOT / "outputs" / "t03-bundle"
FIXTURE_LABEL = "SYNTHETIC_FIXTURE_FOR_LINK_TABLE_TESTS_NOT_MODEL_DATA"
EVIDENCE_LABEL = "FIXTURE_ONLY_evidence_shape_PROPOSED_not_live"
SOURCE_SHA = "a" * 64
G_A = "0SYNTHETICFIXTURE0000A"
G_B = "0SYNTHETICFIXTURE0000B"
G_C = "0SYNTHETICFIXTURE0000C"


def _fixture_viewer():
    mapping = {
        G_A: ["fx-act-a2", "fx-act-a1"],
        G_B: ["fx-act-b1", "fx-act-b3", "fx-act-b2"],
        G_C: ["fx-act-c1"],
    }
    activities = {}
    for guid, ids in mapping.items():
        for activity_id in ids:
            activities[activity_id] = {"label": activity_id.upper(), "element_global_ids": [guid]}
    return {
        "contract_version": "pmi-ifc4d-viewer/1",
        "fixture_label": FIXTURE_LABEL,
        "activities_by_id": activities,
        "activity_ids_by_element_global_id": mapping,
        "status": {"SourceIfcSha256": SOURCE_SHA, "InputState": "hypothetical_fixture",
                   "RealProjectEligible": False},
    }


def _fixture_identities():
    return {"fixture_label": FIXTURE_LABEL, "source_ifc_sha256": SOURCE_SHA,
            "global_ids": [G_C, G_A, G_B]}


def _write_json(path, value):
    path.write_bytes(json.dumps(value, indent=2).encode("utf-8"))


def _write_bundle(directory, viewer=None, identities=None, provenance=True):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    viewer = _fixture_viewer() if viewer is None else viewer
    identities = _fixture_identities() if identities is None else identities
    _write_json(directory / "viewer.json", viewer)
    _write_json(directory / "ifc_identities.json", identities)
    if provenance:
        digest = hashlib.sha256((directory / "viewer.json").read_bytes()).hexdigest()
        _write_json(directory / "provenance.json",
                    {"source_ifc_sha256": identities.get("source_ifc_sha256"), "viewer_sha256": digest})
    return directory


def _identity_record(row, **overrides):
    record = {
        # EVIDENCE_LABEL: structural fixture for the PROPOSED schema, not a live result.
        "kind": "speckle_identity",
        "recorded_at": "2026-12-01T10:00:00+01:00",
        "speckle_project_id": "fxproject01",
        "speckle_model_id": "fxmodel01",
        "speckle_version_id": "fxversion01",
        "source_ifc_sha256": SOURCE_SHA,
        "artifact_sha256": "b" * 64,
        "speckle_application_id": row["speckle_application_id"],
    }
    record.update(overrides)
    return record


def _selection_record(row, **overrides):
    record = {
        "kind": "viewer_selection",
        "recorded_at": "2026-12-01T11:00:00+01:00",
        "speckle_project_id": "fxproject01",
        "speckle_model_id": "fxmodel01",
        "speckle_version_id": "fxversion01",
        "source_ifc_sha256": SOURCE_SHA,
        "artifact_sha256": "c" * 64,
        "viewer_object_id": row["viewer_object_id"],
        "directions": ["activity_to_element", "element_to_activity"],
    }
    record.update(overrides)
    return record


class _BundleCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bundle = _write_bundle(self.tmp / "bundle")
        self.table = lt.build_link_table(self.bundle)

    def tearDown(self):
        self._tmp.cleanup()

    def row(self, table, guid):
        return next(row for row in table["rows"] if row["global_id"] == guid)

    def assertRejected(self, table, fragment, source=None):
        errors = lt.validate_link_table(table, self.bundle if source is None else source)
        self.assertTrue(errors, "expected the table to be rejected")
        self.assertTrue(any(fragment in error for error in errors),
                        f"no error containing {fragment!r}: {errors}")
        return errors

    def promote_identity(self, table, guid, application_id="fx-app-" + "A"):
        row = self.row(table, guid)
        row["speckle_application_id"] = application_id
        row["link_status"] = "speckle_identity_verified"
        row["evidence"] = [_identity_record(row)]
        return row

    def promote_selection(self, table, guid, application_id, viewer_id):
        row = self.promote_identity(table, guid, application_id)
        row["viewer_object_id"] = viewer_id
        row["link_status"] = "viewer_selection_verified"
        row["evidence"].append(_selection_record(row))
        return row


class BuildTests(_BundleCase):
    def test_offline_rows_are_local_only_with_null_ids_and_no_evidence(self):
        self.assertEqual([row["global_id"] for row in self.table["rows"]], [G_A, G_B, G_C])
        for row in self.table["rows"]:
            self.assertEqual(row["link_status"], "local_only")
            self.assertIsNone(row["speckle_application_id"])
            self.assertIsNone(row["viewer_object_id"])
            self.assertEqual(row["evidence"], [])
            self.assertEqual(set(row), set(lt.ROW_FIELDS))

    def test_activity_ids_are_sorted_copies_of_viewer_mapping(self):
        self.assertEqual(self.row(self.table, G_A)["activity_ids"], ["fx-act-a1", "fx-act-a2"])
        self.assertEqual(self.row(self.table, G_B)["activity_ids"], ["fx-act-b1", "fx-act-b2", "fx-act-b3"])
        self.assertEqual(self.row(self.table, G_C)["activity_ids"], ["fx-act-c1"])

    def test_metadata_scope_and_provenance(self):
        self.assertEqual(self.table["contract_version"], lt.CONTRACT_VERSION)
        self.assertEqual(self.table["scope"], "hypothetical_fixture_only")
        self.assertIs(self.table["real_project_eligible"], False)
        self.assertEqual(self.table["evidence_schema_status"], lt.EVIDENCE_SCHEMA_STATUS)
        provenance = self.table["provenance"]
        self.assertEqual(provenance["viewer_json_sha256"],
                         hashlib.sha256((self.bundle / "viewer.json").read_bytes()).hexdigest())
        self.assertEqual(provenance["ifc_identities_json_sha256"],
                         hashlib.sha256((self.bundle / "ifc_identities.json").read_bytes()).hexdigest())
        self.assertEqual(provenance["source_ifc_sha256"], SOURCE_SHA)
        self.assertEqual(provenance["viewer_contract_version"], "pmi-ifc4d-viewer/1")

    def test_built_table_validates(self):
        self.assertEqual(lt.validate_link_table(self.table, self.bundle), [])

    def test_validator_accepts_loaded_bundle(self):
        self.assertEqual(lt.validate_link_table(self.table, lt.load_bundle(self.bundle)), [])

    def test_build_is_deterministic_across_runs_and_directories(self):
        other = _write_bundle(self.tmp / "other")
        first = lt.dumps_link_table(self.table)
        self.assertEqual(first, lt.dumps_link_table(lt.build_link_table(self.bundle)))
        self.assertEqual(first, lt.dumps_link_table(lt.build_link_table(other)))
        self.assertIsInstance(first, bytes)
        self.assertTrue(first.endswith(b"\n"))

    def test_build_does_not_write_into_bundle(self):
        before = {p.name: p.read_bytes() for p in self.bundle.iterdir()}
        lt.build_link_table(self.bundle)
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.bundle.iterdir()})

    def test_provenance_json_is_optional(self):
        bundle = _write_bundle(self.tmp / "noprov", provenance=False)
        table = lt.build_link_table(bundle)
        self.assertEqual(lt.validate_link_table(table, bundle), [])


class BundleRejectionTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def assertBuildRefused(self, fragment, viewer=None, identities=None, **kwargs):
        bundle = _write_bundle(self.tmp / "b", viewer=viewer, identities=identities, **kwargs)
        with self.assertRaises(lt.LinkTableError) as caught:
            lt.build_link_table(bundle)
        self.assertIn(fragment, str(caught.exception))

    def test_missing_bundle_file(self):
        bundle = _write_bundle(self.tmp / "b")
        (bundle / "viewer.json").unlink()
        with self.assertRaises(lt.LinkTableError):
            lt.build_link_table(bundle)

    def test_malformed_identity_guid(self):
        identities = _fixture_identities()
        identities["global_ids"][0] = "not-a-guid"
        self.assertBuildRefused("malformed", identities=identities)

    def test_duplicate_identity_guid(self):
        identities = _fixture_identities()
        identities["global_ids"].append(G_A)
        self.assertBuildRefused("duplicate", identities=identities)

    def test_bad_source_digest(self):
        identities = _fixture_identities()
        identities["source_ifc_sha256"] = "XYZ"
        self.assertBuildRefused("source_ifc_sha256", identities=identities)

    def test_viewer_mapping_guid_not_in_identities(self):
        viewer = _fixture_viewer()
        viewer["activity_ids_by_element_global_id"]["0SYNTHETICFIXTURE0000D"] = ["fx-act-a1"]
        self.assertBuildRefused("not in ifc_identities", viewer=viewer)

    def test_identity_guid_missing_from_viewer_mapping(self):
        viewer = _fixture_viewer()
        del viewer["activity_ids_by_element_global_id"][G_C]
        self.assertBuildRefused("missing from viewer", viewer=viewer)

    def test_mapping_activity_not_in_activities_by_id(self):
        viewer = _fixture_viewer()
        viewer["activity_ids_by_element_global_id"][G_C].append("fx-act-ghost")
        self.assertBuildRefused("activities_by_id", viewer=viewer)

    def test_viewer_real_project_eligible(self):
        viewer = _fixture_viewer()
        viewer["status"]["RealProjectEligible"] = True
        self.assertBuildRefused("RealProjectEligible", viewer=viewer)

    def test_viewer_input_state_not_hypothetical(self):
        viewer = _fixture_viewer()
        viewer["status"]["InputState"] = "project_data"
        self.assertBuildRefused("InputState", viewer=viewer)

    def test_viewer_mapping_value_not_a_list(self):
        # A dict whose keys are valid activity ids, and a number: only the list-type rule rejects them.
        for index, value in enumerate(({"fx-act-c1": True}, 5)):
            with self.subTest(value=value):
                viewer = _fixture_viewer()
                viewer["activity_ids_by_element_global_id"][G_C] = value
                bundle = _write_bundle(self.tmp / f"b{index}", viewer=viewer)
                with self.assertRaises(lt.LinkTableError) as caught:
                    lt.build_link_table(bundle)
                self.assertIn("list of unique activity ids", str(caught.exception))

    def test_viewer_mapping_value_with_duplicates(self):
        viewer = _fixture_viewer()
        viewer["activity_ids_by_element_global_id"][G_C] = ["fx-act-c1", "fx-act-c1"]
        self.assertBuildRefused("list of unique activity ids", viewer=viewer)

    def test_bundle_provenance_source_digest_mismatch(self):
        bundle = _write_bundle(self.tmp / "b")
        digest = hashlib.sha256((bundle / "viewer.json").read_bytes()).hexdigest()
        _write_json(bundle / "provenance.json", {"source_ifc_sha256": "e" * 64, "viewer_sha256": digest})
        with self.assertRaises(lt.LinkTableError) as caught:
            lt.build_link_table(bundle)
        self.assertIn("provenance.json source_ifc_sha256", str(caught.exception))

    def test_viewer_source_digest_mismatch(self):
        viewer = _fixture_viewer()
        viewer["status"]["SourceIfcSha256"] = "d" * 64
        self.assertBuildRefused("SourceIfcSha256", viewer=viewer)

    def test_unsupported_viewer_contract(self):
        viewer = _fixture_viewer()
        viewer["contract_version"] = "pmi-ifc4d-viewer/0"
        self.assertBuildRefused("contract_version", viewer=viewer)

    def test_bundle_provenance_viewer_digest_mismatch(self):
        bundle = _write_bundle(self.tmp / "b")
        _write_json(bundle / "provenance.json", {"source_ifc_sha256": SOURCE_SHA, "viewer_sha256": "e" * 64})
        with self.assertRaises(lt.LinkTableError) as caught:
            lt.build_link_table(bundle)
        self.assertIn("provenance.json", str(caught.exception))


class RowRejectionTests(_BundleCase):
    def test_unknown_guid_row(self):
        table = copy.deepcopy(self.table)
        table["rows"][0]["global_id"] = "0SYNTHETICFIXTURE0000Z"
        self.assertRejected(table, "not in ifc_identities")

    def test_missing_guid_row(self):
        table = copy.deepcopy(self.table)
        del table["rows"][1]
        self.assertRejected(table, "missing")

    def test_duplicate_global_id_rows(self):
        table = copy.deepcopy(self.table)
        table["rows"].insert(1, copy.deepcopy(table["rows"][0]))
        self.assertRejected(table, "duplicate global_id")

    def test_malformed_guid(self):
        table = copy.deepcopy(self.table)
        table["rows"][0]["global_id"] = "9bad"
        self.assertRejected(table, "malformed")

    def test_rows_out_of_order(self):
        table = copy.deepcopy(self.table)
        table["rows"].reverse()
        self.assertRejected(table, "sorted by global_id")

    def test_unknown_row_field(self):
        table = copy.deepcopy(self.table)
        table["rows"][0]["note"] = "extra"
        self.assertRejected(table, "fields")

    def test_missing_row_field(self):
        table = copy.deepcopy(self.table)
        del table["rows"][0]["evidence"]
        self.assertRejected(table, "fields")

    def test_activity_not_in_activities_by_id(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_C)["activity_ids"] = ["fx-act-c1", "fx-act-zz"]
        self.assertRejected(table, "activities_by_id")

    def test_activity_ids_not_matching_mapping(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["activity_ids"] = ["fx-act-a1", "fx-act-b1"]
        self.assertRejected(table, "do not match")

    def test_activity_ids_unsorted(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["activity_ids"] = ["fx-act-a2", "fx-act-a1"]
        self.assertRejected(table, "sorted")

    def test_activity_ids_not_a_list(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["activity_ids"] = "fx-act-a1"
        self.assertRejected(table, "activity_ids")

    def test_unknown_link_status(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["link_status"] = "validated"
        self.assertRejected(table, "unknown link_status")


class StatusLadderTests(_BundleCase):
    def test_local_only_with_application_id(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["speckle_application_id"] = "fx-app-A"
        self.assertRejected(table, "local_only")

    def test_local_only_with_viewer_id(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["viewer_object_id"] = "fx-view-A"
        self.assertRejected(table, "local_only")

    def test_local_only_with_evidence(self):
        table = copy.deepcopy(self.table)
        row = self.row(table, G_A)
        row["evidence"] = [_identity_record({"speckle_application_id": "fx-app-A"})]
        self.assertRejected(table, "local_only")

    def test_valid_identity_verified_fixture_row(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, "fx-app-A")
        self.assertEqual(lt.validate_link_table(table, self.bundle), [])

    def test_valid_selection_verified_fixture_row(self):
        table = copy.deepcopy(self.table)
        self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        self.promote_identity(table, G_B, "fx-app-B")
        self.assertEqual(lt.validate_link_table(table, self.bundle), [])

    def test_identity_verified_without_application_id(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["speckle_application_id"] = None
        self.assertRejected(table, "speckle_application_id")

    def test_identity_verified_without_evidence(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, "fx-app-A")["evidence"] = []
        self.assertRejected(table, "speckle_identity evidence")

    def test_identity_verified_with_viewer_id(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, "fx-app-A")["viewer_object_id"] = "fx-view-A"
        self.assertRejected(table, "viewer_object_id")

    def test_identity_verified_with_selection_record(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"].append(_selection_record({"viewer_object_id": "fx-view-A"}))
        self.assertRejected(table, "not allowed")

    def test_identity_record_application_id_mismatch(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["speckle_application_id"] = "fx-app-OTHER"
        self.assertRejected(table, "does not match")

    def test_identity_record_source_ifc_mismatch(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["source_ifc_sha256"] = "f" * 64
        self.assertRejected(table, "source_ifc_sha256")

    def test_identity_record_missing_field(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        del row["evidence"][0]["artifact_sha256"]
        self.assertRejected(table, "fields")

    def test_identity_record_bad_artifact_digest(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["artifact_sha256"] = "not-hex"
        self.assertRejected(table, "artifact_sha256")

    def test_identity_record_naive_timestamp(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["recorded_at"] = "2026-12-01T10:00:00"
        self.assertRejected(table, "recorded_at")

    def test_identity_record_bad_speckle_identifier(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["speckle_version_id"] = "bad id/with spaces"
        self.assertRejected(table, "speckle_version_id")

    def test_duplicate_evidence_kind(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"].append(copy.deepcopy(row["evidence"][0]))
        self.assertRejected(table, "more than one")

    def test_unknown_evidence_kind(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["kind"] = "screenshot"
        self.assertRejected(table, "unknown evidence kind")

    def test_selection_verified_without_viewer_id(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["viewer_object_id"] = None
        self.assertRejected(table, "viewer_object_id")

    def test_selection_verified_without_selection_evidence(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"] = row["evidence"][:1]
        self.assertRejected(table, "viewer_selection evidence")

    def test_selection_verified_without_identity_evidence(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"] = row["evidence"][1:]
        self.assertRejected(table, "speckle_identity evidence")

    def test_selection_verified_without_application_id(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["speckle_application_id"] = None
        self.assertRejected(table, "speckle_application_id")

    def test_selection_verified_with_null_viewer_id_in_row_and_record(self):
        # Row and record agree (both null), so only the non-empty viewer_object_id rule can reject.
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["viewer_object_id"] = None
        row["evidence"][1]["viewer_object_id"] = None
        errors = self.assertRejected(table, "requires a non-empty viewer_object_id")
        self.assertEqual(len(errors), 1, errors)

    def test_selection_verified_with_blank_viewer_id_in_row_and_record(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["viewer_object_id"] = "   "
        row["evidence"][1]["viewer_object_id"] = "   "
        errors = self.assertRejected(table, "requires a non-empty viewer_object_id")
        self.assertEqual(len(errors), 1, errors)

    def test_selection_record_one_direction_only(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"][1]["directions"] = ["activity_to_element"]
        self.assertRejected(table, "directions")

    def test_selection_record_viewer_id_mismatch(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"][1]["viewer_object_id"] = "fx-view-OTHER"
        self.assertRejected(table, "does not match")

    def test_selection_record_different_speckle_version(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"][1]["speckle_version_id"] = "fxversion02"
        self.assertRejected(table, "same Speckle project/model/version")

    def test_duplicate_application_id_across_rows(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, "fx-app-SAME")
        self.promote_identity(table, G_B, "fx-app-SAME")
        self.assertRejected(table, "duplicate speckle_application_id")

    def test_duplicate_viewer_id_across_rows(self):
        table = copy.deepcopy(self.table)
        self.promote_selection(table, G_A, "fx-app-A", "fx-view-SAME")
        self.promote_selection(table, G_B, "fx-app-B", "fx-view-SAME")
        self.assertRejected(table, "duplicate viewer_object_id")

    def test_blank_application_id(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, "  ")
        self.assertRejected(table, "speckle_application_id")


class NonStringValueTests(_BundleCase):
    """Malformed JSON value types must produce error strings, never exceptions."""

    def test_list_application_id_on_verified_rows(self):
        table = copy.deepcopy(self.table)
        self.promote_identity(table, G_A, ["fx-app-A"])
        self.promote_identity(table, G_B, ["fx-app-A"])
        self.assertRejected(table, "speckle_application_id")

    def test_list_application_id_on_local_only_row(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["speckle_application_id"] = ["fx-app-A"]
        self.assertRejected(table, "local_only")

    def test_dict_viewer_object_id(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", {"id": "fx-view-A"})
        self.assertEqual(row["viewer_object_id"], {"id": "fx-view-A"})
        self.assertRejected(table, "viewer_object_id")

    def test_list_evidence_kind(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["kind"] = ["speckle_identity"]
        self.assertRejected(table, "unknown evidence kind")

    def test_dict_evidence_kind(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"][0]["kind"] = {"k": 1}
        self.assertRejected(table, "unknown evidence kind")

    def test_list_pin_identifier_with_both_records(self):
        table = copy.deepcopy(self.table)
        row = self.promote_selection(table, G_A, "fx-app-A", "fx-view-A")
        row["evidence"][1]["speckle_version_id"] = ["fxversion01"]
        self.assertRejected(table, "speckle_version_id")

    def test_non_list_evidence_record(self):
        table = copy.deepcopy(self.table)
        row = self.promote_identity(table, G_A, "fx-app-A")
        row["evidence"] = [["speckle_identity"]]
        self.assertRejected(table, "unknown evidence kind")

    def test_every_field_with_list_or_dict_returns_errors(self):
        base = copy.deepcopy(self.table)
        self.promote_selection(base, G_A, "fx-app-A", "fx-view-A")
        targets = [("table", None, name) for name in lt.TABLE_FIELDS]
        targets += [("provenance", None, name) for name in lt.PROVENANCE_FIELDS]
        targets += [("row", None, name) for name in lt.ROW_FIELDS]
        targets += [("record", 0, name) for name in lt.EVIDENCE_FIELDS[lt.IDENTITY_KIND]]
        targets += [("record", 1, name) for name in lt.EVIDENCE_FIELDS[lt.SELECTION_KIND]]
        for where, index, name in targets:
            for bad in ([name], {name: 1}):
                with self.subTest(where=where, index=index, field=name, value=bad):
                    table = copy.deepcopy(base)
                    row = self.row(table, G_A)
                    holder = {"table": table, "provenance": table["provenance"], "row": row,
                              "record": row["evidence"][index] if index is not None else None}[where]
                    holder[name] = bad
                    errors = lt.validate_link_table(table, self.bundle)
                    self.assertIsInstance(errors, list)
                    self.assertTrue(errors and all(isinstance(e, str) for e in errors), errors)

    def test_list_link_status(self):
        table = copy.deepcopy(self.table)
        self.row(table, G_A)["link_status"] = ["local_only"]
        self.assertRejected(table, "unknown link_status")


class TableRejectionTests(_BundleCase):
    def test_not_a_mapping(self):
        self.assertRejected([], "JSON object")

    def test_wrong_scope(self):
        table = copy.deepcopy(self.table)
        table["scope"] = "real_project"
        self.assertRejected(table, "scope")

    def test_real_project_eligible_true(self):
        table = copy.deepcopy(self.table)
        table["real_project_eligible"] = True
        self.assertRejected(table, "real_project_eligible")

    def test_real_project_eligible_falsy_non_bool(self):
        table = copy.deepcopy(self.table)
        table["real_project_eligible"] = 0
        self.assertRejected(table, "real_project_eligible")

    def test_wrong_contract_version(self):
        table = copy.deepcopy(self.table)
        table["contract_version"] = "pmi-m4-link-table/0"
        self.assertRejected(table, "contract_version")

    def test_evidence_schema_status_must_stay_proposed(self):
        table = copy.deepcopy(self.table)
        table["evidence_schema_status"] = "validated"
        self.assertRejected(table, "evidence_schema_status")

    def test_unknown_top_level_field(self):
        table = copy.deepcopy(self.table)
        table["approved"] = True
        self.assertRejected(table, "fields")

    def test_viewer_digest_mismatch(self):
        table = copy.deepcopy(self.table)
        table["provenance"]["viewer_json_sha256"] = "0" * 64
        self.assertRejected(table, "viewer_json_sha256")

    def test_identities_digest_mismatch(self):
        table = copy.deepcopy(self.table)
        table["provenance"]["ifc_identities_json_sha256"] = "0" * 64
        self.assertRejected(table, "ifc_identities_json_sha256")

    def test_source_ifc_digest_mismatch(self):
        table = copy.deepcopy(self.table)
        table["provenance"]["source_ifc_sha256"] = "0" * 64
        self.assertRejected(table, "source_ifc_sha256")

    def test_viewer_contract_version_mismatch(self):
        table = copy.deepcopy(self.table)
        table["provenance"]["viewer_contract_version"] = "pmi-ifc4d-viewer/9"
        errors = self.assertRejected(table, "provenance viewer_contract_version")
        self.assertEqual(len(errors), 1, errors)

    def test_table_from_modified_bundle_rejected(self):
        changed = _fixture_viewer()
        changed["activities_by_id"]["fx-act-a1"]["label"] = "CHANGED"
        other = _write_bundle(self.tmp / "changed", viewer=changed)
        self.assertRejected(self.table, "viewer_json_sha256", source=other)

    def test_invalid_bundle_reported_as_error_not_exception(self):
        broken = self.tmp / "broken"
        broken.mkdir()
        errors = lt.validate_link_table(self.table, broken)
        self.assertTrue(errors and "bundle" in errors[0])


class RealBundleTest(unittest.TestCase):
    def test_build_from_fresh_milestone_bundle(self):
        if not (REAL_BUNDLE / "viewer.json").is_file() or not (REAL_BUNDLE / "ifc_identities.json").is_file():
            self.skipTest(f"fresh milestone bundle not present at {REAL_BUNDLE}; "
                          "generate it with the milestone application to run this test")
        before = {p.name: p.stat().st_mtime_ns for p in REAL_BUNDLE.iterdir()}
        table = lt.build_link_table(REAL_BUNDLE)
        self.assertEqual(lt.validate_link_table(table, REAL_BUNDLE), [])
        identities = json.loads((REAL_BUNDLE / "ifc_identities.json").read_bytes())
        viewer = json.loads((REAL_BUNDLE / "viewer.json").read_bytes())
        self.assertEqual([row["global_id"] for row in table["rows"]], sorted(identities["global_ids"]))
        self.assertEqual(table["provenance"]["source_ifc_sha256"], identities["source_ifc_sha256"])
        for row in table["rows"]:
            self.assertEqual(row["link_status"], "local_only")
            self.assertIsNone(row["speckle_application_id"])
            self.assertIsNone(row["viewer_object_id"])
            self.assertEqual(row["evidence"], [])
            self.assertEqual(row["activity_ids"],
                             sorted(viewer["activity_ids_by_element_global_id"][row["global_id"]]))
        self.assertEqual(before, {p.name: p.stat().st_mtime_ns for p in REAL_BUNDLE.iterdir()})


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.bundle = _write_bundle(self.tmp / "bundle")

    def tearDown(self):
        self._tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", "-m", "research.implementation.speckle_milestone.link_table", *args],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)

    def test_round_trip(self):
        output = self.tmp / "out" / "link_table.json"
        output.parent.mkdir()
        result = self.run_cli("--bundle", str(self.bundle), "--output", str(output))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(output.read_bytes(), lt.dumps_link_table(lt.build_link_table(self.bundle)))
        self.assertEqual(lt.validate_link_table(json.loads(output.read_bytes()), self.bundle), [])
        self.assertEqual(sorted(p.name for p in output.parent.iterdir()), ["link_table.json"])

    def test_refuses_to_overwrite(self):
        output = self.tmp / "existing.json"
        output.write_bytes(b"keep")
        result = self.run_cli("--bundle", str(self.bundle), "--output", str(output))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_bytes(), b"keep")

    def test_invalid_bundle_exits_non_zero_without_output(self):
        identities = _fixture_identities()
        identities["global_ids"][0] = "bad"
        bad = _write_bundle(self.tmp / "bad", identities=identities)
        output = self.tmp / "never.json"
        result = self.run_cli("--bundle", str(bad), "--output", str(output))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.exists())

    def test_missing_output_parent_is_not_created(self):
        output = self.tmp / "nope" / "link_table.json"
        result = self.run_cli("--bundle", str(self.bundle), "--output", str(output))
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(output.parent.exists())


if __name__ == "__main__":
    unittest.main()
