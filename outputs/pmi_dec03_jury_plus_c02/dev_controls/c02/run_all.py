"""Run every candidate developer suite and keep the logs. Usage (from the candidate): python -B dev_controls/c02/run_all.py
Each server-based suite gets its own fresh, disposable store. Logs and results: dev_controls/c02/regression/."""
import json, os, re, subprocess, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "dev_controls" / "c02" / "regression"
OUT.mkdir(exist_ok=True)
ISO = "dev_controls/c02/run_isolated.py"
UNIT = ["test_change_requests", "test_memory_api", "test_project_memory", "test_live_inference", "test_jury_plus", "test_impact_candidate", "test_architecture_ifc", "test_cr_controls"]
SUITES = [
    ("unit", ["-m", "unittest", *UNIT]),
    ("workflow_browser", ["dev_controls/c02/browser_suite.py", "8831"]),
    ("correction_1920", [ISO, "8832", "dev_controls/correction_suite.py", "{port}", "1920"]),
    ("correction_1600", [ISO, "8832", "dev_controls/correction_suite.py", "{port}", "1600"]),
    ("correction_1366", [ISO, "8832", "dev_controls/correction_suite.py", "{port}", "1366"]),
    ("correction_identical", [ISO, "8832", "dev_controls/correction_suite.py", "{port}", "negative"]),
    ("jury_plus_browser", [ISO, "8833", "dev_controls/jury_plus_browser_suite.py", str(OUT / "jury_plus"), "{port}"]),
    ("connector_checks", [ISO, "8834", "dev_controls/connector_checks.py", "{port}"]),
    ("connector_browser", [ISO, "8835", "dev_controls/connector_browser_check.py", "{port}"]),
    ("reverse_comparison", [ISO, "8836", "dev_controls/c02/reverse_check.py", "{port}"]),
    ("r0_route", [ISO, "8837", "dev_controls/r0_check.py", "{port}"]),
]


def main():
    only = set(sys.argv[1:])
    results = []
    for name, args in SUITES:
        if only and name not in only:
            continue
        started = time.time()
        proc = subprocess.run([sys.executable, "-B", "-W", "ignore::ResourceWarning", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env={**os.environ, "PYTHONIOENCODING": "utf-8", "PMI_MEMORY_DIR": tempfile.mkdtemp(prefix="pmi-c02-all-")}, timeout=900)
        text = proc.stdout + ("\n--- stderr ---\n" + proc.stderr if proc.stderr else "")
        (OUT / f"{name}.log").write_text(text, encoding="utf-8")
        summary = [line for line in text.splitlines() if re.search(r"^Ran \d+|^OK|^FAILED|\d+ passed, \d+ failed|^\d+ / \d+|\d+ true of \d+", line.strip())]
        row = {"suite": name, "exit": proc.returncode, "seconds": round(time.time() - started), "summary": summary[-3:]}
        results.append(row)
        print(json.dumps(row), flush=True)
    (OUT / "results.json").write_text(json.dumps(results, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
