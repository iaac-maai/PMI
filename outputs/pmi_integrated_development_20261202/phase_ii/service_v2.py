"""Phase II service. Preserves prior frontend files and all v1 routes."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from contracts import APIError, GUID, S4, context, phase_a_status, registered_context, s4_evidence
from service import Handler, IntegrationServer, option_a_asset
from planning import s4_readiness
from impact import report as impact


VERSION = "pmi-phase-ii-snapshot/1"


def snapshot(path, expected=None):
    if path == "/api/v2/research":
        if expected is not None:
            raise APIError(400, "The research status has no IFC source pin.")
        return {"schema_version": VERSION, "context": context("phase-a", "C02", status="research_pending"),
                "data": phase_a_status()}
    parts = path.split("/")[1:]
    if len(parts) not in (6, 7) or parts[:3] != ["api", "v2", "projects"]:
        raise APIError(404, "Unknown Phase II route.")
    project, revision, kind = parts[3:6]
    ctx = registered_context(project, revision)
    if project != "s4":
        raise APIError(404, "Engineering evidence is available only for registered S4 revisions.")
    if expected is not None and expected != S4[revision]:
        raise APIError(412, "Selected revision differs from the requested source fingerprint.")
    if len(parts) == 6 and kind == "impact":
        result = impact()
    elif len(parts) == 6 and kind == "qualification":
        from qualification import matrix
        result = matrix(revision)
    else:
        engineering = s4_evidence("engineering", revision)
        if len(parts) == 6 and kind == "workspace":
            result = {"engineering": engineering, "dependency_preview": s4_evidence("dependencies", revision),
                      "readiness": s4_readiness(revision)}
        elif len(parts) == 7 and kind == "elements" and GUID.fullmatch(parts[6]):
            result = next((row for row in engineering["elements"] if row["global_id"] == parts[6]), None)
            if not result or (result["source_sha256"], result["revision"]) != (S4[revision], revision):
                raise APIError(404, "No element in the selected revision.")
        else:
            raise APIError(404, "Unknown evidence route.")
    return {"schema_version": VERSION, "context": ctx, "data": result}


class PhaseIIHandler(Handler):
    def send(self, code, payload, kind="application/json"):
        try:
            return super().send(code, payload, kind)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            # Revision changes deliberately abort stale browser requests.
            self.close_connection = True

    def do_GET(self):
        if not self.path.startswith("/api/v2/"):
            return super().do_GET()
        if not self.local():
            return self.error(404, "Local route not found.")
        if self.path == "/api/v2/binding.mjs":
            return self.send(200, (HERE / "binding.mjs").read_bytes(), "text/javascript; charset=utf-8")
        try:
            result = snapshot(self.path, self.headers.get("X-PMI-Source-Sha256"))
            raw = json.dumps(result, sort_keys=True, allow_nan=False).encode()
            result["snapshot_sha256"] = sha256(raw).hexdigest()
            return self.send(200, json.dumps(result, allow_nan=False).encode())
        except APIError as exc:
            return self.error(exc.status, str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8783)
    parser.add_argument("--ui", choices=("rev3", "option-a"), default="option-a")
    args = parser.parse_args()
    if args.ui == "option-a" and option_a_asset("/") is None:
        parser.error("Option A assets are unavailable. Use --ui rev3.")
    with IntegrationServer(("127.0.0.1", args.port), PhaseIIHandler) as server:
        server.shutdown_token = os.environ.pop("PMI_REV3_LOCAL_SHUTDOWN", "")
        server.ui_mode = args.ui
        print(f"PMI Phase II at http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
