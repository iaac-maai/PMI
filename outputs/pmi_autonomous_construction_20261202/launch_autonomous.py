"""Single startup command for the autonomous construction candidate (lead-owned; mirrors Codex's launch_demo.py).

    & .\\.venv\\Scripts\\python.exe -B .\\outputs\\pmi_autonomous_construction_20261202\\launch_autonomous.py [--check-only]

Verifies the registered R0 bytes, authenticates (or starts) the unchanged R0 viewer on 8765, starts the autonomous
construction service on 8783 (Option A interface + construction API + Codex's integrated APIs) and opens Edge.
Codex's own launcher (port 8782) and the preserved REV3 launcher are untouched and can run alongside.
"""

import argparse
import json
from contextlib import ExitStack
from pathlib import Path
import secrets
import subprocess
import sys
import time
import webbrowser

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "dec03_ifc_upload_demo" / "rev3"))
import start as controls  # noqa: E402  (Codex / REV3, unmodified)

URL = "http://127.0.0.1:8783/"


def health():
    try:
        return json.loads(controls.read_local(URL + "health", 1024, 1)) == {"service": "pmi-autonomous-construction-v1"}
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check-only", action="store_true", help="verify services and close owned resources without opening Edge")
    args = parser.parse_args()
    try:
        controls.verify_r0_sources()
        if not controls.port_free(8783):
            raise RuntimeError("Port 8783 is occupied. Inspect the existing listener.")
        with ExitStack() as stack:
            if controls.port_free(8765):
                r0 = controls.launch(stack, "-m", "research.implementation.stage5_4d.server", "--tick", "5", "--port", "8765")
                controls.wait_ready(r0, lambda: controls.planning_status()["ready"], "Authenticated R0")
            elif not controls.planning_status()["ready"]:
                raise RuntimeError("The listener on 8765 could not be authenticated as registered R0.")
            server = controls.launch(stack, str(HERE / "server.py"), token=secrets.token_urlsafe(24), url=URL)
            controls.wait_ready(server, health, "PMI autonomous construction service")
            if args.check_only:
                print("Authenticated R0 and autonomous construction service readiness passed.", flush=True)
                return 0
            print(f"Open {URL}. Ctrl+C stops the services started by this command.", flush=True)
            edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
            if edge.exists():
                subprocess.Popen([str(edge), "--inprivate", URL])
            else:
                webbrowser.open(URL)
            while server.poll() is None:
                time.sleep(1)
            raise RuntimeError(f"Autonomous construction server exited with code {server.returncode}.")
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Startup stopped: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
