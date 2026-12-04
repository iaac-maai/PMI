"""Versioned loopback PMI integration without a scheduling write path."""

import argparse
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from hmac import compare_digest
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Lock, Thread
from urllib.parse import unquote

import plotly

from contracts import (APIError, GUID, context, phase_a_status, project_inventory,
                       registered_context, s4_comparison, s4_evidence, upload_context)
from planning import s4_readiness


ROOT = Path(__file__).resolve().parent
REFERENCE = ROOT.parent / "dec03_ifc_upload_demo" / "rev3"
OPTION_A = ROOT.parent / "dec03_uiux_option_a"
sys.path.append(str(REFERENCE))
from services import planning_status


PORT = 8782
MAX_FILE = 12 * 1024 * 1024
ANALYSIS = Lock()


def option_a_asset(path):
    root = OPTION_A.resolve()
    parts = path.split("?", 1)[0].split("/")[1:]
    if parts in ([""], ["index.html"]):
        target = root / "index.html"
    elif (len(parts) >= 2 and parts[0] in ("css", "js", "assets")
          and all(part not in ("", ".", "..") and "\\" not in part and ":" not in part for part in parts)):
        target = root.joinpath(*parts)
    else:
        return None
    target = target.resolve()
    if root not in target.parents or target.suffix.lower() not in (".html", ".js", ".css", ".svg", ".png", ".jpg", ".woff2"):
        return None
    if not target.is_file():
        return None
    kind = "text/javascript" if target.suffix == ".js" else mimetypes.guess_type(target)[0]
    return target, kind or "application/octet-stream"


def api_payload(path):
    if path == "/api/v1/projects":
        return context(), project_inventory()
    if path == "/api/v1/research":
        return context("phase-a", "C02", status="research_pending"), phase_a_status()
    parts = path.split("/")[1:]
    if len(parts) < 6 or parts[:3] != ["api", "v1", "projects"]:
        raise APIError(404, "Unknown API route.")
    project, revision, kind = parts[3:6]
    bound = registered_context(project, revision)
    if len(parts) == 6 and kind == "context":
        return bound, bound
    if project == "r0-reference" and len(parts) == 6 and kind in ("planning", "readiness"):
        result = planning_status()
        bound["service_ready"] = result["ready"]
        return bound, result
    if project != "s4":
        raise APIError(404, "This evidence route is unavailable for the requested project.")
    if len(parts) == 6 and kind in ("readiness", "engineering", "dependencies"):
        return bound, s4_readiness(revision) if kind == "readiness" else s4_evidence(kind, revision)
    if len(parts) == 6 and kind in ("geometry", "comparison"):
        return bound, s4_comparison(revision, geometry=kind == "geometry")
    if len(parts) == 7 and kind == "elements" and GUID.fullmatch(parts[6]):
        elements = s4_evidence("engineering", revision)["elements"]
        row = next((item for item in elements if item["global_id"] == parts[6]), None)
        if row is not None and row["source_sha256"] == bound["source_model_sha256"]:
            return bound, row
    raise APIError(404, "Unknown evidence route or element.")


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(20)

    def send(self, code, payload, kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(payload)

    def error(self, code, message):
        self.send(code, json.dumps({"error": message, "context": context(ready=False)}).encode())

    def local(self):
        host = f"127.0.0.1:{self.server.server_port}"
        origin = self.headers.get("Origin")
        return self.headers.get("Host") == host and origin in (None, f"http://{host}")

    def do_GET(self):
        if not self.local():
            return self.error(404, "Local route not found.")
        if self.path.startswith("/api/"):
            try:
                ctx, data = api_payload(self.path)
            except APIError as exc:
                return self.error(exc.status, str(exc))
            self.send(200, json.dumps({"context": ctx, "data": data}).encode())
            return
        if self.path == "/health":
            self.send(200, b'{"service":"pmi-integrated-jury-v1"}')
            return
        if self.path == "/planning-status":
            self.send(200, json.dumps(planning_status()).encode())
            return
        if self.server.ui_mode == "option-a":
            asset = option_a_asset(self.path)
            if asset is not None:
                file, kind = asset
                return self.send(200, file.read_bytes(), kind)
            if self.path in ("/", "/index.html", "/app.js", "/style.css"):
                return self.error(404, "The Option A asset is unavailable.")
        routes = {
            "/": (REFERENCE / "index.html", "text/html; charset=utf-8"),
            "/style.css": (REFERENCE / "style.css", "text/css; charset=utf-8"),
            "/app.js": (REFERENCE / "app.js", "text/javascript; charset=utf-8"),
            "/plotly.js": (Path(plotly.__file__).parent / "package_data/plotly.min.js", "text/javascript"),
            "/ai-design.png": (ROOT.parent / "dec03_delivery_20261201/Phase_A_experiment_design.png", "image/png"),
        }
        asset = routes.get(self.path)
        if not asset:
            self.error(404, "Local route not found.")
            return
        self.send(200, asset[0].read_bytes(), asset[1])

    def do_POST(self):
        if self.path == "/shutdown":
            key = self.server.shutdown_token
            supplied = self.headers.get("X-Local-Shutdown", "")
            if not self.local() or not key or not compare_digest(supplied.encode(), key.encode()):
                return self.error(404, "Local route not found.")
            self.send(202, b'{"closing":true}')
            Thread(target=self.server.shutdown, daemon=True).start()
            return
        if not self.local() or self.path not in ("/analyze", "/api/v1/compare") or self.headers.get("Content-Type") != "application/octet-stream":
            self.error(400, "Invalid local upload request.")
            return
        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            size = 0
        if not 6 <= size <= 2 * MAX_FILE + 4:
            self.error(413, "Choose two nonempty IFC files up to 12 MiB each.")
            return
        if not ANALYSIS.acquire(blocking=False):
            self.error(429, "An analysis is already running. Retry after it completes.")
            return
        try:
            prefix = self.rfile.read(4)
            first = int.from_bytes(prefix, "big")
            second = size - first - 4
            if len(prefix) != 4 or not (0 < first <= MAX_FILE and 0 < second <= MAX_FILE):
                self.error(413, "Invalid IFC file sizes.")
                return
            names = [unquote(self.headers.get(f"X-{side}-Name", "")) for side in ("Original", "Revised")]
            if any(not name.lower().endswith(".ifc") or len(name) > 200 or
                   any(c in name for c in "/\\:") or any(ord(c) < 32 for c in name) for name in names):
                self.error(400, "Choose two .ifc files with valid filenames.")
                return
            with TemporaryDirectory(prefix="pmi-model-intelligence-") as directory:
                work = Path(directory)
                files = [work / name for name in ("input_a.ifc", "input_b.ifc")]
                digests = []
                for path, length in zip(files, (first, second), strict=True):
                    digest = sha256()
                    with path.open("xb") as target:
                        while length:
                            data = self.rfile.read(min(length, 65536))
                            if not data:
                                self.error(400, "Incomplete upload.")
                                return
                            target.write(data)
                            digest.update(data)
                            length -= len(data)
                    digests.append(digest.hexdigest())
                worker = ROOT / "ifc" / "native_compare.py"
                if not worker.is_file():
                    return self.error(503, "Comparison worker is unavailable.")
                result = subprocess.run([sys.executable, "-I", "-B", str(worker),
                                         *map(str, files), "--names", *names], cwd=work, capture_output=True,
                                        timeout=75, check=False)
            if result.returncode not in (0, 2):
                self.error(422, "IFC analysis failed. The worker could not complete parsing or geometry generation.")
                return
            try:
                payload = json.loads(result.stdout)
                if result.returncode:
                    return self.error(422, payload["error"])
                pair = upload_context(payload, *digests)
                payload["contexts"] = pair
                self.send(200, json.dumps(payload, allow_nan=False).encode())
            except (APIError, KeyError, TypeError, ValueError):
                self.error(422, "Comparison result could not be validated.")
        except subprocess.TimeoutExpired:
            self.error(408, "IFC analysis exceeded 75 seconds.")
        except OSError:
            self.error(400, "Upload interrupted or the local temporary workspace is unavailable.")
        finally:
            ANALYSIS.release()


class IntegrationServer(ThreadingHTTPServer):
    daemon_threads = False
    shutdown_token = ""
    ui_mode = "rev3"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--ui", choices=("rev3", "option-a"), default="rev3")
    args = parser.parse_args()
    if args.ui == "option-a" and option_a_asset("/") is None:
        parser.error("Option A assets are unavailable. Use --ui rev3 for the reference interface.")
    with IntegrationServer(("127.0.0.1", args.port), Handler) as server:
        server.shutdown_token = os.environ.pop("PMI_REV3_LOCAL_SHUTDOWN", "")
        server.ui_mode = args.ui
        print(f"PMI integrated {args.ui} interface at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
