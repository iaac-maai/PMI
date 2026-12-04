"""Supervise the REV3 jury workspace and the authenticated five-minute R0 replay."""

from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
import signal
import socket
import subprocess
import sys
import time
import webbrowser
from urllib.request import build_opener, ProxyHandler, Request

from services import MODEL_PORT, MODEL_URL, NoRedirect, R0_PORT, ROOT, planning_status, read_local, verify_r0_sources


def port_free(port):
    with socket.socket() as test:
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            test.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            test.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def wait_ready(child, probe, label):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError(f"{label} exited during startup (code {child.returncode}).")
        if probe():
            return
        time.sleep(0.35)
    raise RuntimeError(f"{label} did not become ready in 40 seconds.")


def model_ready(url=MODEL_URL):
    try:
        return json.loads(read_local(url + "health", 1024, 1)) == {"service": "pmi-model-intelligence-rev3"}
    except (OSError, ValueError):
        return False


def stop_owned(child):
    if child.poll() is None:
        try:
            child.send_signal(signal.CTRL_BREAK_EVENT)
            child.wait(timeout=85)
        except (OSError, subprocess.TimeoutExpired):
            print(f"Child PID {child.pid} is still closing. Inspect the console.", file=sys.stderr)


def stop_model(child, token, url):
    if child.poll() is not None:
        return
    try:
        client = build_opener(ProxyHandler({}), NoRedirect())
        request = Request(url + "shutdown", method="POST",
                          headers={"X-Local-Shutdown": token})
        with client.open(request, timeout=1.5):
            pass
        child.wait(timeout=85)
    except (OSError, subprocess.TimeoutExpired):
        print(f"Model Intelligence PID {child.pid} could not be shut down cleanly. Inspect the console.",
              file=sys.stderr)


def launch(stack, *args, token=None, url=MODEL_URL):
    env = None if token is None else {**os.environ, "PMI_REV3_LOCAL_SHUTDOWN": token}
    child = subprocess.Popen([sys.executable, "-B", *args], cwd=ROOT,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, env=env)
    if token is None:
        stack.callback(stop_owned, child)
    else:
        stack.callback(stop_model, child, token, url)
    return child


def main():
    try:
        verify_r0_sources()
        model_port = next((port for port in (MODEL_PORT, MODEL_PORT+1) if port_free(port)), None)
        if model_port is None:
            raise RuntimeError("Both Model Intelligence ports 8780 and 8781 are in use.")
        model_url = f"http://127.0.0.1:{model_port}/"
        with ExitStack() as stack:
            children = []
            if port_free(R0_PORT):
                planning = launch(stack, "-m", "research.implementation.stage5_4d.server",
                                  "--tick", "5", "--port", str(R0_PORT))
                children.append(planning)
                wait_ready(planning, lambda: planning_status()["ready"], "Authenticated R0")
            elif not planning_status()["ready"]:
                raise RuntimeError("Port 8765 is in use by a service that failed the registered R0 checks.")
            model = launch(stack, str(Path(__file__).with_name("workspace_server.py")),
                           "--port", str(model_port), token=secrets.token_urlsafe(24), url=model_url)
            children.append(model)
            wait_ready(model, lambda: model_ready(model_url), "Model Intelligence")
            print(f"Model Intelligence and authenticated R0 ready. Open {model_url}. Ctrl+C stops owned servers.", flush=True)
            edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
            if edge.exists():
                subprocess.Popen([str(edge), "--inprivate", model_url])
            else:
                webbrowser.open(model_url)
            while model.poll() is None:
                if len(children) == 2 and children[0].poll() is not None:
                    print("Authenticated R0 stopped. The Planning tab will show its unavailable state.", flush=True)
                    children.pop(0)
                time.sleep(1)
            raise RuntimeError(f"Model Intelligence exited (code {model.returncode}).")
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Jury startup could not complete. {exc} Use the offline packet if needed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
