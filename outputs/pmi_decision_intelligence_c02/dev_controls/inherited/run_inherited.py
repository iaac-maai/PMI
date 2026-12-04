"""Run the inherited suites that c01 left out, each against its own server with disposable Project Memory and connector state.

    python -B dev_controls/inherited/run_inherited.py [suite ...]

The authenticated R0 route check is not part of this runner: port 8765 belongs to whoever started it."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
SUITES = [  # name, port, script, arguments ({port} is replaced)
    ("correction_1920", 8865, "dev_controls/correction_suite.py", ["{port}", "1920"]),
    ("correction_1600", 8865, "dev_controls/correction_suite.py", ["{port}", "1600"]),
    ("correction_1366", 8865, "dev_controls/correction_suite.py", ["{port}", "1366"]),
    ("correction_identical", 8865, "dev_controls/correction_suite.py", ["{port}", "negative"]),
    ("jury_plus_browser", 8866, "dev_controls/jury_plus_browser_suite.py", [str(OUT / "jury_plus"), "{port}"]),
    ("connector_checks", 8867, "dev_controls/connector_checks.py", ["{port}"]),
    ("connector_browser", 8868, "dev_controls/connector_browser_check.py", ["{port}"]),
    ("reverse_comparison", 8869, "dev_controls/inherited/reverse_check.py", ["{port}"]),
]


def run(name, port, script, args):
    store = tempfile.mkdtemp(prefix="pmi-di2-inherited-")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1", "PMI_DI2_MEMORY_DIR": os.path.join(store, "memory"), "PMI_DI2_STATE_DIR": os.path.join(store, "state")}
    server = subprocess.Popen([sys.executable, "-B", "impact_server.py", "--port", str(port)], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    started = time.time()
    try:
        for _ in range(120):
            if server.poll() is not None:
                return {"suite": name, "exit": "server did not start", "summary": []}
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/memory/roles", timeout=2)
                break
            except OSError:
                time.sleep(0.5)
        proc = subprocess.run([sys.executable, "-B", script, *[a.replace("{port}", str(port)) for a in args]], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        text = proc.stdout + ("\n--- stderr ---\n" + proc.stderr if proc.stderr else "")
        (OUT / f"{name}.log").write_text(text, encoding="utf-8")
        summary = [line.strip() for line in text.splitlines() if re.search(r"passed|failed|true of|^\d+ / \d+|FAIL|Traceback|Error", line)]
        return {"suite": name, "exit": proc.returncode, "seconds": round(time.time() - started), "summary": summary[-4:]}
    finally:
        server.terminate()
        server.wait(20)
        shutil.rmtree(store, ignore_errors=True)


def main():
    only = set(sys.argv[1:])
    results = []
    for suite in SUITES:
        if only and suite[0] not in only:
            continue
        row = run(*suite)
        results.append(row)
        print(json.dumps(row), flush=True)
    (OUT / ("results.json" if not only else "results_selected.json")).write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
