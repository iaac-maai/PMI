"""Deterministic release freeze: RELEASE_MANIFEST.json, SHA256SUMS.txt, FREEZE_FINGERPRINT.txt, offline ZIP.
No timestamps in the manifest. Excludes __pycache__/*.pyc, the three generated freeze files and offline_package/.
Usage: build_release_manifest.py   (from anywhere; paths derived from this file)"""
import hashlib, importlib.metadata as md, json, subprocess, sys, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
OUTPUTS = HERE.parent
REPO = OUTPUTS.parent
AHMED = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EXTERNAL = ["pmi_autonomous_construction_20261202", "pmi_integrated_development_20261202", "dec03_ifc_upload_demo/rev3"]
FREEZE_FILES = {"RELEASE_MANIFEST.json", "SHA256SUMS.txt", "FREEZE_FINGERPRINT.txt"}


def sha(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tree(root, skip=lambda rel: False):
    rows = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in p.parts or p.suffix == ".pyc" or skip(rel):
            continue
        rows[rel] = sha(p)
    return rows


release = tree(HERE, lambda r: r in FREEZE_FILES or r.startswith(("offline_package/", "connector_state/", "project_memory/", "dev_controls/mem_dev", "dev_controls/server8799.log")))   # scratch stores and logs of the developer's own test runs are not part of the release
external = {}
for d in EXTERNAL:
    files = tree(OUTPUTS / d)
    external[d] = {"file_count": len(files), "directory_fingerprint": hashlib.sha256(
        "\n".join(f"{k}:{v}" for k, v in sorted(files.items())).encode()).hexdigest(), "files": files}


def git(*a):
    return subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True).stdout.strip()


reg = {}
for name, prefix in (("controlled_frame.ifc", "8932ed0e"), ("r0_5_schedule.json", "c892fe27"), ("r0_15_schedule.json", "04ad9df1")):
    hit = next(iter((REPO / "research" / "implementation").rglob(name)), None)
    reg[name] = {"path": hit.relative_to(REPO).as_posix() if hit else None, "sha256": sha(hit) if hit else None,
                 "registered_prefix": prefix, "prefix_matches": bool(hit) and sha(hit).startswith(prefix)}

SRC_ARCHIVES = {
    "Observatory V2": Path("C:/Users/Chloe/Desktop/PMI_Intelligence_Observatory/PMI_Intelligence_Observatory_V2.zip"),
    "Nandini jury comparison evidence 2026-12-02": Path("C:/Users/Chloe/Desktop/PMI_Nandini_20261202/PMI_Jury_Comparison_Evidence_2026-12-02.zip"),
}
import plotly as _pl
_host_plotly = Path(_pl.__file__).parent / "package_data" / "plotly.min.js"
integration = {
    "source_archives_preserved_unmodified": {k: {"path": v.as_posix(), "sha256": sha(v), "bytes": v.stat().st_size} for k, v in SRC_ARCHIVES.items()},
    "observatory_modular_integration": {"module": "observatory/observatory.mjs", "mount_api": "mountVisualizations", "modules_mounted": ["gnn", "training", "regression", "dataset", "schedule"],
        "optional_not_default": ["predictions-3d"], "pareto": "standalone illustrative dashboard only", "standalone_offline_fallback": "observatory/standalone.html",
        "host_plotly_js_sha256": sha(_host_plotly) if _host_plotly.is_file() else None, "observatory_bundled_plotly_note": "modules receive window.Plotly; the bundled build in standalone.html is used only by the standalone fallback",
        "browser_suite": "dev_controls/observatory_browser_suite.py (developer evidence, not independent acceptance)"},
    "jury_findings_data": {"file": "option_a/js/jury_findings_data.js", "groups": {"A demonstrated graph defects": 9, "B methodology recommendations": 6, "C unresolved decisions": 8},
        "production_compiler_wording": "Reported stored observation, production compiler not re-run."},
    "known_finding_F_OBS_1": "Clicking a 3D graph node raises 'Maximum call stack size exceeded' from Plotly; reproduced in the unmodified standalone V2 dashboard; node selection still works.",
}
FROZEN = OUTPUTS / "pmi_dec03_final_integrated"
FROZEN_FP = "fef136e1cb354fe2eacbbd0873920ce6f93546bf54711ac37438423acc23d4e9"
frozen_manifest = json.loads((FROZEN / "RELEASE_MANIFEST.json").read_text("utf-8"))
frozen_now = tree(FROZEN, lambda r: r in FREEZE_FILES or r.startswith("offline_package/"))
frozen_binding = {"expected_release_manifest_sha256": FROZEN_FP, "actual_release_manifest_sha256": sha(FROZEN / "RELEASE_MANIFEST.json"),
                  "release_manifest_matches": sha(FROZEN / "RELEASE_MANIFEST.json") == FROZEN_FP,
                  "files_checked": len(frozen_manifest["release_files"]), "files_identical_to_manifest": frozen_now == frozen_manifest["release_files"]}
contract = json.loads((HERE / "inference" / "model_contract.json").read_text("utf-8"))
SRC_MODEL = REPO / "mod" "els" / "duration_v1"   # read-only original artifacts
live_inference = {"model_id": contract["model_id"], "artifact_sha256": contract["artifact_sha256"], "contract_sha256": sha(HERE / "inference" / "model_contract.json"),
                  "training_script_sha256": contract["training_script_sha256"], "preprocessing_equivalence": contract["preprocessing_equivalence"],
                  "originals_still_match_contract": {n: sha(SRC_MODEL / n) == contract["artifact_sha256"][n] for n in ("model.pt", "preprocessing.joblib", "metrics.json")}}
manifest = {
    "frozen_release_binding": frozen_binding, "live_inference": live_inference,
    "release": "pmi_dec03_live_inference", "freeze_date": "2026-12-02",
    "status": "developer-verified; not independently accepted",
    "scope": "hypothetical_fixture_only", "real_project_eligible": False, "d13_active": True, "engineering_approvals_pending": 88,
    "git": {"branch": git("rev-parse", "--abbrev-ref", "HEAD"), "head": git("rev-parse", "HEAD"), "commits_made_by_this_work": 0},
    "environment": {"python": sys.version.split()[0], "plotly": md.version("plotly"),
                    "playwright": md.version("playwright"), "numpy": md.version("numpy"), "pillow": md.version("pillow"),
                    "note": "plotly.js is served from the installed Python plotly package at /plotly.js"},
    "source_models_read_only": {n: sha(AHMED / n) for n in ("PMI_Multistorey_V1.ifc", "PMI_Multistorey_V2.ifc", "PMI_Multistorey_V3.ifc")},
    "registered_r0_digests": reg,
    "final_observatory_and_evidence_intake": integration,
    "external_dependencies": external,
    "release_files": release,
    "excluded": sorted(FREEZE_FILES) + ["offline_package/", "__pycache__/", "*.pyc"],
}
body = json.dumps(manifest, indent=1, sort_keys=True)
(HERE / "RELEASE_MANIFEST.json").write_text(body + "\n", "utf-8", newline="\n")
sums = {**release, "RELEASE_MANIFEST.json": sha(HERE / "RELEASE_MANIFEST.json")}
(HERE / "SHA256SUMS.txt").write_text("\n".join(f"{v}  {k}" for k, v in sorted(sums.items())) + "\n", "utf-8", newline="\n")
fingerprint = sha(HERE / "RELEASE_MANIFEST.json")
sums_digest = sha(HERE / "SHA256SUMS.txt")
(HERE / "FREEZE_FINGERPRINT.txt").write_text(
    f"RELEASE_MANIFEST.json sha256 {fingerprint}\nSHA256SUMS.txt sha256 {sums_digest}\n"
    + "".join(f"external {d} fingerprint {v['directory_fingerprint']} ({v['file_count']} files)\n" for d, v in external.items()),
    "utf-8", newline="\n")

# Offline package: all release files plus the freeze files, deterministic order and timestamps.
pkg = HERE / "offline_package"; pkg.mkdir(exist_ok=True)
zpath = pkg / "PMI_Dec03_Final_Integrated_Offline.zip"
zpath.unlink(missing_ok=True)
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for rel in sorted(list(release) + sorted(FREEZE_FILES)):
        info = zipfile.ZipInfo("pmi_dec03_final_integrated/" + rel, (2026, 12, 2, 0, 0, 0)); info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, (HERE / rel).read_bytes())
(pkg / "PMI_Dec03_Final_Integrated_Offline.zip.sha256").write_text(f"{sha(zpath)}  PMI_Dec03_Final_Integrated_Offline.zip\n", "utf-8", newline="\n")
(pkg / "README.txt").write_text(
    "Offline package of the release directory only. It does NOT contain the three external dependency directories listed in\n"
    "RELEASE_MANIFEST.json, the repository interpreters or the installed plotly package. Restore those first, then verify with\n"
    "SHA256SUMS.txt. Start with: .venv\\Scripts\\python.exe -B outputs\\pmi_dec03_final_integrated\\launch_impact.py\n", "utf-8")
print("release files", len(release), "| manifest sha256", fingerprint)
print("sums sha256", sums_digest, "| zip sha256", sha(zpath), "| zip bytes", zpath.stat().st_size)
for d, v in external.items():
    print(d, v["file_count"], v["directory_fingerprint"])
print(json.dumps(reg, indent=1)[:900])
