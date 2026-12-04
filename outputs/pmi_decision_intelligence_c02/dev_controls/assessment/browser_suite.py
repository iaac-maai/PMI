"""Developer browser walkthrough of the three assessment modes (real Edge, real clicks, disposable store, own port).

    python -B dev_controls/assessment/browser_suite.py [port]

Values typed here (crews, reinforcement content) are test values in a temporary store, not engineering inputs.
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
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8861
BASE = f"http://127.0.0.1:{PORT}/"
STORE = tempfile.mkdtemp(prefix="pmi-assessment-browser-")
RESULTS, CONSOLE = [], []


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  :: {str(detail)[:300]}"), flush=True)


def open_role(browser, role, size=(1600, 900)):
    context = browser.new_context(viewport={"width": size[0], "height": size[1]}, accept_downloads=True)
    page = context.new_page()
    page.set_default_timeout(90000)
    page.on("pageerror", lambda e: CONSOLE.append(f"{role}: pageerror {e}"))
    page.on("console", lambda m: CONSOLE.append(f"{role}: {m.text}") if m.type == "error" and "status of 4" not in m.text else None)
    context.add_init_script(f"sessionStorage.setItem('pmi-demo-role', '{role}'); sessionStorage.setItem('pmi-actor', '{role} tester');")
    page.goto(BASE)
    page.wait_for_load_state("load")
    page.click("#skip")
    page.click("#tab-decide")
    return context, page


def mode(page, name):
    page.click(f"#di-mode-{name}")
    if name in ("geometry", "preliminary", "qualified"):
        page.wait_for_selector(f"#as-root[data-ready='{name}']")
    time.sleep(0.3)


def message(page, fragment):
    page.wait_for_function("f => (document.querySelector('#as-message')?.textContent || '').includes(f)", arg=fragment)


def text(page, selector):
    return page.eval_on_selector(selector, "e => e.textContent")


def add(page, field, value, applies="all"):
    page.select_option("#as-field", field)
    page.select_option("#as-applies", applies)
    page.fill("#as-value", str(value))
    page.fill("#as-source", "Browser test value, not an engineering input")
    page.click("#as-save")
    message(page, "Value saved")
    page.evaluate("() => document.querySelector('#as-message').textContent = ''")


def calculate(page):
    page.evaluate("() => document.querySelector('#as-message').textContent = ''")
    page.click("#as-calculate")
    message(page, "Calculated from the current values")


def totals(page, version):
    return page.eval_on_selector_all(f".as-card[data-model='{version}'] .as-total b", "list => list.map(b => b.textContent)")


def layout(page, name):
    # the workspace panel is the scroll container, so measure it as well as the window
    over = page.evaluate("() => Math.max(document.documentElement.scrollWidth - window.innerWidth, ...[document.querySelector('#view-decide')].map(v => v.scrollWidth - v.clientWidth))")
    check(f"{name}: no page-wide horizontal overflow", over <= 1, over)
    broken = page.evaluate("""() => [...document.querySelectorAll('#di-root th, #di-root td')].filter(c => c.offsetParent).filter(c => {
        const walker = document.createTreeWalker(c, NodeFilter.SHOW_TEXT); let node;
        while ((node = walker.nextNode())) for (const m of node.data.matchAll(/[A-Za-z]{3,14}/g)) {
          const r = document.createRange(); r.setStart(node, m.index); r.setEnd(node, m.index + m[0].length);
          if (new Set([...r.getClientRects()].map(x => Math.round(x.top))).size > 1) return true; }
        return false; }).map(c => c.textContent.slice(0, 60))""")
    check(f"{name}: no table word is broken across lines", not broken, broken[:5])


def shot(page, name):
    page.screenshot(path=str(SHOTS / f"{name}.png"), full_page=True)


def shot_at(page, selector, name):
    page.eval_on_selector(selector, "e => e.scrollIntoView({block: 'start'})")
    time.sleep(0.3)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def run(browser):
    context, page = open_role(browser, "professional")
    page.wait_for_selector("#as-root[data-ready='geometry']")
    body = text(page, "#as-root")
    check("geometry is the first view and needs no project", "Net concrete m³" in body)
    check("geometry shows measured V1 and V3 volumes", "202.902" in body and "264.056" in body)
    check("geometry shows no 'Unavailable'", "Unavailable" not in body)
    check("geometry charts drawn", page.locator("#as-chart-volume rect").count() >= 12 and page.locator("#as-chart-surface rect").count() >= 12)
    check("activity and dependency counts shown", "1,188" in body and "2,176" in body)
    check("element table lists all V1 elements", page.locator("#as-element-table tr").count() == 103, page.locator("#as-element-table tr").count())
    layout(page, "geometry")
    shot(page, "01_geometry")

    mode(page, "preliminary")
    check("calculate is disabled with no values", page.is_disabled("#as-calculate"))
    page.click("#as-fill")
    message(page, "Your name")
    check("fill without a name is refused visibly", page.locator("#as-values").count() == 0)
    page.fill("#as-name", "Browser Tester")
    page.click("#as-fill")
    message(page, "source-derived value(s) added")
    check("source values listed as unqualified", "From source · not qualified" in text(page, "#as-inputs"))
    calculate(page)
    v1 = totals(page, "V1")
    check("V1 preliminary cost, carbon and labour calculated", v1[:3] == ["67,991 EUR", "39,769 kgCO2e", "1,290 person-hours"], v1)
    check("hour bound stays not calculated without crews", v1[3] == "Not calculated", v1)
    check("partial totals are labelled", page.locator(".as-card[data-model='V1'] .as-state.partial").count() >= 2)
    check("missing items are listed", "Footings".lower() in text(page, "#as-missing").lower())
    check("revision differences shown", "+32.2 %" in text(page, "#as-differences"), text(page, "#as-differences")[:300])
    layout(page, "preliminary first calculation")
    shot_at(page, "#as-chart-cost-item", "02b_cost_and_carbon_charts")
    shot_at(page, "#as-differences", "02c_differences_and_gaps")
    shot(page, "02_preliminary_from_sources")

    add(page, "rebar_ratio", 100)
    for trade in ("formwork", "rebar", "concrete"):
        add(page, "crew_size", 3, trade)
        add(page, "crews_available", 3, trade)
    calculate(page)
    after = totals(page, "V1")
    check("a declared reinforcement content raises cost and carbon", after[0] != v1[0] and after[1] != v1[1], after)
    check("working-hour bound calculated once crews are declared", after[3].endswith(" hours"), after)
    check("working-hour chart drawn", page.locator("#as-chart-hours rect").count() >= 3)
    page.click("#as-save-run")
    message(page, "Saved as")
    check("calculation saved to Project Memory", True)
    shot(page, "03_preliminary_with_crews")

    page.fill("#as-areas", "300, 450")
    page.press("#as-areas", "Tab")
    products = page.eval_on_selector_all("#as-products option", "o => o.slice(0, 2).map(x => x.value)")
    page.select_option("#as-products", products)
    page.click("#as-generate")
    page.wait_for_selector("#as-alt-table")
    rows = page.locator("#as-alt-table tr").count() - 1
    check("alternatives calculated from declared variables", rows >= 6, rows)
    check("Pareto frontier drawn", page.locator("#as-pareto circle").count() >= 1, page.locator("#as-alternatives").inner_text()[:300])
    check("Pareto column never says No for an unassessed alternative", page.eval_on_selector_all("#as-alt-table tr", """rs => rs.slice(1).every(r => {
        const c = r.children; return !(c[5].textContent !== 'Leads' && c[5].textContent !== 'Eligible' && c[6].textContent === 'No'); })"""))
    check("no dominated alternative is shown as leading", page.eval_on_selector_all("#as-alt-table tr", "rs => rs.slice(1).every(r => !(r.children[5].textContent === 'Leads' && r.children[6].textContent !== 'Yes'))"))
    page.select_option("#as-policy", "cost")
    page.wait_for_function("() => document.querySelector('#as-verdict')?.textContent.includes('Lowest cost')")
    page.wait_for_function("() => document.querySelector('#as-message')?.textContent.includes('alternatives calculated')")
    check("under lowest cost no dominated alternative leads", page.eval_on_selector_all("#as-alt-table tr", "rs => rs.slice(1).every(r => !(r.children[5].textContent === 'Leads' && r.children[6].textContent !== 'Yes'))"))
    page.fill("#as-limit-max_budget", "1")
    page.press("#as-limit-max_budget", "Tab")
    page.wait_for_function("() => document.querySelector('#as-verdict')?.dataset.leaders === ''")
    check("an impossible budget leaves no leader", "Excluded by a hard limit" in text(page, "#as-alt-table"))
    page.fill("#as-limit-max_budget", "")
    page.press("#as-limit-max_budget", "Tab")
    page.wait_for_function("() => document.querySelector('#as-verdict')?.dataset.leaders")
    layout(page, "alternatives")
    for name, selector in (("04_alternatives", "#as-verdict"), ("04a_tradeoff", "#as-pareto"),("04b_alternative_charts", "#as-alt-time"), ("04c_alternative_table", "#as-alt-table")):
        shot_at(page, selector, name)
    check("the lead explains a tie", page.locator(".as-tie").count() == 1, text(page, "#as-verdict"))
    page.click("#as-lines > summary")
    page.eval_on_selector("#as-line-model", "e => e.scrollIntoView({block: 'center'})")
    scrolled = page.eval_on_selector("#view-decide", "v => v.scrollTop")
    page.select_option("#as-line-model", "V3")
    page.wait_for_function("() => document.querySelector('#as-line-model')?.value === 'V3' && document.querySelector('#as-root').dataset.ready")
    time.sleep(0.5)
    kept = page.eval_on_selector("#view-decide", "v => v.scrollTop")
    check("a re-render keeps the scroll position", abs(kept - scrolled) < 60, (scrolled, kept))

    page.click("#as-import-box > summary")
    with page.expect_download() as info:
        page.click("#as-template")
    check("CSV template downloads", info.value.suggested_filename.endswith(".csv"))
    table = b"field,applies_to,value,unit,source,actor\nlabour_rate,all,25,EUR/labour.hour,Browser test import,Browser Tester\n"
    page.set_input_files("#as-import-file", files=[{"name": "values.csv", "mimeType": "text/csv", "buffer": table}])
    page.click("#as-import")
    message(page, "imported")
    check("CSV import adds values without approval", "Browser test import" in text(page, "#as-values"))
    bc3 = (b"~V|X|FIEBDC-3/2020|test|\\ANSI|\n~C|T-CONC|m3|Test concrete placed|150.5|010125|0|\n~C|T-OPER|h|Test labourer|20|010125|1|\n~D|T-CONC|T-OPER\\1\\0.5\\|\n")
    page.set_input_files("#as-bc3-file", files=[{"name": "mine.bc3", "mimeType": "application/octet-stream", "buffer": bc3}])
    page.click("#as-bc3-open")
    page.wait_for_selector("#as-bc3-results table")
    page.locator("#as-bc3-results button").first.click()
    message(page, "T-CONC imported")
    check("BC3 item imported through the mapping form", "mine.bc3: T-CONC" in text(page, "#as-values"))
    page.click("#as-values-box > summary") if not page.eval_on_selector("#as-values-box", "d => d.open") else None
    layout(page, "inputs open")
    page.locator("#as-inputs").screenshot(path=str(SHOTS / "05_inputs.png"))

    mode(page, "qualified")
    check("qualified mode produces no figure", "Not eligible" in text(page, "#as-qualified") and page.locator("#as-blockers li").count() >= 1)
    shot(page, "06_qualified")

    mode(page, "revision")
    check("project modes explain that a project is needed", "No project is registered" in text(page, "#di-root"))
    page.evaluate("() => fetch('/api/v1/memory/projects', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: 'Browser test project'})}).then(r => r.status)")
    mode(page, "synthetic")
    page.wait_for_selector("#di-cards .di-card")
    check("synthetic demonstration stays separate and labelled", page.locator("#di-hypothetical").count() == 1 and page.locator("#as-root").count() == 0)
    check("synthetic table has no unassessed 'No' in the Pareto column", page.eval_on_selector_all("#di-table tr", """rs => rs.slice(1).every(r => {
        const c = r.children; return !(/Refused|Not ranked|Context|Excluded|unresolved/.test(c[1].textContent) && c[5].textContent === 'No'); })"""))
    page.eval_on_selector("#di-table-view", "d => d.open = true")
    layout(page, "synthetic")
    shot(page, "08_synthetic")
    context.close()

    for size in ((1920, 1080), (1366, 768)):
        context, page = open_role(browser, "project_manager", size)
        page.wait_for_selector("#as-root[data-ready='geometry']")
        layout(page, f"geometry {size[0]}")
        mode(page, "preliminary")
        check(f"{size[0]}: project manager cannot enter values", page.is_disabled("#as-save") and page.is_disabled("#as-fill"))
        calculate(page)
        layout(page, f"preliminary {size[0]}")
        shot(page, f"07_preliminary_{size[0]}")
        context.close()

    context, page = open_role(browser, "client")
    page.wait_for_selector("#di-root")
    time.sleep(1.5)
    body = text(page, "#di-root")
    check("client sees no assessment figures", "EUR" not in body and page.locator("#as-root").count() == 0, body[:200])
    context.close()


def main():
    env = {**os.environ, "PMI_DI2_MEMORY_DIR": STORE, "PMI_DI2_STATE_DIR": str(Path(STORE) / "state"), "PYTHONDONTWRITEBYTECODE": "1"}
    with open(HERE / "server.log", "w", encoding="utf-8") as log:
        server = subprocess.Popen([sys.executable, "-B", str(ROOT / "impact_server.py"), "--port", str(PORT)], cwd=ROOT, env=env, stdout=log, stderr=log)
        try:
            for _ in range(200):
                if server.poll() is not None:
                    raise RuntimeError("server exited; see server.log")
                try:
                    urllib.request.urlopen(BASE + "health", timeout=1).read()
                    break
                except OSError:
                    time.sleep(0.1)
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=EDGE, headless=True)
                try:
                    run(browser)
                except Exception as exc:  # keep the evidence collected so far
                    check("walkthrough completed", False, f"{type(exc).__name__}: {exc}")
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=30)
    check("no browser errors", not CONSOLE, CONSOLE[:5])
    failed = sum(r["result"] == "FAIL" for r in RESULTS)
    (HERE / "results.json").write_text(json.dumps({"checks": len(RESULTS), "failed": failed, "results": RESULTS}, indent=1), "utf-8")
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
