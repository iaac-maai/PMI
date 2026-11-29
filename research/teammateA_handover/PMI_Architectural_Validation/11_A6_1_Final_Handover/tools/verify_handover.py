"""Verify the A6.1 handover (read-only apart from the A6 builder's own temporary file).

    python -I tools/verify_handover.py [--root <folder containing 01_.. 10_ folders>]

Default root: the transfer package next to this script if present, else the original research tree.
Checks
  1. every manifest file marked in_transfer_package exists under root with the recorded SHA-256;
  2. the A6 adapter rebuilds its five outputs byte-identically (in memory) from root;
  3. the candidate payload is NOT authorised for scheduling execution and export_for_scheduler refuses;
  4. the four canonical IFC4 files carry the registered SHA-256.
Exit code 0 only if all checks pass.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path)
    args = parser.parse_args(argv)
    manifest = json.loads((HERE / "Architectural_Handover_Manifest.json").read_text(encoding="utf-8"))
    default = HERE / "transfer_package" / "PMI_Architectural_Validation"
    if not default.exists():
        default = HERE / "PMI_Architectural_Validation"          # running inside the transfer package
    if not default.exists():
        default = HERE.parent
    root = (args.root or default).resolve()
    failures = []

    files = [f for f in manifest["files"] if f["in_transfer_package"]]
    for f in files:
        p = root / f["path"]
        if not p.exists() or sha(p) != f["sha256"]:
            failures.append(f"hash/missing: {f['path']}")
    print(f"[1] {len(files) - len([x for x in failures if x.startswith('hash')])}/{len(files)} packaged files verified under {root}")

    sys.path.insert(0, str(root / "10_A6_Integration_Adapter_Design" / "adapter"))
    import a6_adapter as ad
    import a6_build as build
    a6_manifest = json.loads((root / "10_A6_Integration_Adapter_Design/A6_Input_Manifest.json").read_text(encoding="utf-8"))
    outputs = build.build_outputs(root / "10_A6_Integration_Adapter_Design/inputs/scheduler_construction_run2")
    for name, data in outputs.items():
        if hashlib.sha256(data).hexdigest() != a6_manifest["outputs"][name]:
            failures.append(f"A6 rebuild differs: {name}")
    print(f"[2] A6 rebuild: {sum(hashlib.sha256(d).hexdigest() == a6_manifest['outputs'][n] for n, d in outputs.items())}/{len(outputs)} outputs byte-identical")

    payload = json.loads(outputs["A6_Candidate_Integration_Payload.json"])
    auth = payload["authorization"]
    ok = auth["status"] == "NOT_AUTHORIZED_FOR_SCHEDULING_EXECUTION" and auth["scheduling_execution_authorized"] is False
    try:
        ad.export_for_scheduler(payload)
        ok = False
    except ad.SchedulingNotAuthorized:
        pass
    if not ok:
        failures.append("payload authorization guard")
    print(f"[3] payload status {auth['status']}; export_for_scheduler refused: {ok}")

    register = list(csv.DictReader((HERE / "Canonical_IFC_Input_Register.csv").open(encoding="utf-8")))
    good = sum(sha(root / r["relative_path"]) == r["sha256"] for r in register)
    if good != len(register):
        failures.append("canonical IFC hash")
    print(f"[4] canonical IFC4: {good}/{len(register)} hashes match")

    print("RESULT:", "PASS" if not failures else "FAIL")
    for f in failures:
        print("  -", f)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
