import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1]; M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables"); EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"; errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True); pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(800); pg.click("#nav-enter"); pg.wait_for_timeout(1000)
    pg.click("#tab-mem"); pg.wait_for_timeout(800); pg.fill("#mem-new-name", "Stage2 demo"); pg.click("text=Create project"); pg.wait_for_timeout(1200)
    pg.select_option("#mem-stage", "2")
    pg.set_input_files("#mem-file", [str(M / f"PMI_Multistorey_V{i}.ifc") for i in (1, 3)]); pg.click("#mem-submit"); pg.wait_for_timeout(8000)
    pg.click("#mem-compare"); pg.wait_for_selector("tr[data-cmp]", timeout=240000); pg.click("button[data-open]"); pg.wait_for_timeout(8000)
    pg.click("#tab-life"); pg.wait_for_timeout(3500)
    print("errs0:", errs[:4], pg.locator("#lc-rail").count(), pg.inner_text("#lc-rail-wrap")[:200] if pg.locator("#lc-rail-wrap").count() else None)
    pg.click("#lc-scenario"); pg.wait_for_timeout(1500); pg.click("#lc-prog-edit") if False else None
    print("rail:", pg.inner_text("#lc-rail")[:500].replace("\n", " | "))
    pg.click("#lc-tabs button[data-tab=impact]"); pg.wait_for_timeout(800)
    print("impact:", pg.inner_text("#lc-side-body")[:1800].replace("\n", " | "))
    pg.screenshot(path="dev_controls/life_stage2.png", full_page=True)
    print("errors:", errs[:6]); b.close()
