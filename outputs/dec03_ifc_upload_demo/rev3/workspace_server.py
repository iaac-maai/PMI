"""Serve only the REV3 interface over the existing local upload implementation."""

import argparse
from hmac import compare_digest
import json
import os
from pathlib import Path
import signal
import sys
from threading import Thread

from services import MODEL_PORT, planning_status


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from server import Handler, ThreadingHTTPServer


class CandidateHandler(Handler):
    def do_POST(self):
        if self.path != "/shutdown":
            return super().do_POST()
        token = self.server.shutdown_token
        given = self.headers.get("X-Local-Shutdown", "")
        if not self.local() or not token or not compare_digest(given.encode(), token.encode()):
            self.error(404, "Local route not found.")
            return
        self.send(202, b'{"closing":true}')
        Thread(target=self.server.shutdown, daemon=True).start()

    def do_GET(self):
        if not self.local():
            return super().do_GET()
        if self.path == "/health":
            self.send(200, b'{"service":"pmi-model-intelligence-rev3"}')
        elif self.path == "/planning-status":
            self.send(200, json.dumps(planning_status()).encode())
        else:
            own = {
                "/": ("index.html", "text/html"),
                "/app.js": ("app.js", "text/javascript"),
                "/style.css": ("style.css", "text/css"),
            }
            if self.path in own:
                filename, kind = own[self.path]
                self.send(200, (HERE / filename).read_bytes(), kind + "; charset=utf-8")
            else:
                super().do_GET()


class CandidateServer(ThreadingHTTPServer):
    daemon_threads = False  # let an in-flight upload finish during a normal shutdown
    shutdown_token = ""


def interrupt(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=MODEL_PORT)
    args = parser.parse_args()
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, interrupt)
    with CandidateServer(("127.0.0.1", args.port), CandidateHandler) as server:
        server.shutdown_token = os.environ.pop("PMI_REV3_LOCAL_SHUTDOWN", "")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
