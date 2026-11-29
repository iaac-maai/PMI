"""S4 app server = S2 demo server + S4 schedule/identity endpoints (localhost only, standard library).

    <venv>/python -I -B src/s2_server.py [--port 8766] [--schedule-root <dir>]

Endpoints
  GET  /                    web UI
  GET  /api/dataset?source=cache|live
  POST /api/refresh         LIVE: operations.receive3 of the explicit V1/V2 ids -> data/live (never S1, never cache)
  GET  /api/engineering     Nandini's configuration (if present) + identifier validation against the dataset
  GET  /api/identity        S4 identity crosswalk rows (PMI ID, application_id, computational IFC GlobalId, ...)
  GET  /api/schedule?version=V1|V2   Agent 1 engine output for that version, validated by s4_schedule_adapter
  GET  /api/schedule/compare        V1 vs V2 differences of engine-provided values only
The Speckle account token stays inside this Python process; it is never written to disk or sent to the browser.
"""
import argparse
import json
import mimetypes
import sys
import threading
import traceback
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SRC = Path(__file__).resolve().parent
sys.path.insert(0, str(SRC))
import s2_data          # noqa: E402
import s2_engineering   # noqa: E402
import s4_schedule_adapter as sched  # noqa: E402
import csv  # noqa: E402

S2 = SRC.parent
WEB = S2 / "web"
CROSSWALK = S2.parent / "reports" / "S4_Identity_Crosswalk.csv"
SCHEDULE_ROOT = S2 / "data" / "schedules"   # Agent 1 output goes here, one folder per version (see README there)
LOCK = threading.Lock()
mimetypes.add_type("text/javascript", ".js")


def load(source):
    path = (s2_data.CACHE if source == "cache" else s2_data.LIVE) / "demo_dataset.json"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    data["served_source"] = "CACHED_SNAPSHOT" if source == "cache" else "LIVE_API_RETRIEVAL"
    return data


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        sys.stderr.write("[s2] " + fmt % args + "\n")

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/dataset":
            src = parse_qs(url.query).get("source", ["cache"])[0]
            data = load("live" if src == "live" else "cache")
            return self._send(200, data) if data else self._send(404, {"error": f"no {src} dataset yet"})
        if url.path == "/api/identity":
            with CROSSWALK.open(encoding="utf-8") as fh:
                return self._send(200, list(csv.DictReader(fh)))
        if url.path == "/api/schedule":
            v = parse_qs(url.query).get("version", ["V2"])[0]
            if v not in sched.VERSIONS:
                return self._send(400, {"error": "version must be V1 or V2"})
            return self._send(200, sched.adapt(v, SCHEDULE_ROOT / v, sched.load_identity(CROSSWALK)))
        if url.path == "/api/schedule/compare":
            ident = sched.load_identity(CROSSWALK)
            a, b = (sched.adapt(v, SCHEDULE_ROOT / v, ident) for v in sched.VERSIONS)
            return self._send(200, {"V1_status": a["status"], "V2_status": b["status"], "fixture": a["fixture"] or b["fixture"],
                                    "rows": sched.compare(a, b) if "AVAILABLE" in (a["status"], b["status"]) else []})
        if url.path == "/api/engineering":
            data = load("live") or load("cache")
            return self._send(200, s2_engineering.report(data))
        rel = "index.html" if url.path in ("/", "") else url.path.lstrip("/")
        target = (WEB / rel).resolve()
        if not str(target).startswith(str(WEB.resolve())) or not target.is_file():
            return self._send(404, {"error": "not found"})
        self._send(200, target.read_bytes(), mimetypes.guess_type(str(target))[0] or "application/octet-stream")

    def do_POST(self):
        if urlparse(self.path).path != "/api/refresh":
            return self._send(404, {"error": "not found"})
        if not LOCK.acquire(blocking=False):
            return self._send(409, {"error": "refresh already running"})
        try:
            s2_data.fetch(s2_data.LIVE)
            d = s2_data.dataset(s2_data.LIVE)
            (s2_data.LIVE / "demo_dataset.json").write_text(json.dumps(d, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            self._send(200, load("live"))
        except Exception as e:            # offline, no account, server error: the UI keeps the cached snapshot
            traceback.print_exc()
            self._send(502, {"error": f"{type(e).__name__}: {e}"[:400], "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        finally:
            LOCK.release()


def main():
    ap = argparse.ArgumentParser()
    global SCHEDULE_ROOT
    ap.add_argument("--port", type=int, default=8766)
    ap.add_argument("--schedule-root", type=Path, default=SCHEDULE_ROOT)
    args = ap.parse_args()
    port, SCHEDULE_ROOT = args.port, args.schedule_root.resolve()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"S4 app on http://127.0.0.1:{port}/  schedules from {SCHEDULE_ROOT}  (Ctrl+C to stop)")
    server.serve_forever()


if __name__ == "__main__":
    main()
