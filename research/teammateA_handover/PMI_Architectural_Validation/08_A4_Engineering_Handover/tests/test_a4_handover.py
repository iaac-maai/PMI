"""Validation tests for the A4 engineering handover."""
import csv
import io
import json
import sys
from pathlib import Path

import pytest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import a4_handover as H  # noqa: E402

REAL = all(p.exists() for p in H.IFC.values()) and (H.A3 / "A3_Scheduling_Handover.json").exists()
pytestmark = pytest.mark.skipif(not REAL, reason="frozen inputs not present")


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    before = H.source_hashes()
    a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
    ctx = H.build(a)
    H.build(b)
    return ctx, a, b, before


def rows(path):
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))


# ------------------------------------------------------------------ Task 1
def test_v4_total_recomputed_from_ifc(runs):
    r = runs[0]["recon"]
    assert r["reconciled_v4_total"] == pytest.approx(286.944, abs=1e-6)


def test_all_sources_agree_for_every_version(runs):
    for row in runs[0]["recon"]["rows"]:
        vals = [row[k] for k in row if k != "version"]
        assert max(vals) - min(vals) < H.TOL, row


def test_brief_value_classified_as_transcription_error(runs):
    r = runs[0]["recon"]
    assert r["verdict"] == "REPORTING_TRANSCRIPTION_ERROR"
    assert r["brief_value_found_in"] == []
    assert r["difference"] == pytest.approx(0.6, abs=1e-6)
    assert r["hash_match"] is True


# ------------------------------------------------------------------ Task 2
def test_every_package_has_required_fields_or_document_join(runs):
    hr = runs[0]["handover_rows"]
    assert len(hr) == 36 * len(H.REQUIRED)
    assert not [r for r in hr if r["status"] == "MISSING"]


def test_package_totals_reconcile_with_ifc_elements(runs):
    t = runs[0]["totals"]
    assert len(t) == 36 and all(x["reconciled"] and x["all_elements_in_ifc"] for x in t)


def test_validator_detects_a_missing_field(runs):
    doc = json.loads(json.dumps(runs[0]["doc"]))
    del doc["versions"]["V2_Columns"]["work_packages"][0]["verified_ifc_facts"]["quantity_source"]
    hr, _ = H.validate_handover(doc, runs[0]["vols"])
    assert any(r["status"] == "MISSING" and r["field"] == "quantity_provenance" for r in hr)


def test_validator_detects_a_wrong_package_total(runs):
    doc = json.loads(json.dumps(runs[0]["doc"]))
    doc["versions"]["V4_Beams"]["work_packages"][0]["verified_ifc_facts"]["net_volume_m3"] += 0.6
    _, t = H.validate_handover(doc, runs[0]["vols"])
    assert sum(not x["reconciled"] for x in t) == 1


# ------------------------------------------------------------------ Task 3
def test_no_compatibility_class_claimed_without_contract(runs):
    _, a, _, _ = runs
    m = rows(a / "A4_Scheduler_Compatibility_Matrix.csv")
    assert m and all(r["compatibility_class"] == H.PENDING for r in m)
    assert all(r["scheduler_field"] == "" for r in m)
    man = json.loads((a / "A4_Handover_Manifest.json").read_text(encoding="utf-8"))
    assert all(man["compatibility_counts"][c] == 0 for c in H.ALLOWED_COMPAT)
    assert man["scheduler_search"]["result"] == "NOT_FOUND"
    assert man["compatibility_counts"][H.PENDING] == len(m)
    assert man["scheduler_search"]["reported_location"]["access_status"] == H.PENDING
    assert man["decision"]["Scheduler compatibility"] == H.PENDING


# ------------------------------------------------------------------ Task 4
def test_no_approval_is_granted(runs):
    _, a, _, _ = runs
    reg = rows(a / "A4_Engineering_Approval_Register.csv")
    ids = [r["id"] for r in reg]
    assert ids == ["EA-01", "EA-02", "EA-03", "EA-04", "EA-05",
                   "TX-01", "TX-02", "TX-03", "TX-04", "TX-05", "TX-06"]
    for r in reg:
        assert r["status"] == "PROPOSED_NOT_APPROVED"
        assert r["reviewer"] == r["decision"] == r["decision_date"] == r["decision_reference"] == ""


def test_taxonomy_extension_covers_requested_categories(runs):
    cats = {t[1] for t in H.TAXONOMY_EXTENSION}
    assert cats == {"formwork", "reinforcement", "inspection", "concreting", "curing", "stripping"}


# ------------------------------------------------------------------ Task 5
def test_teammate_b_handover_complete_and_consistent(runs):
    _, a, _, _ = runs
    tb = rows(a / "A4_Teammate_B_Quantity_Handover.csv")
    assert len(tb) == 36
    for v in H.VERSIONS:
        sel = [r for r in tb if r["version"] == v]
        assert len(sel) == 9 and sum(int(r["element_count"]) for r in sel) == 123
    v4 = sum(float(r["net_volume_m3"]) for r in tb if r["version"] == "V4_Beams")
    assert v4 == pytest.approx(286.944, abs=1e-6)
    for r in tb:
        assert r["formwork_quantity"].startswith("MISSING")
        assert r["reinforcement_quantity"].startswith("MISSING")
        assert r["teammate_b_check_status"] == "PENDING_REVIEW"
        if r["version"] != "V1":
            assert r["change_status"] in ("DIRECT", "INDIRECT_JOIN_GEOMETRY", "NONE")
            assert float(r["change_vs_v1_m3"]) == pytest.approx(
                float(r["net_volume_m3"]) - float(r["v1_net_volume_m3"]), abs=1e-6)


def test_no_invented_engineering_quantities(runs):
    _, a, _, _ = runs
    header = (a / "A4_Teammate_B_Quantity_Handover.csv").read_text(encoding="utf-8").splitlines()[0].lower()
    for banned in ("ratio", "kg", "area_m2", "productivity", "cost", "duration", "crew"):
        assert banned not in header


# ------------------------------------------------------------------ Task 6
def test_gate_not_passed_while_approvals_pending(runs):
    g = {x[0]: x[3] for x in runs[0]["gates"]}
    assert g["G1"] == g["G2"] == g["G3"] == "NOT_PASSED"
    assert g["G4"] == H.PENDING
    assert "PASSED" not in g.values()


# ------------------------------------------------------------------ preservation / determinism
def test_sources_unchanged(runs):
    assert H.source_hashes() == runs[3]
    assert runs[0]["manifest"]["sources_unchanged_after_run"] is True


def test_outputs_deterministic(runs):
    _, a, b, _ = runs
    for n in ("A4_Quantity_Reconciliation.md", "A4_Scheduler_Compatibility_Matrix.csv",
              "A4_Engineering_Approval_Register.csv", "A4_Teammate_B_Quantity_Handover.csv",
              "A4_Integration_Gates.md"):
        assert (a / n).read_bytes() == (b / n).read_bytes(), n
