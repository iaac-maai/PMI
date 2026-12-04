"""Start the Construction Impact workspace and authenticate the controlled R0 viewer."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from secrets import token_urlsafe
import subprocess
import sys
import time
import webbrowser

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent / "dec03_ifc_upload_demo" / "rev3"))
import start as controls

import os
PORT = int(os.environ.get("PMI_DI2_PORT", "8860"))
URL = f"http://127.0.0.1:{PORT}/"


def ready(url=URL):
    try:
        health = json.loads(controls.read_local(url + "health", 1024, 1))
        return health == {"service": "pmi-construction-impact/1"}
    except (OSError, ValueError):
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="verify readiness without opening the browser")
    parser.add_argument("--port", type=int, default=PORT, help="local port (default 8860 or PMI_DI2_PORT); the next port is tried if it is occupied")
    parser.add_argument("--no-r0", action="store_true", help="do not start or check the R0 viewer on 8765; Decision Intelligence does not use it")
    args = parser.parse_args()
    try:
        if not args.no_r0:
            controls.verify_r0_sources()
        base = args.port
        port = next((candidate for candidate in (base, base + 1) if controls.port_free(candidate)), None)
        if port is None:
            raise RuntimeError(f"Impact ports {base} and {base + 1} are occupied. Inspect the existing listeners.")
        url = f"http://127.0.0.1:{port}/"
        with ExitStack() as stack:
            if args.no_r0:
                print("R0 viewer not started or checked (--no-r0).", flush=True)
            elif controls.port_free(8765):
                reference = controls.launch(stack, "-m", "research.implementation.stage5_4d.server", "--tick", "5", "--port", "8765")
                controls.wait_ready(reference, lambda: controls.planning_status()["ready"], "Authenticated R0")
            elif not controls.planning_status()["ready"]:
                raise RuntimeError("The existing listener on 8765 could not be authenticated as registered R0.")
            impact = controls.launch(stack, str(HERE / "impact_server.py"), "--port", str(port),
                                     token=token_urlsafe(24), url=url)
            controls.wait_ready(impact, lambda: ready(url), "Construction Impact")
            if args.check_only:
                print("Construction Impact readiness passed" + (" (R0 not checked)." if args.no_r0 else " with authenticated R0."), flush=True)
                return 0
            edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
            if edge.exists():
                subprocess.Popen([str(edge), "--inprivate", url])
            else:
                webbrowser.open(url)
            print(f"Open {url}. Ctrl+C stops services owned by this command.", flush=True)
            while impact.poll() is None:
                time.sleep(1)
            raise RuntimeError(f"Construction Impact service exited with code {impact.returncode}.")
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Startup stopped: {exc}", file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
