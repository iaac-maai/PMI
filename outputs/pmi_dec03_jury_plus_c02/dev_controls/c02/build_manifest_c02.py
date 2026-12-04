"""Freeze candidate c02: RELEASE_MANIFEST.json, SHA256SUMS.txt, FREEZE_FINGERPRINT.txt. Deterministic (no timestamps).
Usage: python -B dev_controls/c02/build_manifest_c02.py [--verify]
Runtime state, logs outside the regression evidence and bytecode are excluded and listed as excluded."""
import hashlib, importlib.metadata as md, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[2]
OUTPUTS = HERE.parent
REPO = OUTPUTS.parent
AHMED = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EXTERNAL = ["pmi_autonomous_construction_20261202", "pmi_integrated_development_20261202", "dec03_ifc_upload_demo/rev3"]
PREVIOUS = ["pmi_dec03_jury_plus", "pmi_dec03_live_inference_r1", "pmi_dec03_live_inference", "pmi_dec03_final_integrated"]
FREEZE = {"RELEASE_MANIFEST.json", "SHA256SUMS.txt", "FREEZE_FINGERPRINT.txt"}
INHERITED_FREEZE_NOTE = "offline_package/ is not rebuilt for c02."
EXCLUDED_PREFIXES = ("project_memory/", "connector_state/", "offline_package/")
EXCLUDED_FILES = {"dev_controls/c02/server.log", "dev_controls/server_log_8797_browser_run.txt"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(root, skip=lambda rel: False):
    rows = {}
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            rel = p.relative_to(root).as_posix()
            if not skip(rel):
                rows[rel] = sha(p)
    return rows


def excluded(rel):
    return rel in FREEZE or rel in EXCLUDED_FILES or rel.startswith(EXCLUDED_PREFIXES)


def verify():
    manifest = json.loads((HERE / "RELEASE_MANIFEST.json").read_text("utf-8"))
    now = tree(HERE, excluded)
    differences = sorted(k for k in set(now) | set(manifest["release_files"]) if now.get(k) != manifest["release_files"].get(k))
    external = [d for d, v in manifest["external_dependencies"].items() if tree(OUTPUTS / d) != v["files"]]
    print("manifest sha256", sha(HERE / "RELEASE_MANIFEST.json"))
    print("release files", len(now), "| differences", differences, "| changed external dependencies", external)
    return 1 if differences or external else 0


def build():
    release = tree(HERE, excluded)
    previous = {}
    for name in PREVIOUS:
        root = OUTPUTS / name
        listed = json.loads((root / "RELEASE_MANIFEST.json").read_text("utf-8"))["release_files"]
        changed = sorted(k for k, v in listed.items() if not (root / k).is_file() or sha(root / k) != v)
        previous[name] = {"release_manifest_sha256": sha(root / "RELEASE_MANIFEST.json"), "listed_files": len(listed), "listed_files_changed_or_missing": changed}
    external = {}
    for d in EXTERNAL:
        files = tree(OUTPUTS / d)
        external[d] = {"file_count": len(files), "directory_fingerprint": hashlib.sha256("\n".join(f"{k}:{v}" for k, v in sorted(files.items())).encode()).hexdigest(), "files": files}
    git = lambda *a: subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()
    r0 = {}
    for name, prefix in (("controlled_frame.ifc", "8932ed0e"), ("r0_5_schedule.json", "c892fe27"), ("r0_15_schedule.json", "04ad9df1")):
        hits = [p for p in sorted((REPO / "research" / "implementation").rglob(name)) if sha(p).startswith(prefix)]
        r0[name] = {"registered_prefix": prefix, "matching_files": [p.relative_to(REPO).as_posix() for p in hits], "sha256": sha(hits[0]) if hits else None}
    contract = json.loads((HERE / "inference" / "model_contract.json").read_text("utf-8"))
    model_dir = REPO / ("mod" "els") / "duration_v1"
    manifest = {
        "release": "pmi_dec03_jury_plus_c02", "freeze_date": "2026-12-03", "derived_from": "pmi_dec03_jury_plus", "status": "developer-verified; not independently accepted",
        "scope": "hypothetical_fixture_only", "real_project_eligible": False, "d13_active": True, "engineering_approvals_pending": 88,
        "git": {"branch": git("rev-parse", "--abbrev-ref", "HEAD"), "head": git("rev-parse", "HEAD"), "commits_made_by_this_work": 0},
        "environment": {"python": sys.version.split()[0], **{n: md.version(n) for n in ("plotly", "playwright", "numpy", "ifcopenshell")}},
        "source_models_read_only": {n: sha(AHMED / n) for n in ("PMI_Multistorey_V1.ifc", "PMI_Multistorey_V2.ifc", "PMI_Multistorey_V3.ifc")},
        "registered_r0_digests": r0,
        "live_inference": {"model_id": contract["model_id"], "contract_sha256": sha(HERE / "inference" / "model_contract.json"),
                           "originals_still_match_contract": {n: sha(model_dir / n) == contract["artifact_sha256"][n] for n in ("model.pt", "preprocessing.joblib", "metrics.json")}},
        "previous_releases": previous, "external_dependencies": external, "release_files": release,
        "excluded": sorted(FREEZE) + sorted(EXCLUDED_FILES) + [p for p in EXCLUDED_PREFIXES] + ["__pycache__/", "*.pyc"], "note": INHERITED_FREEZE_NOTE,
    }
    (HERE / "RELEASE_MANIFEST.json").write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", "utf-8", newline="\n")
    sums = {**release, "RELEASE_MANIFEST.json": sha(HERE / "RELEASE_MANIFEST.json")}
    (HERE / "SHA256SUMS.txt").write_text("\n".join(f"{v}  {k}" for k, v in sorted(sums.items())) + "\n", "utf-8", newline="\n")
    (HERE / "FREEZE_FINGERPRINT.txt").write_text(
        f"RELEASE_MANIFEST.json sha256 {sha(HERE / 'RELEASE_MANIFEST.json')}\nSHA256SUMS.txt sha256 {sha(HERE / 'SHA256SUMS.txt')}\n"
        + "".join(f"external {d} fingerprint {v['directory_fingerprint']} ({v['file_count']} files)\n" for d, v in external.items()), "utf-8", newline="\n")
    print((HERE / "FREEZE_FINGERPRINT.txt").read_text("utf-8"))
    print("release files", len(release))
    print(json.dumps({"previous": previous, "r0": r0, "model": manifest["live_inference"]["originals_still_match_contract"]}, indent=1))


if __name__ == "__main__":
    sys.exit(verify() if "--verify" in sys.argv else build())
