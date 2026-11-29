"""S4 packaging: SHA-256 manifest, transfer ZIP and verification (standard library + optional specklepy token scan).

    python tools/s4_package.py manifest        # app modification record + S4_SHA256_Manifest.json + SHA256SUMS.txt
    python tools/s4_package.py zip             # _transfer/PMI_S4_Computational_IFC_20261129.zip, verified against the manifest
    python tools/s4_package.py verify [--zip <file>]
"""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

S4 = Path(__file__).resolve().parent.parent
PREFIX = "15_S4_Computational_IFC/"
ZIP = S4 / "_transfer" / "PMI_S4_Computational_IFC_20261129.zip"
MANIFEST, SUMS = "S4_SHA256_Manifest.json", "SHA256SUMS.txt"
BAD_PARTS = {"__pycache__", ".pytest_cache", ".venv", "venv", ".venv-speckle", ".git", "live"}
BAD_SUFFIX = {".pyc", ".rhl", ".tmp", ".bak", ".log~"}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def excluded(rel):
    parts = rel.split("/")
    n = parts[-1]
    return (rel.startswith("_transfer/") or any(p in BAD_PARTS for p in parts) or any(n.endswith(s) for s in BAD_SUFFIX)
            or n.startswith(".env") or n == "credentials.json" or n.startswith("~$"))


def files():
    for p in sorted(S4.rglob("*")):
        rel = p.relative_to(S4).as_posix()
        if p.is_file() and rel not in (MANIFEST, SUMS) and not excluded(rel):
            yield rel, p


def token_scan():
    try:
        from specklepy.api.credentials import get_default_account
        t = get_default_account().token
    except Exception:
        return {"run": False, "reason": "no local Speckle account / specklepy"}
    hits = [rel for rel, p in files() if t.encode() in p.read_bytes()]
    return {"run": True, "files_scanned": sum(1 for _ in files()), "token_hits": hits}


def manifest():
    sys.path.insert(0, str(S4 / "tools"))
    import s4_app_copy
    mods = s4_app_copy.status()
    (S4 / "app" / "S4_APP_MODIFICATIONS.json").write_text(json.dumps({
        "description": "State of every file copied from the frozen S2 demo / S1 modules, compared with the original hash.",
        "unchanged": sum(r["state_now"] == "UNCHANGED" for r in mods),
        "modified_in_s4": [r["copy"] for r in mods if r["state_now"] == "MODIFIED_IN_S4"],
        "missing": [r["copy"] for r in mods if r["state_now"] == "MISSING"],
        "files": mods}, indent=2) + "\n", encoding="utf-8")
    scan = token_scan()
    if scan.get("token_hits"):
        raise SystemExit(f"TOKEN FOUND in {scan['token_hits']}")
    rows = [{"path": rel, "size_bytes": p.stat().st_size, "sha256": sha(p.read_bytes())} for rel, p in files()]
    (S4 / MANIFEST).write_text(json.dumps({"package": "15_S4_Computational_IFC", "file_count": len(rows),
                                           "credential_scan": scan, "excludes": "caches, venvs, data/live, _transfer/, Rhino locks, .env",
                                           "files": rows}, indent=2) + "\n", encoding="utf-8")
    (S4 / SUMS).write_text("".join(f"{r['sha256']}  {r['path']}\n" for r in rows), encoding="utf-8")
    print(f"manifest: {len(rows)} files; credential scan: {scan}")


def check(m, actual):
    listed = {f["path"]: f for f in m["files"]}
    errs = [f"MISSING {k}" for k in listed if k not in actual]
    errs += [f"HASH_MISMATCH {k}" for k, f in listed.items() if k in actual and sha(actual[k]()) != f["sha256"]]
    errs += [f"UNLISTED {k}" for k in actual if k not in listed and k not in (MANIFEST, SUMS)]
    errs += [f"FORBIDDEN {k}" for k in actual if excluded(k)]
    return errs, len(listed)


def verify(zip_path=None):
    if zip_path:
        zf = zipfile.ZipFile(zip_path)
        names = [n for n in zf.namelist() if not n.endswith("/")]
        actual = {n[len(PREFIX):]: (lambda n=n: zf.read(n)) for n in names if n.startswith(PREFIX)}
        m = json.loads(zf.read(PREFIX + MANIFEST))
        errs, n = check(m, actual)
        errs += [f"OUTSIDE_PREFIX {x}" for x in names if not x.startswith(PREFIX)]
        where = f"ZIP {Path(zip_path).name}"
    else:
        m = json.loads((S4 / MANIFEST).read_text(encoding="utf-8"))
        actual = {rel: (lambda p=p: p.read_bytes()) for rel, p in
                  ((p.relative_to(S4).as_posix(), p) for p in S4.rglob("*") if p.is_file())
                  if not rel.startswith("_transfer/") and "__pycache__" not in rel}
        errs, n = check(m, actual)
        where = "folder"
    for e in errs:
        print(e)
    print(f"{where}: {n} manifest entries, {len(errs)} problems -> {'PASS' if not errs else 'FAIL'}")
    return not errs


def make_zip():
    ZIP.parent.mkdir(exist_ok=True)
    if ZIP.exists():
        ZIP.unlink()
    members = list(files()) + [(MANIFEST, S4 / MANIFEST), (SUMS, S4 / SUMS)]
    with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for rel, p in sorted(members):
            info = zipfile.ZipInfo(PREFIX + rel, date_time=(2026, 11, 29, 0, 0, 0))
            info.compress_type, info.create_system, info.external_attr = zipfile.ZIP_DEFLATED, 3, 0o644 << 16
            zf.writestr(info, p.read_bytes())
    ok = verify(ZIP)
    (ZIP.parent / (ZIP.name + ".sha256")).write_text(f"{sha(ZIP.read_bytes())}  {ZIP.name}\n", encoding="utf-8")
    print(ZIP, sha(ZIP.read_bytes()), ZIP.stat().st_size, "bytes")
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["manifest"]:
        manifest()
    elif a == ["zip"]:
        make_zip()
    elif a[:1] == ["verify"]:
        sys.exit(0 if verify(a[2] if a[1:2] == ["--zip"] else None) else 1)
    else:
        raise SystemExit(__doc__)
