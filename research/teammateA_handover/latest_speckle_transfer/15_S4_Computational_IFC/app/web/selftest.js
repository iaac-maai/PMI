// In-page self-test of the PMI renderer and schedule UI. Loaded ONLY with ?selftest=1 (automated tests).
// Writes a JSON report into <pre id="selftest-result" data-done="1">, read by tests/test_s4_app.py via headless Edge --dump-dom.
const P = window.PMI;
const R = [];
const $ = (s) => document.querySelector(s);
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const check = (name, ok, detail) => R.push({ name, ok: !!ok, detail: ok ? undefined : detail });
const events = [];
P.on((d) => events.push(d));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

try {
  const ident = await (await fetch("/api/identity")).json();
  for (const v of ["V1", "V2"]) {
    P.setVersion(v);
    const st = P.state();
    const expected = Object.fromEntries(ident.filter((r) => r.version_label === v).map((r) => [r.pmi_element_id, r.speckle_application_id]));
    check(`${v}: nine meshes keyed by application_id == S4 crosswalk`, eq(st.meshKeys, expected) && Object.keys(expected).length === 9, { got: st.meshKeys, expected });
  }
  P.setVersion("V2");
  const badges = Object.fromEntries([...document.querySelectorAll("#tbl tbody tr")].map((tr) => [tr.dataset.id, tr.querySelector(".badge").textContent]));
  check("V2 revision classes: C DIRECT, B INDIRECT, S01 UNCHANGED", ["C01", "C02", "C03", "C04"].every((k) => badges[k] === "DIRECT") &&
    ["B01", "B02", "B03", "B04"].every((k) => badges[k] === "INDIRECT") && badges.S01 === "UNCHANGED", badges);

  events.length = 0;
  P.select(["C01"]);
  check("API select C01", eq(P.state().selected, ["C01"]) && $('#tbl tr[data-id="C01"]').classList.contains("sel"), P.state().selected);
  check("selection event emitted (source api)", events.at(-1)?.source === "api" && eq(events.at(-1).selected, ["C01"]), events.at(-1));
  P.select("B01", { add: true });
  check("multi-select add B01", eq(P.state().selected, ["B01", "C01"]), P.state().selected);
  P.isolate();
  check("isolate selection", eq(P.state().visible, ["B01", "C01"]), P.state().visible);
  P.reset();
  check("reset clears selection and isolation", eq(P.state().selected, []) && P.state().visible.length === 9 && P.state().isolated === null, P.state());
  $('#tbl tr[data-id="S01"]').click();
  check("table click selects S01 (source table)", eq(P.state().selected, ["S01"]) && events.at(-1)?.source === "table", P.state().selected);
  P.reset();

  const sched = P.state().schedule;
  if (sched.status !== "AVAILABLE") {
    check("empty-state text in Gantt", $("#gantt").textContent.includes(P.NO_SCHEDULE), $("#gantt").textContent);
    check("playback disabled", $("#play").disabled && $("#slider").disabled && $("#reset-play").disabled && $("#speed").disabled, null);
    check("resources panel empty-state", $("#resources-empty")?.textContent === P.NO_SCHEDULE, $("#resources").textContent);
    check("comparison shows not available", $("#compare-empty")?.textContent === P.NO_SCHEDULE, $("#compare").textContent);
    P.select(["C01"]);
    check("element panel: no invented activities", $("#links-empty")?.textContent === P.NO_SCHEDULE && !$("#links"), $("#props").textContent);
    check("playback colours inactive without schedule", Object.values(P.state().playStates).every((x) => x === null), P.state().playStates);
    P.reset();
  } else {
    check("fixture banner shown", $("#schedbanner").textContent.includes("SYNTHETIC TEST FIXTURE"), $("#schedbanner").textContent);
    $('#gantt .row[data-aid="SYNTHETIC-A1"]').click();
    check("Gantt click: package-linked activity selects C01-C04", eq(P.state().selected, ["C01", "C02", "C03", "C04"]), P.state().selected);
    P.selectActivities(["SYNTHETIC-A4"]);
    check("activity linked via viewer.json selects B02,B03", eq(P.state().selected, ["B02", "B03"]), P.state().selected);
    P.select(["C01"]);
    const rows = [...document.querySelectorAll("#gantt .row.sel")].map((r) => r.dataset.aid).sort();
    check("3D/table selection highlights its activities", eq(rows, [...sched.element_activities.C01].sort()) && rows.length === 3, rows);
    check("element panel lists engine activities", document.querySelectorAll("#links tbody tr[data-aid]").length === 3, $("#props").textContent);
    P.reset();
    // playback: expected states computed here independently from the activity dates
    const [t0, t1] = P.state().timeline;
    const expect = (t) => {
      const out = {};
      for (const k of Object.keys(P.state().meshKeys)) {
        const acts = sched.activities.filter((a) => a.element_ids.includes(k));
        if (!acts.length) { out[k] = "unlinked"; continue; }
        const s = Math.min(...acts.map((a) => Date.parse(a.start))), f = Math.max(...acts.map((a) => Date.parse(a.finish)));
        out[k] = t < s ? "not_started" : t >= f ? "completed" : "in_progress";
      }
      return out;
    };
    check("playback enabled", !$("#play").disabled && !$("#slider").disabled, null);
    for (const [label, t] of [["start", t0], ["mid", t0 + (t1 - t0) * 0.45], ["end", t1]]) {
      P.setTime(t);
      check(`playback states at ${label} match engine dates`, eq(P.state().playStates, expect(t)), { got: P.state().playStates, want: expect(t) });
    }
    P.setTime(Date.parse("2099-01-06T09:00+01:00") + (P.state().schedule.version === "V2" ? 864e5 : 0));
    const rr = [...($('#resources tr[data-rid="SYNTHETIC-CREW"]')?.querySelectorAll("td") ?? [])].map((td) => td.textContent.trim());
    check("resource usage: capacity and demand at time from engine ledger", rr[1] === "2" && rr[2] === "1" && rr[3] === "2", rr);
    check("S01 shown as no schedule link", P.state().playStates.S01 === "unlinked", P.state().playStates.S01);
    check("date display uses engine timezone label", $("#playdate").textContent.includes("Europe/Paris"), $("#playdate").textContent);
    $("#reset-play").click();
    check("reset playback to first activity start", P.state().playT === t0, P.state().playT);
    P.play(); await sleep(450);
    const moved = P.state().playT > t0 && P.state().playing;
    P.stop();
    check("play advances time; pause stops", moved && !P.state().playing, P.state());
    P.setVersion("V1");
    check("switch to V1 schedule", P.state().schedule.version === "V1" && P.state().timeline[0] < t0, P.state().timeline);
    const cells = (m) => [...($(`#compare tr[data-metric="${m}"]`)?.querySelectorAll("td") ?? [])].map((td) => td.textContent.trim());
    const cost = cells("cost_total_direct_reference");
    check("comparison: missing V2 cost stays 'not available' (not 0)", eq(cost, ["cost_total_direct_reference", "5", "not available", "not available"]), cost);
    const mk = cells("cp_sat_makespan_minutes");
    check("comparison: engine makespans and difference shown", eq(mk, ["cp_sat_makespan_minutes", "1,000", "1,100", "100"]), mk);
  }
} catch (e) {
  check("selftest crashed", false, String(e && e.stack || e));
}
const pre = document.createElement("pre");
pre.id = "selftest-result";
pre.textContent = JSON.stringify({ pass: R.every((r) => r.ok), count: R.length, results: R });
pre.dataset.done = "1";
document.body.appendChild(pre);
