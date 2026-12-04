"""Run AFTER restarting the server on the same PMI_MEMORY_DIR. Verifies persisted lifecycle statuses, programme, proposal, adoption and client inheritance."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1]; EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
pid = Path("dev_controls/acceptance/project_1920.txt").read_text().strip(); R = []; errs = []
def ck(n, ok, info=""): R.append(bool(ok)); print(("PASS " if ok else "FAIL ") + n + (f" [{str(info)[:200]}]" if not ok else ""))
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True); pg = b.new_page(viewport={"width": 1600, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.add_init_script(f"sessionStorage.setItem('pmi-project','{pid}')")
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(800); pg.click("#nav-enter"); pg.wait_for_timeout(800)
    j = pg.evaluate("""async (pid) => ({life: await (await fetch(`/api/v1/memory/projects/${pid}/lifecycle`)).json(), prog: await (await fetch(`/api/v1/memory/projects/${pid}/programme`)).json(), mem: await (await fetch(`/api/v1/memory/projects/${pid}`)).json()})""", pid)
    life, prog, mem = j["life"], j["prog"], j["mem"]
    ck("16 lifecycle statuses persisted after restart", life["statuses"]["0"] == "completed" and life["statuses"]["2"] == "in_progress" and life["focal_stage"] == 2, life["statuses"])
    ck("16b baseline programme persisted (stage 3 original finish)", prog["original_baseline"]["stages"]["3"]["planned_finish"] == "2027-09-24")
    ck("16c proposal persisted with reason + adoption recorded; baseline unchanged", len(prog["proposals"]) == 1 and prog["proposals"][0]["reason"].startswith("Additional storey") and len(prog["adoptions"]) == 1 and prog["current_baseline"]["stages"]["3"]["planned_finish"] == "2027-09-24")
    ck("16d unknown dates still null", prog["original_baseline"]["stages"]["4"]["planned_start"] is None)
    ck("16e revision stage of introduction preserved", [r["riba_stage"] for r in mem["revisions"]] == ["2", "2"])
    pg.click("#tab-life"); pg.wait_for_timeout(5000)
    ck("16f UI shows persisted programme with 8 stage rows", pg.locator(".cal-row.stage").count() == 8 and pg.locator(".cal-row[data-stage='3'] .cal-bar.prop").count() == 1, pg.locator(".cal-row.stage").count())
    ck("16g current-stage marker after restart", "focal" in pg.locator(".lc-rail-item").nth(2).get_attribute("class"))
    pg.select_option("#role-switch", "client"); pg.wait_for_timeout(15000)
    ck("16h client geometry + programme after restart (stored revisions, no upload)", pg.evaluate("PMIClient.state().viewers[0]?.traceCount()") > 50 and pg.locator("#cl-programme").count() == 1, pg.inner_text("#client-root")[:200])
    pg.screenshot(path="dev_controls/acceptance/after_restart_client.png", full_page=True)
    errs = [e for e in errs if "404" not in e]; ck("no errors", not errs, errs[:3]); print(f"{sum(R)} / {len(R)}"); b.close()
