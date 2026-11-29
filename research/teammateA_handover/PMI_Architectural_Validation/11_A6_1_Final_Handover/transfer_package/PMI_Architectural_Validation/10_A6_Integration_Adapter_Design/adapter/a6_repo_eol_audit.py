"""A6 Task 2 - classify recorded SHA-256 values in the scheduler repository against committed bytes.

Read-only: uses `git cat-file` on the local clone. No checkout, no working-tree access, no config change.

Classes
  EXACT_BYTES_IN_GIT_OBJECT        recorded hash == SHA-256 of the committed blob bytes
  EXACT_BYTES_AFTER_CRLF_CHECKOUT  recorded hash == SHA-256 of the blob with LF->CRLF applied, which is what
                                   git produces on checkout with core.autocrlf=true (blob has no CR). Exact
                                   bytes are reproducible by that transformation but are not stored in git.
  NORMALIZED_CONTENT_ONLY          matches only after removing all CR from both sides (content equivalence)
  NO_MATCH
"""
import hashlib
import json
import subprocess
from pathlib import PurePosixPath

COMMIT = "d05e284b2bcdb61dd0dd455c0925d20fe1288504"
REFERENCES = "research/validation/stage5_4a_independent_verification"


def _blob(clone, path):
    return subprocess.run(["git", "-C", str(clone), "cat-file", "-p", f"{COMMIT}:{path}"],
                          capture_output=True, check=True).stdout


def _json(clone, path):
    return json.loads(_blob(clone, path).decode("utf-8-sig"))


def recorded_entries(clone):
    """Every (manifest, path, recorded sha256) that the Stage 5.4B tests check."""
    rows = []
    manifest = f"{REFERENCES}/deliverable_manifest.json"
    for e in _json(clone, manifest)["files"]:
        rows.append((manifest, f"{REFERENCES}/{e['path']}", e["sha256"]))
    c01 = f"{REFERENCES}/corrections/C01_column_reservation_coverage/correction_manifest.json"
    data = _json(clone, c01)
    for group in ("corrected", "historical_preserved"):
        for record in data[group].values():
            rows.append((c01, f"{REFERENCES}/{record['path']}", record["sha256"]))
    ref = "research/planning/stage5_4_preparation/reference_calculation.json"
    src = _json(clone, ref)["_meta"]["sources"]
    rows.append((ref, src["agent1_fixture"], src["agent1_fixture_sha256"]))
    return rows


def classify(blob, recorded):
    h = lambda b: hashlib.sha256(b).hexdigest()
    has_cr = b"\r" in blob
    crlf = blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if h(blob) == recorded:
        return "EXACT_BYTES_IN_GIT_OBJECT", has_cr
    if not has_cr and h(crlf) == recorded:
        return "EXACT_BYTES_AFTER_CRLF_CHECKOUT", has_cr
    if h(blob.replace(b"\r", b"")) == recorded or h(crlf) == recorded:
        return "NORMALIZED_CONTENT_ONLY", has_cr
    return "NO_MATCH", has_cr


def audit(clone):
    gitattributes = subprocess.run(["git", "-C", str(clone), "cat-file", "-e", f"{COMMIT}:.gitattributes"],
                                   capture_output=True).returncode == 0
    full = subprocess.run(["git", "-C", str(clone), "rev-parse", COMMIT], capture_output=True, text=True,
                          check=True).stdout.strip()
    results = []
    for manifest, path, recorded in recorded_entries(clone):
        blob = _blob(clone, path)
        cls, has_cr = classify(blob, recorded)
        results.append({"manifest": manifest, "path": path, "recorded_sha256": recorded,
                        "git_blob_sha256": hashlib.sha256(blob).hexdigest(),
                        "git_blob_contains_cr": has_cr, "classification": cls,
                        "suffix": PurePosixPath(path).suffix})
    unique = {r["path"]: r for r in results}
    return {"commit": full, "gitattributes_present": gitattributes, "entries": results,
            "unique_paths": len(unique)}
