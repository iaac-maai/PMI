"""Reproduces the user's report: upload in Model Intelligence ONLY (no Project Memory), switch to client mode, expect actual IFC geometry."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1]; M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables"); EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
errs = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True); pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(800); pg.click("#nav-enter"); pg.wait_for_timeout(1000)
    pg.set_input_files("#original", str(M / "PMI_Multistorey_V1.ifc")); pg.set_input_files("#revised", str(M / "PMI_Multistorey_V3.ifc")); pg.wait_for_timeout(1500)
    print("memory data before:", pg.evaluate("PMIMemory.state().data"), "models before:", pg.evaluate("!!PMIConstruct.snapshot().models.original"))
    pg.select_option("#role-switch", "client"); pg.wait_for_timeout(15000)
    print("client text:", pg.inner_text("#client-root")[:300].replace("\n", " | "))
    print("traces:", pg.evaluate("PMIClient.state().viewers.map(v=>v.traceCount())"))
    pg.screenshot(path=f"dev_controls/client_after_{sys.argv[2] if len(sys.argv)>2 else 'x'}.png")
    print("errors:", errs[:5]); b.close()
