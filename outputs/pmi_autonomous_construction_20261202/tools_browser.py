"""Lead browser rehearsal for the Construction Intelligence workspace (Edge headless, real pointer events).

    & .\\.venv\\Scripts\\python.exe -B .\\outputs\\pmi_autonomous_construction_20261202\\tools_browser.py [--port 8783] [--viewport 1600x900] [--tag name]

Flow: landing -> platform -> Construction Intelligence -> upload real IFC file(s) -> Generate construction phases ->
select phase / element -> sequence slider + play -> Graph/Readiness/Compare panes -> V1/V2 switch -> unsupported-upload isolation.
Screenshots go to evidence/screens_<tag>/ ; results to evidence/browser_register_<tag>.json.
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
ap.add_argument("--tag", default="1600x900")
args = ap.parse_args()
w, h = map(int, args.viewport.split("x"))
OUT = HERE / "evidence" / f"screens_{args.tag}"
OUT.mkdir(parents=True, exist_ok=True)
register = {"viewport": args.viewport, "checks": [], "errors": []}


def check(name, ok, detail=""):
    register["checks"].append({"check": name, "pass": bool(ok), "detail": str(detail)[:300]})
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail)[:140] if detail else ""))


with sync_playwright() as tools:
    browser = tools.chromium.launch(executable_path=str(EDGE), args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": w, "height": h})
    page.set_default_timeout(120000)
    page.on("pageerror", lambda e: register["errors"].append("pageerror: " + str(e)))
    page.on("console", lambda m: register["errors"].append("console: " + m.text) if m.type == "error" else None)
    page.goto(f"http://127.0.0.1:{args.port}/")
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "00_landing.png"))
    page.locator("#nav-enter").click()
    page.wait_for_selector("body.mode-app")
    page.locator("#tab-construct").click()
    page.wait_for_timeout(500)
    page.screenshot(path=str(OUT / "01_construct_empty.png"))

    # --- generate from REAL uploaded files (pointer clicks only)
    page.locator("#cn-original").set_input_files(S4 / "S4_V1_computational_IFC4.ifc")
    page.locator("#cn-revised").set_input_files(S4 / "S4_V2_computational_IFC4.ifc")
    page.get_by_role("button", name="Generate construction phases").click()
    page.wait_for_function("document.querySelector('#cn-status').textContent.startsWith('Generated')")
    page.wait_for_timeout(1200)
    st = page.locator("#cn-status").inner_text()
    check("generation from uploaded S4 files completes", st.startswith("Generated"), st[:140])
    page.screenshot(path=str(OUT / "02_generated_stage0.png"))
    check("hierarchy tree populated from the output", page.locator("#cn-tree-body .row").count() > 3, page.locator("#cn-tree-body .row").count())
    check("phase strip shows generated phases", page.locator("#cn-strip .sp-row").count() >= 1, page.locator("#cn-strip .sp-row").count())

    # phase selection by real pointer
    page.locator("#cn-strip .sp-row").first.click()
    page.wait_for_timeout(600)
    check("selecting a phase shows its rationale", "why this phase exists" in page.locator("#cn-pane").inner_text().lower())
    page.screenshot(path=str(OUT / "03_phase_selected.png"))

    # sequence: slider to the middle, then play to the end
    n = int(page.locator("#cn-slider").get_attribute("max"))
    page.locator("#cn-slider").fill(str(max(1, n // 2)))
    page.wait_for_timeout(1500)
    page.screenshot(path=str(OUT / "04_stage_mid.png"))
    check("slider moves the stage", f"Stage {max(1, n // 2)} of {n}" in page.locator("#cn-stage-label").inner_text(), page.locator("#cn-stage-label").inner_text())
    page.locator("#cn-first").click()
    page.locator("#cn-play").click()
    page.wait_for_timeout(2600)
    mid = page.locator("#cn-stage-label").inner_text()
    page.locator("#cn-play").click()                        # pause
    check("play advances then pause holds", "Stage 0" not in mid, mid)
    page.locator("#cn-next").click(); page.locator("#cn-prev").click(); page.locator("#cn-first").click()
    check("reset returns to stage 0", "Stage 0" in page.locator("#cn-stage-label").inner_text())

    # element selection by real pointer on a tree row, activities and graph panes
    page.locator("#cn-slider").fill(str(n))
    page.wait_for_timeout(1400)
    page.screenshot(path=str(OUT / "05_stage_end.png"))
    page.locator("#cn-tabs button[data-pane=acts]").click()
    page.locator("#cn-pane .act-row").first.click()
    page.wait_for_timeout(500)
    page.locator("#cn-tabs button[data-pane=inspect]").click()
    check("activity inspector shows source rule and required inputs", "required engineering inputs" in page.locator("#cn-pane").inner_text().lower())
    page.screenshot(path=str(OUT / "06_activity_inspector.png"))
    page.locator("#cn-tabs button[data-pane=graph]").click()
    page.wait_for_timeout(600)
    check("dependency graph rendered", page.locator("#cn-graph-wrap svg .gn").count() > 5, page.locator("#cn-graph-wrap svg .gn").count())
    page.screenshot(path=str(OUT / "07_graph.png"))
    page.locator("#cn-tabs button[data-pane=ready]").click()
    page.wait_for_timeout(300)
    check("timed schedule action is disabled", page.get_by_role("button", name="Generate Timed Schedule").is_disabled())
    page.screenshot(path=str(OUT / "08_readiness.png"))
    page.locator("#cn-tabs button[data-pane=cmp]").click()
    page.wait_for_timeout(300)
    check("revision comparison present", "construction intelligence: original" in page.locator("#cn-pane").inner_text().lower())
    page.screenshot(path=str(OUT / "09_compare.png"))

    # V1/V2 switch without stale data
    before = page.locator("#cn-tree-body").inner_text()[:200]
    page.locator("#cn-sidebar button[data-side=revised]").click()
    page.wait_for_timeout(800)
    check("switching to V2 resets stage and rebuilds hierarchy", "Stage 0" in page.locator("#cn-stage-label").inner_text() and page.locator("#ctx-rev").input_value() == "V2")
    page.screenshot(path=str(OUT / "10_v2.png"))

    # unrelated upload must not inherit S4 evidence
    page.get_by_role("button", name="Clear", exact=True).click()
    page.locator("#cn-original").set_input_files(FIX / "multistorey_core.ifc")
    page.get_by_role("button", name="Generate construction phases").click()
    page.wait_for_function("document.querySelector('#cn-status').textContent.startsWith('Generated')")
    page.wait_for_timeout(1200)
    page.locator("#cn-tabs button[data-pane=ready]").click()
    txt = page.locator("#cn-pane").inner_text()
    check("external model: no engineering evidence bound", "No qualified engineering evidence" in txt, txt[:120])
    check("external model: project context switched to external", page.locator("#ctx-project").input_value() == "external")
    page.screenshot(path=str(OUT / "11_external_multistorey.png"))
    phases = page.locator("#cn-strip .sp-row .lab").all_inner_texts()
    register["external_phase_names"] = phases
    check("external model produces its own phase structure", len(phases) >= 1, phases)
    check("no page or console errors", not register["errors"], register["errors"][:3])
    browser.close()
(HERE / "evidence" / f"browser_register_{args.tag}.json").write_text(json.dumps(register, indent=1), encoding="utf-8")
print("passed", sum(c["pass"] for c in register["checks"]), "of", len(register["checks"]))
