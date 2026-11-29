"""M5 offline audit: set equality between expected and received IFC GlobalIds.

Standalone checker (standard library only). It is NOT part of the
speckle_identity inspection gate until Agent 1 integrates it.

The Speckle property shape read here (``obj.properties`` mapping with
``"IFC GUID"`` / ``"IFC Attributes.GlobalId"`` / ``"IFC Attributes"["GlobalId"]``,
``obj.application_id``) is the shape speckle_identity.identity_map *assumes*.
It has not been observed on a live Speckle version: every report is labelled
FIXTURE_ONLY_shape_unverified_until_M3 and claims no live validation.

IFC GlobalId, Speckle application_id and viewer object ID are kept distinct;
application_id is echoed only to locate an object in a report.
"""
from collections import Counter
from collections.abc import Mapping
import re

FIXTURE_LABEL = "FIXTURE_ONLY_shape_unverified_until_M3"
SHAPE_STATUS = "unverified_until_M3"
GUID_PATTERN = re.compile(r"[0-3][0-9A-Za-z_$]{21}")

# Fixture-only classification; the live predicate is written after M3.
FIXTURE_SPATIAL_CLASSES = frozenset({"IfcProject", "IfcSite", "IfcBuilding", "IfcBuildingStorey"})


class GuidAuditError(ValueError):
    """Base refusal raised by this module."""


class ConflictingGuidError(GuidAuditError):
    """Two GUID sources on one object carry different non-empty values."""

    def __init__(self, values):
        self.values = sorted(values, key=repr)
        super().__init__("Conflicting IFC GlobalId properties.")


class MalformedGuidError(GuidAuditError):
    """A GUID value is not a 22-character IFC GlobalId string."""

    def __init__(self, reason, value):
        self.reason = reason  # "type" or "pattern"
        self.value = value
        super().__init__(f"Invalid IFC GlobalId ({reason}).")


def _sources(properties):
    """Same keys and falsy-means-absent rule as identity_map."""
    found = []
    for value in (properties.get("IFC GUID"), properties.get("IFC Attributes.GlobalId")):
        if value:
            found.append(value)
    attributes = properties.get("IFC Attributes")
    if isinstance(attributes, dict) and attributes.get("GlobalId"):
        found.append(attributes["GlobalId"])
    return found


def extract_ifc_guid(properties):
    """Return the object's IFC GlobalId, or None when no source carries one.

    Raises TypeError if ``properties`` is not a mapping, ConflictingGuidError
    if any two non-empty sources differ (checked first), and MalformedGuidError
    if the agreed value is not a str matching ``[0-3][0-9A-Za-z_$]{21}``.
    Values are not stripped or normalised.
    """
    if not isinstance(properties, Mapping):
        raise TypeError("Speckle object properties must be a mapping.")
    found = _sources(properties)
    if not found:
        return None
    distinct = []
    for value in found:
        if value not in distinct:
            distinct.append(value)
    if len(distinct) > 1:
        raise ConflictingGuidError(distinct)
    guid = distinct[0]
    if not isinstance(guid, str):
        raise MalformedGuidError("type", guid)
    if not GUID_PATTERN.fullmatch(guid):
        raise MalformedGuidError("pattern", guid)
    return guid


def fixture_is_element(obj):
    """FIXTURE_ONLY_shape_unverified_until_M3 predicate.

    Reads the fixture-only ``fixture_ifc_class`` attribute; live Speckle
    objects do not carry it. Unclassified objects are not elements.
    """
    ifc_class = getattr(obj, "fixture_ifc_class", None)
    return isinstance(ifc_class, str) and ifc_class not in FIXTURE_SPATIAL_CLASSES


def _expected_set(expected):
    items = list(expected)
    if not items:
        raise GuidAuditError("Invalid expected GlobalId set: empty.")
    # Type and pattern first, so unhashable entries never reach set().
    for guid in items:
        if not isinstance(guid, str):
            raise MalformedGuidError("type", guid)
        if not GUID_PATTERN.fullmatch(guid):
            raise MalformedGuidError("pattern", guid)
    if len(set(items)) != len(items):
        raise GuidAuditError("Invalid expected GlobalId set: duplicates.")
    return frozenset(items)


def _locator(index, obj):
    application_id = getattr(obj, "application_id", None)
    if application_id is not None and not isinstance(application_id, str):
        application_id = str(application_id)
    return {"index": index, "application_id": application_id}


def audit_guid_set(objects, expected, *, is_element):
    """Audit received objects against the expected element GlobalIds.

    Every object is classified with ``is_element(obj)`` and lands in exactly
    one GUID bucket: valid, no_guid, malformed or conflicting. Malformed,
    conflicting and duplicate GUIDs fail regardless of element status; only
    element GUIDs are compared with ``expected``. Refuses (GuidAuditError) an
    empty, duplicated or malformed (incl. non-str/unhashable) expected set.
    """
    expected = _expected_set(expected)
    malformed, conflicting, elements_without_guid = [], [], []
    occurrences = Counter()
    element_guids, non_element_guids = set(), set()
    total = elements = no_guid = 0

    for index, obj in enumerate(objects):
        total += 1
        element = bool(is_element(obj))
        elements += element
        try:
            guid = extract_ifc_guid(getattr(obj, "properties", None))
        except TypeError:
            malformed.append({**_locator(index, obj), "reason": "properties_not_mapping",
                              "value": None})
            continue
        except ConflictingGuidError as error:
            conflicting.append({**_locator(index, obj),
                                "values": [v if isinstance(v, str) else repr(v)
                                           for v in error.values]})
            continue
        except MalformedGuidError as error:
            malformed.append({**_locator(index, obj), "reason": error.reason,
                              "value": error.value if isinstance(error.value, str) else None})
            continue
        if guid is None:
            no_guid += 1
            if element:
                elements_without_guid.append(_locator(index, obj))
            continue
        occurrences[guid] += 1
        (element_guids if element else non_element_guids).add(guid)

    missing = sorted(expected - element_guids)
    unexpected = sorted(element_guids - expected)
    matched = sorted(expected & element_guids)
    duplicates = [{"guid": g, "occurrences": n} for g, n in sorted(occurrences.items()) if n > 1]
    failed = any((missing, unexpected, duplicates, malformed, conflicting, elements_without_guid))
    return {
        "fixture_label": FIXTURE_LABEL,
        "shape_status": SHAPE_STATUS,
        "live_validation": False,
        "scope": "hypothetical_fixture_only",
        "real_project_eligible": False,
        "verdict": "FAIL" if failed else "PASS",
        "missing": missing,
        "unexpected": unexpected,
        "duplicates": duplicates,
        "malformed": malformed,
        "conflicting": conflicting,
        "elements_without_guid": elements_without_guid,
        "matched": matched,
        "ignored_non_element_guids": sorted(non_element_guids),
        "counts": {
            "total_objects": total,
            "element_objects": elements,
            "ignored_non_element": total - elements,
            "with_valid_guid": sum(occurrences.values()),
            "no_guid": no_guid,
            "elements_without_guid": len(elements_without_guid),
            "expected": len(expected),
            "matched": len(matched),
            "missing": len(missing),
            "unexpected": len(unexpected),
            "duplicates": len(duplicates),
            "malformed": len(malformed),
            "conflicting": len(conflicting),
        },
    }
