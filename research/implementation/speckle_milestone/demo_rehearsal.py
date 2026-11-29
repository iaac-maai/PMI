"""Edge rehearsal of the 3 December 2026 demo on the local fallback viewer.

Runs a fresh controlled milestone bundle (as ``fallback.main`` and ``test_milestone`` do),
serves it on 127.0.0.1 only through ``fallback.build_server`` and drives the installed
Microsoft Edge (Playwright ``channel="msedge"``) through the demo sequence. Each step is
asserted with the same expectations as ``test_milestone.verify_browser`` and captured as a
full-page screenshot under ``outputs/demo_rehearsal/<UTC timestamp>/`` with ``rehearsal_log.json``.

This is an offline rehearsal of a hypothetical fixture. It does not contact Speckle and is
not a live Speckle verification.

    .venv/Scripts/python.exe -B -m research.implementation.speckle_milestone.demo_rehearsal
    .venv/Scripts/python.exe -B -m research.implementation.speckle_milestone.demo_rehearsal --headed --slow-mo 600
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Thread

from pmi_core.application import _read, _run
from .application import MODULE, ROOT, SOURCE_SHA
from .fallback import build_server, workspace

OUTPUT_ROOT = ROOT / "outputs" / "demo_rehearsal"
EDGE_ARGS = ["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
FIXED_LABELS = {"scope": "hypothetical_fixture_only", "real_project_eligible": False, "live_speckle": False}
SCREEN_TEXT_SELECTORS = {
    "title": "title", "notice": "aside.notice", "header_status": "header .status", "heading": "header h1",
    "origin": "#origin", "proof": "#proof", "comparison": "p.comparison", "simulation_note": ".simulation p",
    "model_note": "#model-title + p", "date": "#date", "active": "#active", "complete": "#complete",
    "identity": "#identity", "activity": "#activity", "error": "#error",
}


def fresh_workspace():
    """Create a fresh registered bundle in a temporary folder and return the verified workspace."""
    with TemporaryDirectory(prefix="pmi-demo-rehearsal-") as temporary:
        bundle = Path(temporary) / "bundle"
        _run("fresh milestone application run", [ROOT / ".venv-planning/Scripts/python.exe", "-B", "-m",
                                                  f"{MODULE}.application", "--output", bundle], ROOT)
        data = workspace(bundle)  # raises on any digest or approval-status mismatch
        provenance = _read(bundle / "provenance.json")
    return data, provenance


def screen_texts(page):
    texts = {}
    for key, selector in SCREEN_TEXT_SELECTORS.items():
        locator = page.locator(selector)
        texts[key] = (page.title() if key == "title" else
                      " ".join(locator.first.inner_text().split()) if locator.count() else None)
    texts["element_buttons"] = page.locator("#elements button").all_inner_texts()
    return texts


class Rehearsal:
    def __init__(self, page, folder):
        self.page, self.folder, self.steps = page, folder, []

    def step(self, name, title, action, checks):
        """Run ``action``, evaluate ``checks`` [(label, expected, observe)], screenshot, record."""
        record = {"step": name, "title": title, "checks": [], "passed": False, "error": None}
        try:
            action()
            for label, expected, observe in checks:
                observed = observe()
                ok = expected(observed) if callable(expected) else observed == expected
                record["checks"].append({"check": label, "observed": observed, "passed": bool(ok),
                                         "expected": getattr(expected, "description", expected)})
            record["passed"] = all(check["passed"] for check in record["checks"])
        except Exception as error:  # recorded, then reported as a failed step
            record["error"] = f"{type(error).__name__}: {error}"
        try:
            shot = f"{name}.png"
            self.page.screenshot(path=str(self.folder / shot), full_page=True)
            record["screenshot"] = shot
        except Exception as error:
            record["screenshot"] = None
            record["error"] = (record["error"] or "") + f" | screenshot failed: {error}"
        try:
            record["screen_texts"] = screen_texts(self.page)
        except Exception as error:
            record["screen_texts"] = {"error": str(error)}
        self.steps.append(record)
        print(f"[{'PASS' if record['passed'] else 'FAIL'}] {name}: {title}"
              + (f" ({record['error']})" if record["error"] else ""), flush=True)
        return record["passed"]


def positive(value):
    return value > 0
positive.description = "> 0"


def run(page, folder, url):
    count = lambda selector: (lambda: page.locator(selector).count())
    attr = lambda selector, name: (lambda: page.locator(selector).get_attribute(name))
    text = lambda selector: (lambda: page.locator(selector).inner_text())
    r = Rehearsal(page, folder)

    def load():
        page.goto(url)
        page.wait_for_function("document.querySelector('#model').data?.length === 3", timeout=60_000)
    if not r.step("01_loaded", "Viewer loaded with model, Gantt and dependencies", load, [
            ("3D model traces", 3, lambda: page.evaluate("document.querySelector('#model').data.length")),
            ("element buttons", 3, count("#elements button")),
            ("Gantt rows", 21, count("#gantt .row")),
            ("dependency edges", 26, count("#gantt .edge")),
            ("error banner empty", "", text("#error"))]):
        return r.steps  # later steps depend on a loaded viewer

    r.step("02_activity_to_element", "Activity -> element: Enter on first Gantt row",
           lambda: page.locator("#gantt .row").first.press("Enter"), [
               ("pressed element buttons", 1, count("#elements button[aria-pressed=true]")),
               ("selected rows", 1, count("#gantt .row.selected"))])
    r.step("03_element_to_activities", "Element -> activities: click first element button",
           lambda: page.locator("#elements button").first.click(), [
               ("related Gantt rows", 7, count("#gantt .row.related")),
               ("pressed element buttons", 1, count("#elements button[aria-pressed=true]"))])
    r.step("04_cpm_mode", "Switch to CPM mode", lambda: page.locator("#cpm").click(), [
        ("CPM critical bars", positive, count("#gantt .bar.critical")),
        ("CPM button pressed", "true", attr("#cpm", "aria-pressed")),
        ("Gantt rows", 21, count("#gantt .row"))])
    r.step("05_cpsat_mode", "Switch to CP-SAT mode", lambda: page.locator("#cp_sat").click(), [
        ("CP-SAT button pressed", "true", attr("#cp_sat", "aria-pressed")),
        ("critical bars hidden", 0, count("#gantt .bar.critical")),
        ("Gantt rows", 21, count("#gantt .row"))])
    r.step("06_final_playback", "Scrub playback to the end",
           lambda: page.locator("#scrub").evaluate(
               "el => {el.value = el.max; el.dispatchEvent(new Event('input'));}"), [
               ("completed counter", "21 completed", text("#complete")),
               ("active counter", "0 active", text("#active"))])
    return r.steps


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--headed", action="store_true", help="show the Edge window (live practice)")
    parser.add_argument("--slow-mo", type=int, default=0, metavar="MS", help="delay between browser actions")
    args = parser.parse_args(argv)

    started = datetime.now(timezone.utc)
    folder = OUTPUT_ROOT / started.strftime("%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True, exist_ok=False)
    log = {"timestamp_utc": started.isoformat(), **FIXED_LABELS,
           "note": "Offline rehearsal of the local fallback viewer on a hypothetical fixture; "
                   "not a live Speckle verification and not engineering approval.",
           "mode": {"headed": args.headed, "slow_mo_ms": args.slow_mo}, "steps": [], "passed": False}
    exit_code, message = 1, "rehearsal did not complete"
    server = thread = browser = playwright = None
    try:
        data, provenance = fresh_workspace()
        status = data["viewer"]["status"]
        log["bundle_provenance"] = {
            "digest_checks": "fallback.workspace: source.ifc, scheduled.ifc, viewer.json, schedule.json verified",
            "registered_source_ifc_sha256": SOURCE_SHA, "provenance_json": provenance,
            "viewer_status": {key: status.get(key) for key in
                              ("ApprovalStatus", "PendingApprovalCount", "RealProjectEligible", "ScheduleSha256")},
            "origin_label": data["origin"], "comparison_label": data["comparison"]}
        log["makespan"] = {"workspace_proof": data["proof"]}

        from playwright.sync_api import sync_playwright
        server = build_server(data, 0)
        host, port = server.server_address[:2]
        if host != "127.0.0.1":
            raise RuntimeError(f"server not bound to loopback: {host}")
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{port}"
        log["server_url"] = url
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(channel="msedge", headless=not args.headed,
                                             slow_mo=args.slow_mo, args=EDGE_ARGS)
        log["edge_version"] = browser.version
        page = browser.new_page(viewport={"width": 1550, "height": 1050})
        log["steps"] = run(page, folder, url)
        if log["steps"]:
            log["makespan"]["proof_text_on_page"] = log["steps"][0].get("screen_texts", {}).get("proof")
        failed = [step["step"] for step in log["steps"] if not step["passed"]]
        if len(log["steps"]) != 6:
            failed.append(f"only {len(log['steps'])}/6 steps ran")
        log["passed"] = not failed
        exit_code, message = (0, "all 6 rehearsal steps passed") if not failed else (
            1, "rehearsal FAILED: " + ", ".join(failed))
    except Exception as error:
        message = f"rehearsal ERROR: {type(error).__name__}: {error}"
        log["error"] = message
    finally:
        for close in (lambda: browser and browser.close(), lambda: playwright and playwright.stop(),
                      lambda: server and server.shutdown(), lambda: thread and thread.join(10),
                      lambda: server and server.server_close()):
            try:
                close()
            except Exception as error:
                log.setdefault("shutdown_errors", []).append(str(error))
        log["finished_utc"] = datetime.now(timezone.utc).isoformat()
        log["result"] = message
        (folder / "rehearsal_log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    print(message, flush=True)
    print(f"output: {folder}", flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
