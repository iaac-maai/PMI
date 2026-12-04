"""Jury-plus browser verification (real pointer input, installed Edge). Usage: jury_plus_browser_suite.py <outdir> <port>
IFC upload -> Construction Intelligence -> Predict -> scenarios -> Explore Neural Network (rotate, zoom, pan, select neuron/edge, replay, compare)
-> stale invalidation -> negative control -> navigate away/back -> export. Numerical trace equivalence is re-checked in Python (numpy) from the recorded responses."""
import json, sys, urllib.request
from pathlib import Path
import numpy as np
from playwright.sync_api import sync_playwright
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); PORT = sys.argv[2]
BASE = f"http://127.0.0.1:{PORT}/"; EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
R = {"checks": {}, "detail": {}, "errors": [], "external": [], "http": []}


def ck(k, v, d=None):
    R["checks"][k] = bool(v)
    if d is not None:
        R["detail"][k] = d


NET = json.load(urllib.request.urlopen(BASE + "api/v1/prediction/duration/network"))


def ref(inputs):
    p = NET["preprocessing"]; x = (np.array([inputs[f] for f in NET["features"]], float) - p["scaler_mean"]) / p["scaler_scale"]; st = [x]
    for L in NET["layers"]:
        z = np.array(L["weights"]) @ st[-1] + np.array(L["bias"]); st.append(np.maximum(z, 0) if L["activation"] == "ReLU" else z)
    return st, float(st[-1][0] * p["target_scale"] + p["target_mean"])


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EDGE, headless=True)
    for W, H in ((1920, 1080), (1600, 900), (1366, 768)):
        tag = f"{W}x{H}"; page = b.new_context(viewport={"width": W, "height": H}, accept_downloads=True).new_page(); page.set_default_timeout(60000)
        nap = lambda s: page.wait_for_timeout(int(s * 1000))
        page.on("pageerror", lambda e: R["errors"].append(str(e)[:200]))
        page.on("console", lambda m: m.type == "error" and "status of 422" not in m.text and R["errors"].append("console " + m.text[:200]))
        page.on("request", lambda r: not r.url.startswith(BASE) and not r.url.startswith(("data:", "blob:")) and R["external"].append(r.url[:100]))

        def on_resp(r, tag=tag):
            if r.url.endswith("/prediction/duration") and r.request.method == "POST":
                try: body = r.json()
                except Exception: body = {}
                R["http"].append({"view": tag, "status": r.status, "request": json.loads(r.request.post_data or "{}"), "response": body})
        page.on("response", on_resp)

        def click(loc):
            loc.scroll_into_view_if_needed(); bb = loc.bounding_box(); page.mouse.move(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2); page.mouse.down(); page.mouse.up()
        pane = lambda: page.locator("#cn-pane").inner_text()
        vz = lambda: page.evaluate("() => window.PMIPredict.viz() ? window.PMIPredict.viz().state : null")
        stats = lambda: page.evaluate("() => ({...window.PMINetViz.stats})")
        scn = lambda: page.locator('#cn-pane select[aria-label="Sensitivity scenario"]')
        page.goto(BASE); click(page.locator("#nav-enter")); nap(.8)
        page.locator("#original").set_input_files(M / "PMI_Multistorey_V1.ifc"); page.locator("#revised").set_input_files(M / "PMI_Multistorey_V2.ifc")
        click(page.get_by_role("button", name="Analyze revisions")); page.locator("#mi-impact-open").wait_for(timeout=180000)
        click(page.locator("#tab-construct")); nap(1.5); click(page.locator("#cn-predict-tab")); nap(1.4)
        t = pane()
        ck(f"{tag}: sections A-F present in order", (lambda q: all(x in q for x in ("a · project", "b · original", "c · live prediction", "d · explore neural network", "e · evaluation", "f · limitations")) and q.index("a · project") < q.index("b · original") < q.index("c · live prediction") < q.index("d · explore") < q.index("e · evaluation") < q.index("f · limitations"))(t.lower()))
        ck(f"{tag}: compare mode on by default for original/revised", page.locator("#cn-pane .pi input[type=checkbox]").is_checked())
        scn().select_option("combined"); click(page.get_by_role("button", name="Populate editable inputs")); nap(.5)
        vals = page.evaluate("() => [...document.querySelectorAll('#cn-pane .pi table input')].map(i => i.value)")
        ck(f"{tag}: scenario fills editable inputs (original = Sl.no 5 row; revised differs); nothing predicted yet", vals[0::2][1] == "19992" and vals[1::2][1] != "19992" and "Forward pass executed" not in pane())
        n0 = len(R["http"]); click(page.locator("#cn-pane").get_by_role("button", name="Run prediction")); page.get_by_text("Forward pass executed").first.wait_for(); nap(1.2)
        new = R["http"][n0:]
        ck(f"{tag}: two accepted inferences with traces for the exact entered descriptors", len(new) == 2 and all(x["status"] == 200 and x["response"]["executed"] and "trace" in x["response"] and x["request"]["include_trace"] is True for x in new))
        t = pane(); A, C = new[0]["response"], new[1]["response"]
        ck(f"{tag}: comparison shows predictions, absolute and relative difference, changed descriptors, request ids, times, fingerprint, provenance",
           all(x in t for x in ("Original prediction", "Revised prediction", "Absolute difference", "Relative difference", "Changed descriptors", "BuiltArea:", A["request_id"], C["request_id"], "Model fingerprint", "Input provenance")) and "% of the original" in t)
        d = round(abs(C["prediction"] - A["prediction"]), 4)
        ck(f"{tag}: displayed difference equals backend difference", f"{d:g}" in t, [A["prediction"], C["prediction"], d])
        for x in new:
            r = x["response"]; inputs = {i["feature"]: i["value"] for i in r["inputs"]}; st, pred = ref(inputs)
            ok = abs(pred - r["prediction"]) < 1e-3 and np.abs(np.array(r["trace"]["scaled_input"]) - st[0]).max() < 1e-5 and all(np.abs(np.array(L["post"]) - st[k + 1]).max() < 1e-4 for k, L in enumerate(r["trace"]["layers"]))
            ck(f"{tag}: trace ({r['binding']['revision_id'][:8]}) equals the independent float64 reference", ok)
        click(page.locator("#cn-pane summary", has_text="Explore Neural Network")); page.locator("#cn-pane canvas.nnv-canvas").wait_for(); nap(.8)
        ck(f"{tag}: explorer shows 9→16→8→1 and 305 parameters read from the checkpoint", "305 trainable parameters" in pane() and "9 → 16 → 8 → 1" in pane())
        page.screenshot(path=str(out / f"jury_{tag}_explorer.png"))
        px = page.evaluate("""() => { const c = document.querySelector('canvas.nnv-canvas'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4 * 97) if (Math.abs(d[i] - 250) + Math.abs(d[i+1] - 249) + Math.abs(d[i+2] - 245) > 30) n++; return n; }""")
        ck(f"{tag}: canvas actually drew the network", px > 200, px)
        page.locator("canvas.nnv-canvas").scroll_into_view_if_needed(); nap(.3); cb = page.locator("canvas.nnv-canvas").bounding_box(); cx, cy = cb["x"] + cb["width"] / 2, cb["y"] + 40
        s0 = dict(vz())
        page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx + 120, cy + 40, steps=8); page.mouse.up(); nap(.3)
        s1 = vz(); ck(f"{tag}: real drag rotates the network", abs(s1["yaw"] - s0["yaw"]) > 0.5 and abs(s1["pitch"] - s0["pitch"]) > 0.15, [s0["yaw"], s1["yaw"]])
        page.mouse.move(cx, cy); page.mouse.wheel(0, -400); nap(.3); s2 = vz(); ck(f"{tag}: wheel zooms", s2["zoom"] > s1["zoom"] * 1.2, [s1["zoom"], s2["zoom"]])
        page.keyboard.down("Shift"); page.mouse.move(cx, cy); page.mouse.down(); page.mouse.move(cx + 60, cy + 30, steps=5); page.mouse.up(); page.keyboard.up("Shift"); nap(.3)
        s3 = vz(); ck(f"{tag}: Shift-drag pans without rotating", s3["panX"] - s2["panX"] > 40 and abs(s3["yaw"] - s2["yaw"]) < 1e-6)
        click(page.get_by_role("button", name="Reset view")); nap(.3)

        def node_xy(k, i):
            q = page.evaluate("([k,i]) => window.PMIPredict.viz().projected().find(n => n.k === k && n.i === i)", [k, i]); cbb = page.locator("canvas.nnv-canvas").bounding_box(); return cbb["x"] + q["sx"], cbb["y"] + q["sy"]
        page.locator("canvas.nnv-canvas").scroll_into_view_if_needed(); nap(.2); x, y = node_xy(1, 5); page.mouse.move(x, y); page.mouse.down(); page.mouse.up(); nap(.3)
        sel = vz()["sel"]; t = pane(); tl = t.lower()
        ck(f"{tag}: clicking a neuron selects it; bias, pre-/post-activation and incoming weights shown", sel and sel["type"] == "node" and (sel["k"], sel["i"]) == (1, 5) and all(x in tl for x in ("bias", "pre-activation", "post-activation", "source activation", "contribution")), sel)
        pre5 = A["trace"]["layers"][0]["pre"][5]
        ck(f"{tag}: displayed pre-activation equals the backend trace", f"{abs(pre5):.5f}" in t, pre5)
        edges = page.evaluate("() => window.PMIPredict.viz().edgeScreen()"); nodes = page.evaluate("() => window.PMIPredict.viz().projected()")
        best = max((e for e in edges if e["k"] == 1), key=lambda e: min(np.hypot((e["ax"] + e["bx"]) / 2 - n["sx"], (e["ay"] + e["by"]) / 2 - n["sy"]) for n in nodes))
        page.locator("canvas.nnv-canvas").scroll_into_view_if_needed(); nap(.2); cb = page.locator("canvas.nnv-canvas").bounding_box(); page.mouse.move(cb["x"] + (best["ax"] + best["bx"]) / 2, cb["y"] + (best["ay"] + best["by"]) / 2); page.mouse.down(); page.mouse.up(); nap(.3)
        sel = vz()["sel"]; ck(f"{tag}: clicking a connection selects it; trained weight and contribution shown", sel and sel["type"] == "edge" and "trained weight" in pane().lower() and "contribution (weight × source)" in pane().lower(), sel)
        W1 = NET["layers"][sel["k"]]["weights"][sel["j"]][sel["i"]] if sel and sel["type"] == "edge" else None
        ck(f"{tag}: displayed connection weight equals the checkpoint weight", W1 is not None and f"{abs(W1):.5f}" in pane())
        click(page.get_by_role("button", name="Play forward pass")); nap(.4); first = vz()["step"]; page.wait_for_function("() => window.PMIPredict.viz().state.step === 3", timeout=8000)
        ck(f"{tag}: replay starts at the inputs and advances layer by layer", first <= 1 and vz()["step"] == 3, first)
        click(page.get_by_role("button", name="Step")); click(page.get_by_role("button", name="Step")); nap(.2); ck(f"{tag}: Step moves through the layers", vz()["step"] in (1, 2), vz()["step"])
        ck(f"{tag}: original/revised activation comparison available", "compare original and revised activations" in pane().lower() and page.locator("#cn-pane .nnv-cmp tr").count() >= 10)
        page.locator("#cn-pane .nnv-cmp select").select_option("2"); nap(.2); ck(f"{tag}: comparison covers the selected layer (8 neurons)", page.locator("#cn-pane .nnv-cmp tr").count() == 9)
        click(page.locator('#cn-pane input[name="nnv-side"]').nth(1)); nap(.3); ck(f"{tag}: selecting the revised inference rebinds the trace", vz()["side"] == "revised" and C["request_id"] in pane())
        cam = vz(); click(page.locator('#cn-tabs button[data-pane="inspect"]')); nap(1)
        ck(f"{tag}: leaving Predict disposes the network component", stats()["active"] == 0 and page.locator("canvas.nnv-canvas").count() == 0, stats())
        click(page.locator("#cn-predict-tab")); nap(1.2)
        ck(f"{tag}: returning keeps results, explorer open and camera", "Forward pass executed" in pane() and page.locator("canvas.nnv-canvas").count() == 1 and abs(vz()["yaw"] - cam["yaw"]) < 1e-9 and vz()["side"] == "revised", stats())
        with page.expect_download() as dl:
            click(page.get_by_role("button", name="Export experiment (JSON)"))
        rec = json.loads(Path(dl.value.path()).read_text("utf-8"))
        ck(f"{tag}: JSON experiment record complete", rec["scenario"]["id"] == "combined" and set(rec["sides"]) == {"Original", "Revised"} and rec["difference"] and rec["sides"]["Revised"]["model_weights_sha256"] == C["model"]["weights_sha256"] and rec["sides"]["Original"]["request_id"] == A["request_id"] and "RESEARCH ONLY" in rec["qualification"] and rec["sides"]["Revised"]["inputs"]["TowerFlr"] == 14)
        with page.expect_download() as dl2:
            click(page.get_by_role("button", name="Export experiment (CSV)"))
        csv = Path(dl2.value.path()).read_text("utf-8"); ck(f"{tag}: CSV experiment record", "request_id" in csv and "model_weights_sha256" in csv and "difference_absolute" in csv)
        inp = page.locator("#cn-pane .pi table input").nth(3); click(inp); page.keyboard.press("Control+A"); page.keyboard.type("19000"); nap(.4)
        ck(f"{tag}: editing a descriptor invalidates that side's result and trace", page.locator('#cn-pane input[name="nnv-side"]').nth(1).is_disabled() and "Absolute difference" not in pane())
        scn().select_option("control"); click(page.get_by_role("button", name="Populate editable inputs")); n0 = len(R["http"])
        click(page.locator("#cn-pane").get_by_role("button", name="Run prediction")); page.get_by_text("Forward pass executed").first.wait_for(); nap(1.2)
        c = R["http"][n0:]
        ck(f"{tag}: identical-descriptor control -> same prediction and input fingerprint, different requests", len(c) == 2 and c[0]["response"]["prediction"] == c[1]["response"]["prediction"] and c[0]["response"]["input_sha256"] == c[1]["response"]["input_sha256"] and c[0]["response"]["request_id"] != c[1]["response"]["request_id"] and "Absolute difference" in pane() and "identical" in pane().lower())
        scn().select_option("negative"); click(page.get_by_role("button", name="Populate editable inputs")); n0 = len(R["http"])
        click(page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(2.5); c = R["http"][n0:]
        ck(f"{tag}: negative control -> revised HTTP 422, no number, no trace; original still accepted", sorted(x["status"] for x in c) == [200, 422] and all("trace" not in x["response"] for x in c if x["status"] == 422) and all(x["response"].get("prediction") is None for x in c if x["status"] == 422))
        ck(f"{tag}: explorer refuses the withheld side and offers the accepted one", page.locator('#cn-pane input[name="nnv-side"]').nth(1).is_disabled() and not page.locator('#cn-pane input[name="nnv-side"]').nth(0).is_disabled() and "Absolute difference" not in pane())
        page.screenshot(path=str(out / f"jury_{tag}_negative_control.png"))
        page.locator('#cn-pane select[aria-label="Historical held-out example"]').select_option(index=2); click(page.get_by_role("button", name="Load historical example")); n0 = len(R["http"])
        click(page.locator("#cn-pane").get_by_role("button", name="Run prediction")); nap(2); c = R["http"][n0:]
        ck(f"{tag}: Sl.no 12 correction preserved (422, no number, no trace)", len(c) == 2 and all(x["status"] == 422 and x["response"]["code"] == "out_of_domain" and "trace" not in x["response"] for x in c))
        click(page.locator('#cn-tabs button[data-pane="inspect"]')); nap(1); click(page.locator("#cn-next")); nap(.5)
        ck(f"{tag}: IFC workflow intact after Predict (viewer back, sequence advances)", page.locator("#cn-viewer").is_visible() and "Stage" in page.locator("#cn-stage-label").inner_text())
        ck(f"{tag}: no leaked network components at the end", stats()["active"] == 0, stats())
        page.context.close()
    b.close()
R["checks"]["no page or console errors"] = not R["errors"]
R["checks"]["same-origin only"] = not R["external"]
R["checks"]["every prediction POST answered 200 or 422"] = bool(R["http"]) and all(x["status"] in (200, 422) for x in R["http"])
(out / "jury_plus_browser_suite.json").write_text(json.dumps(R, indent=1, default=str), "utf-8")
bad = [k for k, v in R["checks"].items() if not v]
print(len(R["checks"]) - len(bad), "/", len(R["checks"]), "failed:", bad, R["errors"][:4], R["external"][:2])
