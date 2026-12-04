"""Loopback Construction Impact API and isolated Option A asset overlay."""

import argparse
from collections import Counter, OrderedDict
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock
from urllib.parse import parse_qs, unquote, urlsplit

HERE = Path(__file__).resolve().parent
AUTONOMOUS = HERE.parent / "pmi_autonomous_construction_20261202"
INTEGRATED = HERE.parent / "pmi_integrated_development_20261202"
VALIDATION = AUTONOMOUS / "engineering_validation_export"
sys.path.insert(0, str(AUTONOMOUS))
import server as autonomous

import connector
import decision_api
import memory_api
import prediction_api
from impact import assess
from matching import opening_hosts

APIError = autonomous.APIError
service = autonomous.service
# The final release carries a frozen copy of the shared Option A assets. Rebinding the module attribute
# at runtime leaves the shared dependency directory unmodified and keeps this release self-contained.
service.OPTION_A = HERE / "option_a"
contracts = autonomous.contracts
PORT = int(os.environ.get("PMI_DI2_PORT", "8860"))  # decision-intelligence candidate default; override with --port or PMI_DI2_PORT
API = "/api/v1/impact"
VERSION = "pmi-construction-impact/1"
WORKSPACE = re.compile(r"[a-fA-F0-9-]{32,64}\Z")
MAX_FILE = autonomous.MAX_FILE
ASSESSMENT_LIMIT = 12
LOCAL_ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/css/impact.css": ("css/impact.css", "text/css"),
    "/css/presentation.css": ("css/presentation.css", "text/css"),
    "/js/impact.js": ("js/impact.js", "text/javascript"),
    "/js/model.js": ("js/model.js", "text/javascript"),
    "/js/construction.js": ("js/construction.js", "text/javascript"),
    "/js/readiness.js": ("js/readiness.js", "text/javascript"),
    "/js/connector.js": ("js/connector.js", "text/javascript"),
    "/js/prediction.js": ("js/prediction.js", "text/javascript"),
    "/js/nnviz.js": ("js/nnviz.js", "text/javascript"),
    "/js/memory.js": ("js/memory.js", "text/javascript"),
    "/js/viewer3d.js": ("js/viewer3d.js", "text/javascript"),
    "/js/client.js": ("js/client.js", "text/javascript"),
    "/js/lifecycle.js": ("js/lifecycle.js", "text/javascript"),
    "/js/requests.js": ("js/requests.js", "text/javascript"),
    "/js/pm.js": ("js/pm.js", "text/javascript"),
    "/js/compare.js": ("js/compare.js", "text/javascript"),
    "/css/workflow.css": ("css/workflow.css", "text/css"),
    "/css/decision.css": ("css/decision.css", "text/css"),
    "/js/decision.js": ("js/decision.js", "text/javascript"),
    "/css/assessment.css": ("css/assessment.css", "text/css"),
    "/js/assessment.js": ("js/assessment.js", "text/javascript"),
}
# Observatory V2 modules (Ahmed, 2 December 2026), mounted by the AI Research workspace. Same-origin and offline.
# evidence.json must sit beside observatory.mjs because the module resolves it relative to its own URL.
OBSERVATORY = {
    "/pmi-observatory/observatory.mjs": ("observatory.mjs", "text/javascript"),
    "/pmi-observatory/evidence.json": ("evidence.json", "application/json"),
    "/pmi-observatory/standalone.html": ("standalone.html", "text/html; charset=utf-8"),
    "/pmi-observatory/PLOTLY-LICENSE.txt": ("PLOTLY-LICENSE.txt", "text/plain; charset=utf-8"),
}
SECTIONS = {"phases", "activities", "dependencies", "interfaces", "paths", "risks", "readiness", "mitigation", "export"}


class Assessments:
    """One latest assessment per workspace. In-flight results keep their upload epoch."""

    def __init__(self):
        self.lock = Lock()
        self.latest = OrderedDict()
        self.epochs = {}

    def begin(self, workspace, epoch=None):
        token = token_hex(16)
        with self.lock:
            previous = self.epochs.get(workspace)
            if previous is not None and (epoch is None or epoch < previous):
                raise APIError(409, "This upload was superseded by a newer workspace upload.")
            if epoch is not None:
                self.epochs[workspace] = epoch
            self.latest[workspace] = (token, None)
            self.latest.move_to_end(workspace)
            while len(self.latest) > ASSESSMENT_LIMIT:
                dropped, _ = self.latest.popitem(last=False)
                self.epochs.pop(dropped, None)
        return token

    def put(self, workspace, token, result):
        with self.lock:
            if self.latest.get(workspace, (None,))[0] != token:
                raise APIError(409, "This assessment was superseded by a newer upload.")
            self.latest[workspace] = (token, result)

    def get(self, workspace, token, pair):
        with self.lock:
            current, result = self.latest.get(workspace, (None, None))
            if current != token or result is None:
                raise APIError(404, "No current assessment exists in this workspace.")
        context = result["context"]
        if pair != (context["baseline_sha256"], context["revised_sha256"], context["project_id"]):
            raise APIError(409, "Assessment fingerprints or project do not match the request.")
        return result


def bound_engineering(pair):
    if not pair["can_link_registered_engineering"]:
        return None
    selections = {side["revision"] for key, side in pair.items() if key in ("original", "revised")}
    for kind in ("engineering", "dependencies"):
        for revision in selections:
            contracts.s4_evidence(kind, revision)
    root = INTEGRATED / "engineering"
    return {"evidence": contracts.read_json(root / "evidence.json"),
            "dependencies": contracts.read_json(root / "dependency_preview.json")}


def bound_predicates(graphs):
    """Use the archived diagnostic only when both the model and generated graph are exact."""
    result = {}
    try:
        manifest = {path.strip(): digest for digest, path in
                    (row.split(None, 1) for row in (VALIDATION / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines())}

        def artifact(path):
            data = (VALIDATION / path).read_bytes()
            if sha256(data).hexdigest() != manifest.get(path):
                raise ValueError(f"Validation artifact hash mismatch: {path}")
            return json.loads(data)

        for graph in graphs:
            binding = graph["binding"]
            revision = binding["revision"]
            if revision not in contracts.S4 or contracts.S4[revision] != binding["model_sha256"]:
                continue
            base = f"autonomous/{revision}"
            identity = artifact(f"{base}/01_ifc_identity.json")
            counts = artifact(f"{base}/00_counts.json")
            if (identity["model_sha256"] != binding["model_sha256"] or
                    counts["output_sha256"] != binding["output_sha256"] or
                    identity["generation_binding"]["output_sha256"] != binding["output_sha256"]):
                continue
            source = f"{base}/14_interface_predicate_comparison.json"
            predicates = artifact(source)
            result[revision] = {"source_model_sha256": binding["model_sha256"],
                                "generation_output_sha256": binding["output_sha256"],
                                "counts": counts, "summary": predicates["summary"], "rows": predicates["interfaces"],
                                "artifact": (VALIDATION / source).relative_to(autonomous.ROOT).as_posix(),
                                "predicate_definitions": (VALIDATION / "PREDICATES.md").relative_to(autonomous.ROOT).as_posix()}
    except (OSError, ValueError, KeyError) as exc:
        print(f"Preserved autonomous validation unavailable: {exc}", file=sys.stderr, flush=True)
    return result


def add_slab_roles(report, paths):
    """Expose occurrence-level slab role changes with unchanged represented geometry."""
    rows = [row for row in report["rows"] if row["ifc_class"] == "IfcSlab"
            and row["original_values"] is not None and row["revised_values"] is not None]
    if report["identical_bytes"] or not rows:
        return
    import ifcopenshell

    roles = [{slab.GlobalId: slab.PredefinedType for slab in ifcopenshell.open(str(path)).by_type("IfcSlab")}
             for path in paths]
    for row in rows:
        original, revised = (index.get(row["global_id"]) for index in roles)
        if original == revised:
            continue
        row["original_values"]["attributes"]["PredefinedType"] = original
        row["revised_values"]["attributes"]["PredefinedType"] = revised
        row["changes"].setdefault("attributes", []).append({
            "field": "attributes.PredefinedType", "original": original, "revised": revised,
        })
        row["category"] = "modified"
    report["counts"] = dict(Counter(row["category"] for row in report["rows"]))
    report["channel_counts"] = dict(Counter(key for row in report["rows"] for key in row["changes"]))


def compare_uploads(paths, names, digests):
    worker = INTEGRATED / "ifc" / "native_compare.py"
    result = subprocess.run([sys.executable, "-I", "-B", str(worker), *map(str, paths), "--names", *names],
                            cwd=paths[0].parent, capture_output=True, timeout=75, check=False)
    try:
        report = json.loads(result.stdout)
        if result.returncode:
            raise APIError(422, report.get("error", "The comparison worker could not analyse these models."))
        pair = contracts.upload_context(report, *digests)
    except (TypeError, ValueError, AttributeError) as exc:
        if isinstance(exc, APIError):
            raise
        raise APIError(422, "Comparison output could not be validated.") from exc
    report["contexts"] = pair
    if report["original"].get("schema") == "IFC4":
        add_slab_roles(report, paths)
    if set(digests) == set(contracts.S4.values()):
        reference = contracts.s4_comparison("V1", geometry=False)
        if (reference["original"]["sha256"], reference["revised"]["sha256"]) != (contracts.S4["V1"], contracts.S4["V2"]):
            raise APIError(503, "The registered geometry-origin evidence could not be bound.")
        origins = {row["global_id"]: row.get("s4_comparison_origin") for row in reference["rows"]}
        for row in report["rows"]:
            if origins.get(row["global_id"]):
                row["s4_comparison_origin"] = origins[row["global_id"]]
    return report, pair


def compute(paths, names, digests, workspace, token):
    comparison, pair = compare_uploads(paths, names, digests)
    engineering = bound_engineering(pair)
    generations = []
    for path, name, digest in zip(paths, names, digests, strict=True):
        version = next((version for version, known in contracts.S4.items() if known == digest), None)
        if version:
            name = f"S4_{version}_computational_IFC4.ifc"
        generated = generations[0] if generations and digest == digests[0] else autonomous.run_generation(path, name, digest)
        generations.append(generated)
    baseline, revised = (result["data"] for result in generations)
    registered = pair["revised"]["project"] in ("s4", "external-ifc2x3")
    projects = [graph["model"].get("ifc_project_global_id") for graph in (baseline, revised)]
    if not registered and (not projects[0] or projects[0] != projects[1]):
        raise APIError(422, "The uploaded models do not have a verified shared IFC project identity.")
    if engineering is not None:
        engineering["autonomous_validation"] = bound_predicates((baseline, revised))
    opening_maps = {side: opening_hosts(path.read_bytes())
                    for side, path in zip(("original", "revised"), paths, strict=True)}
    data = assess(comparison, baseline, revised, engineering=engineering, opening_hosts_by_revision=opening_maps)
    context = {
        "api_version": VERSION, "impact_rule_version": data["rule_version"],
        "workspace_id": workspace, "assessment_id": token, "project_id": pair["revised"]["project"],
        "baseline_sha256": digests[0], "revised_sha256": digests[1],
        "baseline_revision": pair["original"]["revision"], "revised_revision": pair["revised"]["revision"],
        "autonomous_generation_version": revised["binding"]["generation_version"],
        "baseline_graph_sha256": baseline["binding"]["output_sha256"],
        "revised_graph_sha256": revised["binding"]["output_sha256"],
        "engineering_evidence_version": engineering["evidence"]["evidence_version"] if engineering else None,
        "qualification_status": "untimed_impact_requires_engineering_review",
        "scope": "hypothetical_fixture_only", "real_project_eligible": False,
        "d13_active": True, "engineering_approvals_pending": 88,
    }
    bundles = {side: autonomous.generation_response(result)[1]
               for side, result in zip(("baseline", "revised"), generations, strict=True)}
    export = {"context": context, "data": data}
    response = {"context": context, "data": {**data, "generations": bundles}}
    return response, export


def section(data, kind):
    if kind == "export":
        return data
    if kind in ("activities", "paths", "mitigation"):
        if kind == "mitigation":
            rows = data["mitigation"]
        else:
            key = "activity_ids" if kind == "activities" else "path"
            rows = [row for row in data["impacts"] if row.get(key)]
        ids = {row["source_record_id"] for row in rows if row.get("source_record_id")}
        result = {"records": rows, "source_records": {key: data["source_records"][key] for key in sorted(ids)}}
        if kind == "activities":
            result["changes"] = data["graph_changes"].get("activities", {})
        if kind != "mitigation":
            result["path_edge_records"] = data["path_edge_records"]
        return result
    if kind in ("dependencies", "interfaces"):
        return data["graph_changes"].get(kind, {})
    if kind == "risks":
        return [{"id": row["id"], "revision": row["revision"], "categories": row.get("categories", {})} for row in data["phases"]]
    return data[kind]


class _CountingReader:
    """Counts request-body bytes consumed so an early error can drain the rest (CR-5)."""
    def __init__(self, raw):
        self.raw, self.count = raw, 0

    def read(self, size=-1):
        data = self.raw.read(size)
        self.count += len(data)
        return data

    def __getattr__(self, name):
        return getattr(self.raw, name)


class Handler(autonomous.Handler):
    def connector_error(self, status, code, message):
        """Connector routes: same body drain as error(), plus a machine-readable `code`."""
        self._drain()
        self.send(status, json.dumps({"error": message, "code": code, "context": autonomous.service.context(ready=False)}).encode())

    def error(self, status, message):
        self._drain()
        return super().error(status, message)

    def _drain(self):
        # Reply only after the declared request body is consumed (bounded), otherwise the browser sees a reset
        # connection instead of the explanatory status, notably for superseded or rejected uploads.
        try:
            declared = int(self.headers.get("Content-Length", "0"))
            reader = self.rfile if isinstance(self.rfile, _CountingReader) else None
            remaining = declared - (reader.count if reader else 0)
            if 0 < remaining <= 2 * MAX_FILE + 4096:
                self.connection.settimeout(5)
                while remaining > 0:
                    chunk = self.rfile.read(min(remaining, 65536))
                    if not chunk:
                        break
                    remaining -= len(chunk)
        except (OSError, ValueError):
            self.close_connection = True

    def send_json(self, status, result):
        self.send(status, json.dumps(result, allow_nan=False).encode())

    def workspace(self, required=False):
        key = self.headers.get("X-PMI-Workspace")
        if key is None and not required:
            return token_hex(16)
        if not key or not WORKSPACE.fullmatch(key):
            raise APIError(400, "A valid impact workspace ID is required.")
        return key

    def upload_epoch(self):
        value = self.headers.get("X-PMI-Upload-Sequence")
        if value is None:
            return None
        if not re.fullmatch(r"[0-9]{1,14}", value):
            raise APIError(400, "Invalid workspace upload sequence.")
        return int(value)

    def do_GET(self):
        split = urlsplit(self.path)
        if self.local():
            if split.path == "/health":
                return self.send_json(200, {"service": VERSION})
            if split.path.startswith(connector.BASE + "/"):
                return connector.handle(self, "GET", sys.modules[__name__])
            if split.path.startswith(decision_api.BASE + "/"):
                return decision_api.handle(self, "GET", sys.modules[__name__])
            if split.path.startswith(memory_api.BASE + "/"):
                return memory_api.handle(self, "GET", sys.modules[__name__])
            if split.path.startswith(prediction_api.BASE + "/"):
                return prediction_api.handle(self, "GET")
            if split.path.startswith(API + "/"):
                return self.get_impact(split)
            if split.path in OBSERVATORY:
                filename, kind = OBSERVATORY[split.path]
                asset = HERE / "observatory" / filename
                if asset.is_file():
                    return self.send(200, asset.read_bytes(), kind)
            if split.path in LOCAL_ASSETS:
                filename, kind = LOCAL_ASSETS[split.path]
                asset = HERE / "ui" / filename
                if asset.is_file():
                    return self.send(200, asset.read_bytes(), kind)
        return super().do_GET()

    def get_impact(self, split):
        parts = split.path.removeprefix(API + "/").split("/")
        if len(parts) != 2 or parts[1] not in SECTIONS:
            return self.error(404, "Unknown impact route. Timed planning is unavailable.")
        query = parse_qs(split.query)
        pair = tuple(query.get(k, [None])[0] for k in ("a", "b", "project"))
        try:
            data = self.server.assessments.get(self.workspace(required=True), parts[0], pair)
            return self.send_json(200, {"context": data["context"], "data": section(data["data"], parts[1])})
        except APIError as exc:
            return self.error(exc.status, str(exc))

    def do_POST(self):
        if self.local() and self.path.split("?", 1)[0] == prediction_api.BASE:
            self.rfile = _CountingReader(self.rfile)
            return prediction_api.handle(self, "POST")
        if self.local() and self.path.startswith(connector.BASE + "/"):
            self.rfile = _CountingReader(self.rfile)
            return connector.handle(self, "POST", sys.modules[__name__])
        if self.local() and self.path.startswith(decision_api.BASE + "/"):
            self.rfile = _CountingReader(self.rfile)
            return decision_api.handle(self, "POST", sys.modules[__name__])
        if self.local() and self.path.startswith(memory_api.BASE + "/"):
            self.rfile = _CountingReader(self.rfile)
            return memory_api.handle(self, "POST", sys.modules[__name__])
        if self.path == API + "/assess" and self.local():
            return self.post_impact()
        if self.path.startswith(API + "/"):
            return self.error(404, "Unknown impact route. Timed planning is unavailable.")
        if self.local() and self.path == "/api/v1/compare":
            return self.post_comparison()
        return super().do_POST()

    def post_comparison(self):
        if self.headers.get("Content-Type") != "application/octet-stream":
            return self.error(400, "Invalid local upload request.")
        if not service.ANALYSIS.acquire(blocking=False):
            return self.error(429, "An analysis is already running. Retry after it completes.")
        try:
            with TemporaryDirectory(prefix="pmi-impact-compare-") as folder:
                uploads = self.upload_pair(Path(folder))
                if self.headers.get("X-PMI-Workspace"):
                    self.server.assessments.begin(self.workspace(required=True), self.upload_epoch())
                report, _ = compare_uploads(*uploads)
            return self.send_json(200, report)
        except APIError as exc:
            return self.error(exc.status, str(exc))
        except subprocess.TimeoutExpired:
            return self.error(408, "IFC analysis exceeded 75 seconds.")
        except OSError:
            return self.error(400, "Upload interrupted or the local temporary workspace is unavailable.")
        finally:
            service.ANALYSIS.release()

    def upload_pair(self, work):
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = 0
        content_type = self.headers.get("Content-Type")
        if content_type == "application/json" and 1 <= size <= 100:
            try:
                payload = json.loads(self.rfile.read(size))
            except ValueError as exc:
                raise APIError(400, "Registered impact request is invalid.") from exc
            if payload != {"registered": "s4"}:
                raise APIError(400, "Only the exact registered S4 pair can be loaded by reference.")
            paths = [autonomous.S4_DIR / f"S4_{revision}_computational_IFC4.ifc" for revision in ("V1", "V2")]
            # Give the comparator a writable scratch cwd, even for reference loads.
            copies = [work / path.name for path in paths]
            digests = [contracts.S4[revision] for revision in ("V1", "V2")]
            for source, target, digest in zip(paths, copies, digests, strict=True):
                data = source.read_bytes()
                if sha256(data).hexdigest() != digest:
                    raise APIError(503, "The registered IFC model fingerprints changed.")
                target.write_bytes(data)
            return copies, [path.name for path in paths], digests
        if content_type != "application/octet-stream":
            raise APIError(400, "Choose an IFC revision pair.")
        if not 6 <= size <= 2 * MAX_FILE + 4:
            raise APIError(413, "Choose two nonempty IFC files up to 12 MiB each.")
        prefix = self.rfile.read(4)
        first = int.from_bytes(prefix, "big")
        second = size - first - 4
        if len(prefix) != 4 or not (0 < first <= MAX_FILE and 0 < second <= MAX_FILE):
            raise APIError(413, "Invalid IFC file sizes.")
        names = [unquote(self.headers.get(f"X-{side}-Name", "")) for side in ("Original", "Revised")]
        if any(not name.lower().endswith(".ifc") or len(name) > 200 or
               any(c in name for c in "/\\:") or any(ord(c) < 32 for c in name) for name in names):
            raise APIError(400, "Choose two .ifc files with valid filenames.")
        paths = [work / f"input_{side}.ifc" for side in ("a", "b")]
        digests = []
        for path, length in zip(paths, (first, second), strict=True):
            digest = sha256()
            with path.open("xb") as target:
                while length:
                    chunk = self.rfile.read(min(length, 65536))
                    if not chunk:
                        raise APIError(400, "Incomplete upload.")
                    target.write(chunk)
                    digest.update(chunk)
                    length -= len(chunk)
            digests.append(digest.hexdigest())
        return paths, names, digests

    def post_impact(self):
        self.rfile = _CountingReader(self.rfile)
        try:
            workspace = self.workspace()
        except APIError as exc:
            return self.error(exc.status, str(exc))
        if not service.ANALYSIS.acquire(blocking=False):
            return self.error(429, "An analysis is already running. Retry after it completes.")
        try:
            with TemporaryDirectory(prefix="pmi-impact-") as folder:
                paths, names, digests = self.upload_pair(Path(folder))
                token = self.server.assessments.begin(workspace, self.upload_epoch())
                response, export = compute(paths, names, digests, workspace, token)
            self.server.assessments.put(workspace, token, export)
            self.send_json(200, response)
        except APIError as exc:
            self.error(exc.status, str(exc))
        except subprocess.TimeoutExpired:
            self.error(408, "A comparison or generation worker exceeded its time limit.")
        except OSError:
            self.error(503, "The local workspace or registered source is unavailable.")
        except ValueError as exc:
            self.error(422, f"The construction impact could not be assessed. {exc}")
        finally:
            service.ANALYSIS.release()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    args = parser.parse_args()
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, autonomous.interrupt)
    if service.option_a_asset("/") is None:
        parser.error("The shared Option A source assets are unavailable.")
    with service.IntegrationServer(("127.0.0.1", args.port), Handler) as server:
        server.assessments = Assessments()
        server.ui_mode = "option-a"
        server.shutdown_token = os.environ.pop("PMI_REV3_LOCAL_SHUTDOWN", "")
        print(f"PMI Construction Impact at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
