"""Rehearse the preserved Option A frontend against Phase II endpoints."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright

from service_v2 import HERE, IntegrationServer, PhaseIIHandler, S4
from services import planning_status


ROOT = HERE.parents[2]
SOURCES = ROOT / "research/teammateA_handover/latest_speckle_transfer/15_S4_Computational_IFC_R2/ifc"
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "rehearsal")
    target = parser.parse_args().output
    target.mkdir(exist_ok=False)
    with IntegrationServer(("127.0.0.1", 0), PhaseIIHandler) as server, sync_playwright() as pw:
        server.ui_mode = "option-a"
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            browser = pw.chromium.launch(executable_path=str(EDGE), args=[
                "--enable-webgl", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
            ])
            page = browser.new_page(viewport={"width": 1600, "height": 1050}, accept_downloads=True)
            page.set_default_timeout(12000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            assert page.locator("#canvas").is_visible()
            page.locator("#phases button").nth(2).click()
            page.wait_for_function("document.querySelectorAll('#phases button')[2].hasAttribute('aria-current')")
            page.screenshot(path=target / "option_a_landing.png")
            page.locator("#skip").click()
            page.locator("#original").set_input_files(SOURCES / "S4_V1_computational_IFC4.ifc")
            page.locator("#revised").set_input_files(SOURCES / "S4_V2_computational_IFC4.ifc")
            with page.expect_response(lambda response: response.url == url + "analyze") as upload:
                page.locator("#analyze").click()
            payload = upload.value.json()
            assert upload.value.ok and payload["counts"] == {"modified": 8, "metadata_only": 1}, payload
            page.wait_for_function("document.querySelector('#mi-status').textContent.startsWith('Comparison ready')")
            page.wait_for_function("!!document.querySelector('#viewer')._fullLayout.scene._scene.glplot")
            # Use a visible, unobstructed register control instead of forcing a click through the sticky header.
            point = page.locator("#rows button").evaluate_all("""buttons => {
                for (const button of buttons) {
                    const r = button.getBoundingClientRect();
                    const x=r.left+r.width/2, y=r.top+r.height/2;
                    if (button.contains(document.elementFromPoint(x,y))) return {x,y,gid:button.dataset.gid};
                }
                return null;
            }""")
            assert point, "No unobstructed visible change row."
            page.mouse.click(point["x"], point["y"])
            assert point["gid"] in page.locator("#detail").inner_text()
            first = page.locator("#rows button").first
            first.press("Enter")
            selected = first.get_attribute("data-gid")
            assert selected in page.locator("#detail").inner_text()
            page.evaluate("Plotly.relayout(document.querySelector('#viewer'), {'scene.camera.eye': {x:4,y:4,z:4}})")
            page.locator("#fit").click()
            page.wait_for_function("document.querySelector('#viewer').layout.scene.camera.eye.x !== 4")
            page.screenshot(path=target / "option_a_s4.png")
            with page.expect_download() as downloaded:
                page.locator("#download").click()
            downloaded.value.save_as(target / "s4_live_export.json")
            page.locator("#tab-eng").click()
            page.locator("#ctx-rev").select_option("V2")
            page.screenshot(path=target / "option_a_engineering.png")
            result = page.evaluate("""async ({pin1,pin2,gid}) => {
              const {evidenceClient} = await import('/api/v2/binding.mjs');
              const client=evidenceClient();
              const old=client.engineering('V1',pin1);
              const current=await client.engineering('V2',pin2);
              const ignored=await old;
              const element=await client.element('V2',pin2,gid);
              const science=await client.research();
              return {staleDiscarded:ignored===null, context:current.context, element:element.data.global_id,
                      research:science.data, engineeringCount:current.data.engineering.elements.length};
            }""", {"pin1": S4["V1"], "pin2": S4["V2"], "gid": selected})
            assert result["staleDiscarded"] and result["context"]["revision"] == "V2"
            assert result["element"] == selected and result["engineeringCount"] == 9
            assert result["research"]["official_run_authorized"] is False
            page.locator("#tab-ai").click()
            page.screenshot(path=target / "option_a_ai.png")
            assert planning_status()["ready"]
            page.locator("#tab-plan").click()
            frame = page.frame_locator("#r0-frame")
            frame.locator("#workspace").wait_for(state="visible")
            assert "14850" in (frame.locator("#proof").inner_text().replace(",", "").replace(" ", ""))
            assert frame.locator("#gantt .row").count() == 21
            frame.locator("#clear").click()
            frame.locator("#scrub").press("End")
            assert frame.locator("#active").inner_text() == "0 active"
            assert frame.locator("#complete").inner_text() == "21 completed"
            page.screenshot(path=target / "option_a_r0.png")
            with patch("service.planning_status", return_value={"ready": False, "message": "Authenticated R0 unavailable."}):
                page.locator("#planning-retry").click()
                page.locator("#r0-frame").wait_for(state="hidden")
                assert "unavailable" in page.locator("#cp-status").inner_text()
            assert not errors, errors
            report_path = target / "s4_live_export.json"
            data = json.loads(report_path.read_bytes())
            (target / "receipt.json").write_text(json.dumps({
                "browser": browser.version, "counts": payload["counts"], "timings": data["timings"],
                "pointer_selection_gid": point["gid"], "keyboard_selection_gid": selected,
                "api_binding": result, "r0_completion": "0 active / 21 completed",
                "r0_unavailable": "injected service reply (existing R0 unchanged)",
                "export_sha256": sha256(report_path.read_bytes()).hexdigest(),
            }, indent=2), encoding="utf-8")
            print("Phase II actual upload, pointer/keyboard, Fit Model, all tabs, R0 and API binding helper passed.")
            browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
