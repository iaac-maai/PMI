"""r1 browser verification of Predictive Intelligence through the normal website (documented launcher, port 8797).
Uploads the actual multistorey IFCs, navigates Model Intelligence -> Construction Intelligence -> Predict, uses real pointer events, records every
prediction HTTP exchange, and checks the full-width layout. Usage: prediction_browser_suite.py <outdir> <port>"""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); PORT = sys.argv[2]
BASE = f"http://127.0.0.1:{PORT}/"
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
R = {"checks": {}, "errors": [], "external": [], "http": []}
ck = lambda k, v, d=None: (R["checks"].__setitem__(k, bool(v)), d is not None and R.setdefault("detail", {}).__setitem__(k, d))


def real_click(page, loc):
    loc.scroll_into_view_if_needed(); b = loc.bounding_box()
    page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2); page.mouse.down(); page.mouse.up()


nap = lambda s: page.wait_for_timeout(int(s * 1000))   # pumps Playwright events (time.sleep would not deliver response events)
def pane(page): return page.locator("#cn-pane").inner_text()


def fill_real(page, loc, value):
    real_click(page, loc); page.keyboard.press("Control+A"); page.keyboard.type(str(value))


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True)
    for W, H in ((1920, 1080), (1366, 768)):
        tag = f"{W}x{H}"
        page = b.new_context(viewport={"width": W, "height": H}).new_page(); page.set_default_timeout(60000)
        page.on("pageerror", lambda e: R["errors"].append(str(e)[:160]))
        page.on("console", lambda m: m.type == "error" and "status of 422" not in m.text and R["errors"].append("console " + m.text[:160]))
        page.on("request", lambda r: not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) and R["external"].append(r.url[:100]))
        def on_resp(r, tag=tag):
            if "/prediction/duration" in r.url and r.request.method == "POST":
                try: body = r.json()
                except Exception: body = {"unparseable": True}
                R["http"].append({"view": tag, "status": r.status, "request": json.loads(r.request.post_data or "{}"), "response": {k: body.get(k) for k in ("code", "executed", "prediction", "outcome", "withheld", "error", "binding", "request_id", "forward_pass_count")}})
        page.on("response", on_resp)
        page.goto(BASE); real_click(page, page.locator("#nav-enter")); nap(.8)
        # --- upload the actual multistorey IFCs
        page.locator("#original").set_input_files(M / "PMI_Multistorey_V1.ifc"); page.locator("#revised").set_input_files(M / "PMI_Multistorey_V2.ifc")
        real_click(page, page.get_by_role("button", name="Analyze revisions")); page.locator("#mi-impact-open").wait_for(timeout=180000)
        real_click(page, page.locator("#tab-construct")); nap(1.5)
        # --- sequence control works BEFORE using Predict
        real_click(page, page.locator("#cn-next")); nap(.5)
        ck(f"{tag}: construction sequence advances before Predict", "Stage 1" in page.locator("#cn-stage-label").inner_text())
        real_click(page, page.locator("#cn-predict-tab")); nap(1.4)
        t = pane(page); tl = t.lower()
        ck(f"{tag}: Predict is bound to the uploaded project", "upload-" in t and "phases" in t)
        ck(f"{tag}: deterministic and learned blocks are separate and labelled", "deterministic" in tl and "learned inference" in tl and "experimental" in tl)
        # --- layout: full-width workspace, one scroller, no horizontal overflow, evaluation table inside its box
        lay = page.evaluate("""() => { const pane = document.getElementById('cn-pane'), rail = document.getElementById('cn-rail'), main = document.getElementById('cn-main');
            const scrollers = [...rail.querySelectorAll('*'), rail, pane].filter(e => { const s = getComputedStyle(e); return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight > e.clientHeight + 1; });
            const tb = document.querySelector('#cn-pane table.eval'), box = tb && tb.closest('.box');
            const heads = [...document.querySelectorAll('#cn-pane table.eval th')].map(h => h.getBoundingClientRect().height);
            const names = [...document.querySelectorAll('#cn-pane table.eval td:first-child')].map(td => [td.textContent, td.getBoundingClientRect().height]);
            return { wide: main.classList.contains('predict-wide'), centerHidden: getComputedStyle(document.getElementById('cn-center')).display === 'none', railWidth: rail.getBoundingClientRect().width, mainWidth: main.getBoundingClientRect().width,
              paneOverflowX: pane.scrollWidth - pane.clientWidth, scrollers: [...new Set(scrollers)].map(e => e.id || e.className), tableOverflow: tb ? tb.scrollWidth - box.clientWidth : null, names }; }""")
        R.setdefault("layout", {})[tag] = lay
        ck(f"{tag}: Predict uses the full workspace width", lay["wide"] and lay["centerHidden"] and lay["railWidth"] >= lay["mainWidth"] - 2, lay)
        ck(f"{tag}: no horizontal overflow and the evaluation table fits its box", lay["paneOverflowX"] <= 1 and (lay["tableOverflow"] or 0) <= 1)
        ck(f"{tag}: model names are not broken across lines", all(h < 40 for _, h in lay["names"]) and [n for n, _ in lay["names"]] == ["MLP", "Ridge", "Mean"])
        ck(f"{tag}: at most one scroll container (no nested scrolling)", len(lay["scrollers"]) <= 1, lay["scrollers"])
        ck(f"{tag}: evaluation shows held-out and grouped-CV, with the R² caveat", all(x in t for x in ("2.686", "0.866", "6.485", "−0.278")) and "not prediction accuracy" in t)
        ck(f"{tag}: unit UNVERIFIED and architecture shown", "UNVERIFIED" in t and "9 → 16 → 8 → 1" in t)
        page.screenshot(path=str(out / f"predict_{tag}_workspace.png"))
        # --- demonstration example defaults to the in-domain row and is labelled
        sel = page.locator("#cn-pane select")
        ck(f"{tag}: default historical example is the documented in-domain demonstration row", "Sl.no 5" in sel.evaluate("s => s.options[s.selectedIndex].text") and "jury demonstration" in sel.evaluate("s => s.options[s.selectedIndex].text"))
        ck(f"{tag}: the out-of-range held-out row is labelled before use", any("Sl.no 12" in o and "outside live range" in o for o in sel.evaluate("s => [...s.options].map(o => o.text)")))
        # --- A. successful live inference via the Load historical example button
        real_click(page, page.get_by_role("button", name="Load historical example")); nap(.5)
        n0 = len(R["http"]); real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction"))
        page.get_by_text("Forward pass executed").wait_for(); t = pane(page)
        ex = R["http"][-1]
        ck(f"{tag}: historical in-domain example -> HTTP 200 live inference", len(R["http"]) == n0 + 1 and ex["status"] == 200 and ex["response"]["executed"] is True and isinstance(ex["response"]["prediction"], float), ex)
        ck(f"{tag}: result shows recorded vs archived comparison for a real prediction", "archived prediction" in t and "comparison only" in t)
        page.screenshot(path=str(out / f"predict_{tag}_success.png"))
        # --- B. AreaUnit 5164 (Sl.no 12): must be rejected, with a response, and nothing crashes
        page.locator("#cn-pane select").select_option(label=None, index=2)   # Sl.no 12 is the third held-out row
        ck(f"{tag}: selected option is Sl.no 12", "Sl.no 12" in page.locator("#cn-pane select").evaluate("s => s.options[s.selectedIndex].text"))
        real_click(page, page.get_by_role("button", name="Load historical example")); nap(.5)
        ck(f"{tag}: Sl.no 12 loads AreaUnit 5164 unchanged", page.evaluate("() => [...document.querySelectorAll('#cn-pane .pi table input')][8].value") == "5164")
        n0 = len(R["http"]); real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(1.5)
        rej = R["http"][-1] if len(R["http"]) == n0 + 1 else None
        t = pane(page)
        ck(f"{tag}: AreaUnit 5164 -> structured HTTP 422 out_of_domain with no prediction", bool(rej) and rej["status"] == 422 and rej["response"]["code"] == "out_of_domain" and rej["response"]["executed"] is False and rej["response"]["prediction"] is None, rej)
        ck(f"{tag}: UI shows 'Prediction withheld' and the range, never a number", "Prediction withheld" in t and "AreaUnit = 5164" in t and "838 to 5050" in t and "Forward pass executed" not in t and "29.9" not in t)
        page.screenshot(path=str(out / f"predict_{tag}_rejected_AreaUnit_5164.png"))
        # --- C. successful inference immediately after the rejected request
        page.locator("#cn-pane select").select_option(index=0); real_click(page, page.get_by_role("button", name="Load historical example")); nap(.4)
        n0 = len(R["http"]); real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); page.get_by_text("Forward pass executed").wait_for()
        ck(f"{tag}: valid inference works immediately after the rejection", R["http"][-1]["status"] == 200 and R["http"][-1]["response"]["executed"] is True)
        # --- D. manual entry via real typing; edit -> stale value removed -> new forward pass
        real_click(page, page.locator("#cn-pane").get_by_role("button", name="Clear"))
        for i, v in enumerate([9000, 25000, 2, 50, 16, 1, 2500, 150, 1800]): fill_real(page, page.locator("#cn-pane .pi table input").nth(i), v)
        real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); page.get_by_text("Forward pass executed").wait_for()
        first = R["http"][-1]
        fill_real(page, page.locator("#cn-pane .pi table input").nth(4), 20); nap(.3)
        ck(f"{tag}: editing a descriptor removes the stale prediction", "Forward pass executed" not in pane(page))
        real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); page.get_by_text("Forward pass executed").wait_for(); second = R["http"][-1]
        ck(f"{tag}: changed input -> new forward pass (new request id, higher pass count)", second["response"]["request_id"] != first["response"]["request_id"] and second["response"]["forward_pass_count"] > first["response"]["forward_pass_count"], [first["response"], second["response"]])
        # --- E. missing descriptor
        real_click(page, page.locator("#cn-pane").get_by_role("button", name="Clear")); n0 = len(R["http"]); real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(1)
        ck(f"{tag}: missing descriptors -> HTTP 422 invalid_inputs, no number", R["http"][-1]["status"] == 422 and R["http"][-1]["response"]["code"] == "invalid_inputs" and "No prediction was run" in pane(page))
        # --- F. revision comparison with one withheld side
        real_click(page, page.locator("#cn-pane .pi input[type=checkbox]")); nap(.4)
        ck(f"{tag}: compare mode offers original and revised columns", page.locator("#cn-pane .pi table").first.locator("th").count() == 3)
        for i, v in enumerate([9000, 25000, 2, 50, 16, 1, 2500, 150, 1800]):
            fill_real(page, page.locator("#cn-pane .pi table input").nth(i * 2), v); fill_real(page, page.locator("#cn-pane .pi table input").nth(i * 2 + 1), 5164 if i == 8 else v)
        n0 = len(R["http"]); real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(2)
        new = R["http"][n0:]; t = pane(page)
        ck(f"{tag}: comparison with an out-of-range revised side -> one 200 and one 422, no difference shown", sorted(x["status"] for x in new) == [200, 422] and "Predicted difference" not in t and "No difference is shown" in t, [x["status"] for x in new])
        page.screenshot(path=str(out / f"predict_{tag}_compare_withheld.png"))
        for i in range(9): fill_real(page, page.locator("#cn-pane .pi table input").nth(i * 2 + 1), [9000, 25000, 2, 50, 18, 1, 2500, 150, 1800][i])
        real_click(page, page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(2.5); t = pane(page)
        ck(f"{tag}: comparison of two valid sets shows the difference with the no-geometry caveat", "Predicted difference" in t and "not any geometric change" in t)
        # --- G. leaving Predict restores the construction workspace
        real_click(page, page.locator('#cn-tabs button[data-pane="inspect"]')); nap(1.2)
        ck(f"{tag}: leaving Predict restores the viewer and sequence", page.locator("#cn-viewer").is_visible() and page.locator("#cn-center").is_visible() and not page.evaluate("() => document.getElementById('cn-main').classList.contains('predict-wide')"))
        real_click(page, page.locator("#cn-next")); nap(.6)
        ck(f"{tag}: sequence still advances after Predict", "Stage 2" in page.locator("#cn-stage-label").inner_text())
        page.screenshot(path=str(out / f"predict_{tag}_construction_restored.png"))
        page.context.close()
    b.close()
R["checks"]["no page errors"] = not R["errors"]; R["checks"]["same-origin only (offline)"] = not R["external"]
R["checks"]["every prediction POST got an HTTP response (200/422 only)"] = bool(R["http"]) and all(x["status"] in (200, 422) for x in R["http"])
(out / "prediction_browser_suite.json").write_text(json.dumps(R, indent=1), "utf-8")
bad = [k for k, v in R["checks"].items() if not v]
print(len(R["checks"]) - len(bad), "/", len(R["checks"]), "failed:", bad, R["errors"][:3], R["external"][:2]); print("http exchanges", len(R["http"]))
