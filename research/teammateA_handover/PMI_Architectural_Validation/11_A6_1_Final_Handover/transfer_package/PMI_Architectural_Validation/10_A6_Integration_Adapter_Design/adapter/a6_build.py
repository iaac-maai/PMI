"""A6 build: produce the adapter deliverables from read-only inputs.

    python -I adapter/a6_build.py

Writes only inside 10_A6_Integration_Adapter_Design/. Reads the A3-A5 evidence, the frozen IFC/RVT files,
the scheduler construction outputs captured during A5, the local scheduler clone's git objects (read-only)
and the local Revit journal (read-only). Never imports or runs the scheduler.
"""
import csv
import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
A6 = HERE.parent
ROOT = A6.parent
sys.path.insert(0, str(HERE))

import a6_adapter as ad                      # noqa: E402
import a6_repo_eol_audit as eol              # noqa: E402
import a6_revit_provenance as rvt            # noqa: E402

CLONE = ROOT.parent / "PMI ai"
JOURNAL = Path.home() / "AppData/Local/Autodesk/Revit/Autodesk Revit 2027/Journals/journal.0004.txt"
RUN1 = A6 / "inputs/scheduler_construction_run1"
RUN2 = A6 / "inputs/scheduler_construction_run2"
FROZEN_DIRS = ("01_Baseline_V1", "02_Revisions", "03_Reference_Quantities", "04_Documentation", "05_Rhino_Optional",
               "06_A2_IFC_Revision_Audit", "07_A3_Work_Package_Mapping", "08_A4_Engineering_Handover",
               "09_A5_Scheduler_Contract_Compatibility")
OUTPUTS = ("A6_Work_Package_Crosswalk.csv", "A6_Cross_Version_Identity_Register.csv", "A6_Engineering_Input_Template.csv",
           "A6_Unsupported_Field_Sidecar.json", "A6_Candidate_Integration_Payload.json")


def write_csv(path, rows, columns=None):
    columns = list(columns or rows[0].keys())
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("true" if v is True else "false" if v is False else v) for k, v in r.items()})


def frozen_snapshot():
    out = {}
    for d in FROZEN_DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                out[p.relative_to(ROOT).as_posix()] = ad.sha256_file(p)
    return out


def build_outputs(construction_root=RUN2):
    """Pure in-memory build; returns {filename: bytes}. Used by the CLI and by the determinism tests."""
    inputs = ad.Inputs(ROOT, construction_root)
    files = {}
    sidecar = ad.canonical_json(ad.build_sidecar(inputs)).encode("utf-8")
    files["A6_Unsupported_Field_Sidecar.json"] = sidecar
    payload = ad.build_payload(inputs, hashlib.sha256(sidecar).hexdigest())
    files["A6_Candidate_Integration_Payload.json"] = ad.canonical_json(payload).encode("utf-8")
    for name, rows, cols in (("A6_Work_Package_Crosswalk.csv", ad.build_crosswalk(inputs), None),
                             ("A6_Cross_Version_Identity_Register.csv", ad.build_identity_register(inputs), None),
                             ("A6_Engineering_Input_Template.csv", ad.build_template(inputs), ad.TEMPLATE_COLUMNS)):
        tmp = A6 / f".{name}.tmp"
        write_csv(tmp, rows, cols)
        files[name] = tmp.read_bytes()
        tmp.unlink()
    return files


def main():
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    before = frozen_snapshot()
    files = build_outputs()
    for name, data in files.items():
        (A6 / name).write_bytes(data)

    evidence = A6 / "evidence"
    evidence.mkdir(exist_ok=True)
    revit = {"files": rvt.file_evidence(ROOT), "journal": rvt.journal_evidence(JOURNAL)}
    (evidence / "A6_revit_provenance_evidence.json").write_text(ad.canonical_json(revit), encoding="utf-8")
    audit = eol.audit(CLONE)
    (evidence / "A6_repository_eol_audit.json").write_text(ad.canonical_json(audit), encoding="utf-8")
    write_csv(evidence / "A6_repository_eol_audit.csv", audit["entries"])

    after = frozen_snapshot()
    a3m = json.loads((ROOT / "07_A3_Work_Package_Mapping/A3_Input_Manifest.json").read_text(encoding="utf-8"))
    a4m = json.loads((ROOT / "08_A4_Engineering_Handover/A4_Handover_Manifest.json").read_text(encoding="utf-8"))
    a5p = json.loads((ROOT / "09_A5_Scheduler_Contract_Compatibility/A5_Repository_Provenance.json").read_text(encoding="utf-8"))
    manifest = {
        "stage": "PMI Teammate A - A6 controlled integration adapter design",
        "generated_utc": started,
        "adapter_version": ad.ADAPTER_VERSION,
        "python": platform.python_version(),
        "scheduler_reference": {"repository": "https://github.com/iaac-maai/PMI.git", "commit": audit["commit"],
                                "short": audit["commit"][:7], "status": ad.SCHEDULER_COMMIT_STATUS,
                                "scheduler_imported_or_executed_by_a6": False},
        "inputs": {
            "a3": {p.name: ad.sha256_file(p) for p in sorted((ROOT / "07_A3_Work_Package_Mapping").glob("A3_*"))},
            "a4": {p.name: ad.sha256_file(p) for p in sorted((ROOT / "08_A4_Engineering_Handover").glob("A4_*"))},
            "a5": {p.name: ad.sha256_file(p) for p in sorted((ROOT / "09_A5_Scheduler_Contract_Compatibility").glob("A5_*"))},
            "ifc": {v: {"path": r["path"], "sha256_a3": r["sha256"]} for v, r in a3m["inputs"]["ifc"].items()},
            "rvt": {v: {"path": r["path"], "sha256_a3": r["sha256"]} for v, r in a3m["inputs"]["rvt"].items()},
            "scheduler_construction_outputs": {
                "origin": "Produced in A5 by 09_A5_Scheduler_Contract_Compatibility/scripts/a5_construction_probe.py (run2) and an equivalent earlier A5 run (run1), Stage 5.2A builder at d05e284, project_id A5-PROBE. Reused unchanged; A6 does not run the scheduler.",
                "run1": {p.relative_to(A6).as_posix(): ad.sha256_file(p) for p in sorted(RUN1.rglob("*.json"))},
                "run2": {p.relative_to(A6).as_posix(): ad.sha256_file(p) for p in sorted(RUN2.rglob("*.json"))},
            },
            "revit_journal": {"path": str(JOURNAL), "sha256": ad.sha256_file(JOURNAL) if JOURNAL.exists() else None},
        },
        "frozen_references": {
            "a3_manifest_outputs": a3m.get("outputs", {}),
            "a4_manifest_outputs": a4m.get("outputs", {}),
            "a5_provenance_deliverables": a5p.get("deliverables", {}),
        },
        "frozen_snapshot_sha256": before,
        "frozen_snapshot_unchanged_during_build": before == after,
        "outputs": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
        "evidence": {p.relative_to(evidence).as_posix(): ad.sha256_file(p) for p in sorted(evidence.rglob("*")) if p.is_file()},
        "documents": {p.name: ad.sha256_file(p) for p in sorted(A6.glob("A6_*.md"))},
        "code": {p.relative_to(A6).as_posix(): ad.sha256_file(p) for p in sorted([*A6.glob("adapter/*.py"), *A6.glob("tests/*.py")])},
    }
    (A6 / "A6_Input_Manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"outputs": manifest["outputs"], "frozen_unchanged": before == after,
                      "frozen_files": len(before)}, indent=2))


if __name__ == "__main__":
    main()
