import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT=sys.argv[1]; M=Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
EDGE="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"; errs=[]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=EDGE,headless=True); pg=b.new_page(viewport={"width":1600,"height":900})
    pg.on("pageerror",lambda e:errs.append(str(e))); pg.on("console",lambda m:errs.append(m.text) if m.type=="error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(1000); pg.click("#nav-enter"); pg.wait_for_timeout(1500)
    pg.click("#tab-mem"); pg.wait_for_timeout(1200)
    pg.fill("#mem-new-name","Flow"); pg.click("text=Create project"); pg.wait_for_timeout(1200)
    pg.set_input_files("#mem-file",[str(M/f"PMI_Multistorey_V{i}.ifc") for i in (1,3)]); pg.click("#mem-submit"); pg.wait_for_timeout(7000)
    pg.click("#mem-compare"); pg.wait_for_selector("tr[data-cmp]",timeout=240000); pg.click("button[data-open]"); pg.wait_for_timeout(7000)
    pg.select_option("#role-switch","client"); pg.wait_for_timeout(3000)
    print("visible tabs:",pg.locator("#tabs button:visible").count(), "client text:",pg.inner_text("#client-root")[:400].replace("\n"," | "))
    print("errs now:",errs[:5]); pg.fill("#client-why","We want the extra storey"); pg.click("#client-record"); pg.wait_for_timeout(1200); print("status:",pg.inner_text("#client-status"))
    pg.select_option("#role-switch","professional"); pg.wait_for_timeout(1500); print("back, tabs:",pg.locator("#tabs button:visible").count(),"view:",pg.evaluate("PMIShell.state.view"))
    pg.click("#tab-life"); pg.wait_for_timeout(3000); print("life rows",pg.locator(".lc-row").count(),"traces",pg.evaluate("PMILifecycle.viewer().traceCount()"))
    print("errors:",errs[:6]); b.close()
