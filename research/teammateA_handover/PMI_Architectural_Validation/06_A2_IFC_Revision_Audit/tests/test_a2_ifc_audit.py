"""Tests for the A2 IFC revision audit: matching, missing quantities, unit
conversion and change classification. Synthetic records are used so the logic
is tested independently of the real models; the last tests run on the real
IFC4 inputs (skipped if absent) and check they are left untouched."""
import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ifcopenshell  # noqa: E402

import a2_ifc_audit as A  # noqa: E402


def rec(gid="G1", cls="IfcBeam", tag="100", type_name="T600", vol=0.84, geo=0.84,
        ext=(0.3, 5.6, 0.6), loc=(0.0, 0.0, 3.5), qtys=None, storey="Level 01"):
    if qtys is None:
        qtys = {"Qto_BeamBaseQuantities.NetVolume": {"raw": vol, "unit": "CUBIC_METRE", "si": vol,
                                                     "si_unit": "m3"}}
    return {"version": "X", "global_id": gid, "ifc_class": cls, "name": "n", "tag": tag,
            "type_name": type_name, "storey": storey, "storey_elevation_m": 3.5,
            "material_association": "IfcMaterial", "material_names": ["Concrete C30/37"],
            "material_categories": ["Concrete"], "material_detail": "", "strength_properties": [],
            "representation": "Body", "location_m": loc, "quantities": qtys,
            "authored_volume_m3": vol, "authored_volume_source": "Qto.NetVolume",
            "geometry_volume_m3": geo, "geometry_extents_m": ext, "geometry_note": "",
            "plan_center_m": loc[:2] if loc else None}


def statuses(rows):
    return {r["global_id"]: (r["change_status"], r["change_kind"]) for r in rows}


# ----------------------------------------------------------------- unit conversion
def test_si_value_length_millimetre():
    assert A.si_value(5600.0, "LENGTHUNIT", {"LENGTHUNIT": 0.001}) == pytest.approx(5.6)


def test_si_value_volume_and_area_already_si():
    s = {"AREAUNIT": 1.0, "VOLUMEUNIT": 1.0}
    assert A.si_value(0.84, "VOLUMEUNIT", s) == pytest.approx(0.84)
    assert A.si_value(10.38, "AREAUNIT", s) == pytest.approx(10.38)


def test_si_value_unknown_scale_is_none_not_guessed():
    assert A.si_value(5600.0, "LENGTHUNIT", {"LENGTHUNIT": None}) is None
    assert A.si_value(None, "LENGTHUNIT", {"LENGTHUNIT": 0.001}) is None
    assert A.si_value(True, "LENGTHUNIT", {"LENGTHUNIT": 0.001}) is None


def test_si_value_count_has_no_unit():
    assert A.si_value(3, None, {}) == 3.0


def test_explicit_si_unit_prefix_applies_to_base_unit():
    f = ifcopenshell.file(schema="IFC4")
    mm = f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE")
    mm2 = f.createIfcSIUnit(None, "AREAUNIT", "MILLI", "SQUARE_METRE")
    mm3 = f.createIfcSIUnit(None, "VOLUMEUNIT", "MILLI", "CUBIC_METRE")
    kg = f.createIfcSIUnit(None, "MASSUNIT", "KILO", "GRAM")
    assert A.explicit_unit_scale(mm) == pytest.approx(1e-3)
    assert A.explicit_unit_scale(mm2) == pytest.approx(1e-6)
    assert A.explicit_unit_scale(mm3) == pytest.approx(1e-9)
    assert A.explicit_unit_scale(kg) == pytest.approx(1.0)


def test_explicit_non_si_unit_is_not_converted():
    f = ifcopenshell.file(schema="IFC4")
    dims = f.createIfcDimensionalExponents(1, 0, 0, 0, 0, 0, 0)
    m = f.createIfcSIUnit(None, "LENGTHUNIT", None, "METRE")
    factor = f.createIfcMeasureWithUnit(f.createIfcLengthMeasure(0.3048), m)
    foot = f.createIfcConversionBasedUnit(dims, "LENGTHUNIT", "FOOT", factor)
    assert A.explicit_unit_scale(foot) is None


def test_project_scales_read_from_file():
    f = ifcopenshell.file(schema="IFC4")
    units = f.createIfcUnitAssignment([
        f.createIfcSIUnit(None, "LENGTHUNIT", "MILLI", "METRE"),
        f.createIfcSIUnit(None, "AREAUNIT", None, "SQUARE_METRE"),
        f.createIfcSIUnit(None, "VOLUMEUNIT", None, "CUBIC_METRE")])
    f.createIfcProject(ifcopenshell.guid.new(), None, "p", None, None, None, None, None, units)
    s = A.project_scales(f)
    assert s["LENGTHUNIT"] == pytest.approx(0.001)
    assert s["AREAUNIT"] == pytest.approx(1.0)
    assert s["VOLUMEUNIT"] == pytest.approx(1.0)
    assert A.unit_label(f, "LENGTHUNIT") == "MILLI METRE"


# ----------------------------------------------------------------- missing quantities
def test_missing_volume_is_flagged_not_substituted():
    q = {"Qto_BeamBaseQuantities.Length": {"raw": 5600.0, "unit": "MILLI METRE", "si": 5.6, "si_unit": "m"}}
    assert A.pick_authored_volume(q) == (None, "MISSING")


def test_net_volume_preferred_over_gross():
    q = {"Qto_X.GrossVolume": {"raw": 1.0, "si": 1.0}, "Qto_X.NetVolume": {"raw": 0.8, "si": 0.8}}
    assert A.pick_authored_volume(q) == (0.8, "Qto_X.NetVolume")


def test_unconvertible_volume_counts_as_missing():
    q = {"Qto_X.NetVolume": {"raw": 0.8, "si": None}}
    assert A.pick_authored_volume(q) == (None, "MISSING")


def test_class_total_is_none_when_any_volume_missing():
    rs = [rec("A", vol=1.0), rec("B", vol=None, qtys={})]
    t = A.class_totals(rs)["IfcBeam"]
    assert t["missing_authored"] == 1
    assert t["authored_total"] is None
    assert t["authored_sum_available"] == pytest.approx(1.0)
    assert t["geometry_total"] == pytest.approx(1.68)


# ----------------------------------------------------------------- matching
def test_identical_versions_all_unchanged():
    ref = [rec("A"), rec("B", tag="101", loc=(6, 0, 3.5))]
    gids, changes = A.compare_versions(ref, copy.deepcopy(ref), "V1->V1")
    assert all(g["match_status"] == "MATCHED" for g in gids)
    assert set(statuses(changes).values()) == {("UNCHANGED", "NONE")}


def test_added_and_removed_elements():
    ref = [rec("A"), rec("B", tag="101", loc=(6, 0, 3.5))]
    rev = [rec("A"), rec("C", tag="102", loc=(12, 0, 3.5))]
    gids, changes = A.compare_versions(ref, rev, "c")
    s = statuses(changes)
    assert s["B"][0] == "REMOVED"
    assert s["C"][0] == "ADDED"
    assert {g["global_id"]: g["match_status"] for g in gids}["C"] == "ONLY_IN_REVISION"


def test_regenerated_guid_is_candidate_not_silent_match():
    ref = [rec("A", tag="100", loc=(0, 0, 3.5))]
    rev = [rec("Z", tag="100", loc=(0, 0, 3.5))]
    _, changes = A.compare_versions(ref, rev, "c")
    s = statuses(changes)
    assert s["A"][0] == "UNMATCHED_CANDIDATE"
    assert s["Z"][0] == "UNMATCHED_CANDIDATE"
    assert "Z" in next(c for c in changes if c["global_id"] == "A")["fallback_match"]


def test_same_guid_different_tag_or_location_is_identity_conflict():
    ref = [rec("A", tag="100", loc=(0, 0, 3.5))]
    for rev in ([rec("A", tag="999", loc=(0, 0, 3.5))], [rec("A", tag="100", loc=(6, 0, 3.5))]):
        gids, changes = A.compare_versions(ref, rev, "c")
        assert gids[0]["match_status"] == "IDENTITY_CONFLICT"
        assert statuses(changes)["A"][0] == "IDENTITY_CONFLICT"


def test_equal_counts_do_not_imply_identity():
    ref = [rec("A"), rec("B", tag="101", loc=(6, 0, 3.5))]
    rev = [rec("A"), rec("C", tag="555", loc=(50, 50, 3.5))]
    _, changes = A.compare_versions(ref, rev, "c")
    assert len(ref) == len(rev)
    s = statuses(changes)
    assert s["B"][0] == "REMOVED" and s["C"][0] == "ADDED"


# ----------------------------------------------------------------- change classification
def test_type_change_is_direct():
    ref = [rec("A", type_name="PMI 300 x 600 mm")]
    rev = [rec("A", type_name="PMI 300 x 700 mm", vol=0.98, geo=0.98, ext=(0.3, 5.6, 0.7))]
    _, changes = A.compare_versions(ref, rev, "c")
    assert statuses(changes)["A"] == ("MODIFIED", "DIRECT_TYPE_CHANGE")


def test_same_type_geometry_change_is_indirect():
    ref = [rec("A")]
    rev = [rec("A", vol=0.825, geo=0.825, ext=(0.3, 5.5, 0.6))]
    _, changes = A.compare_versions(ref, rev, "c")
    row = changes[0]
    assert (row["change_status"], row["change_kind"]) == ("MODIFIED", "INDIRECT_GEOMETRY_CHANGE")
    assert "geometry_extents" in row["changed_attributes"]
    assert "authored_volume" in row["changed_attributes"]


def test_material_change_is_direct_attribute_change():
    a, b = rec("A"), rec("A")
    b["material_names"] = ["Concrete C15"]
    _, changes = A.compare_versions([a], [b], "c")
    assert statuses(changes)["A"] == ("MODIFIED", "DIRECT_ATTRIBUTE_CHANGE")


def test_float_noise_below_tolerance_is_unchanged():
    ref = [rec("A", vol=0.84, ext=(0.3, 5.6, 0.6))]
    rev = [rec("A", vol=0.84 + 1e-12, geo=0.84 + 1e-12, ext=(0.3, 5.6000000001, 0.6))]
    _, changes = A.compare_versions(ref, rev, "c")
    assert statuses(changes)["A"] == ("UNCHANGED", "NONE")


def test_missing_authored_volume_in_revision_is_a_change():
    ref = [rec("A")]
    rev = [rec("A", vol=None, qtys={})]
    _, changes = A.compare_versions(ref, rev, "c")
    assert "authored_volume" in changes[0]["changed_attributes"]


# ----------------------------------------------------------------- authored quantity checks
def _qty(**vals):
    units = {"Length": "m", "CrossSectionArea": "m2", "NetVolume": "m3"}
    return {"Qto_ColumnBaseQuantities.%s" % k: {"raw": v, "unit": "", "si": v, "si_unit": units[k]}
            for k, v in vals.items()}


def test_consistent_column_quantities_pass():
    r = rec("A", cls="IfcColumn", vol=0.528, ext=(0.4, 0.4, 3.3),
            qtys=_qty(Length=3.3, CrossSectionArea=0.16, NetVolume=0.528))
    assert A.qto_anomaly(r) is None


def test_length_wrong_axis_flagged_even_if_product_matches_volume():
    # Edge column seen in the real export: 0.4 x 1.36 = 0.544 = NetVolume, but the body is 3.5 m tall.
    r = rec("A", cls="IfcColumn", vol=0.544, ext=(0.4, 0.4, 3.5),
            qtys=_qty(Length=0.4, CrossSectionArea=1.36, NetVolume=0.544))
    assert "body axis extent" in A.qto_anomaly(r)


def test_missing_length_flagged():
    r = rec("A", cls="IfcColumn", vol=0.552, ext=(0.4, 0.4, 3.5),
            qtys=_qty(CrossSectionArea=2.96, NetVolume=0.552))
    assert "Length missing" in A.qto_anomaly(r)


def test_slabs_not_checked_for_member_length():
    assert A.qto_anomaly(rec("S", cls="IfcSlab", qtys={})) is None


# ----------------------------------------------------------------- real inputs
REAL = all(p.exists() for p in A.INPUTS.values())


@pytest.mark.skipif(not REAL, reason="IFC4 inputs not present")
def test_real_v1_against_itself_is_unchanged_and_inputs_untouched():
    before = {v: A.sha256(p) for v, p in A.INPUTS.items()}
    recs, meta = A.extract("V1", A.INPUTS["V1"])
    assert meta["schema"] == "IFC4"
    assert meta["unit_scales_to_si"]["LENGTHUNIT"] == pytest.approx(0.001)
    _, changes = A.compare_versions(recs, recs, "V1->V1")
    assert {c["change_status"] for c in changes} == {"UNCHANGED"}
    t = A.class_totals(recs)
    assert t["IfcColumn"]["count"] == 48 and t["IfcBeam"]["count"] == 72 and t["IfcSlab"]["count"] == 3
    assert t["IfcSlab"]["authored_total"] == pytest.approx(194.4, abs=1e-6)
    # beam Length is authored in millimetres and must come out in metres
    lengths = {round(A.qto_value(r["quantities"], "Length"), 3) for r in recs if r["ifc_class"] == "IfcBeam"}
    assert lengths == {5.6}
    assert before == {v: A.sha256(p) for v, p in A.INPUTS.items()}
