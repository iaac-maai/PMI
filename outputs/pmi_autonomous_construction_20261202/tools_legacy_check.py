"""Check that the updated Option A frontend still works on Codex's preserved integrated service (port 8782) and degrades
gracefully where the autonomous construction API does not exist."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8782
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
S4 = Path(__file__).resolve().parents[2] / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
res = []
with sync_playwright() as t:
    b = t.chromium.launch(executable_path=str(EDGE), args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    p = b.new_page(viewport={"width": 1600, "height": 900}); p.set_default_timeout(90000)
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto(f"http://127.0.0.1:{PORT}/#model"); p.wait_for_timeout(800)
    p.locator("#original").set_input_files(S4 / "S4_V1_computational_IFC4.ifc"); p.locator("#revised").set_input_files(S4 / "S4_V2_computational_IFC4.ifc")
    p.get_by_role("button", name="Analyze revisions").click()
    p.wait_for_function("document.querySelector('#mi-status').textContent.startsWith('Comparison ready')")
    res.append(("model comparison works on the preserved service", p.locator("#rows .reg-row").count() == 9))
    p.locator("#tab-construct").click(); p.locator("#cn-load-s4").click(); p.wait_for_timeout(1500)
    st = p.locator("#cn-status").inner_text().lower()
    res.append(("construction workspace reports the service is unavailable instead of failing", "not available" in st or "unknown route" in st or "service" in st))
    p.locator("#tab-eng").click(); p.wait_for_function("document.querySelector('#view-eng .qty') !== null")
    res.append(("engineering API binding works on the preserved service", True))
    p.locator("#tab-ai").click(); p.wait_for_function("document.querySelector('#ai-status .kvgrid') !== null", timeout=30000)
    res.append(("AI status binding works on the preserved service", True))
    res.append(("no page errors", not errs))
    b.close()
for n, ok in res:
    print(("PASS " if ok else "FAIL ") + n)
