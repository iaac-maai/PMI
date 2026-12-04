import sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1] if len(sys.argv) > 1 else "8799"
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True)
    pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/#mem"); pg.wait_for_timeout(1500)
    pg.click("#nav-enter") if pg.is_visible("#nav-enter") else None
    pg.wait_for_timeout(1500)
    pg.click("#tab-mem"); pg.wait_for_timeout(1500)
    print("mem panels:", pg.locator(".mem-panel").count(), "status:", pg.inner_text("#mem-status")[:100] if pg.locator("#mem-status").count() else None)
    pg.fill("#mem-new-name", "Smoke project"); pg.click("text=Create project"); pg.wait_for_timeout(1500)
    pg.set_input_files("#mem-file", [str(M / f"PMI_Multistorey_V{i}.ifc") for i in (1, 3)]); pg.click("#mem-submit"); pg.wait_for_timeout(8000)
    print("cards:", pg.locator(".mem-card").count())
    pg.click("#mem-compare"); pg.wait_for_selector("tr[data-cmp]", timeout=240000)
    print("cmp rows:", pg.locator("tr[data-cmp]").count())
    pg.click("button[data-open]"); pg.wait_for_timeout(8000); print("status:", pg.inner_text("#mem-status")[:160])
    pg.click("#tab-life"); pg.wait_for_timeout(4000)
    print("gantt rows:", pg.locator(".lc-row").count(), "traces:", pg.evaluate("PMILifecycle.viewer()?.traceCount()"))
    pg.screenshot(path="dev_controls/smoke_life.png")
    print("errors:", errs[:8])
    b.close()
