/* 02 Engineering Intelligence, version 0.2: bound to the VERSIONED engineering evidence service
   (GET /api/v1/projects/s4/{V1,V2}/engineering | dependencies | readiness). Every figure is read from the response.
   Only the byte-exact registered S4 pair has engineering evidence: for any other project the workspace says so and shows nothing
   of S4. Quantities are net (calculated), hypothetical (formwork) and synthetic (reinforcement); all approvals are PENDING.
   No S4 duration, cost or schedule is calculated or shown. */
(() => {
  "use strict";
  const P = window.PMI;
  const root = document.getElementById("view-eng");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const label = s => esc(String(s ?? "").replaceAll("_", " "));
  let data = null, loading = null, error = null, token = 0;

  async function load() {
    const mine = ++token; error = null; data = null; render();
    try {
      const [e1, e2, d1, d2, r1, r2] = await Promise.all([P.s4.engineering("V1"), P.s4.engineering("V2"), P.s4.dependencies("V1"), P.s4.dependencies("V2"), P.s4.readiness("V1"), P.s4.readiness("V2")]);
      if (mine !== token) return;
      data = { eng: { V1: e1, V2: e2 }, dep: { V1: d1, V2: d2 }, ready: { V1: r1, V2: r2 } };
    } catch (e) { if (mine !== token) return; error = e; }
    render();
  }

  const q = (el, k) => el?.quantities?.[k];
  const val = (el, k) => q(el, k)?.value ?? null;

  function qtyTable(a, b) {
    const rows = [
      ["Net concrete", "m³", 3, a.data.totals.net_concrete_m3, b.data.totals.net_concrete_m3, "calculated from the registered IFC solids", "calculated"],
      ["Formwork (hypothetical)", "m²", 2, a.data.totals.hypothetical_formed_area_m2, b.data.totals.hypothetical_formed_area_m2, "hypothetical declaration; staged and standard faces", "hypothetical"],
      ["Reinforcement (synthetic)", "kg", 3, a.data.totals.synthetic_reinforcement_kg, b.data.totals.synthetic_reinforcement_kg, "synthetic bill of quantities, not a design", "synthetic"]];
    const fa = a.data.totals.formed_area_components_m2, fb = b.data.totals.formed_area_components_m2;
    let h = `<table class="qty"><thead><tr><th>Quantity</th><th class="num">V1</th><th class="num">V2</th><th class="num">Δ absolute</th><th class="num">Δ %</th><th>Classification</th></tr></thead><tbody>`;
    for (const [n, u, d, x, y, note, cls] of rows) {
      h += `<tr><td><b>${n}</b><br><span class="muted" style="font-size:var(--fs-0)">${note}</span></td><td class="num">${P.fmt(x, d)} ${u}</td><td class="num">${P.fmt(y, d)} ${u}</td><td class="num delta-up">${P.sgn(y - x, d)} ${u}</td><td class="num">${P.pct(x, y)}</td><td><span class="chip ${cls === "calculated" ? "info" : "pending"}">${cls}</span> <span class="chip pending">approval pending</span></td></tr>`;
      if (n.startsWith("Formwork")) for (const [k, t] of [["standard_m2", "standard faces"], ["staged_addition_m2", "staged addition"], ["stop_end_m2", "stop-end"]]) h += `<tr class="sub"><td>&nbsp;&nbsp;of which ${t}</td><td class="num">${P.fmt(fa[k], 2)}</td><td class="num">${P.fmt(fb[k], 2)}</td><td class="num">${P.sgn(fb[k] - fa[k], 2)}</td><td class="num">${P.pct(fa[k], fb[k])}</td><td></td></tr>`;
    }
    return h + "</tbody></table>";
  }

  function elementTable(rev, other) {
    const mine = data.eng[rev].data.elements, otherBy = Object.fromEntries(data.eng[other].data.elements.map(e => [e.global_id, e]));
    const sel = P.state.selectedGid;
    let h = `<table class="etab"><thead><tr><th>Element</th><th>Class</th><th class="num">Net concrete m³ ${rev} → ${other}</th><th class="num">Formwork m²</th><th class="num">Reinforcement kg</th><th>Qualification</th></tr></thead><tbody>`;
    for (const e of mine) {
      const o = otherBy[e.global_id], first = rev === "V1";
      const cell = (k, d) => `${P.fmt(val(e, k), d)} → ${P.fmt(val(o, k), d)} <span class="muted">(${P.sgn(first ? val(o, k) - val(e, k) : val(e, k) - val(o, k), d)})</span>`;
      h += `<tr class="${e.global_id === sel ? "sel" : ""}"><td><button type="button" class="rowb" data-gid="${esc(e.global_id)}">${esc(e.pmi_element_id)}</button><br><span class="mono muted">${esc(e.global_id)}</span></td><td>${esc(e.ifc_class)}</td>
        <td class="num">${cell("net_concrete", 3)}</td><td class="num">${cell("formed_area", 2)}</td><td class="num">${cell("reinforcement", 3)}</td><td><span class="chip ${e.qualification_status === "blocked" ? "blocked" : "pending"}">${label(e.qualification_status)}</span></td></tr>`;
    }
    return h + "</tbody></table>";
  }

  function provBlock(p) { return p ? `<dl class="provrow"><dt>Declared by</dt><dd>${esc(p.declared_by)} on ${esc(p.declared_on)}</dd><dt>Input state</dt><dd>${label(p.input_state)}</dd><dt>Approvals</dt><dd>${(p.approval_ids || []).map(esc).join(", ") || "none"} · ${esc(p.approval_state)}</dd><dt>Evidence</dt><dd>${esc(p.evidence_ref)}</dd></dl>` : ""; }

  function elementDetail(rev) {
    const e = data.eng[rev].data.elements.find(x => x.global_id === P.state.selectedGid);
    if (!e) return `<div class="unavail" style="padding:var(--s-4)"><b>No element selected.</b> Select an element in Model Intelligence or Construction Intelligence, or choose a row above, to see its source-bound evidence.</div>`;
    const deps = data.dep[rev].data.cross_element_dependencies.filter(d => d.predecessor.startsWith(e.global_id) || d.successor.startsWith(e.global_id));
    const nameOf = id => { const g = id.split(":")[0], el = data.eng[rev].data.elements.find(x => x.global_id === g); return `${el ? esc(el.pmi_element_id) : esc(g)}:${esc(id.split(":")[1])}`; };
    return `<div class="detail-grid">
      <section class="panel"><div class="panel-head"><h2>${esc(e.pmi_element_id)} · ${esc(e.ifc_class)} · ${rev}</h2><span class="chip ${e.qualification_status === "blocked" ? "blocked" : "pending"}">${label(e.qualification_status)}</span></div><div class="panel-body">
        <dl class="provrow"><dt>GlobalId</dt><dd class="mono">${esc(e.global_id)}</dd><dt>PMI application id</dt><dd class="mono">${esc(e.pmi_application_id)}</dd><dt>Storey</dt><dd>${esc(e.storey_name)}</dd><dt>Geometry basis</dt><dd>${label(e.geometry_basis)} · ${esc(e.representation)}</dd><dt>Material</dt><dd>${esc(e.material_designation?.value)} (${label(e.material_designation?.classification)}, ${esc(e.material_designation?.approval_state)})</dd>
        <dt>Geometry volume</dt><dd>${P.fmt(e.geometry_quantity?.value, 4)} m³ · ${label(e.geometry_quantity?.classification)}</dd><dt>Construction method</dt><dd>${label(e.construction_method?.value)} <span class="chip pending">${esc(e.construction_method?.label)}</span></dd><dt>Package sequence</dt><dd>${label(e.package_sequence?.value)} <span class="chip pending">${esc(e.package_sequence?.label)}</span></dd><dt>Workforce reference</dt><dd class="mono">${esc(e.workforce_assumption_ref)}</dd></dl>
        <h4 class="group-h">Quantities (source-bound)</h4>
        <table><thead><tr><th>Quantity</th><th class="num">Value</th><th>Class</th><th>Source</th></tr></thead><tbody>${["net_concrete", "formed_area", "reinforcement"].map(k => { const x = e.quantities[k]; return `<tr><td>${label(k)}</td><td class="num">${P.fmt(x.value, 3)} ${esc(x.unit)}</td><td>${label(x.classification)} · ${esc(x.approval_state)}</td><td class="mono" style="font-size:10px">${esc(typeof x.source_ref === "string" ? x.source_ref : JSON.stringify(x.source_ref))}</td></tr>`; }).join("")}</tbody></table>
        ${e.reinforcement_boq_items?.length ? `<p class="muted" style="font-size:var(--fs-0);margin-top:6px">Synthetic reinforcement items: ${e.reinforcement_boq_items.map(i => `${esc(i.mark)} ${P.fmt(i.mass_kg, 2)} kg`).join(" · ")}</p>` : ""}
      </div></section>
      <section class="panel"><div class="panel-head"><h2>Construction activity package</h2><span class="chip pending">${label(e.activity_package?.status)}</span></div><div class="panel-body">
        <table class="act-table"><thead><tr><th>Work item</th><th>Kind</th><th>Basis</th><th>Duration</th><th>Approvals</th></tr></thead><tbody>${(e.activity_package?.activities || []).map(a => `<tr><td><b>${esc(a.work_item)}</b></td><td>${esc(a.kind)}</td><td>${label(a.quantity_basis)} (${esc(a.unit)})</td><td>${a.duration === null ? "not declared" : esc(a.duration)} · ${a.schedulable ? "schedulable" : "not schedulable"}</td><td>${esc(a.approval_state)}<br><span class="muted" style="font-size:10px">${(a.pending_approval_ids || []).map(esc).join(", ")}</span></td></tr>`).join("")}</tbody></table>
        <p class="muted" style="font-size:var(--fs-0);margin-top:6px">Required inputs by activity: ${(e.activity_package?.activities || []).flatMap(a => a.required_input_ids || []).filter((v, i, s) => s.indexOf(v) === i).map(esc).join(", ") || "—"}</p>
      </div></section>
      <section class="panel"><div class="panel-head"><h2>Dependency declarations</h2><span class="chip info">${deps.length} on this element</span></div><div class="panel-body">
        ${deps.length ? `<table><thead><tr><th>Predecessor</th><th>Successor</th><th>Lag</th><th>Status</th></tr></thead><tbody>${deps.map(d => `<tr><td class="path">${nameOf(d.predecessor)}</td><td class="path">${nameOf(d.successor)}</td><td>${esc(d.lag_minutes)} min ${esc(d.lag_basis)}</td><td>declared · ${esc(d.declaration_provenance?.approval_state)}</td></tr>`).join("")}</tbody></table>` : `<p class="muted">No cross-element declaration involves this element.</p>`}
        ${provBlock(deps[0]?.declaration_provenance)}
      </div></section>
      <section class="panel"><div class="panel-head"><h2>Missing engineering inputs</h2><span class="chip pending">${(e.missing_inputs || []).length}</span></div><div class="panel-body">
        <table><thead><tr><th>Code</th><th>Input</th><th>Why</th></tr></thead><tbody>${(e.missing_inputs || []).map(m => `<tr><td class="mono">${esc(m.code)}</td><td class="mono">${esc(m.input_id)}</td><td>${esc(m.message)}</td></tr>`).join("")}</tbody></table>
        <h4 class="group-h">Source provenance</h4><dl class="provrow"><dt>Source model</dt><dd class="mono">${esc(e.source_sha256)}</dd><dt>Identity</dt><dd>${label(e.identity_source_ref)}</dd><dt>Construction method</dt><dd>${esc(e.construction_method?.provenance?.evidence_ref)}</dd></dl>
      </div></section></div>`;
  }

  function depSection(rev) {
    const d = data.dep[rev].data, inv = d.inventory;
    const sum = k => ["V1", "V2"].reduce((s, r) => s + (data.dep[r].data.inventory[k] ?? 0), 0);
    const total = ["V1", "V2"].reduce((s, r) => s + data.dep[r].data.horizontal_reachability.length, 0);
    const mapName = gid => { const el = data.eng[rev].data.elements.find(x => x.global_id === gid.split(":")[0]); return `${el ? esc(el.pmi_element_id) : esc(gid.split(":")[0])}:${esc(gid.split(":")[1])}`; };
    const cells = (n, t, cls) => `<div class="cells ${cls}" role="img" aria-label="${n} of ${t}">${Array.from({ length: t }, (_, i) => `<i style="${cls === "on" && i >= n ? "background:transparent" : ""}"></i>`).join("")}</div>`;
    const prod = sum("previous_reachable_horizontal_bounds"), cand = sum("isolated_candidate_reachable_horizontal_bounds");
    return `<div class="split2">
      <section class="panel"><div class="panel-head"><h2>Production graph</h2><span class="chip blocked">Blocked</span></div><div class="panel-body"><div class="bigfig" style="color:var(--st-blocked)">${prod} / ${total}<small>horizontal ordering bounds reachable (V1 + V2) · ${inv.previous_cross_element_dependency_edges} cross-element edges compiled in ${rev}</small></div>${cells(prod, total, "off")}<p style="font-size:var(--fs-1)">The live typed seam loses the confirmed links, so the production dependency graph carries no cross-element ordering. Executable cross-element dependencies: <b>${d.executable_cross_element_dependencies.length}</b>. Execution authorized: <b>${d.execution_authorized ? "yes" : "no"}</b>.</p></div></section>
      <section class="panel"><div class="panel-head"><h2>Isolated correction candidate</h2><span class="chip pending">Not promoted · not independently accepted</span></div><div class="panel-body"><div class="bigfig">${cand} / ${total}<small>horizontal ordering bounds reachable through the declared paths (V1 + V2) · ${inv.isolated_candidate_cross_element_dependency_edges} typed links in ${rev} (${inv.isolated_roles?.support ?? 0} support, ${inv.isolated_roles?.resource_retention ?? 0} retention)</small></div>${cells(cand, total, "on")}<p style="font-size:var(--fs-1)">A disposable preview (${label(d.status)}). It shows the declarations are consistent; it does not authorize execution and is not part of the production graph. Vertical supersessions preserved in ${rev}: <b>${inv.vertical_supersessions}</b>. Blocked joint obligations: <b>${inv.blocked_joint_obligations}</b>.</p></div></section></div>
      <div class="panel" style="margin-top:var(--s-3)"><div class="panel-head"><h2>Horizontal paths in ${rev}</h2><span class="muted caps">candidate path vs production</span></div><div class="panel-body"><table><thead><tr><th>Interface</th><th>Candidate path (source → destination)</th><th>Production path</th></tr></thead><tbody>${d.horizontal_reachability.map(h => `<tr><td class="mono">${esc(h.interface_id)}</td><td class="path">${(h.isolated_candidate_path || []).map(mapName).map(s => `<b>${s}</b>`).join(" → ") || "none"}</td><td>${h.previous_untimed_path ? esc(h.previous_untimed_path.join(" → ")) : '<span class="chip blocked">none</span>'}</td></tr>`).join("")}</tbody></table></div></div>`;
  }

  /* ---------- Independent engineering benchmark (added 2026-12-02; separate from the service-bound evidence above) ----------
     Static, source-cited data from window.PMI_BENCHMARK_DATA (js/benchmark_data.js, parsed from the independent reviewer's xlsx).
     Nothing here is read from the evidence service, recomputed, or marked as passed. */
  let benchOpen = true, benchLoadTried = false;
  const BENCH_CSS = `
#view-eng .bm{margin-top:var(--s-7);border-top:var(--bw-2) solid var(--cobalt);padding-top:var(--s-3)}
#view-eng .bm>summary{cursor:pointer;list-style:none;display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;font-size:var(--fs-4);letter-spacing:var(--track-tight);color:var(--cobalt);font-weight:700}
#view-eng .bm>summary::-webkit-details-marker{display:none}
#view-eng .bm>summary::before{content:"\\2212";display:inline-block;width:1.2em;color:var(--vermilion)}
#view-eng .bm:not([open])>summary::before{content:"+"}
#view-eng .bm>summary small{font-size:var(--fs-1);letter-spacing:0;color:var(--ink-2);font-weight:400}
#view-eng .bm-qual{background:var(--powder);border-left:6px solid var(--cobalt);padding:var(--s-3) var(--s-4);margin:var(--s-3) 0;font-size:var(--fs-2);line-height:1.45;color:var(--ink)}
#view-eng .bm-qual b{color:var(--cobalt)}
#view-eng .bm-flag{background:var(--blush);border-left:6px solid var(--vermilion);padding:var(--s-2) var(--s-4);margin:var(--s-3) 0;font-size:var(--fs-1);color:var(--ink)}
#view-eng .bm h3{font-size:var(--fs-3);color:var(--cobalt);margin:var(--s-5) 0 var(--s-2);letter-spacing:-.02em}
#view-eng .bm h3 .cap{font-size:var(--fs-0);letter-spacing:var(--track-caps);text-transform:uppercase;color:var(--vermilion);margin-right:8px}
#view-eng .bm .src{font-size:var(--fs-0);color:var(--ink-3);margin-top:4px}
#view-eng .bm .bm-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:var(--s-4);align-items:start}
#view-eng .bm .bm-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:1px;background:var(--rule-strong);border:var(--bw) solid var(--rule-strong);margin:var(--s-3) 0}
#view-eng .bm .bm-kpi{background:var(--paper);padding:var(--s-3)}
#view-eng .bm .bm-kpi b{display:block;font-size:var(--fs-4);color:var(--cobalt);letter-spacing:var(--track-tight);line-height:1}
#view-eng .bm .bm-kpi span{font-size:var(--fs-0);color:var(--ink-2)}
#view-eng .bm .bm-chart{width:100%;height:230px;background:var(--paper);border:var(--bw) solid var(--rule)}
#view-eng .bm .bm-three{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:var(--s-3)}
#view-eng .bm .bm-card{border:var(--bw) solid var(--rule-strong);padding:var(--s-3);background:var(--paper);font-size:var(--fs-1)}
#view-eng .bm .bm-card h4{font-size:var(--fs-1);color:var(--cobalt);margin-bottom:4px}
#view-eng .bm table{width:100%;border-collapse:collapse;font-size:var(--fs-1)}
#view-eng .bm th,#view-eng .bm td{text-align:left;vertical-align:top;padding:5px 8px;border-bottom:var(--bw) solid var(--rule)}
#view-eng .bm th{font-size:var(--fs-0);letter-spacing:var(--track-caps);text-transform:uppercase;color:var(--ink-2)}
#view-eng .bm td.id{font-weight:700;color:var(--cobalt);white-space:nowrap}
#view-eng .bm details.bm-sub{margin-top:var(--s-2)}
#view-eng .bm details.bm-sub>summary{cursor:pointer;font-size:var(--fs-1);font-weight:700;color:var(--cobalt)}
#view-eng .bm ul{margin:4px 0 0 18px;font-size:var(--fs-1)}
#view-eng .bm svg text{font-family:var(--font)}
#view-eng .bm .bm-scroll{overflow-x:auto}`;

  function benchData() { const d = window.PMI_BENCHMARK_DATA; return d && d.summary ? d : null; }

  function benchHTML(B) {
    const S = B.summary, C = B.coverage;
    const kp = (n, t) => `<div class="bm-kpi"><b>${n}</b><span>${t}</span></div>`;
    const ifaceLine = rv => { const [n, o] = String(S[rv].ifaces).split(" / "); return `${o} of ${n}`; };
    const kpis = ["V1", "V2"].map(rv => { const s = S[rv]; return kp(`${s.matched} / ${s.expAct}`, `${rv} activities matched; ${s.missing} missing, ${s.extra} additional`) + kp(`${s.direct} / ${s.expEdges}`, `${rv} edges direct; ${s.reach} reachable-only, ${s.rev} reversed, ${s.miss} missing`) + kp(ifaceLine(rv), `${rv} interfaces with their own complete joint chain`); }).join("");
    const rcRows = B.corrections.map(r => `<tr><td class="id">${esc(r.id)}</td><td><b>${esc(r.rule)}</b></td><td>${esc(r.fix)}${r.notes ? `<br><span class="muted">${esc(r.notes)}</span>` : ""}</td><td class="mono">${esc(r.closes)}</td></tr>`).join("");
    const ep = B.cases.positive.map(c => `<tr><td class="id">${esc(c[0])}</td><td><b>${esc(c[1])}</b><br><span class="muted">${esc(c[2])}</span></td><td>${esc(c[3])}</td></tr>`).join("");
    const en = B.cases.negative.map(c => `<tr><td class="id">${esc(c[0])}</td><td>${esc(c[1])}</td></tr>`).join("");
    const ifRows = B.interfaces.map(i => `<tr><td class="mono">${esc(i.v)}:${esc(i.id)}</td><td>${esc(i.o)}</td><td>${esc(i.el)}</td><td class="mono">${esc(i.b)}</td><td>${i.p1 ? "yes" : "no"}</td><td>${i.p1n ? "yes" : "no"}</td><td>${i.own ? "yes" : "no"}${i.amb ? " (attribution ambiguous)" : ""}</td></tr>`).join("");
    const srcCards = [
      ["A · Production untimed compiler", "Stored observation: 0 cross-element edges in V1 and V2 (lifecycle 27, package-local 49, all within one element); consistent with the reported 0 of 8 horizontal bounds reachable per revision. Reported stored observation; production compiler not re-run (neither by the reviewer nor by the exporter).", "chip blocked"],
      ["B · Isolated dependency correction", "16 (V1) and 20 (V2) declared directed edges equal the reviewer's reference sets; 16 and 24 interface bounds identical; 8 of 8 horizontal bounds reachable per revision, all transitive. Reachability only, no joint chain. NOT promoted; execution not authorized; no executable joint nodes.", "chip pending"],
      ["C · Autonomous generation", "Engine produces 81 activities and 108 edges in both V1 and V2 (graphs identical). Its self-check reports acyclic and no contradictions, but that checks only its own graph, not the declarations.", "chip info"]];
    return `<details class="bm" id="eng-bm" ${benchOpen ? "open" : ""}>
      <summary>Independent engineering benchmark <small>Nandini Rathod, Teammate B · 2026-12-02 · hypothetical S4 fixture</small></summary>
      <div class="bm-qual"><b>Independently reported benchmark</b> (Nandini Rathod, Teammate B, 2026-12-02) against the S4 nine-element controlled model, hypothetical fixture. It applies to the autonomous engine version bound in the validation export (<span class="mono">pmi-construction-generation/1</span>, rules <span class="mono">pmi-rc-rules/0.1</span>), <b>NOT</b> to arbitrary uploaded models. Coverage ratios are structural comparison counts, not machine-learning accuracy. <b>Computational functionality is demonstrated; engineering validation is not achieved.</b></div>
      <div class="bm-flag"><b>Static, source-cited reference data.</b> Figures are copied from the reviewer's workbook, not computed by this application, and are independent of the revision selector above. No check is marked as passed; approvals stay pending (88); AP-TOL unset.</div>
      <div class="bm-kpis">${kpis}</div>
      <p class="src">Source: ${esc(B.summarySrc)} · archive sha256 <span class="mono">${esc(B.meta.archiveSha256.slice(0, 16))}…</span> · ${esc(B.meta.crossCheck)}</p>

      <h3><span class="cap">A</span>Activities: matched, missing, additional</h3>
      <div id="bm-ch-a" class="bm-chart" role="img" aria-label="Stacked bars of matched, missing and additional activities for V1 and V2"></div>
      <p class="src">Expected = matched + missing (V1 ${S.V1.matched}+${S.V1.missing}=${S.V1.expAct}; V2 ${S.V2.matched}+${S.V2.missing}=${S.V2.expAct}). Engine generated = matched + additional (${S.V1.matched}+${S.V1.extra}=${S.V1.gen}, both revisions). All missing activities are JOINT_PREPARATION / JOINT_INSPECTION; the additional ones are the 10 TEMP_SUPPORT items (the reference folds props into FORM and STRIP). In V2, 8 of the matched joint nodes have ambiguous attribution (no interface IDs). Source: sheet Summary, Activities.</p>

      <h3><span class="cap">B</span>Dependencies against the reviewer's expected graph</h3>
      <div id="bm-ch-b" class="bm-chart" role="img" aria-label="Stacked bars of direct, reachable-only, reversed and missing dependencies for V1 and V2"></div>
      <p class="src">V1 ${S.V1.direct}+${S.V1.reach}+${S.V1.rev}+${S.V1.miss}=${S.V1.expEdges}; V2 ${S.V2.direct}+${S.V2.reach}+${S.V2.rev}+${S.V2.miss}=${S.V2.expEdges}. Missing = endpoint node absent (${S.V1.missEnd} V1, ${S.V2.missEnd} V2) + endpoints exist but no path (${S.V1.missNoPath} V1, ${S.V2.missNoPath} V2). The engine also emits ${S.V1.extraEdges} extra edges per revision: ${S.V1.conflict} conflict with the expected order (cycle), ${S.V1.benign} benign, ${S.V1.review} need review. V1 and V2 engine graphs are identical (${S.V1.engineEdges} edges). Source: sheet Summary, Dependencies_expected, Engine_extra_edges.</p>

      <h3><span class="cap">C</span>Interface-chain coverage: reachable versus own complete joint chain</h3>
      <div id="bm-ch-c" class="bm-chart" style="height:280px" role="img" aria-label="Grouped bars of reachable and own-chain interfaces by orientation and revision"></div>
      <p class="src">Horizontal: ${C.V1_horizontal.reach} of ${C.V1_horizontal.n} bounds reachable in each revision, ${C.V1_horizontal.own} with their own chain (the 4 column-slab joints). Vertical STRIP to FORM: ${C.V1_vertical.reach} of ${C.V1_vertical.n} (V1), ${C.V2_vertical.reach} of ${C.V2_vertical.n} (V2) reachable, none with joint operations. Totals: ${ifaceLine("V1")} (V1), ${ifaceLine("V2")} (V2) interfaces with their own complete chain. Source: ${esc(B.coverageSrc)}.</p>
      <details class="bm-sub"><summary>All 40 interface rows</summary><div class="bm-scroll"><table><thead><tr><th>Interface</th><th>Orientation</th><th>Elements</th><th>Declared bound</th><th>Reachable</th><th>Reachable without any joint node</th><th>Own complete chain</th></tr></thead><tbody>${ifRows}</tbody></table></div></details>

      <h3><span class="cap">D</span>Why endpoint reachability does not establish joint completeness</h3>
      <div class="bm-grid"><div>${benchDiagram()}</div>
      <div><p style="font-size:var(--fs-1)">Reachability only asks whether <i>some</i> path links two events. For a beam-slab interface such as B01-S01 the bound <b>RELEASE &rarr; POUR</b> is satisfied through the support edge into slab FORM and the slab's own sequence, with no joint operation at all.</p>
      <p style="font-size:var(--fs-1);margin-top:6px">The reviewer reports that <b>every one</b> of the 8 horizontal bounds per revision is still reachable with all joint nodes removed, so reachability carries no joint evidence. A methodology needs each interface's own preparation and inspection between the right events, attributable by interface ID: met for 4 of ${ifaceLine("V1").split(" of ")[1]} (V1) and 4 of ${ifaceLine("V2").split(" of ")[1]} (V2).</p>
      <p class="src">Schematic of the reviewer's finding, not an engine export. Source: 01_BENCHMARK_FINDINGS_REPORT.md; sheet Interface_coverage column "P1 reachable without any joint node".</p></div></div>

      <h3><span class="cap">E</span>Engineering correction register <span class="chip pending">proposed by independent reviewer; not implemented; not approved</span></h3>
      <div class="bm-scroll"><table><thead><tr><th>ID</th><th>Engine rule</th><th>Recommended engineering correction (reviewer's wording)</th><th>Closes</th></tr></thead><tbody>${rcRows}</tbody></table></div>
      <p class="src">Engineering reasoning only; the reviewer did not read the engine source or change any rule. Source: ${esc(B.correctionsSrc)}.</p>

      <h3><span class="cap">F</span>Graph sources kept distinct</h3>
      <div class="bm-three">${srcCards.map(c => `<div class="bm-card"><h4>${c[0]}</h4><span class="${c[2]}">${c[0].startsWith("B") ? "not promoted" : c[0].startsWith("A") ? "stored observation, not re-run" : "self-check only"}</span><p style="margin-top:6px">${esc(c[1])}</p></div>`).join("")}</div>
      <p class="src">Source: ${esc(B.sourcesSrc)}.</p>

      <h3><span class="cap">G</span>Acceptance cases <span class="chip info">expected-behaviour reference</span></h3>
      <p class="muted" style="font-size:var(--fs-1)">Expected-behaviour reference; no case is marked PASS; developer diagnostics are reported separately. The right-hand column quotes the reviewer's own note on the engine output she examined; it is not a PMI test result.</p>
      <div class="bm-grid"><div class="bm-scroll"><table><thead><tr><th>Positive</th><th>Expected behaviour</th><th>Reviewer's note</th></tr></thead><tbody>${ep}</tbody></table></div>
      <div class="bm-scroll"><table><thead><tr><th>Negative</th><th>Must not happen</th></tr></thead><tbody>${en}</tbody></table></div></div>
      <p class="src">Source: ${esc(B.cases.src)}.</p>

      ${juryFindingsHTML()}

      <h3><span class="cap">H</span>What the report says was NOT verified</h3>
      <ul><li>Engine code and rule library: not read.</li><li>The 97 unit tests and 32 browser checks: not re-run.</li><li>The production compiler: not re-executed. <b>Reported stored observation; production compiler not re-run.</b></li><li>Contact-detection internals; any timing, cost or approval.</li><li>The reference itself is hypothetical, derived from the declared v5 workbook and the R1 rev2, R2 and DRAFT2 declarations.</li></ul>
      <p class="src">Source: 01_BENCHMARK_FINDINGS_REPORT.md, section "Not verified". Nothing here approves, certifies or authorizes anything.</p>
    </details>`;
  }

  /* ---------- Jury comparison package (reviewer, 2 Dec 2026): findings kept apart by evidence level ---------- */
  let juryLoadTried = false;
  function juryData() { const d = window.PMI_JURY_FINDINGS; return d && d.groups ? d : null; }
  function juryFindingsHTML() {
    const J = juryData();
    if (!J) {
      if (!juryLoadTried) { juryLoadTried = true; const sc = document.createElement("script"); sc.src = "/js/jury_findings_data.js"; sc.onload = () => { if (juryData()) render(); }; document.head.appendChild(sc); }
      return `<h3><span class="cap">I</span>Findings by evidence level</h3><div class="bm-flag">The jury comparison data file (js/jury_findings_data.js) is not available, so no classified findings are shown.</div>`;
    }
    const tab = (list, cols) => `<div class="bm-scroll"><table><thead><tr>${cols.map(c => `<th>${esc(c[0])}</th>`).join("")}</tr></thead><tbody>${list.map(r => `<tr>${cols.map(c => `<td${c[1] === "id" ? ' class="id"' : ""}>${esc(r[c[1]] ?? "")}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    const H = J.headline;
    return `<h3><span class="cap">I</span>Findings by evidence level <span class="chip pending">independent reviewer · 2 Dec 2026 · not an approval</span></h3>
      <p class="muted">Kept apart as the reviewer classified them: <b>A, demonstrated graph defects (${J.groups.A.length})</b> are checkable in the exported graph against the declared model; <b>B, methodology recommendations (${J.groups.B.length})</b> rest on the reviewer's independent expected methodology; <b>C, unresolved engineering decisions (${J.groups.C.length})</b> are open inputs. Nothing is assumed or approved.</p>
      <div class="bm-flag"><b>Basis.</b> ${esc(J.meta.basis)}. Headline: ${H.matched} activities matched per revision; ${H.missingV1} missing in V1 and ${H.missingV2} in V2 (joint preparation and inspection); ${H.additional} additional temporary-support activities per revision (accepted as a granularity difference; their ordering is a defect); ${H.direct} direct dependency matches; ${H.engineExtras} engine edges not in the reference (${esc(H.engineExtrasSplit)}); interface chains ${esc(H.chainsV1)} (V1) and ${esc(H.chainsV2)} (V2). Horizontal bounds: ${esc(H.horizontal)}. Vertical bounds: ${esc(H.vertical)}. Endpoint reachability is not complete joint coverage.</div>
      <h4>A · Demonstrated graph defects</h4>${tab(J.groups.A, [["ID", "id"], ["Finding", "finding"], ["Evidence basis", "basis"], ["Risk", "risk"], ["Status", "status"]])}
      <p class="src"><b>A9</b> is a stored observation: <b>Reported stored observation; production compiler not re-run.</b></p>
      <h4>B · Methodology-specific recommendations <span class="muted">(depend on the open decisions in C)</span></h4>${tab(J.groups.B, [["ID", "id"], ["Recommendation", "finding"], ["Reference", "refs"], ["Status", "status"]])}
      <h4>C · Unresolved engineering decisions</h4>${tab(J.groups.C, [["ID", "id"], ["Decision", "finding"], ["Status", "status"]])}
      <p class="src">Source: ${esc(J.meta.package)} (sha256 <span class="mono">${esc(J.meta.package_sha256.slice(0, 16))}…</span>), sheet Classification of 04_FINDINGS_CLASSIFICATION.xlsx; headline figures asserted against 01_JURY_COMPARISON_VISUALS.pptx at build time. These figures concern the historical S4 engine export, not an uploaded model and not a new build. The expected graph and methodology are not engine input. Not verified by the reviewer: engine code, 97 unit tests, 32 browser checks, a production-compiler re-run.</p>`;
  }

  function benchDiagram() {
    const box = (x, y, w, t, cls) => `<rect x="${x}" y="${y}" width="${w}" height="30" fill="${cls === "joint" ? "none" : cls === "pour" ? "#173CCB" : "#FAF9F5"}" stroke="${cls === "joint" ? "#EF382D" : "#173CCB"}" stroke-width="${cls === "joint" ? 1.5 : 2}" ${cls === "joint" ? 'stroke-dasharray="5 4"' : ""}/><text x="${x + w / 2}" y="${y + 19}" text-anchor="middle" font-size="11" font-weight="700" fill="${cls === "pour" ? "#FAF9F5" : cls === "joint" ? "#B3261E" : "#0E1A4D"}">${t}</text>`;
    const arr = (x1, y, x2, col) => `<line x1="${x1}" y1="${y}" x2="${x2 - 6}" y2="${y}" stroke="${col}" stroke-width="2"/><path d="M${x2} ${y} l-7 -4 v8z" fill="${col}"/>`;
    return `<svg viewBox="0 0 520 290" width="100%" role="img" aria-label="A RELEASE to POUR path through slab FORM with no joint nodes still reaches the endpoint" style="background:#FAF9F5;border:1px solid rgba(23,60,203,.22);max-width:640px">
      <text x="10" y="20" font-size="11" font-weight="700" fill="#173CCB" letter-spacing="1">BEAM-SLAB INTERFACE, e.g. B01-S01 (horizontal)</text>
      ${box(10, 36, 96, "B01 RELEASE")}${arr(106, 51, 150, "#173CCB")}${box(150, 36, 84, "S01 FORM")}${arr(234, 51, 262, "#173CCB")}
      <text x="298" y="55" text-anchor="middle" font-size="11" fill="#3A4784">slab sequence</text>${arr(332, 51, 398, "#173CCB")}${box(398, 36, 96, "S01 POUR", "pour")}
      <text x="10" y="92" font-size="11" fill="#0E1A4D">Path exists: the bound is REACHABLE, yet no joint node is on it.</text>
      <text x="10" y="108" font-size="11" fill="#3A4784">Support edge into slab FORM, then the slab's own chain. Reported: still</text><text x="10" y="122" font-size="11" fill="#3A4784">reachable with all joint nodes removed.</text>
      <line x1="10" y1="136" x2="510" y2="136" stroke="rgba(23,60,203,.35)"/>
      <text x="10" y="156" font-size="11" font-weight="700" fill="#B3261E" letter-spacing="1">ITS OWN JOINT CHAIN (absent for beam-slab)</text>
      ${box(10, 168, 96, "B01 RELEASE")}${arr(106, 183, 134, "#EF382D")}${box(134, 168, 104, "JOINT_PREP", "joint")}${arr(238, 183, 266, "#EF382D")}${box(266, 168, 112, "JOINT_INSPECT", "joint")}${arr(378, 183, 398, "#EF382D")}${box(398, 168, 96, "S01 POUR", "pour")}
      <text x="10" y="226" font-size="11" fill="#0E1A4D">Present for the 4 column-slab joints only (C01..C04 / S01).</text>
      <text x="10" y="242" font-size="11" fill="#0E1A4D">The 4 beam-slab joints have no chain of their own; each beam</text>
      <text x="10" y="258" font-size="11" fill="#0E1A4D">RELEASE feeds every column-slab JOINT_PREP instead (16 edges).</text>
    </svg>`;
  }

  const PLX = { font: { family: "Helvetica Neue, Helvetica, Arial, sans-serif", size: 12, color: "#0E1A4D" }, paper_bgcolor: "#FAF9F5", plot_bgcolor: "#FAF9F5", barmode: "stack", showlegend: true, legend: { orientation: "h", y: -0.22, font: { size: 11 } }, margin: { l: 44, r: 16, t: 10, b: 52 }, xaxis: { gridcolor: "rgba(23,60,203,.15)", zeroline: false }, yaxis: { automargin: true, autorange: "reversed" } };
  function bars(id, defs, cats, extra) {
    const el = root.querySelector(id); if (!el) return;
    if (!window.Plotly) { el.innerHTML = `<p class="muted" style="padding:12px">Chart library not loaded; figures are listed in the text below.</p>`; return; }
    const traces = defs.map(d => ({ type: "bar", orientation: d.h === false ? "v" : "h", name: d.name, y: d.h === false ? d.vals : cats, x: d.h === false ? cats : d.vals, marker: { color: d.color, line: { color: d.line || d.color, width: 1.5 } }, text: d.vals.map(String), textposition: (extra && extra.barmode === "group") ? "outside" : "inside", cliponaxis: false, insidetextanchor: "middle", textfont: { color: d.tc || "#0E1A4D", size: 12 }, hovertemplate: `%{${d.h === false ? "x" : "y"}} · ${d.name}: %{text}<extra></extra>` }));
    Plotly.react(el, traces, Object.assign({}, PLX, extra || {}), { displayModeBar: false, responsive: true, staticPlot: false });
  }
  function drawBenchCharts(B) {
    const S = B.summary, C = B.coverage, cats = ["V1", "V2"];
    bars("#bm-ch-a", [{ name: "Matched", vals: [S.V1.matched, S.V2.matched], color: "#173CCB", tc: "#FAF9F5" }, { name: "Missing (joint prep / inspection)", vals: [S.V1.missing, S.V2.missing], color: "#EF382D", tc: "#FAF9F5" }, { name: "Additional (TEMP_SUPPORT)", vals: [S.V1.extra, S.V2.extra], color: "#FFC6BF", line: "#EF382D" }], cats);
    bars("#bm-ch-b", [{ name: "Direct edge", vals: [S.V1.direct, S.V2.direct], color: "#173CCB", tc: "#FAF9F5" }, { name: "Reachable only", vals: [S.V1.reach, S.V2.reach], color: "#C8D6FF", line: "#173CCB" }, { name: "Direction reversed", vals: [S.V1.rev, S.V2.rev], color: "#FFC6BF", line: "#EF382D" }, { name: "Missing", vals: [S.V1.miss, S.V2.miss], color: "#EF382D", tc: "#FAF9F5" }], cats);
    const cc = ["V1 horizontal (8)", "V1 vertical (8)", "V2 horizontal (8)", "V2 vertical (16)"], k = ["V1_horizontal", "V1_vertical", "V2_horizontal", "V2_vertical"];
    bars("#bm-ch-c", [{ name: "Declared bound reachable", vals: k.map(x => C[x].reach), color: "#C8D6FF", line: "#173CCB" }, { name: "Own complete joint chain", vals: k.map(x => C[x].own), color: "#173CCB", tc: "#FAF9F5" }], cc, { barmode: "group", margin: { l: 120, r: 16, t: 10, b: 52 }, xaxis: { gridcolor: "rgba(23,60,203,.15)", zeroline: false, range: [0, 17], dtick: 2 } });
  }

  function mountBenchmark() {
    if (!document.getElementById("bm-style")) { const st = document.createElement("style"); st.id = "bm-style"; st.textContent = BENCH_CSS; document.head.appendChild(st); }
    const B = benchData();
    const holder = document.createElement("div"); holder.id = "eng-bm-holder";
    if (!B) {
      holder.innerHTML = `<details class="bm" id="eng-bm" open><summary>Independent engineering benchmark <small>data not loaded</small></summary><div class="bm-flag">The benchmark data file (js/benchmark_data.js) is not available, so no benchmark figures are shown.</div></details>`;
      if (!benchLoadTried) { benchLoadTried = true; const sc = document.createElement("script"); sc.src = "/js/benchmark_data.js"; sc.onload = () => { if (benchData()) render(); }; document.head.appendChild(sc); }
    } else holder.innerHTML = benchHTML(B);
    root.appendChild(holder);
    const nav = root.querySelector(".eng-nav"); if (nav) nav.insertAdjacentHTML("beforeend", `<a href="#eng-bm">Benchmark</a>`);
    const det = holder.querySelector("details.bm"); if (det) det.addEventListener("toggle", () => { benchOpen = det.open; if (det.open && B) drawBenchCharts(B); });
    if (B && benchOpen) drawBenchCharts(B);
    root.querySelectorAll('.eng-nav a[href="#eng-bm"]').forEach(a => a.addEventListener("click", ev => { ev.preventDefault(); const d = root.querySelector("details.bm"); if (d && !d.open) d.open = true; d?.scrollIntoView({ block: "start" }); }));
  }

  function render() {
    const s = P.state;
    if (s.project !== "s4") {
      root.innerHTML = `<div class="view-head"><div><div class="caps eyebrow">02 · Engineering Intelligence</div><h1>Engineering evidence unavailable</h1></div><span class="chip future">External upload</span></div>
        <div class="unavail" style="margin-top:var(--s-5)"><h2>No qualified engineering inputs exist for this model.</h2><p>The engineering evidence service covers only the registered S4 reinforced-concrete pair. An arbitrary uploaded IFC does not automatically have qualified quantities, packages, workforce assumptions or dependency declarations, so none are shown here and none are borrowed from S4.</p><p class="muted">Use Construction Intelligence for a geometry-derived untimed preview of this model, with its missing engineering inputs listed explicitly.</p></div>
        <p class="muted" style="margin-top:var(--s-4)">The independent engineering benchmark below is reviewer evidence about the registered S4 fixture. It is not an assessment of the uploaded model and is shown here so it stays reachable.</p>`;
      mountBenchmark();
      return;
    }
    if (error) { root.innerHTML = `<div class="view-head"><div><div class="caps eyebrow">02 · Engineering Intelligence</div><h1>Evidence service unavailable</h1></div></div><div class="errbox" style="margin-top:var(--s-5)"><b>${esc(error.message)}</b><p>The versioned engineering evidence could not be read. Nothing is shown rather than stale or transcribed figures.</p><button type="button" class="btn" id="eng-retry">Retry</button></div>`; root.querySelector("#eng-retry").onclick = load; return; }
    if (!data) { root.innerHTML = `<div class="view-head"><div><div class="caps eyebrow">02 · Engineering Intelligence</div><h1>Loading engineering evidence…</h1></div></div><div class="loading" aria-busy="true"><i></i><i style="width:80%"></i><i style="width:60%"></i></div>`; return; }
    const rev = s.revision, other = rev === "V1" ? "V2" : "V1", ctx = data.eng[rev].context, ed = data.eng[rev].data, rd = data.ready[rev].data;
    const missingBy = {}; for (const m of ed.missing_input_register) (missingBy[m.code] ||= []).push(m);
    const w = ed.workforce, crew = Object.entries(w.crews)[0];
    root.innerHTML = `
      <div class="view-head"><div><div class="caps eyebrow">02 · Engineering Intelligence</div><h1>What the engineers declared, and what the model can use</h1>
        <p class="lede">S4 reinforced-concrete frame, revision <b>${rev}</b>, from the versioned evidence service. Source <span class="mono">${esc(P.short(ctx.source_model_sha256, 12))}</span> · evidence ${esc(ctx.evidence_version)}.</p></div>
        <div style="display:flex;gap:8px;flex-wrap:wrap"><span class="chip blocked">Qualification: ${label(ed.qualification_status)}</span><span class="chip pending">Schedule eligible: ${rd.schedule_eligible ? "yes" : "no"}</span><span class="chip pending">Approvals pending</span></div></div>
      <nav class="eng-nav" aria-label="Sections"><a href="#eng-q">Quantities</a><a href="#eng-e">Elements</a><a href="#eng-d">Element evidence</a><a href="#eng-w">Workforce</a><a href="#eng-g">Dependencies</a><a href="#eng-m">Missing inputs</a><a href="#eng-r">Readiness</a></nav>
      <section class="eng-sec" id="eng-q"><h2>Quantities V1 → V2 <small>net concrete is calculated; formwork is hypothetical; reinforcement is synthetic</small></h2>${qtyTable(data.eng.V1, data.eng.V2)}</section>
      <section class="eng-sec" id="eng-e"><h2>Element-level quantities <small>select a row, or keep the element chosen in the model view</small></h2>${elementTable(rev, other)}</section>
      <section class="eng-sec" id="eng-d"><h2>Selected element evidence · ${rev}</h2>${elementDetail(rev)}</section>
      <section class="eng-sec" id="eng-w"><h2>Workforce assumptions <small>hypothetical crew, declared by the engineering team</small></h2><div class="split2">
        <section class="panel"><div class="panel-head"><h2>${esc(crew[0])}</h2><span class="chip pending">Hypothetical</span></div><div class="panel-body"><dl class="provrow"><dt>Contract</dt><dd>${esc(w.contract_version)}</dd><dt>Available crews</dt><dd>${esc(crew[1].available_crews)}</dd><dt>Composition</dt><dd>${Object.entries(crew[1].composition).map(([k, v]) => `${esc(k)} × ${esc(v)}`).join(" · ")}</dd></dl>${provBlock(crew[1].provenance)}</div></section>
        <section class="panel"><div class="panel-head"><h2>Productivity arithmetic</h2><span class="chip info">Per m² of formwork</span></div><div class="panel-body"><dl class="provrow">${Object.entries(ed.workforce_arithmetic).map(([k, v]) => `<dt>${label(k)}</dt><dd class="mono">${esc(v)}</dd>`).join("")}</dl><p class="muted" style="font-size:var(--fs-0);margin-top:6px">Arithmetic on declared inputs. It is not a duration or a schedule.</p><h4 class="group-h">Resource pools in the source register</h4><p style="font-size:var(--fs-1)">${ed.source_resource_register.map(r => `${esc(r.pool_id)} (${esc(r.category)}, capacity ${esc(r.capacity)})`).join(" · ")}</p></div></section></div></section>
      <section class="eng-sec" id="eng-g"><h2>Dependency declarations <small>production graph versus isolated correction candidate</small></h2>${depSection(rev)}</section>
      <section class="eng-sec" id="eng-m"><h2>Missing engineering inputs <small>${ed.missing_input_register.length} entries in ${rev}; none is filled with an assumed value</small></h2><table><thead><tr><th>Code</th><th>Entries</th><th>Examples</th></tr></thead><tbody>${Object.entries(missingBy).map(([c, rows]) => `<tr><td class="mono">${esc(c)}</td><td class="num">${rows.length}</td><td>${esc(rows[0].message)} <span class="muted mono">(${esc(rows[0].input_id)} · ${esc(rows[0].path)})</span></td></tr>`).join("")}</tbody></table>
        <p class="muted" style="margin-top:6px;font-size:var(--fs-1)">Concrete specification ${esc(ed.concrete_specification.specification_id)} (${esc(ed.concrete_specification.strength_designation)}) is a hypothetical common declaration; catalogue candidates: ${ed.concrete_specification.candidates.map(c => `${esc(c.code)} (${label(c.status)})`).join(", ")}.</p></section>
      <section class="eng-sec" id="eng-r"><h2>Readiness gates · ${rev}</h2><div class="gcards">${Object.entries(rd.gates).map(([k, g]) => `<div class="gcard"><b>${label(k)}</b><span class="chip ${g.state.includes("verified") ? "verified" : g.state.includes("blocked") ? "blocked" : "pending"}">${label(g.state)}</span><span class="muted">${esc(g.reason)}</span></div>`).join("")}</div>
        <div class="notice" style="margin-top:var(--s-3)"><b>Source provenance:</b> <span class="mono">${esc(ed.source_path)}</span> · sha256 <span class="mono">${esc(ed.source_sha256)}</span>. All 88 engineering approvals are pending; AP-TOL is unset. Nothing on this page is a duration, a cost or a schedule.</div></section>`;
    root.querySelectorAll("button.rowb").forEach(b => b.addEventListener("click", () => P.set({ selectedGid: b.dataset.gid }, "engineering-selection")));
    mountBenchmark();
  }

  P.on(type => { if (["project", "revision", "selectedGid"].includes(type)) render(); });
  window.PMIShell?.on((type, v) => { if (type === "view" && v === "eng" && P.state.project === "s4" && !data && !error) load(); });
  render();
  if (window.PMIShell?.state.view === "eng") load();
})();
