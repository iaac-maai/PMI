/* Project Lifecycle Intelligence (RIBA Plan of Work 2020). Stage 5 is the ACTUAL generated construction structure of the loaded models
   (phases, storeys, activities, dependency layers, IFC meshes). Everything else is labelled as an illustrative template or as unavailable.
   Nothing here is a schedule: bars sit on ORDINAL dependency layers, never on a time axis; no dates, durations, critical paths or percentages. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const RIBA = [
    { n: 0, name: "Strategic Definition", evidence: "unavailable", view: "No strategic brief, business case or site information has been supplied to PMI." },
    { n: 1, name: "Preparation and Briefing", evidence: "unavailable", view: "No project brief, site survey or feasibility information has been supplied. Only the file names and fingerprints of the loaded IFC models are known." },
    { n: 2, name: "Concept Design", evidence: "unavailable", view: "No concept or massing model has been supplied. The uploaded IFC is a construction-level model and is not presented as a Stage 2 concept." },
    { n: 3, name: "Spatial Coordination", evidence: "partial", view: "Spatial arrangement derived from the loaded IFC: elements coloured by storey. Only one discipline (structure) is present, so no interdisciplinary coordination can be shown." },
    { n: 4, name: "Technical Design", evidence: "partial", view: "Detailed model from the loaded IFC: elements coloured by IFC class, with authored quantities. No specifications or engineering approvals are supplied (88 approvals pending)." },
    { n: 5, name: "Manufacturing and Construction", evidence: "derived", view: "The generated construction sequence and progressive IFC geometry. Untimed: playback shows dependency-layer order, not elapsed time." },
    { n: 6, name: "Handover", evidence: "unavailable", view: "No handover, inspection or asset information has been supplied." },
    { n: 7, name: "Use", evidence: "partial", view: "The completed model geometry only. No operational, occupancy or maintenance information has been supplied." },
  ];
  const TEMPLATES = {
    0: ["Business case", "Strategic brief"], 1: ["Project brief", "Feasibility studies", "Site information"], 2: ["Concept design", "Initial cost information"],
    3: ["Coordinated design", "Design programme"], 4: ["Technical design", "Specialist design information"], 6: ["Handover and asset information", "Inspection and defects"], 7: ["Use and operation", "Post-occupancy evaluation"],
  };
  const EVIDENCE = { derived: "Derived from the loaded IFC (untimed)", partial: "Partly derived from the loaded IFC", unavailable: "Unavailable: no evidence supplied" };
  const R0_URL = "/api/v1/projects/r0-reference/5-minute/planning";
  const L = { key: null, side: "original", stage: 5, step: 0, sel: null, open: new Set(), filter: "", type: "", affected: false, source: "ifc", viewer: null, timer: null, tab: "explain", mode: "programme", prog: null, showProp: null, iso: "", diff: false, hide: false, r0: null, linked: null, built: false, scale: "fit", detail: "calendar" };
  const cache = new WeakMap();

  const snap = () => window.PMIConstruct?.snapshot?.() || { models: {}, impact: null };
  const model = () => snap().models[L.side] || null;
  const rev = () => (L.side === "original" ? "baseline" : "revised");

  function idx(m) {
    if (cache.has(m)) return cache.get(m);
    const actsByPhase = {}, elAct = {}, storeyEls = {}, types = new Set();
    for (const a of m.gen.activities) {
      (actsByPhase[a.phase_id] ||= []).push(a); types.add(a.type);
      for (const g of a.element_ids) (elAct[g] ||= []).push(a);
    }
    for (const e of m.gen.elements) if (e.storey_name) (storeyEls[e.storey_name] ||= []).push(e.global_id);
    const layer = a => m.layerOf[a.id] ?? 0;
    for (const k in actsByPhase) actsByPhase[k].sort((p, q) => layer(p) - layer(q) || String(p.name).localeCompare(String(q.name)));
    const range = acts => acts.length ? [Math.min(...acts.map(layer)), Math.max(...acts.map(layer))] : [0, 0];
    const storeyActs = {};
    for (const s in storeyEls) { const set = new Set(); for (const g of storeyEls[s]) for (const a of elAct[g] || []) set.add(a); storeyActs[s] = [...set].sort((p, q) => layer(p) - layer(q)); }
    const out = { actsByPhase, elAct, storeyEls, storeyActs, types: [...types].sort(), layer, range, storeys: window.PMIViewer3D.storeyOrder(m) };
    cache.set(m, out); return out;
  }
  const elementsOf = sel => {
    const m = model(); if (!m || !sel) return null; const ix = idx(m);
    if (sel.kind === "element") return new Set([sel.id]);
    if (sel.kind === "phase") return new Set(m.phase[sel.id]?.element_ids || []);
    if (sel.kind === "storey") return new Set(ix.storeyEls[sel.id] || []);
    if (sel.kind === "activity") return new Set(m.act[sel.id]?.element_ids || []);
    return null;
  };

  const STATUS = { completed: ["✓ Completed", "done"], in_progress: ["● In progress", "now"], not_started: ["○ Not started", "todo"], on_hold: ["⏸ On hold", "hold"], awaiting_review: ["◐ Awaiting review", "review"], not_applicable: ["– Not applicable", "na"] };
  const MEM = () => window.PMIMemory?.state?.() || {};
  const canEdit = () => window.PMIMemory?.role?.() === "project_manager";            // lifecycle and programme are the project manager's records
  const canTasks = () => ["professional", "project_manager"].includes(window.PMIMemory?.role?.());

  async function loadLifecycle() { try { L.lc = MEM().project ? await window.PMIMemory.lifecycle() : null; L.prog = MEM().project ? await window.PMIMemory.api("GET", `/projects/${MEM().project}/programme`) : null; } catch { L.lc = null; L.prog = null; } renderRail(); renderGantt(); renderSide(); }
  async function saveLifecycle(body) { try { await window.PMIMemory.api("POST", `/projects/${MEM().project}/lifecycle`, { ...body, actor: sessionStorage.getItem("pmi-actor") || undefined }); await loadLifecycle(); } catch (e) { $("lc-rail-note").textContent = e.message; } }

  /** Stage in which the compared (revised) design was introduced: recorded at submission, never rewritten by the current stage selection. */
  function introducedStage() {
    const m = MEM(), open = m.open, revs = m.data?.revisions || [];
    const r = open ? revs.find(x => x.revision_id === open.b) : revs.at(-1);
    return r ? { stage: +r.riba_stage, rev: r.revision_id, file: r.filename } : null;
  }

  function renderRail() {
    const head = $("lc-rail-head"), rail = $("lc-rail"), note = $("lc-rail-note"); if (!rail) return; head.replaceChildren(); rail.replaceChildren();
    const lc = L.lc, hasProject = !!MEM().project;
    head.append(el("h2", "Project stage context"), el("span", "Declared by the project manager · not verified progress · never inferred from IFC geometry", "muted"));
    if (hasProject && canEdit()) { const sc = el("button", "Load Stage 2 demonstration scenario", "btn"); sc.id = "lc-scenario"; sc.type = "button"; sc.onclick = () => saveLifecycle({ scenario: "stage2_demo", note: "Stage 2 demonstration scenario (operator-declared)" }); head.append(sc); }
    if (hasProject && canEdit()) { const tg = el("button", "Edit stage status", "btn"); tg.id = "lc-edit-toggle"; tg.type = "button"; tg.setAttribute("aria-pressed", String($("lc-rail-wrap").classList.contains("editing"))); tg.onclick = () => { const on = $("lc-rail-wrap").classList.toggle("editing"); tg.setAttribute("aria-pressed", String(on)); }; head.append(tg); }
    if (!hasProject) { rail.append(el("li", "No Project Memory project is selected: stage context is stored with a project. Select or create one in Project Memory.", "lc-rail-empty")); note.textContent = ""; return; }
    const imp = impactByStage();
    for (let i = 0; i < 8; i++) {
      const st = lc?.declared ? lc.statuses[String(i)] : null, [lab, cls] = STATUS[st] || ["Not declared", "na"], li = el("li", undefined, `lc-rail-item ${cls}${lc?.focal_stage === i ? " focal" : ""}`); li.dataset.stage = i;
      if (lc?.focal_stage === i) li.append(el("div", "▶ CURRENT STAGE", "lc-cur"));
      const b = el("button", undefined, "lc-rail-main"); b.type = "button"; b.append(el("b", `Stage ${i}`), el("span", RIBA[i].name), el("em", lab)); b.onclick = () => { L.stage = i; L.sel = null; L.tab = "explain"; syncTabs(); renderGantt(); applyView(); renderSide(); };
      li.append(b);
      if (imp[i]) li.append(el("div", (STATUS[st] ? STATUS[st][0].replace(/^\S+\s/, "") : "Status not declared") + " — " + imp[i].short, "lc-rail-rec"));
      if (canEdit()) {
        const sel = el("select"); sel.setAttribute("aria-label", `Stage ${i} status`); sel.dataset.stage = i; for (const k of Object.keys(STATUS)) sel.append(new Option(STATUS[k][0].replace(/^\S+\s/, ""), k)); sel.value = st || "not_started";
        sel.onchange = () => { if (sel.value !== "completed") return saveLifecycle({ statuses: { [i]: sel.value } });
          window.PMIPM.state().stage = i; window.PMIShell.show("pm"); };   // completion needs a rationale: recorded in the stage form
        const f = el("button", lc?.focal_stage === i ? "Current" : "Set current", "btn quiet"); f.type = "button"; f.dataset.focal = i; f.disabled = lc?.focal_stage === i; f.onclick = () => saveLifecycle({ focal_stage: i });
        const row = el("div", undefined, "lc-rail-edit"); row.append(sel, f); li.append(row);
      }
      rail.append(li);
    }
    const it = introducedStage();
    note.textContent = (lc?.declared ? `Declared ${lc.updated_utc?.slice(0, 16).replace("T", " ")} by ${lc.actor} (${lc.actor_kind === "unknown" ? "unknown" : "declared, not authenticated"}); ${lc.history_entries} change(s) logged. ` : "No stage status declared yet. ") + (it ? `The compared revision (${it.rev}) was introduced at Stage ${it.stage} · ${RIBA[it.stage]?.name}; this is recorded with the revision and does not change when the current stage is edited.` : "");
  }

  // ---- stage-by-stage revision impact (rule-based review recommendations, not delays or obligations; one shared rule table) --------------------
  function revisionFacts() {
    const s = snap(); if (!s.models.revised) return null;
    const a = s.models.original, b = s.models.revised;
    if (a.gen.binding.model_sha256 === b.gen.binding.model_sha256) return { identical: true };
    const df = window.PMIViewer3D.diffModels(a, b), sa = idx(a).storeys, sb = idx(b).storeys;
    const storeysAdded = sb.filter(x => !sa.includes(x)), storeysRemoved = sa.filter(x => !sb.includes(x)), n = df.counts;
    if (!n.added && !n.removed && !n.modified && !storeysAdded.length && !storeysRemoved.length) return { identical: true, geometryIdentical: true };
    return { df, storeysAdded, storeysRemoved, counts: n, changed: [...df.revised].filter(([, v]) => v !== "unchanged").map(([k]) => k).concat([...df.baseline].filter(([, v]) => v === "removed").map(([k]) => k)) };
  }
  function impactByStage() {
    const f = revisionFacts(); if (!f || f.identical) return {};
    const intro = introducedStage()?.stage ?? L.lc?.focal_stage ?? null, storeyChange = !!(f.storeysAdded.length || f.storeysRemoved.length);
    const all = window.PMIRequests.stageImpact({ identical: false, storeyChange, elementChange: true, unresolved: !!snap().impact?.data?.counts?.unresolved }, intro), out = {};
    for (const [k, v] of Object.entries(all)) {
      if (v.code === "none") continue; const i = +k;
      const kind = i === 5 ? "generated" : v.code === "confirmed" ? "direct" : v.code === "reassess" ? "reassess" : "upcoming";
      const short = kind === "direct" ? "design change introduced here" : kind === "reassess" ? "reassessment recommended" : kind === "generated" ? "confirmed scope change" : "potential impact";
      out[i] = { text: v.why, kind, short, code: v.code, label: v.label, rule: v.rule };
    }
    return out;
  }
  const raciFor = n => {
    const row = (MEM().raci?.matrix || []).find(r => r.level === "stage" && r.item_key === String(n));
    const tpl = window.PMIMemory?.template?.[n] || {};
    const cells = row ? row.cells : tpl, who = k => Object.keys(cells).filter(r => cells[r] === k).join(", ") || "not set";
    return { r: who("R"), a: who("A"), source: row ? "RACI register" : "proposed template (not contractual)" };
  };
  const taskStatusFor = n => { const t = (MEM().tasks || []).filter(x => +x.riba_stage === n); return t.length ? `${t.length} review task(s): ` + [...new Set(t.map(x => x.status))].join(", ").replaceAll("_", " ") : "No review task proposed yet"; };

  function renderImpact(body, m) {
    const s = snap(); body.append(el("h3", "Revision impact by RIBA stage"));
    const f = revisionFacts();
    if (!s.models.revised) { body.append(el("p", "Compare two revisions to build the register. Select two stored revisions in Project Memory, or compare two IFC files in Model Intelligence.", "muted")); return; }
    if (f.identical) { body.append(el("div", "Identical revisions", "chip info"), el("p", f.geometryIdentical ? "The two models have identical geometry: no revision impact recommendation is generated." : "The two files are byte-identical: no new revision, no impact and no review recommendation is generated."), el("p", "Nothing was recorded as a revision-impact finding.", "muted")); return; }
    const it = introducedStage(), data = s.impact?.data, imp = impactByStage(), lcm = L.lc;
    body.append(el("p", it ? `Triggering revision: ${it.rev} (${it.file}), introduced at Stage ${it.stage} · ${RIBA[it.stage].name}. Compared with the original baseline.` : `Triggering change: ${s.models.original.gen.model.name} → ${s.models.revised.gen.model.name}. The stage of introduction is not recorded (revision not registered in Project Memory).`, "lc-trigger"));
    const sec = (t, tag, c) => { body.append(el("h4", t)); if (tag) body.append(el("div", tag, c || "chip verified")); };
    sec("A · Observed changes", "Deterministic computation");
    facts(body, [["Elements added", f.counts.added], ["Elements removed", f.counts.removed], ["Elements modified", f.counts.modified], ["Storeys added", f.storeysAdded.join(", ") || "none"], ["Storeys removed", f.storeysRemoved.join(", ") || "none"]]);
    const added = [...f.df.revised].filter(([, v]) => v === "added").map(([k]) => k).slice(0, 10);
    if (added.length) { const ul = el("ul"); for (const g of added) { const e = s.models.revised.el[g], li = el("li"); li.append(link(`${e?.short_id || g} · ${e?.ifc_class || ""}`, () => { L.side = "revised"; L.diff = true; L.stage = 5; L.step = s.models.revised.N; refreshAll(); selectElement(g); })); ul.append(li); } body.append(el("p", "First added elements (select to see them in 3D and in the programme):", "muted"), ul); }
    sec("B · Stage-by-stage review recommendations", "Rule-based review recommendation · not a delay, not a contractual obligation", "chip pending");
    const t = el("table", undefined, "lc-imp"); const hr = el("tr"); ["Stage", "Status → recommendation", "Why / evidence", "Responsible", "Accountable", "Review status"].forEach(x => hr.append(el("th", x))); t.append(hr);
    for (let i = 0; i < 8; i++) {
      const r = imp[i], st = lcm?.declared ? lcm.statuses[String(i)] : null, tr = el("tr"); tr.dataset.stage = i; const ra = raciFor(i);
      tr.append(el("td", `${i} · ${RIBA[i].name}`));
      if (!r) { tr.append(el("td", `${st ? STATUS[st][0].replace(/^\S+\s/, "") : "Status not declared"} — no recommendation triggered`), el("td", "No rule matched the observed changes.", "muted"), el("td", "—"), el("td", "—"), el("td", "—")); t.append(tr); continue; }
      const lab = `${st ? STATUS[st][0].replace(/^\S+\s/, "") : "Status not declared"} — ${r.short}`;
      tr.append(el("td", lab, `lc-k ${r.kind}`), el("td", `${r.text}. Rule ${r.rule}; triggered by ${it ? it.rev : "the compared revision"}; ${f.counts.added} added / ${f.counts.modified} modified / ${f.counts.removed} removed element(s)${f.storeysAdded.length ? `, storey ${f.storeysAdded.join(", ")} added` : ""}.${r.kind === "reassess" && st === "completed" ? " The completed stage is NOT reopened automatically." : ""}`),
        el("td", ra.r), el("td", ra.a), el("td", taskStatusFor(i) + (ra.source.startsWith("proposed") ? " · roles: " + ra.source : "")));
      t.append(tr);
    }
    const wrap = el("div", undefined, "lc-imp-wrap"); wrap.append(t); body.append(wrap);
    const mem = MEM();
    if (mem.open && canTasks()) { const b = el("button", "Propose review tasks into the RACI register", "btn primary"); b.type = "button"; b.id = "lc-propose"; b.onclick = async () => { try { const r = await window.PMIMemory.api("POST", `/projects/${mem.open.project}/comparisons/${mem.open.comparison_id}/tasks`, {}); await window.PMIMemory.reload(); body.replaceChildren(); renderImpact(body, m); body.append(el("p", `${r.created} task(s) proposed (rule-based, nobody assigned).`, "muted")); } catch (e) { body.append(el("p", e.message, "warn")); } }; body.append(b); }
    body.append(el("p", "Proposed roles come from the RACI register (or a labelled template). No individual is assigned, nothing is approved, and a client scope decision stays separate from engineering approval.", "muted"));
    sec("C · Programme: original and proposed dates", "Operator-declared (not computed)", "chip pending");
    const P = L.prog;
    if (!P?.current_baseline) body.append(el("p", "No programme has been declared, so no dates can be compared. No delay is claimed.", "muted"));
    else if (!P.proposals.length) body.append(el("p", "Original deadlines are preserved. No revised dates have been proposed for this revision. No delay is claimed.", "muted"));
    else for (const pr of P.proposals) { const box = el("div", undefined, "prop-card"); box.dataset.seq = pr.seq; box.append(el("b", `Proposal #${pr.seq} for ${pr.revision_id} · ${pr.adopted ? "ADOPTED" : "proposed, not adopted"}`), el("p", `Reason: ${pr.reason} · by ${pr.actor} (${pr.actor_kind === "unknown" ? "unknown" : "declared"}) · ${pr.ts.slice(0, 16).replace("T", " ")}`, "muted"));
      const tb = el("table", undefined, "lc-imp"); const h = el("tr"); ["Stage", "Field", "Original", "Proposed"].forEach(x => h.append(el("th", x))); tb.append(h); for (const c of pr.changes) { const tr = el("tr"); tr.append(el("td", `${c.stage} · ${RIBA[c.stage].name}`), el("td", c.field.replaceAll("_", " ")), el("td", JSON.stringify(c.from)), el("td", JSON.stringify(c.to))); tb.append(tr); } box.append(tb);
      if (!pr.adopted && canEdit()) { const ad = el("button", "Adopt this proposal (explicit decision)", "btn"); ad.type = "button"; ad.dataset.adopt = pr.seq; ad.onclick = async () => { const why = prompt("Reason for adopting this proposal (required):"); if (!why) return; try { await window.PMIMemory.api("POST", `/projects/${MEM().project}/programme/adopt`, { proposal_seq: pr.seq, reason: why }); await loadLifecycle(); } catch (e) { alert(e.message); } }; box.append(ad); }
      body.append(box); }
    sec("D · Actual generated construction impacts (Stage 5)", "Deterministic computation");
    facts(body, [["Activities (original → revised)", `${s.models.original.gen.activities.length} → ${s.models.revised.gen.activities.length}`], ["New phases", data?.counts?.new_phases ?? "not available (no stored assessment loaded)"], ["Affected existing phases", data?.counts?.affected_phases ?? "—"], ["Unique affected activities", data?.counts?.unique_affected_activities ?? "—"]]);
    sec("E · Missing engineering evidence", "Deterministic computation");
    body.append(listOf(["No qualified timed programme exists, so no RIBA stage can be said to be delayed.", "No brief, concept, cost or environmental evidence has been supplied."].concat((s.models.revised.gen.readiness?.missing_inputs || []).slice(0, 5).map(x => typeof x === "string" ? x : x.name || x.id || JSON.stringify(x))), ""));
    sec("F · Unresolved consequences", "Deterministic computation");
    body.append(listOf(["All 88 engineering approvals remain pending; AP-TOL is unset; D13 is active.", data?.counts?.unresolved ? `${data.counts.unresolved} unresolved phase record(s) in this assessment.` : "", "Physical contact between elements is not verified structural support."].filter(Boolean), ""));
  }
  // ---- build the static shell once ----
  function build() {
    const root = $("lc-root"); root.replaceChildren(); L.built = true;
    root.innerHTML = `
      <div id="lc-context" class="lc-bar"></div>
      <div id="lc-modes" role="group" aria-label="Lifecycle view"><button type="button" data-mode="programme" aria-pressed="true">Programme</button><button type="button" data-mode="4d" aria-pressed="false">4D coordination</button><button type="button" data-mode="build" aria-pressed="false">Building progression</button></div>
      <div id="lc-empty" class="notice info" hidden></div>
      <section id="lc-rail-wrap" aria-label="Project stage context"><div id="lc-rail-head"></div><ol id="lc-rail"></ol><div id="lc-rail-note" class="muted"></div></section>
      <div id="lc-top">
        <section id="lc-stage" aria-label="3D building progression">
          <div id="lc-viewer-wrap"><div id="lc-viewer"></div><div id="lc-unavail" hidden></div></div>
          <div id="lc-controls" role="group" aria-label="Playback and view controls">
            <button type="button" class="btn quiet" id="lc-restart">⏮ Restart</button>
            <button type="button" class="btn quiet" id="lc-prev">◀ Step</button>
            <button type="button" class="btn primary" id="lc-play" aria-pressed="false">▶ Play</button>
            <button type="button" class="btn quiet" id="lc-next">Step ▶</button>
            <input type="range" id="lc-scrub" min="0" max="0" value="0" aria-label="Sequence position (dependency layer, not time)">
            <span id="lc-step-label" class="mono"></span>
            <label class="inline">Storey <select id="lc-iso" aria-label="Isolate storey"><option value="">All storeys</option></select></label>
            <label class="inline"><input type="checkbox" id="lc-hide"> Hide upcoming</label>
            <label class="inline" id="lc-diff-label"><input type="checkbox" id="lc-diff"> Show revision changes</label>
            <button type="button" class="btn" id="lc-fit">Fit model</button>
          </div>
          <div id="lc-legend" aria-label="Legend"></div>
          <div id="lc-note" class="muted"></div>
        </section>
        <aside id="lc-side" aria-label="Selection explanation">
          <div id="lc-tabs" role="tablist"><button role="tab" data-tab="explain" aria-selected="true">Explanation</button><button role="tab" data-tab="impact" aria-selected="false">Revision impact register</button><button role="tab" data-tab="predict" aria-selected="false">Predictive intelligence</button></div>
          <div id="lc-side-body"></div>
        </aside>
      </div>
      <div id="lc-split" role="separator" aria-orientation="horizontal" aria-label="Resize viewer and programme (drag, or use arrow keys)" tabindex="0"></div>
      <section id="lc-gantt" aria-label="Lifecycle programme">
        <div id="lc-gantt-head"><h2>Lifecycle programme · RIBA Plan of Work 2020</h2><span id="lc-detail-toggle" class="seg" role="group" aria-label="Programme detail"><button type="button" class="btn quiet" data-detail="calendar" aria-pressed="true">Calendar programme</button><button type="button" class="btn quiet" data-detail="ordinal" aria-pressed="false">Ordinal construction detail</button></span><label class="inline">Scale <select id="lc-scale" aria-label="Calendar scale"><option value="fit">Fit to project</option><option value="month">Month</option><option value="quarter">Quarter</option><option value="year">Year</option><option value="custom">Custom zoom</option></select></label><button type="button" class="btn" id="lc-prog-edit">Edit programme</button><button type="button" class="btn" id="lc-prog-propose">Propose revised dates</button>
          <div class="lc-filters"><input type="search" id="lc-filter" placeholder="Filter activities by name" aria-label="Filter activities"><select id="lc-type" aria-label="Activity type"><option value="">All activity types</option></select>
            <label class="inline" id="lc-aff-label" hidden><input type="checkbox" id="lc-aff"> Revision-affected only</label>
            <label class="inline">Zoom <input type="range" id="lc-zoom" min="14" max="64" value="28" aria-label="Horizontal zoom of the programme"></label><button type="button" class="btn quiet" id="lc-full" aria-pressed="false">⛶ Full-screen programme</button><button type="button" class="btn quiet" id="lc-expand">Expand all</button><button type="button" class="btn quiet" id="lc-collapse">Collapse all</button></div></div>
        <div id="lc-gantt-note" class="muted"></div>
        <div id="lc-gantt-body" role="tree"></div>
      </section>`;
    $("lc-restart").onclick = () => { stop(); setStep(0); };
    $("lc-prev").onclick = () => { stop(); setStep(L.step - 1); };
    $("lc-next").onclick = () => { stop(); setStep(L.step + 1); };
    $("lc-scrub").oninput = e => { stop(); setStep(+e.target.value); };
    $("lc-play").onclick = () => (L.timer ? stop() : play());
    $("lc-fit").onclick = () => L.viewer?.fit();
    $("lc-iso").onchange = e => { L.iso = e.target.value; applyView(); };
    $("lc-hide").onchange = e => { L.hide = e.target.checked; applyView(); };
    $("lc-diff").onchange = e => { L.diff = e.target.checked; applyView(); renderLegend(); renderSide(); };
    $("lc-filter").oninput = e => { L.filter = e.target.value.trim().toLowerCase(); renderGantt(); };
    $("lc-type").onchange = e => { L.type = e.target.value; renderGantt(); };
    $("lc-aff").onchange = e => { L.affected = e.target.checked; renderGantt(); };
    $("lc-expand").onclick = () => { const m = model(); L.open.add("stage:5"); if (m) { for (const p of m.gen.phases) L.open.add("phase:" + p.id); for (const s of idx(m).storeys) L.open.add("storey:" + s); } for (const r of RIBA) L.open.add("stage:" + r.n); renderGantt(); };
    $("lc-collapse").onclick = () => { L.open = new Set(); renderGantt(); };
    $("lc-zoom").oninput = e => { const v = +e.target.value; $("lc-root").style.setProperty("--colw", v + "px"); $("lc-root").style.setProperty("--pxd", (v / 20) + "px"); L.scale = "custom"; $("lc-scale").value = "custom"; renderGantt(); };
    $("lc-scale").onchange = e => { L.scale = e.target.value; renderGantt(); };
    document.querySelectorAll("#lc-detail-toggle button").forEach(b => b.onclick = () => { L.detail = b.dataset.detail; if (L.detail === "ordinal") { L.open.add("stage:5"); L.stage = 5; } renderGantt(); applyView(); });
    document.querySelectorAll("#lc-modes button").forEach(b => b.onclick = () => setMode(b.dataset.mode));
    $("lc-prog-edit").onclick = () => openEditor("baseline"); $("lc-prog-propose").onclick = () => openEditor("proposal");
    const sp = $("lc-split"), setH = h => { h = Math.max(240, Math.min(h, window.innerHeight * 0.85)); $("lc-root").style.setProperty("--lcvh", h + "px"); sessionStorage.setItem("pmi-lc-vh", String(h)); setTimeout(() => L.viewer?.fit(), 60); };
    const saved = +sessionStorage.getItem("pmi-lc-vh"); if (saved) $("lc-root").style.setProperty("--lcvh", saved + "px");
    sp.addEventListener("pointerdown", e => { e.preventDefault(); sp.setPointerCapture(e.pointerId); const y0 = e.clientY, h0 = $("lc-viewer-wrap").getBoundingClientRect().height; const mv = ev => setH(h0 + ev.clientY - y0), up = () => { sp.removeEventListener("pointermove", mv); sp.removeEventListener("pointerup", up); }; sp.addEventListener("pointermove", mv); sp.addEventListener("pointerup", up); });
    sp.addEventListener("keydown", e => { const h = $("lc-viewer-wrap").getBoundingClientRect().height; if (e.key === "ArrowDown") setH(h + 40); if (e.key === "ArrowUp") setH(h - 40); });
    $("lc-full").onclick = () => { const on = !document.body.classList.contains("lc-fullscreen"); document.body.classList.toggle("lc-fullscreen", on); $("lc-full").setAttribute("aria-pressed", String(on)); $("lc-full").textContent = on ? "✕ Exit full screen" : "⛶ Full-screen programme"; if (on && L.mode !== "programme") setMode("programme"); renderGantt(); setTimeout(() => L.viewer?.fit(), 120); };
    document.addEventListener("keydown", e => { if (e.key === "Escape" && document.body.classList.contains("lc-fullscreen")) $("lc-full").click(); });
    document.querySelectorAll("#lc-tabs button").forEach(b => b.onclick = () => { L.tab = b.dataset.tab; document.querySelectorAll("#lc-tabs button").forEach(x => x.setAttribute("aria-selected", String(x === b))); renderSide(); });
    root.classList.add("m-" + L.mode);
    L.viewer?.dispose();
    L.viewer = window.PMIViewer3D.create($("lc-viewer"), { onPick: gid => selectElement(gid) });
  }

  // ---- context ---------------------------------------------------------------------------------------------------------------------------
  function renderContext() {
    const s = snap(), m = model(), bar = $("lc-context"); bar.replaceChildren();
    const names = m && s.models.revised ? `${s.models.original.gen.model.name} ↔ ${s.models.revised.gen.model.name}` : m ? m.gen.model.name : "No model loaded";
    bar.append(el("div", undefined, "lc-title"));
    bar.firstChild.append(el("span", "PROJECT", "caps muted"), el("b", " " + names));
    const grp = el("span", undefined, "seg"); grp.setAttribute("role", "group"); grp.setAttribute("aria-label", "Revision shown");
    for (const [k, t] of [["original", "Original"], ["revised", "Revised"]]) {
      const b = el("button", t, "btn quiet"); b.type = "button"; b.setAttribute("aria-pressed", String(L.side === k)); b.disabled = !s.models[k];
      b.onclick = () => { if (!s.models[k] || L.side === k) return; L.side = k; L.sel = null; L.linked = null; L.iso = ""; stop(); L.step = 0; refreshAll(); }; grp.append(b);
    }
    bar.append(grp);
    const src = el("select"); src.id = "lc-source"; src.setAttribute("aria-label", "Programme source");
    src.append(new Option("Uploaded IFC · untimed generated sequence", "ifc"), new Option("Authenticated R0 · timed controlled reference", "r0")); src.value = L.source;
    src.onchange = () => { L.source = src.value; if (L.source === "r0") checkR0(); refreshAll(); }; bar.append(src);
    const chips = el("span", undefined, "chips");
    if (L.source === "r0") chips.append(el("span", "Timed · authenticated R0 fixture only", "chip verified"), el("span", "Other RIBA stages: no dates", "chip pending"));
    else chips.append(el("span", "Untimed · ordinal sequence", "chip info"), el("span", "Not a schedule", "chip blocked"), el("span", "RIBA templates are illustrative", "chip pending"));
    bar.append(chips);
  }

  // ---- view mode by RIBA stage ---------------------------------------------------------------------------------------------------------
  function applyView() {
    const m = model(), box = $("lc-unavail"), wrap = $("lc-viewer");
    const r = RIBA[L.stage], unavailable = L.source === "r0" || !m || r.evidence === "unavailable";
    box.hidden = !unavailable; wrap.style.visibility = unavailable ? "hidden" : "visible";
    if (unavailable) {
      box.replaceChildren();
      if (L.source === "r0") { box.append(el("b", "Authenticated R0 is a separate controlled fixture"), el("p", "Its timed CPM / CP-SAT programme and 3D playback are shown inside the Stage 5 row of the programme below. It is not the uploaded model. No dates exist for the other RIBA stages.")); }
      else if (!m) box.append(el("b", "No model loaded"), el("p", "Compare two IFC models in Model Intelligence, or open a stored comparison from Project Memory."));
      else { box.append(el("span", `Stage ${r.n} · ${r.name}`, "caps"), el("b", "Unavailable"), el("p", r.view));
        const s = snap(); box.append(el("p", `Available context: ${m.gen.model.name} (sha256 ${m.gen.binding.model_sha256.slice(0, 12)}…), ${m.gen.elements.length} elements, ${idx(m).storeys.length} storeys${s.models.revised ? "; a revision pair is loaded" : ""}.`, "muted")); }
      renderLegend(); describeStep(); return;
    }
    const kind = L.stage === 3 ? "storey" : L.stage === 4 ? "class" : L.stage === 7 ? "complete" : L.diff && s2().models.revised ? "diff" : "sequence";
    const ix = idx(m), s = snap(), mode = { kind, step: L.step, hideUpcoming: L.hide && kind === "sequence", isolateStorey: L.iso || null, highlight: elementsOf(L.sel),
      selected: L.sel?.kind === "element" ? L.sel.id : null };
    if (kind === "diff") { const d = window.PMIViewer3D.diffModels(s.models.original, s.models.revised); mode.diff = L.side === "original" ? d.baseline : d.revised; L.diffCounts = d.counts; mode.onlyChanged = false; }
    if (L.viewer.model() !== m) { L.viewer.setModel(m).then(() => L.viewer.setMode(mode)).catch(() => {}); } else L.viewer.setMode(mode).catch(() => {}); void ix;
    renderLegend(); describeStep();
  }
  const s2 = snap;

  function renderLegend() {
    const lg = $("lc-legend"); lg.replaceChildren();
    const sw = (c, t) => { const s = el("span"), i = el("i", "", "swatch"); i.style.setProperty("--sw", c); s.append(i, t); lg.append(s); };
    const C = window.PMIViewer3D.colors;
    if (L.stage === 5 && L.source === "ifc" && !L.diff) { sw(C.STATUS.done, "Completed layers"); sw(C.STATUS.active, "Active layer"); sw(C.STATUS.waiting, "Started, waiting"); sw(C.STATUS.upcoming, "Upcoming"); }
    else if (L.diff && L.stage === 5) { sw(C.DIFF.added, "Added"); sw(C.DIFF.modified, "Modified"); sw(C.DIFF.removed, "Removed (original only)"); sw(C.DIFF.unchanged, "Unchanged"); }
    else if (L.stage === 3) lg.append(el("span", "Colour = storey"));
    else if (L.stage === 4) lg.append(el("span", "Colour = IFC class"));
    else if (L.stage === 7) lg.append(el("span", "Completed model geometry"));
  }

  function describeStep() {
    const m = model(), lab = $("lc-step-label"), note = $("lc-note"), scrub = $("lc-scrub");
    const on = !!m && L.stage === 5 && L.source === "ifc";
    for (const id of ["lc-restart", "lc-prev", "lc-play", "lc-next", "lc-scrub", "lc-hide"]) $(id).disabled = !on;
    $("lc-diff-label").hidden = !snap().models.revised; $("lc-diff").checked = L.diff;
    if (!m) { lab.textContent = ""; note.textContent = ""; return; }
    scrub.max = m.N; scrub.value = L.step;
    if (L.stage !== 5) { lab.textContent = `Stage ${L.stage} view`; note.textContent = RIBA[L.stage].view; return; }
    lab.textContent = L.step === 0 ? `Layer 0 of ${m.N} · nothing started` : `Layer ${L.step} of ${m.N}`;
    note.textContent = "Playback represents ordinal dependency-layer progression of the generated sequence, not elapsed time and not measured site progress." + (L.diff ? ` Revision overlay: ${L.diffCounts?.added ?? 0} added, ${L.diffCounts?.modified ?? 0} modified, ${L.diffCounts?.removed ?? 0} removed (by IFC GlobalId).` : "");
  }

  function setStep(k) { const m = model(); if (!m) return; if (L.stage !== 5) { L.stage = 5; renderGantt(); } L.step = Math.max(0, Math.min(m.N, k)); applyView(); renderGanttMarks(); }
  function play() { const m = model(); if (!m || L.source !== "ifc") return; if (L.stage !== 5) L.stage = 5; if (L.step >= m.N) L.step = 0; $("lc-play").setAttribute("aria-pressed", "true"); $("lc-play").textContent = "⏸ Pause"; L.timer = setInterval(() => { if (L.step >= m.N) return stop(); setStep(L.step + 1); }, 850); }
  function stop() { if (L.timer) clearInterval(L.timer); L.timer = null; const b = $("lc-play"); if (b) { b.setAttribute("aria-pressed", "false"); b.textContent = "▶ Play"; } }

  // ---- Gantt ---------------------------------------------------------------------------------------------------------------------------------
  function rowsFor(m) {
    const rows = [];
    const impactAct = id => window.PMIImpact?.activityState?.(rev(), id);
    for (const r of RIBA) {
      const id = "stage:" + r.n, open = L.open.has(id);
      rows.push({ id, level: 1, kind: "stage", stage: r.n, st: L.lc?.declared ? L.lc.statuses[String(r.n)] : null, focal: L.lc?.focal_stage === r.n, label: `Stage ${r.n} · ${r.name}`, chip: r.n === 5 && !m ? "No model loaded" : EVIDENCE[r.evidence], open, expandable: true });
      if (!open) continue;
      if (r.n === 5 && L.source === "ifc" && m) {
        const ix = idx(m);
        for (const p of [...m.gen.phases].sort((a, b) => (ix.range(ix.actsByPhase[a.id] || [])[0]) - (ix.range(ix.actsByPhase[b.id] || [])[0]))) {
          const acts = ix.actsByPhase[p.id] || [], pid = "phase:" + p.id, po = L.open.has(pid), [lo, hi] = ix.range(acts);
          rows.push({ id: pid, level: 2, kind: "phase", sel: { kind: "phase", id: p.id }, label: p.name, chip: `${acts.length} activities`, bar: acts.length ? [lo, hi] : null, open: po, expandable: acts.length > 0, state: window.PMIImpact?.result?.() ? (window.PMIImpact.markPhase ? null : null) : null });
          if (po) for (const a of acts) { if (!pass(a, impactAct)) continue; rows.push({ id: "act:" + a.id, level: 3, kind: "activity", sel: { kind: "activity", id: a.id }, label: a.name, chip: a.type, bar: [m.layerOf[a.id], m.layerOf[a.id]], act: a, impact: impactAct(a.id) }); }
        }
        if (ix.storeys.length) {
          rows.push({ id: "hdr:storeys", level: 2, kind: "header", label: `Storeys (${ix.storeys.length}) · from the IFC`, chip: "" });
          for (const s of ix.storeys) {
            const acts = ix.storeyActs[s] || [], sid = "storey:" + s, so = L.open.has(sid), [lo, hi] = ix.range(acts);
            rows.push({ id: sid, level: 2, kind: "storey", sel: { kind: "storey", id: s }, label: s, chip: `${(ix.storeyEls[s] || []).length} elements · ${acts.length} activities`, bar: acts.length ? [lo, hi] : null, open: so, expandable: acts.length > 0 });
            if (so) for (const a of acts) { if (!pass(a, impactAct)) continue; rows.push({ id: `sact:${s}:${a.id}`, level: 3, kind: "activity", sel: { kind: "activity", id: a.id }, label: a.name, chip: a.type, bar: [m.layerOf[a.id], m.layerOf[a.id]], act: a, impact: impactAct(a.id) }); }
          }
        }
      } else if (r.n === 5 && L.source === "r0") {
        rows.push({ id: "r0:embed", level: 2, kind: "r0" });
      } else {
        for (const t of TEMPLATES[r.n] || []) rows.push({ id: `tpl:${r.n}:${t}`, level: 2, kind: "template", label: t, chip: "Illustrative RIBA template task · no timing" });
      }
    }
    return rows;
  }
  function pass(a, impactAct) {
    if (L.filter && !String(a.name).toLowerCase().includes(L.filter)) return false;
    if (L.type && a.type !== L.type) return false;
    if (L.affected && !(impactAct(a.id) && impactAct(a.id) !== "none")) return false;
    return true;
  }

  // ---- calendar programme (operator-declared dates) + separate ordinal construction sequence ----------------------------------------------
  const DAY = 86400000, dnum = d => (d ? Date.parse(d + "T00:00:00Z") / DAY : null), fmt = n => new Date(n * DAY).toISOString().slice(0, 10);
  function calRange(P) {
    const xs = [];
    for (const src of [P.current_baseline, ...(P.proposals || [])]) if (src) for (const st of Object.values(src.stages)) { for (const f of ["planned_start", "planned_finish", "actual_start", "actual_finish"]) if (st[f]) xs.push(dnum(st[f])); for (const m of st.milestones || []) if (m.date) xs.push(dnum(m.date)); }
    if (!xs.length) return null; for (const r of MEM().data?.revisions || []) xs.push(dnum(r.submitted_utc.slice(0, 10)));
    let lo = Math.min(...xs), hi = Math.max(...xs);
    const open = Object.values(P.current_baseline.stages).some(st => st.open_ended); if (open) hi += 120;
    return { lo: lo - 7, hi: hi + 14 };
  }
  const stageProposal = P => { if (!P?.proposals?.length) return null; const seq = L.showProp ?? P.proposals.at(-1).seq; return P.proposals.find(x => x.seq === seq) || P.proposals.at(-1); };

  const SCALE = { month: 4, quarter: 1.4, year: 0.45 };          // pixels per day
  function pxPerDay(rng) {
    if (L.scale === "custom") return parseFloat(getComputedStyle($("lc-root")).getPropertyValue("--pxd")) || 1.4;
    if (SCALE[L.scale]) return SCALE[L.scale];
    const room = Math.max(320, ($("lc-gantt-body")?.clientWidth || 1200) - 440 - 90 - 12);   // label column and end padding
    return Math.max(0.12, room / (rng.hi - rng.lo));
  }
  /** Tick unit for the chosen scale, coarsened until labels cannot overlap (at least 58 px apart). */
  function ticks(rng, pxd) {
    const units = [1, 3, 12, 24]; let step = { month: 1, quarter: 3, year: 12 }[L.scale] || 1;
    while (step * 30.4 * pxd < 58 && step < 24) step = units[units.indexOf(step) + 1];
    const out = [], start = new Date(Math.ceil(rng.lo) * DAY); let y = start.getUTCFullYear(), m = start.getUTCMonth();
    m -= m % Math.min(step, 12);
    for (;;) {
      const d = Date.UTC(y, m, 1) / DAY; if (d > rng.hi) break;
      if (d >= rng.lo) { const dt = new Date(d * DAY); out.push([d, step >= 12 ? String(y) : step === 3 ? `Q${m / 3 + 1} ${String(y).slice(2)}` : dt.toLocaleString("en-GB", { month: "short", year: "2-digit", timeZone: "UTC" })]); }
      m += step; y += Math.floor(m / 12); m %= 12;
    }
    return out;
  }
  /** Revisions grouped by the calendar day on which each was actually registered. */
  function revisionMarks() {
    const by = new Map();
    for (const r of (MEM().data?.revisions || [])) if (r.seq > 1) { const day = r.submitted_utc.slice(0, 10); if (!by.has(day)) by.set(day, []); by.get(day).push(r); }
    return [...by];
  }
  const revLabel = r => `${r.revision_id} · Stage ${r.riba_stage}`;

  function renderCalendar(body) {
    const P = L.prog, wrap = el("div", undefined, "cal"); wrap.id = "lc-cal"; wrap.setAttribute("role", "tree"); wrap.setAttribute("aria-label", "RIBA stage calendar programme");
    const base = P?.current_baseline, rng = base ? calRange(P) : null, pxd = rng ? pxPerDay(rng) : 1.4, prop = stageProposal(P);
    const W = rng ? Math.ceil((rng.hi - rng.lo) * pxd) + 90 : 0;
    if (L.lc?.declared) {
      const group = s => [0, 1, 2, 3, 4, 5, 6, 7].filter(i => L.lc.statuses[String(i)] === s).map(i => "Stage " + i).join(", ") || "none";
      wrap.append(el("div", `Completed: ${group("completed")}  ·  Ongoing: ${group("in_progress")}  ·  On hold: ${group("on_hold")}  ·  Not started (upcoming): ${group("not_started")}`, "cal-summary"));
    }
    const marks = revisionMarks();
    if (marks.length) wrap.append(el("div", "Revision introductions: " + marks.map(([day, rs]) => `${day}: ${rs.map(revLabel).join(", ")}`).join("  |  "), "cal-revs"));
    if (!base || !rng) {
      const msg = el("div", undefined, "cal-empty"); msg.append(el("b", base ? "No dates have been declared yet." : "No project programme has been declared."), el("p", "Planned deadlines for the RIBA stages are entered by the project manager. Nothing is generated automatically and unknown dates stay empty."));
      if (MEM().project && canEdit()) { const e = el("button", "Edit programme", "btn primary"); e.type = "button"; e.onclick = () => openEditor("baseline"); const d = el("button", "Load demonstration programme (labelled, not project data)", "btn"); d.type = "button"; d.id = "lc-load-demo"; d.onclick = loadDemoProgramme; msg.append(e, d); }
      else if (!MEM().project) msg.append(el("p", "Select or create a project in Project Memory to store a programme.", "muted"));
      wrap.append(msg);
      for (let i = 0; i < 8; i++) wrap.append(...calStage(i, { stages: Object.fromEntries([0, 1, 2, 3, 4, 5, 6, 7].map(k => [String(k), { depends_on: [], milestones: [] }])) }, null, null, 0, 0));
    } else {
      if (base.is_demo) wrap.append(el("div", "DEMONSTRATION PROGRAMME for jury rehearsal: illustrative dates, not project data.", "cal-demo"));
      const head = el("div", undefined, "cal-row cal-head"); head.append(el("div", "Stage", "cal-l")); const track = el("div", undefined, "cal-track"); track.style.width = W + "px";
      for (const [d, label] of ticks(rng, pxd)) { const t = el("span", label, "cal-tick"); t.style.left = ((d - rng.lo) * pxd) + "px"; track.append(t); }
      let lastX = -999, level = 0;
      for (const [day, rs] of marks) {
        const x = (dnum(day) - rng.lo) * pxd, text = rs.length > 1 ? `${rs.length} revisions · ${day}` : revLabel(rs[0]);
        level = x - lastX < 130 ? level + 1 : 0; lastX = x;
        const e = el("span", "▼ " + text, "cal-rev-label"); e.style.left = x + "px"; e.style.top = (26 + (level % 2) * 15) + "px"; e.title = `${day}: ${rs.map(revLabel).join(", ")}`; track.append(e);
      }
      head.append(track); wrap.append(head);
      for (let i = 0; i < 8; i++) wrap.append(...calStage(i, base, prop, rng, pxd, W));
    }
    body.append(wrap);
  }

  function calStage(i, base, prop, rng, pxd, W) {
    const st = base.stages[String(i)], ps = prop?.stages[String(i)], key = "stage:" + i, open = L.open.has(key), status = L.lc?.declared ? L.lc.statuses[String(i)] : null, [lab, cls] = STATUS[status] || ["Not declared", "na"];
    const row = el("div", undefined, `cal-row stage lvl1 ${L.stage === i && !L.sel ? "sel" : ""}`); row.dataset.id = key; row.dataset.stage = i; row.setAttribute("role", "treeitem"); row.setAttribute("aria-level", "1"); row.setAttribute("aria-expanded", String(open)); row.setAttribute("aria-selected", String(L.stage === i && !L.sel));
    const l = el("div", undefined, "cal-l"); const tog = el("button", open ? "▾" : "▸", "tog"); tog.type = "button"; tog.setAttribute("aria-label", `${open ? "Collapse" : "Expand"} stage ${i}`); tog.onclick = ev => { ev.stopPropagation(); open ? L.open.delete(key) : L.open.add(key); renderGantt(); };
    l.append(tog, el("b", `Stage ${i} · ${RIBA[i].name}`));
    const sb = el("span", (L.lc?.focal_stage === i ? "▶ CURRENT · " : "") + lab, `lc-status ${cls}${L.lc?.focal_stage === i ? " focal" : ""}`); l.append(sb);
    const ri = impactByStage()[i]; l.append(el("span", ri ? ri.short : "no identified impact in coverage", ri ? "lc-rec" : "lc-rec none"));
    const conflict = window.PMIRequests.deadlineConflict(st, ps); if (conflict) { const c = el("span", "deadline conflict on record", "lc-rec conflict"); c.title = conflict; l.append(c); }
    const dates = el("div", `${st.planned_start || "—"} → ${st.open_ended ? "open-ended" : st.planned_finish || "—"}${st.deadline_type ? " · " + st.deadline_type + " deadline" : ""}${st.responsible_role ? " · R: " + st.responsible_role : ""}${st.accountable_role ? " · A: " + st.accountable_role : ""}`, "cal-dates"); l.append(dates);
    l.onclick = () => rowClick({ kind: "stage", stage: i, id: key }); row.append(l);
    const tr = el("div", undefined, "cal-track"); tr.style.width = W + "px";
    if (rng) for (const [day, rs] of revisionMarks()) { const line = el("u", "", `cal-rev-line${rs.some(r => +r.riba_stage === i) ? " here" : ""}`); line.style.left = ((dnum(day) - rng.lo) * pxd) + "px"; line.title = rs.map(revLabel).join(", "); tr.append(line); }
    const bar = (s0, s1, open_, cls2, title, top) => { if (!s0 || !rng) return; const x0 = (dnum(s0) - rng.lo) * pxd, x1 = (s1 ? dnum(s1) : (open_ ? rng.hi : dnum(s0))) ; const w = Math.max(6, (x1 - (dnum(s0))) * pxd); const e = el("i", "", `cal-bar ${cls2}${open_ ? " open" : ""}`); e.style.left = x0 + "px"; e.style.width = w + "px"; e.style.top = top + "px"; e.title = title; tr.append(e); return e; };
    bar(st.planned_start, st.planned_finish, st.open_ended, `base ${cls}`, `Original baseline: ${st.planned_start} → ${st.open_ended ? "open-ended" : st.planned_finish}`, 4);
    const today = new Date().toISOString().slice(0, 10);
    if (st.actual_start) bar(st.actual_start, st.actual_finish || (today > st.actual_start ? today : st.actual_start), false, `actual${st.actual_finish ? "" : " ongoing"}`, `Actual: ${st.actual_start} → ${st.actual_finish || "not finished (drawn to today)"}`, 22);
    if (ps && (ps.planned_start !== st.planned_start || ps.planned_finish !== st.planned_finish || ps.open_ended !== st.open_ended)) bar(ps.planned_start, ps.planned_finish, ps.open_ended, "prop", `Proposed (not adopted unless stated): ${ps.planned_start} → ${ps.open_ended ? "open-ended" : ps.planned_finish}`, 22 + (st.actual_start ? 14 : 0));
    for (const m of st.milestones || []) if (m.date && rng) { const d = el("b", "◆", "cal-ms"); d.style.left = ((dnum(m.date) - rng.lo) * pxd - 6) + "px"; d.title = `${m.name} · ${m.date}`; tr.append(d); }
    row.append(tr);
    const out = [row];
    if (open) {
      const det = el("div", undefined, "cal-detail"); det.dataset.for = i;
      const L1 = (k, v) => v ? det.append(el("div", `${k}: ${v}`)) : 0;
      L1("Declared status", lab); L1("Impact (independent of completion)", ri ? `${ri.label}: ${ri.text} (rule ${ri.rule})` : "No identified impact within current coverage");
      L1("Revisions introduced at this stage", (MEM().data?.revisions || []).filter(r => r.seq > 1 && +r.riba_stage === i).map(r => `${r.revision_id} on ${r.submitted_utc.slice(0, 10)}${r.change_request_id ? " for " + r.change_request_id : ""}`).join(", "));
      L1("Deadline conflict", conflict); L1("Responsible / Accountable", st.responsible_role || st.accountable_role ? `${st.responsible_role || "not assigned"} / ${st.accountable_role || "not assigned"}` : ""); L1("Completion evidence", st.completion_rationale);
      L1("Declared dependencies", st.depends_on.length ? st.depends_on.map(x => `Stage ${x}`).join(", ") : ""); L1("Actual dates", st.actual_start ? `${st.actual_start} → ${st.actual_finish || "ongoing"}` : ""); L1("Notes", st.notes); L1("Input provenance", st.provenance);
      if (st.milestones?.length) { const ul = el("ul"); for (const m of st.milestones) ul.append(el("li", `◆ ${m.name} · ${m.date || "date not declared"}`)); det.append(el("div", "Milestones:"), ul); }
      if (ps) { const ch = (prop.changes || []).filter(c => c.stage === i); if (ch.length) { const ul = el("ul"); for (const c of ch) ul.append(el("li", `${c.field}: ${JSON.stringify(c.from)} → ${JSON.stringify(c.to)}`)); det.append(el("div", `Proposed change (${prop.adopted ? "ADOPTED" : "proposed, not adopted"}) · reason: ${prop.reason}`, "cal-prop"), ul); } }
      if (i === 5) det.append(el("div", "Construction dates here are a project-manager planning target, not a computed or approved schedule. The generated construction sequence below is ordinal (dependency layers), never converted into days.", "cal-note"));
      if (i !== 5) { const t = TEMPLATES[i] || []; if (t.length) det.append(el("div", "Illustrative RIBA template tasks (no timing): " + t.join(" · "), "muted")); }
      out.push(det);
    }
    return out;
  }

  function renderOrdinal(body, m) {
    const sec = el("section", undefined, "ordinal"); sec.id = "lc-ordinal";
    sec.append(el("h3", "Stage 5 · generated construction sequence (ordinal dependency layers, untimed)"), el("p", L.source === "r0" ? "Authenticated R0 is a separate verified timed mode." : "Layer position shows order only. It is never converted to days, durations or dates; the calendar target above is separate.", "muted"));
    const N = m && L.source === "ifc" ? m.N : 0; const grid = el("div", undefined, "ordinal-grid");
    if (L.source === "ifc" && !m) sec.append(el("p", "No model loaded: nothing to sequence.", "muted"));
    if (N) { const h = el("div", undefined, "lc-row lc-head"); h.append(el("div", "Phase / storey / activity", "lc-l"), (() => { const g = el("div", undefined, "lc-r"); g.style.setProperty("--n", N); for (let i = 1; i <= N; i++) g.append(el("span", String(i), "lc-hc")); return g; })()); grid.append(h); }
    const typeSel = $("lc-type"); if (m && typeSel.options.length <= 1) for (const t of idx(m).types) typeSel.append(new Option(t, t));
    for (const r of rowsFor(m)) { if (r.kind === "stage") continue; if (r.kind === "template") continue; grid.append(rowEl(r, N, m)); }
    sec.append(grid); body.append(sec);
  }

  function renderGantt() {
    const m = model(), body = $("lc-gantt-body"); if (!body) return; const keepX = body.scrollLeft; body.replaceChildren();
    $("lc-aff-label").hidden = !window.PMIImpact?.result?.();
    $("lc-gantt-note").textContent = L.source === "r0" ? "Mode: authenticated R0 timed fixture (separate, verified). The calendar rows below are project-manager targets." : "Calendar rows show project-manager-declared planning targets (planned vs proposed). Stage 5 expands to the generated, untimed construction sequence.";
    $("lc-prog-edit").hidden = !(MEM().project && canEdit()); $("lc-prog-propose").hidden = !(MEM().project && canEdit() && L.prog?.current_baseline);
    document.querySelectorAll("#lc-detail-toggle button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.detail === L.detail)));
    if (L.detail === "ordinal") { if (L.source === "r0") body.append(r0Row()); else renderOrdinal(body, m); }
    else { renderCalendar(body); if (L.open.has("stage:5")) { if (L.source === "r0") body.append(r0Row()); else renderOrdinal(body, m); } }
    renderGanttMarks(); body.scrollLeft = keepX;
  }

  function rowEl(r, N, m) {
    if (r.kind === "header") { const h = el("div", r.label, "lc-sub"); return h; }
    if (r.kind === "r0") return r0Row();
    const row = el("div", undefined, `lc-row lvl${r.level} ${r.kind}`); row.dataset.id = r.id; row.setAttribute("role", "treeitem"); row.setAttribute("aria-level", String(r.level));
    if (r.expandable) row.setAttribute("aria-expanded", String(!!r.open));
    const isSel = r.kind === "stage" ? L.sel == null && L.stage === r.stage : L.sel && r.sel && L.sel.kind === r.sel.kind && L.sel.id === r.sel.id;
    row.setAttribute("aria-selected", String(!!isSel));
    if (r.act && L.linked?.has(r.act.id)) row.classList.add("linked");
    const l = el("div", undefined, "lc-l"); l.style.paddingLeft = `${(r.level - 1) * 18 + 6}px`;
    const tog = el("button", r.expandable ? (r.open ? "▾" : "▸") : "", "tog"); tog.type = "button"; tog.tabIndex = -1; tog.setAttribute("aria-label", r.open ? "Collapse" : "Expand");
    tog.onclick = ev => { ev.stopPropagation(); if (!r.expandable) return; r.open ? L.open.delete(r.id) : L.open.add(r.id); renderGantt(); };
    const name = el("span", r.label, "nm"), chip = el("span", r.chip || "", r.kind === "template" ? "meta tpl" : "meta");
    l.append(tog, name);
    if (r.kind === "stage") { const [lab, cls] = STATUS[r.st] || ["Not declared", "na"]; const sb = el("span", (r.focal ? "▶ CURRENT · " : "") + lab, `lc-status ${cls}${r.focal ? " focal" : ""}`); l.append(sb); const ri = (impactByStage()[r.stage]); if (ri) l.append(el("span", ri.short, "lc-rec")); }
    l.append(chip);
    if (r.impact && r.impact !== "none") l.append(el("span", r.impact, `impact-dot ${r.impact}`));
    l.onclick = () => rowClick(r);
    const g = el("div", undefined, "lc-r"); if (N) g.style.setProperty("--n", N);
    if (N && r.bar) { const [lo, hi] = r.bar; const b = el("i", "", "bar"); b.style.gridColumn = `${lo} / ${hi + 1}`; b.dataset.lo = lo; b.dataset.hi = hi; b.title = lo === hi ? `Dependency layer ${lo}` : `Dependency layers ${lo}–${hi} (ordinal)`; g.append(b); }
    else if (r.kind === "stage" && r.stage !== 5) g.append(el("span", r.kind === "stage" && r.chip.startsWith("Unavailable") ? "no evidence · no timing" : "illustrative · no timing", "lc-ill"));
    row.append(l, g); return row;
  }
  function renderGanttMarks() {
    const m = model(); if (!m || L.source !== "ifc") return;
    document.querySelectorAll("#lc-gantt-body .bar").forEach(b => { const lo = +b.dataset.lo, hi = +b.dataset.hi; b.classList.toggle("done", hi < L.step && L.stage === 5); b.classList.toggle("now", lo <= L.step && L.step <= hi && L.stage === 5 && L.step > 0); });
  }

  function rowClick(r) {
    stop();
    if (r.kind === "stage") { L.stage = r.stage; L.sel = null; L.linked = null; if (r.stage === 5 && !L.open.has(r.id)) L.open.add(r.id); L.tab = "explain"; syncTabs(); renderGantt(); applyView(); renderSide(); return; }
    if (r.kind === "template") { L.stage = Number(r.id.split(":")[1]); L.sel = { kind: "template", id: r.id, label: r.label }; renderGantt(); applyView(); renderSide(); return; }
    L.stage = 5; L.sel = r.sel; L.linked = null; if (r.kind === "activity") { const m = model(); const lay = m.layerOf[r.sel.id]; if (lay) L.step = lay; }
    L.tab = "explain"; syncTabs(); renderGantt(); applyView(); renderSide();
  }
  function syncTabs() { document.querySelectorAll("#lc-tabs button").forEach(x => x.setAttribute("aria-selected", String(x.dataset.tab === L.tab))); }

  function selectElement(gid) {
    const m = model(); if (!m || L.stage !== 5) return;
    const ix = idx(m), acts = ix.elAct[gid] || [];
    L.sel = { kind: "element", id: gid }; L.linked = new Set(acts.map(a => a.id)); L.open.add("stage:5");
    for (const a of acts) L.open.add("phase:" + a.phase_id);
    L.tab = "explain"; syncTabs(); renderGantt(); applyView(); renderSide();
    const first = document.querySelector("#lc-gantt-body .lc-row.linked"); first?.scrollIntoView({ block: "nearest" });
  }

  // ---- R0 -------------------------------------------------------------------------------------------------------------------------------------
  async function checkR0() {
    try { const r = await fetch(R0_URL, { cache: "no-store" }); const b = await r.json(); const d = b.data || b; L.r0 = { ready: d.ready === true && typeof d.url === "string", url: d.url, message: d.message }; }
    catch { L.r0 = { ready: false, message: "R0 status could not be checked." }; }
    renderGantt();
  }
  function r0Row() {
    const w = el("div", undefined, "lc-r0"); w.dataset.id = "r0:embed";
    if (!L.r0) { w.append(el("p", "Checking authenticated R0…", "muted")); checkR0(); return w; }
    if (!L.r0.ready) { w.append(el("div", `Authenticated R0 is not available. ${L.r0.message || ""}`, "warn")); return w; }
    w.append(el("p", "Authenticated R0 · registered five-minute controlled fixture (3 elements, 21 activities). Timed CPM and CP-SAT programme exactly as the R0 service computes it; D13 and the 88 pending approvals are unchanged. It is not the uploaded model and says nothing about other RIBA stages.", "muted"));
    const f = el("iframe"); f.title = "Authenticated R0 timed programme (Stage 5)"; f.id = "lc-r0-frame"; f.src = L.r0.url; w.append(f); return w;
  }

  // ---- side panel -----------------------------------------------------------------------------------------------------------------------------
  function facts(box, rows) { const dl = el("dl", undefined, "lc-facts"); for (const [k, v] of rows) { if (v === undefined || v === null || v === "") continue; dl.append(el("dt", k), el("dd", String(v))); } box.append(dl); }
  const link = (text, fn) => { const b = el("button", text, "lc-link"); b.type = "button"; b.onclick = fn; return b; };

  function renderSide() {
    const body = $("lc-side-body"); if (!body) return; body.replaceChildren(); const m = model();
    if (L.tab === "impact") return renderImpact(body, m);
    if (L.tab === "predict") return renderPredict(body);
    const sel = L.sel, r = RIBA[L.stage];
    if (!sel) {
      body.append(el("h3", `Stage ${r.n} · ${r.name}`), el("div", EVIDENCE[r.evidence], `chip ${r.evidence === "unavailable" ? "blocked" : r.evidence === "derived" ? "verified" : "info"}`), el("p", r.view));
      if (r.n === 5 && m) {
        const ix = idx(m); facts(body, [["Model", m.gen.model.name], ["Phases (generated)", m.gen.phases.length], ["Storeys (from IFC)", ix.storeys.length], ["Activities (generated)", m.gen.activities.length],
          ["Dependency layers", m.N], ["Dependencies", m.gen.dependencies.edges.length], ["Elements with geometry", Object.keys(m.meshes).length], ["Timed schedule eligible", String(m.gen.readiness?.timed_schedule_eligible ?? false)]]);
        body.append(el("p", "No dates, durations, critical path or completion percentage exist for this model: engineering inputs are not qualified (D13 active).", "warn"));
        body.append(link("Open detailed Construction Intelligence →", () => window.PMIShell.show("construct")));
      } else if (r.n === 4 && m) { quantities(body, m); }
      return;
    }
    if (sel.kind === "template") { body.append(el("h3", sel.label), el("div", "Illustrative RIBA template task", "chip pending"), el("p", `A generic task under RIBA Stage ${L.stage} (${r.name}). It is not derived from your model, has no timing and no owner until you assign one in the RACI register.`)); return; }
    if (sel.kind === "phase") { const p = m.phase[sel.id], ix = idx(m), acts = ix.actsByPhase[sel.id] || []; body.append(el("h3", p.name), el("div", "Generated construction phase", "chip verified"));
      facts(body, [["Activities", acts.length], ["Dependency layers", acts.length ? ix.range(acts).map(v => v).join(" – ") : "—"], ["Elements", (p.element_ids || []).length]]);
      body.append(el("p", "Layers are ordinal. Logically parallel work is not resource-feasible work.", "muted")); return; }
    if (sel.kind === "storey") { const ix = idx(m); body.append(el("h3", `Storey ${sel.id}`), el("div", "Storey from the IFC", "chip verified")); facts(body, [["Elements", (ix.storeyEls[sel.id] || []).length], ["Activities touching this storey", (ix.storeyActs[sel.id] || []).length]]);
      body.append(link("Isolate this storey", () => { L.iso = sel.id; $("lc-iso").value = sel.id; applyView(); })); return; }
    if (sel.kind === "activity") { const a = m.act[sel.id]; body.append(el("h3", a.name), el("div", "Generated activity · untimed", "chip verified"));
      facts(body, [["Type", a.type], ["Phase", m.phase[a.phase_id]?.name], ["Dependency layer", m.layerOf[a.id]], ["Elements", a.element_ids.length], ["Qualification", a.qualification_status], ["Duration", "none assigned or shown (untimed)"]]);
      const pre = (m.edgesBy.in[a.id] || []).slice(0, 12), suc = (m.edgesBy.out[a.id] || []).slice(0, 12);
      const dep = (title, list, key) => { if (!list.length) return; body.append(el("h4", `${title} (${list.length}${list.length === 12 ? "+" : ""})`)); const ul = el("ul"); for (const e of list) { const o = m.act[e[key]]; const li = el("li"); li.append(o ? link(o.name, () => rowClick({ kind: "activity", sel: { kind: "activity", id: o.id }, id: "act:" + o.id })) : el("span", String(e[key]))); li.append(el("span", ` · ${e.type || e.kind || "dependency"}`, "muted")); ul.append(li); } body.append(ul); };
      dep("Predecessors", pre, "predecessor"); dep("Successors", suc, "successor"); return; }
    if (sel.kind === "element") { const e = m.el[sel.id], acts = idx(m).elAct[sel.id] || []; body.append(el("h3", `${e.short_id} · ${e.ifc_class}`), el("div", "Element from the IFC", "chip verified"));
      const s = snap(); let d = ""; if (s.models.revised) { const df = window.PMIViewer3D.diffModels(s.models.original, s.models.revised); d = (L.side === "original" ? df.baseline : df.revised).get(sel.id) || ""; }
      facts(body, [["Storey", e.storey_name], ["Material", e.material?.Name || (typeof e.material === "string" ? e.material : "")], ["GlobalId", sel.id], ["Revision status", d], ["Activities building it", acts.length]]);
      if (acts.length) { body.append(el("h4", "Linked activities (highlighted in the programme)")); const ul = el("ul"); for (const a of acts.slice(0, 15)) { const li = el("li"); li.append(link(a.name, () => rowClick({ kind: "activity", sel: { kind: "activity", id: a.id }, id: "act:" + a.id }))); ul.append(li); } body.append(ul); } }
  }
  function quantities(box, m) {
    const by = {}; for (const e of m.gen.elements) { const q = e.quantities || {}; const v = q.net_volume_m3 ?? q.NetVolume ?? q.volume_m3; (by[e.ifc_class] ||= { n: 0, v: 0, hasV: false }).n++; if (typeof v === "number") { by[e.ifc_class].v += v; by[e.ifc_class].hasV = true; } }
    const t = el("table"); const h = el("tr"); ["IFC class", "Elements", "Authored volume (m³)"].forEach(x => h.append(el("th", x))); t.append(h);
    for (const [k, v] of Object.entries(by)) { const tr = el("tr"); tr.append(el("td", k), el("td", String(v.n)), el("td", v.hasV ? v.v.toFixed(2) : "not authored")); t.append(tr); }
    box.append(el("h4", "Quantities read from the IFC"), t);
  }

  function renderPredict(body) {
    body.append(el("h3", "Predictive intelligence"), el("div", "Learned inference · experimental · research only", "chip pending"),
      el("p", "A neural network fitted offline on 40 development rows (39 project IDs; 32 fitting rows and 8 validation rows) predicts ONE whole-project duration descriptor (ProjDura) from nine descriptors. It is never divided across RIBA stages or activities, its unit is unverified, and it is not used to create dates or to schedule. Deterministic construction sequencing and learned inference stay separate."),
      link("Open Predict (original versus revised) →", () => window.PMIConstruct.openPredict()));
  }

  const listOf = (items, none) => { if (!items.length) return el("p", none, "muted"); const ul = el("ul"); for (const i of items) ul.append(el("li", i)); return ul; };

  function setMode(mode) {
    L.mode = mode; const root = $("lc-root"); root.classList.remove("m-programme", "m-4d", "m-build"); root.classList.add("m-" + mode);
    document.querySelectorAll("#lc-modes button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    if (mode !== "programme") { setTimeout(() => { L.viewer?.fit(); applyView(); }, 80); }
    if (mode === "build") { L.stage = 5; L.sel = null; syncTabs(); renderSide(); }
  }

  async function loadDemoProgramme() { try { await window.PMIMemory.api("POST", `/projects/${MEM().project}/programme`, { load_demo: true, actor: sessionStorage.getItem("pmi-actor") || undefined }); await loadLifecycle(); } catch (e) { alert(e.message); } }

  function openEditor(kind) {
    const P = L.prog, base = P?.current_baseline?.stages || {}, dlg = $("lc-dlg") || (() => { const d = document.createElement("dialog"); d.id = "lc-dlg"; document.body.append(d); return d; })();
    dlg.replaceChildren(); const roles = window.PMIMemory.state().roles?.raci_roles || [];
    const intro = introducedStage();
    dlg.append(el("h2", kind === "proposal" ? "Propose revised dates" : "Edit project programme"));
    dlg.append(el("p", kind === "proposal" ? `Proposal bound to ${intro ? intro.rev + " (introduced at Stage " + intro.stage + ")" : "the latest revision"}. The original programme is preserved; this only records a proposal until you explicitly adopt it.` : "Operator-declared planning targets. Leave unknown dates empty; nothing is generated. Construction dates are a planning target, not a computed or approved schedule.", "muted"));
    const err = el("div", undefined, "lc-err"); err.id = "lc-prog-error"; err.setAttribute("role", "alert");
    const tbl = el("div", undefined, "prog-grid"); const heads = ["Stage", "Planned start", "Planned finish", "Actual start", "Actual finish", "Status", "Deadline", "Open-ended", "Responsible role", "Depends on", "Milestones (name | date per line)", "Notes", "Provenance"];
    heads.forEach(h => tbl.append(el("b", h, "ph")));
    const inputs = {};
    for (let i = 0; i < 8; i++) {
      const st = base[String(i)] || {}, f = {}; inputs[i] = f; tbl.append(el("b", `${i} · ${RIBA[i].name}`, "pn"));
      const d = (k) => { const x = el("input"); x.type = "date"; x.value = st[k] || ""; x.setAttribute("aria-label", `Stage ${i} ${k.replace("_", " ")}`); x.dataset.k = k; x.dataset.stage = i; f[k] = x; tbl.append(x); };
      ["planned_start", "planned_finish", "actual_start", "actual_finish"].forEach(d);
      const ss = el("select"); ss.setAttribute("aria-label", `Stage ${i} status`); for (const k of Object.keys(STATUS)) ss.append(new Option(STATUS[k][0].replace(/^\S+\s/, ""), k)); ss.value = (L.lc?.declared ? L.lc.statuses[String(i)] : "not_started") || "not_started"; ss.disabled = kind === "proposal"; f.status = ss; tbl.append(ss);
      const dt = el("select"); dt.setAttribute("aria-label", `Stage ${i} deadline type`); for (const [v, t] of [["", "—"], ["fixed", "Fixed"], ["flexible", "Flexible"]]) dt.append(new Option(t, v)); dt.value = st.deadline_type || ""; f.deadline_type = dt; tbl.append(dt);
      const oe = el("input"); oe.type = "checkbox"; oe.checked = !!st.open_ended; oe.setAttribute("aria-label", `Stage ${i} open-ended`); f.open_ended = oe; tbl.append(oe);
      const rr = el("select"); rr.setAttribute("aria-label", `Stage ${i} responsible role`); rr.append(new Option("—", "")); roles.forEach(r => rr.append(new Option(r, r))); rr.value = st.responsible_role || raciFor(i).r.split(", ")[0].replace("not set", "") || ""; f.responsible_role = rr; tbl.append(rr);
      const dp = el("input"); dp.placeholder = "e.g. 2,3"; dp.value = (st.depends_on || []).join(","); dp.setAttribute("aria-label", `Stage ${i} depends on`); f.depends_on = dp; tbl.append(dp);
      const ms = el("textarea"); ms.rows = 2; ms.value = (st.milestones || []).map(m => `${m.name} | ${m.date || ""}`).join("\n"); ms.setAttribute("aria-label", `Stage ${i} milestones`); f.milestones = ms; tbl.append(ms);
      const nt = el("input"); nt.value = st.notes || ""; nt.setAttribute("aria-label", `Stage ${i} notes`); f.notes = nt; tbl.append(nt);
      const pv = el("input"); pv.value = st.provenance || (kind === "baseline" ? "Declared by the project manager" : ""); pv.setAttribute("aria-label", `Stage ${i} provenance`); f.provenance = pv; tbl.append(pv);
    }
    const wrap = el("div", undefined, "prog-wrap"); wrap.append(tbl); dlg.append(wrap);
    const reason = el("textarea"); reason.id = "lc-prog-reason"; reason.rows = 2; reason.placeholder = kind === "proposal" ? "Reason for the proposed date change (required)" : "Note for the record (optional)"; reason.setAttribute("aria-label", "Reason"); dlg.append(reason, err);
    const collect = () => { const o = {}; for (let i = 0; i < 8; i++) { const f = inputs[i]; o[i] = { ...(base[String(i)] || {}), planned_start: f.planned_start.value || null, planned_finish: f.planned_finish.value || null, actual_start: f.actual_start.value || null, actual_finish: f.actual_finish.value || null, deadline_type: f.deadline_type.value || null, open_ended: f.open_ended.checked, responsible_role: f.responsible_role.value || null,
      depends_on: f.depends_on.value.split(/[ ,]+/).filter(Boolean), milestones: f.milestones.value.split("\n").map(x => x.split("|")).filter(a => a[0].trim()).map(a => ({ name: a[0].trim(), date: (a[1] || "").trim() || null })), notes: f.notes.value, provenance: f.provenance.value }; } return o; };
    const row = el("div", undefined, "row");
    const save = el("button", kind === "proposal" ? "Record proposal" : "Save programme", "btn primary"); save.id = "lc-prog-save"; save.type = "button";
    save.onclick = async () => {
      err.textContent = ""; const actor = sessionStorage.getItem("pmi-actor") || undefined;
      try {
        if (kind === "proposal") await window.PMIMemory.api("POST", `/projects/${MEM().project}/programme/proposals`, { revision_id: intro?.rev || MEM().data.pointers.latest_submitted, stages: collect(), reason: reason.value, actor });
        else { await window.PMIMemory.api("POST", `/projects/${MEM().project}/programme`, { stages: collect(), note: reason.value, actor });
          const st = {}; for (let i = 0; i < 8; i++) { const cur = L.lc?.declared ? L.lc.statuses[String(i)] : "not_started"; if (inputs[i].status.value !== cur || !L.lc?.declared) st[i] = inputs[i].status.value; } if (Object.keys(st).length) await window.PMIMemory.api("POST", `/projects/${MEM().project}/lifecycle`, { statuses: st, actor }); }
        dlg.close(); await loadLifecycle(); await window.PMIMemory.reload();
      } catch (e) { err.textContent = e.message; }
    };
    const demo = el("button", "Load demonstration programme", "btn"); demo.type = "button"; demo.id = "lc-prog-demo"; demo.hidden = kind === "proposal"; demo.onclick = async () => { await loadDemoProgramme(); dlg.close(); };
    const cancel = el("button", "Cancel", "btn quiet"); cancel.type = "button"; cancel.onclick = () => dlg.close(); row.append(save, demo, cancel); dlg.append(row);
    dlg.showModal();
  }

  // ---- orchestration ---------------------------------------------------------------------------------------------------------------------------
  function keyNow() { const s = snap(); return [s.models.original?.gen.binding.model_sha256, s.models.revised?.gen.binding.model_sha256, s.impact?.context?.assessment_id].join("|"); }
  function refreshAll() {
    if (!L.built) build();
    const m = model(), empty = $("lc-empty");
    empty.hidden = !!m;
    if (!m) { empty.replaceChildren(el("b", "No model is loaded. "), document.createTextNode("Open Project Memory to select two stored revisions, or compare two IFC files in Model Intelligence. "), link("Open Project Memory", () => window.PMIShell.show("mem")), document.createTextNode(" "), link("Open Model Intelligence", () => window.PMIShell.show("model"))); }
    $("lc-iso").replaceChildren(new Option("All storeys", "")); if (m) for (const s of idx(m).storeys) $("lc-iso").append(new Option(s, s)); $("lc-iso").value = L.iso;
    $("lc-type").replaceChildren(new Option("All activity types", "")); if (m) for (const t of idx(m).types) $("lc-type").append(new Option(t, t)); $("lc-type").value = L.type;
    renderContext(); renderRail(); renderGantt(); applyView(); renderSide(); syncTabs();
    if (!L.lcLoaded || L.lcProject !== MEM().project) { L.lcLoaded = true; L.lcProject = MEM().project; loadLifecycle(); }
  }
  function onModelsChanged() {
    const k = keyNow();
    if (k === L.key) return;
    stop(); L.key = k; L.side = "original"; L.sel = null; L.linked = null; L.step = 0; L.iso = ""; L.diff = false; L.open = new Set(); L.filter = L.type = ""; cache.has && 0;
    if (L.built) { $("lc-filter") && ($("lc-filter").value = ""); refreshAll(); }
  }
  document.addEventListener("pmi-models-changed", onModelsChanged);
  window.PMIShell?.on((type, v) => { if (type === "view" && v !== "life" && document.body.classList.contains("lc-fullscreen")) $("lc-full").click(); if (type === "view" && v === "life") { (async () => { await window.PMIMemory.reload(); onModelsChanged(); refreshAll(); if (!model()) { const r = await window.PMIMemory.ensureModels(); if (r.ok) { onModelsChanged(); refreshAll(); } } L.lcLoaded = false; refreshAll(); })(); } else if (type === "view") stop(); });
  document.addEventListener("pmi-role-changed", () => { renderRail(); renderGantt(); renderSide(); });
  window.PMILifecycle = { setContext(lc, prog) { L.lc = lc; L.prog = prog; }, consequences: () => ({ stages: impactByStage(), intro: introducedStage(), facts: revisionFacts() }), reload: loadLifecycle, refresh: refreshAll, state: () => L, viewer: () => L.viewer, RIBA };
})();
