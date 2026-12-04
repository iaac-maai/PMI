"""Developer browser suite for the three-role change workflow (real Edge, real clicks, disposable storage, own port).

    python -B dev_controls/c02/browser_suite.py [port]

Writes screenshots and results.json beside this file. Developer evidence only: not an independent verification."""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SHOTS = HERE / "screenshots"; SHOTS.mkdir(exist_ok=True)
M = Path("C:/Users/Chloe/Desktop/PMI_Multistorey_Deliverables")
V = {i: str(M / f"PMI_Multistorey_V{i}.ifc") for i in (1, 2, 3)}
EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8864
BASE = f"http://127.0.0.1:{PORT}/"
API = BASE + "api/v1/memory"
STORE = tempfile.mkdtemp(prefix="pmi-di-regression-")
RESULTS, CONSOLE = [], []
SERVER = None
TARGETS = [("2027-01-04", "2027-01-29", "fixed"), ("2027-02-01", "2027-02-26", "flexible"), ("2027-03-01", "2027-04-30", "fixed"), ("2027-05-03", "2027-06-25", "flexible"),
           ("2027-06-28", "2027-08-27", "fixed"), ("2027-08-30", "2027-12-17", "flexible"), ("2027-12-20", "2028-01-14", "fixed"), ("2028-01-17", "2028-03-31", "flexible")]


def check(name, ok, detail=""):
    RESULTS.append({"check": name, "result": "PASS" if ok else "FAIL", "detail": str(detail)[:400]})
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  :: {str(detail)[:300]}"), flush=True)


def start():
    global SERVER
    SERVER = subprocess.Popen([sys.executable, "-B", "impact_server.py", "--port", str(PORT)], cwd=ROOT, env={**os.environ, "PMI_DI2_MEMORY_DIR": STORE, "PMI_DI2_STATE_DIR": os.path.join(STORE, "state")}, stdout=subprocess.DEVNULL, stderr=open(HERE / "server.log", "a"))
    for _ in range(120):
        try:
            urllib.request.urlopen(API + "/roles", timeout=2); return
        except Exception:  # noqa: BLE001 - waiting for the listener
            time.sleep(0.5)
    raise RuntimeError("server did not start")


def stop():
    if SERVER:
        SERVER.terminate(); SERVER.wait(20)


def get(path):
    with urllib.request.urlopen(urllib.request.Request(API + path, headers={"X-PMI-Demo-Role": "project_manager"}), timeout=60) as r:
        return json.loads(r.read())


def post(path, body, role="project_manager", headers=None):
    data = body if isinstance(body, bytes) else json.dumps(body).encode()
    h = {"X-PMI-Demo-Role": role, "Content-Type": "application/octet-stream" if isinstance(body, bytes) else "application/json", **(headers or {})}
    with urllib.request.urlopen(urllib.request.Request(API + path, data=data, headers=h, method="POST"), timeout=300) as r:
        return json.loads(r.read())


class Role:
    """One clean browser context per role, entering where an operator would."""

    def __init__(self, browser, name, hash_, size=(1600, 900)):
        self.ctx = browser.new_context(viewport={"width": size[0], "height": size[1]})
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(90000)
        self.page.on("pageerror", lambda e, n=name: CONSOLE.append(f"{n}: pageerror {e}"))
        self.page.on("console", lambda m, n=name: CONSOLE.append(f"{n}: {m.type} {m.text}") if m.type == "error" else None)
        self.page.goto(BASE + hash_); self.page.wait_for_load_state("load")

    def shot(self, name):
        self.page.screenshot(path=str(SHOTS / f"{name}.png"))

    def tab(self, view):
        self.page.click(f"#tab-{view}")

    def project(self, pid):
        self.page.wait_for_selector("select.wf-project:visible")
        sel = self.page.locator("select.wf-project:visible").first
        if sel.input_value() != pid:
            sel.select_option(pid); time.sleep(1.5)

    def close(self):
        self.ctx.close()


def wait_status(pid, rid, status, seconds=240):
    for _ in range(seconds * 2):
        r = get(f"/projects/{pid}/change-requests/{rid}")
        if r["status"] == status:
            return r
        time.sleep(0.5)
    return get(f"/projects/{pid}/change-requests/{rid}")


def card_action(page, rid, action, why="", **extra):
    card = page.locator(f".wf-card[data-request='{rid}']:visible").first
    card.locator("select.wf-action").select_option(action)
    if why:
        card.locator("textarea.wf-why").fill(why)
    if "assignee" in extra:
        card.locator("input.wf-assignee").fill(extra["assignee"])
    if "assignee_role" in extra:
        card.locator("select.wf-assignee-role").select_option(extra["assignee_role"])
    if "priority" in extra:
        card.locator("select.wf-priority").select_option(extra["priority"])
    if "target" in extra:
        card.locator("input.wf-target").fill(extra["target"])
    if "decision" in extra:
        card.locator("select.wf-decision").select_option(extra["decision"])
    card.locator("button.wf-record").click()
    time.sleep(1.2)


def save_stage(page, i, fields=(), status="", rationale=""):
    page.click(f"#pm-stage-table button.wf-edit-stage[data-stage='{i}']")
    page.wait_for_selector(f"#pm-stage-form h3:has-text('Stage {i} ·')")
    for key, value in fields:
        if key in ("ps-deadline", "ps-responsible", "ps-accountable"):
            page.select_option(f"#{key}", value)
        else:
            page.fill(f"#{key}", value)
    if rationale:
        page.fill("#ps-rationale", rationale)
    if status:
        page.select_option("#ps-status", status)
    page.click("#ps-save")
    page.wait_for_selector(f"#pm-status:has-text('Stage {i} record saved')")


def main():
    start()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=EDGE, headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        try:
            workflow(browser)
        except Exception as e:  # noqa: BLE001 - record where the run stopped
            check("suite completed without a harness error", False, f"{type(e).__name__}: {e}")
            for c in browser.contexts:
                for p in c.pages:
                    p.screenshot(path=str(SHOTS / "zz_failure.png"))
        finally:
            browser.close()
            stop()
    unexpected = [c for c in CONSOLE if not any(s in c for s in ("status of 409", "status of 422", "status of 403", "8765", "planning", "status of 503", "status of 404"))]
    check("no unexpected browser console errors", not unexpected, unexpected[:8])
    summary = {"passed": sum(r["result"] == "PASS" for r in RESULTS), "failed": sum(r["result"] == "FAIL" for r in RESULTS), "results": RESULTS, "console": CONSOLE[:60]}
    (HERE / "results.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(f"\n{summary['passed']} passed, {summary['failed']} failed")
    shutil.rmtree(STORE, ignore_errors=True)
    return 1 if summary["failed"] else 0


def workflow(browser):
    # 1-3  project, V1, stages, all through the project manager interface
    pm = Role(browser, "pm", "#pm"); p = pm.page
    p.wait_for_selector("#pm-new-name")
    p.fill("#pm-new-name", "Ahmed multistorey workflow"); p.click("#pm-root button:has-text('Create project')")
    p.wait_for_selector("#pm-stage-table")
    pid = get("/projects")["projects"][0]["project_id"]
    check("01 project created from the PM dashboard", True, pid)
    pm.tab("mem"); p.wait_for_selector("#mem-submit"); time.sleep(2.5)
    p.set_input_files("#mem-file", V[1]); p.select_option("#mem-stage", "0"); p.fill("#mem-rationale", "Original design"); p.click("#mem-submit")
    p.wait_for_selector("#mem-cards-panel article[data-rev='REV-0001']", timeout=180000)
    check("01 V1 registered with a revision record", get(f"/projects/{pid}")["revisions"][0]["ifc_sha256"].startswith("279c0539"))
    pm.tab("pm"); p.wait_for_selector("#pm-stage-table")
    p.click("#ps-save") if False else None
    for i, (a, b, d) in enumerate(TARGETS):
        save_stage(p, i, [("ps-planned-start", a), ("ps-planned-finish", b), ("ps-deadline", d), ("ps-responsible", "Architect"), ("ps-accountable", "Project manager")])
    save_stage(p, 0, [("ps-actual-start", "2026-09-01"), ("ps-actual-finish", "2026-09-30")], "completed", "Strategic brief accepted at design meeting")
    save_stage(p, 1, [("ps-actual-start", "2026-10-01"), ("ps-actual-finish", "2026-11-13")], "completed", "Project brief issued")
    save_stage(p, 2, [("ps-actual-start", "2026-11-16")], "in_progress")
    p.select_option("#pm-focal", "2"); p.click("#pm-focal-set"); p.wait_for_selector("#pm-status:has-text('No stage status was changed')")
    lc = get(f"/projects/{pid}/lifecycle")
    check("02 stages 0 and 1 completed, 03 stage 2 in progress", [lc["statuses"][str(i)] for i in range(4)] == ["completed", "completed", "in_progress", "not_started"] and lc["focal_stage"] == 2, lc["statuses"])
    p.click("#pm-stage-table button.wf-edit-stage[data-stage='3']"); p.wait_for_selector("#pm-stage-form h3:has-text('Stage 3 ·')"); p.select_option("#ps-status", "completed"); p.click("#ps-save")
    p.wait_for_selector("#pm-status.error")
    check("completion without rationale is refused", get(f"/projects/{pid}/lifecycle")["statuses"]["3"] == "not_started", p.text_content("#pm-status"))
    pm.shot("01_pm_dashboard_stages")

    # 4-6  client: clean profile, direct entry, real geometry, request
    client = Role(browser, "client", "#client"); c = client.page
    c.wait_for_selector("#cr-submit", timeout=240000); client.project(pid); c.wait_for_selector("#cr-submit", timeout=240000)
    c.wait_for_selector(".cl-host canvas, .cl-host .js-plotly-plot", timeout=240000)
    check("04 client opens directly with the registered 3D model", c.locator("#role-switch").input_value() == "client" and c.locator(".cl-host .js-plotly-plot").count() >= 1)
    nav = c.eval_on_selector_all("#tabs button", "els => els.filter(e => !e.hidden).map(e => e.textContent)")
    check("client navigation shows only the client workspace", nav == ["Your project", "Decision Intelligence"], nav)
    c.select_option("#cr-kind", "storey")
    storeys = c.eval_on_selector_all("#cr-storey option", "els => els.map(e => e.value)")
    first_floor = "L01" if "L01" in storeys else storeys[1]
    c.select_option("#cr-storey", first_floor)
    client.shot("02_client_before_submit")
    c.click("#cr-submit"); c.wait_for_selector("#cr-status.error")
    check("empty request is refused with a message", not get(f"/projects/{pid}/change-requests")["requests"], c.text_content("#cr-status"))
    c.fill("#cr-description", "not happy with first floor"); c.fill("#cr-rationale", "The first floor layout does not meet the brief")
    c.dblclick("#cr-submit")
    c.wait_for_selector("#cr-confirm:has-text('was submitted and saved')", timeout=240000)
    reqs = get(f"/projects/{pid}/change-requests")["requests"]
    rid = reqs[0]["request_id"]
    check("05-06 request persisted once (double click)", len(reqs) == 1 and reqs[0]["status"] == "awaiting_pm_review" and reqs[0]["revision_id"] == "REV-0001" and reqs[0]["storey_name"] == first_floor and reqs[0]["riba_stage"] == "2" and reqs[0]["actor"], reqs)
    client.shot("03_client_confirmation")
    c.wait_for_selector("#cr-description", timeout=240000)
    c.select_option("#cr-kind", "storey"); c.select_option("#cr-storey", first_floor)
    c.fill("#cr-description", "not happy with first floor"); c.fill("#cr-rationale", "again"); c.click("#cr-submit")
    c.wait_for_selector("#cr-status.error")
    check("duplicate open request is refused and names the original", len(get(f"/projects/{pid}/change-requests")["requests"]) == 1 and rid in c.text_content("#cr-status"), c.text_content("#cr-status"))
    options = c.eval_on_selector_all("#client-decision option", "els => els.map(e => e.value)")
    check("client decision options match the backend vocabulary", options == ["approve_scope_change", "decline_scope_change", "defer_scope_change"], options)

    # 7-9  project manager inbox, authorize, assign
    pm.tab("mem"); pm.tab("pm"); p.wait_for_selector(f"#pm-inbox .wf-card[data-request='{rid}']")
    check("07-08 request appears in the PM inbox", True)
    card_action(p, rid, "authorize", "Worth a professional look", priority="high", target="2026-12-18")
    p.wait_for_selector(f"#pm-inbox .wf-card[data-request='{rid}'][data-status='authorized_for_review']")
    card_action(p, rid, "assign", assignee="A. Engineer", assignee_role="Architect")
    r = wait_status(pid, rid, "assigned", 20)
    check("09 authorized and assigned with priority and target", (r["status"], r["assignee"], r["priority"], r["target_date"]) == ("assigned", "A. Engineer", "high", "2026-12-18"), r["status"])
    p.select_option("#pm-raci-level", "change_request"); p.wait_for_selector(f"#pm-raci-table button[data-item='{rid}'][data-role='Architect']")
    p.click(f"#pm-raci-table button[data-item='{rid}'][data-role='Architect']"); p.wait_for_selector("#pm-status:has-text('RACI assignment recorded')")
    check("RACI recorded against the change request", any(x["item_key"] == rid for x in get(f"/projects/{pid}/raci")["matrix"]))
    p.locator("#pm-inbox").scroll_into_view_if_needed(); pm.shot("04_pm_inbox_assigned")

    # second and third requests for the rejection and clarification branches (client interface)
    for text in ("Please paint the facade blue", "Move the stair"):
        c.reload(); c.wait_for_selector("#cr-description", timeout=240000)
        c.fill("#cr-description", text); c.fill("#cr-rationale", "client preference"); c.click("#cr-submit"); c.wait_for_selector("#cr-confirm", timeout=240000)
    other = [x["request_id"] for x in get(f"/projects/{pid}/change-requests")["requests"]][1:]
    pm.tab("mem"); pm.tab("pm"); p.wait_for_selector(f"#pm-inbox .wf-card[data-request='{other[1]}']")
    card_action(p, other[0], "reject", "Outside the current brief")
    card_action(p, other[1], "request_clarification", "Which stair do you mean?")
    check("rejection and clarification are separate persisted branches", [wait_status(pid, other[0], "rejected", 20)["status"], wait_status(pid, other[1], "clarification_requested", 20)["status"]] == ["rejected", "clarification_requested"])
    c.reload(); c.wait_for_selector(f".wf-card[data-request='{other[1]}']", timeout=240000)
    card_action(c, other[1], "provide_clarification", "The east stair")
    check("client clarification returns the request to the PM", wait_status(pid, other[1], "awaiting_pm_review", 20)["status"] == "awaiting_pm_review")
    card_action(c, other[1], "withdraw", "No longer needed")
    check("client withdrawal", wait_status(pid, other[1], "withdrawn", 20)["status"] == "withdrawn")

    # 10-13  professional
    pro = Role(browser, "professional", ""); q = pro.page
    q.click("#skip") if q.locator("#skip").is_visible() else None
    q.wait_for_selector("#tab-inbox:visible"); pro.tab("inbox"); pro.project(pid)
    q.wait_for_selector(f".wf-item[data-request='{rid}']")
    visible = q.eval_on_selector_all(".wf-item", "els => els.map(e => e.dataset.request)")
    check("10-11 only the assigned request is in the professional inbox", visible == [rid], visible)
    q.wait_for_selector("#inbox-viewer .js-plotly-plot", timeout=240000)
    q.wait_for_selector("#inbox-root p:has-text('highlighted')", timeout=120000)
    check("professional can locate the storey in the associated revision", True)
    q.locator("#inbox-viewer").scroll_into_view_if_needed(); pro.shot("05_professional_geometry")
    card_action(q, rid, "acknowledge"); q.wait_for_selector(".wf-facts dd:has-text('acknowledged')", timeout=240000)
    card_action(q, rid, "start"); wait_status(pid, rid, "in_progress", 20)
    q.wait_for_selector(".wf-file", timeout=240000)
    card_action(q, rid, "respond", "Reviewing the L01 grid"); q.wait_for_selector(".wf-file", timeout=240000)
    q.set_input_files(".wf-file", V[2])
    q.fill(".wf-revision-why", "Demonstration revision: Ahmed V2 changes member geometry. It is not claimed to satisfy the first-floor request.")
    q.click(".wf-submit-revision")
    r = wait_status(pid, rid, "revised_model_submitted")
    check("12 revised IFC registered and linked to the request", r["revised_revision_id"] == "REV-0002", r)
    for _ in range(600):
        if get(f"/projects/{pid}")["comparisons"]:
            break
        time.sleep(0.5)
    card = get(f"/projects/{pid}")
    check("13 comparison computed by the normal pipeline", [(x["rev_a"], x["rev_b"]) for x in card["comparisons"]] == [("REV-0001", "REV-0002")], card["comparisons"])
    rv = card["revisions"][1]
    check("14 revision bound to Stage 2, request, rationale and parent", (rv["riba_stage"], rv["change_request_id"], rv["parent_revision_id"]) == ("2", rid, "REV-0001") and rv["rationale"], rv)
    lc = get(f"/projects/{pid}/lifecycle")
    check("15 completed stages keep their records after the revision", [lc["statuses"][str(i)] for i in range(4)] == ["completed", "completed", "in_progress", "not_started"])
    time.sleep(2); pro.tab("inbox"); time.sleep(10); q.wait_for_selector(".wf-compare", timeout=240000)
    card_action(q, rid, "request_review")
    check("revised model sent for review", wait_status(pid, rid, "awaiting_review", 30)["status"] == "awaiting_review")

    # 16  readable comparison
    time.sleep(10); q.wait_for_selector(".wf-compare", timeout=240000); q.click(".wf-compare")
    q.wait_for_selector("#cmp-lead", timeout=240000)
    text = q.text_content("#cmp-root")
    check("16 comparison is plain language, not raw records", "{\"" not in text and "Unique affected activities" in text and "Attribution records" in text and "Unresolved evidence" in text, text[:300])
    lead = q.inner_text("#cmp-lead")
    check("16 V1 to V2 lead states the computed result", "interface-only" in lead and "affected" in lead, lead)
    pro.shot("06_comparison_v1_v2")

    # PM review of the proposal, then the client decision
    pm.tab("mem"); pm.tab("pm"); p.wait_for_selector("#pm-impacts", timeout=120000)
    impacts = p.text_content("#pm-impacts")
    rows = p.eval_on_selector_all("#pm-impacts tbody tr", "els => els.map(e => [...e.children].map(td => td.textContent))")
    check("PM sees affected stages with completion kept separate", [x[1] for x in rows[:3]] == ["Completed", "Completed", "In progress"] and [x[2] for x in rows[:6]] == ["No identified impact within current coverage"] * 2 + ["Confirmed scope change", "Potential impact", "Potential impact", "Confirmed scope change"], [x[1:3] for x in rows])
    p.locator("#pm-review").scroll_into_view_if_needed(); pm.shot("07_pm_revision_review")
    p.select_option("#pm-decision", "request_changes"); p.fill("#pm-decision-why", "First floor is not addressed by this revision"); p.click("#pm-decision-record")
    p.wait_for_selector("#pm-status:has-text('Revision review decision recorded')")
    c.reload(); c.wait_for_selector(f".wf-card[data-request='{rid}'] button.wf-review", timeout=240000)
    check("17 client sees the revised proposal and status", "Awaiting review" in c.locator(f".wf-card[data-request='{rid}'] .wf-status").text_content())
    c.click(f".wf-card[data-request='{rid}'] button.wf-review")
    c.wait_for_selector("button[data-mode='changes'][aria-pressed='true']", timeout=240000)
    c.wait_for_selector(".cl-host .js-plotly-plot", timeout=240000); time.sleep(2); client.shot("08_client_revised_proposal")
    c.click("button[data-mode='both']"); c.wait_for_selector(".cl-views.two", timeout=240000); c.wait_for_selector("#cr-submit", timeout=240000)
    check("client compares original and revised side by side", c.locator(".cl-host").count() == 2)
    card_action(c, rid, "client_decision", "Defer until the first floor is addressed", decision="defer_scope_change")
    for _ in range(60):
        dec = get(f"/projects/{pid}/decisions")["decisions"]
        if any(d["scope"] == "client_scope" for d in dec):
            break
        time.sleep(0.5)
    check("client decision persisted and bound to request and revision", [(d["decision"], d["revision_id"], d["subject"]) for d in dec if d["scope"] == "client_scope"] == [("defer_scope_change", "REV-0002", rid)], dec)
    pm.tab("mem"); pm.tab("pm"); p.wait_for_selector(f"#pm-inbox .wf-card[data-request='{rid}']")
    card_action(p, rid, "close", "Reviewed with the client; first floor remains open as a new item")
    check("request closed by the PM", wait_status(pid, rid, "closed", 20)["status"] == "closed")

    # 18  restart
    before = (get(f"/projects/{pid}/change-requests"), get(f"/projects/{pid}/decisions"), get(f"/projects/{pid}/programme")["current_baseline"], get(f"/projects/{pid}")["revisions"])
    stop(); start()
    after = (get(f"/projects/{pid}/change-requests"), get(f"/projects/{pid}/decisions"), get(f"/projects/{pid}/programme")["current_baseline"], get(f"/projects/{pid}")["revisions"])
    keep = lambda t: json.dumps([[(r["request_id"], r["status"], r["history"]) for r in t[0]["requests"]], t[1]["decisions"], t[2], [(r["revision_id"], r["ifc_sha256"], r["riba_stage"]) for r in t[3]]], sort_keys=True)
    check("18 requests, decisions, programme and revisions identical after backend restart", keep(before) == keep(after) and after[1]["chain"]["valid"])
    pm.page.reload(); p.wait_for_load_state("load"); pm.tab("pm"); pm.tab("mem"); p.wait_for_selector("#mem-activity", timeout=120000)
    kinds = set(p.eval_on_selector_all("#mem-activity tr[data-kind]", "els => els.map(e => e.dataset.kind)"))
    check("Project Memory activity recovers every record kind", {"revision", "change_request", "lifecycle", "programme", "decision", "raci"} <= kinds, kinds)
    time.sleep(6); p.locator("#mem-activity-panel").scroll_into_view_if_needed(); pm.shot("09_memory_activity")

    lifecycle_views(browser, pid)
    navigation(browser, pid)
    stage5_scenario(browser)
    identical_control(browser)


def lifecycle_views(browser, pid):
    for w, h in ((1920, 1080), (1600, 900), (1366, 768)):
        r = Role(browser, f"life{w}", "#pm", (w, h)); p = r.page
        p.wait_for_selector("select.wf-project"); r.project(pid); r.tab("life")
        p.wait_for_selector("#lc-cal .cal-bar", timeout=240000); time.sleep(2)
        r.shot(f"10_programme_{w}x{h}")
        p.click("#lc-full"); time.sleep(1.5)
        for scale in ("fit", "month", "quarter", "year"):
            p.select_option("#lc-scale", scale); time.sleep(0.6)
            overlaps = p.evaluate("""() => { const bad = sel => { const b = [...document.querySelectorAll(sel)].map(e => e.getBoundingClientRect()).filter(x => x.width).sort((a, z) => a.left - z.left); let n = 0;
                  for (let i = 0; i < b.length; i++) for (let j = i + 1; j < b.length; j++) if (b[j].left < b[i].right - 1 && b[j].top < b[i].bottom - 1 && b[j].bottom > b[i].top + 1) n++; return n; };
                  return { ticks: bad('#lc-cal .cal-tick'), revisions: bad('#lc-cal .cal-rev-label'), n: document.querySelectorAll('#lc-cal .cal-tick').length }; }""")
            check(f"date labels do not overlap ({w}x{h}, {scale})", overlaps["ticks"] == 0 and overlaps["revisions"] == 0 and overlaps["n"] >= 2, overlaps)
            if scale in ("fit", "quarter"):
                r.shot(f"11_fullscreen_{scale}_{w}x{h}")
        box = p.evaluate("() => { const v = document.getElementById('view-life').getBoundingClientRect(); const f = document.getElementById('lc-full').getBoundingClientRect(); return [v.width, v.height, f.right, f.bottom, innerWidth, innerHeight]; }")
        check(f"full-screen programme fills the viewport with reachable exit ({w}x{h})", box[0] >= box[4] - 2 and box[1] >= box[5] - 2 and box[2] <= box[4] and box[3] <= box[5], box)
        text = p.text_content("#lc-cal")
        check(f"programme shows completion, revision marker, stage and impact ({w}x{h})", "Completed: Stage 0, Stage 1" in text and "REV-0002 · Stage 2" in text and "design change introduced here" in text and "potential impact" in text and p.locator(".cal-rev-line.here").count() >= 1, text[:300])
        p.click("#lc-cal .cal-row[data-stage='2'] .tog"); p.wait_for_selector(".cal-detail[data-for='2']")
        detail = p.text_content(".cal-detail[data-for='2']")
        check(f"selected stage explains impact and revision ({w}x{h})", "REV-0002" in detail and "Impact" in detail, detail[:300])
        p.click("#lc-detail-toggle button[data-detail='ordinal']"); p.wait_for_selector("#lc-ordinal")
        check(f"ordinal construction detail is separate from the calendar ({w}x{h})", p.locator("#lc-cal").count() == 0 and "ordinal" in p.text_content("#lc-ordinal").lower())
        p.keyboard.press("Escape")
        p.click("#lc-modes button[data-mode='build']"); p.wait_for_selector("#lc-play:not([disabled])")
        p.click("#lc-play"); time.sleep(2.6); layer = p.inner_text("#lc-step-label"); p.click("#lc-play"); p.click("#lc-restart")
        check(f"3D construction progression still advances and resets ({w}x{h})", not layer.startswith("Layer 0") and p.inner_text("#lc-step-label").startswith("Layer 0"), layer)
        r.close()


def navigation(browser, pid):
    for w, h in ((1920, 1080), (1600, 900), (1366, 768)):
        r = Role(browser, f"nav{w}", "#model", (w, h)); p = r.page
        p.wait_for_selector("#tabs button:visible")
        nav = p.eval_on_selector_all("#tabs button", "els => els.filter(e => !e.hidden && e.id !== 'tab-inbox').map(e => e.textContent)")
        check(f"professional navigation is 01-07 ({w}x{h})", nav == ["01Model Intelligence", "02Engineering Intelligence", "03Construction Intelligence", "04Project Lifecycle", "05Project Memory", "06AI Research", "07Decision Intelligence"], nav)
        for role in ("professional", "project_manager", "client"):
            p.select_option("#role-switch", role); time.sleep(1.2)
            off = p.evaluate("() => [...document.querySelectorAll('#tabs button, #context select')].filter(e => e.offsetParent).filter(e => { const r = e.getBoundingClientRect(); return r.right > innerWidth + 1 || r.left < -1 || r.width < 5; }).map(e => e.id)")
            check(f"no navigation control is off screen ({role}, {w}x{h})", not off, off)
        p.select_option("#role-switch", "project_manager"); time.sleep(1)
        check(f"PM navigation is role specific ({w}x{h})", p.eval_on_selector_all("#tabs button", "els => els.filter(e => !e.hidden).map(e => e.dataset.view)") == ["pm", "model", "construct", "life", "mem", "decide"])
        r.project(pid); p.wait_for_selector("#pm-stage-table", timeout=60000); r.shot(f"12_pm_{w}x{h}")
        p.select_option("#role-switch", "professional"); r.tab("ai"); p.wait_for_selector("#ai-open-r0", timeout=60000)
        p.click("#ai-open-r0"); p.wait_for_selector("#view-plan:not([hidden])")
        check(f"R0 is under AI Research, Validation Evidence ({w}x{h})", p.get_attribute("#tab-ai", "aria-selected") == "true" and p.locator("#tab-plan").count() == 0 and "Validation Evidence" in p.text_content("#view-plan .crumb"))
        time.sleep(2); r.shot(f"13_r0_route_{w}x{h}")
        p.click("#cp-back"); p.wait_for_selector("#view-ai:not([hidden])")
        r.close()


def stage5_scenario(browser):
    """Stage 5 introduction of V3 over V1; completed design stages stay completed. Setup through the API, checks in the UI."""
    pid = post("/projects", {"name": "Stage 5 change", "actor": "PM"})["project_id"]
    up = lambda i, stage: post(f"/projects/{pid}/revisions", Path(V[i]).read_bytes(), "professional", {"X-File-Name": f"PMI_Multistorey_V{i}.ifc", "X-Riba-Stage": stage})
    up(1, "0")
    for i, (a, b, d) in enumerate(TARGETS):
        post(f"/projects/{pid}/stages/{i}", {"fields": {"planned_start": a, "planned_finish": b, "deadline_type": d, **({"completion_rationale": "declared for the scenario"} if i < 5 else {})},
                                             "status": "completed" if i < 5 else "in_progress" if i == 5 else "not_started"})
    post(f"/projects/{pid}/lifecycle", {"focal_stage": 5})
    up(3, "5")
    post(f"/projects/{pid}/comparisons", {"a": "REV-0001", "b": "REV-0002"}, "professional")
    r = Role(browser, "stage5", "#pm"); p = r.page
    p.wait_for_selector("select.wf-project"); r.project(pid); p.wait_for_selector("#pm-impacts", timeout=120000)
    rows = p.eval_on_selector_all("#pm-impacts tbody tr", "els => els.map(e => [...e.children].map(td => td.textContent))")
    check("Stage 5 change: stages 0-4 stay Completed", [x[1] for x in rows[:5]] == ["Completed"] * 5, [x[1] for x in rows])
    check("Stage 5 change: reassessment (1-4), confirmed (5), potential (6-7)", [x[2] for x in rows[1:8]] == ["Reassessment recommended"] * 4 + ["Confirmed scope change"] + ["Potential impact"] * 2, [x[2] for x in rows])
    p.locator("#pm-review").scroll_into_view_if_needed(); r.shot("14_stage5_v3_review")
    p.click("#pm-open-comparison"); p.wait_for_selector("#cmp-lead", timeout=240000)
    text = p.text_content("#cmp-root")
    check("V1 to V3 comparison names the new storey and new phases", "L04" in text and "Roof" in text and "not present" in text, text[:400])
    r.shot("15_comparison_v1_v3")
    r.tab("life"); p.wait_for_selector("#lc-cal .cal-rev-line.here", timeout=240000)
    check("Stage 5 revision marker is on the Gantt", "REV-0002 · Stage 5" in p.text_content("#lc-cal"))
    r.shot("16_stage5_programme")
    r.close()


def identical_control(browser):
    r = Role(browser, "identical", "#model"); p = r.page
    p.wait_for_selector("#original", state="attached")
    p.set_input_files("#original", V[1])
    copy = Path(STORE) / "same_bytes_other_name.ifc"; copy.write_bytes(Path(V[1]).read_bytes())
    p.set_input_files("#revised", str(copy))
    r.tab("construct"); p.set_input_files("#cn-original", V[1]); p.set_input_files("#cn-revised", str(copy)); p.click("#cn-generate")
    p.wait_for_selector("#cn-slider:not([disabled])", timeout=240000)
    p.click("#cn-tabs button[data-pane='cmp']")
    p.wait_for_selector("#cmp-run, #cmp-lead", timeout=120000)
    if p.locator("#cmp-run").count():
        p.click("#cmp-run")
    p.wait_for_selector("#cmp-lead", timeout=240000)
    lead = p.text_content("#cmp-lead")
    check("identical files: no invented change", "identical" in lead.lower(), lead)
    r.shot("17_identical")
    r.close()


if __name__ == "__main__":
    sys.exit(main())
