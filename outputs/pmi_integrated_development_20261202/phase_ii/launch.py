"""Start the isolated Phase II service and authenticate the existing R0 entry point."""

import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import secrets
import subprocess
import sys
import time
import webbrowser


HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from launch_demo import controls


URL = "http://127.0.0.1:8783/"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--ui", choices=("option-a", "rev3"), default="option-a")
    args = parser.parse_args()
    try:
        controls.verify_r0_sources()
        if not controls.port_free(8783):
            raise RuntimeError("Port 8783 is occupied.")
        with ExitStack() as stack:
            if controls.port_free(8765):
                r0 = controls.launch(stack, "-m", "research.implementation.stage5_4d.server",
                                     "--tick", "5", "--port", "8765")
                controls.wait_ready(r0, lambda: controls.planning_status()["ready"], "Authenticated R0")
                print("Authenticated R0 started by this run.", flush=True)
            elif controls.planning_status()["ready"]:
                print("Existing authenticated R0 reused.", flush=True)
            else:
                raise RuntimeError("The listener on 8765 failed authenticated R0 checks.")
            server = controls.launch(stack, str(HERE / "service_v2.py"), "--ui", args.ui,
                                     token=secrets.token_urlsafe(24), url=URL)

            def health():
                try:
                    result = json.loads(controls.read_local(URL + "api/v2/research", 8192, 1))
                    return result["schema_version"] == "pmi-phase-ii-snapshot/1"
                except (OSError, ValueError, KeyError):
                    return False

            controls.wait_ready(server, health, "Phase II service")
            print(f"Phase II and authenticated R0 ready. {URL}", flush=True)
            if args.check_only:
                return 0
            edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
            if edge.exists():
                subprocess.Popen([str(edge), "--inprivate", URL])
            else:
                webbrowser.open(URL)
            while server.poll() is None:
                time.sleep(1)
            raise RuntimeError(f"Phase II stopped with code {server.returncode}.")
    except KeyboardInterrupt:
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Startup blocked. {exc} Use the previous launcher or the offline package.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
