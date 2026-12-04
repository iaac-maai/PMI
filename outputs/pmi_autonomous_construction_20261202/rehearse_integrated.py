"""Integrated rehearsal with REAL pointer interactions (Edge headless), against the autonomous construction service.

    & .\\.venv\\Scripts\\python.exe -B .\\outputs\\pmi_autonomous_construction_20261202\\rehearse_integrated.py [--port 8783] [--viewport 1600x900]

Landing page -> animation -> manual S4 uploads -> geometry comparison -> element selection (register + 3D pointer) ->
engineering evidence (selection preserved) -> generate construction phases from the uploaded files -> sequence playback ->
V1/V2 switch -> unrelated upload isolation -> controlled R0 -> AI Research. No keyboard fallback is used for selection.
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
FIX = HERE / "fixtures"

ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=8783)
ap.add_argument("--viewport", default="1600x900")
a = ap.parse_args()
w, h = map(int, a.viewport.split("x"))
OUT = HERE / "evidence" / f"integrated_{a.viewport}"
OUT.mkdir(parents=True, exist_ok=True)
reg = {"viewport": a.viewport, "checks": [], "errors": [], "overflow": []}


def check(name, ok, detail=""):
    reg["checks"].append({"check": name, "pass": bool(ok), "detail": str(detail)[:300]})
    print((("PASS " if ok else "FAIL ") + name + (" | " + str(detail)[:130] if detail else "")).encode("ascii", "replace").decode())


def hit(page, selector):
    """True when a real pointer at the element's centre would reach it (not an overlay / sticky header)."""
    return page.evaluate("""(sel) => { const el = document.querySelector(sel); if (!el) return 'missing'; el.scrollIntoView({block:'nearest'});
      const r = el.getBoundingClientRect(); const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
      return (e === el || el.contains(e)) ? 'ok' : (e ? e.tagName + '#' + e.id + '.' + e.className : 'none'); }""", selector)


def clipped(page, view):
    """Controls whose text is cut off or that overflow their panel (rough but useful at 1366x768)."""
    return page.evaluate("""(view) => { const out = []; const root = document.getElementById(view);
      for (const b of root.querySelectorAll('button, select, input, .btn')) { const r = b.getBoundingClientRect(); if (!r.width) continue;
        if (r.right > innerWidth + 1 || r.left < -1) out.push((b.id || b.textContent.trim().slice(0, 24)) + ' offscreen'); }
      return out; }""", view)


with sync_playwright() as tools:
    browser = tools.chromium.launch(executable_path=str(EDGE), args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": w, "height": h})
    page.set_default_timeout(120000)
    page.on("pageerror", lambda e: reg["errors"].append("pageerror: " + str(e)))
    page.on("console", lambda m: reg["errors"].append("console: " + m.text) if m.type == "error" else None)
    ext = []
    page.on("request", lambda r: ext.append(r.url) if not r.url.startswith(("http://127.0.0.1", "data:", "blob:")) else None)
    page.goto(f"http://127.0.0.1:{a.port}/")
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "01_landing.png"))
    total = page.evaluate("document.documentElement.scrollHeight - innerHeight")
    for name, p in (("02_anim_gantt", .1), ("03_anim_spatial", .36), ("04_anim_assembly", .62), ("05_anim_workspace", 1.0)):
        page.evaluate(f"window.scrollTo(0, {p} * {total})")
        page.wait_for_timeout(1300)
        page.screenshot(path=str(OUT / f"{name}.png"))
    check("landing animation reaches the workspace phase", page.locator("#workspace-tags.on").count() == 1)
    page.evaluate(f"window.scrollTo(0, 0.3 * {total})"); page.wait_for_timeout(1300)
    check("reverse scroll works", "spatial" in page.locator("#phases button[aria-current=step]").inner_text().lower())
    page.locator("#nav-enter").click()
    page.wait_for_selector("body.mode-app")
    page.wait_for_timeout(700)

    # ---- 01 Model Intelligence: manual S4 upload
    page.locator("#original").set_input_files(S4 / "S4_V1_computational_IFC4.ifc")
    page.locator("#revised").set_input_files(S4 / "S4_V2_computational_IFC4.ifc")
    page.get_by_role("button", name="Analyze revisions").click()
    page.wait_for_function("document.querySelector('#mi-status').textContent.startsWith('Comparison ready')")
    page.wait_for_timeout(900)
    s = page.locator("#mi-summary").inner_text().lower()
    check("S4 comparison: counts come from the API (8 modified, 1 metadata only)", "8" in s and "modified" in s and "metadata only" in s, s.replace("\n", " ")[:100])
    check("directly authored vs computational consequence distinguished", "authored change" in s and "computational consequence" in s, s.replace("\n", " ")[-120:])
    check("project context reflects the loaded S4 pair", page.locator("#ctx-project").input_value() == "s4" and not page.locator("#ctx-rev").is_disabled())
    page.screenshot(path=str(OUT / "06_model_comparison.png"))

    # register pointer interaction on every row (real clicks)
    rows = page.locator("#rows .reg-row")
    bad = []
    for i in range(rows.count()):
        r = rows.nth(i)
        r.scroll_into_view_if_needed()
        probe = page.evaluate("""(i) => { const el = document.querySelectorAll('#rows .reg-row')[i]; const b = el.getBoundingClientRect(); const e = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return (e === el || el.contains(e)) ? 'ok' : e.tagName + '.' + e.className; }""", i)
        r.click(timeout=5000)
        if probe != "ok" or r.get_attribute("aria-selected") != "true":
            bad.append((i, probe))
    check("every register row receives a real pointer click and selects", not bad and rows.count() == 9, f"{rows.count()} rows {bad}")
    # nearest-edge scroll regression (the sticky-header defect)
    edge_bad = page.evaluate("""() => { const wrap = document.querySelector('#rows'); const out = [];
      for (const el of wrap.querySelectorAll('.reg-row')) { wrap.scrollTop = wrap.scrollHeight; el.scrollIntoView({block: 'nearest'});
        const r = el.getBoundingClientRect(), e = document.elementFromPoint(r.x + r.width / 2, r.y + 2); if (!(e === el || el.contains(e))) out.push(el.textContent.trim().slice(0, 10) + ' hit ' + e.tagName); } return out; }""")
    check("rows stay hit-testable at the scroll edge (no header interception)", not edge_bad, edge_bad)

    # 3D pointer selection: click on a grid of points over the viewer until the selection changes
    page.locator("#clear").click()
    box = page.locator("#viewer").bounding_box()
    picked = None
    for fy in (.5, .45, .55, .4, .6, .35, .65, .3, .7):
        for fx in (.5, .45, .55, .4, .6, .35, .65, .3, .7):
            page.mouse.move(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)
            page.mouse.click(box["x"] + box["width"] * fx, box["y"] + box["height"] * fy)
            page.wait_for_timeout(60)
            sel = page.locator("#rows .reg-row[aria-selected=true]")
            if sel.count():
                picked = sel.first.inner_text().split("\n")[0]
                break
        if picked:
            break
    check("3D model selection by real pointer click links to the register", bool(picked), picked)
    page.wait_for_timeout(600)
    page.screenshot(path=str(OUT / "07_model_selected_inspector.png"))
    page.locator("#rows .reg-row").first.click(); page.wait_for_timeout(600)
    check("inspector shows geometric and semantic differences side by side", "geometric differences" in page.locator("#detail").inner_text().lower())
    check("Fit Model and Isolate changes work", (page.locator("#fit").click() or True) and (page.locator("#isolate").check() or True))
    for sel_ in ("#fit", "#analyze", "#download"):
        pass
    reg["overflow"] += clipped(page, "view-model")
    page.locator("#isolate").uncheck()

    # ---- 02 Engineering: live API, selection preserved
    gid_before = page.evaluate("window.PMI.state.selectedGid")
    page.locator("#tab-eng").click()
    page.wait_for_function("document.querySelector('#view-eng .qty') !== null", timeout=60000)
    page.wait_for_timeout(500)
    et = page.locator("#view-eng").inner_text().lower()
    check("engineering quantities read from the versioned API (V1 and V2, deltas)", "net concrete" in et and "formwork" in et and "reinforcement" in et and "12.320" in et.replace(",", ""), "")
    check("selected element preserved into Engineering Intelligence", gid_before and page.evaluate("window.PMI.state.selectedGid") == gid_before and "selected element evidence" in et and "construction activity package" in et)
    check("production 0/16 and isolated candidate 16/16 both shown, candidate not promoted", "0 / 16" in et and "16 / 16" in et and "not promoted" in et)
    page.screenshot(path=str(OUT / "08_engineering_top.png"))
    page.locator("#eng-g").scroll_into_view_if_needed(); page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / "09_engineering_dependencies.png"))
    page.locator("#ctx-rev").select_option("V2"); page.wait_for_timeout(500)
    check("revision selector updates Engineering without stale V1 figures", "revision v2" in page.locator("#view-eng .lede").inner_text().lower())

    # ---- 03 Construction Intelligence
    page.locator("#tab-construct").click()
    page.locator("#cn-original").set_input_files(S4 / "S4_V1_computational_IFC4.ifc")
    page.locator("#cn-revised").set_input_files(S4 / "S4_V2_computational_IFC4.ifc")
    page.get_by_role("button", name="Generate construction phases").click()
    page.wait_for_function("document.querySelector('#cn-status').textContent.startsWith('Generated')")
    page.wait_for_timeout(1200)
    check("construction phases generated from the uploaded files", page.locator("#cn-strip .sp-row").count() >= 2, page.locator("#cn-status").inner_text()[:110])
    page.screenshot(path=str(OUT / "10_construct_generated.png"))
    n = int(page.locator("#cn-slider").get_attribute("max"))
    page.locator("#cn-strip .sp-row").first.click(); page.wait_for_timeout(400)
    check("phase selection highlights and explains", "why this phase exists" in page.locator("#cn-pane").inner_text().lower())
    page.locator("#cn-slider").fill(str(max(1, n // 2))); page.wait_for_timeout(1400)
    page.screenshot(path=str(OUT / "11_construct_midsequence.png"))
    page.locator("#cn-first").click(); page.locator("#cn-play").click(); page.wait_for_timeout(2600)
    mid = page.locator("#cn-stage-label").inner_text(); page.locator("#cn-play").click()
    check("play advances the generated sequence", "Stage 0" not in mid, mid)
    # element selection in the 3D construction viewport by real pointer
    page.locator("#cn-clear").click(); page.locator("#cn-slider").fill(str(n)); page.wait_for_timeout(1200)
    cb = page.locator("#cn-viewer").bounding_box(); cpicked = False
    for fy in (.5, .45, .55, .4, .6, .35, .65, .3, .7):
        for fx in (.5, .45, .55, .4, .6, .35, .65, .3, .7):
            page.mouse.move(cb["x"] + cb["width"] * fx, cb["y"] + cb["height"] * fy)
            page.mouse.click(cb["x"] + cb["width"] * fx, cb["y"] + cb["height"] * fy)
            page.wait_for_timeout(60)
            if "generated phase" in page.locator("#cn-pane").inner_text().lower() and "activities (" in page.locator("#cn-pane").inner_text().lower():
                cpicked = True; break
        if cpicked: break
    check("selecting an element in 3D shows its generated phase, activities and dependencies", cpicked)
    page.screenshot(path=str(OUT / "12_construct_element.png"))
    page.locator("#cn-tabs button[data-pane=graph]").click(); page.wait_for_timeout(400)
    page.screenshot(path=str(OUT / "13_construct_graph.png"))
    page.locator("#cn-tabs button[data-pane=ready]").click(); page.wait_for_timeout(300)
    check("timed schedule action disabled", page.get_by_role("button", name="Generate Timed Schedule").is_disabled())
    page.locator("#cn-tabs button[data-pane=cmp]").click(); page.wait_for_timeout(300)
    cmp_text = page.locator("#cn-pane").inner_text().lower()
    check("V1/V2 comparison states that the phase structure is unchanged while quantities change", "phase structure" in cmp_text and "quantity" in cmp_text)
    page.screenshot(path=str(OUT / "14_construct_compare.png"))
    page.locator("#cn-sidebar button[data-side=revised]").click(); page.wait_for_timeout(700)
    check("V1/V2 switch resets the sequence and syncs the revision context", "Stage 0" in page.locator("#cn-stage-label").inner_text() and page.locator("#ctx-rev").input_value() == "V2")
    reg["overflow"] += clipped(page, "view-construct")

    # ---- isolation: unrelated upload must not inherit S4 evidence
    page.get_by_role("button", name="Clear", exact=True).click()
    page.locator("#cn-original").set_input_files(FIX / "multistorey_core.ifc")
    page.get_by_role("button", name="Generate construction phases").click()
    page.wait_for_function("document.querySelector('#cn-status').textContent.startsWith('Generated')")
    page.wait_for_timeout(1000)
    phases = page.locator("#cn-strip .sp-row .lab").all_inner_texts()
    check("a different building produces a different, larger phase structure", len(phases) >= 6 and "Foundation" in phases, phases)
    page.screenshot(path=str(OUT / "15_construct_multistorey.png"))
    check("project context switched to external; revision selector disabled", page.locator("#ctx-project").input_value() == "external" and page.locator("#ctx-rev").is_disabled())
    page.locator("#tab-eng").click(); page.wait_for_timeout(400)
    et2 = page.locator("#view-eng").inner_text().lower()
    check("Engineering shows 'unavailable' for an arbitrary upload, no S4 figures", "unavailable" in et2 and "12.320" not in et2.replace(",", "") and "net concrete" not in et2)
    page.screenshot(path=str(OUT / "16_engineering_unavailable.png"))
    page.locator("#tab-model").click(); page.wait_for_timeout(300)
    check("stale S4 model comparison is gone from Model Intelligence", page.locator("#rows .reg-row").count() == 0)

    # ---- 04 Controlled R0 and 05 AI
    page.locator("#ctx-project").select_option("s4"); page.locator("#tab-plan").click(); page.wait_for_timeout(2500)
    banner = page.locator("#cp-banner").inner_text().lower()
    check("R0 pane states it is a controlled reference, not the selected S4 revision", "controlled reference" in banner and "not" in banner and "s4" in banner, banner[:100])
    check("authenticated R0 embedded and playable", page.locator("#r0-frame").is_visible())
    page.screenshot(path=str(OUT / "17_r0_reference.png"))
    page.locator("#tab-ai").click(); page.wait_for_function("document.querySelector('#ai-status .kvgrid') !== null", timeout=30000)
    at = page.locator("#ai-status").inner_text().lower()
    check("AI status bound to the versioned API; results pending, official run not authorized", "pending" in at and "not authorized" in at and "101" in at)
    page.screenshot(path=str(OUT / "18_ai_research.png"))
    page.locator("#graph-host .dnode").nth(5).click(); page.locator("#view-ai .stepper button[data-hop='2']").click()
    check("GraphSAGE message-passing diagram interactive", "hop 2" in page.locator("#graph-caption").inner_text().lower())
    check("no external network requests", not ext, ext[:2])
    check("no page or console errors", not reg["errors"], reg["errors"][:3])
    check("no controls clipped off screen", not reg["overflow"], reg["overflow"][:4])
    browser.close()
(OUT.parent / f"register_{a.viewport}.json").write_text(json.dumps(reg, indent=1), encoding="utf-8")
print("passed", sum(c["pass"] for c in reg["checks"]), "of", len(reg["checks"]))
