"""Authenticated R0 through the new route: start R0 (as the launcher does) and the website, then verify status, viewer, Gantt and playback.
Developer check. Usage (from the candidate): python -B dev_controls/c02/r0_auth_check.py <web port>      Exit 0 only if every check passes."""
import os, sys, tempfile, time
from contextlib import ExitStack
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(ROOT.parent / "dec03_ifc_upload_demo" / "rev3"))
import start as controls  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"


def main():
    port = int(sys.argv[1])
    os.environ["PMI_MEMORY_DIR"] = tempfile.mkdtemp(prefix="pmi-c02-r0-")
    results = []

    def check(name, ok, detail=""):
        results.append(bool(ok))
        print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  [{str(detail)[:300]}]"), flush=True)

    controls.verify_r0_sources()
    with ExitStack() as stack:
        if controls.port_free(8765):
            reference = controls.launch(stack, "-m", "research.implementation.stage5_4d.server", "--tick", "5", "--port", "8765")
            controls.wait_ready(reference, lambda: controls.planning_status()["ready"], "Authenticated R0")
            print("R0 started by this check on 8765")
        else:
            print("Using the listener already on 8765")
        check("R0 service authenticated as registered R0", controls.planning_status()["ready"])
        url = f"http://127.0.0.1:{port}/"
        web = controls.launch(stack, str(ROOT / "impact_server.py"), "--port", str(port), token="c02-r0-check", url=url)

        def up():
            try:
                return bool(controls.read_local(url + "health", 1024, 1))
            except (OSError, ValueError):
                return False

        controls.wait_ready(web, up, "website")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=EDGE, headless=True)
            page = browser.new_page(viewport={"width": 1600, "height": 900})
            page.goto(url); page.wait_for_timeout(800); page.click("#nav-enter"); page.wait_for_timeout(1000)
            page.click("#tab-ai"); page.click("#ai-open-r0"); page.wait_for_timeout(8000)
            view = page.inner_text("#view-plan")
            check("route shows authenticated R0 ready", "authenticated r0 replay is ready" in view.lower(), view)
            frames = [f for f in page.frames if ":8765" in f.url]
            check("registered viewer embedded from port 8765", len(frames) == 1, [f.url for f in page.frames])
            if frames:
                frame = frames[0]
                frame.wait_for_selector("#gantt g.row", timeout=60000)
                rows = frame.eval_on_selector_all("#gantt g.row", "els => els.length")
                proof = frame.inner_text("#proof")
                check("Gantt rows and proof line present (21 activities)", rows == 21 and "OPTIMAL" in proof, (rows, proof))
                traces = frame.evaluate("(document.getElementById('model').data || []).length")
                check("3D structural model drawn", traces > 0, traces)
                before = (frame.inner_text("#date"), frame.input_value("#scrub"))
                frame.click("#play"); page.wait_for_timeout(4000); frame.click("#play")
                after = (frame.inner_text("#date"), frame.input_value("#scrub"))
                check("playback advances", before != after, (before, after))
                print("rows", rows, "|", proof, "| playback", before, "->", after)
                page.screenshot(path=str(ROOT / "dev_controls" / "c02" / "regression" / "r0_authenticated_1600x900.png"))
            browser.close()
    print(f"{sum(results)} / {len(results)}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
