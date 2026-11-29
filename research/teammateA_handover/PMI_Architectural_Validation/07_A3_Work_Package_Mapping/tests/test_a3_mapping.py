"""Tests for the A3 work package mapping: element coverage, GlobalId uniqueness,
stable package identities, quantity reconciliation, revision propagation and
deterministic output. Synthetic data tests the rules; the integration tests run
the full build on the frozen IFC4 inputs (skipped if absent)."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a3_mapping as M  # noqa: E402

# ---------------------------------------------------------------- synthetic grid
AXES = [("g1", t, (x, -2.0), (x, 20.0)) for t, x in zip("ABCD", (0, 6, 12, 18))] + \
       [("g1", t, (-2.0, y), (20.0, y)) for t, y in zip("1234", (0, 6, 12, 18))]


def fams(axes=AXES):
    f, issues = M.axis_families(axes)
    assert not issues
    return f


def test_axis_order_follows_tags():
    f = fams()
    orders = sorted([t for t, _ in fam["axes"]] for fam in f.values())
    assert orders == [["1", "2", "3", "4"], ["A", "B", "C", "D"]]


def test_duplicate_grids_with_same_axes_are_consistent():
    f, issues = M.axis_families(AXES + [("g2",) + a[1:] for a in AXES])
    assert not issues and len(f) == 2


def test_conflicting_duplicate_axis_is_flagged():
    bad = AXES + [("g2", "B", (6.5, -2.0), (6.5, 20.0))]
    _, issues = M.axis_families(bad)
    assert any("B" in i for i in issues)


def test_column_at_intersection():
    ref = M.grid_reference((6, 6, 1.6), (5.8, 5.8, 0), (6.2, 6.2, 3.3), fams())
    assert ref == ("B-2", "INTERSECTION")


def test_beam_on_axis_between_two_axes():
    ref = M.grid_reference((0, 3, 3.3), (-0.15, 0.2, 2.9), (0.15, 5.8, 3.5), fams())
    assert ref == ("A/1-2", "ON_AXIS_BETWEEN")


def test_slab_covers_area():
    ref = M.grid_reference((9, 9, 3.4), (0, 0, 3.3), (18, 18, 3.5), fams())
    assert ref == ("A-D/1-4", "AREA")


def test_off_grid_element_flagged():
    ref = M.grid_reference((40, 40, 0), (39, 39, 0), (41, 41, 1), fams())
    assert ref[1] == "OFF_GRID"


# ---------------------------------------------------------------- synthetic elements
def el(ver, gid, cls, storey, vol, status="UNCHANGED:NONE"):
    return {"version": ver, "global_id": gid, "ifc_class": cls, "storey_code": storey,
            "storey_name": storey, "storey_global_id": "st-" + storey, "net_volume_m3": vol,
            "revision_status": status, "flags": [], "tag": gid, "grid_ref": "", "bbox_min": (0, 0, 0),
            "bbox_max": (1, 1, 1), "type_name": "T", "material_names": "m"}


def model(ver, colvol=1.0, beamvol=2.0, col_status="UNCHANGED:NONE", beam_status="UNCHANGED:NONE",
          extra=()):
    els = [el(ver, "C%d" % i, "IfcColumn", "S00", colvol, col_status) for i in range(4)]
    els += [el(ver, "B%d" % i, "IfcBeam", "S01", beamvol, beam_status) for i in range(4)]
    els += [el(ver, "S1", "IfcSlab", "S01", 10.0)]
    els += list(extra)
    return els


def all_versions(**kw):
    base = {v: model(v) for v in M.VERSIONS}
    base.update(kw)
    return base


def test_every_element_assigned_exactly_once():
    pk = M.build_packages(all_versions())
    for ver in M.VERSIONS:
        assigned = [g for p in pk[ver] for g in p["element_global_ids"]]
        assert len(assigned) == len(set(assigned)) == 9


def test_package_ids_stable_when_membership_unchanged():
    pk = M.build_packages(all_versions())
    ids = {ver: sorted(p["work_package_id"] for p in pk[ver]) for ver in M.VERSIONS}
    assert all(ids[v] == ids["V1"] for v in M.VERSIONS)
    assert all(p["id_status"] == "STABLE_SAME_MEMBERS_AS_V1" for v in M.VERSIONS[1:] for p in pk[v])


def test_volume_change_alone_keeps_id():
    pk = M.build_packages(all_versions(V2_Columns=model("V2_Columns", colvol=1.5)))
    p = next(p for p in pk["V2_Columns"] if p["ifc_class"] == "IfcColumn")
    assert p["work_package_id"] == "A3-WP-S00-COL-Z01"


def test_changed_globalid_never_inherits_previous_package_id():
    v2 = model("V2_Columns")
    v2[0] = el("V2_Columns", "C_NEW", "IfcColumn", "S00", 1.0)
    pk = M.build_packages(all_versions(V2_Columns=v2))
    p = next(p for p in pk["V2_Columns"] if p["ifc_class"] == "IfcColumn")
    assert p["work_package_id"] != "A3-WP-S00-COL-Z01"
    assert p["id_status"] == "MEMBERSHIP_CHANGED_NEW_ID"


def test_package_volume_is_sum_and_none_if_missing():
    pk = M.build_packages(all_versions())
    p = next(p for p in pk["V1"] if p["ifc_class"] == "IfcColumn")
    assert p["net_volume_m3"] == pytest.approx(4.0)
    v3 = model("V3_Slab")
    v3[0]["net_volume_m3"] = None
    pk = M.build_packages(all_versions(V3_Slab=v3))
    p = next(p for p in pk["V3_Slab"] if p["ifc_class"] == "IfcColumn")
    assert p["net_volume_m3"] is None


def fake_a2(versions):
    totals = {}
    for ver, els in versions.items():
        for c in M.STRUCTURAL:
            totals[(ver, c)] = sum(e["net_volume_m3"] for e in els if e["ifc_class"] == c)
    return {"class_totals": totals}


def test_revision_direct_and_indirect_propagation():
    v2 = model("V2_Columns", colvol=1.5, beamvol=1.9,
               col_status="MODIFIED:DIRECT_TYPE_CHANGE", beam_status="MODIFIED:INDIRECT_GEOMETRY_CHANGE")
    vs = all_versions(V2_Columns=v2)
    rows = M.revision_impacts(M.build_packages(vs), fake_a2(vs))
    pkg = {r["id"]: r for r in rows if r["comparison"] == "V1->V2_Columns" and r["level"] == "package"}
    assert pkg["A3-WP-S00-COL-Z01"]["impact_type"] == "DIRECT"
    assert pkg["A3-WP-S00-COL-Z01"]["delta_m3"] == pytest.approx(2.0)
    assert pkg["A3-WP-S01-BEAM-Z01"]["impact_type"] == "INDIRECT_JOIN_GEOMETRY"
    assert pkg["A3-WP-S01-BEAM-Z01"]["delta_m3"] == pytest.approx(-0.4)
    assert pkg["A3-WP-S01-SLAB-Z01"]["impact_type"] == "NONE"


def test_package_deltas_add_up_to_class_and_total_without_double_counting():
    v2 = model("V2_Columns", colvol=1.5, beamvol=1.9,
               col_status="MODIFIED:DIRECT_TYPE_CHANGE", beam_status="MODIFIED:INDIRECT_GEOMETRY_CHANGE")
    vs = all_versions(V2_Columns=v2)
    rows = [r for r in M.revision_impacts(M.build_packages(vs), fake_a2(vs))
            if r["comparison"] == "V1->V2_Columns"]
    pkg_sum = sum(r["delta_m3"] for r in rows if r["level"] == "package")
    cls_sum = sum(r["delta_m3"] for r in rows if r["level"] == "class")
    total = next(r for r in rows if r["level"] == "total")
    assert pkg_sum == pytest.approx(cls_sum) == pytest.approx(total["delta_m3"]) == pytest.approx(1.6)
    assert all(r["reconciled_with_a2"] for r in rows if r["level"] in ("class", "total"))


def test_unclassified_change_requires_review():
    v2 = model("V2_Columns", col_status="NOT_IN_A2_REGISTER")
    vs = all_versions(V2_Columns=v2)
    rows = M.revision_impacts(M.build_packages(vs), fake_a2(vs))
    col = next(r for r in rows if r["id"] == "A3-WP-S00-COL-Z01" and r["comparison"] == "V1->V2_Columns")
    assert col["impact_type"] == "REVIEW"


def test_csv_text_is_deterministic_and_unix_newlines():
    rows = [{"a": 1, "b": None}, {"a": 2, "b": "x"}]
    t1, t2 = M.csv_text(rows, ["a", "b"]), M.csv_text(copy.deepcopy(rows), ["a", "b"])
    assert t1 == t2 == "a,b\n1,\n2,x\n"


# ---------------------------------------------------------------- integration (real inputs)
REAL = all(p.exists() for p in M.IFC.values()) and (M.A2_REPORTS / "A2_Input_Manifest.json").exists()
DELIVERABLES = ["A3_Element_Spatial_Register.csv", "A3_Work_Package_Register.csv",
                "A3_Element_to_Work_Package_Map.csv", "A3_Revision_Impact_Register.csv",
                "A3_Scheduling_Handover.json", "A3_Mapping_Validation.md"]


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory):
    if not REAL:
        pytest.skip("frozen IFC4 inputs or A2 reports not present")
    before = M.input_hash_table()
    a = tmp_path_factory.mktemp("run_a")
    b = tmp_path_factory.mktemp("run_b")
    ctx = M.build(a)
    M.build(b)
    return ctx, a, b, before


def test_real_all_checks_pass(two_runs):
    ctx = two_runs[0]
    failed = [c for c in ctx["checks"] if not c["passed"]]
    assert not failed, failed


def test_real_coverage_123_per_version_and_unique(two_runs):
    ctx = two_runs[0]
    for ver in M.VERSIONS:
        gids = [g for p in ctx["packages"][ver] for g in p["element_global_ids"]]
        assert len(gids) == len(set(gids)) == 123


def test_real_package_quantities_reconcile_with_a2(two_runs):
    ctx = two_runs[0]
    for ver in M.VERSIONS:
        for c in M.STRUCTURAL:
            s = sum(p["net_volume_m3"] for p in ctx["packages"][ver] if p["ifc_class"] == c)
            assert s == pytest.approx(ctx["a2"]["class_totals"][(ver, c)], abs=M.A2_CLASS_TOL)


def test_real_ids_stable_across_versions(two_runs):
    ctx = two_runs[0]
    ids = {v: sorted(p["work_package_id"] for p in ctx["packages"][v]) for v in M.VERSIONS}
    assert all(ids[v] == ids["V1"] for v in M.VERSIONS) and len(ids["V1"]) == 9


def test_real_output_is_deterministic(two_runs):
    _, a, b, _ = two_runs
    for name in DELIVERABLES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name
    ma = json.loads((a / "A3_Input_Manifest.json").read_text(encoding="utf-8"))
    mb = json.loads((b / "A3_Input_Manifest.json").read_text(encoding="utf-8"))
    assert ma["outputs"] == mb["outputs"]


def test_real_inputs_unchanged(two_runs):
    before = two_runs[3]
    assert M.input_hash_table() == before


def test_real_handover_separates_evidence_classes(two_runs):
    _, a, _, _ = two_runs
    doc = json.loads((a / "A3_Scheduling_Handover.json").read_text(encoding="utf-8"))
    assert set(doc["contract"]["evidence_classes"]) == {
        "VERIFIED_IFC_FACT", "DERIVED_GEOMETRY", "PROPOSED_GROUPING",
        "ENGINEERING_ASSUMPTION", "UNSUPPORTED_OR_MISSING"}
    wp = doc["versions"]["V1"]["work_packages"][0]
    for k in ("verified_ifc_facts", "derived_geometry", "proposed_grouping",
              "engineering_assumptions", "unsupported_or_missing"):
        assert k in wp
    assert wp["engineering_approval_status"] == "PROPOSED_NOT_APPROVED"
    assert wp["proposed_grouping"]["candidate_activity_categories"] == []
    assert all(a["status"] == "REQUIRES_ENGINEERING_APPROVAL" for a in doc["engineering_assumptions"])
    # no duration / cost / crew / rebar / formwork quantity fields anywhere in the contract
    keys = set()

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                keys.add(k.lower())
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(doc)
    for banned in ("duration", "cost", "crew", "rebar", "formwork_area", "curing"):
        assert not [k for k in keys if banned in k], banned
