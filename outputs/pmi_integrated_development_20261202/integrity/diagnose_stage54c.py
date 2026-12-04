"""Fingerprint the seven Stage 5.4c paths without changing the checkout."""

import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
TARGET = "research/implementation/stage5_4c"
SIBLING = "research/implementation/stage5_4d/README.md"
MANIFEST = ".claude/skills/pmi-regression-runner/scripts/integrity_manifest.json"
EXPECTED_BRANCH = "development/pmi-autonomous"
R0_PROVENANCE = {"round_trip.json", "scheduled.ifc", "viewer.json"}

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
advapi = ctypes.WinDLL("advapi32", use_last_error=True)
kernel.GetFileAttributesW.argtypes = [wintypes.LPCWSTR]
kernel.GetFileAttributesW.restype = wintypes.DWORD
kernel.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
kernel.CreateFileW.restype = wintypes.HANDLE
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.CloseHandle.restype = wintypes.BOOL
kernel.LocalFree.argtypes = [wintypes.HANDLE]
kernel.LocalFree.restype = wintypes.HANDLE
advapi.GetNamedSecurityInfoW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
    wintypes.LPVOID, wintypes.LPVOID, wintypes.LPVOID, wintypes.LPVOID,
    ctypes.POINTER(wintypes.LPVOID),
]
advapi.GetNamedSecurityInfoW.restype = wintypes.DWORD


def git(*args):
    return subprocess.check_output(["git", "--no-optional-locks", *args], cwd=ROOT)


def native_probe(path):
    attr = kernel.GetFileAttributesW(str(path))
    attributes = (
        {"value": attr, "is_reparse_point": bool(attr & 0x400)}
        if attr != 0xFFFFFFFF else {"error": ctypes.get_last_error()}
    )
    descriptor = wintypes.LPVOID()
    security_status = advapi.GetNamedSecurityInfoW(
        str(path), 1, 0x7, None, None, None, None, ctypes.byref(descriptor),
    )
    if descriptor.value:
        kernel.LocalFree(descriptor)
    modes = {"zero_access": 0, "read_attributes": 0x80, "generic_read": 0x80000000,
             "read_control": 0x20000}
    opens = {}
    for label, access in modes.items():
        handle = kernel.CreateFileW(str(path), access, 0x7, None, 3, 0x02000000, None)
        if handle == ctypes.c_void_p(-1).value:
            opens[label] = ctypes.get_last_error()
        else:
            opens[label] = 0
            kernel.CloseHandle(handle)
    return {"attributes": attributes, "owner_group_dacl_status": security_status,
            "open_status_with_full_sharing": opens}


def attempt(operation):
    try:
        return {"value": operation()}
    except OSError as exc:
        return {"errno": exc.errno, "winerror": getattr(exc, "winerror", None),
                "message": exc.strerror}


def source_hashes(repo_path):
    blob = git("cat-file", "blob", f"HEAD:{repo_path}")
    checkout_bytes = blob.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return sha256(blob).hexdigest(), sha256(checkout_bytes).hexdigest()


def main():
    branch = git("branch", "--show-current").decode().strip()
    if branch != EXPECTED_BRANCH:
        raise SystemExit(f"Run only on {EXPECTED_BRANCH}.")
    manifest_bytes = (ROOT / MANIFEST).read_bytes()
    targets = {key: value for key, value in json.loads(manifest_bytes)["files"].items()
               if key.startswith(f"{TARGET}/")}
    if len(targets) != 7:
        raise SystemExit("Expected exactly seven accepted Stage 5.4c paths.")
    records = []
    for name, expected in targets.items():
        path = ROOT / name
        blob_hash, crlf_hash = source_hashes(name)
        records.append({
            "path": name,
            "manifest_sha256": expected,
            "accepted_provenance_registry": path.name in R0_PROVENANCE,
            "head_git_object_sha256": blob_hash,
            "head_crlf_reconstruction_sha256": crlf_hash,
            "head_crlf_matches_manifest": crlf_hash == expected,
            "path_index_entry": git("ls-files", "--stage", "--", name).decode().strip(),
            "working_tree_stat": attempt(lambda: path.stat().st_size),
            "working_tree_sha256": attempt(lambda: sha256(path.read_bytes()).hexdigest()),
            "native": native_probe(path),
        })
    report = {
        "branch": branch,
        "head": git("rev-parse", "HEAD").decode().strip(),
        "manifest_sha256": sha256(manifest_bytes).hexdigest(),
        "core_autocrlf": git("config", "--show-origin", "--get", "core.autocrlf").decode().strip(),
        "directory": native_probe(ROOT / TARGET),
        "directory_listing": attempt(lambda: sorted(path.name for path in (ROOT / TARGET).iterdir())),
        "sibling_control": {"path": SIBLING, **native_probe(ROOT / SIBLING)},
        "files": records,
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
