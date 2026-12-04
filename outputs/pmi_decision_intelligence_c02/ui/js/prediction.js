/* Predictive Intelligence workspace (Construction Intelligence, tab "Predict") - jury-plus.
   Learned inference from the historical duration MLP via POST /api/v1/prediction/duration (authoritative Python backend). Every displayed number
   comes from a response produced by a new server-side forward pass for exactly the project, revision and inputs shown; nothing is cached or reused.
   A rejected or withheld request never shows a number or a neural-network trace: no archived, zero or substitute value appears in its place.
   Order: A context · B inputs · C live comparison · D neural-network explainability · E evaluation · F limitations and provenance. */
(() => {
  const API = "/api/v1/prediction/duration";
  const COBALT = "#173CCB", VERM = "#EF382D", WARM = "#FAF9F5", POWDER = "#C8D6FF", SOFT = "#FFC6BF";
  const states = new Map();      // one state per project|revision binding: no result can appear under another binding
  let card = null, cardError = null, loading = false, mounted = null, net = null, netError = null, netLoading = false, curViz = null;

  const css = document.createElement("style");
  css.textContent = `
  #cn-pane .pi { display:grid; grid-template-columns:minmax(0,1.1fr) minmax(0,1fr); gap:14px 22px; align-items:start; font-size:13px; line-height:1.45; max-width:1500px; }
  #cn-pane .pi > .span { grid-column:1 / -1; } #cn-pane .pi .col { display:flex; flex-direction:column; gap:12px; min-width:0; }
  #cn-pane .pi .col.res { position:sticky; top:0; align-self:start; }
  @media (max-width:1100px) { #cn-pane .pi { grid-template-columns:minmax(0,1fr); } #cn-pane .pi .col.res { position:static; } }
  #cn-pane .pi h3 { margin:0; font-size:1.25rem; color:${COBALT}; } #cn-pane .pi h4 { margin:0 0 4px; font-size:.78rem; letter-spacing:.08em; text-transform:uppercase; color:${COBALT}; }
  #cn-pane .pi .sec { font:700 10px/1 ui-monospace,monospace; letter-spacing:.12em; color:#B3261E; margin-right:6px; }
  #cn-pane .pi .row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
  #cn-pane .pi .tag { font:700 10px/1 ui-monospace,monospace; letter-spacing:.08em; text-transform:uppercase; padding:5px 7px; border:1px solid currentColor; }
  #cn-pane .pi .tag.det { color:${COBALT}; background:${POWDER}55; } #cn-pane .pi .tag.nn { color:#B3261E; background:${SOFT}77; }
  #cn-pane .pi .box { border:1px solid ${COBALT}44; padding:10px 13px; background:${WARM}; min-width:0; }
  #cn-pane .pi .box.det { border-left:5px solid ${COBALT}; } #cn-pane .pi .box.nn { border-left:5px solid ${VERM}; }
  #cn-pane .pi table { width:100%; border-collapse:collapse; table-layout:auto; } #cn-pane .pi th, #cn-pane .pi td { text-align:left; padding:4px 6px; border-bottom:1px solid ${COBALT}22; vertical-align:middle; }
  #cn-pane .pi table.eval th { white-space:normal; } #cn-pane .pi table.eval td, #cn-pane .pi table.eval th { overflow-wrap:normal; word-break:normal; }
  #cn-pane .pi table.eval td:first-child { font-weight:700; white-space:nowrap; }
  #cn-pane .pi input[type=number] { width:100%; min-width:80px; box-sizing:border-box; padding:5px 6px; border:1px solid ${COBALT}88; background:#fff; font:inherit; }
  #cn-pane .pi select { max-width:100%; }
  #cn-pane .pi .big { font-size:2.2rem; font-weight:800; color:${VERM}; line-height:1.1; } #cn-pane .pi .unit { color:#B3261E; font-weight:700; font-size:.85rem; }
  #cn-pane .pi .warn { border-left:5px solid ${VERM}; background:${SOFT}66; padding:8px 11px; } #cn-pane .pi .ok { border-left:5px solid ${COBALT}; background:${POWDER}44; padding:8px 11px; }
  #cn-pane .pi .btn.run { background:${VERM}; color:#fff; border-color:${VERM}; font-weight:700; } #cn-pane .pi small, #cn-pane .pi .muted { color:#4a557f; }
  #cn-pane .pi .mono { font-family:ui-monospace,monospace; font-size:11px; overflow-wrap:anywhere; }
  #cn-pane .pi details > summary { cursor:pointer; font-weight:700; color:${COBALT}; }
  #cn-pane .pi .nnv { display:flex; flex-direction:column; gap:8px; margin-top:8px; } #cn-pane .pi canvas.nnv-canvas { display:block; max-width:100%; border:1px solid ${COBALT}66; touch-action:none; cursor:grab; }
  #cn-pane .pi .nnv-insp table, #cn-pane .pi .nnv-cmp table { font-size:12px; } #cn-pane .pi .nnv-cmp { overflow-x:auto; }
  #cn-pane .pi .scn { border:1px dashed ${VERM}; padding:8px 11px; background:${SOFT}33; }`;
  document.head.append(css);

  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const fmt = v => (typeof v === "number" ? (Number.isInteger(v) ? String(v) : String(Math.round(v * 1e4) / 1e4)) : String(v));
  const FEATS = ["AreaSite", "BuiltArea", "TowerNum", "TowerHgt", "TowerFlr", "BasementNum", "AreaBase", "UnitNum", "AreaUnit"];

  function context(ctx) {
    const c = ctx.impact?.context, g = ctx.gen;
    if (c) {
      const sides = [{ k: "baseline", label: "Original", id: `baseline:${c.baseline_sha256.slice(0, 12)}` }, { k: "revised", label: "Revised", id: `revised:${c.revised_sha256.slice(0, 12)}` }];
      return { project: c.project_id, sides, impact: true, gens: ctx.impact.data?.generations };
    }
    if (g) return { project: g.binding.project || "uploaded", sides: [{ k: "single", label: "Loaded model", id: `${g.binding.revision || "model"}:${g.binding.model_sha256.slice(0, 12)}` }], impact: false, gens: null, gen: g };
    return { project: "standalone-demo", sides: [{ k: "single", label: "No construction model loaded", id: "manual-entry" }], impact: false, gens: null };
  }
  function stateFor(b) {
    const key = `${b.project}|${b.sides.map(s => s.id).join("|")}`;
    if (!states.has(key)) states.set(key, { key, compare: b.sides.length > 1, vals: {}, mode: {}, res: {}, seqs: {}, exSel: null, viz: {}, exploreOpen: false, scenario: null, scnNote: null });
    return states.get(key);
  }
  async function loadCard() {
    if (card || loading) return;
    loading = true;
    try {
      const r = await fetch(API + "/model"); const j = await r.json();
      if (!r.ok) throw new Error(j.error || `service ${r.status}`);
      card = j; cardError = j.available ? null : (j.error?.message || "The model is unavailable.");
    } catch (e) { cardError = `Prediction service unreachable: ${e.message}`; }
    loading = false;
    if (mounted) render(mounted.box, mounted.ctx);
  }
  async function loadNet() {
    if (net || netLoading) return;
    netLoading = true;
    try { const r = await fetch(API + "/network"); const j = await r.json(); if (!r.ok) throw new Error(j.error || `service ${r.status}`); net = j; netError = null; }
    catch (e) { netError = `The trained network could not be loaded: ${e.message}`; }
    netLoading = false;
    if (mounted) fillExplore(mounted.box, mounted.ctx, mounted.st);
  }
  const disposeViz = () => { if (curViz) { curViz.dispose(); curViz = null; } };

  async function run(b, st, side) {
    const my = st.seqs[side.k] = (st.seqs[side.k] || 0) + 1, vals = { ...(st.vals[side.k] || {}) };
    st.res[side.k] = { pending: true };
    const body = { project_id: b.project, revision_id: side.id, mode: st.mode[side.k] ? "historical_heldout" : "manual", include_trace: true };
    if (st.mode[side.k]) body.sl_no = st.mode[side.k]; else body.inputs = Object.fromEntries(Object.entries(vals).map(([k, v]) => [k, v === "" ? null : Number(v)]));
    let out;
    const t0 = performance.now();
    try {
      const r = await fetch(API, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      out = { status: r.status, body: await r.json().catch(() => ({})) };
    } catch (e) { out = { status: 0, body: { error: `Prediction service unreachable: ${e.message}`, code: "unreachable" } }; }
    const roundTrip = Math.round(performance.now() - t0);
    if (st.seqs[side.k] !== my) return;                                  // superseded by a newer request, an input edit or Clear
    const stale = JSON.stringify(st.vals[side.k] || {}) !== JSON.stringify(vals) || (!!st.mode[side.k] !== (body.mode === "historical_heldout"));
    const b2 = out.body || {};
    // A prediction is accepted only for HTTP 200 + executed + numeric value + the exact binding that was requested.
    const ok = out.status === 200 && b2.executed === true && typeof b2.prediction === "number" && b2.binding?.project_id === b.project && b2.binding?.revision_id === side.id;
    st.res[side.k] = stale ? null : ok ? { ok: true, r: b2, sent: vals, roundTrip }
      : { ok: false, status: out.status, b: b2, withheld: out.status === 422 && b2.code === "out_of_domain", mismatch: out.status === 200 };
    if (mounted && mounted.st === st) render(mounted.box, mounted.ctx);
  }

  function resultBox(side, res) {
    const box = el("div", undefined, "box nn");
    box.append(el("h4", `${side.label}: learned inference`));
    if (!res) { box.append(el("p", "No prediction for the current inputs. Enter the nine descriptors, or load the historical example, then run.", "muted")); return box; }
    if (res.pending) { box.append(el("p", "Running the neural-network forward pass…")); return box; }
    if (!res.ok) {
      const b = res.b || {};
      if (res.withheld) {
        box.append(el("div", "Prediction withheld: an input lies outside the range of the training data. The model is not extrapolated and no value is shown.", "warn"));
        for (const o of b.domain?.out_of_training_range || []) box.append(el("div", `${o.feature} = ${fmt(o.value)} is outside the training range ${fmt(o.training_min)} to ${fmt(o.training_max)}`, "muted"));
        if (b.historical_row) box.append(el("div", b.historical_row.note, "muted"));
        return box;
      }
      const msg = res.mismatch ? "The response did not match this project and revision and was discarded." : b.error || `Service answered ${res.status}.`;
      box.append(el("div", `No prediction was run or shown. ${msg}`, "warn"));
      for (const [f, m] of Object.entries(b.fields || {})) box.append(el("div", `${f}: ${Array.isArray(m) ? m.join(", ") : m}`, "muted"));
      return box;
    }
    const r = res.r;
    const big = el("div"); big.append(el("span", fmt(r.prediction), "big"), el("span", "  ProjDura · unit UNVERIFIED", "unit")); box.append(big);
    box.append(el("div", `Forward pass executed ${r.prediction_utc} · request ${r.request_id} · pass #${r.forward_pass_count} · ${r.forward_pass_ms} ms`, "muted mono"));
    for (const w of r.domain.warnings) box.append(el("div", w.message, "warn"));
    if (r.historical_comparison) {
      const h = r.historical_comparison;
      box.append(el("div", `Historical example ${h.project}: recorded ProjDura ${fmt(h.actual_ProjDura)}; archived prediction ${fmt(h.archived_prediction)}; this new run differs from the archived value by ${h.recomputed_minus_archived}. The archived value is shown for comparison only; one example is not an accuracy estimate.`, "ok"));
    }
    const det = el("details"); det.append(el("summary", "Input provenance"));
    const t = el("table"); for (const row of r.inputs) { const tr = el("tr"); tr.append(el("td", row.feature), el("td", fmt(row.value)), el("td", row.provenance, "muted")); t.append(tr); }
    det.append(t, el("div", `input sha256 ${r.input_sha256}`, "muted mono")); box.append(det);
    return box;
  }

  // ---- C: live comparison --------------------------------------------------------------------------------------------------------
  function compareBox(sides, st) {
    const cmp = el("div", undefined, "box nn"); cmp.setAttribute("data-cmp", ""); cmp.append(el("h4", "Original versus revised"));
    const [a, c] = sides.map(s => st.res[s.k]);
    if (a?.ok && c?.ok) {
      const A = a.r, C = c.r, diff = C.prediction - A.prediction, abs = Math.abs(diff), rel = A.prediction !== 0 ? diff / A.prediction * 100 : null;
      const changed = FEATS.filter((f, i) => A.inputs[i].value !== C.inputs[i].value);
      const t = el("table");
      const add = (k, v) => { const tr = el("tr"); tr.append(el("td", k), el("td", v, "mono")); t.append(tr); };
      add("Original prediction", `${fmt(A.prediction)} (unit unverified)`); add("Revised prediction", `${fmt(C.prediction)} (unit unverified)`);
      add("Difference (revised − original)", fmt(Math.round(diff * 1e4) / 1e4)); add("Absolute difference", fmt(Math.round(abs * 1e4) / 1e4));
      add("Relative difference", rel === null ? "not defined (original prediction is 0)" : `${rel.toFixed(2)} % of the original prediction`);
      add("Changed descriptors", changed.length ? changed.map(f => `${f}: ${fmt(A.inputs[FEATS.indexOf(f)].value)} → ${fmt(C.inputs[FEATS.indexOf(f)].value)}`).join("; ") : "none");
      add("Original request", `${A.request_id} · ${A.prediction_utc} · ${A.forward_pass_ms} ms (round trip ${a.roundTrip} ms)`);
      add("Revised request", `${C.request_id} · ${C.prediction_utc} · ${C.forward_pass_ms} ms (round trip ${c.roundTrip} ms)`);
      add("Model fingerprint", `${A.model.model_id} · weights ${A.model.weights_sha256.slice(0, 16)}…${A.model.weights_sha256 === C.model.weights_sha256 ? " (same for both)" : " (DIFFERENT)"}`);
      add("Input provenance", [...new Set([...A.inputs, ...C.inputs].map(x => x.provenance))].join(" | "));
      cmp.append(t);
      if (A.input_sha256 === C.input_sha256) cmp.append(el("div", "The two descriptor sets are identical, so the model gives the same output (control). The model has no geometric input: the IFC revision itself is not represented.", "ok"));
      else cmp.append(el("div", `Predicted difference (revised − original): ${fmt(Math.round(diff * 1e4) / 1e4)} (unit unverified). This reflects only the descriptors entered, not any geometric change in the IFC, and carries no confidence interval. The percentage is a relative difference between two model outputs, not an accuracy.`, "ok"));
    } else {
      const why = [a, c].map((x, i) => x && !x.ok && !x.pending ? `${sides[i].label}: ${x.withheld ? "withheld (outside the training range)" : "rejected"}` : null).filter(Boolean);
      cmp.append(el("div", "No difference is shown: a comparison needs both descriptor sets to be valid and inside the training range, and both predictions to have run." + (why.length ? ` ${why.join("; ")}.` : ""), "muted"));
    }
    return cmp;
  }

  function experimentRecord(b, st, sides) {
    const rec = { record_type: "pmi_mlp_sensitivity_experiment", created_utc: new Date().toISOString(), project_id: b.project, scenario: st.scenario ? { id: st.scenario, note: st.scnNote } : { id: "manual", note: "descriptors entered or loaded by the operator" },
      qualification: "RESEARCH ONLY · experimental · unit UNVERIFIED · descriptors are hypothetical or entered, not derived from IFC geometry · engineering approvals pending (88) · not a schedule", sides: {} };
    for (const s of sides) { const x = st.res[s.k]; rec.sides[s.label] = !x ? { status: "not run" } : x.ok ? { status: "predicted", revision_id: s.id, request_id: x.r.request_id, prediction: x.r.prediction, executed_utc: x.r.prediction_utc, forward_pass_ms: x.r.forward_pass_ms, input_sha256: x.r.input_sha256, inputs: Object.fromEntries(x.r.inputs.map(i => [i.feature, i.value])), model_weights_sha256: x.r.model.weights_sha256, domain_warnings: x.r.domain.warnings.map(w => w.code) }
      : { status: x.pending ? "pending" : x.withheld ? "withheld_out_of_domain" : "rejected", http_status: x.status, code: x.b?.code, prediction: null }; }
    const [a, c] = sides.map(s => st.res[s.k]);
    if (a?.ok && c?.ok) { const d = c.r.prediction - a.r.prediction; rec.difference = { revised_minus_original: Math.round(d * 1e6) / 1e6, absolute: Math.round(Math.abs(d) * 1e6) / 1e6, relative_percent: a.r.prediction !== 0 ? Math.round(d / a.r.prediction * 1e6) / 1e4 : null }; }
    return rec;
  }
  function download(name, text, type) { const u = URL.createObjectURL(new Blob([text], { type })); const a = el("a"); a.href = u; a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 2000); }
  function toCsv(rec) {
    const rows = [["field", "side", "value"], ["project_id", "", rec.project_id], ["scenario", "", rec.scenario.id], ["qualification", "", rec.qualification], ["created_utc", "", rec.created_utc]];
    for (const [side, x] of Object.entries(rec.sides)) { rows.push(["status", side, x.status], ["request_id", side, x.request_id ?? ""], ["prediction", side, x.prediction ?? ""], ["input_sha256", side, x.input_sha256 ?? ""], ["model_weights_sha256", side, x.model_weights_sha256 ?? ""]); for (const [k, v] of Object.entries(x.inputs || {})) rows.push([k, side, v]); }
    if (rec.difference) for (const [k, v] of Object.entries(rec.difference)) rows.push(["difference_" + k, "", v ?? ""]);
    return rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\r\n");
  }

  // ---- D: neural-network explainability --------------------------------------------------------------------------------------------
  function fillExplore(box, ctx, st) {
    const host = box.querySelector("[data-explore-body]"); if (!host) return;
    disposeViz(); host.replaceChildren();
    if (!st.exploreOpen) return;
    const b = context(ctx), sides = (b.sides.length > 1 && st.compare) ? b.sides : [b.sides[0]];
    if (netError) { host.append(el("div", netError, "warn")); return; }
    if (!net) { host.append(el("div", "Loading the trained network…", "muted")); loadNet(); return; }
    const entries = sides.map(s => ({ key: s.k, label: s.label, r: st.res[s.k]?.ok ? st.res[s.k].r : null }));
    host.append(el("div", `Architecture read from the loaded checkpoint: ${net.layers.map((L, k) => (k === 0 ? L.in + " → " : "") + L.out).join(" → ")} · ${net.parameter_count} trainable parameters · weights sha256 ${net.weights_sha256.slice(0, 16)}… · weights are fixed (trained once, never changed here).`, "muted mono"));
    host.append(el("div", "Source of every value shown: the saved trained weights and the activations returned by the backend forward pass of the accepted inference, with R1's strict validation. Missing, invalid or out-of-range inputs produce no trace. This is not the standalone browser inference of the Observatory.", "muted"));
    if (!entries.some(e => e.r)) { host.append(el("div", "No accepted inference yet. Run a prediction first; a rejected or withheld request has no activations to show.", "warn")); }
    curViz = window.PMINetViz.mount(host, net, entries, st.viz);
  }

  function render(box, ctx) {
    disposeViz();
    const b = context(ctx), st = stateFor(b);
    mounted = { box, ctx, st };
    box.replaceChildren();
    loadCard();
    const root = el("div", undefined, "pi"); box.append(root);
    // ---- A: project and revision context
    const head = el("div", undefined, "span"); head.append(el("h3", "Predictive Intelligence"));
    const chips = el("div", undefined, "row"); chips.append(el("span", "Deterministic · rule-based", "tag det"), el("span", "Learned inference · experimental · research only", "tag nn")); head.append(chips); root.append(head);

    const d = el("div", undefined, "box det"); d.append(el("h4", "A · Project and revision context (deterministic, untimed)"));
    d.append(el("div", `Project ${b.project}` + (b.sides.length > 1 ? ` · original ${b.sides[0].id} · revised ${b.sides[1].id}` : "")));
    if (b.impact && b.gens) d.append(el("div", ["baseline", "revised"].map(k => `${k}: ${b.gens[k].generation.phases.length} phases, ${b.gens[k].generation.activities.length} activities`).join(" · ")));
    else if (b.gen) d.append(el("div", `${b.gen.phases.length} phases, ${b.gen.activities.length} activities`));
    else d.append(el("div", "No construction model is loaded; the prediction is not tied to a generated sequence.", "muted"));
    d.append(el("div", "Computed by fixed rules from the IFC. Same input, same output. Not produced by the neural network, and not changed by it.", "muted")); root.append(d);

    const n = el("div", undefined, "box nn"); n.append(el("h4", "Learned inference (neural network)"));
    if (cardError) n.append(el("div", cardError, "warn"));
    else if (!card) n.append(el("div", "Loading model card…", "muted"));
    else {
      n.append(el("div", `${card.model.model_id} · MLP ${card.model.architecture.join(" → ")} (ReLU) · fitted offline on 40 development rows from 39 project IDs (32 fitting rows, 8 validation rows); trained once, not retrained here.`));
      n.append(el("div", "Predicts the total duration of a whole project (ProjDura) from nine tabular descriptors. Target unit: UNVERIFIED. It does not predict activity durations and is not used by CPM, CP-SAT, scheduling or cost.", "muted"));
      n.append(el("div", `weights sha256 ${card.model.weights_sha256.slice(0, 16)}… · weights and preprocessing verified, inference available`, "muted mono"));
    }
    root.append(n);
    if (!card || cardError) return;

    // ---- B: inputs (left column)
    const left = el("div", undefined, "col"), ctrl = el("div", undefined, "box nn"); ctrl.append(el("h4", "B · Original and revised descriptor inputs (entered manually; none are extracted from the IFC)"));
    const rows = card.historical_heldout_rows;
    const ex = el("select"); ex.setAttribute("aria-label", "Historical held-out example");
    for (const r of rows) ex.append(new Option(`Sl.no ${r.sl_no} · ${r.project}${r.sl_no === card.demo_default_sl_no ? " · jury demonstration example" : ""}${r.live_eligible ? "" : " · outside live range (will be rejected)"}`, r.sl_no));
    ex.value = String(st.exSel ?? card.demo_default_sl_no); ex.addEventListener("change", () => { st.exSel = ex.value; });
    const load = el("button", "Load historical example", "btn quiet"); load.type = "button";
    const target = () => (b.sides.length > 1 && st.compare) ? b.sides : [b.sides[0]];
    load.addEventListener("click", () => {
      const row = rows.find(r => String(r.sl_no) === ex.value); if (!row) return;
      for (const s of target()) { st.vals[s.k] = { ...row.inputs }; st.mode[s.k] = row.sl_no; st.res[s.k] = null; st.seqs[s.k] = (st.seqs[s.k] || 0) + 1; }
      st.scenario = null; render(box, ctx);
    });
    const r1 = el("div", undefined, "row"); r1.append(ex, load); ctrl.append(r1);
    ctrl.append(el("div", card.historical_eligibility_note, "muted"));
    if (b.sides.length > 1) {
      const lab = el("label", undefined, "row"), cb = el("input"); cb.type = "checkbox"; cb.checked = st.compare;
      cb.addEventListener("change", () => { st.compare = cb.checked; render(box, ctx); });
      lab.append(cb, el("span", "Compare original and revised (two independent descriptor sets)")); ctrl.append(lab);
      ctrl.append(scenarioBlock(b, st, rows, card, () => render(box, ctx)));
    }
    const sides = target();
    const tbl = el("table"), hr = el("tr"); hr.append(el("th", "Descriptor")); for (const s of sides) hr.append(el("th", s.label)); tbl.append(hr);
    for (const f of card.feature_register) {
      const tr = el("tr"), th = el("td"); th.append(el("b", f.name), el("br"), el("small", `${f.unit === "unverified" ? "unit unverified" : f.unit} · training ${fmt(f.training_range[0])}–${fmt(f.training_range[1])}`));
      th.title = f.meaning; tr.append(th);
      for (const s of sides) {
        const td = el("td"), inp = el("input"); inp.type = "number"; inp.min = "0"; inp.step = f.data_type === "integer" ? "1" : "any"; inp.setAttribute("aria-label", `${f.name} ${s.label}`);
        inp.value = st.vals[s.k]?.[f.name] ?? "";
        inp.addEventListener("input", () => {
          (st.vals[s.k] ||= {})[f.name] = inp.value; st.mode[s.k] = null; st.res[s.k] = null; st.seqs[s.k] = (st.seqs[s.k] || 0) + 1;   // invalidates the result AND its trace
          const rb = box.querySelector(`[data-res="${s.k}"]`); if (rb) { const nb = resultBox(s, null); nb.dataset.res = s.k; rb.replaceWith(nb); }
          refreshDerived(box, ctx, st, sides);
        });
        td.append(inp); tr.append(td);
      }
      tbl.append(tr);
    }
    ctrl.append(tbl);
    const go = el("button", "Run prediction", "btn run"); go.type = "button"; go.disabled = Object.values(st.res).some(x => x?.pending);
    go.addEventListener("click", () => { for (const s of sides) run(b, st, s); render(box, ctx); });
    const clr = el("button", "Clear", "btn quiet"); clr.type = "button";
    clr.addEventListener("click", () => { st.vals = {}; st.mode = {}; st.res = {}; st.seqs = {}; st.scenario = null; render(box, ctx); });
    const r2 = el("div", undefined, "row"); r2.append(go, clr); ctrl.append(r2); left.append(ctrl); root.append(left);

    // ---- C: results and comparison (right column)
    const right = el("div", undefined, sides.length === 1 ? "col res" : "col");
    const rh = el("div"); rh.append(el("h4", "C · Live prediction comparison")); right.append(rh);
    for (const s of sides) { const rb = resultBox(s, st.res[s.k]); rb.dataset.res = s.k; right.append(rb); }
    if (sides.length === 2) {
      const slot = el("div"); slot.dataset.cmpSlot = ""; slot.append(compareBox(sides, st)); right.append(slot);
      const ex2 = el("div", undefined, "row"), jb = el("button", "Export experiment (JSON)", "btn quiet"), cb2 = el("button", "Export experiment (CSV)", "btn quiet");
      jb.type = cb2.type = "button";
      jb.addEventListener("click", () => download("pmi_mlp_experiment.json", JSON.stringify(experimentRecord(b, st, sides), null, 1), "application/json"));
      cb2.addEventListener("click", () => download("pmi_mlp_experiment.csv", toCsv(experimentRecord(b, st, sides)), "text/csv"));
      ex2.append(jb, cb2); right.append(ex2);
    }
    root.append(right);

    // ---- D: explainability
    const dx = el("details", undefined, "box span nn"); dx.setAttribute("data-explore", ""); dx.open = !!st.exploreOpen;
    dx.append(el("summary", "D · Explore Neural Network (actual trained weights and the accepted forward pass)"), (() => { const h = el("div"); h.setAttribute("data-explore-body", ""); return h; })());
    dx.addEventListener("toggle", () => { if (dx.open !== st.exploreOpen) { st.exploreOpen = dx.open; fillExplore(box, ctx, st); } });
    root.append(dx);
    if (st.exploreOpen) fillExplore(box, ctx, st);

    // ---- E: evaluation
    const ev = el("div", undefined, "box span"); ev.append(el("h4", "E · Evaluation of this model (archived)"));
    const t = el("table", undefined, "eval"), th = el("tr"); for (const h of ["Model", "Held-out MAE (10 rows)", "Held-out R²", "Grouped-CV MAE (5-fold × 3)", "Grouped-CV R²"]) th.append(el("th", h)); t.append(th);
    const m = card.metrics, cv = m.repeated_grouped_cv_5fold_x3;
    for (const [k, name] of [["mlp", "MLP"], ["ridge", "Ridge"], ["mean", "Mean"]]) { const tr = el("tr"); tr.append(el("td", name), el("td", m.heldout_10_rows[k].MAE.toFixed(3)), el("td", m.heldout_10_rows[k].R2.toFixed(3)), el("td", cv[k].MAE.replace("+/-", "±")), el("td", cv[k].R2.replace("+/-", "±").replace(/^-/, "−"))); t.append(tr); }
    ev.append(t, el("div", m.reading, "warn")); root.append(ev);

    // ---- F: limitations and provenance
    const lim = el("details", undefined, "box span"); lim.append(el("summary", "F · Limitations and provenance"));
    const ul = el("ul"); for (const x of card.limitations) ul.append(el("li", x)); lim.append(ul, el("p", card.research_only, "muted"));
    lim.append(el("p", "Neural-network explanations show how this fixed network turned nine numbers into one output. They are not causal explanations of construction duration, and are not engineering validation. Scenario descriptors are hypothetical, not derived from IFC geometry.", "muted")); root.append(lim);
    window.PMIPredict.afterRender?.(box, ctx, st);
  }

  function refreshDerived(box, ctx, st, sides) {
    const slot = box.querySelector("[data-cmp-slot]"); if (slot && sides.length === 2) slot.replaceChildren(compareBox(sides, st));
    fillExplore(box, ctx, st);          // a stale trace is rebuilt from current accepted results only
  }

  // ---- controlled sensitivity scenarios --------------------------------------------------------------------------------------------
  const SCENARIOS = [
    ["control", "Identical descriptor control", "Revised = original. The two outputs must be identical.", o => ({ ...o })],
    ["area", "Increased built area", "BuiltArea × 1.10 (rounded); all other descriptors unchanged.", o => ({ ...o, BuiltArea: Math.round(o.BuiltArea * 1.10) })],
    ["vertical", "Vertical extension", "TowerFlr + 2; TowerHgt scaled in proportion to floors (rounded); others unchanged.", o => ({ ...o, TowerFlr: o.TowerFlr + 2, TowerHgt: Math.round(o.TowerHgt * (o.TowerFlr + 2) / o.TowerFlr) })],
    ["tower", "Additional tower", "TowerNum + 1 only (an isolated hypothetical change; real extra towers would also change areas and units).", o => ({ ...o, TowerNum: o.TowerNum + 1 })],
    ["basement", "Basement addition", "BasementNum + 1; AreaBase set to 20 % of BuiltArea (hypothetical rule; the training data pairs a basement count with a basement area).", o => ({ ...o, BasementNum: o.BasementNum + 1, AreaBase: Math.round(o.BuiltArea * 0.2) })],
    ["reduced", "Reduced development", "BuiltArea × 0.85 and UnitNum × 0.85 (rounded); others unchanged.", o => ({ ...o, BuiltArea: Math.round(o.BuiltArea * 0.85), UnitNum: Math.round(o.UnitNum * 0.85) })],
    ["combined", "Combined revision", "BuiltArea × 1.10, TowerFlr + 2 with proportional TowerHgt, UnitNum × 1.10.", o => ({ ...o, BuiltArea: Math.round(o.BuiltArea * 1.10), TowerFlr: o.TowerFlr + 2, TowerHgt: Math.round(o.TowerHgt * (o.TowerFlr + 2) / o.TowerFlr), UnitNum: Math.round(o.UnitNum * 1.10) })],
    ["negative", "Out-of-range negative control", "BuiltArea = 9,000,000, far above the training range. The service must reject it and show no number or trace.", o => ({ ...o, BuiltArea: 9000000 })],
  ];
  function scenarioBlock(b, st, rows, cardObj, rerender) {
    const w = el("div", undefined, "scn"); w.append(el("h4", "Experimental sensitivity scenario (not an IFC-derived revision)"));
    const sel = el("select"); sel.setAttribute("aria-label", "Sensitivity scenario"); sel.append(new Option("Choose a scenario…", ""));
    for (const [id, name] of SCENARIOS) sel.append(new Option(name, id)); sel.value = st.scenario || "";
    const base = rows.find(r => r.sl_no === cardObj.demo_default_sl_no), ap = el("button", "Populate editable inputs", "btn quiet"); ap.type = "button";
    ap.addEventListener("click", () => {
      const sc = SCENARIOS.find(s => s[0] === sel.value); if (!sc || !base) return;
      st.compare = true; st.vals[b.sides[0].k] = { ...base.inputs }; st.vals[b.sides[1].k] = sc[3]({ ...base.inputs });
      for (const s of b.sides) { st.mode[s.k] = null; st.res[s.k] = null; st.seqs[s.k] = (st.seqs[s.k] || 0) + 1; }
      st.scenario = sc[0]; st.scnNote = sc[2]; rerender();
    });
    const r = el("div", undefined, "row"); r.append(sel, ap); w.append(r);
    const sc = SCENARIOS.find(s => s[0] === st.scenario);
    w.append(el("div", sc ? `${sc[1]}: ${sc[2]} Starting descriptors: documented held-out row Sl.no ${cardObj.demo_default_sl_no}. Inputs stay editable; running executes a genuine forward pass.` : `Starts from documented held-out row Sl.no ${cardObj.demo_default_sl_no}. Choosing a scenario fills the editable inputs, never a stored prediction.`, "muted"));
    return w;
  }

  window.PMIPredict = { render, states: () => states, dispose: () => { disposeViz(); mounted = null; }, viz: () => curViz };
})();
