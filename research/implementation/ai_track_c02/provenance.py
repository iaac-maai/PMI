"""AI track Phase A, corrective candidate C02: provenance bindings (finding P2).

A run is bound, at creation, to the protocol, ERRATA_C01, the full implementation (every .py file
in this folder, tests included), the environment, the experiment configuration and the generator
and split definitions. Every stage re-derives these values from the live files and refuses to run
on any difference. Hashes of text files use LF-normalised bytes (ER02); binary artefacts use raw bytes.

This module imports no PMI production code and does not import torch (the supervisor uses it).
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROTOCOL_ID = "PMI-AI-PhaseA-resource-wait-v1"
CANDIDATE_ID = "PMI-AI-PhaseA-C02"
ORIGINAL_PROTOCOL_FP = "fb8da0e3de7422a91fa43cc479a5120aa773b87e4b1f3200e8e7ab8359bb124a"
ERRATA_FILE = "ERRATA_C01.md"


def compact(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def sha256_obj(obj) -> str:
    return hashlib.sha256(compact(obj).encode("utf-8")).hexdigest()


def sha256_lf(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read().replace(b"\r\n", b"\n")).hexdigest()


def sha256_raw(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def py_inventory(root: str = HERE) -> dict:
    """{relative posix path: LF sha256} over every .py file below root (no __pycache__)."""
    out = {}
    for dp, dn, fn in os.walk(root):
        dn[:] = sorted(d for d in dn if d != "__pycache__")
        for f in sorted(fn):
            if f.endswith(".py"):
                p = os.path.join(dp, f)
                out[os.path.relpath(p, root).replace("\\", "/")] = sha256_lf(p)
    return out


def implementation_fp(root: str = HERE) -> str:
    """Candidate fingerprint: sha256 of compact JSON {relpath: sha256} over all .py files."""
    return sha256_obj(py_inventory(root))


def protocol_fp(root: str = HERE) -> str:
    return sha256_lf(os.path.join(root, "PROTOCOL.md"))


def errata_fp(root: str = HERE) -> str:
    path = os.path.join(root, ERRATA_FILE)
    if not os.path.exists(path):
        raise FileNotFoundError(f"{ERRATA_FILE} missing")
    return sha256_lf(path)


def _dist_version(*names):
    from importlib import metadata
    for n in names:
        try:
            return metadata.version(n)
        except metadata.PackageNotFoundError:
            continue
    return None


def environment() -> dict:
    """Interpreter and dependency versions from installed metadata (no heavy imports)."""
    return {
        "python": sys.version.split()[0], "implementation": platform.python_implementation(),
        "platform": platform.system(), "machine": platform.machine(),
        "torch": _dist_version("torch"), "torch_geometric": _dist_version("torch_geometric", "torch-geometric"),
        "scikit_learn": _dist_version("scikit-learn", "scikit_learn"), "numpy": _dist_version("numpy"),
        "psutil": _dist_version("psutil"),
    }


def environment_fp() -> str:
    return sha256_obj(environment())


def generator_definition() -> dict:
    sys.path.insert(0, HERE)
    import generator as G
    return {"K": G.K, "MASTER_SEED": G.MASTER_SEED, "SMOKE_SEED": G.SMOKE_SEED,
            "N_BASE_PER_FAMILY": G.N_BASE_PER_FAMILY, "VARIANTS": list(G.VARIANTS),
            "FAMILIES": G.FAMILIES, "SPLITS": {k: list(v) for k, v in G.SPLITS.items()},
            "FRAME_ROLES": [list(map(str, r)) for r in G.FRAME_ROLES]}


def generator_fp() -> str:
    return sha256_obj(generator_definition())


def make_binding(cfg: dict, mode: str, run_id: str, created: float, root: str = HERE) -> dict:
    return {
        "kind": "PMI-AI-PhaseA-C02-run-binding", "protocol_id": PROTOCOL_ID, "candidate_id": CANDIDATE_ID,
        "scope": "hypothetical_fixture_only", "real_project_eligible": False,
        "mode": mode, "run_id": run_id, "created_epoch": created,
        "protocol_fp": protocol_fp(root), "errata_fp": errata_fp(root),
        "implementation_fp": implementation_fp(root), "implementation_inventory": py_inventory(root),
        "environment": environment(), "environment_fp": environment_fp(),
        "config": cfg, "config_fp": sha256_obj(cfg),
        "generator_fp": generator_fp(), "seeds": list(cfg["seeds"]), "data_master_seed": cfg["seed"],
    }


def verify_binding(binding: dict, root: str = HERE) -> list:
    """Return the list of problems between a stored binding and the live state (empty = OK)."""
    problems = []
    if binding.get("kind") != "PMI-AI-PhaseA-C02-run-binding":
        return ["binding kind missing or wrong"]
    live = {"protocol_fp": protocol_fp, "implementation_fp": implementation_fp}
    for key, fn in live.items():
        if binding.get(key) != fn(root):
            problems.append(f"{key} differs from live files")
    try:
        if binding.get("errata_fp") != errata_fp(root):
            problems.append("errata_fp differs from live ERRATA_C01.md")
    except FileNotFoundError as exc:
        problems.append(str(exc))
    if binding.get("protocol_fp") != ORIGINAL_PROTOCOL_FP:
        problems.append("protocol_fp is not the frozen original protocol")
    if binding.get("environment_fp") != environment_fp():
        problems.append("environment differs")
    if binding.get("generator_fp") != generator_fp():
        problems.append("generator/split definitions differ")
    if binding.get("config_fp") != sha256_obj(binding.get("config")):
        problems.append("config_fp contradicts stored config")
    if binding.get("seeds") != list(binding.get("config", {}).get("seeds", [])):
        problems.append("seeds contradict config")
    return problems


def write_json_new(path: str, obj) -> None:
    """Create a JSON file; refuse to overwrite (exclusive create)."""
    with open(path, "x", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True, default=str)


def read_json(path: str):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
