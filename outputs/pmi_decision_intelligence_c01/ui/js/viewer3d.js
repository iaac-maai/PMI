/* Shared read-only 3D viewer over the ACTUAL IFC meshes returned by the construction engine (same data as Construction Intelligence).
   Used by the Project Lifecycle and Client workspaces. It draws; it never generates data, dates or progress. */
(() => {
  "use strict";
  const COBALT = "#173CCB", VERM = "#EF382D", POWDER = "#C8D6FF", SOFT = "#FFC6BF", INK = "#0E1A4D", PURPLE = "#8B74A5";
  const CLASS_COLORS = [COBALT, VERM, "#5B7BE8", "#B3261E", "#7F96DB", "#E8806F", "#3A4A8C", "#9AA8D6"];
  const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);

  function elementStatus(m, gid, stage) {
    const tl = m.gen.sequence.element_timeline?.[gid];
    if (!tl || stage === 0) return "upcoming";
    const k = stage - 1;
    if (tl.last_layer < k) return "done";
    if (m.actLayers[gid]?.has(k)) return "active";
    if (tl.first_layer < k) return "waiting";
    return "upcoming";
  }
  const STATUS_COLOR = { done: COBALT, active: VERM, waiting: SOFT, upcoming: POWDER };
  const DIFF_COLOR = { added: VERM, modified: PURPLE, removed: INK, unchanged: POWDER };

  /** Storeys ordered by the lowest mesh z of their elements (derived from the real geometry). */
  function storeyOrder(m) {
    const z = {};
    for (const e of m.gen.elements) {
      const mesh = m.meshes[e.global_id]; if (!mesh || !e.storey_name) continue;
      for (const v of mesh.vertices) z[e.storey_name] = Math.min(z[e.storey_name] ?? Infinity, v[2]);
    }
    return Object.keys(z).sort((a, b) => z[a] - z[b]);
  }

  /** Added / modified / removed by IFC GlobalId between two generated models (deterministic; the Model Intelligence comparison remains the authority). */
  function diffModels(base, rev) {
    const geo = (m, id) => { const k = m.meshes[id]; return k ? k.vertices.map(v => v.map(c => Math.round(c * 1000))).join(";") : ""; };
    const sigOf = (m, e) => JSON.stringify([e.ifc_class, e.storey_name, geo(m, e.global_id)]);
    const b = new Map(base.gen.elements.map(e => [e.global_id, e])), r = new Map(rev.gen.elements.map(e => [e.global_id, e]));
    const baseline = new Map(), revised = new Map();
    for (const [id, e] of b) { if (!r.has(id)) baseline.set(id, "removed"); else if (sigOf(base, e) !== sigOf(rev, r.get(id))) { baseline.set(id, "modified"); revised.set(id, "modified"); } else { baseline.set(id, "unchanged"); revised.set(id, "unchanged"); } }
    for (const id of r.keys()) if (!b.has(id)) revised.set(id, "added");
    return { baseline, revised, counts: { added: [...revised.values()].filter(v => v === "added").length, removed: [...baseline.values()].filter(v => v === "removed").length, modified: [...revised.values()].filter(v => v === "modified").length } };
  }

  function create(host, opts = {}) {
    const state = { m: null, mode: { kind: "complete", step: 0 }, picks: [], drawN: 0, userMoved: false };
    let alive = true, hovered = null, pressed = null;
    const ac = new AbortController();
    const view = document.createElement("div"); view.className = "v3d-canvas"; host.append(view);
    const empty = msg => { if (view.data && window.Plotly) Plotly.purge(view); view.innerHTML = `<div class="empty"><div><b>${esc(msg[0])}</b>${esc(msg[1] || "")}</div></div>`; };
    empty(["No model loaded", "Compare two IFC models first."]);

    function colorFor(e, mode, m) {
      const gid = e.global_id;
      switch (mode.kind) {
        case "sequence": { const st = elementStatus(m, gid, mode.step); return { color: STATUS_COLOR[st], opacity: st === "upcoming" ? 0.35 : 1, st }; }
        case "class": { const c = [...new Set(m.gen.elements.map(x => x.ifc_class))].sort(); return { color: CLASS_COLORS[c.indexOf(e.ifc_class) % CLASS_COLORS.length], opacity: 1 }; }
        case "storey": { const s = storeyOrder(m); return { color: CLASS_COLORS[Math.max(0, s.indexOf(e.storey_name)) % CLASS_COLORS.length], opacity: 1 }; }
        case "diff": { const d = mode.diff?.get(gid) || "unchanged"; return { color: DIFF_COLOR[d], opacity: d === "unchanged" ? 0.55 : d === "removed" ? 0.7 : 1, d }; }
        default: return { color: COBALT, opacity: 0.9 };
      }
    }

    async function draw(refit = false) {
      const m = state.m, n = ++state.drawN;
      if (!alive) return;
      if (!m) return empty(["No model loaded", "Compare two IFC models first."]);
      const mode = state.mode, set = mode.highlight, iso = mode.isolateStorey, traces = [];
      for (const e of m.gen.elements) {
        const mesh = m.meshes[e.global_id]; if (!mesh) continue;
        if (iso && e.storey_name !== iso) continue;
        const c = colorFor(e, mode, m);
        if (mode.hideUpcoming && c.st === "upcoming") continue;
        if (mode.kind === "diff" && mode.onlyChanged && (c.d === "unchanged")) continue;
        const dim = set && !set.has(e.global_id), selected = mode.selected === e.global_id;
        traces.push({ type: "mesh3d", color: selected ? INK : c.color, opacity: selected ? 1 : dim ? 0.12 : c.opacity, flatshading: true, meta: e.global_id,
          x: mesh.vertices.map(v => v[0]), y: mesh.vertices.map(v => v[1]), z: mesh.vertices.map(v => v[2]), i: mesh.faces.map(f => f[0]), j: mesh.faces.map(f => f[1]), k: mesh.faces.map(f => f[2]),
          hovertemplate: `${esc(e.short_id)} · ${esc(e.ifc_class)}${e.storey_name ? " · " + esc(e.storey_name) : ""}<extra></extra>` });
      }
      if (!traces.length) return empty(["No visible elements", "Review the filters."]);
      if (!view.data) view.replaceChildren();
      const cam = { eye: { x: 1.5, y: -1.6, z: 0.95 }, center: { x: 0, y: 0, z: -0.1 }, up: { x: 0, y: 0, z: 1 } };
      try { await Plotly.react(view, traces, { showlegend: false, margin: { l: 0, r: 0, b: 0, t: 0 }, paper_bgcolor: "#F1F2F8",
        scene: { aspectmode: "data", bgcolor: "#F1F2F8", camera: cam, xaxis: { visible: false }, yaxis: { visible: false }, zaxis: { visible: false } },
        uirevision: refit ? String(Math.random()) : (m.gen.binding.model_sha256 + (iso || "")) }, { responsive: true, scrollZoom: true, displaylogo: false }); } catch (err) { if (alive) throw err; return; }
      if (n !== state.drawN || !alive) return;
      for (const ev of ["plotly_hover", "plotly_unhover"]) view.removeAllListeners?.(ev);
      view.on("plotly_hover", e => { hovered = view.data[e.points?.[0]?.curveNumber]?.meta; });
      view.on("plotly_unhover", () => { hovered = null; });
    }
    // physical pointer picking (Plotly mesh3d click events are unreliable): press + release at nearly the same spot on a hovered mesh
    view.addEventListener("pointerdown", e => { pressed = e.button === 0 && hovered && !e.target.closest(".modebar") ? { x: e.clientX, y: e.clientY, gid: hovered } : null; }, { capture: true, signal: ac.signal });
    view.addEventListener("pointerup", e => {
      if (pressed && Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y) < 4) { const g = pressed.gid; requestAnimationFrame(() => opts.onPick?.(g)); }
      pressed = null;
    }, { capture: true, signal: ac.signal });
    const ro = new ResizeObserver(() => { if (view.data && window.Plotly && alive) Plotly.Plots.resize(view); }); ro.observe(host);

    return {
      setModel(m) { state.m = m; return draw(true); },
      setMode(mode, refit = false) { state.mode = mode; return draw(refit); },
      fit() { return draw(true); }, el: view, model: () => state.m,
      isDrawn: () => !!view.data, traceCount: () => view.data?.length || 0,
      dispose() { alive = false; ac.abort(); ro.disconnect(); try { if (view.data && window.Plotly) Plotly.purge(view); } catch {} view.remove(); },
    };
  }
  window.PMIViewer3D = { create, diffModels, storeyOrder, elementStatus, colors: { STATUS: STATUS_COLOR, DIFF: DIFF_COLOR } };
})();
