/* 03 Construction Intelligence. The phases, WBS, activities, dependencies and sequence shown here are OUTPUTS of the
   autonomous generation engine (POST /api/v1/construction/generate), computed from the uploaded model's own IFC data.
   Nothing here is a predefined list. The sequence is untimed: stages are dependency layers, never calendar time.
   The 3D geometry is the uploaded model's own mesh. State is keyed by the model SHA-256; any project change clears it. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const P = window.PMI;
  const C = { done: "#173CCB", active: "#EF382D", waiting: "#FFC6BF", upcoming: "#C8D6FF", selected: "#0E1A4D" };
  const LIMIT = 12 * 1024 * 1024;
  const viewer = $("cn-viewer");
  const EMPTY = '<div class="empty"><div><b>No construction sequence yet</b>Generate construction phases to see the uploaded building appear in its generated order.</div></div>';
  const S = { models: { original: null, revised: null }, side: "original", sel: null, stage: 0, pane: "inspect", cmp: null, files: null, busy: false, timer: null, expanded: new Set(), drawN: 0 };

  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const status = (t, err = false) => { $("cn-status").textContent = t; $("cn-status").classList.toggle("error", err); };
  const cur = () => S.models[S.side];
  const label = s => String(s ?? "").replaceAll("_", " ");

  // legend
  $("cn-legend").replaceChildren(...[[C.done, "Completed"], [C.active, "Active at this stage"], [C.waiting, "Started, waiting"], [C.upcoming, "Upcoming"], [C.selected, "Selected element"]].map(([c, t]) => {
    const s = el("span"); const i = el("i", "", "swatch"); i.style.setProperty("--sw", c); s.append(i, t); return s;
  }), Object.assign(el("span", "Dim = outside the selected phase / group"), { style: "text-transform:none;letter-spacing:0;font-weight:400" }));

  /* ---------------- indexing one generation ---------------- */
  function index(ctx, payload) {
    const gen = payload.generation, m = { ctx, gen, meshes: payload.meshes || {}, assign: {}, act: {}, phase: {}, node: {}, el: {}, layerOf: {}, actLayers: {}, children: {} };
    for (const a of payload.element_assignments || []) m.assign[a.global_id] = a;
    for (const e of gen.elements) m.el[e.global_id] = e;
    for (const p of gen.phases) m.phase[p.id] = p;
    for (const n of gen.wbs.nodes) { m.node[n.id] = n; (m.children[n.parent_id ?? "root"] ||= []).push(n.id); }
    gen.sequence.layers.forEach(l => { for (const id of l.activity_ids) m.layerOf[id] = l.index; });
    for (const a of gen.activities) {
      m.act[a.id] = a;
      for (const g of a.element_ids) (m.actLayers[g] ||= new Set()).add(m.layerOf[a.id]);
    }
    m.N = gen.sequence.layers.length;
    m.edgesBy = { in: {}, out: {} };
    for (const e of gen.dependencies.edges) { (m.edgesBy.out[e.predecessor] ||= []).push(e); (m.edgesBy.in[e.successor] ||= []).push(e); }
    return m;
  }

  /* ---------------- status of an element at a stage ---------------- */
  function elementStatus(m, gid, stage) {
    const tl = m.gen.sequence.element_timeline?.[gid];
    if (!tl || stage === 0) return "upcoming";
    const k = stage - 1;
    if (tl.last_layer < k) return "done";
    if (m.actLayers[gid]?.has(k)) return "active";
    if (tl.first_layer < k) return "waiting";
    return "upcoming";
  }
  function selectedSet(m) {
    const s = S.sel; if (!s) return null;
    if (s.kind === "element") return new Set([s.id]);
    if (s.kind === "phase") return new Set(m.phase[s.id]?.element_ids || []);
    if (s.kind === "node") return new Set(m.node[s.id]?.element_ids || []);
    if (s.kind === "activity") return new Set(m.act[s.id]?.element_ids || []);
    return null;
  }

  /* ---------------- 3D ---------------- */
  function framing(traces) {
    const axes = ["x", "y", "z"];
    const b = axes.map(a => { let lo = Infinity, hi = -Infinity; for (const t of traces) for (const v of t[a]) { lo = Math.min(lo, v); hi = Math.max(hi, v); } return traces.length ? [lo, hi] : [-.5, .5]; });
    const sp = b.map(([lo, hi]) => hi - lo), tot = Math.max(...sp) || 1;
    const aspectratio = Object.fromEntries(axes.map((a, i) => [a, Math.max(.015, sp[i] / tot)]));
    const sc = Math.min(1.2, Math.max(.85, viewer.clientHeight / (viewer.clientWidth || 1) + .4));
    const camera = { eye: { x: .74 * sc, y: -.74 * sc, z: .56 * sc }, center: { x: 0, y: 0, z: 0 }, up: { x: 0, y: 0, z: 1 } };
    const ranges = Object.fromEntries(axes.map((a, i) => { const [lo, hi] = b[i], pad = Math.max(tot * .012, sp[i] * .06); return [a, { range: [lo - pad, hi + pad], visible: false }]; }));
    return { aspectratio, camera, ranges };
  }

  function traces(m) {
    const out = [], set = selectedSet(m), hide = $("cn-hide-upcoming").checked;
    for (const e of m.gen.elements) {
      const mesh = m.meshes[e.global_id]; if (!mesh) continue;
      const st = elementStatus(m, e.global_id, S.stage);
      if (hide && st === "upcoming") continue;
      const isSel = S.sel?.kind === "element" && S.sel.id === e.global_id;
      const color = isSel ? C.selected : { done: C.done, active: C.active, waiting: C.waiting, upcoming: C.upcoming }[st];
      const dim = set && !set.has(e.global_id);
      const opacity = dim ? .18 : st === "upcoming" ? .55 : 1;
      out.push({ type: "mesh3d", color, opacity, x: mesh.vertices.map(v => v[0]), y: mesh.vertices.map(v => v[1]), z: mesh.vertices.map(v => v[2]),
        i: mesh.faces.map(f => f[0]), j: mesh.faces.map(f => f[1]), k: mesh.faces.map(f => f[2]), flatshading: true, meta: e.global_id,
        hovertemplate: `${e.short_id} · ${e.ifc_class}<br>${label(st)}<extra></extra>` });
    }
    return out;
  }

  async function draw(refit = false) {
    const m = cur(); if (!m) return;
    const n = ++S.drawN, tr = traces(m);
    if (!tr.length) { Plotly.purge(viewer); viewer.innerHTML = '<div class="empty"><div><b>Nothing to show at this stage</b>Uncheck “Hide upcoming” or move the sequence.</div></div>'; return; }
    if (!viewer.data) viewer.replaceChildren();
    const { aspectratio, camera, ranges } = framing(traces(m).length ? tr : []);
    await Plotly.react(viewer, tr, { showlegend: false, margin: { l: 0, r: 0, b: 0, t: 0 }, paper_bgcolor: "#F1F2F8",
      scene: { aspectmode: "manual", aspectratio, bgcolor: "#F1F2F8", camera, xaxis: ranges.x, yaxis: ranges.y, zaxis: ranges.z },
      uirevision: refit ? String(Math.random()) : m.gen.binding.model_sha256 }, { responsive: true, scrollZoom: true, displaylogo: false });
    if (n !== S.drawN) return;
    let hovered = null, pressed = null;
    for (const ev of ["plotly_click", "plotly_hover", "plotly_unhover"]) viewer.removeAllListeners(ev);
    viewer.on("plotly_hover", e => { hovered = viewer.data[e.points?.[0]?.curveNumber]?.meta; });
    viewer.on("plotly_unhover", () => { hovered = null; });
    viewer.on("plotly_click", e => { const g = viewer.data[e.points?.[0]?.curveNumber]?.meta; if (g) select({ kind: "element", id: g }); });
    S.pointer?.abort(); S.pointer = new AbortController();
    const cap = { capture: true, signal: S.pointer.signal };
    viewer.addEventListener("pointerdown", e => { pressed = e.button === 0 && hovered && !e.target.closest(".modebar") ? { x: e.clientX, y: e.clientY, gid: hovered } : null; }, cap);
    viewer.addEventListener("pointerup", e => {
      if (pressed && Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y) < 4) { const g = pressed.gid; requestAnimationFrame(() => { if (n === S.drawN && !(S.sel?.kind === "element" && S.sel.id === g)) select({ kind: "element", id: g }); }); }
      pressed = null;
    }, cap);
  }

  /* ---------------- selection ---------------- */
  function select(sel, fromStore = false) {
    S.sel = sel;
    if (sel?.kind === "element" && !fromStore) P.set({ selectedGid: sel.id }, "construction-selection");
    renderTree(); renderStrip(); renderPane(); draw().catch(e => status(e.message, true));
  }

  /* ---------------- tree (WBS) ---------------- */
  function renderTree() {
    const m = cur(), body = $("cn-tree-body");
    if (!m) { body.innerHTML = '<p class="muted" style="padding:10px">The generated phase hierarchy appears here.</p>'; return; }
    const nodes = m.gen.wbs.nodes;
    const actUnder = {};
    const hasActNodes = nodes.some(n => n.level === "activity");
    if (!hasActNodes) for (const a of m.gen.activities) (actUnder[a.work_package_id] ||= []).push(a);
    const rootIds = (m.children.root || nodes.filter(n => !n.parent_id).map(n => n.id));
    const ul = el("ul"); ul.setAttribute("role", "group");
    const build = (id, depth) => {
      const n = m.node[id], li = el("li"); li.setAttribute("role", "treeitem");
      const kids = (m.children[id] || []).slice(); const acts = actUnder[id] || [];
      const open = S.expanded.has(id) || depth < 2 && !S.collapsed?.has(id);
      const row = el("button", undefined, "row"); row.type = "button"; row.setAttribute("aria-selected", String(S.sel?.kind === "node" && S.sel.id === id));
      row.append(el("span", kids.length || acts.length ? (open ? "▾" : "▸") : "", "tog"), el("span", n.level === "work_package" ? "WP" : n.level === "element_group" ? "GRP" : n.level === "phase" ? "PH" : n.level === "zone" ? "ZN" : n.level === "activity" ? "ACT" : "PRJ", "lvl"),
        el("span", `${n.code ? n.code + " " : ""}${n.name}`, "nm"));
      if (n.grouping && n.grouping !== "rule") row.append(el("span", "review", "flag"));
      row.append(el("span", String(n.element_ids?.length ?? ""), "ct"));
      row.title = n.rationale || "";
      row.onclick = ev => {
        if ((kids.length || acts.length) && ev.target.classList.contains("tog")) { (S.collapsed ||= new Set()); if (open) { S.expanded.delete(id); S.collapsed.add(id); } else { S.collapsed.delete(id); S.expanded.add(id); } renderTree(); return; }
        if (n.level === "activity") select({ kind: "activity", id }); else if (n.level === "phase") select({ kind: "phase", id: n.phase_id || id }); else select({ kind: "node", id });
        if (kids.length || acts.length) { S.expanded.add(id); S.collapsed?.delete(id); }
      };
      li.append(row);
      if (open && (kids.length || acts.length)) {
        const sub = el("ul");
        for (const k of kids) sub.append(build(k, depth + 1));
        for (const a of acts) { const l2 = el("li"); const r2 = el("button", undefined, "row"); r2.type = "button"; r2.setAttribute("aria-selected", String(S.sel?.kind === "activity" && S.sel.id === a.id));
          r2.append(el("span", "", "tog"), el("span", "ACT", "lvl"), el("span", `${a.type} · ${a.name}`, "nm")); r2.onclick = () => select({ kind: "activity", id: a.id }); l2.append(r2); sub.append(l2); }
        li.append(sub);
      }
      return li;
    };
    for (const r of rootIds) ul.append(build(r, 0));
    body.replaceChildren(ul);
  }

  /* ---------------- phase strip over dependency layers ---------------- */
  function renderStrip() {
    const m = cur(), box = $("cn-strip"); box.replaceChildren();
    if (!m) return;
    const N = Math.max(1, m.N);
    for (const sp of m.gen.sequence.phase_spans || []) {
      const p = m.phase[sp.phase_id]; if (!p) continue;
      const row = el("button", undefined, "sp-row"); row.type = "button"; row.setAttribute("aria-selected", String(S.sel?.kind === "phase" && S.sel.id === p.id));
      const track = el("span", undefined, "track"), span = el("i", undefined, "span");
      span.style.left = (sp.first_layer / N * 100) + "%"; span.style.width = Math.max(1.5, (sp.last_layer - sp.first_layer + 1) / N * 100) + "%";
      track.append(span);
      if (S.stage > 0) { const now = el("i", undefined, "now"); now.style.left = ((S.stage - 1 + .5) / N * 100) + "%"; track.append(now); }
      row.append(el("span", p.name, "lab"), track); row.title = `${p.name}: dependency layers ${sp.first_layer + 1}–${sp.last_layer + 1} (not calendar time)`;
      row.onclick = () => select({ kind: "phase", id: p.id });
      box.append(row);
    }
  }

  /* ---------------- right rail panes ---------------- */
  function chip(text, cls) { return el("span", text, "chip " + cls); }
  const ids = (m, list) => (list || []).map(i => m.phase[i]?.name || m.act[i]?.name || i);

  function inspectPane(m, box) {
    const s = S.sel;
    if (!s) {
      box.append(el("h3", m.gen.model.name), el("p", `${m.gen.elements.length} supported element(s) · ${m.gen.phases.length} generated phase(s) · ${m.gen.activities.length} activities · ${m.gen.dependencies.edges.length} dependencies · ${m.N} dependency layers`, "muted"));
      box.append(el("h4", "How these were generated"), el("p", `Phases, groupings, activities and edges were derived from this model's own elevations, element classes, contacts and the rule library ${m.gen.binding.rule_library_version}. Select a phase, element or activity for its rationale and evidence.`));
      if (m.gen.unsupported.length) { box.append(el("h4", `Outside scope (${m.gen.unsupported.length})`)); const u = el("ul", undefined, "plain"); for (const x of m.gen.unsupported) u.append(el("li", `${x.name || x.global_id} · ${x.ifc_class} — ${x.reason}`)); box.append(u); }
      return;
    }
    if (s.kind === "phase") {
      const p = m.phase[s.id]; if (!p) return;
      box.append(el("h3", p.name), el("p", `${label(p.category)} · ${p.element_ids.length} element(s)${p.zone ? " · zone " + p.zone : ""}`, "muted"));
      box.append(chip(label(p.qualification_status), "pending"));
      box.append(el("h4", "Purpose"), el("p", p.purpose));
      box.append(el("h4", "Why this phase exists"), el("p", p.rationale));
      for (const [t, list] of [["Evidence", p.evidence], ["Assumptions", p.assumptions]]) if (list?.length) { box.append(el("h4", t)); const u = el("ul", undefined, "plain"); list.forEach(x => u.append(el("li", x))); box.append(u); }
      const mutual = (p.predecessors || []).filter(x => (p.successors || []).includes(x));
      const preds = (p.predecessors || []).filter(x => !mutual.includes(x)), succs = (p.successors || []).filter(x => !mutual.includes(x));
      box.append(el("h4", "Order"), el("p", `Waits for: ${ids(m, preds).join(", ") || "none"}`), el("p", `Enables: ${ids(m, succs).join(", ") || "none"}`));
      if (mutual.length) box.append(el("p", `Interlocked with: ${ids(m, mutual).join(", ")} (activities of both phases depend on each other, for example retention and striking order; the activity graph itself stays acyclic).`, "muted"));
      box.append(el("h4", "Storeys declared"), el("p", (p.storeys || []).join(", ") || "none", "muted"));
      return;
    }
    if (s.kind === "node") {
      const n = m.node[s.id]; if (!n) return;
      box.append(el("h3", n.name), el("p", `${label(n.level)}${n.code ? " · " + n.code : ""}`, "muted"));
      if (n.grouping !== "rule") box.append(chip("Proposed grouping, requires engineering review", "pending"));
      box.append(el("h4", "Grouping rationale"), el("p", n.rationale || "—"), el("h4", "Elements"), el("p", (n.element_ids || []).map(g => m.el[g]?.short_id || g).join(", ") || "—"));
      return;
    }
    if (s.kind === "activity") {
      const a = m.act[s.id]; if (!a) return;
      box.append(el("h3", a.name), el("p", `${a.type} · layer ${(m.layerOf[a.id] ?? 0) + 1} · phase ${m.phase[a.phase_id]?.name || "—"}`, "muted"), chip("Untimed preview · not schedulable", "pending"));
      box.append(el("h4", "Elements"), el("p", a.element_ids.map(g => m.el[g]?.short_id || g).join(", ")));
      if (a.quantity) box.append(el("h4", "Quantity"), el("p", `${a.quantity.value ?? "—"} ${a.quantity.unit ?? ""} · ${label(a.quantity.basis)} · ${label(a.quantity.classification)}`));
      box.append(el("h4", "Why this activity"), el("p", a.rationale), el("p", `Rule ${a.source_rule}`, "muted"));
      box.append(el("h4", "Required resources"), el("p", (a.required_resources || []).map(r => `${r.category} (${label(r.status)})`).join(", ") || "none declared"));
      box.append(el("h4", "Required engineering inputs"));
      const u = el("ul", undefined, "plain"); (a.required_inputs || []).forEach(i => u.append(el("li", `${i.code}: ${label(i.status)} — ${i.description || ""}`))); box.append(u);
      depList(m, a.id, box);
      return;
    }
    if (s.kind === "element") {
      const e = m.el[s.id], asg = m.assign[s.id]; if (!e) return;
      box.append(el("h3", `${e.short_id} · ${e.ifc_class}`), el("p", e.global_id, "mono muted"));
      const q = e.quantities || {};
      box.append(el("p", `Level ${e.storey_name || "—"} · z ${e.z_base_m?.toFixed(2)}–${e.z_top_m?.toFixed(2)} m · ${e.material?.names?.join(", ") || "material not stated"}`, "muted"));
      box.append(el("p", `Geometry-derived volume ${q.volume_m3_geometry ?? "—"} m³ (preview, not an engineering quantity)`));
      box.append(el("h4", "Generated phase"), el("p", ids(m, asg?.phase_ids).join(", ") || "—"));
      const tl = asg?.timeline; if (tl) box.append(el("p", `Dependency layers ${tl.first_layer + 1}–${tl.last_layer + 1}; cast at layer ${(tl.cast_layer ?? 0) + 1}`, "muted"));
      box.append(el("h4", `Activities (${asg?.activity_ids?.length || 0})`));
      for (const id of asg?.activity_ids || []) { const a = m.act[id]; const b = el("button", `${a.type} · layer ${(m.layerOf[id] ?? 0) + 1}`, "act-row"); b.type = "button"; b.style.gridTemplateColumns = "1fr"; b.onclick = () => select({ kind: "activity", id }); box.append(b); }
      const sc = m.gen.support_candidates.filter(c => c.supporting === e.global_id || c.supported === e.global_id);
      if (sc.length) { box.append(el("h4", "Physical support candidates")); const u = el("ul", undefined, "plain"); for (const c of sc) u.append(el("li", `${m.el[c.supporting]?.short_id} supports ${m.el[c.supported]?.short_id} — geometric contact, not verified structural support`)); box.append(u); }
      if (P.state.loaded?.kind === "s4" && m.gen.binding.engineering_evidence_bound) { const go = el("button", "Open engineering evidence →", "btn primary"); go.type = "button"; go.onclick = () => { P.set({ selectedGid: e.global_id }, "to-engineering"); window.PMIShell.show("eng"); }; box.append(Object.assign(el("div"), { style: "margin-top:10px" }), go); }
      else box.append(el("p", "Engineering evidence unavailable for this model: only geometry-derived previews exist.", "notice info"));
    }
  }

  function depList(m, id, box) {
    const edges = [...(m.edgesBy.in[id] || []).map(e => ["after", e, e.predecessor]), ...(m.edgesBy.out[id] || []).map(e => ["before", e, e.successor])];
    box.append(el("h4", `Dependencies (${edges.length})`));
    for (const [dir, e, other] of edges) {
      const b = el("button", undefined, "act-row"); b.type = "button"; b.style.gridTemplateColumns = "1fr auto";
      const a = m.act[other]; b.append(el("span", `${dir === "after" ? "waits for" : "enables"} ${a?.type} · ${m.el[a?.element_ids?.[0]]?.short_id || ""}  (${label(e.kind)})`), el("span", e.status === "engineering_confirmed" ? "confirmed" : "candidate", "ly"));
      b.title = `${e.rule_id}: ${e.rationale}`; b.onclick = () => select({ kind: "activity", id: other }); box.append(b);
    }
  }

  function actsPane(m, box) {
    const set = selectedSet(m);
    let list = m.gen.activities.filter(a => !set || a.element_ids.some(g => set.has(g)));
    box.append(el("p", `${list.length} of ${m.gen.activities.length} generated activities${set ? " (filtered by selection)" : ""}. Layer = dependency depth, not time.`, "muted"));
    for (const a of list.slice(0, 500)) {
      const b = el("button", undefined, "act-row"); b.type = "button"; b.setAttribute("aria-selected", String(S.sel?.kind === "activity" && S.sel.id === a.id));
      b.append(el("span", a.type, "ty"), el("span", `${a.name}`), el("span", `L${(m.layerOf[a.id] ?? 0) + 1}`, "ly")); b.onclick = () => select({ kind: "activity", id: a.id }); box.append(b);
    }
  }

  function graphPane(m, box) {
    const layers = m.gen.sequence.layers, colW = 74, rowH = 24, pad = 12;
    const maxRows = Math.max(...layers.map(l => l.activity_ids.length), 1);
    const W = layers.length * colW + pad * 2, H = maxRows * rowH + pad * 2 + 14, pos = {};
    layers.forEach((l, i) => l.activity_ids.forEach((id, r) => { pos[id] = { x: pad + i * colW, y: pad + 14 + r * rowH }; }));
    const sel = S.sel, hi = new Set();
    if (sel?.kind === "activity") { hi.add(sel.id); (m.edgesBy.in[sel.id] || []).forEach(e => hi.add(e.predecessor)); (m.edgesBy.out[sel.id] || []).forEach(e => hi.add(e.successor)); }
    const setSel = selectedSet(m);
    const wrap = el("div"); wrap.id = "cn-graph-wrap";
    const key = el("div", undefined, "edge-key"); key.innerHTML = '<span><b style="color:var(--cobalt)">━</b> engineering-confirmed</span><span><b style="color:var(--ink-3)">┅</b> rule-derived candidate</span><span><b style="color:var(--vermilion)">━</b> selected</span><span>columns = dependency layers (not time)</span>';
    let svg = `<svg width="${W}" height="${H}" role="img" aria-label="Dependency graph of generated activities">`;
    layers.forEach((l, i) => { svg += `<text x="${pad + i * colW}" y="10">L${i + 1}</text>`; });
    for (const e of m.gen.dependencies.edges) {
      const a = pos[e.predecessor], b = pos[e.successor]; if (!a || !b) continue;
      const on = sel?.kind === "activity" && (e.predecessor === sel.id || e.successor === sel.id);
      svg += `<path class="ge ${e.status === "engineering_confirmed" ? "conf" : "cand"}${on ? " on" : ""}" d="M${a.x + 62},${a.y + 9} C${a.x + 70},${a.y + 9} ${b.x - 8},${b.y + 9} ${b.x},${b.y + 9}"/>`;
    }
    const typeColor = { FORM: "#C8D6FF", REBAR: "#C8D6FF", POUR: "#173CCB", CURE: "#FFC6BF", RELEASE: "#FFC6BF", STRIP: "#FAF9F5", INSPECT: "#FAF9F5", JOINT_PREP: "#FAF9F5", JOINT_INSPECT: "#FAF9F5", TEMP_SUPPORT: "#C8D6FF", TEMP_SUPPORT_REMOVE: "#FAF9F5" };
    for (const a of m.gen.activities) {
      const p = pos[a.id]; if (!p) continue;
      const dim = setSel && !a.element_ids.some(g => setSel.has(g));
      svg += `<g class="gn${hi.has(a.id) ? " on" : ""}" data-id="${a.id}" opacity="${dim ? .25 : 1}" tabindex="0" role="button" aria-label="${a.type} ${m.el[a.element_ids[0]]?.short_id || ""}"><rect x="${p.x}" y="${p.y}" width="62" height="18" fill="${typeColor[a.type] || "#FAF9F5"}"/><text x="${p.x + 3}" y="${p.y + 12}" fill="${a.type === "POUR" ? "#FAF9F5" : "#0E1A4D"}" style="${a.type === "POUR" ? "fill:#FAF9F5" : ""}">${a.type.slice(0, 9)} ${(m.el[a.element_ids[0]]?.short_id || "").slice(0, 5)}</text></g>`;
    }
    svg += "</svg>";
    wrap.innerHTML = svg;
    box.append(key, wrap);
    wrap.querySelectorAll(".gn").forEach(g => { const f = () => select({ kind: "activity", id: g.dataset.id }); g.addEventListener("click", f); g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); f(); } }); });
  }

  function readyPane(m, box) {
    const r = m.gen.readiness, b = m.gen.binding;
    box.append(el("h3", "Engineering readiness"), chip("Timed schedule: blocked", "blocked"));
    box.append(el("p", b.engineering_evidence_bound ? `Registered ${b.project.toUpperCase()} ${b.revision}: engineering evidence is bound (status ${label(r.engineering_binding?.engineering_status)}). All values remain hypothetical and pending approval.` : "No qualified engineering evidence is attached to this model. Quantities shown are geometry-derived previews.", b.engineering_evidence_bound ? "" : "notice info"));
    const gen = el("button", "Generate Timed Schedule", "btn primary"); gen.type = "button"; gen.disabled = true; gen.title = r.timed_schedule_blocked_reasons.join(" "); gen.style.margin = "8px 0";
    box.append(gen);
    box.append(el("h4", "Why timed scheduling is blocked")); const u = el("ul", undefined, "plain"); r.timed_schedule_blocked_reasons.forEach(t => u.append(el("li", t))); box.append(u);
    box.append(el("h4", `Missing inputs (${r.missing_inputs.length} kinds)`));
    const t = el("table"); t.innerHTML = "<thead><tr><th>Input</th><th>Needed by</th></tr></thead>"; const tb = el("tbody");
    for (const x of r.missing_inputs) { const tr = el("tr"); tr.append(Object.assign(el("td", x.code, "mono"), { title: x.description }), el("td", `${x.activities} activities · ${x.activity_types.join(", ")}`)); tb.append(tr); }
    t.append(tb); box.append(t);
    box.append(el("h4", "Dependency confidence"), el("p", Object.entries(r.dependency_status_counts || {}).map(([k, v]) => `${v} ${label(k)}`).join(" · ") || "—"));
    box.append(el("p", `${m.gen.unresolved_relationships.length} contact relationship(s) stay unresolved: contact without a verified support direction creates no ordering edge.`, "muted"));
    if (b.engineering_evidence_bound) box.append(el("p", "The production dependency graph and the isolated correction candidate are described in Engineering Intelligence; the candidate is neither promoted nor independently accepted.", "notice info"));
  }

  function cmpPane(m, box) {
    if (!S.cmp) { box.append(el("p", S.models.revised ? "No comparison available." : "Generate with an original and a revised model to compare their construction intelligence.", "muted")); return; }
    const d = S.cmp;
    box.append(el("h3", "Construction intelligence: original → revised"));
    const sm = d.summary;
    if (sm) {
      if (Array.isArray(sm)) { const u = el("ul", undefined, "plain"); sm.forEach(x => u.append(el("li", typeof x === "string" ? x : JSON.stringify(x)))); box.append(u); }
      else for (const [k, v] of Object.entries(sm)) box.append(el("p", `${label(k)}: ${typeof v === "object" ? JSON.stringify(v) : v}`));
    }
    for (const [k, v] of Object.entries(d)) {
      if (k === "summary") continue;
      const n = Array.isArray(v) ? v.length : v && typeof v === "object" ? Object.keys(v).length : null;
      box.append(el("h4", `${label(k)}${n !== null ? ` (${n})` : ""}`));
      if (Array.isArray(v) && v.length) { const u = el("ul", undefined, "plain"); v.slice(0, 40).forEach(x => u.append(el("li", typeof x === "string" ? x : JSON.stringify(x).slice(0, 220)))); box.append(u); }
      else if (v && typeof v === "object" && !Array.isArray(v)) { const u = el("ul", undefined, "plain"); Object.entries(v).slice(0, 30).forEach(([a, b]) => u.append(el("li", `${label(a)}: ${typeof b === "object" ? JSON.stringify(b).slice(0, 200) : b}`))); box.append(u); }
      else if (!Array.isArray(v)) box.append(el("p", String(v)));
    }
  }

  function renderPane() {
    const box = $("cn-pane"); box.replaceChildren();
    document.querySelectorAll("#cn-tabs button").forEach(b => b.setAttribute("aria-selected", String(b.dataset.pane === S.pane)));
    const m = cur();
    if (!m) { box.append(el("p", "Generate construction phases to inspect elements, phases and activities here.", "muted")); return; }
    ({ inspect: inspectPane, acts: actsPane, graph: graphPane, ready: readyPane, cmp: cmpPane })[S.pane](m, box);
  }
  document.querySelectorAll("#cn-tabs button").forEach(b => b.addEventListener("click", () => { S.pane = b.dataset.pane; renderPane(); }));

  /* ---------------- sequence controls ---------------- */
  function setStage(k) {
    const m = cur(); if (!m) return;
    S.stage = Math.max(0, Math.min(m.N, k));
    $("cn-slider").value = S.stage;
    const layer = m.gen.sequence.layers[S.stage - 1];
    $("cn-stage-label").textContent = S.stage === 0 ? `Stage 0 of ${m.N} · nothing started` : `Stage ${S.stage} of ${m.N}`;
    $("cn-stage-note").textContent = S.stage === 0 ? "Stages are dependency layers of the generated graph, not calendar time. Logically parallel work is not resource-feasible work."
      : `${layer.activity_ids.length} activit${layer.activity_ids.length === 1 ? "y is" : "ies are"} logically available in this layer (${[...new Set(layer.activity_ids.map(id => m.act[id]?.type))].join(", ")}). Parallel does not mean resource-feasible.`;
    $("cn-prev").disabled = $("cn-first").disabled = S.stage === 0; $("cn-next").disabled = S.stage >= m.N;
    renderStrip(); draw().catch(e => status(e.message, true));
    if (S.pane === "acts") renderPane();
  }
  function play(on) {
    clearInterval(S.timer); S.timer = null; $("cn-play").setAttribute("aria-pressed", String(on)); $("cn-play").textContent = on ? "⏸ Pause" : "▶ Play";
    if (!on) return;
    if (S.stage >= cur().N) setStage(0);
    S.timer = setInterval(() => { if (S.stage >= cur().N) { play(false); return; } setStage(S.stage + 1); }, 850);
  }
  $("cn-play").onclick = () => play($("cn-play").getAttribute("aria-pressed") !== "true");
  $("cn-next").onclick = () => { play(false); setStage(S.stage + 1); };
  $("cn-prev").onclick = () => { play(false); setStage(S.stage - 1); };
  $("cn-first").onclick = () => { play(false); setStage(0); };
  $("cn-slider").oninput = e => { play(false); setStage(+e.target.value); };
  $("cn-hide-upcoming").onchange = () => draw().catch(() => {});
  $("cn-clear").onclick = () => select(null);
  $("cn-fit").onclick = () => draw(true);

  /* ---------------- generation ---------------- */
  function busy(on) { S.busy = on; for (const id of ["cn-generate", "cn-load-s4", "mi-generate", "cn-use-model"]) { const b = $(id); if (b) b.disabled = on || (id === "cn-use-model" && !S.files) || (id === "mi-generate" && !hasFiles()); } }
  const hasFiles = () => !!(S.files || ($("original").files[0]));

  function reset() {
    play(false); S.models = { original: null, revised: null }; S.side = "original"; S.sel = null; S.stage = 0; S.cmp = null;
    if (viewer.data) Plotly.purge(viewer);
    viewer.innerHTML = EMPTY; $("cn-tree-body").innerHTML = '<p class="muted" style="padding:10px">The generated phase hierarchy appears here.</p>';
    $("cn-strip").replaceChildren(); $("cn-slider").max = 0; $("cn-slider").value = 0; $("cn-slider").disabled = true;
    for (const id of ["cn-first", "cn-prev", "cn-play", "cn-next", "cn-export-wbs"]) $(id).disabled = true;
    $("cn-stage-label").textContent = "Stage 0"; $("cn-source").classList.remove("compact"); $("cn-loaded").hidden = $("cn-toggle").hidden = $("cn-sidebar").hidden = true;
    P.set({ constructed: null }, "construction-reset");
    renderPane();
  }

  async function postModel(file) {
    const reply = await fetch("/api/v1/construction/generate", { method: "POST", headers: { "Content-Type": "application/octet-stream", "X-Model-Name": encodeURIComponent(file.name) }, body: file });
    const body = await reply.json().catch(() => ({}));
    if (reply.status === 404 || (reply.status === 400 && !body.context?.service_ready)) throw new Error("The construction generation service is not available on this server. Start the autonomous construction launcher (port 8783).");
    if (!reply.ok) throw new Error(`${body.error || "Generation failed."} (service ${reply.status})`);
    return body;
  }

  async function finish(first, second, label_) {
    S.models.original = index(first.context, first.data);
    S.models.revised = second ? index(second.context, second.data) : null;
    const regPair = S.models.original.gen.binding.project === "s4" && !!second;
    S.side = regPair && P.state.revision === "V2" ? "revised" : "original"; S.sel = null; S.cmp = null; S.stage = 0;
    S.expanded = new Set(); S.collapsed = new Set();
    document.querySelectorAll("#cn-sidebar button").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.side === S.side)));
    const m = cur(), isReg = m.gen.binding.project === "s4";
    P.set({ project: isReg ? "s4" : "external", constructed: { names: label_.split(" ↔ "), project: isReg ? "s4" : "external" } }, "construction-generated");
    if (second) {
      try { const r = await P.get(`/api/v1/construction/compare?a=${m.gen.binding.model_sha256}&b=${S.models.revised.gen.binding.model_sha256}`); S.cmp = r.data; } catch (e) { S.cmp = null; }
    }
    $("cn-slider").disabled = false; $("cn-slider").max = m.N;
    for (const id of ["cn-play", "cn-export-wbs", "cn-next"]) $(id).disabled = false;
    $("cn-source").classList.add("compact"); $("cn-loaded").hidden = $("cn-toggle").hidden = false; $("cn-toggle").textContent = "Change files";
    $("cn-sidebar").hidden = !second;
    $("cn-loaded-text").textContent = label_;
    S.pane = "inspect"; renderTree(); renderStrip(); renderPane(); setStage(0);
    status(`Generated ${m.gen.phases.length} phase(s), ${m.gen.wbs.nodes.length} WBS nodes, ${m.gen.activities.length} activities and ${m.gen.dependencies.edges.length} dependencies from the uploaded model${second ? "; the revision was generated independently" : ""}. Untimed: no duration, date or cost exists. Press Play to run the generated order.`);
    draw(true).catch(e => status(e.message, true));
  }

  async function generate(files) {
    play(false); reset(); busy(true); status("Analysing the IFC and generating construction phases, WBS, activities, dependencies and sequence…");
    try {
      const first = await postModel(files[0]);
      const second = files[1] ? await postModel(files[1]) : null;
      await finish(first, second, files.map(f => f.name).join(" ↔ "));
    } catch (e) { status(e.message, true); }
    finally { busy(false); }
  }

  $("cn-source").addEventListener("submit", ev => {
    ev.preventDefault();
    const a = $("cn-original").files[0], b = $("cn-revised").files[0];
    const files = [a, b].filter(Boolean);
    if (!files.length || files.some(f => f.size < 1 || f.size > LIMIT || !/\.ifc$/i.test(f.name))) { status("Choose one or two nonempty .ifc files up to 12 MiB each.", true); return; }
    S.files = files; generate(files);
  });
  $("cn-source").addEventListener("reset", () => { reset(); status("Cleared. Choose an IFC model, or load the registered S4 pair."); S.files = null; busy(false); });
  $("cn-toggle").onclick = () => { const c = $("cn-source").classList.toggle("compact"); $("cn-toggle").textContent = c ? "Change files" : "Hide files"; };
  for (const [id, info] of [["cn-original", "cn-original-info"], ["cn-revised", "cn-revised-info"]]) $(id).addEventListener("change", () => { const f = $(id).files[0]; $(info).textContent = f ? `${f.name} · ${f.size.toLocaleString()} bytes` : "IFC2X3 or IFC4 · up to 12 MiB"; });

  $("cn-load-s4").addEventListener("click", async () => {
    play(false); reset(); busy(true); status("Generating construction intelligence for the registered S4 V1 and V2 files…");
    try {
      const a = await P.get("/api/v1/construction/registered/s4/V1"), b = await P.get("/api/v1/construction/registered/s4/V2");
      await finish(a, b, "S4_V1 ↔ S4_V2 (registered IFC4 pair)");
    } catch (e) { status(e.status === 404 || e.status === 0 ? "The construction generation service is not available on this server. Start the autonomous construction launcher (port 8783)." : e.message, true); } finally { busy(false); }
  });

  // files already chosen in Model Intelligence
  window.PMIConstruct = { setFiles(files) { S.files = files; busy(false); }, generate };
  $("cn-use-model").onclick = () => { if (S.files) generate(S.files); };
  $("mi-generate").onclick = () => { const f = [$("original").files[0], $("revised").files[0]].filter(Boolean); if (!f.length) return; S.files = f; window.PMIShell.show("construct"); generate(f); };
  for (const id of ["original", "revised"]) $(id).addEventListener("change", () => { S.files = [$("original").files[0], $("revised").files[0]].filter(Boolean); if (!S.files.length) S.files = null; $("mi-generate").disabled = !hasFiles(); $("cn-use-model").disabled = !S.files; });
  P.on(type => { if (type === "loaded") { $("mi-generate").disabled = !hasFiles() && P.state.loaded?.kind !== "s4"; } });
  $("mi-generate").addEventListener("click", ev => { if (!hasFiles() && P.state.loaded?.kind === "s4") { ev.stopImmediatePropagation(); window.PMIShell.show("construct"); $("cn-load-s4").click(); } }, true);

  // revision toggle (original / revised) and the header revision selector stay in sync for the registered S4 pair
  document.querySelectorAll("#cn-sidebar button").forEach(b => b.addEventListener("click", () => switchSide(b.dataset.side)));
  function switchSide(side) {
    if (!S.models[side]) return; play(false); S.side = side; S.sel = null; S.stage = 0; S.expanded = new Set(); S.collapsed = new Set();
    document.querySelectorAll("#cn-sidebar button").forEach(x => x.setAttribute("aria-pressed", String(x.dataset.side === side)));
    const m = cur(); $("cn-slider").max = m.N; renderTree(); renderStrip(); renderPane(); setStage(0); draw(true).catch(() => {});
    if (m.gen.binding.project === "s4" && m.gen.binding.revision) P.set({ revision: m.gen.binding.revision }, "construction-side");
  }
  P.on((type, value) => {
    if (type === "revision" && S.models.revised && S.models.original?.gen.binding.project === "s4") { const side = value === "V2" ? "revised" : "original"; if (side !== S.side) switchSide(side); }
    if (type === "project" && cur() && cur().gen.binding.project !== value) { reset(); status(`Construction output cleared because the project context changed to ${value === "s4" ? "S4" : "external upload"}.`); }
    if (type === "selectedGid" && cur() && value && cur().el[value] && !(S.sel?.kind === "element" && S.sel.id === value)) select({ kind: "element", id: value }, true);
  });

  $("cn-export-wbs").onclick = () => {
    const m = cur(); if (!m) return;
    const blob = new Blob([JSON.stringify({ binding: m.gen.binding, wbs: m.gen.wbs, phases: m.gen.phases, activities: m.gen.activities, dependencies: m.gen.dependencies, sequence: m.gen.sequence, readiness: m.gen.readiness }, null, 2)], { type: "application/json" });
    const a = el("a"); a.href = URL.createObjectURL(blob); a.download = `PMI_construction_evidence_${m.gen.binding.model_sha256.slice(0, 8)}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  window.PMIShell?.on((type, v) => { if (type === "view" && v === "construct" && viewer.data) setTimeout(() => Plotly.Plots.resize(viewer), 30); });
  window.addEventListener("resize", () => { if (viewer.data && window.Plotly) Plotly.Plots.resize(viewer); });
  renderPane();
})();
