"""Correction acceptance suite (real pointer interactions). Usage: python correction_suite.py <port>"""
import sys, json
from pathlib import Path
from playwright.sync_api import sync_playwright
PORT = sys.argv[1]; M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables"); EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
V = lambda i: str(M / f"PMI_Multistorey_V{i}.ifc")
R = []; errs = []; OUT = Path("dev_controls/acceptance"); OUT.mkdir(exist_ok=True)
def ck(name, ok, info=""):
    R.append(bool(ok)); print(("PASS " if ok else "FAIL ") + name + (f"  [{str(info)[:240]}]" if not ok and info != "" else ""), flush=True)

def new_page(p, vw, vh):
    b = p.chromium.launch(executable_path=EDGE, headless=True); pg = b.new_page(viewport={"width": vw, "height": vh})
    pg.on("pageerror", lambda e: errs.append("PAGEERROR " + str(e))); pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_timeout(700); pg.click("#nav-enter"); pg.wait_for_timeout(1000); return b, pg

def camera(pg, sel): return pg.evaluate("(s) => JSON.stringify((document.querySelector(s)._fullLayout?.scene?.camera?.eye) || null)", sel)

def drag_and_wheel(pg, sel):
    loc = pg.locator(sel); loc.scroll_into_view_if_needed(); box = loc.bounding_box(); cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    s0 = loc.screenshot(); pg.mouse.move(cx, cy); pg.mouse.down(); pg.mouse.move(cx + 140, cy + 50, steps=8); pg.mouse.up(); pg.wait_for_timeout(500)
    s1 = loc.screenshot(); pg.mouse.wheel(0, -400); pg.wait_for_timeout(600); s2 = loc.screenshot()
    return s0 != s1 and s1 != s2

def fill_stage(pg, i, **kw):
    for k, v in kw.items():
        sel = f'#lc-dlg [aria-label="Stage {i} {k}"]'
        if k == "open-ended": pg.set_checked(sel, v)
        elif k in ("deadline type", "responsible role", "status"): pg.select_option(sel, v)
        else: pg.fill(sel, v)

def run(vw, vh, full):
    t = f"{vw}x{vh} "
    with sync_playwright() as p:
        b, pg = new_page(p, vw, vh)
        # 1-2 upload in Model Intelligence only
        pg.set_input_files("#original", V(1)); pg.set_input_files("#revised", V(3)); pg.wait_for_timeout(1500)
        ck(t + "1 files chosen in Model Intelligence", pg.evaluate("document.getElementById('original').files.length") == 1)
        ck(t + "2 professional Model Intelligence visible", pg.is_visible("#view-model"))
        # 3-4 client without any project or re-upload
        pg.select_option("#role-switch", "client"); pg.wait_for_selector(".cl-viewer", timeout=120000); pg.wait_for_timeout(5000)
        n = pg.evaluate("PMIClient.state().viewers.map(v=>v.traceCount())")
        ck(t + "4 client shows actual IFC geometry without reupload", n and n[0] > 50, n)
        ck(t + "4b client viewer large", pg.locator(".cl-viewer").bounding_box()["width"] > vw * 0.6)
        pg.screenshot(path=str(OUT / f"client_{vw}.png"))
        ck(t + "5 rotate and zoom with real pointer", drag_and_wheel(pg, ".cl-host .v3d-canvas"))
        for mode in ("original", "revised", "changes", "both"):
            pg.click(f"button[data-mode={mode}]"); pg.wait_for_timeout(2500)
            ck(t + f"5 client mode {mode}", pg.evaluate("PMIClient.state().viewers.length") == (2 if mode == "both" else 1) and pg.evaluate("PMIClient.state().viewers[0].traceCount()") > 50)
        pg.click("button[data-mode=changes]"); pg.wait_for_timeout(2000); txt = pg.inner_text("#client-root"); low = txt.lower()
        ck(t + "client plain-language summary", "gains 1 storey" in txt and "30 building element" in txt)
        ck(t + "client readiness statuses (no invented values)", "not qualified" in low and "not available" in low and "pending" in low and "€" not in txt and "%" not in txt)
        pg.click("#cl-play"); pg.wait_for_timeout(2800); pg.click("#cl-play")
        ck(t + "6 simplified build-up plays", "Build-up step" in pg.inner_text("#cl-step"), pg.inner_text("#cl-step"))
        pg.click("#cl-restart"); pg.wait_for_timeout(500); ck(t + "6b restart", "Complete building" in pg.inner_text("#cl-step"))
        sha_before = pg.evaluate("PMIConstruct.snapshot().models.revised.gen.binding.model_sha256")
        pg.select_option("#role-switch", "professional"); pg.wait_for_timeout(1200)
        ck(t + "7 professional tabs restored", pg.locator("#tabs button:visible").count() >= 7)
        ck(t + "8 same revision still active", pg.evaluate("PMIConstruct.snapshot().models.revised.gen.binding.model_sha256") == sha_before)
        # register project (stage 2) + compare + open
        pg.click("#tab-mem"); pg.wait_for_timeout(800); pg.fill("#mem-new-name", f"Acceptance {vw}"); pg.click("text=Create project"); pg.wait_for_timeout(1200)
        pg.select_option("#mem-stage", "2"); pg.set_input_files("#mem-file", [V(1), V(3)]); pg.click("#mem-submit"); pg.wait_for_timeout(9000)
        pg.click("#mem-compare"); pg.wait_for_selector("tr[data-cmp]", timeout=240000); pg.click("button[data-open]"); pg.wait_for_timeout(9000)
        pid = pg.evaluate("PMIMemory.state().project"); Path(f"dev_controls/acceptance/project_{vw}.txt").write_text(pid)
        # ---- lifecycle: programme mode (lifecycle and programme are edited by the project manager)
        pg.select_option("#role-switch", "project_manager"); pg.wait_for_timeout(1500)
        pg.click("#tab-life"); pg.wait_for_timeout(3500)
        ck(t + "9 default mode is programme; viewer not forced above the Gantt", "m-programme" in pg.get_attribute("#lc-root", "class") and not pg.is_visible("#lc-stage"))
        ck(t + "9b no programme declared: empty state, no invented dates", pg.locator(".cal-empty").count() == 1 and pg.locator(".cal-bar").count() == 0)
        pg.click("#lc-scenario"); pg.wait_for_timeout(1500)
        cls = [pg.locator(".lc-rail-item").nth(i).get_attribute("class") for i in range(8)]
        ck(t + "10 stage 2 scenario statuses", all("done" in cls[i] for i in (0, 1)) and "now" in cls[2] and "focal" in cls[2] and all("todo" in cls[i] for i in range(3, 8)), cls)
        # programme editor: invalid then valid
        pg.click("#lc-prog-edit"); pg.wait_for_selector("#lc-dlg[open]")
        fill_stage(pg, 1, **{"planned start": "2027-05-01", "planned finish": "2027-04-01"}); pg.click("#lc-prog-save"); pg.wait_for_timeout(800)
        ck(t + "11 invalid date range rejected with message", "before" in pg.inner_text("#lc-prog-error").lower(), pg.inner_text("#lc-prog-error"))
        fill_stage(pg, 1, **{"planned start": "2027-02-08", "planned finish": "2027-03-19", "deadline type": "fixed"})
        fill_stage(pg, 0, **{"planned start": "2027-01-11", "planned finish": "2027-02-05", "deadline type": "fixed"})
        fill_stage(pg, 2, **{"planned start": "2027-03-22", "planned finish": "2027-06-18", "deadline type": "fixed", "responsible role": "Architect"})
        fill_stage(pg, 3, **{"planned start": "2027-06-07", "planned finish": "2027-09-24", "deadline type": "flexible"})       # overlaps stage 2
        fill_stage(pg, 5, **{"planned start": "2028-02-07", "planned finish": "2029-01-26", "deadline type": "flexible"})
        fill_stage(pg, 7, **{"planned start": "2029-04-02", "planned finish": "2029-06-01", "open-ended": True}); pg.click("#lc-prog-save"); pg.wait_for_timeout(800)
        ck(t + "11b open-ended stage with a finish date rejected", "open-ended" in pg.inner_text("#lc-prog-error").lower(), pg.inner_text("#lc-prog-error"))
        fill_stage(pg, 7, **{"planned finish": ""}); pg.fill('#lc-dlg [aria-label="Stage 2 notes"]', "Concept design in progress")
        pg.click("#lc-prog-save"); pg.wait_for_timeout(2500)
        ck(t + "12 programme saved and dialog closed", not pg.evaluate("document.getElementById('lc-dlg').open"), pg.inner_text("#lc-prog-error"))
        rows = pg.locator(".cal-row.stage"); ck(t + "13 all eight RIBA summary rows shown", rows.count() == 8, rows.count())
        gb = pg.locator("#lc-gantt-body").evaluate("e => ({sh:e.scrollHeight, ch:e.clientHeight, ov:getComputedStyle(e).overflowY})")
        ck(t + "13b no nested vertical scroll region hides rows", gb["sh"] <= gb["ch"] + 4, gb)
        ck(t + "13c Stage 5 collapsed by default (no ordinal activities)", pg.locator("#lc-ordinal").count() == 0 and pg.locator(".lc-row.activity").count() == 0)
        gw = pg.locator("#lc-gantt").bounding_box()["width"]; ck(t + "13d Gantt is full width", gw > vw * 0.9, gw)
        ck(t + "13e overlapping stages drawn (2 and 3)", pg.locator(".cal-row.stage .cal-bar.base").count() >= 6)
        ck(t + "13f open-ended stage 7 drawn as open", pg.locator(".cal-row[data-stage='7'] .cal-bar.open").count() == 1)
        ck(t + "13g unknown dates stay empty (stage 4)", "— → —" in pg.locator(".cal-row[data-stage='4'] .cal-dates").inner_text())
        ck(t + "13h sticky stage labels", pg.locator(".cal-l").first.evaluate("e => getComputedStyle(e).position") == "sticky")
        pg.locator(".cal-row[data-stage='3'] .tog").click(); pg.wait_for_timeout(300); ck(t + "13i stage expands for detail", pg.locator(".cal-detail[data-for='3']").count() == 1)
        pg.locator(".cal-row[data-stage='3'] .tog").click()
        pg.screenshot(path=str(OUT / f"programme_{vw}.png"), full_page=True)
        # impact reasoning (side panel under Gantt in programme mode)
        pg.click("#lc-tabs button[data-tab=impact]"); pg.wait_for_timeout(800); imp = pg.inner_text("#lc-side-body"); il = imp.lower()
        ck(t + "14 Completed — reassessment recommended (stage 1; the stage 0 storey rule was removed)", il.count("completed — reassessment recommended") == 1)
        ck(t + "14b current stage direct design revision", "in progress — design change introduced here" in il)
        ck(t + "14c upcoming potential consequences", il.count("not started — potential impact") >= 3)
        ck(t + "14d stage 5 generated impacts + not reopened + trigger revision", "confirmed scope change" in il and "not reopened automatically" in il and "rev-0002" in il and "introduced at stage 2" in il)
        ck(t + "14e RACI responsible/accountable + review status", "responsible" in il and "accountable" in il and "no review task proposed yet" in il)
        ck(t + "14f no quantified delay claimed", "not a delay" in il and "days" not in il)
        pg.click("#lc-propose"); pg.wait_for_timeout(2500); ck(t + "14g propose review tasks", "review task(s)" in pg.inner_text("#lc-side-body"), pg.evaluate("(() => { const m = PMIMemory.state(); return JSON.stringify({role: PMIMemory.role(), project: m.project, open: m.open && [m.open.project, m.open.comparison_id], tasks: (m.tasks||[]).length, btn: !!document.getElementById('lc-propose'), tail: document.getElementById('lc-side-body').innerText.slice(-200)}); })()"))
        # revision-specific proposal
        pg.click("#lc-prog-propose"); pg.wait_for_selector("#lc-dlg[open]"); fill_stage(pg, 3, **{"planned finish": "2027-11-05"}); pg.click("#lc-prog-save"); pg.wait_for_timeout(800)
        ck(t + "15 proposal without reason rejected", "reason" in pg.inner_text("#lc-prog-error").lower(), pg.inner_text("#lc-prog-error"))
        pg.fill("#lc-prog-reason", "Additional storey needs extra coordination time"); pg.click("#lc-prog-save"); pg.wait_for_timeout(2500)
        ck(t + "15b proposal recorded; original bar and proposed bar both shown", pg.locator(".cal-row[data-stage='3'] .cal-bar.prop").count() == 1 and pg.locator(".cal-row[data-stage='3'] .cal-bar.base").count() == 1)
        pg.click("#lc-tabs button[data-tab=impact]"); pg.wait_for_timeout(500); imp = pg.inner_text("#lc-side-body")
        ck(t + "15c side-by-side original vs proposed with reason, not adopted", "2027-09-24" in imp and "2027-11-05" in imp and "not adopted" in imp.lower() and "extra coordination time" in imp)
        pg.screenshot(path=str(OUT / f"proposal_{vw}.png"), full_page=True)
        # client sees programme + proposal
        pg.select_option("#role-switch", "client"); pg.wait_for_selector("#cl-programme", timeout=60000); pg.wait_for_timeout(2500)
        ct = pg.inner_text("#client-root"); cl = ct.lower()
        ck(t + "16 client inherits programme, current stage, proposal, attention box", "2027-09-24" in ct and "2027-11-05" in ct and pg.locator("#cl-attention").count() == 1 and "current" in cl)
        ck(t + "16b client sees consequences as recommendations, no delay", pg.locator("#cl-consequences").count() == 1 and "not a confirmed delay" in cl)
        ck(t + "16c client geometry still drawn", pg.evaluate("PMIClient.state().viewers[0].traceCount()") > 50)
        pg.fill("#client-why", "Proceed"); pg.click("#client-record"); pg.wait_for_timeout(1000); ck(t + "16d client decision recorded (scope only)", "recorded" in pg.inner_text("#client-status"))
        pg.screenshot(path=str(OUT / f"client_programme_{vw}.png"), full_page=True)
        pg.select_option("#role-switch", "project_manager"); pg.wait_for_timeout(1500); pg.click("#tab-life"); pg.wait_for_timeout(2500)
        if full:
            pg.once("dialog", lambda d: d.accept("agreed with the client team")); pg.click("#lc-tabs button[data-tab=impact]"); pg.click("button[data-adopt]"); pg.wait_for_timeout(2500)
            pg.click("#lc-tabs button[data-tab=impact]"); pg.wait_for_timeout(500)
            ck(t + "15d adoption explicit; original baseline preserved", "adopted" in pg.inner_text("#lc-side-body").lower() and pg.evaluate("""async (pid) => { const r = await fetch(`/api/v1/memory/projects/${pid}/programme`); const j = await r.json(); return j.original_baseline.stages['3'].planned_finish; }""", pid) == "2027-09-24")
        # ---- modes
        pg.click("#lc-modes button[data-mode='4d']"); pg.wait_for_timeout(2500)
        ck(t + "17 4D mode shows linked viewer and Gantt", pg.is_visible("#lc-viewer-wrap") and pg.is_visible("#lc-gantt") and pg.evaluate("PMILifecycle.viewer().traceCount()") > 50)
        h0 = pg.locator("#lc-viewer-wrap").bounding_box()["height"]; sp = pg.locator("#lc-split"); sp.scroll_into_view_if_needed(); bb = sp.bounding_box()
        pg.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + 5); pg.mouse.down(); pg.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + 105, steps=6); pg.mouse.up(); pg.wait_for_timeout(500)
        ck(t + "17b split is resizable by pointer", abs(pg.locator("#lc-viewer-wrap").bounding_box()["height"] - h0) > 40, (h0, pg.locator("#lc-viewer-wrap").bounding_box()["height"]))
        pg.locator(".cal-row[data-stage='5'] .tog").click(); pg.wait_for_timeout(600)
        ck(t + "18 stage 5 expands to ordinal sequence, separate from calendar", pg.locator("#lc-ordinal").count() == 1 and "untimed" in pg.inner_text("#lc-ordinal").lower() and pg.locator(".lc-row.phase").count() >= 3 and pg.locator(".lc-row.activity").count() == 0)
        pg.locator(".lc-row.phase .tog").first.click(); pg.wait_for_timeout(400); ck(t + "18b phase expands to activities on demand", pg.locator(".lc-row.activity").count() > 0)
        pg.locator("#lc-controls").scroll_into_view_if_needed(); pg.click("#lc-restart"); pg.click("#lc-play"); pg.wait_for_timeout(2600); pg.click("#lc-play")
        ck(t + "18c 3D progression plays (ordinal layers)", "Layer" in pg.inner_text("#lc-step-label") and "Layer 0" not in pg.inner_text("#lc-step-label"), pg.inner_text("#lc-step-label"))
        pg.locator(".lc-row.phase .lc-l").first.click(); pg.wait_for_timeout(800); ck(t + "18d programme row selects its elements", pg.evaluate("PMILifecycle.state().sel?.kind") == "phase")
        pg.locator("#lc-viewer .v3d-canvas").scroll_into_view_if_needed(); box = pg.locator("#lc-viewer .v3d-canvas").bounding_box(); hit = False
        for fx in (0.5, 0.45, 0.55, 0.4, 0.6, 0.35, 0.65):
            for fy in (0.5, 0.45, 0.55, 0.6, 0.4, 0.65):
                pg.mouse.move(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy); pg.wait_for_timeout(100); pg.mouse.down(); pg.mouse.up(); pg.wait_for_timeout(350)
                if pg.locator(".lc-row.linked").count() > 0: hit = True; break
            if hit: break
        ck(t + "18e geometry click links programme rows", hit)
        pg.screenshot(path=str(OUT / f"4d_{vw}.png"), full_page=True)
        pg.click("#lc-modes button[data-mode='build']"); pg.wait_for_timeout(2500)
        ck(t + "19 building progression mode: large viewer, Gantt hidden", pg.locator("#lc-viewer-wrap").bounding_box()["height"] > vh * 0.55 and not pg.is_visible("#lc-gantt"), pg.locator("#lc-viewer-wrap").bounding_box())
        pg.click("#lc-modes button[data-mode='programme']"); pg.wait_for_timeout(1000)
        pg.locator("#lc-full").scroll_into_view_if_needed(); pg.click("#lc-full"); pg.wait_for_timeout(800)
        ck(t + "20 full-screen Gantt", pg.evaluate("document.body.classList.contains('lc-fullscreen')") and pg.locator("#lc-gantt-body").bounding_box()["height"] > 200)
        pg.evaluate("const z=document.getElementById('lc-zoom'); z.value=60; z.dispatchEvent(new Event('input',{bubbles:true}))"); pg.wait_for_timeout(500)
        ck(t + "20b horizontal zoom widens calendar", pg.locator(".cal-track").first.bounding_box()["width"] > pg.locator("#lc-gantt").bounding_box()["width"] * 0.8)
        pg.screenshot(path=str(OUT / f"fullscreen_{vw}.png")); pg.keyboard.press("Escape"); pg.wait_for_timeout(500)
        ck(t + "20c Escape exits full screen", not pg.evaluate("document.body.classList.contains('lc-fullscreen')"))
        # R0 + Predict
        pg.locator("#lc-source").scroll_into_view_if_needed(); pg.select_option("#lc-source", "r0"); pg.wait_for_timeout(2500)
        ck(t + "21 authenticated R0 stays a separate timed mode", "timed" in pg.inner_text("#lc-context").lower())
        pg.select_option("#lc-source", "ifc"); pg.wait_for_timeout(800)
        pg.click("#lc-tabs button[data-tab=predict]"); pg.wait_for_timeout(400); body = pg.inner_text("#lc-side-body").lower()
        ck(t + "22 MLP wording corrected (40 rows / 39 IDs / 32+8)", "39 project ids" in body and "32 fitting rows" in body and "8 validation rows" in body and "40 historical" not in body, body[:300])
        pg.click("text=Open Predict"); pg.wait_for_timeout(2500); ck(t + "22b Predict reachable", pg.evaluate("PMIShell.state.view") == "construct")
        b.close()

def negative_control(vw, vh):
    t = f"{vw}x{vh} "
    with sync_playwright() as p:
        b, pg = new_page(p, vw, vh)
        pg.set_input_files("#original", V(1)); pg.set_input_files("#revised", V(1)); pg.wait_for_timeout(1000)
        pg.select_option("#role-switch", "client"); pg.wait_for_selector(".cl-viewer", timeout=120000); pg.wait_for_timeout(4000)
        ck(t + "23 identical files: client says identical", "identical" in pg.inner_text("#client-root").lower())
        pg.select_option("#role-switch", "professional"); pg.wait_for_timeout(800); pg.click("#tab-life"); pg.wait_for_timeout(3500)
        pg.click("#lc-tabs button[data-tab=impact]"); pg.wait_for_timeout(600); imp = pg.inner_text("#lc-side-body").lower()
        ck(t + "23b identical files: no impact recommendations", "identical revisions" in imp and "completed — reassessment" not in imp and "stage-by-stage" not in imp, imp[:200])
        b.close()

which = sys.argv[2] if len(sys.argv) > 2 else "all"      # one viewport per fresh store: the client shows the stored project, not session files, once projects exist
if which in ("all", "1920"): run(1920, 1080, True)
if which in ("all", "1600"): run(1600, 900, False)
if which in ("all", "1366"): run(1366, 768, False)
if which in ("all", "negative"): negative_control(1600, 900)
errs = [e for e in errs if "404" not in e and "422" not in e]
ck("no console/page errors", not errs, errs[:3])
print(f"{sum(R)} / {len(R)}")
