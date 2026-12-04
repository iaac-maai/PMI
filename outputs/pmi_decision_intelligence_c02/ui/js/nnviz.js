/* Neural-network explorer for the accepted backend inference (jury-plus). Dependency-free canvas 3D (no WebGL, no network).
   Everything drawn comes from (a) GET /api/v1/prediction/duration/network = the actual trained weights and biases and (b) the `trace` of an
   ACCEPTED inference response, produced by the same single forward pass as the prediction. No weight or activation is generated here.
   A trace is displayed only if it is bound to its own response (request id, input fingerprint) and to the same weights fingerprint. */
(() => {
  const COBALT = "#173CCB", VERM = "#EF382D", WARM = "#FAF9F5", POWDER = "#C8D6FF", SOFT = "#FFC6BF", INK = "#10163A";
  const STAGES = ["Standardised inputs", "Hidden layer 1 · 16 neurons · ReLU", "Hidden layer 2 · 8 neurons · ReLU", "Output · 1 neuron · linear (standardised ProjDura)"];
  const el = (t, text, cls) => { const n = document.createElement(t); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const f5 = v => (typeof v === "number" ? (Math.abs(v) >= 1e4 || (Math.abs(v) < 1e-3 && v !== 0) ? v.toExponential(3) : v.toFixed(5)) : String(v));
  const stats = { active: 0, mounted: 0, disposed: 0 };

  /** Returns the reason a response may NOT be explored, or null if its trace is genuinely bound to it and to these weights. */
  function traceProblem(r, net) {
    if (!r || r.executed !== true || typeof r.prediction !== "number") return "No accepted inference for this side (the request was rejected, withheld or not run).";
    const t = r.trace; if (!t || !t.bound_to) return "This response carries no trace.";
    const b = t.bound_to;
    if (b.request_id !== r.request_id || b.input_sha256 !== r.input_sha256 || b.project_id !== r.binding?.project_id || b.revision_id !== r.binding?.revision_id) return "The trace is not bound to this request and was discarded.";
    if (b.weights_sha256 !== net.weights_sha256 || r.model?.weights_sha256 !== net.weights_sha256) return "The trace was produced by different weights than the loaded network and was discarded.";
    if (t.layers.length !== net.layers.length || t.layers.some((L, k) => L.post.length !== net.layers[k].out)) return "The trace dimensions do not match the network and were discarded.";
    return null;
  }

  function layout(net) {
    const sizes = [net.layers[0].in, ...net.layers.map(L => L.out)], X = [-3.2, -1.1, 1.1, 3.2], nodes = [];
    sizes.forEach((n, k) => {
      const cols = n === 9 ? 3 : n === 16 ? 4 : n === 8 ? 2 : 1, rows = Math.ceil(n / cols);
      for (let i = 0; i < n; i++) nodes.push({ k, i, x: X[k], y: (i % rows - (rows - 1) / 2) * 0.5, z: (Math.floor(i / rows) - (cols - 1) / 2) * 0.5 });
    });
    return { sizes, nodes, at: (k, i) => nodes[sizes.slice(0, k).reduce((a, b) => a + b, 0) + i] };
  }

  /** mount(host, net, entries, state): entries = [{key, label, r}], state persists across re-renders (owned by the caller). */
  function mount(host, net, entries, state) {
    const ac = new AbortController(), sig = { signal: ac.signal }, lay = layout(net);
    stats.mounted++; stats.active++;
    state.side = entries.some(e => e.key === state.side && !traceProblem(e.r, net)) ? state.side : (entries.find(e => !traceProblem(e.r, net)) || entries[0])?.key;
    Object.assign(state, { yaw: state.yaw ?? -0.55, pitch: state.pitch ?? 0.25, zoom: state.zoom ?? 1, panX: state.panX ?? 0, panY: state.panY ?? 0, step: state.step ?? 3, minW: state.minW ?? 0, sel: state.sel ?? null, cmpLayer: state.cmpLayer ?? 1 });
    const side = () => entries.find(e => e.key === state.side);
    const good = e => e && !traceProblem(e.r, net) ? e : null;
    const maxW = Math.max(...net.layers.flatMap(L => L.weights.flat().map(Math.abs)));
    let timer = null, raf = 0, dirty = true, proj = [];

    const root = el("div", undefined, "nnv"); host.append(root);
    const bar = el("div", undefined, "row"); root.append(bar);
    const mkBtn = (txt, fn, title) => { const b = el("button", txt, "btn quiet"); b.type = "button"; if (title) b.title = title; b.addEventListener("click", fn, sig); bar.append(b); return b; };
    // side selector
    const sideBox = el("span", undefined, "row"); sideBox.setAttribute("role", "radiogroup"); sideBox.setAttribute("aria-label", "Inference to explore");
    for (const e of entries) {
      const lab = el("label", undefined, "row"), rb = el("input"); rb.type = "radio"; rb.name = "nnv-side"; rb.checked = e.key === state.side; rb.disabled = !!traceProblem(e.r, net);
      rb.addEventListener("change", () => { state.side = e.key; stopPlay(); rebuild(); }, sig); lab.append(rb, el("span", e.label + (rb.disabled ? " (no accepted inference)" : ""))); sideBox.append(lab);
    }
    bar.append(sideBox);
    const play = mkBtn("Play forward pass", () => { if (timer) return stopPlay(); state.step = 0; setPlayLabel(true); draw(); timer = setInterval(() => { if (state.step >= 3) return stopPlay(); state.step++; draw(); }, 1000); }, "Replay the forward pass layer by layer");
    mkBtn("Step", () => { stopPlay(); state.step = state.step >= 3 ? 0 : state.step + 1; draw(); });
    mkBtn("Reset view", () => { Object.assign(state, { yaw: -0.55, pitch: 0.25, zoom: 1, panX: 0, panY: 0 }); dirty = true; draw(); });
    const wl = el("label", undefined, "row"), wr = el("input"); wr.type = "range"; wr.min = "0"; wr.max = "100"; wr.value = String(Math.round(state.minW / maxW * 100)); wr.setAttribute("aria-label", "Minimum absolute weight shown");
    const wv = el("span", "", "muted mono"); wr.addEventListener("input", () => { state.minW = wr.value / 100 * maxW; wv.textContent = "≥ " + state.minW.toFixed(3); draw(); }, sig); wv.textContent = "≥ " + state.minW.toFixed(3);
    wl.append(el("span", "Min |weight|"), wr, wv); bar.append(wl);
    const stepLabel = el("div", undefined, "muted"); root.append(stepLabel);
    const msg = el("div", undefined, "warn"); msg.hidden = true; root.append(msg);
    const cv = el("canvas", undefined, "nnv-canvas"); cv.setAttribute("role", "img"); cv.setAttribute("aria-label", "Neural network 3D view: 9 inputs, 16 and 8 hidden neurons, 1 output. Drag to rotate, scroll to zoom, right-drag or Shift-drag to pan, click a neuron or connection to inspect it.");
    cv.tabIndex = 0; root.append(cv);
    root.append(el("div", "Drag: rotate · Scroll: zoom · Right-drag or Shift+drag: pan · Click a neuron or a connection to inspect it.", "muted"));
    const insp = el("div", undefined, "box nn nnv-insp"); root.append(insp);
    const cmp = el("div", undefined, "nnv-cmp"); root.append(cmp);
    const ctx = cv.getContext("2d");
    function setPlayLabel(on) { play.textContent = on ? "Pause" : "Play forward pass"; }
    function stopPlay() { if (timer) { clearInterval(timer); timer = null; } setPlayLabel(false); }
    function schedule() { dirty = true; if (!raf) raf = requestAnimationFrame(() => { raf = 0; if (dirty) paint(); }); }
    const draw = () => { schedule(); describe(); };

    function resize() { const w = Math.max(320, Math.floor(host.clientWidth || root.clientWidth || 800)), h = Math.round(Math.min(520, Math.max(360, w * 0.45))), d = window.devicePixelRatio || 1;
      cv.style.width = w + "px"; cv.style.height = h + "px"; cv.width = Math.round(w * d); cv.height = Math.round(h * d); ctx.setTransform(d, 0, 0, d, 0, 0); schedule(); }
    const ro = new ResizeObserver(resize); ro.observe(host);

    function project(n) {
      const w = cv.clientWidth, h = cv.clientHeight, cy = Math.cos(state.yaw), sy = Math.sin(state.yaw), cp = Math.cos(state.pitch), sp = Math.sin(state.pitch);
      let x = n.x * cy + n.z * sy, z = -n.x * sy + n.z * cy, y = n.y * cp - z * sp; z = n.y * sp + z * cp;
      const D = 9, s = (D / (D + z)) * Math.min(w / 9.5, h / 3.6) * state.zoom;
      return { sx: w / 2 + state.panX + x * s, sy: h / 2 + state.panY + y * s, z, s };
    }
    const T = () => good(side())?.r.trace;
    const post = (k, i) => { const t = T(); return !t ? null : k === 0 ? t.scaled_input[i] : t.layers[k - 1].post[i]; };
    const pre = (k, i) => { const t = T(); return !t || k === 0 ? null : t.layers[k - 1].pre[i]; };

    function paint() {
      dirty = false; const w = cv.clientWidth, h = cv.clientHeight; ctx.clearRect(0, 0, w, h); ctx.fillStyle = WARM; ctx.fillRect(0, 0, w, h);
      proj = lay.nodes.map(project); const idx = (k, i) => lay.sizes.slice(0, k).reduce((a, b) => a + b, 0) + i, ok = !!T();
      const edges = [];
      net.layers.forEach((L, k) => L.weights.forEach((row, j) => row.forEach((wt, i) => { if (Math.abs(wt) >= state.minW) edges.push({ k, j, i, wt, a: proj[idx(k, i)], b: proj[idx(k + 1, j)] }); })));
      edges.sort((p, q) => (q.a.z + q.b.z) - (p.a.z + p.b.z));
      state._edges = edges;
      for (const e of edges) {
        const live = ok && state.step >= e.k + 1, sel = state.sel?.type === "edge" && state.sel.k === e.k && state.sel.j === e.j && state.sel.i === e.i;
        ctx.globalAlpha = sel ? 1 : live ? Math.min(0.85, 0.12 + 0.75 * Math.abs(e.wt) / maxW) : 0.07;
        ctx.strokeStyle = sel ? INK : e.wt >= 0 ? COBALT : VERM; ctx.lineWidth = sel ? 3.5 : 0.4 + 2.6 * Math.abs(e.wt) / maxW;
        ctx.beginPath(); ctx.moveTo(e.a.sx, e.a.sy); ctx.lineTo(e.b.sx, e.b.sy); ctx.stroke();
      }
      ctx.globalAlpha = 1;
      const order = lay.nodes.map((n, q) => q).sort((p, q) => proj[q].z - proj[p].z);
      for (const q of order) {
        const n = lay.nodes[q], p = proj[q], r = 9 * p.s / 60 + 3, reached = ok && state.step >= n.k, v = reached ? post(n.k, n.i) : null;
        const peak = ok ? Math.max(1e-9, ...(n.k === 0 ? T().scaled_input : T().layers[n.k - 1].post).map(Math.abs)) : 1, t = v == null ? 0 : Math.min(1, Math.abs(v) / peak);
        ctx.beginPath(); ctx.arc(p.sx, p.sy, r, 0, 6.2832);
        ctx.fillStyle = v == null ? "#fff" : v < 0 ? `rgba(239,56,45,${0.25 + 0.7 * t})` : v === 0 && n.k > 0 ? "#fff" : `rgba(23,60,203,${0.2 + 0.75 * t})`; ctx.fill();
        const dead = reached && n.k > 0 && n.k < 3 && v === 0, sel = state.sel?.type === "node" && state.sel.k === n.k && state.sel.i === n.i;
        ctx.lineWidth = sel ? 3.5 : 1.4; ctx.strokeStyle = sel ? INK : dead ? VERM : COBALT; if (dead && !sel) ctx.setLineDash([3, 2]); ctx.stroke(); ctx.setLineDash([]);
      }
      ctx.fillStyle = INK; ctx.font = "11px ui-monospace, monospace";
      for (let k = 0; k < 4; k++) { const p = proj[idx(k, 0)]; ctx.fillText(["Inputs (9)", "Hidden 1 (16)", "Hidden 2 (8)", "Output (1)"][k], p.sx - 30, 16); }
      if (!ok) { ctx.fillStyle = "rgba(250,249,245,.82)"; ctx.fillRect(0, 0, w, h); ctx.fillStyle = INK; ctx.font = "14px sans-serif"; ctx.fillText("No accepted inference to show. Run a prediction first.", 24, h / 2); }
    }

    // ---- pointer interaction -----------------------------------------------------------------------------------------------------
    let drag = null;
    cv.addEventListener("contextmenu", e => e.preventDefault(), sig);
    cv.addEventListener("pointerdown", e => { cv.setPointerCapture(e.pointerId); drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, pan: e.button === 2 || e.shiftKey, moved: 0 }; }, sig);
    cv.addEventListener("pointermove", e => { if (!drag) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.x = e.clientX; drag.y = e.clientY; drag.moved += Math.abs(dx) + Math.abs(dy);
      if (drag.pan) { state.panX += dx; state.panY += dy; } else { state.yaw += dx * 0.008; state.pitch = Math.max(-1.45, Math.min(1.45, state.pitch + dy * 0.008)); } schedule(); }, sig);
    cv.addEventListener("pointerup", e => { const d = drag; drag = null; if (!d) return; if (d.moved < 5 && e.button === 0) pick(e); }, sig);
    cv.addEventListener("wheel", e => { e.preventDefault(); state.zoom = Math.max(0.4, Math.min(6, state.zoom * Math.exp(-e.deltaY * 0.0012))); schedule(); }, { passive: false, signal: ac.signal });
    function pick(e) {
      const rc = cv.getBoundingClientRect(), x = e.clientX - rc.left, y = e.clientY - rc.top; let best = null;
      lay.nodes.forEach((n, q) => { const p = proj[q], r = 9 * p.s / 60 + 3, d = Math.hypot(p.sx - x, p.sy - y); if (d <= r + 3 && (!best || p.z < best.z)) best = { type: "node", k: n.k, i: n.i, z: p.z }; });
      if (!best) { let bd = 6; for (const ed of state._edges || []) { const ax = ed.a.sx, ay = ed.a.sy, bx = ed.b.sx, by = ed.b.sy, L2 = (bx - ax) ** 2 + (by - ay) ** 2 || 1, t = Math.max(0, Math.min(1, ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / L2)), d = Math.hypot(ax + t * (bx - ax) - x, ay + t * (by - ay) - y); if (d < bd) { bd = d; best = { type: "edge", k: ed.k, j: ed.j, i: ed.i }; } } }
      state.sel = best; draw(); renderInsp();
    }

    // ---- inspector and comparison ------------------------------------------------------------------------------------------------
    const nameOf = (k, i) => k === 0 ? net.features[i] : k === 3 ? "ProjDura (standardised)" : `H${k}.${i + 1}`;
    const rowsFor = () => entries.map(e => ({ e, ok: !!good(e) }));
    function valOf(e, k, i, which) { const t = good(e)?.r.trace; return !t ? null : k === 0 ? t.scaled_input[i] : t.layers[k - 1][which][i]; }
    function table(head, rows) { const t = el("table"), h = el("tr"); head.forEach(x => h.append(el("th", x))); t.append(h); rows.forEach(r => { const tr = el("tr"); r.forEach((x, c) => tr.append(el("td", x, c ? "mono" : ""))); t.append(tr); }); return t; }
    function renderInsp() {
      insp.replaceChildren(); const s = state.sel; insp.append(el("h4", "Inspector"));
      if (!s) { insp.append(el("div", "Select a neuron or a connection. Values are the saved trained parameters and the numbers produced by the forward pass shown above.", "muted")); return; }
      const sides = rowsFor().filter(x => x.ok);
      if (s.type === "node") {
        const k = s.k, i = s.i; insp.append(el("div", `${STAGES[k]} · neuron ${nameOf(k, i)}`));
        if (k === 0) {
          insp.append(el("div", `Raw descriptor ${net.features[i]}; standardised as (value − ${f5(net.preprocessing.scaler_mean[i])}) ÷ ${f5(net.preprocessing.scaler_scale[i])}.`, "muted"));
          insp.append(table(["Inference", "Raw value", "Standardised input"], sides.map(x => [x.e.label, String(x.e.r.inputs[i].value), f5(valOf(x.e, 0, i))])));
          return;
        }
        const L = net.layers[k - 1], bias = L.bias[i];
        insp.append(el("div", `Bias ${f5(bias)} · activation ${L.activation} · ${L.in} incoming weights (trained, fixed).`, "muted"));
        insp.append(table(["Inference", "Pre-activation", "Post-activation"], sides.map(x => [x.e.label, f5(valOf(x.e, k, i, "pre")), f5(valOf(x.e, k, i, "post"))])));
        const cur = good(side()); if (cur) {
          const rows = L.weights[i].map((w, a) => { const src = valOf(cur, k - 1, a, "post"); return [nameOf(k - 1, a), f5(w), f5(src), f5(w * src)]; });
          const sum = rows.reduce((q, r) => q + Number(r[3]), 0);
          insp.append(el("div", `Contributions for ${cur.label}: Σ weight × source + bias = ${f5(sum + bias)} (recorded pre-activation ${f5(valOf(cur, k, i, "pre"))}; differences are float32 rounding of the printed terms).`, "muted"));
          insp.append(table(["Source", "Weight", "Source activation", "Contribution"], rows));
        }
      } else {
        const L = net.layers[s.k], w = L.weights[s.j][s.i], cur = good(side());
        insp.append(el("div", `Connection ${nameOf(s.k, s.i)} → ${nameOf(s.k + 1, s.j)} · trained weight ${f5(w)} (${w >= 0 ? "positive, cobalt" : "negative, vermilion"}) · target bias ${f5(L.bias[s.j])}`));
        insp.append(table(["Inference", "Source activation", "Contribution (weight × source)"], sides.map(x => { const src = valOf(x.e, s.k, s.i, "post"); return [x.e.label, f5(src), f5(w * src)]; })));
        if (!cur) insp.append(el("div", "No accepted inference to compute a contribution.", "muted"));
      }
    }
    function renderCmp() {
      cmp.replaceChildren(); const both = entries.filter(e => good(e)); if (both.length < 2) { cmp.append(el("div", "Run both an original and a revised prediction to compare activations.", "muted")); return; }
      const [a, b] = both, h = el("div", undefined, "row"); h.append(el("h4", "Compare original and revised activations", "")); const sel = el("select"); sel.setAttribute("aria-label", "Layer to compare");
      ["Standardised inputs", "Hidden layer 1", "Hidden layer 2", "Output"].forEach((n, k) => sel.append(new Option(n, k))); sel.value = String(state.cmpLayer);
      sel.addEventListener("change", () => { state.cmpLayer = Number(sel.value); renderCmp(); }, sig); h.append(sel); cmp.append(h);
      const k = state.cmpLayer, n = lay.sizes[k]; const rows = Array.from({ length: n }, (_, i) => { const p = valOf(a, k, i, "post"), q = valOf(b, k, i, "post"); return { i, p, q, d: q - p }; });
      const mx = Math.max(1e-9, ...rows.map(r => Math.abs(r.d)));
      const t = el("table"), hr = el("tr"); ["Neuron", a.label, b.label, "Difference", ""].forEach(x => hr.append(el("th", x))); t.append(hr);
      rows.forEach(r => { const tr = el("tr"); tr.append(el("td", nameOf(k, r.i)), el("td", f5(r.p), "mono"), el("td", f5(r.q), "mono"), el("td", f5(r.d), "mono")); const bw = el("td"), bar = el("span"); bar.style.cssText = `display:inline-block;height:8px;width:${Math.round(60 * Math.abs(r.d) / mx)}px;background:${r.d >= 0 ? COBALT : VERM}`; bw.append(bar); tr.append(bw); t.append(tr); });
      cmp.append(t, el("div", rows.every(r => r.d === 0) ? "Every activation is identical: the two inferences have the same descriptor set." : "Difference = revised − original, post-activation. These are the actual forward-pass values of the two accepted inferences.", "muted"));
    }
    function describe() {
      const e = good(side()); stepLabel.textContent = e ? `Forward pass of the ${e.label.toLowerCase()} inference (request ${e.r.request_id}) — showing: ${STAGES[state.step]}` : "";
      const why = entries.map(x => ({ x, p: traceProblem(x.r, net) })).find(q => q.x.key === state.side)?.p; msg.hidden = !why; msg.textContent = why || "";
    }
    function rebuild() { describe(); renderInsp(); renderCmp(); schedule(); }
    resize(); rebuild();
    return {
      dispose() { stopPlay(); ac.abort(); ro.disconnect(); if (raf) cancelAnimationFrame(raf); root.remove(); stats.active--; stats.disposed++; },
      state,
      projected: () => lay.nodes.map((n, q) => ({ k: n.k, i: n.i, ...proj[q] })), edgeScreen: () => (state._edges || []).map(e => ({ k: e.k, j: e.j, i: e.i, ax: e.a.sx, ay: e.a.sy, bx: e.b.sx, by: e.b.sy })),
    };
  }
  window.PMINetViz = { mount, traceProblem, stats };
})();
