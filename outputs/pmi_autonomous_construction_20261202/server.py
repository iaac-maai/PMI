"""PMI autonomous construction service (lead-owned, isolated candidate). Port 8783, loopback only.

Adds the versioned construction-generation API to Codex's integrated service WITHOUT modifying it: this module imports
`service.Handler` / `IntegrationServer` (documented interface) and extends them. Everything Codex's service already offers
(`/api/v1/compare`, `/api/v1/projects/...`, `/api/v1/research`, R0 readiness, Option A assets) keeps working unchanged.

Construction API (all JSON are {context, data}; every resource is bound to the model SHA-256, project, revision,
rule-library version, generation version and qualification status):
  POST /api/v1/construction/generate            raw IFC bytes (X-Model-Name)  -> generation (+ meshes)
  GET  /api/v1/construction/registered/s4/{V1|V2}                               -> generation for the byte-verified registered S4 file
  GET  /api/v1/construction/{sha}/{summary|phases|wbs|activities|dependencies|sequence|elements|readiness|unresolved|evidence|meshes}
  GET  /api/v1/construction/compare?a={sha}&b={sha}                             -> construction-intelligence comparison
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, unquote, urlsplit

HERE = Path(__file__).resolve().parent
CODEX = HERE.parent / "pmi_integrated_development_20261202"
sys.path.insert(0, str(CODEX))
sys.path.insert(0, str(HERE))

import contracts  # noqa: E402  (Codex, unmodified)
import service  # noqa: E402  (Codex, unmodified)
from contracts import APIError, context  # noqa: E402

ROOT = HERE.parents[1]
PORT = 8783
MAX_FILE = 12 * 1024 * 1024
HEX = re.compile(r"[0-9a-f]{64}\Z")
KINDS = ("summary", "phases", "wbs", "activities", "dependencies", "sequence", "elements", "readiness", "unresolved", "evidence", "meshes")
WORKER = HERE / "engine" / "generate_worker.py"
S4_DIR = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
CACHE = {}          # sha256 -> {"data": ..., "meshes": ...}; bounded, keyed by the uploaded bytes
CACHE_LIMIT = 12
LIB_LIMIT = "Untimed generated preview. No duration, date or cost exists. Dependency relationships are rule-derived candidates unless engineer-confirmed."


def s4_binding(digest):
    """Engineering binding ONLY for the byte-exact registered S4 files; arbitrary models never get S4 evidence."""
    for revision, expected in contracts.S4.items():
        if expected != digest:
            continue
        eng = contracts.s4_evidence("engineering", revision)
        dep = contracts.s4_evidence("dependencies", revision)
        quantities = {}
        for el in eng["elements"]:
            quantities[el["global_id"]] = {k: {f: el["quantities"][k].get(f) for f in ("value", "unit", "classification", "approval_state")}
                                           for k in ("net_concrete", "formed_area", "reinforcement")}
        return {
            "registered": "s4", "revision": revision, "engineering_status": eng["qualification_status"],
            "missing_input_codes": sorted({m["code"] for m in eng["missing_input_register"]}),
            "confirmed_dependencies": [{"predecessor": d["predecessor"], "successor": d["successor"]} for d in dep["cross_element_dependencies"]],
            "provided_inputs": {"element_quantities": quantities,
                                "workforce_declared_for_hypothetical_crew": bool(eng["readiness"].get("workforce_declared_for_hypothetical_crew"))},
            "production_graph_horizontal_bounds": dep["inventory"].get("previous_reachable_horizontal_bounds"),
            "isolated_candidate_horizontal_bounds": dep["inventory"].get("isolated_candidate_reachable_horizontal_bounds"),
        }
    return None


def run_generation(ifc_path, name, digest):
    binding = s4_binding(digest)
    with TemporaryDirectory(prefix="pmi-autonomous-") as directory:
        command = [sys.executable, "-I", "-B", str(WORKER), str(ifc_path), "--name", name]
        if binding:
            bpath = Path(directory) / "binding.json"
            bpath.write_text(json.dumps(binding), encoding="utf-8")
            command += ["--binding", str(bpath)]
        done = subprocess.run(command, cwd=directory, capture_output=True, timeout=120, check=False)
    if done.returncode not in (0, 2):
        raise APIError(422, "The generation worker failed. The model could not be analysed.")
    try:
        result = json.loads(done.stdout)
    except ValueError:
        raise APIError(422, "The generation worker returned an unreadable result.") from None
    if done.returncode == 2 or "error" in result:
        raise APIError(422, result.get("error", "Model rejected."))
    if result["data"]["binding"]["model_sha256"] != digest:
        raise APIError(422, "The generated result is not bound to the uploaded bytes.")
    return result


def remember(result):
    CACHE[result["data"]["binding"]["model_sha256"]] = result
    while len(CACHE) > CACHE_LIMIT:
        CACHE.pop(next(iter(CACHE)))


def bound_context(data):
    b = data["binding"]
    limits = [LIB_LIMIT, f"Rule library {b['rule_library_version']}; generation {b['generation_version']}."]
    if not b["engineering_evidence_bound"]:
        limits.append("No qualified engineering evidence is attached to this model: geometry-derived preview and missing inputs only.")
    ctx = context(b["project"], b["revision"], b["model_sha256"], status=b["qualification_status"], limits=limits)
    ctx.update({"model_name": b["model_name"], "rule_library_version": b["rule_library_version"],
                "generation_version": b["generation_version"], "engineering_evidence_bound": b["engineering_evidence_bound"],
                "output_sha256": b["output_sha256"]})
    return ctx


def element_assignments(data):
    rows = {el["global_id"]: {"global_id": el["global_id"], "short_id": el["short_id"], "ifc_class": el["ifc_class"],
                              "phase_ids": [], "work_package_ids": [], "activity_ids": []} for el in data["elements"]}
    for phase in data["phases"]:
        for gid in phase["element_ids"]:
            if gid in rows and phase["id"] not in rows[gid]["phase_ids"]:
                rows[gid]["phase_ids"].append(phase["id"])
    for act in data["activities"]:
        for gid in act["element_ids"]:
            if gid in rows:
                rows[gid]["activity_ids"].append(act["id"])
                if act.get("work_package_id") and act["work_package_id"] not in rows[gid]["work_package_ids"]:
                    rows[gid]["work_package_ids"].append(act["work_package_id"])
    timeline = data["sequence"].get("element_timeline", {})
    for gid, row in rows.items():
        row["timeline"] = timeline.get(gid)
    return sorted(rows.values(), key=lambda r: (r["short_id"], r["global_id"]))


def resource(kind, digest):
    entry = CACHE.get(digest)
    if entry is None:
        raise APIError(404, "No generation exists for this model fingerprint. Generate it first.")
    data = entry["data"]
    ctx = bound_context(data)
    if kind == "summary":
        body = {"binding": data["binding"], "model": data["model"], "counts": {
            "elements": len(data["elements"]), "unsupported": len(data["unsupported"]), "phases": len(data["phases"]),
            "work_breakdown_nodes": len(data["wbs"]["nodes"]), "activities": len(data["activities"]),
            "dependencies": len(data["dependencies"]["edges"]), "layers": len(data["sequence"]["layers"]),
            "unresolved_relationships": len(data["unresolved_relationships"])},
            "foundation_present": data["foundation_present"], "readiness": data["readiness"]}
    elif kind == "elements":
        body = element_assignments(data)
    elif kind == "meshes":
        body = {"unit": "m", "meshes": entry["meshes"]}
    elif kind == "evidence":
        body = data
    elif kind == "unresolved":
        body = {"unresolved": data["unresolved_relationships"], "potential_resource_dependencies": data["dependencies"].get("potential_resource_dependencies", [])}
    else:
        body = data[kind]
    return ctx, body


def generation_response(result):
    data = result["data"]
    return bound_context(data), {"generation": data, "meshes": result["meshes"], "element_assignments": element_assignments(data)}


def api(path, query):
    parts = [p for p in path.split("/") if p][3:]            # drop api/v1/construction
    if parts[:1] == ["compare"]:
        a, b = (query.get(k, [""])[0] for k in ("a", "b"))
        if not (HEX.fullmatch(a) and HEX.fullmatch(b)) or a not in CACHE or b not in CACHE:
            raise APIError(404, "Both fingerprints must refer to generations in this session.")
        from engine.compare import compare
        diff = compare(CACHE[a]["data"], CACHE[b]["data"])
        ctx = context("construction-comparison", None, None, status="untimed_preview_requires_engineering_review", limits=[LIB_LIMIT])
        ctx.update({"original_sha256": a, "revised_sha256": b})
        return ctx, diff
    if parts[:2] == ["registered", "s4"] and len(parts) == 3 and parts[2] in contracts.S4:
        revision = parts[2]
        digest = contracts.S4[revision]
        if digest not in CACHE:
            ifc = S4_DIR / f"S4_{revision}_computational_IFC4.ifc"
            if not ifc.is_file() or hashlib.sha256(ifc.read_bytes()).hexdigest() != digest:
                raise APIError(503, "The registered S4 file is unavailable or its bytes changed.")
            remember(run_generation(ifc, ifc.name, digest))
        return generation_response(CACHE[digest])
    if len(parts) == 2 and HEX.fullmatch(parts[0]) and parts[1] in KINDS:
        return resource(parts[1], parts[0])
    raise APIError(404, "Unknown construction route.")


class Handler(service.Handler):
    def do_GET(self):
        if self.local() and self.path.startswith("/api/v1/construction"):
            split = urlsplit(self.path)
            try:
                ctx, data = api(split.path, parse_qs(split.query))
            except APIError as exc:
                return self.error(exc.status, str(exc))
            except subprocess.TimeoutExpired:
                return self.error(408, "Generation exceeded the time limit.")
            return self.send(200, json.dumps({"context": ctx, "data": data}, allow_nan=False).encode())
        if self.path == "/health":
            return self.send(200, b'{"service":"pmi-autonomous-construction-v1"}')
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/v1/construction/generate":
            return super().do_POST()
        if not self.local() or self.headers.get("Content-Type") != "application/octet-stream":
            return self.error(400, "Invalid local upload request.")
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = 0
        if not 1 <= size <= MAX_FILE:
            return self.error(413, "Choose a nonempty IFC file up to 12 MiB.")
        name = unquote(self.headers.get("X-Model-Name", ""))
        if not name.lower().endswith(".ifc") or len(name) > 200 or any(c in name for c in "/\\:") or any(ord(c) < 32 for c in name):
            return self.error(400, "Choose an .ifc file with a valid filename.")
        if not service.ANALYSIS.acquire(blocking=False):
            return self.error(429, "A generation is already running. Retry after it completes.")
        try:
            body = self.rfile.read(size)
            if len(body) != size:
                return self.error(400, "Incomplete upload.")
            digest = hashlib.sha256(body).hexdigest()
            if digest not in CACHE:
                with TemporaryDirectory(prefix="pmi-autonomous-upload-") as directory:
                    target = Path(directory) / "model.ifc"
                    target.write_bytes(body)
                    remember(run_generation(target, name, digest))
            ctx, data = generation_response(CACHE[digest])
            self.send(200, json.dumps({"context": ctx, "data": data}, allow_nan=False).encode())
        except APIError as exc:
            self.error(exc.status, str(exc))
        except subprocess.TimeoutExpired:
            self.error(408, "Generation exceeded 120 seconds.")
        except OSError:
            self.error(400, "Upload interrupted or the local temporary workspace is unavailable.")
        finally:
            service.ANALYSIS.release()


def interrupt(*_):
    raise KeyboardInterrupt


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    if service.option_a_asset("/") is None:
        parser.error("Option A assets are unavailable.")
    with service.IntegrationServer(("127.0.0.1", args.port), Handler) as server:
        server.shutdown_token = os.environ.pop("PMI_REV3_LOCAL_SHUTDOWN", "")
        server.ui_mode = "option-a"
        print(f"PMI autonomous construction at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
