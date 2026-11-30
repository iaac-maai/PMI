"""S4 qualification, blocked execution entry point, and the accepted R0 reference route."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from pmi_core.adapters.s4_handoff import offline_identity
from pmi_core.construction.engineering_addendum import apply_addendum, document_digest
from pmi_core.construction.multistorey import qualify_multistorey
from pmi_core.construction.workbook_v5 import WORKBOOK_SHA256

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "docs/contracts/s4_source_registration.json"
BASE_REPORT_SHA256 = "20f74a9d766261223bd350d1ca8b36d49b532913d3280ad6f1de2b46c1826d96"
MANIFEST_SHA256 = "b321a33e82cc261f9f9aef3557e5208a85911cca4f511b7cb495dc4fc3bcbbde"
R0_CONFIG = ROOT / "research/implementation/stage5_4b_integration/r0_config.json"
R0_CONFIG_SHA256 = "ccd802ec6c28f3062cc548193bdad4cb0cadd93cd0552340bce0dc9cb2bdb46c"
D13_ACTIVE = True


def _read(path, expected=None):
    data = Path(path).read_bytes()
    if expected is not None and sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected input digest: {Path(path).name}")
    return json.loads(data)


def _check_script(relative):
    result = subprocess.run([sys.executable, "-B", "-I", str(ROOT / relative)], cwd=ROOT,
                            capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return {"passed": result.returncode == 0, "exit_code": result.returncode,
            "evidence": (result.stdout + result.stderr).strip()}


def integrity_evidence():
    scripts = ".claude/skills/"
    manifest = ROOT / (scripts + "pmi-regression-runner/scripts/integrity_manifest.json")
    actual = sha256(manifest.read_bytes()).hexdigest()
    integrity = _check_script(scripts + "pmi-regression-runner/scripts/check_integrity.py")
    integrity["manifest_sha256"] = actual
    integrity["passed"] = integrity["passed"] and actual == MANIFEST_SHA256
    return {"integrity": integrity,
            "provenance": _check_script(scripts + "pmi-provenance-check/scripts/check_registered_hashes.py")}


def _joints(candidate):
    rows = candidate["intake"].get("joint_preparation", {}).get("interfaces", [])
    return [{**row, "surface_ref": row["interface_id"]} for row in rows]


def prepare_preflight(version, *, base_path, workbook_path, addendum_path=None):
    """Build source-bound, untimed package and gate evidence from the accepted v5 candidates."""
    if version not in ("V1", "V2"):
        raise ValueError("Expected V1 or V2")
    registry = _read(REGISTRY)["sources"]
    base = _read(base_path, BASE_REPORT_SHA256)
    if (sha256(Path(workbook_path).read_bytes()).hexdigest() != WORKBOOK_SHA256
            or base["workbook_sha256"] != WORKBOOK_SHA256):
        raise ValueError("Expected the pinned v5 workbook")
    hashes = {label: info["sha256"] for label, info in registry.items()}
    bindings = {}
    for label, item in sorted(base["candidates"].items()):
        config = item["configuration"]
        section = config["versions"][label]
        if section["source_sha256"] != hashes[label]:
            raise ValueError(f"Candidate and B6 registration disagree: {label}")
        bindings[label] = {"source_sha256": hashes[label], "element_global_ids": sorted(section["elements"])}
    registration = registry[version]
    source = ROOT / registration["path"]
    if sha256(source.read_bytes()).hexdigest() != hashes[version]:
        raise ValueError("Registered IFC source digest mismatch")
    crosswalk = source.parent.parent / "reports/S4_Identity_Crosswalk.csv"
    identities = offline_identity(crosswalk.read_bytes(), bindings)

    original = base["candidates"][version]
    candidate = original
    changes = []
    addendum_sha = None
    if addendum_path is not None:
        overlay = apply_addendum(base, _read(addendum_path))
        if version not in overlay["candidates"]:
            raise ValueError("The addendum does not cover this version")
        candidate = overlay["candidates"][version]
        addendum_sha = overlay["addendum_sha256"]
        changes = [row for row in overlay["changes"] if row["version"] == version]
    input_doc = candidate["configuration"]
    joints = _joints(candidate)
    qualification = qualify_multistorey(
        source, input_doc, version, joint_preparation=joints,
        required_interface_ids=[j["interface_id"] for j in _joints(original)])
    evidence = integrity_evidence()
    return readiness_report(version, candidate, qualification, identities, evidence,
                            base_candidate_sha256=document_digest(original["configuration"]),
                            addendum_sha256=addendum_sha, changes=changes)


def readiness_report(version, candidate, qualification, identities, evidence, *,
                     base_candidate_sha256, addendum_sha256=None, changes=()):
    intake = candidate["intake"]
    addendum = intake.get("accepted_addendum_inputs", {})
    link_rows = intake.get("dependency_candidates", [])
    links_missing = [dict(predecessor=row["predecessor_global_id"], predecessor_event=row["predecessor_event"],
                          successor=row["successor_global_id"], successor_event=row["successor_event"])
                     for row in link_rows if row.get("confirmed_declaration") is None]
    core = qualification.get("blockers", ())
    validation = qualification.get("validation_issues", ())
    joints = qualification.get("joint_preparation", {})
    missing_operating = {"curing_conditions", "release_criterion", "supply", "staged_supply"} - addendum.keys()
    if addendum.get("supply", {}).get("value", {}).get("state") == "MISSING":
        missing_operating.add("supply")
    gates = {
        "source_registration": "pass",
        "geometry_qualification": "pass" if qualification.get("storeys") else "blocked",
        "engineering_addendum": "pass" if addendum_sha256 and not missing_operating and not core and not validation else "blocked",
        "core_readiness": "pass" if not core and not validation else "blocked",
        "joint_preparation": "pass" if joints and not joints["issues"] else "blocked",
        "dependency_confirmation": "pass" if link_rows and not links_missing else "blocked",
        "catalogue_compatibility": "pass" if candidate["configuration"].get("concrete_specification")
        and qualification.get("qualification_passed") and not any(
            b["code"] in ("CATALOGUE_NOT_SELECTED", "CONCRETE_FIELD_MISSING", "CONCRETE_SPECIFICATION_MISSING")
            for b in core) else "blocked",
        "resource_feasibility": "unverified",
        "phase2_acceptance": "unverified",
        "estimation_and_ifc4d_adapter": "blocked",
        "output_conformance": "unverified",
        "integrity": "pass" if evidence["integrity"]["passed"] else "blocked",
        "provenance": "pass" if evidence["provenance"]["passed"] else "blocked",
        "d13_authorization": "blocked" if D13_ACTIVE else "unverified",
    }
    return {
        "contract_version": "pmi-s4-execution-preflight/1", "version": version, "gates": gates,
        "execution_authorized": False, "real_project_eligible": False, "approval_state": "ALL_PENDING",
        "source_sha256": qualification.get("source_sha256"), "workbook_sha256": WORKBOOK_SHA256,
        "base_candidate_sha256": base_candidate_sha256, "addendum_sha256": addendum_sha256,
        "core_diagnostic_count": len(core), "missing_operating_fields": sorted(missing_operating),
        "unconfirmed_links": links_missing, "qualification": qualification,
        "identity": identities, "integrity_and_provenance": evidence, "addendum_changes": list(changes),
        "software_blockers": ["S4_ESTIMATION_INPUT_ADAPTER_REQUIRED", "S4_CPM_AND_CP_SAT_HANDOVER_REQUIRED",
                              "S4_IFC4D_ADMISSION_REQUIRED", "INDEPENDENT_PHASE2_ACCEPTANCE_REQUIRED"],
    }


def execute_s4():
    """Keep the actual nine-element engine path disabled pending separate lead authorization."""
    if D13_ACTIVE:
        raise ValueError("D13_ACTIVE: actual nine-element estimation and scheduling are unauthorized")
    raise ValueError("S4_EXECUTION_ADAPTERS_PENDING: verified estimation and IFC4D handoffs are required")


def run_reference(*, output, ifc_python, planning_python):
    """Exercise the established three-element path, including existing IFC4D export."""
    from pmi_core.application import run_controlled_pipeline

    config = _read(R0_CONFIG, R0_CONFIG_SHA256)
    return run_controlled_pipeline(config, output=output, root=ROOT, ifc_python=ifc_python,
                                   planning_python=planning_python, tick=5, ifc4d=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parsers = parser.add_subparsers(dest="mode", required=True)
    for mode in ("preflight", "execute"):
        branch = parsers.add_parser(mode)
        branch.add_argument("--version", required=True, choices=("V1", "V2"))
        for flag in ("base", "workbook", "output"):
            branch.add_argument(f"--{flag}", type=Path, required=True)
        branch.add_argument("--addendum", type=Path)
    reference = parsers.add_parser("reference")
    for flag in ("output", "ifc-python", "planning-python"):
        reference.add_argument(f"--{flag}", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.mode == "execute":
            execute_s4()
        elif args.mode == "reference":
            run_reference(output=args.output, ifc_python=args.ifc_python, planning_python=args.planning_python)
        else:
            report = prepare_preflight(args.version, base_path=args.base, workbook_path=args.workbook,
                                       addendum_path=args.addendum)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
                stream.write("\n")
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
