"""Run one developer harness against a candidate server with its own fresh, disposable store.

    python -B dev_controls/c02/run_isolated.py <port> <script> [args...]      ('{port}' in args is replaced by the port)"""
import os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    port, script, args = sys.argv[1], sys.argv[2], [a.replace("{port}", sys.argv[1]) for a in sys.argv[3:]]
    store = tempfile.mkdtemp(prefix="pmi-c02-iso-")
    server = subprocess.Popen([sys.executable, "-B", "impact_server.py", "--port", port], cwd=ROOT, env={**os.environ, "PMI_MEMORY_DIR": store}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/memory/roles", timeout=2); break
            except Exception:  # noqa: BLE001 - waiting for the listener
                time.sleep(0.5)
        return subprocess.run([sys.executable, "-B", script, *args], cwd=ROOT).returncode
    finally:
        server.terminate(); server.wait(20); shutil.rmtree(store, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
