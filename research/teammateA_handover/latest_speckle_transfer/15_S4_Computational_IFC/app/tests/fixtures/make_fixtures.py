"""Generate SYNTHETIC test fixtures shaped like Agent 1's pmi-schedule/1 and pmi-ifc4d-viewer/1 outputs.

    <venv>/python -I -B tests/fixtures/make_fixtures.py        (run from app/)

FOR AUTOMATED UI/ADAPTER TESTS ONLY. NOT PMI ENGINE OUTPUT. Every identifier starts with "SYNTHETIC-", every date is
in 2099, every value is arbitrary, and each folder carries the SYNTHETIC_TEST_FIXTURE marker so the UI shows a red
"SYNTHETIC TEST FIXTURE" banner. Never copy these into data/schedules/.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
XW = HERE.parents[2] / "reports" / "S4_Identity_Crosswalk.csv"


def main():
    rows = list(csv.DictReader(XW.open(encoding="utf-8")))
    for v, shift in (("V1", 0), ("V2", 1)):
        gid = {r["pmi_element_id"]: r["ifc_global_id_computational"] for r in rows if r["version_label"] == v}
        sha = next(r["computational_ifc_sha256"] for r in rows if r["version_label"] == v)
        d = lambda day, hour: f"2099-01-{day + shift:02d}T{hour:02d}:00+01:00"
        acts = [
            # package-linked activity (no scalar GlobalId): many elements through the package
            ("SYNTHETIC-A1", "SYNTHETIC-FORM-COLS", "productive", None, "SYNTHETIC-PKG-COLS", d(5, 8), d(5, 16), True),
            ("SYNTHETIC-A2", "SYNTHETIC-CONC-C01", "productive", gid["C01"], "SYNTHETIC-PKG-COLS", d(6, 8), d(6, 12), True),
            ("SYNTHETIC-A3", "SYNTHETIC-HOLD-C01", "elapsed_hold", gid["C01"], "SYNTHETIC-PKG-COLS", d(6, 12), d(7, 12), False),
            ("SYNTHETIC-A5", "SYNTHETIC-FORM-B01", "productive", gid["B01"], "SYNTHETIC-PKG-B01", d(7, 12), d(8, 16), True),
            # activity linked to two elements only through viewer.json element_global_ids
            ("SYNTHETIC-A4", "SYNTHETIC-INSP-B02-B03", "inspection", None, None, d(8, 8), d(9, 10), False),
        ]
        schedule = {
            "contract_version": "pmi-schedule/1", "project_id": "SYNTHETIC-PROJECT", "model_version_id": f"SYNTHETIC-MV-{v}",
            "source_ifc_sha256": sha,
            "activities": [{"activity_id": a, "reference_id": ref, "ifc_global_id": g, "canonical_element_id": None,
                            "work_package_id": pk, "kind": kind,
                            "baseline": {"start": s, "finish": f, "late_start": s, "late_finish": f, "working_minutes": 60,
                                         "elapsed_minutes": 60, "cpm_critical": crit},
                            "optimized": {"start": s, "finish": f, "segments": [[s, f]], "working_minutes": 60, "elapsed_minutes": 60},
                            "input_state": "hypothetical_fixture", "approval_ids": ["SYNTHETIC-AP"],
                            "direct_reference_cost_eur": 1.0, "engineering_quantity": None, "evidence_ref": "SYNTHETIC", "selected_mode": None}
                           for a, ref, kind, g, pk, s, f, crit in acts],
            "work_packages": [{"id": "SYNTHETIC-PKG-COLS", "family": "COL", "global_ids": [gid[c] for c in ("C01", "C02", "C03", "C04")],
                               "activity_ids": ["SYNTHETIC-A1", "SYNTHETIC-A2", "SYNTHETIC-A3"]},
                              {"id": "SYNTHETIC-PKG-B01", "family": "BEAM", "global_ids": [gid["B01"]], "activity_ids": ["SYNTHETIC-A5"]}],
            "element_quantities": [], "dependencies": [],
            "cpm": {"critical_activity_ids": ["SYNTHETIC-A1", "SYNTHETIC-A2", "SYNTHETIC-A5"], "critical_edges": [], "makespan_minutes": 1000 + 100 * shift},
            "proof": {"status": "OPTIMAL", "schedule_scope": "complete_project", "project_makespan_minutes": 1000 + 100 * shift,
                      "lower_bound_minutes": 1000 + 100 * shift, "optimality_gap": 0.0},
            "internal_timestamp_validated": True,
            "cost": {"scope": "direct_reference_only", **({"currency": "EUR", "total_direct_reference_eur": 5.0} if v == "V1" else {})},
            "pending_approvals": [{"approval_id": "SYNTHETIC-AP", "status": "PENDING"}],
            "resource_input": {"SYNTHETIC-CREW": {"resource_id": "SYNTHETIC-CREW", "capacity": 2}},
            "resource_occupancy": [{"resource_id": "SYNTHETIC-CREW", "holder_id": "SYNTHETIC-A2", "occupancy_basis": "SYNTHETIC",
                                    "demand": 1, "unit": "SYNTHETIC-unit", "start": d(6, 8), "finish": d(6, 12)},
                                   {"resource_id": "SYNTHETIC-CREW", "holder_id": "SYNTHETIC-A5", "occupancy_basis": "SYNTHETIC",
                                    "demand": 1, "unit": "SYNTHETIC-unit", "start": d(7, 12), "finish": d(8, 16)}],
            "real_project_eligible": False,
        }
        viewer = {"contract_version": "pmi-ifc4d-viewer/1",
                  "activities_by_id": {"SYNTHETIC-A4": {"element_global_ids": [gid["B02"], gid["B03"]]}},
                  "activity_ids_by_element_global_id": {}}
        manifest = {"scheduling": {"calendar": {"timezone": "Europe/Paris"}}}
        out = HERE / "synthetic_schedules" / v
        out.mkdir(parents=True, exist_ok=True)
        (out / "schedule.json").write_text(json.dumps(schedule, indent=1) + "\n", encoding="utf-8")
        (out / "viewer.json").write_text(json.dumps(viewer, indent=1) + "\n", encoding="utf-8")
        (out / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        (out / "SYNTHETIC_TEST_FIXTURE").write_text("Automated-test fixture. NOT PMI engine output. Never use for demonstration.\n", encoding="utf-8")
    print("fixtures written to", HERE / "synthetic_schedules")


if __name__ == "__main__":
    main()
