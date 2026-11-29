"""Offline tests for the M5 GUID audit (FIXTURE_ONLY_shape_unverified_until_M3).

Every object below is a synthetic fixture in the shape that speckle_identity.py
currently *assumes* (``obj.properties`` dict, ``obj.application_id``). That shape
has not been observed on a live Speckle version; nothing here is live evidence.
"""
import json
import random
from types import SimpleNamespace
import unittest

from .guid_audit import (
    FIXTURE_LABEL,
    ConflictingGuidError,
    GuidAuditError,
    MalformedGuidError,
    audit_guid_set,
    extract_ifc_guid,
    fixture_is_element,
)

# The three IfcElement GlobalIds of the synthetic milestone frame
# (fresh bundle ifc_identities.json). Used as the expected set.
COLUMN = "0ZZMJVbznS0AyFF$UNPOM7"
BEAM = "0b56u5pCnRbe33Aez3hi2f"
SLAB = "1VYC9IiFjLyO3arc872xsK"
EXPECTED = frozenset({COLUMN, BEAM, SLAB})

# Synthetic spatial GUIDs (valid pattern, invented for the fixture).
PROJECT = "3AAAAAAAAAAAAAAAAAAAAA"
SITE = "3BBBBBBBBBBBBBBBBBBBBB"
BUILDING = "3CCCCCCCCCCCCCCCCCCCCC"
STOREY = "3DDDDDDDDDDDDDDDDDDDDD"
EXTRA = "2ZZZZZZZZZZZZZZZZZZZZZ"
OTHER = "1XXXXXXXXXXXXXXXXXXXXX"
# Synthetic GUID exercising "_" and "$" in the alphabet (N1).
UNDERSCORE = "2Ab_cdEF_hIJ$lMNopQR_9"


def obj(properties, ifc_class="IfcColumn", application_id=None):
    """FIXTURE_ONLY_shape_unverified_until_M3 object."""
    return SimpleNamespace(properties=properties, application_id=application_id,
                           fixture_ifc_class=ifc_class, fixture_label=FIXTURE_LABEL)


def frame(include_spatial=True):
    objects = [
        obj({"IFC GUID": COLUMN}, "IfcColumn", "app-col"),
        obj({"IFC Attributes.GlobalId": BEAM}, "IfcBeam", "app-beam"),
        obj({"IFC Attributes": {"GlobalId": SLAB}}, "IfcSlab", "app-slab"),
    ]
    if include_spatial:
        objects += [
            obj({"IFC GUID": PROJECT}, "IfcProject", "app-p"),
            obj({"IFC GUID": SITE}, "IfcSite", "app-s"),
            obj({"IFC GUID": BUILDING}, "IfcBuilding", "app-b"),
            obj({"IFC GUID": STOREY}, "IfcBuildingStorey", "app-st"),
        ]
    return objects


def audit(objects, expected=EXPECTED):
    return audit_guid_set(objects, expected, is_element=fixture_is_element)


class ExtractIfcGuidTests(unittest.TestCase):
    def test_direct_key(self):
        self.assertEqual(extract_ifc_guid({"IFC GUID": COLUMN}), COLUMN)

    def test_dotted_key_variant(self):
        self.assertEqual(extract_ifc_guid({"IFC Attributes.GlobalId": BEAM}), BEAM)

    def test_nested_dict_variant(self):
        self.assertEqual(extract_ifc_guid({"IFC Attributes": {"GlobalId": SLAB}}), SLAB)

    def test_agreeing_sources_return_the_value(self):
        props = {"IFC GUID": SLAB, "IFC Attributes.GlobalId": SLAB,
                 "IFC Attributes": {"GlobalId": SLAB}}
        self.assertEqual(extract_ifc_guid(props), SLAB)

    def test_underscore_and_dollar_are_valid_alphabet(self):
        self.assertEqual(extract_ifc_guid({"IFC GUID": UNDERSCORE}), UNDERSCORE)

    def test_no_guid_returns_none(self):
        self.assertIsNone(extract_ifc_guid({}))
        self.assertIsNone(extract_ifc_guid({"name": "x", "IFC Attributes": {}}))
        # Falsy values are treated as absent, exactly as identity_map does.
        self.assertIsNone(extract_ifc_guid({"IFC GUID": "", "IFC Attributes.GlobalId": None}))

    def test_non_dict_ifc_attributes_is_ignored_like_identity_map(self):
        self.assertIsNone(extract_ifc_guid({"IFC Attributes": "GlobalId"}))

    def test_conflicting_direct_vs_nested_dict_raises(self):
        with self.assertRaises(ConflictingGuidError) as ctx:
            extract_ifc_guid({"IFC GUID": COLUMN, "IFC Attributes": {"GlobalId": BEAM}})
        self.assertTrue(str(ctx.exception).startswith("Conflicting "))
        self.assertIsInstance(ctx.exception, GuidAuditError)
        self.assertIsInstance(ctx.exception, ValueError)

    def test_conflicting_direct_vs_dotted_raises(self):
        with self.assertRaises(ConflictingGuidError):
            extract_ifc_guid({"IFC GUID": COLUMN, "IFC Attributes.GlobalId": BEAM})

    def test_conflicting_dotted_vs_nested_dict_raises(self):
        # Stricter than identity_map, which silently prefers the dotted key.
        with self.assertRaises(ConflictingGuidError):
            extract_ifc_guid({"IFC Attributes.GlobalId": COLUMN,
                              "IFC Attributes": {"GlobalId": BEAM}})

    def test_malformed_values_raise(self):
        bad = ["short", COLUMN + "X", "4ZZMJVbznS0AyFF$UNPOM7", "0ZZMJVbznS0AyFF-UNPOM7",
               " " + COLUMN[1:], COLUMN[:-1] + "\n", 12345, ["x"]]
        for value in bad:
            with self.subTest(value=value):
                with self.assertRaises(MalformedGuidError) as ctx:
                    extract_ifc_guid({"IFC GUID": value})
                self.assertTrue(str(ctx.exception).startswith("Invalid "))

    def test_conflict_is_checked_before_pattern(self):
        with self.assertRaises(ConflictingGuidError):
            extract_ifc_guid({"IFC GUID": "bad", "IFC Attributes.GlobalId": COLUMN})

    def test_non_mapping_properties_raise_type_error(self):
        for value in (None, "IFC GUID", [("IFC GUID", COLUMN)]):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    extract_ifc_guid(value)


class SpeckleIdentityParityTests(unittest.TestCase):
    """extract_ifc_guid must read the same value identity_map reads.

    speckle_identity imports specklepy lazily inside inspect_version, so the
    module is importable from .venv without the SDK. Only identity_map is used.
    """

    def test_parity_with_identity_map(self):
        from .speckle_identity import identity_map

        cases = [
            {"IFC GUID": COLUMN},
            {"IFC Attributes.GlobalId": COLUMN},
            {"IFC Attributes": {"GlobalId": COLUMN}},
            {"IFC GUID": COLUMN, "IFC Attributes.GlobalId": COLUMN},
            {"IFC GUID": COLUMN, "IFC Attributes": {"GlobalId": COLUMN}},
            {"IFC GUID": "", "IFC Attributes": {"GlobalId": COLUMN}},
            {"IFC GUID": COLUMN, "IFC Attributes": "ignored"},
        ]
        for props in cases:
            with self.subTest(props=props):
                mapped = identity_map([SimpleNamespace(properties=props, application_id="a")],
                                      {COLUMN})
                self.assertEqual(set(mapped), {extract_ifc_guid(props)})

    def test_both_refuse_direct_vs_nested_conflict(self):
        from .speckle_identity import identity_map

        for props in ({"IFC GUID": COLUMN, "IFC Attributes.GlobalId": BEAM},
                      {"IFC GUID": COLUMN, "IFC Attributes": {"GlobalId": BEAM}}):
            with self.subTest(props=props):
                with self.assertRaisesRegex(ValueError, "^Conflicting "):
                    identity_map([SimpleNamespace(properties=props, application_id="a")],
                                 {COLUMN})
                with self.assertRaises(ConflictingGuidError):
                    extract_ifc_guid(props)


class AuditGuidSetTests(unittest.TestCase):
    def assertFails(self, report):
        self.assertEqual(report["verdict"], "FAIL")

    def test_exact_match_passes(self):
        report = audit(frame())
        self.assertEqual(report["verdict"], "PASS")
        for key in ("missing", "unexpected", "duplicates", "malformed", "conflicting",
                    "elements_without_guid"):
            self.assertEqual(report[key], [], key)
        self.assertEqual(report["matched"], sorted(EXPECTED))
        self.assertEqual(report["counts"]["total_objects"], 7)
        self.assertEqual(report["counts"]["element_objects"], 3)
        self.assertEqual(report["counts"]["ignored_non_element"], 4)
        self.assertEqual(report["counts"]["expected"], 3)
        self.assertEqual(report["counts"]["matched"], 3)

    def test_report_carries_fixture_scope_labels(self):
        report = audit(frame())
        self.assertEqual(FIXTURE_LABEL, "FIXTURE_ONLY_shape_unverified_until_M3")
        self.assertEqual(report["fixture_label"], FIXTURE_LABEL)
        self.assertEqual(report["shape_status"], "unverified_until_M3")
        self.assertEqual(report["scope"], "hypothetical_fixture_only")
        self.assertIs(report["real_project_eligible"], False)
        self.assertIs(report["live_validation"], False)

    def test_failing_report_also_carries_labels(self):
        report = audit(frame()[1:])
        self.assertFails(report)
        self.assertEqual(report["fixture_label"], FIXTURE_LABEL)
        self.assertEqual(report["scope"], "hypothetical_fixture_only")

    def test_missing_guid(self):
        report = audit([o for o in frame() if o.application_id != "app-beam"])
        self.assertFails(report)
        self.assertEqual(report["missing"], [BEAM])
        self.assertEqual(report["counts"]["missing"], 1)

    def test_extra_element_guid_is_unexpected(self):
        report = audit(frame() + [obj({"IFC GUID": EXTRA}, "IfcWall", "app-wall")])
        self.assertFails(report)
        self.assertEqual(report["unexpected"], [EXTRA])
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["counts"]["unexpected"], 1)

    def test_spatial_objects_ignored_only_via_predicate(self):
        objects = frame()
        self.assertEqual(audit(objects)["verdict"], "PASS")
        everything = audit_guid_set(objects, EXPECTED, is_element=lambda o: True)
        self.assertFails(everything)
        self.assertEqual(everything["unexpected"], sorted({PROJECT, SITE, BUILDING, STOREY}))
        self.assertEqual(everything["counts"]["ignored_non_element"], 0)

    def test_ignored_non_element_guids_are_listed(self):
        report = audit(frame())
        self.assertEqual(report["ignored_non_element_guids"],
                         sorted({PROJECT, SITE, BUILDING, STOREY}))

    def test_is_element_is_keyword_only_and_required(self):
        with self.assertRaises(TypeError):
            audit_guid_set(frame(), EXPECTED)  # noqa
        with self.assertRaises(TypeError):
            audit_guid_set(frame(), EXPECTED, fixture_is_element)  # noqa

    def test_duplicate_guid(self):
        report = audit(frame() + [obj({"IFC GUID": COLUMN}, "IfcColumn", "app-col-2")])
        self.assertFails(report)
        self.assertEqual(report["duplicates"], [{"guid": COLUMN, "occurrences": 2}])
        self.assertEqual(report["counts"]["duplicates"], 1)

    def test_duplicate_across_element_and_spatial_is_refused(self):
        report = audit(frame() + [obj({"IFC GUID": COLUMN}, "IfcBuildingStorey", "x")])
        self.assertFails(report)
        self.assertEqual(report["duplicates"], [{"guid": COLUMN, "occurrences": 2}])

    def test_malformed_guid(self):
        objects = frame() + [obj({"IFC GUID": "not-a-guid"}, "IfcWall", "app-bad")]
        report = audit(objects)
        self.assertFails(report)
        self.assertEqual(len(report["malformed"]), 1)
        entry = report["malformed"][0]
        self.assertEqual(entry["index"], 7)
        self.assertEqual(entry["application_id"], "app-bad")
        self.assertEqual(entry["reason"], "pattern")
        self.assertEqual(report["counts"]["malformed"], 1)

    def test_malformed_on_spatial_object_still_fails(self):
        report = audit(frame() + [obj({"IFC GUID": "bad"}, "IfcSite", "s2")])
        self.assertFails(report)
        self.assertEqual(report["counts"]["malformed"], 1)

    def test_object_without_properties_mapping_is_malformed(self):
        broken = SimpleNamespace(application_id="no-props")
        report = audit(frame() + [broken, obj(None, "IfcWall", "none-props")])
        self.assertFails(report)
        self.assertEqual([m["reason"] for m in report["malformed"]],
                         ["properties_not_mapping", "properties_not_mapping"])
        self.assertEqual(report["counts"]["total_objects"], 9)

    def test_conflicting_direct_vs_nested(self):
        props = {"IFC GUID": COLUMN, "IFC Attributes": {"GlobalId": EXTRA}}
        objects = [obj(props, "IfcColumn", "app-col")] + frame()[1:]
        report = audit(objects)
        self.assertFails(report)
        self.assertEqual(report["conflicting"],
                         [{"index": 0, "application_id": "app-col",
                           "values": sorted({COLUMN, EXTRA})}])
        self.assertEqual(report["counts"]["conflicting"], 1)
        # The conflicting object contributes no GUID, so the column is missing.
        self.assertEqual(report["missing"], [COLUMN])

    def test_conflict_alone_fails_the_verdict(self):
        # V2: full matching frame plus one conflicting object whose values are
        # both unexpected, so conflict is the ONLY failure cause.
        conflict = obj({"IFC GUID": EXTRA, "IFC Attributes.GlobalId": OTHER}, "IfcWall", "app-x")
        report = audit(frame() + [conflict])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["missing"], [])
        self.assertEqual(report["unexpected"], [])
        self.assertEqual(report["duplicates"], [])
        self.assertEqual(report["malformed"], [])
        self.assertEqual(report["elements_without_guid"], [])
        self.assertEqual(report["conflicting"],
                         [{"index": 7, "application_id": "app-x", "values": sorted({EXTRA, OTHER})}])

    def test_underscore_guid_is_reported_unexpected(self):
        report = audit(frame() + [obj({"IFC GUID": UNDERSCORE}, "IfcWall", "app-u")])
        self.assertEqual(report["unexpected"], [UNDERSCORE])
        self.assertEqual(report["verdict"], "FAIL")

    def test_dict_and_dotted_variants_both_count(self):
        objects = [
            obj({"IFC Attributes": {"GlobalId": COLUMN}}, "IfcColumn"),
            obj({"IFC Attributes.GlobalId": BEAM}, "IfcBeam"),
            obj({"IFC Attributes": {"GlobalId": SLAB}, "IFC Attributes.GlobalId": SLAB},
                "IfcSlab"),
        ]
        self.assertEqual(audit(objects)["verdict"], "PASS")

    def test_non_element_without_guid_is_counted(self):
        collection = obj({"name": "Collection"}, None, "coll")
        report = audit(frame() + [collection])
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["counts"]["no_guid"], 1)
        self.assertEqual(report["counts"]["ignored_non_element"], 5)
        self.assertEqual(report["counts"]["total_objects"], 8)

    def test_element_without_guid_fails(self):
        report = audit(frame() + [obj({"name": "orphan"}, "IfcWall", "orphan")])
        self.assertFails(report)
        self.assertEqual(report["elements_without_guid"],
                         [{"index": 7, "application_id": "orphan"}])
        self.assertEqual(report["counts"]["no_guid"], 1)

    def test_every_object_is_accounted_for(self):
        objects = frame() + [
            obj({"name": "c"}, None),
            obj({"name": "w"}, "IfcWall"),
            obj({"IFC GUID": "bad"}, "IfcWall"),
            obj({"IFC GUID": COLUMN, "IFC Attributes.GlobalId": EXTRA}, "IfcWall"),
            obj({"IFC GUID": EXTRA}, "IfcWall"),
        ]
        c = audit(objects)["counts"]
        self.assertEqual(c["total_objects"], len(objects))
        self.assertEqual(c["total_objects"],
                         c["with_valid_guid"] + c["no_guid"] + c["malformed"] + c["conflicting"])
        self.assertEqual(c["total_objects"], c["element_objects"] + c["ignored_non_element"])

    def test_empty_expected_set_is_refused(self):
        for expected in (set(), frozenset(), []):
            with self.subTest(expected=expected):
                with self.assertRaises(GuidAuditError):
                    audit(frame(), expected)

    def test_invalid_expected_entries_are_refused(self):
        with self.assertRaises(MalformedGuidError):
            audit(frame(), {COLUMN, "bad"})
        with self.assertRaises(GuidAuditError):
            audit(frame(), [COLUMN, COLUMN, BEAM])

    def test_unhashable_expected_entry_is_refused(self):
        # N2: type check runs before set(), so no bare TypeError escapes.
        with self.assertRaises(GuidAuditError):
            audit(frame(), [COLUMN, ["not", "hashable"]])

    def test_non_string_expected_entry_is_refused(self):
        with self.assertRaises(GuidAuditError):
            audit(frame(), [COLUMN, 12345])

    def test_empty_objects_report_all_missing(self):
        report = audit([])
        self.assertFails(report)
        self.assertEqual(report["missing"], sorted(EXPECTED))
        self.assertEqual(report["counts"]["total_objects"], 0)

    def test_deterministic_ordering(self):
        objects = frame() + [
            obj({"IFC GUID": EXTRA}, "IfcWall"),
            obj({"IFC GUID": "2YYYYYYYYYYYYYYYYYYYYY"}, "IfcWall"),
            obj({"IFC GUID": "1XXXXXXXXXXXXXXXXXXXXX"}, "IfcWall"),
            obj({"IFC GUID": EXTRA}, "IfcWall"),
            obj({"IFC GUID": "bad2"}, "IfcWall"),
            obj({"IFC GUID": "bad1"}, "IfcWall"),
        ]
        objects = [o for o in objects if o.application_id != "app-slab"]
        first = audit(objects)
        self.assertEqual(json.dumps(first, sort_keys=False), json.dumps(audit(objects)))
        self.assertEqual(first["unexpected"], sorted(first["unexpected"]))
        self.assertEqual([m["index"] for m in first["malformed"]],
                         sorted(m["index"] for m in first["malformed"]))
        rng = random.Random(20261203)
        for _ in range(5):
            shuffled = objects[:]
            rng.shuffle(shuffled)
            other = audit(shuffled)
            for key in ("missing", "unexpected", "duplicates", "matched",
                        "ignored_non_element_guids", "counts", "verdict"):
                self.assertEqual(other[key], first[key], key)

    def test_report_is_json_serialisable(self):
        json.dumps(audit(frame() + [obj({"IFC GUID": 7}, "IfcWall")]))


class FixturePredicateTests(unittest.TestCase):
    def test_spatial_classes_are_not_elements(self):
        for cls in ("IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey"):
            self.assertFalse(fixture_is_element(obj({}, cls)))

    def test_element_classes_are_elements(self):
        for cls in ("IfcColumn", "IfcBeam", "IfcSlab", "IfcWall"):
            self.assertTrue(fixture_is_element(obj({}, cls)))

    def test_unclassified_objects_are_not_elements(self):
        self.assertFalse(fixture_is_element(obj({}, None)))
        self.assertFalse(fixture_is_element(SimpleNamespace(properties={})))


if __name__ == "__main__":
    unittest.main()
