"""Confirms the embedded authenticated R0 workspace still loads (existing iframe only; R0's own data endpoint is not read here)."""
import sys
from playwright.sync_api import sync_playwright
PORT = sys.argv[1]; EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True); pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(800); pg.click("#nav-enter"); pg.wait_for_timeout(800)
    pg.click("#tab-ai"); pg.click("#ai-open-r0"); pg.wait_for_timeout(6000)
    fr = pg.locator("#view-plan iframe")
    print("iframe count:", fr.count(), "visible:", fr.first.is_visible() if fr.count() else None, "src set:", bool(fr.first.get_attribute("src")) if fr.count() else None)
    print("view text:", pg.inner_text("#view-plan")[:260].replace("\n", " | "))
    pg.screenshot(path="dev_controls/acceptance/r0_tab.png"); b.close()
