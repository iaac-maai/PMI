/* Decision Intelligence workspace. Shows only what the server returns: no value is computed, estimated or filled in here.
   "Unavailable" is never drawn as zero. Geometry changes only when a registered IFC exists; no programme is drawn without a calculation.
   Roles are a self-declared demonstration, not authentication. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const W = () => window.PMIRequests, MEM = () => window.PMIMemory, V = () => window.PMIViewer3D;
  const el = (...a) => W().el(...a), btn = (...a) => W().btn(...a);
  const KEYS = ["cost", "environment", "time"];
  const STATUS = { leads: ["★ Leads on these priorities", "lead"], eligible: ["● Eligible", "ok"], dominated: ["◌ Dominated", "dom"], excluded_by_limit: ["■ Excluded by a hard limit", "no"],
    not_feasible: ["✕ Refused: not feasible", "no"], unavailable_objective: ["? Not ranked: data unavailable", "na"], unresolved: ["? Feasibility unresolved", "na"], context: ["– Context only", "na"] };
  const THREAD = { selected: "Preferred by project manager", awaiting_professional: "With the professional for verification", professional_accepted: "Accepted by the professional",
    professional_rejected: "Returned by the professional", with_client: "With the client", client_approved: "Approved by the client", client_changes_requested: "Client requested changes",
    rejected: "Rejected", withdrawn: "Withdrawn", superseded: "Superseded" };
  const ACTION = { assign_verification: "Assign professional verification", professional_accept: "Accept (with reason)", professional_reject: "Reject (with reason)", submit_to_client: "Submit to client",
    client_approve: "Approve this proposal", client_request_changes: "Request changes", reject_alternative: "Reject", withdraw: "Withdraw" };
  const NEEDS_TEXT = ["professional_accept", "professional_reject", "client_approve", "client_request_changes", "reject_alternative", "withdraw"];
  // categorical slots in fixed order (reference palette); an alternative keeps its colour, whatever its rank
  const SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"];
  const S = { mode: "geometry", pair: [null, null], policy: "balanced", weights: { cost: 34, environment: 33, time: 33 }, constraints: {}, result: null, selected: null, axes: ["cost", "environment"],
    meta: null, context: null, threads: [], snapshot: null, proposals: [], viewers: [], models: null, shownRevision: null, epoch: 0, previewEpoch: 0, loading: false, timer: null, message: "" };

  async function api(method, path, body) {
    const headers = { "X-PMI-Demo-Role": MEM().role() };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const r = await fetch("/api/v1/decision" + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.error || `Service answered ${r.status}`); e.status = r.status; e.code = j.code; throw e; }
    return j;
  }
  const project = () => MEM().state().project;
  const P = path => `/projects/${project()}${path}`;
  const fmt = v => (v === null || v === undefined ? "Unavailable" : Math.round(v).toLocaleString("en-GB"));
  const pct = w => `${Math.round(w * 1000) / 10}%`;
  const short = h => (h || "").slice(0, 10) + "…";
  const section = (id, kicker, title) => { const s = el("section", undefined, "di-section"); s.id = id; const h = el("header"); h.append(el("span", kicker, "caps di-kicker"), el("h2", title)); s.append(h); return s; };
  const table = (head, rows, id) => { const t = el("table", undefined, "wf-table"); if (id) t.id = id; const tr = el("tr"); for (const h of head) tr.append(el("th", h)); t.append(tr);
    for (const r of rows) { const x = el("tr"); for (const c of r) { const d = el("td"); if (c instanceof Node) d.append(c); else d.textContent = c ?? "—"; x.append(d); } t.append(x); } const wrap = el("div", undefined, "di-scroll"); wrap.append(t); return wrap; };
  const list = (items, cls) => { const u = el("ul", undefined, cls); for (const i of items) u.append(el("li", i)); return u; };
  const field = (label, control) => { const l = el("label", label, "wf-field"); l.append(control); return l; };
  const say = (text, error = false) => { S.message = text; const m = $("di-message"); if (m) { m.textContent = text; m.classList.toggle("error", error); } };
  const canRecord = () => MEM().role() === "project_manager";

  /* ---- shell -------------------------------------------------------------------------------------------------------------------------- */
  function dispose() { for (const v of S.viewers) v.dispose(); S.viewers = []; S.shownRevision = null; }

  async function render() {
    const my = ++S.epoch; S.loading = true; dispose();
    const root = $("di-root"); if (!root) return;
    root.replaceChildren(el("p", "Loading the decision workspace…", "muted"));
    try {
      await MEM().reload();
      S.meta = S.meta || await (await fetch("/api/v1/decision/meta", { headers: { "X-PMI-Demo-Role": MEM().role() } })).json();
      if (my !== S.epoch) return;
      if (MEM().role() === "client") await renderClient(root, my); else await renderInternal(root, my);
    } catch (e) { if (my === S.epoch) root.replaceChildren(el("div", e.message, "notice blocked")); }
    finally { if (my === S.epoch) S.loading = false; }
  }

  async function renderInternal(root, my) {
    root.replaceChildren();
    const modes = el("div", undefined, "di-modes five"); modes.setAttribute("role", "group"); modes.setAttribute("aria-label", "What to evaluate");
    for (const [k, t, d] of [["geometry", "Geometry assessment", "Measured from the V1, V2 and V3 IFC files."], ["preliminary", "Preliminary scenario", "Cost, carbon and effort from your declared values."],
      ["qualified", "Qualified engineering", "Approved inputs only. None yet."], ["revision", "Project revisions", "Your registered uploads and decision workflow."], ["synthetic", "Synthetic demonstration", "Invented inputs. Not your project."]]) {
      const b = btn("", () => { S.mode = k; S.result = null; S.selected = null; render(); }, "di-mode"); b.id = `di-mode-${k}`; b.setAttribute("aria-pressed", String(S.mode === k)); b.append(el("b", t), el("span", d)); modes.append(b);
    }
    root.append(modes);
    if (window.PMIAssessment.modes.includes(S.mode)) { const host = el("div"); host.id = "as-root"; root.append(host); await window.PMIAssessment.render(S.mode); return; }
    if (!project()) { root.append(el("div", "No project is registered yet. Create one and register IFC revisions in Project Memory.", "notice info")); return; }
    root.append(W().projectPicker(() => { S.pair = [null, null]; S.result = null; S.selected = null; render(); }));
    const revisions = MEM().state().data?.revisions || [];
    const message = el("p", S.message, "wf-msg"); message.id = "di-message"; message.setAttribute("role", "status"); root.append(message);
    if (S.mode === "synthetic") { const b = el("div", undefined, "di-hypothetical"); b.id = "di-hypothetical"; b.append(el("b", "HYPOTHETICAL DEMONSTRATION"), el("span", "Every figure below is invented. It is not this project, not a calculation about any building, and carries no engineering approval.")); root.append(b); }
    const jump = el("nav", undefined, "wf-jump"); jump.setAttribute("aria-label", "Sections");
    for (const [id, t] of [["di-context", "1 Context"], ["di-priorities", "2 Priorities"], ["di-alternatives", "3 Alternatives"], ["di-compare", "4 Compare"], ["di-detail", "5 Explain"], ["di-decide", "6 Decide"], ["di-evidence", "7 Evidence"]])
      jump.append(btn(t, () => $(id)?.scrollIntoView({ block: "start" }), "btn quiet"));
    root.append(jump);
    const context = section("di-context", "1 · Decision context", S.mode === "revision" ? "What changed, and what it touches" : "The hypothetical situation");
    const priorities = section("di-priorities", "2 · Priorities and constraints", "What matters, and what cannot be crossed");
    const results = el("div"); results.id = "di-results";
    const decide = section("di-decide", "6 · Decision workflow", "Who decided what, and why");
    const evidence = section("di-evidence", "7 · Evidence and limits", "What kind of knowledge this is");
    root.append(context, priorities, results, decide, evidence);

    if (revisions.length) {
      const ids = revisions.map(r => r.revision_id);
      if (!ids.includes(S.pair[0]) || !ids.includes(S.pair[1])) S.pair = [ids[0], ids.length > 1 ? ids.at(-1) : null];
    } else S.pair = [null, null];
    const query = S.pair[1] ? `?a=${S.pair[0]}&b=${S.pair[1]}` : "";
    S.context = await api("GET", P("/context") + query);
    if (my !== S.epoch) return;
    buildPriorities(priorities);
    buildEvidence(evidence);
    if (S.mode === "synthetic") context.append(el("p", "A made-up revision adds scope to a made-up concrete frame, and the team compares ways of delivering that same revised scope.", "di-lead"),
      el("p", "No IFC model is attached to this demonstration, so no 3D geometry is shown for it. This project's models are not borrowed to illustrate it.", "muted"));
    const ready = S.mode === "synthetic" || S.pair[1];
    if (S.mode === "revision") buildContext(context, my);   // loads 3D in the background
    if (ready) await preview(); else results.append(el("div", "Register at least two IFC revisions in Project Memory to evaluate a revision, or open the hypothetical demonstration.", "notice info"));
    if (my !== S.epoch) return;
    await refreshThreads(decide);
  }

  /* ---- 1 context -------------------------------------------------------------------------------------------------------------------------- */
  function buildContext(box, my) {
    const c = S.context, revisions = c.revisions;
    if (!revisions.length) { box.append(el("div", "This project has no registered revision. Nothing else is substituted.", "notice info")); return; }
    const pickers = el("div", undefined, "di-row");
    const make = (index, id, label) => { const s = el("select"); s.id = id; for (const r of revisions) s.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id)); s.value = S.pair[index] || "";
      s.onchange = () => { S.pair[index] = s.value; if (S.pair[0] >= S.pair[1]) { say("Choose an earlier original and a later revision.", true); return; } say(""); S.result = null; S.selected = null; render(); }; return field(label, s); };
    pickers.append(make(0, "di-rev-a", "Original revision"), make(1, "di-rev-b", "Revised revision"));
    box.append(pickers);
    const stage = c.lifecycle.focal_stage;
    box.append(table(["Registered baseline", "Latest submitted", "Formally accepted", "Current lifecycle stage"],
      [[c.pointers.original_baseline, c.pointers.latest_submitted, c.pointers.latest_formally_accepted || "None recorded", stage === null || stage === undefined ? "Not declared" : W().stageName(stage)]], "di-pointers"));
    if (!c.pair) { box.append(el("div", "Only one revision is registered: there is no change to evaluate yet.", "notice info")); return; }

    const models = el("div", undefined, "di-models"); models.id = "di-models"; box.append(models);
    const note = el("p", "Loading the exact registered IFC files…", "muted"); note.id = "di-3d-note"; box.append(note);

    const q = c.consequences;
    if (!q) {
      const d = el("div", undefined, "notice info"); d.id = "di-no-comparison";
      d.append(el("span", `No stored comparison for ${c.pair[0]} → ${c.pair[1]}, so consequences, quantities and affected activities are not shown.`));
      const go = btn("Compare these two revisions now", async () => { go.disabled = true; say("Comparing the two registered revisions. This takes a minute or two…");
        try { const r = await MEM().api("POST", `/projects/${project()}/comparisons`, { a: c.pair[0], b: c.pair[1] }); await MEM().api("POST", `/projects/${project()}/comparisons/${r.comparison_id}/tasks`, {}); say("Comparison stored."); render(); }
        catch (e) { say(e.message, true); go.disabled = false; } }, "btn primary"); go.id = "di-compare-now";
      d.append(document.createElement("br"), go); box.append(d);
    } else {
      const tiles = el("div", undefined, "di-tiles"); tiles.id = "di-consequences";
      for (const [label, value, hint] of [["Added", q.elements.counts.added, "elements"], ["Modified", q.elements.counts.modified, "elements changed directly"], ["Deleted", q.elements.counts.removed, "elements"],
        ["Indirect", q.elements.counts.interface_only, "only a contact changed"], ["Activities", q.affected_activities, "unique, affected"], ["Phases", q.affected_phases.length, "with identified impact"]]) {
        const t = el("div", undefined, "di-tile"); t.append(el("span", label, "caps"), el("b", value === null || value === undefined ? "Unavailable" : String(value)), el("span", hint, "muted")); tiles.append(t);
      }
      box.append(tiles);
      for (const [key, title] of [["added", "Added elements"], ["modified", "Modified elements"], ["removed", "Deleted elements"], ["interface_only", "Indirectly affected elements"]]) {
        const items = q.elements[key]; if (!items.length) continue;
        const d = el("details"); d.className = "di-elements"; d.append(el("summary", `${title} (${q.elements.counts[key]})`));
        const wrap = el("div", undefined, "di-chips"); for (const e of items.slice(0, 80)) wrap.append(btn(`${e.name} · ${String(e.ifc_class || "").replace(/^Ifc/, "")}`, () => highlight(e.gid), "di-chip")); d.append(wrap); box.append(d);
      }
      box.append(el("h3", "Quantity differences"), table(["Element type", "Original m³", "Revised m³", "Change m³"], q.volumes_m3.map(v => [v.ifc_class.replace(/^Ifc/, ""), v.baseline, v.revised, (v.change > 0 ? "+" : "") + v.change]), "di-volumes"), el("p", q.quantity_note, "muted"));
      box.append(el("h3", "Affected construction phases"), q.affected_phases.length ? list(q.affected_phases, "di-inline") : el("p", "None identified within current coverage.", "muted"),
        el("h3", "RIBA stages with proposed review tasks"), c.riba_stages_affected.length ? table(["Stage", "Rule-proposed review tasks"], c.riba_stages_affected.map(s => [`${s.stage} · ${s.name}`, s.review_tasks]), "di-riba") : el("p", "No review task has been proposed for this comparison.", "muted"));
    }
    const programme = c.programme.current_baseline;
    box.append(el("h3", "Programme evidence"), programme ? table(["Stage", "Planned start", "Planned finish", "Deadline type"], programme.stages.map(s => [s.stage ?? s.riba_stage, s.planned_start, s.planned_finish, s.deadline_type]), "di-programme")
      : el("p", "No programme has been declared for this project. No dates are inferred.", "muted"));
    if (programme) box.append(el("p", programme.is_demo ? "These are demonstration dates entered by a person, not a calculated schedule." : "Dates as declared by a person, not a calculated schedule.", "muted"));
    box.append(el("h3", "Client requests on these revisions"), c.change_requests.length ? table(["Request", "Status", "Description", "Assigned to"], c.change_requests.map(r => [r.request_id, W().STATUS[r.status] || r.status, r.description, r.assignee || "Nobody"]), "di-requests") : el("p", "None.", "muted"),
      el("h3", "Existing project decisions"), c.pm_decisions.length ? table(["When", "Who", "Decision", "Reason"], c.pm_decisions.map(d => [W().when(d.ts), d.actor, `${d.scope.replace(/_/g, " ")}: ${d.decision.replace(/_/g, " ")}`, d.rationale]), "di-prior") : el("p", "None recorded for these revisions.", "muted"));
    const raci = Object.entries(c.raci || {}).length ? "Project RACI is recorded in Project Memory (proposed, not contractual)." : "No RACI assignment is recorded.";
    box.append(el("h3", "Responsible professionals"), c.responsibles.length ? table(["Person", "Role", "Through"], c.responsibles.map(p => [p.who, p.role || "Not stated", p.source]), "di-people") : el("p", "No professional is assigned to a request on these revisions.", "muted"), el("p", raci, "muted"));
    load3d(c.pair[0], c.pair[1], my);
  }

  async function load3d(a, b, my) {
    const note = () => $("di-3d-note");
    try {
      if (!await W().showRevisions(a, b)) throw new Error("The registered revisions could not be loaded.");
      if (my !== S.epoch) return;
      const models = window.PMIConstruct.snapshot().models, A = models.original, B = models.revised, grid = $("di-models");
      if (!grid || !A || !B) throw new Error("The registered revisions could not be loaded.");
      dispose(); grid.replaceChildren();
      const diff = V().diffModels(A, B);
      const make = (model, label, d) => { const box = el("div", undefined, "di-viewer"); box.append(el("span", label, "di-viewer-label")); const host = el("div", undefined, "di-host"); box.append(host); grid.append(box); const v = V().create(host, {}); S.viewers.push(v); return { v, model, d, label: box.firstChild }; };
      const views = [make(A, `Original · ${a}`, diff.baseline), make(B, `Revised · ${b} · changes highlighted`, diff.revised)];
      S.models = { views, pair: [a, b] };
      for (const x of views) { await x.v.setModel(x.model); if (my !== S.epoch) return; await x.v.setMode({ kind: "diff", diff: x.d, highlight: null, selected: null }); }
      S.shownRevision = b; grid.dataset.ready = "true";
      if (note()) note().textContent = "Both views are generated from the registered IFC bytes of these two revisions.";
    } catch (e) { if (my === S.epoch && note()) note().textContent = `3D is unavailable: ${e.message} Nothing else is shown in its place.`; }
  }

  async function highlight(gid) {
    for (const x of S.models?.views || []) if (S.viewers.includes(x.v)) await x.v.setMode({ kind: "diff", diff: x.d, highlight: new Set([gid]), selected: gid });
    $("di-models")?.scrollIntoView({ block: "center" });
  }

  /* ---- 2 priorities ------------------------------------------------------------------------------------------------------------------------ */
  function body(extra) { const b = { kind: S.mode, policy: S.policy, weights: S.weights, constraints: S.constraints, ...extra }; if (S.mode === "revision") [b.a, b.b] = S.pair; return b; }
  const schedulePreview = () => { clearTimeout(S.timer); S.timer = setTimeout(preview, 200); };

  function buildPriorities(box) {
    const policies = el("div", undefined, "di-policies"); policies.setAttribute("role", "radiogroup"); policies.setAttribute("aria-label", "Optimization policy");
    for (const [k, t] of Object.entries(S.meta.policies)) {
      const l = el("label", undefined, "di-policy"); const r = el("input"); r.type = "radio"; r.name = "di-policy"; r.value = k; r.id = `di-policy-${k}`; r.checked = S.policy === k;
      r.onchange = () => { S.policy = k; sliders(); schedulePreview(); }; l.append(r, el("span", t)); policies.append(l);
    }
    box.append(policies);
    const grid = el("div", undefined, "di-sliders"); box.append(grid);
    const names = { cost: "Cost", environment: "Environment", time: "Time" };
    const bar = el("div", undefined, "di-weightbar"); bar.id = "di-weightbar"; bar.setAttribute("role", "img");
    const inputs = {};
    for (const k of KEYS) {
      const row = el("label", undefined, "di-slider"); const i = el("input"); i.type = "range"; i.min = 0; i.max = 100; i.step = 1; i.id = `di-weight-${k}`; i.setAttribute("aria-label", `${names[k]} priority`);
      const out = el("output"); out.id = `di-share-${k}`;
      i.oninput = () => { S.weights = { ...S.weights, [k]: +i.value }; S.policy = "custom"; $("di-policy-custom").checked = true; sliders(); schedulePreview(); };
      inputs[k] = { i, out }; row.append(el("span", names[k], `di-obj ${k}`), i, out); grid.append(row);
    }
    box.append(bar);
    function sliders() {
      const shown = S.policy === "custom" ? S.weights : S.policy === "balanced" ? { cost: 1, environment: 1, time: 1 } : Object.fromEntries(KEYS.map(k => [k, k === S.policy ? 1 : 0]));
      const total = KEYS.reduce((s, k) => s + shown[k], 0);
      bar.replaceChildren(); const words = [];
      for (const k of KEYS) {
        const share = total ? shown[k] / total : 0;
        inputs[k].i.value = S.policy === "custom" ? S.weights[k] : Math.round(share * 100); inputs[k].out.textContent = pct(share); words.push(`${names[k]} ${pct(share)}`);
        if (share > 0) { const seg = el("span", `${names[k]} ${pct(share)}`, `di-seg ${k}`); seg.style.flexGrow = share; bar.append(seg); }
      }
      bar.setAttribute("aria-label", total ? `Normalised weights: ${words.join(", ")}` : "All priorities are zero");
      if (!total) bar.append(el("span", "All priorities are zero: raise at least one.", "di-seg zero"));
    }
    sliders();

    box.append(el("h3", "Constraints"), el("p", "A hard limit removes an alternative from ranking. A preference is reported but removes nothing. Engineering feasibility is always mandatory and cannot be weighted.", "muted"));
    const rows = el("div", undefined, "di-constraints"); box.append(rows);
    for (const [key, spec] of Object.entries(S.meta.constraints)) {
      const row = el("div", undefined, "di-constraint"); row.dataset.constraint = key;
      const mode = el("select"); mode.id = `di-mode-for-${key}`; mode.setAttribute("aria-label", `${spec.label}: hard limit or preference`); mode.append(new Option("Hard limit", "hard"), new Option("Preference", "preference")); mode.value = S.constraints[key]?.mode || "hard";
      let control, read;
      if (spec.type === "set") {
        control = el("div", undefined, "di-checks");
        for (const [v, t] of Object.entries(S.meta.requirements)) { const l = el("label"); const c = el("input"); c.type = "checkbox"; c.value = v; c.id = `di-lock-${v}`; c.checked = !!S.constraints[key]?.value.includes(v); c.onchange = () => update(); l.append(c, el("span", t)); control.append(l); }
        read = () => { const v = [...control.querySelectorAll("input:checked")].map(c => c.value); return v.length ? v : null; };
      } else {
        control = el("input"); control.type = spec.type; control.id = `di-c-${key}`; control.setAttribute("aria-label", spec.label); if (spec.type === "number") { control.min = 0; control.placeholder = "Not set"; }
        control.value = S.constraints[key]?.value ?? ""; control.oninput = () => update();
        read = () => (control.value === "" ? null : spec.type === "number" ? Number(control.value) : control.value);
      }
      const update = () => { const v = read(); const next = { ...S.constraints }; if (v === null) delete next[key]; else next[key] = { value: v, mode: mode.value }; S.constraints = next; schedulePreview(); };
      mode.onchange = update;
      const unit = spec.objective && S.mode === "synthetic" ? ` · ${S.meta.units[spec.objective]}` : "";
      row.append(el("span", spec.label + unit, "di-clabel"), control, mode); rows.append(row);
    }
    const actions = el("div", undefined, "di-row");
    const record = btn("Record this evaluation", async () => {
      record.disabled = true;
      try { S.snapshot = await api("POST", P("/snapshots"), body({ actor: W().actor(), client_token: crypto.randomUUID() })); S.result = S.snapshot.result; renderResults(); say(`Evaluation ${S.snapshot.snapshot_id} recorded in Project Memory. It will not change.`); await refreshThreads($("di-decide")); }
      catch (e) { say(e.message, true); }
      record.disabled = !canRecord();
    }, "btn primary"); record.id = "di-record"; record.disabled = !canRecord();
    actions.append(record, el("span", canRecord() ? "Moving the controls only previews; nothing is written until you record." : "Only the project manager demonstration role records evaluations. You can preview.", "muted"));
    box.append(actions);
  }

  async function preview() {
    const my = ++S.previewEpoch, epoch = S.epoch;
    try {
      const result = await api("POST", P("/preview"), body());
      if (my !== S.previewEpoch || epoch !== S.epoch) return;
      S.result = result; S.snapshot = null; say(""); renderResults();
    } catch (e) { if (my === S.previewEpoch && epoch === S.epoch) { say(e.message, true); $("di-results")?.replaceChildren(el("div", e.message, "notice blocked")); S.result = null; } }
  }

  /* ---- 3-5 results -------------------------------------------------------------------------------------------------------------------------- */
  const colour = id => SERIES[Math.max(0, S.result.alternatives.filter(a => a.role !== "original_scope").findIndex(a => a.id === id)) % SERIES.length];
  const tag = id => id.replace(/^SYN-/, "").replace(/^ALT-(\d+)-.*/, "P$1").replace("AS-REVISED", "REV");

  function renderResults() {
    const root = $("di-results"); if (!root || !S.result) return;
    const r = S.result;
    if (!r.alternatives.some(a => a.id === S.selected)) S.selected = r.leaders[0] || r.alternatives.find(a => a.role !== "original_scope")?.id || r.alternatives[0]?.id;
    const alternatives = section("di-alternatives", "3 · Alternatives", "Ways of responding");
    const verdict = el("div", undefined, r.recommendation ? "di-verdict" : "di-verdict none"); verdict.id = "di-verdict";
    verdict.append(el("span", S.snapshot ? `Recorded evaluation ${S.snapshot.snapshot_id}` : "Preview · not recorded", "caps"), el("p", r.recommendation ? r.recommendation.text : r.no_recommendation_reason));
    alternatives.append(verdict);
    if (r.kind === "revision") { const d = el("details"); d.id = "di-why-unavailable"; d.append(el("summary", "Why uploaded revisions have no cost, carbon or time"), unavailablePanel(r));
      alternatives.append(el("div", "Quantities, preliminary cost, carbon and effort for the registered V1, V2 and V3 models are under Geometry assessment and Preliminary scenario above.", "notice info"), d); }
    const cards = el("div", undefined, "di-cards"); cards.id = "di-cards";
    const order = [...r.alternatives].sort((x, y) => (x.rank ?? (x.status === "context" ? 100 : 99)) - (y.rank ?? (y.status === "context" ? 100 : 99)));
    if (r.hypothetical) alternatives.append(el("p", "Percentages compare each alternative with the revised design built the reference way (REF). Cost is in synthetic units; time is a working-hour bound, not a duration or date.", "di-key"));
    for (const a of order) cards.append(card(a));
    alternatives.append(cards);
    if (r.generation_blocked) { const d = el("div", undefined, "notice"); d.id = "di-generation"; d.append(el("b", r.generation_blocked.text), el("p", "Automatic generation would need:"), list(r.generation_blocked.required)); alternatives.append(d); }
    if (r.kind === "revision") alternatives.append(proposalForm());
    const compare = section("di-compare", "4 · Multi-objective comparison", "Trade-offs, before and after priorities");
    comparison(compare, r);
    const detail = section("di-detail", "5 · Explanation and linkage", "Why this result");
    const decideBox = el("div"); decideBox.id = "di-choose";
    detail.append(explain(r), decideBox);
    root.replaceChildren(alternatives, compare, detail);
    chooser(decideBox);
  }

  function unavailablePanel(r) {
    const box = el("div", undefined, "di-unavailable"); box.id = "di-unavailable";
    for (const k of KEYS) {
      const u = r.unavailable[k], t = el("article");
      t.append(el("span", S.meta.objectives[k], "caps"), el("b", "Unavailable"), el("p", u.reason));
      const d = el("dl");
      const add = (term, def) => { d.append(el("dt", term)); const dd = el("dd"); if (Array.isArray(def)) dd.append(list(def)); else dd.textContent = def; d.append(dd); };
      add("Responsible", u.responsible); add("Qualification status", "Not qualified · no receipt recorded");
      t.append(d);
      for (const [title, items] of [["Required input", u.required], ["What stays unavailable", u.items]]) { const x = el("details"); x.append(el("summary", `${title} (${items.length})`), list(items)); if (title === "Required input") x.open = true; t.append(x); }
      box.append(t);
    }
    return box;
  }

  function card(a) {
    const [label, tone] = STATUS[a.status];
    const c = el("article", undefined, `di-card ${tone}`); c.dataset.alternative = a.id; c.dataset.status = a.status; c.setAttribute("aria-current", String(a.id === S.selected));
    const head = el("div", undefined, "di-card-head");
    const id = el("span", tag(a.id), "di-tag"); if (a.role !== "original_scope") id.style.borderColor = colour(a.id);
    head.append(id, el("h3", a.title)); c.append(head);
    const badges = el("div", undefined, "di-badges"); badges.append(el("span", label, `di-status ${tone}`));
    if (a.pareto) badges.append(el("span", "◆ Non-dominated", "di-status pareto"));
    if (a.rank) badges.append(el("span", `Rank ${a.rank}`, "di-status"));
    if (S.result.hypothetical) badges.append(el("span", "Hypothetical", "di-status hyp"));
    c.append(badges);
    const values = el("dl", undefined, "di-values");
    for (const k of KEYS) {
      values.append(el("dt", S.meta.objectives[k]));
      const dd = el("dd"); const v = a.values[k];
      if (v === null) { dd.append(el("span", "Unavailable", "di-na")); dd.title = a.unavailable[k] || ""; }
      else { dd.append(el("b", fmt(v)), el("span", ` ${{ cost: "units", environment: "kgCO2e", time: "hours" }[k]}`, "muted")); const d = a.delta_percent[k]; if (d !== null) dd.append(el("span", `${d > 0 ? "▲ +" : d < 0 ? "▼ " : "＝ "}${d}%`, `di-delta ${d > 0 ? "up" : d < 0 ? "down" : ""}`)); }
      values.append(dd);
    }
    c.append(values, el("p", a.explanation.verdict, "di-why"));
    const show = btn(a.id === S.selected ? "Shown below" : "Explain and show", () => { S.selected = a.id; renderResults(); showGeometry(a); $("di-detail")?.scrollIntoView({ block: "start" }); }, "btn quiet"); show.dataset.show = a.id; c.append(show);
    return c;
  }

  function svg(tagName, attrs = {}, text) { const n = document.createElementNS("http://www.w3.org/2000/svg", tagName); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); if (text !== undefined) n.textContent = text; return n; }
  const tip = (node, text) => { node.append(svg("title", {}, text)); return node; };

  function bars(key, r) {
    const rows = r.alternatives, max = Math.max(1, ...rows.map(a => a.values[key] || 0));
    const reference = rows.find(a => a.role === "reference")?.values[key];
    const H = 24, W0 = 360, left = 46, right = 62;
    const fig = el("figure", undefined, "di-figure");
    fig.append(el("figcaption", `${S.meta.objectives[key]} · ${S.meta.units[key]}`));
    const s = svg("svg", { viewBox: `0 0 ${W0} ${rows.length * H + 6}`, role: "img", "aria-label": `${S.meta.objectives[key]} per alternative. The same values are in the table below.` });
    rows.forEach((a, i) => {
      const y = i * H + 3, v = a.values[key];
      s.append(svg("text", { x: left - 6, y: y + 15, "text-anchor": "end", class: "di-axis" }, tag(a.id)));
      if (v === null) { s.append(svg("rect", { x: left, y: y + 4, width: W0 - left - right, height: 14, class: "di-bar-na" }), svg("text", { x: left + 6, y: y + 15, class: "di-axis" }, "Unavailable")); return; }
      const w = (W0 - left - right) * v / max;
      const bar = svg("rect", { x: left, y: y + 4, width: w, height: 14, rx: 3, class: `di-bar ${a.id === S.selected ? "on" : ""} ${["not_feasible", "excluded_by_limit"].includes(a.status) ? "out" : ""} ${a.role === "original_scope" ? "ctx" : ""}` });
      tip(bar, `${a.title}: ${fmt(v)} ${S.meta.units[key]} · ${STATUS[a.status][0]}`);
      s.append(bar, svg("text", { x: left + w + 5, y: y + 15, class: "di-value" }, fmt(v)));
    });
    if (reference) { const x = left + (W0 - left - right) * reference / max; s.append(tip(svg("line", { x1: x, x2: x, y1: 0, y2: rows.length * H, class: "di-ref" }), `Reference method: ${fmt(reference)}`)); }
    fig.append(s);
    return fig;
  }

  function scatter(r) {
    const fig = el("figure", undefined, "di-figure di-pareto"); fig.id = "di-pareto";
    const pick = el("select"); pick.id = "di-axes"; pick.setAttribute("aria-label", "Objective pair shown");
    for (const [a, b] of [["cost", "environment"], ["cost", "time"], ["environment", "time"]]) pick.append(new Option(`${S.meta.objectives[a]} × ${S.meta.objectives[b]}`, `${a},${b}`));
    pick.value = S.axes.join(","); pick.onchange = () => { S.axes = pick.value.split(","); renderResults(); };
    const cap = el("figcaption", "Trade-off map · lower and further left is better "); cap.append(pick); fig.append(cap);
    const [kx, ky] = S.axes, plotted = r.alternatives.filter(a => a.role !== "original_scope" && a.values[kx] !== null && a.values[ky] !== null);
    const hidden = r.alternatives.filter(a => a.role !== "original_scope" && !plotted.includes(a));
    if (plotted.length) {
      const W0 = 460, H = 330, m = { l: 64, r: 20, t: 12, b: 42 };
      const range = k => { const vs = plotted.map(a => a.values[k]), lo = Math.min(...vs), hi = Math.max(...vs), pad = (hi - lo || hi || 1) * 0.12; return [lo - pad, hi + pad]; };
      const [x0, x1] = range(kx), [y0, y1] = range(ky);
      const X = v => m.l + (W0 - m.l - m.r) * (v - x0) / (x1 - x0), Y = v => H - m.b - (H - m.t - m.b) * (v - y0) / (y1 - y0);
      const s = svg("svg", { viewBox: `0 0 ${W0} ${H}`, role: "img", "aria-label": `${S.meta.objectives[kx]} against ${S.meta.objectives[ky]}. The same values are in the table below.` });
      for (let i = 0; i <= 3; i++) { const vx = x0 + (x1 - x0) * i / 3, vy = y0 + (y1 - y0) * i / 3;
        s.append(svg("line", { x1: m.l, x2: W0 - m.r, y1: Y(vy), y2: Y(vy), class: "di-grid" }), svg("text", { x: m.l - 6, y: Y(vy) + 4, "text-anchor": "end", class: "di-axis" }, fmt(vy)), svg("text", { x: X(vx), y: H - m.b + 16, "text-anchor": "middle", class: "di-axis" }, fmt(vx))); }
      s.append(svg("text", { x: (m.l + W0 - m.r) / 2, y: H - 6, "text-anchor": "middle", class: "di-axis-title" }, `${S.meta.objectives[kx]} (${S.meta.units[kx]})`),
        svg("text", { x: 14, y: (H - m.b) / 2, "text-anchor": "middle", transform: `rotate(-90 14 ${(H - m.b) / 2})`, class: "di-axis-title" }, `${S.meta.objectives[ky]}`));
      for (const a of plotted) {
        const x = X(a.values[kx]), y = Y(a.values[ky]), g = svg("g", { class: "di-point", tabindex: 0, role: "button", "data-point": a.id, "aria-label": `${a.title}, ${STATUS[a.status][0]}` });
        tip(g, `${a.title}\n${S.meta.objectives[kx]}: ${fmt(a.values[kx])}\n${S.meta.objectives[ky]}: ${fmt(a.values[ky])}\n${STATUS[a.status][0]}${a.pareto ? " · non-dominated on all three objectives" : ""}`);
        g.append(svg("circle", { cx: x, cy: y, r: 13, fill: "transparent" }));
        if (["not_feasible", "excluded_by_limit"].includes(a.status)) g.append(svg("path", { d: `M${x - 6} ${y - 6}L${x + 6} ${y + 6}M${x + 6} ${y - 6}L${x - 6} ${y + 6}`, class: "di-cross" }));
        else g.append(svg("circle", { cx: x, cy: y, r: 7, fill: a.pareto ? colour(a.id) : "#fff", stroke: colour(a.id), "stroke-width": 2.5 }));
        if (a.id === S.selected) g.append(svg("circle", { cx: x, cy: y, r: 11.5, class: "di-ring" }));
        g.append(svg("text", { x: x + 10, y: y - 8, class: "di-value" }, tag(a.id)));
        const choose = () => { S.selected = a.id; renderResults(); showGeometry(a); };
        g.addEventListener("click", choose); g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); choose(); } });
        s.append(g);
      }
      fig.append(s, el("p", "● filled: non-dominated on all three objectives · ○ hollow: not on that set · ✕ refused or over a hard limit. A point can look dominated in this 2D view and still be non-dominated on the third objective.", "di-key"));
    } else fig.append(el("div", "No alternative has both values, so no map is drawn. Nothing is plotted at zero.", "notice info"));
    if (hidden.length) fig.append(el("p", `Not plotted (a value is unavailable): ${hidden.map(a => tag(a.id)).join(", ")}.`, "muted"));
    return fig;
  }

  function triangle(r) {
    const fig = el("figure", undefined, "di-figure"); fig.id = "di-sensitivity";
    fig.append(el("figcaption", "Which alternative leads as priorities move"));
    const s0 = r.sensitivity;
    const W0 = 360, H = 320, pad = 28, top = [W0 / 2, pad], left = [pad, H - pad], right = [W0 - pad, H - pad];
    const at = p => [p.cost * left[0] + p.environment * right[0] + p.time * top[0], p.cost * left[1] + p.environment * right[1] + p.time * top[1]];
    const s = svg("svg", { viewBox: `0 0 ${W0} ${H}`, role: "img", "aria-label": "Priority triangle: each point is a combination of cost, environment and time weights, marked with the leading alternative." });
    for (const point of s0.points) {
      const [x, y] = at(point), tie = point.leaders.length > 1, id = point.leaders[0];
      const g = svg("g"); tip(g, `Cost ${pct(point.cost)} · environment ${pct(point.environment)} · time ${pct(point.time)}\nLeads: ${point.leaders.join(", ") || "none"}`);
      g.append(svg("circle", { cx: x, cy: y, r: 9, fill: !id ? "none" : tie ? "#8a8f9c" : colour(id), stroke: "#8a8f9c", "stroke-width": id ? 0 : 1 }), svg("text", { x, y: y + 3.5, "text-anchor": "middle", class: "di-cell" }, !id ? "" : tie ? "=" : tag(id).slice(0, 3)));
      s.append(g);
    }
    const w = r.weights, [mx, my] = at({ cost: w.cost || 0, environment: w.environment || 0, time: w.time || 0 });
    s.append(tip(svg("circle", { cx: mx, cy: my, r: 13, class: "di-ring", id: "di-here" }), "Current priorities"));
    s.append(svg("text", { x: left[0], y: H - 6, class: "di-axis-title" }, "100% cost"), svg("text", { x: right[0], y: H - 6, "text-anchor": "end", class: "di-axis-title" }, "100% environment"), svg("text", { x: top[0], y: 12, "text-anchor": "middle", class: "di-axis-title" }, "100% time"));
    fig.append(s);
    const legend = el("div", undefined, "di-legend");
    for (const [id, share] of Object.entries(s0.share)) { const item = el("span"); const sw = el("i"); sw.style.background = colour(id); item.append(sw, el("span", `${tag(id)} · ${Math.round(share * 100)}%`)); legend.append(item); }
    fig.append(legend, el("p", `${s0.note} The black ring marks the current priorities.`, "di-key"));
    return fig;
  }

  function comparison(box, r) {
    if (r.kind === "revision") { box.append(el("div", "No chart is drawn: cost, carbon and time are unavailable for every alternative, and an empty or zero bar would mislead.", "notice info")); }
    else {
      box.append(el("p", `${r.anchor_note} ${r.currency_note}`, "muted"));
      box.append(el("p", `Non-dominated before any priority: ${r.pareto.map(tag).join(", ") || "none"}. Priorities choose among these; no alternative is universally best.`, "di-lead"));
      const grid = el("div", undefined, "di-bars"); grid.id = "di-bars"; for (const k of KEYS) grid.append(bars(k, r)); box.append(grid);
      box.append(el("p", "The dashed line is the reference method. The original design has a smaller scope and is shown for context only, never ranked against these.", "di-key"));
      const two = el("div", undefined, "di-two"); two.append(scatter(r)); if (r.sensitivity) two.append(triangle(r)); box.append(two);
    }
    const d = el("details"); d.id = "di-table-view"; d.open = r.kind === "revision"; d.append(el("summary", "Table view"));
    d.append(table(["Alternative", "Status", ...KEYS.map(k => (r.kind === "synthetic" ? `${S.meta.objectives[k]} (${S.meta.units[k]})` : S.meta.objectives[k])), "Pareto", "Weighted score (lower is better)"],
      r.alternatives.map(a => [`${tag(a.id)} · ${a.title}`, STATUS[a.status][0], ...KEYS.map(k => fmt(a.values[k])), a.pareto ? "Yes" : ["leads", "eligible", "dominated"].includes(a.status) ? "No" : "Not evaluated", a.score === null ? "—" : a.score.toFixed(3)]), "di-table"));
    box.append(d);
  }

  function explain(r) {
    const a = r.alternatives.find(x => x.id === S.selected); const box = el("div", undefined, "di-explain"); box.id = "di-explain";
    if (!a) return box;
    const x = a.explanation;
    box.append(el("h3", `${tag(a.id)} · ${a.title}`), el("p", x.verdict, "di-lead"));
    const grid = el("div", undefined, "di-explain-grid");
    const block = (title, items, empty) => { const b = el("div"); b.append(el("h4", title)); b.append(items.length ? list(items) : el("p", empty, "muted")); grid.append(b); };
    block("Why it is considered", [x.why_generated], "");
    block("Decision variables", x.what_changed, "None declared.");
    block("Performs better", x.better, r.hypothetical ? "No objective is better than the reference method." : "Cannot be assessed.");
    block("Performs worse", x.worse, r.hypothetical ? "No objective is worse than the reference method." : "Cannot be assessed.");
    block("Constraints", a.checks.map(c => `${c.state === "satisfied" ? "✓" : c.state === "violated" ? "✕" : "?"} ${c.label} (${c.mode}): ${c.text}`), "No constraint declared.");
    block("Approvals needed", x.approvals, "None listed.");
    block("Evidence", [x.evidence], "");
    block("Still uncertain", x.uncertainty, "");
    box.append(grid);
    if (x.trade_off) box.append(el("p", x.trade_off, "di-lead"));
    if (r.kind === "synthetic") {
      const two = el("div", undefined, "di-two");
      for (const [key, title, cols, rows] of [
        ["cost", "Cost breakdown (synthetic cost units)", ["Item", "Quantity", "Rate", "Cost"], (a.breakdown.cost || []).map(i => [i.item.replace(/_/g, " "), `${i.quantity.toLocaleString("en-GB")} ${i.unit}`, i.rate, fmt(i.value)])],
        ["environment", "Carbon breakdown (kgCO2e, synthetic)", ["Item", "Module", "kgCO2e"], (a.breakdown.environment || []).map(i => [i.item.replace(/_/g, " "), i.module, fmt(i.value)])],
        ["time", "Resources (a capacity bound, not a schedule)", ["Resource", "Effort hours", "Count", "Hours at that count"], (a.breakdown.time || []).filter(i => i.item !== "process floor").map(i => [i.item, i.effort_hours, i.count, fmt(i.value)])]]) {
        const b = el("div"); b.dataset.breakdown = key; b.append(el("h4", title), rows.length ? table(cols, rows) : el("p", `Unavailable: ${a.unavailable[key] || "no input"}. No partial total is shown.`, "di-na")); two.append(b);
      }
      box.append(two);
    }
    const links = el("div", undefined, "di-linkage"); links.id = "di-linkage";
    const geometry = a.geometry ? `Geometry: registered revision ${a.geometry.revision_id}. ${a.role === "proposal" && a.geometry.revision_id === r.pair[1] ? "This is the revision itself." : ""}`
      : r.kind === "synthetic" ? "Geometry: none. This hypothetical alternative has no model, so no 3D view is changed or invented." : "Geometry: this proposal has no model of its own. The 3D views keep showing the registered revisions.";
    links.append(el("div", geometry), el("div", "Construction sequence, Gantt chart, critical path and completion date: unavailable. No scheduling calculation has been run for any alternative, and no animation stands in for one."));
    box.append(links);
    return box;
  }

  async function showGeometry(a) {
    if (S.mode !== "revision" || !a.geometry || !S.models || a.geometry.revision_id === S.shownRevision) return;
    $("di-3d-note").textContent = `Loading the geometry of ${a.geometry.revision_id}…`;
    await load3d(S.pair[0], a.geometry.revision_id, S.epoch);
  }

  function proposalForm() {
    const box = el("details", undefined, "di-proposal"); box.id = "di-proposal"; box.append(el("summary", "Register a professional proposal"));
    if (MEM().role() !== "professional") { box.append(el("p", "Technically valid alternatives are proposed by the professional demonstration role.", "muted")); return box; }
    const title = el("input"); title.id = "di-p-title"; title.maxLength = 120;
    const text = el("textarea"); text.id = "di-p-description"; text.rows = 2;
    const variable = el("select"); variable.id = "di-p-variable"; for (const v of S.meta.variables) variable.append(new Option(v, v));
    const value = el("input"); value.id = "di-p-value";
    const geometry = el("select"); geometry.id = "di-p-geometry"; geometry.append(new Option("No geometry of its own", ""));
    for (const r of S.context.revisions) if (r.revision_id > S.pair[1]) geometry.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id));
    const go = btn("Register proposal", async () => {
      go.disabled = true;
      try { await api("POST", P("/proposals"), { title: title.value, description: text.value, variables: { [variable.value]: value.value }, revised_revision_id: S.pair[1], geometry_revision_id: geometry.value || null, actor: W().actor(), client_token: crypto.randomUUID() });
        say("Proposal registered. It has no calculated values."); await preview(); }
      catch (e) { say(e.message, true); go.disabled = false; }
    }, "btn primary"); go.id = "di-p-submit";
    box.append(field("Title", title), field("What is proposed, and why", text), field("Decision variable", variable), field("Its proposed value", value), field("Alternative geometry (a registered later revision)", geometry), go,
      el("p", "A proposal never changes the design by itself. Material, method and design changes require professional review.", "muted"));
    return box;
  }

  /* ---- decide ------------------------------------------------------------------------------------------------------------------------------ */
  function chooser(box) {
    const a = S.result.alternatives.find(x => x.id === S.selected); if (!a) return;
    box.append(el("h4", "Prefer this alternative"));
    if (!canRecord()) { box.append(el("p", "Selecting a preferred proposal is the project manager's action.", "muted")); return; }
    if (!S.snapshot) { box.append(el("p", "Record this evaluation first (section 2), so the choice is bound to fixed values.", "muted")); return; }
    if (!a.selectable) { box.append(el("p", `Cannot be selected. ${a.explanation.verdict}`, "di-na")); return; }
    const why = el("textarea"); why.id = "di-rationale"; why.rows = 2; why.placeholder = "Reason for this choice (required)";
    const ack = el("input"); ack.type = "checkbox"; ack.id = "di-ack"; const l = el("label", undefined, "di-ack"); l.append(ack, el("span", "I have read what is still uncertain above and that this is not an engineering approval."));
    const go = btn("Select as preferred proposal", () => record("select", S.snapshot.snapshot_id, a.id, { rationale: why.value, acknowledged_limitations: ack.checked }), "btn accent"); go.id = "di-select";
    const no = btn("Reject this alternative", () => record("reject_alternative", S.snapshot.snapshot_id, a.id, { rationale: why.value }), "btn quiet"); no.id = "di-reject";
    box.append(why, l, go, no);
  }

  async function record(action, snapshotId, alternativeId, extra) {
    try {
      await api("POST", P("/decisions"), { snapshot_id: snapshotId, alternative_id: alternativeId, action, actor: W().actor(), client_token: crypto.randomUUID(), ...extra });
      say(`Recorded: ${action.replace(/_/g, " ")}.`);
      if (MEM().role() === "client") render(); else await refreshThreads($("di-decide"));
    } catch (e) { say(e.message, true); }
  }

  async function refreshThreads(box) {
    if (!box) return;
    const epoch = S.epoch, data = await api("GET", P("/decisions"));
    if (epoch !== S.epoch) return;
    S.threads = data.threads;
    const head = box.firstChild; box.replaceChildren(head);
    box.append(el("p", `${data.note} Earlier decisions are never overwritten. History chain: ${data.chain_valid ? "intact" : "BROKEN"}.`, "muted"));
    const wrap = el("div"); wrap.id = "di-threads"; box.append(wrap);
    if (!S.threads.length) wrap.append(el("p", "No decision has been recorded yet.", "muted"));
    for (const t of [...S.threads].sort((a, b) => b.updated_utc.localeCompare(a.updated_utc))) wrap.append(thread(t));
  }

  function thread(t) {
    const box = el("article", undefined, "di-thread"); box.dataset.thread = `${t.snapshot_id}|${t.alternative_id}`; box.dataset.status = t.status;
    const head = el("div", undefined, "di-card-head"); head.append(el("span", tag(t.alternative_id), "di-tag"), el("h3", t.title), el("span", THREAD[t.status], "di-status"));
    if (t.kind === "synthetic") head.append(el("span", "Hypothetical", "di-status hyp"));
    box.append(head, el("p", `Bound to evaluation ${t.snapshot_id}${t.assignee ? ` · verification by ${t.assignee}` : ""}`, "muted"));
    if (t.evidence_stale) box.append(el("div", `Evidence out of date: ${t.evidence_stale} It cannot advance.`, "notice"));
    box.append(table(["When", "Who", "Role", "Action", "Reason"], t.history.map(e => [W().when(e.ts), e.actor, e.role.replace(/_/g, " "), e.action.replace(/_/g, " "), e.rationale || "—"])));
    box.append(actionBar(t));
    return box;
  }

  function actionBar(t) {
    const bar = el("div", undefined, "di-actions");
    const actions = (t.valid_actions || []).filter(a => a !== "select");
    if (!actions.length) { bar.append(el("p", "No action is open to your demonstration role here.", "muted")); return bar; }
    const why = el("input"); why.className = "di-why-input"; why.placeholder = "Reason"; why.setAttribute("aria-label", "Reason");
    const who = el("input"); who.className = "di-assignee"; who.placeholder = "Professional to verify"; who.setAttribute("aria-label", "Professional to verify");
    bar.append(why); if (actions.includes("assign_verification")) bar.append(who);
    for (const a of actions) {
      const b = btn(ACTION[a], () => { if (NEEDS_TEXT.includes(a) && why.value.trim().length < 3) { say("Give a reason first.", true); why.focus(); return; }
        record(a, t.snapshot_id, t.alternative_id, { rationale: why.value, ...(a === "assign_verification" ? { assignee: who.value } : {}) }); }, ["reject_alternative", "withdraw", "professional_reject"].includes(a) ? "btn quiet" : "btn primary");
      b.dataset.action = a; bar.append(b);
    }
    return bar;
  }

  /* ---- evidence ---------------------------------------------------------------------------------------------------------------------------- */
  function buildEvidence(box) {
    const grid = el("div", undefined, "di-evidence"); grid.id = "di-classes";
    for (const e of S.context.evidence_classes) { const a = el("article"); a.append(el("span", e.class, "caps"), el("b", e.status), el("p", e.note, "muted")); grid.append(a); }
    box.append(grid);
    const nn = S.context.neural_interface, d = el("div", undefined, "notice info"); d.id = "di-neural";
    d.append(el("b", "Revision-impact prediction: unavailable. "), el("span", `${nn.reason} Future input: ${nn.future_input}. Future output: ${nn.future_output}.`));
    box.append(d);
    const engine = S.meta.engine, tech = el("details"); tech.append(el("summary", "Computational provenance (technical)"));
    tech.append(el("p", `Calculation modules by ${engine.author}; ${engine.status}. Unmodified: ${engine.unmodified ? "yes" : "NO"}. Source archive ${short(engine.source_archive_sha256)}`, "muted"),
      table(["Module", "SHA-256"], Object.entries(engine.files).map(([k, v]) => [k, short(v)])));
    box.append(tech);
  }

  /* ---- client ------------------------------------------------------------------------------------------------------------------------------ */
  async function renderClient(root, my) {
    root.replaceChildren(el("div", "Client presentation · a demonstration of a simplified interface. Your role is self-declared and is not secure access control.", "notice info"));
    if (!project()) { root.append(el("p", "No project is available.", "muted")); return; }
    root.append(W().projectPicker(() => render()));
    const message = el("p", S.message, "wf-msg"); message.id = "di-message"; message.setAttribute("role", "status"); root.append(message);
    const data = await api("GET", P("/client"));
    if (my !== S.epoch) return;
    const wrap = el("div"); wrap.id = "di-client"; root.append(wrap);
    if (!data.proposals.length) { wrap.append(el("div", "Nothing has been submitted to you yet. Proposals appear here after a professional has accepted them and the project manager has sent them.", "notice info")); return; }
    for (const t of [...data.proposals].sort((a, b) => b.updated_utc.localeCompare(a.updated_utc))) {
      const box = el("article", undefined, "di-thread"); box.dataset.thread = `${t.snapshot_id}|${t.alternative_id}`; box.dataset.status = t.status;
      const chosen = t.alternatives.find(a => a.chosen);
      box.append(el("span", THREAD[t.status], "di-status"), el("h2", chosen.title));
      if (t.hypothetical) { const h = el("div", undefined, "di-hypothetical"); h.append(el("b", "HYPOTHETICAL DEMONSTRATION"), el("span", "These figures are invented. They do not describe your project.")); box.append(h); }
      else box.append(el("div", "Engineering feasibility is unresolved, and cost, environmental impact and duration are not yet known. Approving here records your preference about direction only.", "notice"));
      box.append(el("h3", "What it means"), list(chosen.what_changed));
      if (chosen.better.length) box.append(el("h4", "Better than building it the usual way"), list(chosen.better));
      if (chosen.worse.length) box.append(el("h4", "Worse"), list(chosen.worse));
      box.append(el("h3", "Alternatives that were compared"), table(["Alternative", "Cost", "Embodied carbon", "Working hours", "Outcome"],
        t.alternatives.filter(a => a.role !== "original_scope").map(a => [`${a.chosen ? "★ " : ""}${a.title}`, fmt(a.values.cost), fmt(a.values.environment), fmt(a.values.time), a.chosen ? "Proposed to you" : STATUS[a.status][0].replace(/^\S+ /, "")])),
        el("p", t.hypothetical ? "Cost is in synthetic units, carbon in synthetic kgCO2e, time is a working-hour bound and not a completion date." : "No completion date or programme change has been calculated.", "muted"),
        el("h4", "Still uncertain"), list(chosen.uncertainty));
      box.append(table(["When", "Who", "What happened", "Reason"], t.history.map(e => [W().when(e.ts), e.actor, e.action.replace(/_/g, " "), e.rationale || "—"])), el("p", t.note, "muted"));
      if (t.evidence_stale) box.append(el("div", `This proposal is out of date: ${t.evidence_stale}`, "notice"));
      box.append(actionBar(t)); wrap.append(box);
    }
  }

  window.PMIShell?.on((type, v) => { if (type === "view" && v === "decide") render(); else if (type === "view") { S.epoch++; dispose(); } });
  window.PMIDecision = { render, state: () => S };
})();
