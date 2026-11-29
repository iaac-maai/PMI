"""Verify the S3 handover against its SHA-256 manifest (standard library only; any Python >= 3.9).

    python tools/s3_verify.py                    # verify the unpacked folder (run from 14_S3_Integration_Handover/)
    python tools/s3_verify.py --zip <file.zip>   # verify every ZIP member against the manifest inside the ZIP
    python tools/s3_verify.py --restore-read-only  # after unzipping: re-apply the read-only flag to the frozen S1
                                                 # sources (ZIP extractors on Windows drop it; S1 tests check it)

Checks: every manifest entry present with the recorded SHA-256 and size; no unlisted files; no excluded
artefacts (credentials, .env, virtual environments, caches, Rhino lock files).
"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

S3 = Path(__file__).resolve().parent.parent
PREFIX = "14_S3_Integration_Handover/"
CONTROL = {"S3_SHA256_Manifest.json", "SHA256SUMS.txt"}
FORBIDDEN_PARTS = {"__pycache__", ".pytest_cache", ".venv", "venv", ".venv-speckle", ".git"}
FORBIDDEN_SUFFIXES = {".pyc", ".rhl"}


def forbidden(rel):
    parts = rel.split("/")
    name = parts[-1]
    return (any(p in FORBIDDEN_PARTS for p in parts) or any(name.endswith(s) for s in FORBIDDEN_SUFFIXES)
            or name.startswith(".env") or name == "credentials.json" or name.startswith("~$"))


def check(manifest, actual):
    """actual: {relpath: bytes-getter}"""
    errors = []
    listed = {f["path"]: f for f in manifest["files"]}
    for rel, f in listed.items():
        if rel not in actual:
            errors.append(f"MISSING {rel}")
            continue
        data = actual[rel]()
        if len(data) != f["size_bytes"] or hashlib.sha256(data).hexdigest() != f["sha256"]:
            errors.append(f"HASH_MISMATCH {rel}")
    for rel in actual:
        if rel not in listed and rel not in CONTROL:
            errors.append(f"UNLISTED {rel}")
        if forbidden(rel):
            errors.append(f"FORBIDDEN {rel}")
    return errors, len(listed)


def main():
    if sys.argv[1:2] == ["--zip"]:
        zf = zipfile.ZipFile(sys.argv[2])
        names = [n for n in zf.namelist() if not n.endswith("/")]
        bad_prefix = [n for n in names if not n.startswith(PREFIX)]
        actual = {n[len(PREFIX):]: (lambda n=n: zf.read(n)) for n in names if n.startswith(PREFIX)}
        manifest = json.loads(zf.read(PREFIX + "S3_SHA256_Manifest.json"))
        errors, n = check(manifest, actual)
        errors += [f"OUTSIDE_PREFIX {x}" for x in bad_prefix]
        where = f"ZIP {Path(sys.argv[2]).name}"
    else:
        manifest = json.loads((S3 / "S3_SHA256_Manifest.json").read_text(encoding="utf-8"))
        actual = {p.relative_to(S3).as_posix(): (lambda p=p: p.read_bytes())
                  for p in S3.rglob("*") if p.is_file() and not p.relative_to(S3).as_posix().startswith("_transfer/")
                  and "__pycache__" not in p.parts}
        errors, n = check(manifest, actual)
        where = "folder"
        # Content is what the hashes prove. The read-only attribute is not restored by every extractor
        # (Python zipfile never restores it); S1's frozen-source test checks it, so warn and say how to fix.
        restore = "--restore-read-only" in sys.argv[1:]
        for f in manifest["files"]:
            p = S3 / f["path"]
            if f.get("read_only") and p.exists() and p.stat().st_mode & 0o200:
                if restore:
                    p.chmod(p.stat().st_mode & ~0o222)
                    print(f"restored read-only: {f['path']}")
                else:
                    print(f"WARNING read-only attribute not set: {f['path']}  (run: python tools/s3_verify.py --restore-read-only)")
    for e in errors:
        print(e)
    print(f"{where}: {n} manifest entries, {len(errors)} problems -> {'PASS' if not errors else 'FAIL'}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
