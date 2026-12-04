"""Developer browser suite for Decision Intelligence (real Edge, real clicks, disposable store, own port).

    python -B dev_controls/di/browser_suite.py [port]

Writes screenshots and results.json beside this file. Developer evidence only: not an independent verification."""
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8863
BASE = f"http://127.0.0.1:{PORT}/"
STORE = tempfile.mkdtemp(prefix="pmi-di-browser-")
RESULTS, CONSOLE = [], []
SIZES = [(1920, 1080), (1600, 900), (1366, 768)]


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  :: {str(detail)[:300]}"), flush=True)


def call(method, path, body=None, role="project_manager", headers=None):
    h = {"X-PMI-Demo-Role": role, **(headers or {})}
    data = None
    if isinstance(body, bytes):
        data, h["Content-Type"] = body, "application/octet-stream"
    elif body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    with urllib.request.urlopen(urllib.request.Request(BASE + "api/v1/" + path, data=data, headers=h, method=method), timeout=400) as r:
        return json.loads(r.read())


def settle(page):
    page.wait_for_function("() => window.PMIDecision && !window.PMIDecision.state().loading", timeout=300000)
    time.sleep(0.6)


def open_role(browser, role, size=(1600, 900)):
    context = browser.new_context(viewport={"width": size[0], "height": size[1]})
    page = context.new_page()
    page.set_default_timeout(90000)
    page.on("pageerror", lambda e: CONSOLE.append(f"{role}: pageerror {e}"))
    page.on("console", lambda m: CONSOLE.append(f"{role}: {m.text}") if m.type == "error" and "status of 4" not in m.text else None)
    context.add_init_script(f"sessionStorage.setItem('pmi-demo-role', '{role}'); sessionStorage.setItem('pmi-actor', '{role} tester');")
    page.goto(BASE)
    page.wait_for_load_state("load")
    page.click("#skip")
    page.click("#tab-decide")
    settle(page)
    if role != "client":  # this candidate opens on the geometry assessment; the suite exercises the project-revision workflow
        page.click("#di-mode-revision")
        settle(page)
    return context, page


def demo(page):
    page.click("#di-mode-synthetic")
    page.wait_for_selector("#di-cards .di-card[data-alternative='SYN-D']")
    settle(page)


def statuses(page):
    return page.eval_on_selector_all("#di-cards .di-card", "cards => Object.fromEntries(cards.map(c => [c.dataset.alternative, c.dataset.status]))")


def text(page, selector):
    return page.eval_on_selector(selector, "e => e.textContent")


def thread_status(page, alternative):
    return page.eval_on_selector_all(".di-thread[data-thread]", f"list => (list.find(t => t.dataset.thread.endsWith('|{alternative}')) || {{dataset: {{}}}}).dataset.status || null")


def act(page, alternative, action, why="", who=""):
    box = page.locator(f".di-thread[data-thread$='|{alternative}']").first
    if why:
        box.locator("input.di-why-input").fill(why)
    if who:
        box.locator("input.di-assignee").fill(who)
    box.locator(f"button[data-action='{action}']").click()
    time.sleep(1.5)


def layout(page, label):
    wide = page.evaluate("() => [...document.querySelectorAll('#view-decide, #view-decide *')].filter(e => !e.closest('.di-scroll') && e.getBoundingClientRect().right > innerWidth + 1).slice(0, 4).map(e => e.tagName + '.' + e.className)")
    check(f"{label}: nothing runs past the right edge", not wide, wide)


def shot(page, name, selector=None):
    if selector:
        page.eval_on_selector(selector, "e => e.scrollIntoView({block: 'start'})")
        time.sleep(0.4)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def synthetic_loop(browser, pid):
    pm_ctx, pm = open_role(browser, "project_manager")
    check("project manager sees the Decision Intelligence tab", pm.is_visible("#tab-decide"))
    demo(pm)
    check("hypothetical banner is shown", "HYPOTHETICAL DEMONSTRATION" in text(pm, "#di-hypothetical"))
    check("no 3D viewer is attached to the hypothetical scenario", pm.locator("#di-models").count() == 0)
    s = statuses(pm)
    check("balanced: precast leads; gate, missing data and context are visible", s["SYN-D"] == "leads" and s["SYN-F"] == "not_feasible" and s["SYN-G"] == "unavailable_objective" and s["SYN-ORIG"] == "context", s)
    check("missing carbon says Unavailable, not zero", "Unavailable" in text(pm, ".di-card[data-alternative='SYN-G'] .di-values"))
    for policy, leader in (("cost", "SYN-B"), ("environment", "SYN-C"), ("time", "SYN-D")):
        pm.check(f"#di-policy-{policy}")
        pm.wait_for_selector(f"#di-cards .di-card[data-alternative='{leader}'][data-status='leads']")
        check(f"policy {policy}: {leader} leads", True)
    pm.eval_on_selector("#di-weight-cost", "e => { e.value = 80; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    pm.eval_on_selector("#di-weight-environment", "e => { e.value = 10; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    pm.eval_on_selector("#di-weight-time", "e => { e.value = 10; e.dispatchEvent(new Event('input', {bubbles: true})); }")
    time.sleep(1.2)
    check("sliders switch to custom and show normalised shares", pm.is_checked("#di-policy-custom") and text(pm, "#di-share-cost") == "80%" and "Cost 80%" in pm.get_attribute("#di-weightbar", "aria-label"))
    check("previews wrote nothing", call("GET", f"decision/projects/{pid}/snapshots")["snapshots"] == [])
    pm.check("#di-lock-construction_method")
    pm.wait_for_selector(".di-card[data-alternative='SYN-D'][data-status='excluded_by_limit']")
    check("locked construction method excludes the precast option, still visible with its reason", "locked requirement" in text(pm, ".di-card[data-alternative='SYN-D'] .di-why"))
    pm.uncheck("#di-lock-construction_method")
    pm.fill("#di-c-completion_date", "2027-06-01")
    pm.wait_for_selector("#di-verdict.none")
    check("a hard completion date gives no recommendation", "No alternative" in text(pm, "#di-verdict"))
    pm.fill("#di-c-completion_date", "")
    pm.check("#di-policy-balanced")
    pm.wait_for_selector(".di-card[data-alternative='SYN-D'][data-status='leads']")
    pm.fill("#di-c-max_budget", "190000")
    time.sleep(1)
    pm.click(".di-point[data-point='SYN-C']")
    check("clicking a point on the trade-off map explains that alternative", "Lower-carbon concrete" in text(pm, "#di-explain h3"))
    check("no geometry or programme is claimed for it", "Geometry: none" in text(pm, "#di-linkage") and "No scheduling calculation" in text(pm, "#di-linkage"))
    check("selection needs a recorded evaluation first", pm.locator("#di-select").count() == 0)
    pm.click("#di-record")
    pm.wait_for_selector("#di-select")
    check("evaluation recorded", "Recorded evaluation CMP-" in text(pm, "#di-verdict"))
    pm.fill("#di-rationale", "Lowest carbon with an acceptable cost for this demonstration.")
    pm.click("#di-select")
    pm.wait_for_selector("#di-message:has-text('acknowledge'), #di-message:has-text('Confirm that you have read')")
    check("selection without acknowledging limitations is refused", thread_status(pm, "SYN-C") is None)
    pm.check("#di-ack")
    pm.click("#di-select")
    pm.wait_for_selector(".di-thread[data-status='selected']")
    act(pm, "SYN-C", "assign_verification", who="Structural reviewer")
    check("assigned to the professional", thread_status(pm, "SYN-C") == "awaiting_professional")

    client_ctx, client = open_role(browser, "client")
    check("client sees nothing before submission", "Nothing has been submitted" in text(client, "#di-client"))
    client_ctx.close()

    pro_ctx, pro = open_role(browser, "professional")
    demo(pro)
    check("professional cannot record evaluations", pro.is_disabled("#di-record"))
    act(pro, "SYN-C", "professional_accept")
    check("acceptance without a reason is refused", thread_status(pro, "SYN-C") == "awaiting_professional")
    act(pro, "SYN-C", "professional_accept", why="Acceptable as a demonstration choice.")
    check("professional accepted", thread_status(pro, "SYN-C") == "professional_accepted")
    pro_ctx.close()

    pm.click("#tab-mem")
    pm.click("#tab-decide")
    settle(pm)
    demo(pm)
    act(pm, "SYN-C", "submit_to_client")
    check("submitted to the client", thread_status(pm, "SYN-C") == "with_client")

    client_ctx, client = open_role(browser, "client")
    body = text(client, "#di-client")
    check("client view is simplified and labelled hypothetical", "HYPOTHETICAL" in body and "Alternatives that were compared" in body and "Rate" not in body and "SHA" not in body)
    layout(client, "client 1600x900")
    shot(client, "client_1600")
    act(client, "SYN-C", "client_approve", why="We prefer the lower-carbon direction.")
    client.wait_for_selector(".di-thread[data-status='client_approved']")
    check("client approval recorded", thread_status(client, "SYN-C") == "client_approved")
    client_ctx.close()

    pm.click("#tab-mem")
    pm.click("#tab-decide")
    settle(pm)
    demo(pm)
    check("decision survives a reload of the workspace", thread_status(pm, "SYN-C") == "client_approved")
    check("history chain intact", "History chain: intact" in text(pm, "#di-decide"))
    activity = call("GET", f"memory/projects/{pid}/activity")["activity"]
    check("every step is in Project Memory activity", sum(1 for r in activity if r["kind"] == "decision_intelligence") == 6, [r["summary"] for r in activity if r["kind"] == "decision_intelligence"])
    for width, height in SIZES:
        pm.set_viewport_size({"width": width, "height": height})
        time.sleep(0.8)
        layout(pm, f"demonstration {width}x{height}")
        for name, selector in (("priorities", "#di-priorities"), ("alternatives", "#di-alternatives"), ("compare", "#di-compare"), ("pareto", "#di-pareto"), ("explain", "#di-detail"), ("decide", "#di-decide")):
            shot(pm, f"demo_{width}_{name}", selector)
    pm_ctx.close()


def real_loop(browser, pid):
    pm_ctx, pm = open_role(browser, "project_manager")
    pm.wait_for_selector("#di-models[data-ready='true']", timeout=300000)
    check("default pair is the registered baseline and the latest revision", pm.input_value("#di-rev-a") == "REV-0001" and pm.input_value("#di-rev-b") == "REV-0003")
    pm.select_option("#di-rev-b", "REV-0002")
    settle(pm)
    pm.wait_for_selector("#di-models[data-ready='true']:has-text('REV-0002')", timeout=300000)
    check("both registered revisions are shown in 3D", pm.locator("#di-models canvas, #di-models .js-plotly-plot").count() >= 2 and "REV-0001" in text(pm, "#di-models") and "REV-0002" in text(pm, "#di-models"))
    check("consequences are withheld until a comparison is stored", pm.locator("#di-no-comparison").count() == 1 and pm.locator("#di-consequences").count() == 0)
    pm.click("#di-compare-now")
    pm.wait_for_selector("#di-consequences", timeout=400000)
    settle(pm)
    pm.wait_for_selector("#di-models[data-ready='true']", timeout=300000)
    check("consequences, quantities and RIBA stages appear from the stored comparison", pm.locator("#di-volumes tr").count() > 1 and pm.locator("#di-riba tr").count() > 1)
    check("no programme is inferred", "No programme has been declared" in text(pm, "#di-context"))
    unavailable = text(pm, "#di-unavailable")
    check("all three objectives are unavailable with reason, input, responsible and status", unavailable.count("Unavailable") >= 3 and "Required input" in unavailable and "Responsible" in unavailable and "Qualification status" in unavailable)
    check("no chart, ranking or recommendation for real data", pm.locator("#di-bars, #di-pareto, #di-sensitivity").count() == 0 and pm.locator("#di-verdict.none").count() == 1)
    check("generation is explained as unavailable", "does not generate alternative responses" in text(pm, "#di-generation"))
    check("no synthetic content leaks into the project view", "SYN-" not in text(pm, "#di-results") and pm.locator("#di-hypothetical").count() == 0)
    for width, height in SIZES:
        pm.set_viewport_size({"width": width, "height": height})
        time.sleep(1)
        layout(pm, f"project {width}x{height}")
        for name, selector in (("context", "#di-context"), ("unavailable", "#di-alternatives")):
            shot(pm, f"real_{width}_{name}", selector)
    pm_ctx.close()

    pro_ctx, pro = open_role(browser, "professional")
    pro.wait_for_selector("#di-proposal")
    pro.select_option("#di-rev-b", "REV-0002")
    settle(pro)
    pro.wait_for_selector("#di-proposal")
    pro.click("#di-proposal > summary")
    pro.fill("#di-p-title", "Sequence the added storey separately")
    pro.fill("#di-p-description", "Pour the new level after the lower frame is released.")
    pro.fill("#di-p-value", "level by level")
    pro.select_option("#di-p-geometry", "REV-0003")
    pro.click("#di-p-submit")
    pro.wait_for_selector("#di-cards .di-card[data-alternative^='ALT-001']")
    check("professional proposal appears, unresolved and without values", pro.get_attribute(".di-card[data-alternative^='ALT-001']", "data-status") == "unresolved")
    pro.wait_for_selector("#di-models[data-ready='true']", timeout=300000)
    pro.click(".di-card[data-alternative^='ALT-001'] button[data-show]")
    pro.wait_for_selector("#di-models:has-text('REV-0003')", timeout=300000)
    check("3D changes only to the proposal's own registered geometry", "REV-0003" in text(pro, "#di-linkage"))
    pro_ctx.close()


def main():
    env = {**os.environ, "PMI_DI2_MEMORY_DIR": STORE, "PMI_DI2_STATE_DIR": os.path.join(STORE, "state")}
    log = open(HERE / "server.log", "w")
    server = subprocess.Popen([sys.executable, "-B", "impact_server.py", "--port", str(PORT)], cwd=ROOT, env=env, stdout=log, stderr=log)
    try:
        for _ in range(120):
            try:
                call("GET", "memory/roles")
                break
            except Exception:  # noqa: BLE001 - waiting for the listener
                time.sleep(0.5)
        real = call("POST", "memory/projects", {"name": "DI project (Ahmed V1-V3)"})["project_id"]
        for i in (1, 2, 3):
            call("POST", f"memory/projects/{real}/revisions", (M / f"PMI_Multistorey_V{i}.ifc").read_bytes(), headers={"X-File-Name": f"PMI_Multistorey_V{i}.ifc"})
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=EDGE, headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            for name, scenario in (("synthetic", synthetic_loop), ("project revisions", real_loop)):
                try:
                    scenario(browser, real)
                except Exception as exc:  # noqa: BLE001 - record where the run stopped
                    check(f"{name} suite completed without a harness error", False, f"{type(exc).__name__}: {exc}")
                    for i, context in enumerate(browser.contexts):
                        for page in context.pages:
                            page.screenshot(path=str(SHOTS / f"zz_failure_{i}.png"))
                        context.close()
            browser.close()
        check("no page errors or console errors", not CONSOLE, CONSOLE[:5])
    finally:
        server.terminate()
        server.wait(20)
        log.close()
    failed = [r for r in RESULTS if r["result"] == "FAIL"]
    (HERE / "results.json").write_text(json.dumps({"passed": len(RESULTS) - len(failed), "failed": len(failed), "checks": RESULTS, "console": CONSOLE}, indent=1), encoding="utf-8")
    print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
