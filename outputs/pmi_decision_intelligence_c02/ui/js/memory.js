/* Project Memory workspace: persistent projects, immutable revisions, stored comparisons, rule-based review tasks, RACI and the append-only decision register.
   All state lives on the server (SQLite + content-addressed IFC store). The role selector is a DEMONSTRATION of interface modes: the server checks a
   self-declared header; it is not authentication. Nothing recorded here approves an engineering item or changes D13. */
(() => {
  "use strict";
  const API = "/api/v1/memory";
  const $ = id => document.getElementById(id);
  const el = (tag, text, cls) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; };
  const S = { role: sessionStorage.getItem("pmi-demo-role") || "professional", project: sessionStorage.getItem("pmi-project") || null, data: null, roles: null, busy: false, open: null, tasks: [], raci: null, decisions: null, level: "stage", msg: "", openTask: null, cmpResult: null };
  const RIBA_NAMES = ["Strategic Definition", "Preparation and Briefing", "Concept Design", "Spatial Coordination", "Technical Design", "Manufacturing and Construction", "Handover", "Use"];
  const TEMPLATE = { 0: { Client: "A", "Project manager": "R", Architect: "C" }, 1: { Client: "A", "Project manager": "R", Architect: "C", "Quantity surveyor": "C" },
    2: { "Project manager": "A", Architect: "R", Client: "C", "Structural engineer": "C", "Quantity surveyor": "C" }, 3: { Architect: "A", "BIM coordinator": "R", "Structural engineer": "C", "MEP engineer": "C" },
    4: { Architect: "A", "Structural engineer": "R", "MEP engineer": "C", "Quantity surveyor": "C", Contractor: "C" }, 5: { "Project manager": "A", Contractor: "R", "Structural engineer": "C", "Quantity surveyor": "I", Client: "I" },
    6: { "Project manager": "A", "BIM coordinator": "R", Contractor: "C", "Facilities manager": "C", Client: "I" }, 7: { Client: "A", "Facilities manager": "R", Architect: "I" } };

  async function api(method, path, body, headers = {}) {
    const h = { "X-PMI-Demo-Role": S.role, ...headers };
    let data;
    if (body instanceof Blob || body instanceof ArrayBuffer) { data = body; h["Content-Type"] = "application/octet-stream"; }
    else if (body !== undefined) { data = JSON.stringify(body); h["Content-Type"] = "application/json"; }
    const r = await fetch(API + path, { method, headers: h, body: data });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.error || `Service answered ${r.status}`); e.status = r.status; e.code = j.code; throw e; }
    return j;
  }
  const say = (t, err = false) => { S.msg = t; const b = $("mem-status"); if (b) { b.textContent = t; b.classList.toggle("error", err); } };
  const short = h => (h || "").slice(0, 10) + "…";
  const can = action => ({ create_project: ["professional", "project_manager"], submit: ["professional", "project_manager"], compare: ["professional", "project_manager"], raci: ["professional", "project_manager"], task_status: ["professional", "project_manager"] }[action] || []).includes(S.role);

  async function loadRoles() { if (!S.roles) S.roles = await api("GET", "/roles"); }
  async function reload() {
    try {
      await loadRoles();
      const list = await api("GET", "/projects");
      S.list = list.projects;
      if (S.project && !S.list.some(p => p.project_id === S.project)) S.project = null;
      if (!S.project && S.list.length) S.project = S.list[0].project_id;
      if (S.project) {
        S.data = await api("GET", `/projects/${S.project}`);
        S.tasks = (await api("GET", `/projects/${S.project}/tasks`)).tasks;
        S.requests = (await api("GET", `/projects/${S.project}/change-requests`)).requests;
        S.activity = (await api("GET", `/projects/${S.project}/activity`)).activity;
        S.raci = await api("GET", `/projects/${S.project}/raci`);
        S.decisions = await api("GET", `/projects/${S.project}/decisions`);
        sessionStorage.setItem("pmi-project", S.project);
      } else S.data = S.raci = S.decisions = null;
    } catch (e) { say(`Project memory unavailable: ${e.message}`, true); }
    render();
  }

  // ---- rendering ---------------------------------------------------------------------------------------------------------------------------
  function render() {
    const root = $("mem-root"); if (!root) return; root.replaceChildren();
    document.body.dataset.role = S.role;
    const top = el("div", undefined, "mem-top");
    const sel = el("select"); sel.id = "mem-project"; sel.setAttribute("aria-label", "Project");
    for (const p of S.list || []) sel.append(new Option(`${p.name} · ${p.revision_count} revision(s)`, p.project_id)); sel.value = S.project || ""; sel.onchange = () => { S.project = sel.value; S.open = null; reload(); };
    const nm = el("input"); nm.id = "mem-new-name"; nm.placeholder = "New project name"; nm.setAttribute("aria-label", "New project name");
    const nb = el("button", "Create project", "btn"); nb.type = "button"; nb.disabled = !can("create_project"); nb.onclick = async () => { try { const p = await api("POST", "/projects", { name: nm.value, actor: $("mem-actor")?.value }); S.project = p.project_id; say(`Project "${p.name}" created and persisted.`); reload(); } catch (e) { say(e.message, true); } };
    const actor = el("input"); actor.id = "mem-actor"; actor.placeholder = "Your name (optional; recorded as declared, not authenticated)"; actor.value = sessionStorage.getItem("pmi-actor") || ""; actor.oninput = () => sessionStorage.setItem("pmi-actor", actor.value);
    top.append(sel, nm, nb, actor); root.append(top);
    root.append(el("p", "Persistent on this computer (SQLite + content-addressed IFC store). Historical IFC files are never overwritten. Role switching is a demonstration of interface modes and is not secure access control.", "muted"));
    const st = el("p", S.msg, "muted"); st.id = "mem-status"; st.setAttribute("role", "status"); root.append(st);
    if (!S.project || !S.data) { root.append(el("div", "No project yet. Create one, then submit the original IFC and its revisions.", "notice info")); return; }
    const grid = el("div", undefined, "mem-grid"); root.append(grid);
    grid.append(submitPanel(), pointersPanel(), cardsPanel(), comparePanel(), tasksPanel(), raciPanel(), decisionsPanel(), activityPanel());
  }

  function panel(title, id, ...kids) { const s = el("section", undefined, "mem-panel"); s.id = id; s.append(el("h2", title), ...kids); return s; }

  function submitPanel() {
    const f = el("input"); f.type = "file"; f.accept = ".ifc"; f.multiple = true; f.id = "mem-file"; f.setAttribute("aria-label", "IFC files to register");
    const app = el("select"); app.id = "mem-app"; for (const a of ["browser upload", "Rhino connector", "other"]) app.append(new Option(a, a));
    const stage = el("select"); stage.id = "mem-stage"; RIBA_NAMES.forEach((n, i) => stage.append(new Option(`Stage ${i} · ${n}`, String(i)))); stage.value = "5";
    window.PMIMemory.lifecycle().then(lc => { if (lc && lc.focal_stage !== null && !stage.dataset.chosen) stage.value = String(lc.focal_stage); }).catch(() => {}); stage.onchange = () => { stage.dataset.chosen = "1"; };
    const why = el("input"); why.id = "mem-rationale"; why.placeholder = "Revision rationale (recorded)"; why.setAttribute("aria-label", "Revision rationale");
    const author = el("input"); author.id = "mem-author"; author.placeholder = "Author (blank = unknown)";
    const go = el("button", "Register revision(s)", "btn primary"); go.type = "button"; go.id = "mem-submit"; go.disabled = !can("submit");
    go.onclick = async () => {
      const files = [...f.files]; if (!files.length) return say("Choose one or more IFC files.", true);
      for (const file of files) { try { const r = await api("POST", `/projects/${S.project}/revisions`, file, { "X-File-Name": encodeURIComponent(file.name), "X-Source-Application": app.value, "X-Riba-Stage": stage.value, "X-Author": encodeURIComponent(author.value || ""), "X-Revision-Rationale": encodeURIComponent(why.value || "") });
        say(r.duplicate ? `${file.name}: ${r.message}` : `${file.name} registered as ${r.revision.revision_id} (sha256 ${short(r.revision.ifc_sha256)})${r.reversion_of ? `; identical bytes to ${r.reversion_of}` : ""}.`); } catch (e) { say(`${file.name}: ${e.message}`, true); break; } }
      f.value = ""; reload();
    };
    return panel("Register an IFC revision", "mem-submit-panel", el("div", undefined, "row"), (() => { const r = el("div", undefined, "row"); r.append(f, app, stage, author, why, go); return r; })(),
      el("p", can("submit") ? "Each file becomes an immutable revision with a stable id, its parent and exact SHA-256. Identical bytes to the latest revision are not registered again." : "Your demonstration role cannot register revisions.", "muted"));
  }

  function pointersPanel() {
    const p = S.data.pointers, box = el("div", undefined, "mem-pointers");
    for (const [k, t] of [["original_baseline", "Original baseline"], ["latest_submitted", "Latest submitted"], ["active_viewed", "Active viewed"], ["latest_formally_accepted", "Latest formally accepted"]]) {
      const c = el("div"); c.append(el("span", t, "caps muted"), el("b", p[k] || "none")); box.append(c);
    }
    return panel("Revision pointers", "mem-pointers-panel", box, el("p", p.note, "muted"));
  }

  function cardsPanel() {
    const wrap = el("div", undefined, "mem-cards");
    for (const r of S.data.revisions) {
      const c = el("article", undefined, "mem-card"); c.dataset.rev = r.revision_id; if (r.is_active_viewed) c.classList.add("active");
      const badges = el("div", undefined, "chips");
      if (r.is_original_baseline) badges.append(el("span", "Original baseline", "chip info")); if (r.is_latest_submitted) badges.append(el("span", "Latest submitted", "chip info")); if (r.is_active_viewed) badges.append(el("span", "Active viewed", "chip verified")); if (r.is_latest_accepted) badges.append(el("span", "Latest accepted", "chip verified"));
      badges.append(el("span", r.review_status.replaceAll("_", " "), `chip ${r.review_status === "accepted" ? "verified" : "pending"}`));
      c.append(el("h3", `${r.revision_id} · ${r.filename}`), badges);
      const inv = r.inventory;
      const dl = el("dl", undefined, "lc-facts");
      const row = (k, v) => { dl.append(el("dt", k), el("dd", String(v))); };
      row("SHA-256", short(r.ifc_sha256)); row("Parent", r.parent_revision_id || "none (first)"); row("Submitted", r.submitted_utc); row("Author", `${r.author}${r.author_kind === "unknown" ? " (unknown)" : " (declared, not authenticated)"}`); row("Source", r.source_application); row("RIBA stage", `${r.riba_stage} · ${RIBA_NAMES[+r.riba_stage]}`); if (r.change_request_id) row("Change request", r.change_request_id); if (r.rationale) row("Rationale", r.rationale);
      if (r.same_bytes_as_revision_id) row("Identical bytes to", r.same_bytes_as_revision_id);
      if (inv && !inv.error) { row("Elements", inv.element_total); row("Storeys", inv.storeys.map(s => s.name).join(", ")); row("Authored volume", Object.entries(inv.net_volume_m3_by_class).map(([k, v]) => `${k.replace("Ifc", "")} ${v.toFixed(1)} m³`).join(" · ") || "not authored"); }
      row("Comparisons / predictions", `${r.comparison_count} / ${r.prediction_count}`);
      c.append(dl);
      const act = el("div", undefined, "row");
      const view = el("button", "Set active", "btn quiet"); view.type = "button"; view.onclick = async () => { await api("POST", `/projects/${S.project}/active`, { revision_id: r.revision_id }); reload(); }; view.disabled = r.is_active_viewed;
      const dl2 = el("a", "Download IFC", "btn quiet"); dl2.href = `${API}/projects/${S.project}/revisions/${r.revision_id}/ifc`; dl2.download = r.filename;
      act.append(view, dl2); c.append(act); wrap.append(c);
    }
    return panel("Revision history", "mem-cards-panel", wrap);
  }

  function comparePanel() {
    const revs = S.data.revisions, a = el("select"), b = el("select"); a.id = "mem-a"; b.id = "mem-b"; a.setAttribute("aria-label", "Compare from"); b.setAttribute("aria-label", "Compare to");
    for (const r of revs) { a.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id)); b.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id)); }
    a.value = S.cmpA || revs[0]?.revision_id || ""; b.value = S.cmpB || revs.at(-1)?.revision_id || ""; a.onchange = () => { S.cmpA = a.value; }; b.onchange = () => { S.cmpB = b.value; };
    const go = el("button", "Compare (stored if already computed)", "btn primary"); go.type = "button"; go.id = "mem-compare"; go.disabled = !can("compare");
    go.onclick = async () => { go.disabled = true; say("Comparing the two stored revisions with the construction impact engine…"); try { const r = await api("POST", `/projects/${S.project}/comparisons`, { a: a.value, b: b.value }); S.cmpResult = r; say(r.reused ? "A stored comparison was reused; it was not recomputed." : "Comparison computed and stored."); reload(); } catch (e) { say(e.message, true); go.disabled = false; } };
    const list = el("table"); const h = el("tr"); ["From → to", "Created", "Engine fingerprint", "Result", ""].forEach(x => h.append(el("th", x))); list.append(h);
    for (const c of S.data.comparisons) {
      const tr = el("tr"); tr.dataset.cmp = c.comparison_id; const s = c.summary;
      tr.append(el("td", `${c.rev_a} → ${c.rev_b}`), el("td", c.created_utc, "mono"), el("td", short(c.engine_fingerprint), "mono"),
        el("td", s.identical_bytes ? "identical files" : `${s.architectural_change_count} changes${s.storeys_added?.length ? ` · storey ${s.storeys_added.join(", ")} added` : ""}${s.new_phases?.length ? ` · ${s.new_phases.length} new phase(s)` : ""}`));
      const td = el("td"), open = el("button", "Open in workspace", "btn quiet"); open.type = "button"; open.dataset.open = c.comparison_id; open.onclick = () => openComparison(c.comparison_id); td.append(open);
      const mk = el("button", "Propose review tasks", "btn quiet"); mk.type = "button"; mk.disabled = !can("compare"); mk.onclick = async () => { try { const r = await api("POST", `/projects/${S.project}/comparisons/${c.comparison_id}/tasks`, {}); say(`${r.created} review task(s) proposed (rule-based, not AI; nobody assigned).`); reload(); } catch (e) { say(e.message, true); } };
      td.append(mk); tr.append(td); list.append(tr);
    }
    const row = el("div", undefined, "row"); row.append(a, el("span", "→"), b, go);
    return panel("Compare any two revisions", "mem-compare-panel", row, S.data.comparisons.length ? list : el("p", "No comparison stored yet.", "muted"),
      el("p", "A stored comparison is kept exactly as computed, with the fingerprint of the engine that produced it. Opening it never recomputes it.", "muted"));
  }

  async function openComparison(cid) {
    try {
      say("Loading the stored comparison…");
      const c = await api("GET", `/projects/${S.project}/comparisons/${cid}`);
      await window.PMIImpact.adoptStored(c.response);
      S.open = { project: S.project, comparison_id: cid, a: c.rev_a, b: c.rev_b, engine_fingerprint: c.engine_fingerprint, payload_sha256: c.payload_sha256 };
      say(`Opened stored comparison ${c.rev_a} → ${c.rev_b} (engine ${short(c.engine_fingerprint)}). It is shown exactly as computed.`);
      document.dispatchEvent(new CustomEvent("pmi-memory-opened", { detail: S.open }));
    } catch (e) { say(`Could not open the stored comparison: ${e.message}`, true); }
  }

  function tasksPanel() {
    const wrap = el("div", undefined, "mem-tasks");
    if (!S.tasks.length) wrap.append(el("p", "No review tasks yet. Use “Propose review tasks” on a stored comparison.", "muted"));
    for (const t of S.tasks) {
      const row = el("article", undefined, "mem-task"); row.dataset.task = t.task_id;
      const head = el("button", undefined, "mem-task-head"); head.type = "button";
      head.append(el("span", `Stage ${t.riba_stage}`, "chip info"), el("span", t.suggested_role, "chip pending"), el("b", t.title.length > 110 ? t.title.slice(0, 108) + "…" : t.title), el("span", `${t.status}${t.assignee ? " · " + t.assignee : ""}`, "chip " + (t.status === "completed" ? "verified" : "pending")));
      head.onclick = async () => { S.openTask = S.openTask === t.task_id ? null : t.task_id; render(); };
      row.append(head);
      if (S.openTask === t.task_id) {
        const full = S.fullTasks?.[t.task_id] || null; if (!full) { api("GET", `/projects/${S.project}/tasks`).then(r => { S.fullTasks = Object.fromEntries(r.tasks.map(x => [x.task_id, x])); render(); }); row.append(el("p", "Loading…", "muted")); }
        else {
          row.append(el("p", full.explanation), el("p", `Triggered by ${full.trigger_revision_id} compared with ${full.compared_to_revision_id}. ${full.element_gids.length} changed element GlobalId(s). Phases: ${full.phase_refs.map(p => p.name).join("; ") || "none"}.`, "muted"));
          const ev = el("ul"); for (const e of full.events) ev.append(el("li", `${e.ts} · ${e.actor}${e.actor_kind === "rule_engine" ? " (rule engine)" : ""} · ${e.kind}${e.to_status ? " → " + e.to_status : ""}${e.assignee ? " → " + e.assignee : ""}${e.body ? ": " + e.body : ""}`, "mono")); row.append(el("h4", "History"), ev);
          const f = el("div", undefined, "row"), who = el("input"); who.placeholder = "Assignee name (explicit)"; const ab = el("button", "Assign", "btn quiet"); ab.type = "button"; ab.disabled = !can("task_status");
          ab.onclick = async () => { try { await api("POST", `/projects/${S.project}/tasks/${t.task_id}/events`, { kind: "assign", assignee: who.value, actor: $("mem-actor")?.value }); S.fullTasks = null; reload(); } catch (e) { say(e.message, true); } };
          const stsel = el("select"); for (const s of ["in_review", "completed", "dismissed"]) stsel.append(new Option(s, s)); const sb = el("button", "Set status", "btn quiet"); sb.type = "button"; sb.disabled = !can("task_status");
          sb.onclick = async () => { try { await api("POST", `/projects/${S.project}/tasks/${t.task_id}/events`, { kind: "status", to_status: stsel.value, actor: $("mem-actor")?.value }); S.fullTasks = null; reload(); } catch (e) { say(e.message, true); } };
          const cm = el("input"); cm.placeholder = "Comment"; const cb = el("button", "Add comment", "btn quiet"); cb.type = "button";
          cb.onclick = async () => { try { await api("POST", `/projects/${S.project}/tasks/${t.task_id}/events`, { kind: "comment", body: cm.value, actor: $("mem-actor")?.value }); S.fullTasks = null; reload(); } catch (e) { say(e.message, true); } };
          f.append(who, ab, stsel, sb, cm, cb); row.append(f);
        }
      }
      wrap.append(row);
    }
    return panel("Review tasks (rule-based proposals)", "mem-tasks-panel", el("p", "Proposed by a deterministic rule table from a stored comparison. This is not trained AI: it assigns no person, sends no notification and grants no approval. Physical contact is not treated as verified structural support.", "muted"), wrap);
  }

  function raciPanel() {
    const roles = S.roles.raci_roles, matrix = Object.fromEntries((S.raci?.matrix || []).map(r => [`${r.level}|${r.item_key}`, r]));
    const lv = el("select"); lv.id = "mem-raci-level"; for (const [v, t] of [["stage", "RIBA stage"], ["work_package", "Work package (generated phase)"], ["activity", "Activity"], ["review_task", "Review task"], ["change_request", "Change request"]]) lv.append(new Option(t, v)); lv.value = S.level; lv.onchange = () => { S.level = lv.value; render(); };
    const snapM = window.PMIConstruct?.snapshot?.().models;
    let items = [];
    if (S.level === "stage") items = RIBA_NAMES.map((n, i) => [String(i), `Stage ${i} · ${n}`]);
    else if (S.level === "work_package") items = (snapM?.revised || snapM?.original)?.gen.phases.map(p => [p.name, p.name]) || [];
    else if (S.level === "change_request") items = (S.requests || []).map(r => [r.request_id, `${r.request_id} · ${r.description.slice(0, 60)}`]);
    else if (S.level === "review_task") items = S.tasks.map(t => [t.task_id, `${t.rule_id} · Stage ${t.riba_stage} · ${t.suggested_role}`]);
    else items = ((snapM?.revised || snapM?.original)?.gen.activities || []).slice(0, 40).map(a => [a.id, a.name]);
    const t = el("table"); t.id = "mem-raci"; const h = el("tr"); h.append(el("th", "Item")); roles.forEach(r => h.append(el("th", r))); h.append(el("th", "Validation")); t.append(h);
    for (const [key, label] of items) {
      const m = matrix[`${S.level}|${key}`], tr = el("tr"); tr.dataset.item = key; tr.append(el("td", label));
      for (const role of roles) {
        const td = el("td"), cell = el("button", m?.cells[role] || "·", "raci-cell"); cell.type = "button"; cell.dataset.role = role; cell.dataset.letter = m?.cells[role] || ""; cell.disabled = !can("raci"); cell.setAttribute("aria-label", `${label}, ${role}: ${m?.cells[role] || "unassigned"}`);
        cell.onclick = async () => { const order = ["", "R", "A", "C", "I"], next = order[(order.indexOf(m?.cells[role] || "") + 1) % order.length]; try { await api("POST", `/projects/${S.project}/raci`, { level: S.level, item_key: key, role, letter: next, actor: $("mem-actor")?.value }); reload(); } catch (e) { say(e.message, true); } };
        td.append(cell); tr.append(td);
      }
      tr.append(el("td", m ? (m.status === "complete" ? "complete" : "incomplete draft: " + m.problems.join("; ")) : "not assigned", m && m.status === "complete" ? "chip verified" : "chip pending")); t.append(tr);
    }
    const tpl = el("button", "Load proposed demonstration template (stages)", "btn quiet"); tpl.type = "button"; tpl.id = "mem-raci-template"; tpl.disabled = !can("raci");
    tpl.onclick = async () => { try { for (const [stage, cells] of Object.entries(TEMPLATE)) for (const [role, letter] of Object.entries(cells)) await api("POST", `/projects/${S.project}/raci`, { level: "stage", item_key: stage, role, letter, actor: $("mem-actor")?.value }); say("Proposed demonstration template loaded (editable; not contractual)."); S.level = "stage"; reload(); } catch (e) { say(e.message, true); } };
    const row = el("div", undefined, "row"); row.append(lv, tpl);
    return panel("RACI responsibility matrix", "mem-raci-panel", el("p", "Click a cell to cycle R → A → C → I → empty. A formally assignable item needs a Responsible role and exactly one Accountable role; incomplete drafts are allowed and flagged. The template is a PROPOSED demonstration, not contractual. No person is assigned and no notification is sent.", "muted"), row,
      items.length ? el("div", undefined, "raci-scroll") : el("p", "No items at this level (load a model for work packages and activities).", "muted"), ...(items.length ? [] : []), (() => { const w = el("div", undefined, "raci-scroll"); w.append(t); return w; })());
  }

  function activityPanel() {
    const t = el("table"); t.id = "mem-activity"; const h = el("tr"); ["When (UTC)", "Kind", "Actor", "Record", "Rationale"].forEach(x => h.append(el("th", x))); t.append(h);
    for (const a of [...(S.activity || [])].reverse()) { const tr = el("tr"); tr.dataset.kind = a.kind; tr.append(el("td", a.ts.slice(0, 19).replace("T", " "), "mono"), el("td", a.kind.replaceAll("_", " ")), el("td", a.actor), el("td", a.summary), el("td", a.rationale)); t.append(tr); }
    const wrap = el("div", undefined, "wf-scroll"); wrap.append(t);
    return panel("Project activity (requests, assignments, stages, programme, revisions, decisions, RACI)", "mem-activity-panel", wrap);
  }

  function decisionsPanel() {
    const scopes = S.role === "client" ? ["client_scope"] : ["revision_review", "review_task"];
    const sc = el("select"); sc.id = "mem-dscope"; scopes.forEach(s => sc.append(new Option(s.replace("_", " "), s)));
    const dec = el("select"); dec.id = "mem-ddecision"; const fill = () => { dec.replaceChildren(); for (const d of S.roles.decision_scopes[sc.value]) dec.append(new Option(d.replaceAll("_", " "), d)); }; fill(); sc.onchange = fill;
    const rv = el("select"); rv.id = "mem-drev"; for (const r of S.data.revisions) rv.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id)); rv.value = S.data.pointers.latest_submitted;
    const why = el("input"); why.id = "mem-dwhy"; why.placeholder = "Rationale (required)"; const go = el("button", "Record decision", "btn primary"); go.type = "button"; go.id = "mem-drecord";
    go.onclick = async () => { try { await api("POST", `/projects/${S.project}/decisions`, { scope: sc.value, decision: dec.value, revision_id: rv.value, rationale: why.value, actor: $("mem-actor")?.value }); say("Decision appended to the register."); reload(); } catch (e) { say(e.message, true); } };
    const t = el("table"); t.id = "mem-decisions"; const h = el("tr"); ["When", "Actor", "Scope", "Decision", "Revision", "Rationale"].forEach(x => h.append(el("th", x))); t.append(h);
    for (const d of S.decisions?.decisions || []) { const tr = el("tr"); tr.append(el("td", d.ts, "mono"), el("td", `${d.actor} (${d.actor_kind === "unknown" ? "unknown" : "declared"})`), el("td", d.scope.replace("_", " ")), el("td", d.decision.replaceAll("_", " ")), el("td", d.revision_id || ""), el("td", d.rationale)); t.append(tr); }
    const c = S.decisions?.chain;
    const row = el("div", undefined, "row"); row.append(sc, dec, rv, why, go);
    return panel("Decision register (append-only)", "mem-decisions-panel", el("p", S.role === "client" ? "As the client you can record scope decisions only. A scope decision records your preference; it does not approve engineering, accept the model technically or change D13." : "Revision-review and review-task decisions are project-record entries made by a person. Client scope decisions are a separate scope. Nothing here approves an engineering item or clears D13.", "muted"), row,
      el("div", c ? `Hash chain ${c.valid ? "verified" : "BROKEN"} · ${c.entries} entr${c.entries === 1 ? "y" : "ies"}` : "", c?.valid ? "chip verified" : "chip blocked"), t);
  }

  /** Resolve shared state for the Lifecycle and Client workspaces: already generated, then files chosen in Model Intelligence, then a stored comparison, then stored revisions. No upload. */
  async function ensureModels() {
    const C = window.PMIConstruct, have = () => !!C.snapshot().models.original;
    if (have()) return { ok: true, source: "shared" };
    if (await C.ensure()) return { ok: true, source: "model-intelligence" };
    try {
      if (!S.data) await reload();
      if (!S.project || !S.data || !S.data.revisions.length) return { ok: false, reason: "no-project" };
      const rv = S.data.revisions, cmp = [...S.data.comparisons].reverse().find(c => !c.summary.identical_bytes);
      if (cmp) { await openComparison(cmp.comparison_id); return { ok: have(), source: "stored-comparison" }; }
      const get = async r => { const res = await fetch(`${API}/projects/${S.project}/revisions/${r.revision_id}/ifc`, { headers: { "X-PMI-Demo-Role": S.role } }); if (!res.ok) throw new Error("IFC unavailable"); return new File([await res.blob()], r.filename, { type: "application/octet-stream" }); };
      const files = rv.length > 1 ? [await get(rv[0]), await get(rv.at(-1))] : [await get(rv[0])];
      return { ok: await C.loadFiles(files), source: "stored-revisions" };
    } catch (e) { return { ok: false, reason: e.message }; }
  }
  window.PMIMemory = { template: TEMPLATE, ensureModels, lifecycle: async () => (S.project ? api("GET", `/projects/${S.project}/lifecycle`) : null), role: () => S.role, setRole(r) { S.role = r; sessionStorage.setItem("pmi-demo-role", r); document.body.dataset.role = r; if (S.data) reload(); document.dispatchEvent(new CustomEvent("pmi-role-changed", { detail: r })); }, state: () => S, api, reload, openComparison,
    recordPrediction: async (side, requestId) => { if (!S.open) throw new Error("Open a stored comparison from Project Memory first, so the prediction can be bound to its revisions."); return api("POST", `/projects/${S.open.project}/predictions`, { revision_id: side === "baseline" ? S.open.a : S.open.b, request_id: requestId }); } };
  window.PMIShell?.on((type, v) => { if (type === "view" && v === "mem") reload(); });
  document.body.dataset.role = S.role;
})();
