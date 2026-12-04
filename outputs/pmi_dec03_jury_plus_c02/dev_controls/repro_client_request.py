"""Reproduce the client 'request changes' failure through the real browser. Usage: python repro_client_request.py <port> <screenshot.png>"""
import json
import sys

from playwright.sync_api import sync_playwright

PORT, SHOT = sys.argv[1], sys.argv[2]
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
V1 = "C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables/PMI_Multistorey_V1.ifc"

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EDGE, headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    seen = []
    page.on("request", lambda r: seen.append(("POST", r.url, r.post_data)) if r.method == "POST" and "/decisions" in r.url else None)
    page.on("response", lambda r: seen.append(("RESPONSE", r.status, r.text())) if "/decisions" in r.url and r.request.method == "POST" else None)
    page.goto(f"http://127.0.0.1:{PORT}/")
    page.click("#nav-enter")
    page.wait_for_timeout(1000)
    page.click("#tab-mem")
    page.wait_for_timeout(800)
    page.fill("#mem-new-name", "Repro")
    page.click("text=Create project")
    page.wait_for_timeout(1200)
    page.set_input_files("#mem-file", [V1])
    page.click("#mem-submit")
    page.wait_for_timeout(5000)
    page.select_option("#role-switch", "client")
    page.wait_for_selector("#client-record", timeout=180000)
    options = page.eval_on_selector_all("#client-decision option", "e => e.map(x => x.value)")
    page.select_option("#client-decision", "request_changes")
    page.fill("#client-why", "not happy with first floor")
    page.fill("#client-name", "client")
    page.click("#client-record")
    page.wait_for_timeout(1500)
    print("UI options:", options)
    print("UI message:", page.inner_text("#client-status"))
    for row in seen:
        print(json.dumps(row)[:600])
    page.locator("#client-record").scroll_into_view_if_needed()
    page.screenshot(path=SHOT)
    browser.close()
