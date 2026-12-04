"""CI-02: the comparison report must invert with the pair direction. Usage: reverse_check.py <port>  (run through run_isolated.py)"""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = sys.argv[1]
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"


def report(page, original, revised):
    page.goto(f"http://127.0.0.1:{PORT}/"); page.wait_for_timeout(800); page.click("#nav-enter"); page.wait_for_timeout(1000)
    files = [str(M / f"PMI_Multistorey_V{n}.ifc") for n in (original, revised)]
    page.set_input_files("#original", files[0]); page.set_input_files("#revised", files[1])
    page.click("#tab-construct"); page.set_input_files("#cn-original", files[0]); page.set_input_files("#cn-revised", files[1]); page.click("#cn-generate")
    page.wait_for_selector("#cn-slider:not([disabled])", timeout=240000)
    page.click("#cn-tabs button[data-pane='cmp']"); page.wait_for_selector("#cmp-run, #cmp-lead", timeout=120000)
    if page.locator("#cmp-run").count():
        page.click("#cmp-run")
    page.wait_for_selector("#cmp-storeys", timeout=240000); page.wait_for_timeout(1000)
    return {i: page.locator(f"#{i}").text_content() if page.locator(f"#{i}").count() else "" for i in ("cmp-lead", "cmp-summary", "cmp-storeys", "cmp-elements", "cmp-quantities")}


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=EDGE, headless=True)
    page = browser.new_page(viewport={"width": 1600, "height": 900})
    for pair in ((1, 3), (3, 1)):
        print(f"=== V{pair[0]} -> V{pair[1]}")
        for key, text in report(page, *pair).items():
            print(key, "|", re.sub(r"\s+", " ", text or "")[:420])
    browser.close()
