/* 05 AI Research. Rebuilt 2026-12-02.
   Explains where machine learning sits relative to the live PMI pipeline, using only saved, source-cited evidence
   (window.PMI_RESEARCH_DATA, js/research_data.js). No model is run, trained or loaded; nothing here is a prediction
   about an uploaded building. Scope: hypothetical fixtures only. D13 active. 88 engineering approvals pending.
   The status panel (C02) still reads the versioned status service via window.PMI.get("/api/v1/research"). */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const NS = "http://www.w3.org/2000/svg";
  const COB = "#173CCB", VER = "#EF382D", PAP = "#FAF9F5", POW = "#C8D6FF", BLU = "#FFC6BF", INK = "#0E1A4D", INK2 = "#3A4784", INK3 = "#6B759F";
  const nf = (x, d = 3) => (x == null || Number.isNaN(x)) ? "unavailable" : Number(x).toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "\u2212");
  const src = p => `<span class="ai-src">Source: <span class="mono">${esc(p)}</span></span>`;

  /* ------------------------------------------------------------------ styles (scoped under #view-ai) */
  function injectStyle() {
    if (document.getElementById("ai-style")) return;
    const st = document.createElement("style"); st.id = "ai-style";
    st.textContent = `
#view-ai { font-size: var(--fs-2); }
#view-ai .ai-wrap { display: grid; gap: var(--s-6); max-width: 1760px; }
#view-ai .ai-banner { display: flex; flex-wrap: wrap; gap: 6px var(--s-4); border: var(--bw) solid var(--rule-strong); border-left: 6px solid var(--vermilion); background: var(--paper); padding: var(--s-2) var(--s-4); font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; font-weight: 700; color: var(--ink-2); }
#view-ai .ai-banner span::before { content: "\\25A0\\00A0"; color: var(--vermilion); }
#view-ai .ai-src { display: block; font-size: 11px; color: var(--ink-2); margin-top: 6px; overflow-wrap: anywhere; line-height: 1.35; }
#view-ai .ai-src .mono { font-size: 11px; }
#view-ai .ai-navrow { display: flex; flex-wrap: wrap; gap: var(--s-2); }
#view-ai .ai-sec { border-top: 4px solid var(--cobalt); padding-top: var(--s-4); display: grid; gap: var(--s-4); min-width: 0; }
#view-ai .ai-sec > h2 { font-size: var(--fs-4); letter-spacing: var(--track-tight); color: var(--cobalt); font-weight: 700; display: flex; gap: 12px; align-items: baseline; flex-wrap: wrap; }
#view-ai .ai-sec > h2 i { font-style: normal; color: var(--vermilion); font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; }
#view-ai .ai-triad { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); border-top: var(--bw) solid var(--rule-strong); border-left: var(--bw) solid var(--rule-strong); }
#view-ai .ai-triad > div { min-width: 0; overflow-wrap: anywhere; border-right: var(--bw) solid var(--rule-strong); border-bottom: var(--bw) solid var(--rule-strong); padding: var(--s-3); font-size: var(--fs-1); display: grid; gap: 4px; align-content: start; }
#view-ai .ai-triad b, #view-ai .ai-k { font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; font-weight: 700; color: var(--cobalt); }
#view-ai .ai-triad > div:nth-child(2) b { color: var(--vermilion); }
#view-ai h3 { font-size: var(--fs-3); color: var(--ink); letter-spacing: -.01em; font-weight: 700; }
#view-ai .ai-two { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--s-4); align-items: start; }
#view-ai .ai-cols { display: grid; grid-template-columns: minmax(0, 1fr) clamp(300px, 28vw, 400px); gap: var(--s-4); align-items: start; }
#view-ai .ai-box { border: var(--bw) solid var(--rule-strong); padding: var(--s-4); min-width: 0; background: var(--paper); display: grid; gap: var(--s-3); align-content: start; }
#view-ai .ai-box > h3 + .ai-k, #view-ai .ai-box .ai-k { margin: 0; }
#view-ai .ai-plot { width: 100%; min-height: 360px; }
#view-ai .ai-note { border-left: 4px solid var(--cobalt); background: #EEF2FF; padding: var(--s-3) var(--s-4); font-size: var(--fs-1); color: var(--ink); }
#view-ai .ai-note.warn { border-left-color: var(--st-pending); background: #FFF6DC; color: #5A3E00; }
#view-ai .ai-note.stop { border-left-color: var(--st-blocked); background: #FDEDEC; color: #6E1713; }
#view-ai .ai-statement { font-size: var(--fs-4); font-weight: 700; letter-spacing: var(--track-tight); color: var(--ink); border-left: 8px solid var(--vermilion); padding: var(--s-2) var(--s-4); line-height: 1.15; }
#view-ai .ai-clar { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--s-3); font-size: var(--fs-1); }
#view-ai .ai-clar > div { border-top: var(--bw) solid var(--rule-strong); padding-top: 6px; }

/* four-lane architecture */
#view-ai .ai-lanes { display: grid; gap: 0; border: var(--bw) solid var(--rule-strong); background: var(--paper); }
#view-ai .ai-lane { display: grid; grid-template-columns: 170px repeat(4, minmax(0, 1fr)); gap: 26px; padding: var(--s-3) var(--s-4); border-bottom: var(--bw) solid var(--rule-strong); align-items: stretch; }
#view-ai .ai-lane:last-child { border-bottom: 0; }
#view-ai .ai-lane.future { background: var(--paper); }
#view-ai .ai-lane > .lab { display: grid; align-content: start; gap: 4px; font-size: var(--fs-1); }
#view-ai .ai-lane > .lab b { font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; color: var(--vermilion); }
#view-ai .ai-lane > .lab span { color: var(--ink-2); font-size: 12px; }
#view-ai .ai-n { position: relative; border: 2px solid var(--cobalt); background: var(--paper); padding: 8px 10px; display: grid; gap: 5px; align-content: start; font-size: 12.5px; min-width: 0; }
#view-ai .ai-n b { font-size: 13px; line-height: 1.2; color: var(--ink); }
#view-ai .ai-n small { font-size: 11.5px; color: var(--ink-2); line-height: 1.3; }
#view-ai .ai-n.op { background: var(--powder); }
#view-ai .ai-n.ex { border-color: var(--vermilion); }
#view-ai .ai-n.ni { border: 2px dashed var(--ink-3); background: transparent; }
#view-ai .ai-n:not(.last)::after { content: "\\2192"; position: absolute; right: -22px; top: 50%; transform: translateY(-50%); font-size: 18px; color: var(--cobalt); font-weight: 700; }
#view-ai .ai-lane.future .ai-n:not(.last)::after { color: var(--ink-3); content: "\\21E2"; }
#view-ai .ai-n.nolink::after { display: none; }
#view-ai .ai-tag { justify-self: start; font-size: 10px; letter-spacing: .1em; text-transform: uppercase; font-weight: 700; padding: 2px 6px; line-height: 1.3; border: 1.5px solid currentColor; white-space: nowrap; }
#view-ai .ai-tag.op { background: var(--cobalt); color: var(--paper); border-color: var(--cobalt); }
#view-ai .ai-tag.ex { color: var(--vermilion); background: var(--paper); }
#view-ai .ai-tag.ni { color: var(--ink-3); border-style: dashed; background: var(--paper); }
#view-ai .ai-span { grid-column: span 2; border: 1px dashed var(--ink-3); padding: 8px 10px; font-size: 12px; color: var(--ink-2); display: grid; align-content: center; }
#view-ai .ai-bound { display: flex; align-items: center; gap: 12px; padding: 6px var(--s-4); border-bottom: var(--bw) solid var(--rule-strong); border-top: 3px dashed var(--vermilion); font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; font-weight: 700; color: var(--vermilion); background: #FFF3F1; }

/* tables */
#view-ai table.ai-t { border-collapse: collapse; width: 100%; font-size: var(--fs-1); }
#view-ai table.ai-t th, #view-ai table.ai-t td { text-align: left; padding: 6px 8px; border-bottom: var(--bw) solid var(--rule); vertical-align: top; font-variant-numeric: tabular-nums; }
#view-ai table.ai-t th { font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; color: var(--ink-2); border-bottom: var(--bw) solid var(--rule-strong); }
#view-ai table.ai-t td.num, #view-ai table.ai-t th.num { text-align: right; }
#view-ai table.ai-t tr.best td { background: var(--powder); }
#view-ai .ai-facts { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 0; font-size: var(--fs-1); border-top: var(--bw) solid var(--rule); }
#view-ai .ai-facts > div { padding: 7px 8px; border-bottom: var(--bw) solid var(--rule); min-width: 0; overflow-wrap: anywhere; }
#view-ai .ai-facts > div:nth-child(odd) { font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; font-weight: 700; color: var(--ink-2); }
#view-ai .ai-hb { display: grid; grid-template-columns: 150px minmax(0, 1fr) 70px; gap: 10px; align-items: center; font-size: var(--fs-1); padding: 3px 0; }
#view-ai .ai-hb i { display: block; height: 14px; background: var(--wash); border: var(--bw) solid var(--rule); position: relative; }
#view-ai .ai-hb i u { position: absolute; inset: 0 auto 0 0; background: var(--cobalt); }
#view-ai .ai-hb.plan i u { background: var(--ink-3); }
#view-ai .ai-hb.gnn i u { background: var(--vermilion); }
#view-ai .ai-hb span:last-child { text-align: right; font-variant-numeric: tabular-nums; font-weight: 700; }
#view-ai .ai-ctl { display: flex; flex-wrap: wrap; gap: var(--s-3) var(--s-4); align-items: end; font-size: var(--fs-1); }
#view-ai .ai-ctl .field { min-width: 0; }
#view-ai .ai-ctl label.cb { display: inline-flex; gap: 6px; align-items: center; cursor: pointer; font-size: var(--fs-1); }
#view-ai .ai-seg { display: inline-flex; flex-wrap: wrap; }
#view-ai .ai-seg .btn { margin-left: -1px; }
#view-ai .ai-seg .btn[aria-pressed="true"] { background: var(--cobalt); color: var(--paper); }
#view-ai .ai-seg .btn:disabled { opacity: .45; cursor: not-allowed; }
#view-ai .ai-ins { display: grid; gap: 6px; font-size: var(--fs-1); align-content: start; }
#view-ai .ai-ins h3 { overflow-wrap: anywhere; }
#view-ai .ai-ins .ai-facts { grid-template-columns: 110px minmax(0, 1fr); }
#view-ai .ai-contacts { max-height: 190px; overflow: auto; border: var(--bw) solid var(--rule); }
#view-ai .ai-sw { display: inline-block; width: 10px; height: 10px; margin-right: 5px; vertical-align: -1px; }
#view-ai .ai-stat { display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); border-top: var(--bw) solid var(--rule-strong); border-left: var(--bw) solid var(--rule-strong); }
#view-ai .ai-stat > div { border-right: var(--bw) solid var(--rule-strong); border-bottom: var(--bw) solid var(--rule-strong); padding: 6px 8px; font-size: 11.5px; color: var(--ink-2); }
#view-ai .ai-stat b { display: block; font-size: var(--fs-3); color: var(--cobalt); font-variant-numeric: tabular-nums; }
#view-ai .ai-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--s-3); }
#view-ai .ai-3 > div { border: var(--bw) solid var(--rule-strong); padding: var(--s-3); font-size: var(--fs-1); display: grid; gap: 4px; align-content: start; }
#view-ai .ai-3 > div.sel { background: var(--powder); }
#view-ai .ai-3 > div.no { border-style: dashed; }
#view-ai .ai-3 b { font-size: var(--fs-0); letter-spacing: var(--track-caps); text-transform: uppercase; color: var(--cobalt); }
@media (max-width: 1100px) {
  #view-ai .ai-lane { grid-template-columns: 1fr 1fr; gap: 24px; } #view-ai .ai-lane > .lab { grid-column: 1 / -1; }
  #view-ai .ai-cols, #view-ai .ai-two, #view-ai .ai-triad, #view-ai .ai-clar, #view-ai .ai-3 { grid-template-columns: 1fr; }
}`;
    document.head.appendChild(st);
  }

  /* ------------------------------------------------------------------ 0: architecture */
  const tag = k => ({ op: ["\u25CF OPERATIONAL", "op"], ex: ["\u25D0 EXPLORATORY", "ex"], ni: ["\u25CB NOT INTEGRATED", "ni"], r0: ["\u25CF OPERATIONAL \u00B7 R0 ONLY", "op"] }[k]);
  const node = (k, title, sub, last) => { const [t, c] = tag(k); return `<div class="ai-n ${c === "op" ? "op" : c}${last ? " last" : ""}"><b>${title}</b><small>${sub}</small><span class="ai-tag ${c}">${t}</span></div>`; };
  function architecture() {
    return `<section class="ai-sec" id="ai-arch" aria-label="Where is the neural network?">
      <h2>Where is the neural network? <i>Computational architecture</i></h2>
      <div class="ai-statement">The live construction engine does not call any neural network.</div>
      <div class="ai-lanes" role="group" aria-label="Four lanes: live pipeline, controlled scheduling, machine-learning research, future integration">
        <div class="ai-lane">
          <div class="lab"><b>A · Current live pipeline</b><span>Impact service and generation engine behind workspaces 01\u201303. Deterministic rules plus graph traversal. No learned inference.</span></div>
          ${node("op", "IFC processing", "Reads the uploaded IFC with ifcopenshell; geometry and identity checks")}
          ${node("op", "Knowledge-based construction generation", "Rule libraries and phase logic; not a trained model")}
          ${node("op", "Dependency graph", "Rule-derived candidates; graph logic, no weights")}
          ${node("op", "Revision impact assessment", "Breadth-first traversal of a rule-derived graph", true)}
        </div>
        <div class="ai-lane">
          <div class="lab"><b>B · Separate controlled scheduling</b><span>Validation Evidence › Controlled Reference. Registered R0 controlled fixture only; not applicable to arbitrary uploads.</span></div>
          ${node("r0", "Qualified inputs", "Hypothetical fixture inputs, registered digests")}
          ${node("r0", "CPM", "Critical-path method, deterministic")}
          ${node("r0", "CP-SAT", "Constraint solver (OR-Tools), exact optimum on the fixture")}
          ${node("r0", "Timed 4D reference", "R0 replay with recorded timestamps", true)}
        </div>
        <div class="ai-bound" role="separator"><span>No call path crosses this line</span><span style="font-weight:400;letter-spacing:.02em;text-transform:none;color:var(--ink-2)">Lanes C and D are research or future work, outside the running application.</span></div>
        <div class="ai-lane">
          <div class="lab"><b>C · Separate machine-learning research</b><span>Saved experiment artefacts under models/ and research/. Not called by the live app.</span></div>
          ${node("ex", "Historical MLP", "Total project duration of a whole project; 9\u219216\u21928\u21921; 50-record table; units unverified")}
          ${node("ex", "Experimental GNN / GraphSAGE", "Activity-duration ratio on DSLIB; negative result against the plan baseline")}
          ${node("ex", "C02 frozen candidate", "Synthetic GraphSAGE experiment; designed and frozen; untrained; no official result", true)}
          <div class="ai-span" style="grid-column: span 1">Kept separate: the historical MLP is not C02.</div>
        </div>
        <div class="ai-lane future">
          <div class="lab"><b>D · Future integration</b><span>Dashed: does not exist. Blocked because no IFC-linked actual durations exist (Stage 5.6 ML is NO-GO).</span></div>
          ${node("ni", "Validated learned predictions", "Would need independent validation first")}
          ${node("ni", "Engineering qualification", "Would need engineering approval; all 88 are pending")}
          ${node("ni", "Constrained scheduling", "Would feed the controlled scheduler under D13 rules", true)}
          <div class="ai-span" style="border-style:dashed">Not built. Not authorised.</div>
        </div>
      </div>
      <div class="ai-clar">
        <div><b>The BIM contact graph is not a neural network.</b> It is a data structure built from IFC geometry and face contacts. It is what a GNN <i>could</i> take as input.</div>
        <div><b>Graph traversal is not learned inference.</b> Revision impact is a breadth-first search with fixed rules: no weights, no training, same input gives the same result.</div>
        <div><b>The generation engine is not a trained GNN.</b> Its dependencies are rule-derived candidates unless an engineer confirms them.</div>
      </div>
      ${src("NEURAL_NETWORK_IMPLEMENTATION_AND_STATUS.md, sections 4 and 6 (static source trace and text search over the live call path on 2026-12-02; servers were not profiled at runtime). Paths in this page are relative to the repository root.")}
    </section>`;
  }


  /* ------------------------------------------------------------------ Observatory V2 (Ahmed, 2026-12-02) mounted via its own API
     Modules gnn, training, regression, dataset, schedule are mounted into host-owned containers with the app's single Plotly
     instance (window.Plotly, served locally at /plotly.js) and disposed whenever this view is left. predictions-3d is optional
     (button). Pareto stays in the standalone research dashboard. Everything shown is an archived visualization of saved evidence. */
  const OBS = "/pmi-observatory/observatory.mjs";
  const STANDALONE = "/pmi-observatory/standalone.html";
  const handles = [];
  let token = 0, mod = null;

  function groups() {
    return `
    <section class="ai-sec" id="ai-graph">
      <h2>1 · Graph Intelligence <i>Physical contact graph</i></h2>
      <div class="ai-triad">
        <div><b>What it is</b>The IFC fixture as a graph: nodes are element bounding-box centres, edges are positive-area face contacts, for V1, V2 and V3 (102/225, 102/225 and 132/300 nodes/edges).</div>
        <div><b>What it is not</b>It is a physical contact representation, not a trained GNN. There are no embeddings, learned weights or message passing here, and edges say nothing about work sequence.</div>
        <div><b>Evidence</b>The audit did not locate trained GNN or separate cost-regression checkpoints in the audited copies. That finding is not extended to repositories nobody has seen.</div>
      </div>
      <div id="ai-host-gnn" class="ai-host" aria-live="polite"></div>
    </section>
    <section class="ai-sec" id="ai-pred">
      <h2>2 · Predictive Intelligence <i>Archived evidence, not live inference</i></h2>
      <div class="ai-note warn"><b>Archived research visualization.</b> The dashboard does not load or execute the trained Python model. Every figure below is read from a saved snapshot. The target is total project <span class="mono">ProjDura</span> (unit unverified), not activity duration, cost or revision delay.</div>
      <div id="ai-claims" class="ai-box"><h3>Evidence check <span class="ai-k">computed in this browser from the saved snapshot</span></h3><div id="ai-claims-body" class="ai-claims-body">Loading…</div></div>
      <div id="ai-host-pred" class="ai-host" aria-live="polite"></div>
      <div class="ai-ctl"><button type="button" class="btn" id="ai-pred3d" aria-pressed="false">Show optional 3D prediction comparison</button></div>
      <div id="ai-host-pred3d" class="ai-host"></div>
    </section>
    <section class="ai-sec" id="ai-opt">
      <h2>3 · Optimization Intelligence <i>Controlled fixture, deterministic solvers</i></h2>
      <div class="ai-note">CPM and CP-SAT are deterministic algorithms run on the controlled R0 fixture (3 elements, 21 activities). They are not the construction plan of any uploaded or S4 model and use no neural network. Multistorey V1–V3 have no scheduling results. The Pareto comparison remains in the standalone research dashboard, where it is labelled illustrative: <a href="${STANDALONE}" target="_blank" rel="noopener">open the standalone dashboard (offline fallback)</a>.</div>
      <div id="ai-host-opt" class="ai-host" aria-live="polite"></div>
      <div class="ai-box"><h3>C02 official experiment status</h3><div id="ai-live" aria-live="polite">Loading…</div>
        <div class="ai-note stop">The official C02 experiment remains unauthorized. Nothing here is an official result.</div></div>
    </section>`;
  }

  const ST = `
#view-ai .ai-host { min-width: 0; }
#view-ai .ai-claims-body table { margin-top: 6px; }
#view-ai .ai-fail { color: #6E1713; font-weight: 700; }
#view-ai .pmi-observatory { margin: 0; }
#view-ai .pmi-observatory section { padding: 12px 0; border-bottom: 0; }
#view-ai .pmi-observatory h2 { font-size: var(--fs-3, 20px); letter-spacing: -.01em; margin: 6px 0; line-height: 1.15; }
#view-ai .pmi-observatory .lede { font-size: var(--fs-1, 14px); }
#view-ai .pmi-observatory .chart { height: 380px; }
#view-ai .pmi-observatory .chart.tall { height: clamp(380px, 46vh, 520px); }`;

  /* ---- claims computed from the loaded evidence (never typed in) */
  function fmt(v, d = 3) { return nf(v, d); }
  function claims(ev) {
    const host = $("ai-claims-body"); if (!host) return;
    try {
      const rows = ev.evaluations["Held-out experiment"];
      const obs = rows.map(r => r[1]), pr = rows.map(r => r[2]), n = rows.length, mean = obs.reduce((a, b) => a + b, 0) / n;
      const mae = obs.reduce((a, b, i) => a + Math.abs(b - pr[i]), 0) / n;
      const ss = obs.reduce((a, b, i) => a + (b - pr[i]) ** 2, 0), st = obs.reduce((a, b) => a + (b - mean) ** 2, 0);
      const hist = Object.entries(ev.histories).find(([k]) => k.startsWith("Held-out"))[1];
      const best = hist.reduce((m, r) => r[2] < m[2] ? r : m, hist[0]);
      const fs = Object.entries(ev.foldStats).find(([k]) => k.startsWith("Repeated"))[1];
      const links = ev.dataset.links.map(l => `${ev.dataset.nodes[l[0]]} → ${ev.dataset.nodes[l[1]]}: ${l[2]}`).join(" · ");
      const arch = (ev.architecture || []).join(" → ") || "unavailable in snapshot";
      host.innerHTML = `<table class="ai-t"><thead><tr><th>Item</th><th>Value from the saved snapshot</th></tr></thead><tbody>
        <tr><td>Architecture</td><td>${esc(arch)}</td></tr>
        <tr><td>Logged epochs · best validation epoch</td><td>${hist.length.toLocaleString("en-GB")} · ${best[0].toLocaleString("en-GB")} (scaled validation MSE ${fmt(best[2], 4)})</td></tr>
        <tr><td>Dataset flow</td><td>${esc(links)}</td></tr>
        <tr><td>Held-out (${n} rows), MLP</td><td>MAE ${fmt(mae)} · R² ${fmt(1 - ss / st)}</td></tr>
        <tr><td>Repeated grouped 3×5-fold, mean fold</td><td>MLP MAE ${fmt(fs.mlp[0])} · R² ${fmt(fs.mlp[4])} · Ridge MAE ${fmt(fs.ridge[0])} · R² ${fmt(fs.ridge[4])}</td></tr></tbody></table>
        <p class="ai-src">Source: <span class="mono">${OBS.replace("observatory.mjs", "evidence.json")}</span>, derived from the saved experiment files listed in its provenance. Held-out and repeated-CV protocols differ. Repeated predictions are not additional independent projects. The grouped comparison does not show that the MLP generalizes.</p>`;
    } catch (e) { host.innerHTML = `<p class="ai-fail">Evidence check failed: ${esc(e.message)}</p>`; }
  }

  async function mountAll() {
    const my = ++token;
    const hosts = { gnn: $("ai-host-gnn"), pred: $("ai-host-pred"), opt: $("ai-host-opt") };
    if (!hosts.gnn) return;
    const fail = e => Object.values(hosts).forEach(h => { if (h) h.innerHTML = `<div class="ai-note stop"><b>Observatory modules did not load.</b> ${esc(e.message)} Use the <a href="${STANDALONE}" target="_blank" rel="noopener">standalone offline dashboard</a>.</div>`; });
    try {
      for (let i = 0; i < 80 && !window.Plotly; i++) await new Promise(r => setTimeout(r, 100));
      if (!window.Plotly) throw new Error("The local Plotly library is unavailable.");
      mod ??= await import(OBS);
      const ev = await mod.loadEvidence();
      if (my !== token) return;                       // navigated away while loading
      claims(ev);
      const plan = [["gnn", ["gnn"]], ["pred", ["training", "regression", "dataset"]], ["opt", ["schedule"]]];
      for (const [h, ids] of plan) handles.push(await mod.mountVisualizations(hosts[h], { ids, evidence: ev, plotly: window.Plotly }));
      if (my !== token) disposeAll();
    } catch (e) { if (my === token) fail(e); }
  }

  function disposeAll() {
    while (handles.length) { try { handles.pop().dispose(); } catch (_) { /* element already gone */ } }
    for (const id of ["ai-host-gnn", "ai-host-pred", "ai-host-pred3d", "ai-host-opt"]) { const h = $(id); if (h) h.innerHTML = ""; }
    const b = $("ai-pred3d"); if (b) { b.setAttribute("aria-pressed", "false"); b.textContent = "Show optional 3D prediction comparison"; }
    const c = $("ai-claims-body"); if (c) c.textContent = "Loading…";
  }

  async function toggle3d() {
    const b = $("ai-pred3d"), h = $("ai-host-pred3d"); if (!b || !h || !mod) return;
    if (b.getAttribute("aria-pressed") === "true") {
      const i = handles.findIndex(x => x.optional); if (i >= 0) handles.splice(i, 1)[0].dispose();
      b.setAttribute("aria-pressed", "false"); b.textContent = "Show optional 3D prediction comparison"; return;
    }
    const hd = await mod.mountVisualizations(h, { ids: ["predictions-3d"], evidence: await mod.loadEvidence(), plotly: window.Plotly });
    hd.optional = true; handles.push(hd);
    b.setAttribute("aria-pressed", "true"); b.textContent = "Hide 3D prediction comparison";
  }

  /* ------------------------------------------------------------------ live status service (kept from the previous page) */
  async function loadStatus() {
    const box = $("ai-live"); if (!box) return;
    try {
      const r = await window.PMI.get("/api/v1/research");
      const d = r.data, c = r.context;
      box.innerHTML = `<div class="ai-facts"><div>Status service</div><div>${esc(c.evidence_version)}</div><div>Official results</div><div>${esc(d.official_results)}</div><div>Official run authorised</div><div>${d.official_run_authorized ? "yes" : "no"}</div><div>Scope</div><div>${esc(d.research_scope)}</div></div>
        <p class="ai-src">Read live from <span class="mono">/api/v1/research</span> (${esc(d.source)}). Verification concerns the experiment machinery, not its outcome.</p>`;
    } catch (e) {
      box.innerHTML = `<p class="ai-src"><b>Status service unavailable</b> (${esc(e.message)}). <button type="button" class="btn" id="ai-retry">Retry</button></p>`;
      const rb = $("ai-retry"); if (rb) rb.onclick = loadStatus;
    }
  }

  /* ------------------------------------------------------------------ page */
  function render() {
    $("view-ai").innerHTML = `<div class="ai-wrap">
      <div class="view-head">
        <div><div class="caps eyebrow">06 · AI Research</div><h1>Where does machine learning sit in PMI?</h1>
          <p class="lede">The live engine is rules and graph search. The neural networks are separate research experiments, shown here as archived evidence with their limits.</p></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><span class="chip pending">Official experiment: pending</span><span class="chip blocked">No validation claimed</span></div>
      </div>
      <div class="ai-banner" role="note"><span>Hypothetical fixtures only</span><span>D13 active</span><span>88 engineering approvals pending</span><span>Official experiment pending</span><span>No validation claimed</span></div>
      <nav class="ai-navrow" aria-label="Sections"><button class="btn" type="button" data-go="ai-arch">Architecture</button><button class="btn" type="button" data-go="ai-graph">1 Graph</button><button class="btn" type="button" data-go="ai-pred">2 Predictive</button><button class="btn" type="button" data-go="ai-opt">3 Optimization</button><button class="btn" type="button" data-go="ai-validation">Validation Evidence</button></nav>
      <section id="ai-validation" class="ai-validation" aria-label="Validation Evidence"><h2>Validation Evidence</h2>
        <p>Controlled Reference R0: the authenticated, frozen five-minute fixture with its schedule, Gantt chart, geometry and playback. It is not a plan of any uploaded model.</p>
        <button type="button" class="btn primary" id="ai-open-r0">Open Controlled Reference R0 →</button></section>
      ${architecture()}${groups()}
      <p class="ai-src">Visualizations are mounted from the Observatory V2 modules and read the saved evidence snapshot; none is produced by a model call. Anything not recorded is marked "unavailable".</p>
    </div>`;
    document.querySelectorAll("#view-ai [data-go]").forEach(b => b.addEventListener("click", () => { const t = $(b.dataset.go); if (t) t.scrollIntoView({ behavior: "smooth", block: "start" }); }));
    $("ai-open-r0").addEventListener("click", () => window.PMIShell.show("plan"));
    $("ai-pred3d").addEventListener("click", () => toggle3d().catch(e => { $("ai-host-pred3d").innerHTML = `<div class="ai-note stop">${esc(e.message)}</div>`; }));
    loadStatus();
  }

  function injectExtra() { if (document.getElementById("ai-style2")) return; const s = document.createElement("style"); s.id = "ai-style2"; s.textContent = ST; document.head.appendChild(s); }

  let shown = false;
  function enter() { if (shown) return; shown = true; render(); mountAll(); }
  function leave() { if (!shown) return; shown = false; token++; disposeAll(); const v = $("view-ai"); if (v) v.innerHTML = ""; }

  injectStyle(); injectExtra();
  const isVisible = () => { const v = $("view-ai"); return v && !v.hidden && v.offsetWidth > 0; };
  window.PMIShell?.on((type, v) => { if (type !== "view") return; if (v === "ai") setTimeout(enter, 0); else leave(); });
  if (isVisible()) enter();
  window.PMIResearch = { enter, leave, handles: () => handles.length };
})();
