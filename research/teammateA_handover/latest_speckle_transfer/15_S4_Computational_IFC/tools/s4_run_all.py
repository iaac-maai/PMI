"""Rebuild and re-verify all of S4 in order; logs go to reports/test_runs/.

    <venv>/python -I -B tools/s4_run_all.py [--express-python <python with ifcopenshell+pytest>]

Steps: build computational IFC (+ byte-reproducibility check in a temp folder), independent validation (+ EXPRESS),
face/contact register, diagrams, reports, S4 app tests (incl. headless-Edge self-tests), and read-only regression of the
frozen S1/S2 suites and the S3 manifest when the original PMI_Architectural_Validation tree is present.
"""
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
ROOT = S4.parent
LOGS = S4 / "reports" / "test_runs"
PY = sys.executable


def run(name, args, cwd):
    r = subprocess.run([PY, "-I", "-B", "-W", "ignore", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")
    (LOGS / f"{name}.log").write_text(f"$ python {' '.join(args)}   (cwd {Path(cwd).relative_to(ROOT).as_posix()})\nexit {r.returncode}\n\n{r.stdout}\n{r.stderr}", encoding="utf-8")
    tail = (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or [""])[-1]
    print(f"{'OK ' if r.returncode == 0 else 'FAIL'} {name}: {tail[:150]}")
    return r.returncode == 0


def main():
    LOGS.mkdir(parents=True, exist_ok=True)
    ok = {}
    ok["geometry_build"] = run("01_geometry_build", ["tools/s4_geometry.py", "build"], S4)
    tmp = Path(tempfile.mkdtemp())
    ok["geometry_rebuild_tmp"] = run("02_geometry_rebuild_tmp", ["tools/s4_geometry.py", "build", "--out", str(tmp)], S4)
    same = {v: hashlib.sha256((S4 / "ifc" / f"S4_{v}_computational_IFC4.ifc").read_bytes()).hexdigest() ==
            hashlib.sha256((tmp / f"S4_{v}_computational_IFC4.ifc").read_bytes()).hexdigest() for v in ("V1", "V2")}
    (LOGS / "02_geometry_reproducibility.json").write_text(json.dumps({"byte_identical": same}, indent=1), encoding="utf-8")
    ok["byte_reproducible"] = all(same.values())
    print("OK " if ok["byte_reproducible"] else "FAIL", "byte-reproducible:", same)
    args = ["tools/s4_validate.py"] + (sys.argv[1:3] if sys.argv[1:2] == ["--express-python"] else [])
    ok["validate"] = run("03_validate", args, S4)
    rep = json.loads((S4 / "reports" / "S4_Geometry_Validation_Report.json").read_text(encoding="utf-8"))
    must = ["nine_structural_elements", "classes_preserved", "two_storeys_preserved_with_globalids", "containment_preserved",
            "element_globalids_preserved", "spatial_globalids_preserved", "name_tag_preserved", "pset_PMI_Speckle_Source_identical",
            "material_C30_37_preserved", "units_preserved", "single_body_single_item_no_openings", "all_solids_closed_single_shell_oriented",
            "all_volumes_positive", "exactly_one_authored_volume_NetVolume_equals_body", "no_GrossVolume_quantity",
            "no_pset_property_named_as_quantity_basis", "original_gross_preserved_in_pset", "element_volumes_reconciled",
            "total_equals_expected", "grid_volume_equals_mesh_volume", "no_positive_volume_intersections",
            "union_preserved_no_gaps_no_additions"]
    gate = {v: {k: rep[v]["checks"][k] for k in must if rep[v]["checks"][k] is not True} for v in ("V1", "V2")}
    gate_ok = all(not g for g in gate.values()) and all(rep[v]["checks"]["schema_errors"] == 0 for v in ("V1", "V2"))
    if "express_rules" in rep:
        gate_ok &= rep["express_rules"].get("run") and all(x["issues"] == 0 for x in rep["express_rules"]["results"].values())
    ok["validation_gate"] = bool(gate_ok)
    print("OK " if gate_ok else "FAIL", "validation gate", gate)
    ok["faces"] = run("04_faces", ["tools/s4_faces.py"], S4)
    ok["diagrams"] = run("05_diagrams", ["tools/s4_diagrams.py"], S4)
    ok["reports"] = run("06_reports", ["tools/s4_reports.py"], S4)
    ok["app_tests"] = run("07_app_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"], S4 / "app")
    if (ROOT / "12_S1_Speckle_Interoperability").exists():
        ok["s1_frozen_regression"] = run("08_s1_frozen_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"], ROOT / "12_S1_Speckle_Interoperability")
        ok["s2_frozen_regression"] = run("09_s2_frozen_tests", ["-m", "unittest", "discover", "-s", "tests", "-v"], ROOT / "13_S2_Interactive_Demo")
        ok["s3_manifest"] = run("10_s3_verify", ["tools/s3_verify.py"], ROOT / "14_S3_Integration_Handover")
    (LOGS / "S4_run_all_summary.json").write_text(json.dumps(ok, indent=1) + "\n", encoding="utf-8")
    print("ALL PASS" if all(ok.values()) else "SOME FAILED", ok)
    sys.exit(0 if all(ok.values()) else 1)


if __name__ == "__main__":
    main()
