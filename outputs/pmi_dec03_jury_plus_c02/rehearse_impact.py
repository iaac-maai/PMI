"""Run the Construction Impact browser rehearsal against a locally launched candidate."""

import argparse
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
S4 = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
V1 = S4 / "S4_V1_computational_IFC4.ifc"
V2 = S4 / "S4_V2_computational_IFC4.ifc"
VIEWPORTS = ((1920, 1080), (1600, 900), (1366, 768))


def record_playback(page, target):
    from PIL import Image

    frames = []
    for _ in range(10):
        image = Image.open(BytesIO(page.screenshot(type="png"))).convert("RGB")
        image.thumbnail((1000, 620))
        frames.append(image)
        page.wait_for_timeout(240)
    frames[0].save(target, save_all=True, append_images=frames[1:], duration=300, loop=0, optimize=True)


def rehearsal(browser, url, width, height, output, record=False):
    out = output / f"browser_{width}x{height}"
    out.mkdir(parents=True, exist_ok=True)
    report = {"viewport": [width, height], "checks": [], "page_errors": [], "external_requests": []}

    def check(label, passes):
        report["checks"].append({"check": label, "pass": bool(passes)})
        if not passes:
            raise AssertionError(label)

    page = browser.new_page(viewport={"width": width, "height": height}, accept_downloads=True)
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: report["page_errors"].append(str(e)))
    page.on("request", lambda req: report["external_requests"].append(req.url)
            if not req.url.startswith(("http://127.0.0.1:", "data:", "blob:")) else None)
    try:
        page.goto(url)
        page.locator("#nav-enter").click()
        page.locator("#original").set_input_files(V1)
        page.locator("#revised").set_input_files(V2)
        page.get_by_role("button", name="Analyze revisions").click()
        page.locator("#mi-impact-open").wait_for(timeout=90000)
        check("automatic impact after actual IFC upload", "Untimed impact assessment" in page.locator("#mi-impact-status").inner_text())
        check("architecture activity reports its own comparison", "Comparison ready" in page.locator("#mi-status").inner_text())
        check("upload remains bound to S4", page.locator("#ctx-project").input_value() == "s4")
        rows = page.locator("#rows .reg-row")
        for i in range(rows.count()):
            row = rows.nth(i)
            row.click(timeout=3000)
            if row.get_attribute("aria-selected") != "true":
                check("register receives pointer selections", False)
        check("register receives pointer selections for all nine elements", rows.count() == 9)
        check("scroll-edge register remains pointer hit-testable", page.evaluate("""() => {
            const box = document.querySelector('#rows');
            return [...box.querySelectorAll('.reg-row')].every(row => {
                box.scrollTop = box.scrollHeight;
                row.scrollIntoView({block:'nearest'});
                const r = row.getBoundingClientRect();
                const hit = document.elementFromPoint(r.x + r.width / 2, r.y + 3);
                return hit === row || row.contains(hit);
            });
        }"""))
        page.locator("#mi-impact-open").click()
        strip = page.locator("#cn-strip button[data-impact]")
        strip.first.wait_for()
        check("affected phases in the dependency-layer strip", strip.count() >= 2 and strip.first.get_attribute("data-impact") == "direct")
        page.locator("#cn-viewer canvas").first.wait_for()
        check("actual uploaded mesh plotted", page.evaluate("document.querySelector('#cn-viewer').data?.some(t => t.type === 'mesh3d')"))
        page.screenshot(path=str(out / "01_phase_overlay.png"))
        strip.first.click()
        pane = page.locator("#cn-pane")
        check("phase selection explains classification", "phase classification" in pane.inner_text().lower() and "explanations" in pane.inner_text().lower())
        page.get_by_role("combobox", name="Filter phase impact").select_option("direct")
        check("filter limits phase list to direct", pane.locator(".impact-phase").count() > 0 and not pane.locator(".impact-phase:not([data-impact=direct])").count())
        page.get_by_role("combobox", name="Filter phase impact").select_option("all")
        page.locator("#cn-only-affected").check()
        page.locator("#cn-fit").click()
        check("isolation and Fit Model are available on loaded geometry", page.locator("#cn-only-affected").is_checked() and page.locator("#cn-fit").is_enabled())

        direct = pane.get_by_role("button", name="Direct element", exact=False).first
        if not direct.count():
            strip.last.click()
        pane.get_by_role("button", name="Direct element", exact=False).first.click()
        check("linked element evidence visible", "explanations" in pane.inner_text().lower())
        page.screenshot(path=str(out / "02_impact_inspector.png"))

        # Select a real point on the uploaded model and require the linked inspector to change.
        page.locator("#cn-clear").click()
        viewer = page.locator("#cn-viewer")
        box = viewer.bounding_box()
        picked = False
        for fy, fx in ((.5, .5), (.45, .55), (.55, .45), (.6, .5), (.4, .5), (.5, .6), (.5, .4), (.58, .62), (.42, .38)):
            page.mouse.click(box["x"] + fx * box["width"], box["y"] + fy * box["height"])
            if pane.locator("h4").first.count() and pane.locator("h4").first.inner_text().lower() not in ("phases", ""):
                picked = True
                break
        check("3D pointer selects linked element", picked)

        previous = page.locator("#cn-slider").input_value()
        page.locator("#cn-play").click()
        page.wait_for_function("n => document.getElementById('cn-slider').value !== n", arg=previous)
        if record:
            record_playback(page, out / "construction_impact_playback.gif")
        if page.locator("#cn-play").get_attribute("aria-pressed") == "true":
            page.locator("#cn-play").click()
        check("untimed playback advances while overlay remains active", page.locator("#cn-mode").input_value() == "impact")
        page.locator("#cn-sidebar [data-side=original]").click()
        check("baseline revision switch", page.locator("#cn-sidebar [data-side=original]").get_attribute("aria-pressed") == "true")
        page.locator("#cn-sidebar [data-side=revised]").click()
        check("revised revision switch", page.locator("#cn-sidebar [data-side=revised]").get_attribute("aria-pressed") == "true")

        graph = page.locator('#cn-tabs [data-pane="graph"]')
        graph.click()
        dependency = pane.locator(".impact-edge-hit").first
        if dependency.count():
            dependency.scroll_into_view_if_needed()
            point = dependency.evaluate("""el => {
                const matrix = el.getScreenCTM();
                for (const fraction of [.45, .55, .25, .75, .1, .9]) {
                    const p = el.getPointAtLength(el.getTotalLength() * fraction).matrixTransform(matrix);
                    if (document.elementFromPoint(p.x, p.y) === el) return {x:p.x, y:p.y};
                }
                return null;
            }""")
            check("dependency edge is pointer hit-testable", point)
            page.mouse.click(point["x"], point["y"])
            check("dependency inspector exposes qualification and provenance", all(word in pane.inner_text().lower()
                  for word in ("dependency evidence", "qualification", "source evidence")))
            pane.get_by_role("button", name="Predecessor", exact=False).first.click()
            check("dependency endpoint opens the linked activity", pane.locator("h4").first.inner_text().lower() not in ("phases", ""))
        else:
            check("dependency graph edges are present", False)
        page.locator("#cn-impact-tab").click()
        with page.expect_download() as downloaded:
            pane.get_by_role("button", name="Export impact evidence").click()
        payload = json.loads(downloaded.value.path().read_bytes())
        check("export is fingerprint bound and excludes meshes", payload["context"]["project_id"] == "s4" and "generations" not in payload["data"])
        check("path exports include reviewed dependency edges", any(row.get("path") for row in payload["data"]["impacts"]))

        def inject_stale(route):
            response = route.fetch()
            payload = response.json()
            payload["context"]["revised_sha256"] = "0" * 64
            route.fulfill(response=response, json=payload)

        page.route("**/api/v1/impact/assess", inject_stale, times=1)
        pane.get_by_role("button", name="Analyze again").click()
        page.wait_for_function("document.querySelector('#mi-impact-status').textContent.includes('does not match')", timeout=90000)
        check("stale or different-pair payload rejected", page.locator("#mi-impact-open").is_hidden())
        page.locator("#tab-model").click()
        page.locator("#mi-impact-analyze").click()
        page.locator("#mi-impact-open").wait_for(timeout=90000)
        check("manual retry restores verified impact", page.locator("#mi-impact-open").is_visible())

        page.locator("#tab-plan").click()
        page.locator("#r0-frame").wait_for()
        check("authenticated R0 remains separate", page.locator("#r0-frame").get_attribute("src") == "http://127.0.0.1:8765/"
              and "authenticated r0 ready" in page.locator("#cp-status").inner_text().lower())
        page.frame_locator("#r0-frame").get_by_role("heading", name="R0 construction sequence").wait_for()
        page.screenshot(path=str(out / "03_r0_control.png"))
        check("no runtime errors", report["page_errors"] == [])
        check("no external requests", report["external_requests"] == [])
    except Exception as exc:
        report["error"] = str(exc)
        page.screenshot(path=str(out / "failure.png"), timeout=6000)
    finally:
        (out / "register.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        page.close()
    print(f"{width}x{height}: {sum(row['pass'] for row in report['checks'])}/{len(report['checks'])} checks", flush=True)
    if report.get("error"):
        print(report["error"], flush=True)
    return "error" not in report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8784)
    parser.add_argument("--viewport", choices=[f"{w}x{h}" for w, h in VIEWPORTS])
    parser.add_argument("--output", type=Path, default=HERE / "evidence")
    parser.add_argument("--record", action="store_true", help="save an animated capture of the live 1600x900 playback")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="pmi-impact-browser-") as temporary, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=str(EDGE), downloads_path=temporary,
                                             args=["--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        chosen = [size for size in VIEWPORTS if not args.viewport or args.viewport == f"{size[0]}x{size[1]}"]
        results = [rehearsal(browser, f"http://127.0.0.1:{args.port}/", *size, args.output,
                             record=args.record and size == (1600, 900)) for size in chosen]
        browser.close()
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
