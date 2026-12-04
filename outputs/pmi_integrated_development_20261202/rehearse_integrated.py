"""One serial browser rehearsal on preserved REV3 and the integrated services."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from contracts import S4
from service import Handler, IntegrationServer, planning_status


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCES = REPO / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "rehearsal")
    parser.add_argument("--ui", choices=("rev3", "option-a"), default="rev3")
    args = parser.parse_args()
    ui = args.ui
    target = args.output
    for rev, pin in S4.items():
        assert sha256((SOURCES / f"S4_{rev}_computational_IFC4.ifc").read_bytes()).hexdigest() == pin
    target.mkdir(exist_ok=False)
    with IntegrationServer(("127.0.0.1", 0), Handler) as server, sync_playwright() as pw:
        server.ui_mode = ui
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            browser = pw.chromium.launch(executable_path=str(EDGE), args=[
                "--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
            ])
            page = browser.new_page(viewport={"width": 1500, "height": 1050},
                                    accept_downloads=True, reduced_motion="reduce")
            page.set_default_timeout(45000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url + ("/#model" if ui == "option-a" else "/"))
            page.locator("#original").set_input_files(SOURCES / "S4_V1_computational_IFC4.ifc")
            page.locator("#revised").set_input_files(SOURCES / "S4_V2_computational_IFC4.ifc")
            with page.expect_response(lambda response: response.url == url + "/analyze") as upload:
                page.locator("#analyze").click()
            payload = upload.value.json()
            assert upload.value.ok, payload
            assert payload["counts"] == {"modified": 8, "metadata_only": 1}
            assert payload["contexts"]["revised"]["source_model_sha256"] == S4["V2"]
            status_id = "#mi-status" if ui == "option-a" else "#status"
            page.wait_for_function("selector => document.querySelector(selector).textContent.startsWith('Comparison ready')",
                                   arg=status_id)
            page.wait_for_function("!!document.querySelector('#viewer')._fullLayout.scene._scene.glplot")
            column = next(row for row in payload["rows"] if row["ifc_class"] == "IfcColumn")
            previous_color = page.evaluate("gid => document.querySelector('#viewer').data.find(t => t.meta === gid).color",
                                           column["global_id"])
            row_button = page.locator('button[data-gid="' + column["global_id"] + '"]')
            if ui == "option-a":
                row_button.press("Enter")
            else:
                row_button.click()
            page.wait_for_function("([gid,colour]) => document.querySelector('#viewer').data.some(t => t.meta === gid && t.color !== colour)",
                                   arg=[column["global_id"], previous_color])
            assert column["global_id"] in page.locator("#detail").inner_text()
            page.screenshot(path=target / "s4_integrated_live.png")
            with page.expect_download() as downloaded:
                page.locator("#download").click()
            downloaded.value.save_as(target / "s4_http_export.json")
            if ui == "option-a":
                page.locator("#tab-eng").click()
                assert page.locator("#view-eng").is_visible()
            page.locator("#tab-ai" if ui == "option-a" else "#ai-nav").click()
            assert page.locator("#view-ai" if ui == "option-a" else "#research").is_visible()
            page.locator("#tab-plan" if ui == "option-a" else "#planning-nav").click()
            plan = planning_status()
            if plan["ready"]:
                page.frame_locator("#r0-frame").locator("#workspace").wait_for(state="visible")
                frame = page.frame_locator("#r0-frame")
                assert "88 pending" in frame.locator("header").inner_text()
                assert frame.locator("#gantt .row").count() == 21
                assert "14850" in (frame.locator("#proof").inner_text().replace(",", "").replace(" ", ""))
                frame.locator("#gantt .row").first.press("Enter")
                assert frame.locator("#elements button[aria-pressed=true]").count() == 1
                frame.locator("#clear").click()
                frame.locator("#scrub").press("End")
                assert frame.locator("#active").inner_text() == "0 active"
                assert frame.locator("#complete").inner_text() == "21 completed"
            else:
                plan_status = "#cp-status" if ui == "option-a" else "#planning-status"
                page.wait_for_function("selector => !document.querySelector(selector).textContent.includes('Checking')",
                                       arg=plan_status)
                assert page.locator("#r0-frame").is_hidden()
            page.locator("#tab-model" if ui == "option-a" else "#model-nav").click()
            assert page.locator("#mi-main" if ui == "option-a" else "#results").is_visible()
            assert not errors, errors
            result = json.loads((target / "s4_http_export.json").read_bytes())
            print("Actual browser IFC4 upload, selection, export and Model/AI/Planning navigation passed.")
            print(result["timings"], "R0 ready:", plan["ready"])
            (target / "receipt.json").write_text(json.dumps({
                "browser": browser.version, "ui": ui,
                "planning": plan, "counts": payload["counts"], "timings": result["timings"],
                "outcome": "developer browser rehearsal passed",
            }, indent=2), encoding="utf-8")
            browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
