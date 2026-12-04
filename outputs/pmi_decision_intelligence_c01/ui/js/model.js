/* 01 Model Intelligence, version 0.2.
   Sources: manual upload (POST /api/v1/compare) or the registered S4 pair (GET /api/v1/projects/s4/{V1,V2}/geometry + comparison).
   Every figure is read from the response. The registered-engineering link is offered only when the service says
   can_link_registered_engineering (the byte-exact S4 pair); any other upload is architecture-only. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const P = window.PMI;
  const parts = ["original", "revised"];
  const categories = ["modified", "unresolved", "added", "removed", "metadata_only", "unchanged"];
  const colors = { modified: "#E7923B", added: "#349663", removed: "#BC4352", metadata_only: "#5686A9", unresolved: "#7656A7", unchanged: "#A1ABBA" };
  const SELECTED = "#008B87";
  const geometric = ["geometry", "placement", "representation_evidence"];
  const label = k => k.replaceAll("_", " ");
  const LIMIT = 12 * 1024 * 1024;
  const viewer = $("viewer");
  const EMPTY = '<div class="empty"><div><b>No model loaded</b>Upload an original and a revised IFC, or load the registered S4 pair.</div></div>';
  const ORIGIN = {
    authored_dimensions_and_computational_allocation: ["Authored change", "authored", "Directly authored revision: a section dimension changed in the model, together with the computational overlap allocation that follows from it."],
    computational_allocation_only: ["Computational consequence", "comp", "Consequential computational geometry change: no authored dimension changed here. The body differs because the overlap allocation against a neighbouring element changed. The worker does not infer design intent."],
    no_measured_body_change: ["Metadata only", "meta", "No measured body change: only metadata differs."]
  };
  let report, running, pointerEvents, drawVersion = 0, summaryFilter = "";

  const node = (tag, text, cls) => { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; };
  const status = (value, error = false) => { $("mi-status").textContent = value; $("mi-status").classList.toggle("error", error); };
  const info = (side, text) => { $(side + "-info").textContent = text; };
  const busy = on => { for (const id of ["analyze", "load-s4"]) $(id).disabled = on; $("mi-main").setAttribute("aria-busy", String(on)); };

  $("legend").replaceChildren(...[[SELECTED, "Selected"], ...categories.map(c => [colors[c], label(c)])].map(([color, text]) => {
    const s = node("span"); const sw = node("i", "", "swatch"); sw.style.setProperty("--sw", color); s.append(sw, text); return s;
  }), Object.assign(node("span", "Ghost = original position (overlay)"), { style: "text-transform:none;letter-spacing:0;font-weight:400" }));

  for (const side of parts) $(side).addEventListener("change", () => {
    running?.abort(); running = null; busy(false);
    clearResult();
    status("Choose the revisions to compare, then select Analyze revisions.");
    const f = $(side).files[0];
    info(side, f ? `${f.name} · ${f.size.toLocaleString()} bytes` : "IFC2X3 or IFC4 · up to 12 MiB");
  });

  function fill(select, values, placeholder) { select.replaceChildren(new Option(placeholder, ""), ...values.map(v => new Option(label(v), v))); }

  function clearResult() {
    window.PMIImpact?.clear();
    drawVersion++; pointerEvents?.abort();
    report = null; summaryFilter = "";
    $("isolate").checked = false; $("side").value = "overlay";
    fill($("class"), [], "All classes"); fill($("category"), [], "All");
    $("rows").replaceChildren(); $("row-count").textContent = ""; $("download").disabled = true;
    $("mi-summary").replaceChildren(node("span", "Revision summary appears after a comparison is loaded.", "muted"));
    $("detail").replaceChildren(node("p", "Select a row or a model element to inspect its original and revised evidence.", "muted"));
    $("insp-conf").textContent = "";
    $("mi-upload").classList.remove("compact"); $("mi-loaded").hidden = true; $("mi-toggle").hidden = true;
    if (viewer.data && window.Plotly) Plotly.purge(viewer);
    viewer.innerHTML = EMPTY;
    if (P.state.loaded || P.state.selectedGid) P.set({ loaded: null, selectedGid: null }, "cleared");
  }

  $("mi-upload").addEventListener("reset", () => {
    running?.abort(); running = null; busy(false);
    for (const s of parts) info(s, "IFC2X3 or IFC4 · up to 12 MiB");
    clearResult(); status("Choose the original and revised IFC files, or load the registered S4 reference pair.");
  });
  $("mi-toggle").onclick = () => { const c = $("mi-upload").classList.toggle("compact"); $("mi-toggle").textContent = c ? "Change files" : "Hide files"; };

  const currentRows = () => {
    const cls = $("class").value, cat = $("category").value, iso = $("isolate").checked;
    return report.rows.filter(r => (!cls || r.ifc_class === cls) && (!cat || r.category === cat) && (!iso || r.category !== "unchanged"));
  };

  function appendMesh(trace, mesh) {
    const off = trace.x.length;
    for (const [x, y, z] of mesh.vertices) { trace.x.push(x); trace.y.push(y); trace.z.push(z); }
    for (const [a, b, c] of mesh.faces) { trace.i.push(a + off); trace.j.push(b + off); trace.k.push(c + off); }
  }

  function traces(rows) {
    const groups = new Map(), view = $("side").value, selected = P.state.selectedGid;
    for (const row of rows) {
      const gid = row.global_id, original = report.meshes.original[gid], revised = report.meshes.revised[gid];
      const chosen = view === "original" ? original : view === "revised" ? revised : revised || original;
      const before = view === "overlay" && original && revised && (row.changes.geometry || row.changes.placement);
      for (const [mesh, ghost] of [[chosen, false], [before && original, true]]) {
        if (!mesh) continue;
        const color = gid === selected ? SELECTED : colors[row.category];
        const opacity = ghost ? .28 : row.category === "unchanged" && view === "overlay" ? .55 : 1;
        const key = `${gid}/${ghost}`;
        if (!groups.has(key)) groups.set(key, { type: "mesh3d", color, opacity, x: [], y: [], z: [], i: [], j: [], k: [], meta: gid, flatshading: true, hovertemplate: "%{meta}<extra></extra>" });
        appendMesh(groups.get(key), mesh);
      }
    }
    return [...groups.values()];
  }

  function framing(meshes) {
    const axes = ["x", "y", "z"];
    const bounds = axes.map(a => { let lo = Infinity, hi = -Infinity; for (const m of meshes) for (const v of m[a]) { lo = Math.min(lo, v); hi = Math.max(hi, v); } return meshes.length ? [lo, hi] : [-.5, .5]; });
    const spans = bounds.map(([lo, hi]) => hi - lo), total = Math.max(...spans) || 1;
    const aspectratio = Object.fromEntries(axes.map((a, i) => [a, Math.max(.015, spans[i] / total)]));
    const scale = Math.min(1.2, Math.max(.85, viewer.clientHeight / (viewer.clientWidth || 1) + .4));
    const camera = { eye: { x: .74 * scale, y: -.74 * scale, z: .56 * scale }, center: { x: 0, y: 0, z: 0 }, up: { x: 0, y: 0, z: 1 } };
    const ranges = Object.fromEntries(axes.map((a, i) => { const [lo, hi] = bounds[i], pad = Math.max(total * .012, spans[i] * .06); return [a, { range: [lo - pad, hi + pad], visible: false }]; }));
    return { aspectratio, camera, ranges };
  }

  async function draw() {
    if (!report) return;
    const version = ++drawVersion, visible = traces(currentRows());
    if (!visible.length && !viewer.data) { viewer.innerHTML = '<div class="empty"><div><b>No drawable geometry</b>Nothing in this selection has geometry.</div></div>'; return; }
    if (!viewer.data) viewer.replaceChildren();
    const { aspectratio, camera, ranges } = framing(visible);
    await Plotly.react(viewer, visible, {
      showlegend: false, margin: { l: 0, r: 0, b: 0, t: 0 }, paper_bgcolor: "#F1F2F8",
      scene: { aspectmode: "manual", aspectratio, bgcolor: "#F1F2F8", camera, xaxis: ranges.x, yaxis: ranges.y, zaxis: ranges.z },
      annotations: visible.length ? [] : [{ text: "No drawable geometry for this selection.", showarrow: false, x: .5, y: .5 }],
      uirevision: [$("side").value, $("class").value, $("category").value, $("isolate").checked].join("/")
    }, { responsive: true, scrollZoom: true, displaylogo: false });
    if (version !== drawVersion) return;
    let hovered = null, pressed = null;
    for (const ev of ["plotly_click", "plotly_hover", "plotly_unhover"]) viewer.removeAllListeners(ev);
    const identity = e => viewer.data[e.points?.[0]?.curveNumber]?.meta;
    const pick = gid => { if (gid && gid !== P.state.selectedGid && report?.rows.some(r => r.global_id === gid)) choose(gid, true); };
    viewer.on("plotly_click", e => pick(identity(e)));
    viewer.on("plotly_hover", e => { hovered = identity(e); });
    viewer.on("plotly_unhover", () => { hovered = null; });
    pointerEvents?.abort(); pointerEvents = new AbortController();
    const cap = { capture: true, signal: pointerEvents.signal };
    viewer.addEventListener("pointerdown", e => { pressed = e.button === 0 && hovered && !e.target.closest(".modebar") ? { x: e.clientX, y: e.clientY, gid: hovered } : null; }, cap);
    viewer.addEventListener("pointerup", e => {
      if (pressed && Math.hypot(e.clientX - pressed.x, e.clientY - pressed.y) < 4) { const gid = pressed.gid; requestAnimationFrame(() => { if (version === drawVersion) pick(gid); }); }
      pressed = null;
    }, cap);
  }

  const text = v => v === undefined || v === null ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v);
  function flatten(obj, prefix = "", out = {}) {
    if (obj && typeof obj === "object" && !Array.isArray(obj)) for (const [k, v] of Object.entries(obj)) flatten(v, prefix ? `${prefix}.${k}` : k, out);
    else out[prefix] = obj;
    return out;
  }
  const isS4 = () => P.state.loaded?.kind === "s4";

  function detail() {
    const gid = P.state.selectedGid, row = report?.rows.find(r => r.global_id === gid), box = $("detail");
    box.replaceChildren(); box.scrollTop = 0;
    $("insp-conf").textContent = row ? row.confidence : "";
    if (!row) { box.append(node("p", "Select a row or a model element to inspect its original and revised evidence.", "muted")); return; }
    box.append(node("h3", row.revised_name || row.original_name || row.global_id));
    const head = node("p", "", "muted"); const sw = node("i", "", "swatch"); sw.style.setProperty("--sw", colors[row.category]);
    head.append(sw, `${row.ifc_class} · ${label(row.category)}`); box.append(head);
    box.append(Object.assign(node("p", row.global_id, "mono muted"), { style: "margin:2px 0 4px" }));
    const o = ORIGIN[row.s4_comparison_origin];
    if (o) box.append(node("p", o[2], "origin-note " + (o[1] === "comp" ? "comp" : "")));
    const acts = node("div", undefined, "insp-actions");
    if (isS4()) {
      const go = node("button", "Open engineering evidence →", "btn primary"); go.type = "button";
      go.onclick = () => window.PMIShell.show("eng"); acts.append(go);
    } else if (P.state.loaded) acts.append(node("span", "Engineering evidence unavailable for this upload", "chip future"));
    box.append(acts);
    if (row.original_name !== row.revised_name && (row.original_name || row.revised_name)) {
      const t = node("table", undefined, "diff"); t.innerHTML = "<thead><tr><th>Name</th><th>Original</th><th>Revised</th></tr></thead>";
      const tr = node("tr"); tr.append(node("td", "name"), node("td", row.original_name || "—", "old"), node("td", row.revised_name || "—", "new")); const tb = node("tbody"); tb.append(tr); t.append(tb); box.append(t);
    }
    const section = (title, chans) => {
      if (!chans.length) return;
      box.append(node("h4", title, "group-h"));
      for (const [channel, changes] of chans) {
        box.append(Object.assign(node("p", label(channel), "caps"), { style: "margin-top:8px" }));
        if (report.evidence_sources?.[channel]) box.append(Object.assign(node("p", report.evidence_sources[channel], "muted"), { style: "font-size:var(--fs-0)" }));
        const t = node("table", undefined, "diff");
        t.innerHTML = "<thead><tr><th>Field</th><th>Original</th><th>Revised</th><th>Δ</th></tr></thead>";
        const tb = node("tbody");
        for (const c of changes) {
          const tr = node("tr");
          const d = c.difference === undefined ? "" : `${c.difference}${c.percent === undefined ? "" : ` (${c.percent}%)`}`;
          tr.append(node("td", c.field.replace(channel + ".", ""), "mono"), node("td", text(c.original), "old"), node("td", text(c.revised), "new"), node("td", d, "delta num"));
          tb.append(tr);
        }
        t.append(tb); box.append(t);
      }
    };
    const entries = Object.entries(row.changes);
    section("Geometric differences", entries.filter(([k]) => geometric.includes(k)));
    section("Semantic differences", entries.filter(([k]) => !geometric.includes(k)));
    if (!entries.length) box.append(Object.assign(node("p", row.category === "unresolved" ? "Geometry could not be resolved for this element; see diagnostics." : "No field differences recorded.", "muted"), { style: "margin-top:10px" }));
    if (row.diagnostics && Object.keys(row.diagnostics).length) { const d = node("details"); d.append(node("summary", "Diagnostics"), Object.assign(node("pre", JSON.stringify(row.diagnostics, null, 2)), { style: "white-space:pre-wrap" })); box.append(d); }
    if (row.potential_reviews?.length) box.append(Object.assign(node("p", "Flagged for review (not an engineering result): " + row.potential_reviews.join(" "), "notice info"), { style: "margin-top:10px" }));
    const acc = node("details"); acc.append(node("summary", "All original and revised properties, side by side"));
    const fo = flatten(row.original_values), fr = flatten(row.revised_values), keys = [...new Set([...Object.keys(fo), ...Object.keys(fr)])].sort();
    const t = node("table", undefined, "diff"); t.innerHTML = "<thead><tr><th>Property</th><th>Original</th><th>Revised</th></tr></thead>"; const tb = node("tbody");
    for (const k of keys) { const same = text(fo[k]) === text(fr[k]); const tr = node("tr"); tr.append(node("td", k, "mono"), node("td", text(fo[k]), same ? "" : "old"), node("td", text(fr[k]), same ? "" : "new")); tb.append(tr); }
    t.append(tb); acc.append(t); box.append(acc);
  }

  function summary() {
    const box = $("mi-summary"); box.replaceChildren();
    for (const key of categories) {
      const n = report.counts[key] || 0; if (!n && !["modified", "unresolved"].includes(key)) continue;
      const b = node("button"); b.type = "button";
      const sw = node("i", "", "swatch"); sw.style.setProperty("--sw", colors[key]);
      b.append(sw, node("b", String(n)), document.createTextNode(label(key)));
      if (key === "modified" || key === "unresolved") b.classList.add("prio");
      b.setAttribute("aria-pressed", String(summaryFilter === key));
      b.onclick = () => { summaryFilter = summaryFilter === key ? "" : key; $("category").value = summaryFilter; $("category").onchange(); };
      box.append(b);
    }
    const origin = {}; for (const r of report.rows) if (r.s4_comparison_origin) origin[r.s4_comparison_origin] = (origin[r.s4_comparison_origin] || 0) + 1;
    if (Object.keys(origin).length) {
      const row = node("div", undefined, "origin");
      for (const [k, n] of Object.entries(origin)) { const o = ORIGIN[k] || [label(k), "meta"]; row.append(node("span", `${n} ${o[0]}`, "tag " + (o[1] === "comp" ? "comp" : ""))); }
      box.append(row);
    }
    const t = report.timings?.upload_to_visible_seconds;
    box.append(node("p", `${report.original.name} → ${report.revised.name} · ${report.original.schema} / ${report.revised.schema}${t ? ` · ${t.toFixed(2)} s` : ""}`, "meta"));
  }

  function renderRows() {
    const gid = P.state.selectedGid;
    const rows = currentRows().sort((a, b) => categories.indexOf(a.category) - categories.indexOf(b.category));
    $("row-count").textContent = `${rows.length} elements`;
    $("rows").replaceChildren(...rows.map(row => {
      const b = node("button", undefined, "reg-row"); b.type = "button"; b.dataset.gid = row.global_id; b.setAttribute("role", "option");
      b.setAttribute("aria-selected", String(row.global_id === gid));
      const name = node("span"), nm = node("span", row.original_name === row.revised_name ? row.revised_name || row.global_id : `${row.original_name || "—"} / ${row.revised_name || "—"}`, "nm");
      name.append(nm);
      const o = ORIGIN[row.s4_comparison_origin]; if (o) name.append(node("span", o[0], "sub"));
      const cat = node("span"); const sw = node("i", "", "swatch"); sw.style.setProperty("--sw", colors[row.category]); cat.append(sw, label(row.category));
      b.append(name, cat, node("span", row.ifc_class));
      b.onclick = () => choose(row.global_id);
      return b;
    }));
  }

  function markSelection(fromViewer) {
    const gid = P.state.selectedGid;
    for (const b of $("rows").querySelectorAll(".reg-row")) {
      const on = b.dataset.gid === gid; b.setAttribute("aria-selected", String(on));
      if (on && fromViewer) b.scrollIntoView({ block: "nearest" });
    }
  }

  function choose(gid, fromViewer = false) {
    P.set({ selectedGid: gid }, "model-selection");
    markSelection(fromViewer); detail();
    draw().catch(e => status(e.message, true));
  }
  // selection changed elsewhere (e.g. Engineering Intelligence): keep this workspace consistent
  P.on((type, value) => { if (type === "selectedGid" && report && value !== undefined && !selfSelecting) { markSelection(true); detail(); draw().catch(() => {}); } });
  let selfSelecting = false;
  // project context changed to something other than the loaded comparison: never leave stale evidence on screen
  P.on(type => {
    const s = P.state;
    if (type === "project" && s.loaded && s.loaded.kind !== s.project) {
      running?.abort(); clearResult();
      status(`The loaded comparison was cleared because the project context changed to ${s.project === "s4" ? "S4" : "external upload"}.`);
    }
  });

  for (const id of ["side", "class", "category", "isolate"]) $(id).onchange = () => {
    if (!report) return;
    if (id === "category") summaryFilter = $("category").value;
    if (!currentRows().some(r => r.global_id === P.state.selectedGid)) P.set({ selectedGid: null }, "filter");
    renderRows(); detail(); summary(); draw().catch(e => status(e.message, true));
  };
  $("clear").onclick = () => { if (report) choose(null); };
  $("fit").onclick = () => {
    if (!report || !viewer.data) return;
    const { aspectratio, camera, ranges } = framing(viewer.data);
    Plotly.relayout(viewer, { "scene.camera": camera, "scene.aspectratio": aspectratio, "scene.xaxis.range": ranges.x.range, "scene.yaxis.range": ranges.y.range, "scene.zaxis.range": ranges.z.range }).catch(e => status(e.message, true));
  };
  $("insp-focus").onclick = () => {
    const on = $("insp-focus").getAttribute("aria-pressed") !== "true";
    $("insp-focus").setAttribute("aria-pressed", String(on)); $("insp-focus").textContent = on ? "Restore" : "Expand";
    $("mi-rail").dataset.focus = on ? "inspector" : "";
  };

  async function present(out, kind, origin, started) {
    const request = running;
    report = out;
    if (kind === "s4" && origin === "upload") {          // the service records, per element, whether the change was authored or computational
      try { const rec = await P.s4.comparison(); const by = Object.fromEntries(rec.data.rows.map(r => [r.global_id, r.s4_comparison_origin])); for (const r of out.rows) if (by[r.global_id]) r.s4_comparison_origin = by[r.global_id]; } catch { /* distinction simply not shown */ }
    }
    if (running !== request || report !== out) return false;
    for (const s of parts) info(s, `${report[s].name} · ${report[s].bytes.toLocaleString()} bytes · ${report[s].schema}`);
    fill($("class"), [...new Set(report.rows.map(r => r.ifc_class))].sort(), "All classes");
    fill($("category"), categories, "All");
    $("download").disabled = false;
    P.set({ project: kind, selectedGid: null, loaded: { kind, origin, names: [report.original.name, report.revised.name], schemas: [report.original.schema, report.revised.schema], contexts: report.contexts || null } }, "loaded");
    renderRows(); detail();
    const t0 = performance.now(); await draw();
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    if (running !== request || report !== out) return false;
    report.timings = report.timings || {};
    report.timings.viewer_seconds = (performance.now() - t0) / 1000;
    report.timings.upload_to_visible_seconds = (performance.now() - started) / 1000;
    summary();
    $("mi-upload").classList.add("compact"); $("mi-loaded").hidden = false; $("mi-toggle").hidden = false; $("mi-toggle").textContent = "Change files";
    $("mi-loaded-text").textContent = `${report.original.name} ↔ ${report.revised.name} · ${report.original.schema}/${report.revised.schema} · ${kind === "s4" ? "registered S4 pair" : "external upload"}`;
    status(`Comparison ready in ${report.timings.upload_to_visible_seconds.toFixed(2)} s · geometry unavailable for ${report.original.geometry_failures} original and ${report.revised.geometry_failures} revised elements. ${kind === "s4" ? "Registered S4 pair: engineering evidence is linked." : "No registered engineering evidence is attached to this upload."}`);
    return true;
  }

  $("mi-upload").addEventListener("submit", async event => {
    event.preventDefault();
    const [a, b] = parts.map(id => $(id).files[0]);
    if (!a || !b || [a, b].some(f => f.size < 1 || f.size > LIMIT || !/\.ifc$/i.test(f.name))) { status("Choose two nonempty .ifc files up to 12 MiB each.", true); return; }
    running?.abort();
    const req = new AbortController(); running = req;
    clearResult(); busy(true);
    status("Uploading, parsing and generating model geometry…");
    const start = performance.now(), len = new DataView(new ArrayBuffer(4)); len.setUint32(0, a.size);
    try {
      const reply = await fetch("/api/v1/compare", { method: "POST", signal: req.signal, headers: { "Content-Type": "application/octet-stream", "X-Original-Name": encodeURIComponent(a.name), "X-Revised-Name": encodeURIComponent(b.name), ...window.PMIImpact.requestHeaders() }, body: new Blob([len.buffer, a, b]) });
      const out = await reply.json();
      if (running !== req) return;
      if (!reply.ok) throw new Error(`${out.error || "Model analysis failed."} (service ${reply.status})`);
      if (await present(out, out.contexts?.can_link_registered_engineering === true ? "s4" : "external", "upload", start)) window.PMIImpact.use(out, [a, b]);
    } catch (error) { if (running === req && error.name !== "AbortError") status(error.message, true); }
    finally { if (running === req) { busy(false); running = null; } }
  });

  $("load-s4").addEventListener("click", async () => {
    running?.abort();
    const req = new AbortController(); running = req;
    clearResult(); busy(true);
    status("Loading the registered S4 V1/V2 reference pair from the evidence service…");
    const start = performance.now();
    try {
      const [cmp, g1, g2] = await Promise.all([P.s4.comparison(), P.s4.geometry("V1"), P.s4.geometry("V2")]);
      if (running !== req) return;
      const out = { ...cmp.data, meshes: { original: g1.data.meshes, revised: g2.data.meshes } };
      if (out.revision_association !== "registered_s4_byte_pair") throw new Error("The service did not identify this as the registered S4 pair.");
      if (await present(out, "s4", "reference", start)) window.PMIImpact.use(out);
    } catch (error) { if (running === req && error.name !== "AbortError") status(`${error.message} Use manual upload instead.`, true); }
    finally { if (running === req) { busy(false); running = null; } }
  });

  $("download").onclick = () => {
    if (!report) return;
    const { meshes, ...evidence } = report;
    const url = URL.createObjectURL(new Blob([JSON.stringify(evidence, null, 2)], { type: "application/json" }));
    const link = node("a"); link.href = url; link.download = "PMI_IFC_comparison.json"; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };

  window.PMIShell?.on((type, v) => { if (type === "view" && v === "model" && viewer.data) setTimeout(() => Plotly.Plots.resize(viewer), 30); });
  window.addEventListener("resize", () => { if (viewer.data && window.Plotly) Plotly.Plots.resize(viewer); });
})();
