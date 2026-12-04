/* Project manager dashboard. Reads and writes the same Project Memory records as the Client and Professional views.
   Stage status and planning targets are human-declared project records: never measured progress, never engineering approval,
   never changed automatically because a date passed or the current stage moved. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const W = () => window.PMIRequests, MEM = () => window.PMIMemory;
  const el = (...a) => W().el(...a), btn = (...a) => W().btn(...a);
  const STAGE_STATUS = { not_started: "Not started", in_progress: "In progress", completed: "Completed", on_hold: "On hold", awaiting_review: "Awaiting review", not_applicable: "Not applicable" };
  const P = { epoch: 0, message: "", stage: 2, filter: "open", review: null, level: "stage" };
  const pid = () => MEM().state().project;
  const api = (...a) => W().api(...a);

  function table(headers, rows, id) {
    const wrap = el("div", undefined, "wf-scroll"), t = el("table", undefined, "wf-table"); if (id) t.id = id;
    const h = el("tr"); headers.forEach(x => h.append(el("th", x))); const head = el("thead"); head.append(h); t.append(head);
    const body = el("tbody");
    for (const cells of rows) {
      const tr = el("tr");
      for (const c of cells) { const td = el("td"); if (c instanceof Node) td.append(c); else td.textContent = c ?? "—"; tr.append(td); }
      body.append(tr);
    }
    t.append(body); wrap.append(t); return wrap;
  }
  function section(title, id, ...kids) { const s = el("section", undefined, "wf-panel"); s.id = id; s.append(el("h2", title), ...kids.filter(Boolean)); return s; }
  const done = async t => { P.message = t; await render(); };
  const fail = e => { const m = $("pm-status"); if (m) { m.textContent = e.message; m.classList.add("error"); m.scrollIntoView({ block: "nearest" }); } };

  async function load() {
    await MEM().reload();
    if (!pid()) return null;
    const base = `/projects/${pid()}`;
    const [requests, lifecycle, programme, raci, tasks, decisions] = await Promise.all([W().requests(), api("GET", `${base}/lifecycle`), api("GET", `${base}/programme`), api("GET", `${base}/raci`), api("GET", `${base}/tasks`), api("GET", `${base}/decisions`)]);
    return { project: pid(), data: MEM().state().data, requests, lifecycle, programme, raci: raci.matrix, tasks: tasks.tasks, decisions: decisions.decisions };
  }

  async function render() {
    const root = $("pm-root"); if (!root) return;
    const my = ++P.epoch;
    let d;
    try { d = await load(); } catch (e) { if (my === P.epoch) root.replaceChildren(el("div", e.message, "notice info")); return; }
    if (my !== P.epoch) return;
    root.replaceChildren(el("div", "Project manager demonstration view. The role is self-declared and is not secure authorization. Nothing here approves an engineering item: 88 approvals remain pending and D13 remains active.", "notice info"));
    const bar = W().projectPicker(() => { P.review = null; P.message = ""; render(); });
    const name = el("input"); name.id = "pm-new-name"; name.placeholder = "New project name"; name.setAttribute("aria-label", "New project name");
    bar.append(name, btn("Create project", async () => { try { const p = await api("POST", "/projects", { name: name.value, actor: W().actor() }); MEM().state().project = p.project_id; sessionStorage.setItem("pmi-project", p.project_id); await done(`Project "${p.name}" created.`); } catch (e) { fail(e); } }, "btn"));
    root.append(bar);
    const msg = el("p", P.message, "wf-msg"); msg.id = "pm-status"; msg.setAttribute("role", "status"); root.append(msg);
    if (!d) { root.append(el("div", "No project yet. Create one, then register its IFC revision in Project Memory.", "wf-empty")); return; }
    const jump = el("nav", undefined, "wf-jump"); jump.setAttribute("aria-label", "Dashboard sections");
    for (const [id, t] of [["pm-overview", "Overview"], ["pm-inbox", "Request inbox"], ["pm-pending", "Decisions & reviews"], ["pm-review", "Revision review"], ["pm-stages", "Stages & programme"], ["pm-raci", "RACI"], ["pm-history", "Revisions"]])
      jump.append(btn(t, () => $(id)?.scrollIntoView({ behavior: "smooth", block: "start" }), "btn quiet"));
    root.append(jump);
    overview(root, d); inbox(root, d); pending(root, d); revisionReview(root, d, my); stages(root, d); raci(root, d); history(root, d);
  }

  function latestComparison(d) { return [...d.data.comparisons].reverse().find(c => !c.summary.identical_bytes) || null; }
  function introStage(d, revisionId) { const r = d.data.revisions.find(x => x.revision_id === revisionId); return r ? +r.riba_stage : null; }
  function conflicts(d) {
    const base = d.programme.current_baseline?.stages, proposal = d.programme.proposals.filter(p => !p.adopted).at(-1);
    const out = [];
    if (base) for (let i = 0; i < 8; i++) { const why = W().deadlineConflict(base[String(i)], proposal?.stages[String(i)]); if (why) out.push([i, why]); }
    return out;
  }

  function overview(root, d) {
    const tiles = el("div", undefined, "wf-tiles");
    const tile = (k, v, note) => { const t = el("div", undefined, "wf-tile"); t.append(el("span", k, "caps muted"), el("b", v), el("span", note || "", "muted")); tiles.append(t); };
    const open = d.requests.filter(r => !["closed", "rejected", "withdrawn"].includes(r.status));
    const waiting = d.requests.filter(r => ["awaiting_pm_review", "awaiting_review"].includes(r.status));
    const assigned = d.requests.filter(r => ["assigned", "in_progress", "revised_model_submitted"].includes(r.status));
    const active = d.data.pointers.active_viewed || d.data.pointers.latest_submitted;
    const cmp = latestComparison(d);
    tile("Current RIBA stage", d.lifecycle.focal_stage === null ? "Not declared" : `Stage ${d.lifecycle.focal_stage}`, d.lifecycle.focal_stage === null ? "" : W().RIBA[d.lifecycle.focal_stage]);
    tile("Active IFC revision", active || "None", d.data.revisions.find(r => r.revision_id === active)?.filename);
    tile("Open requests", String(open.length), `${d.requests.length} recorded in total`);
    tile("Awaiting your decision", String(waiting.length), "new requests and revised proposals");
    tile("With a professional", String(assigned.length), "assigned or in progress");
    tile("Unresolved evidence", cmp ? String(cmp.summary.counts?.unresolved ?? 0) : "—", cmp ? `${cmp.rev_a} → ${cmp.rev_b}; coverage is incomplete` : "no comparison stored yet");
    const rows = conflicts(d);
    const deadlines = [];
    const base = d.programme.current_baseline?.stages;
    if (base) for (let i = 0; i < 8; i++) { const s = base[String(i)]; if (s.planned_finish) deadlines.push([`${i} · ${W().RIBA[i]}`, s.planned_finish, s.deadline_type || "not stated", STAGE_STATUS[d.lifecycle.statuses[String(i)]], rows.find(x => x[0] === i)?.[1] || "No conflict on record"]); }
    root.append(section("Project overview", "pm-overview", tiles, el("h3", "Project deadlines"),
      deadlines.length ? table(["Stage", "Planned finish", "Deadline", "Declared status", "Evidence of conflict"], deadlines, "pm-deadlines") : el("p", "No planning target has been declared. Add dates under Stages & programme.", "muted"),
      el("p", (d.programme.current_baseline?.is_demo ? "DEMONSTRATION programme. " : "") + "A date that has passed does not by itself show a delay and never completes a stage.", "muted")));
  }

  function inbox(root, d) {
    const filter = el("select"); filter.id = "pm-filter"; filter.setAttribute("aria-label", "Filter requests");
    for (const [v, t] of [["open", "Open requests"], ["new", "Awaiting PM review"], ["all", "All requests"]]) filter.append(new Option(t, v));
    filter.value = P.filter; filter.onchange = () => { P.filter = filter.value; render(); };
    const shown = d.requests.filter(r => P.filter === "all" || (P.filter === "new" ? r.status === "awaiting_pm_review" : !["closed", "rejected", "withdrawn"].includes(r.status)));
    const list = el("div");
    for (const r of [...shown].reverse()) {
      let extra = null;
      if (r.revised_revision_id) { extra = el("div", undefined, "row"); extra.append(btn("Review the revised proposal", () => { P.review = r.request_id; render().then(() => $("pm-review")?.scrollIntoView({ block: "start" })); }, "btn primary wf-pm-review")); }
      list.append(W().card(r, { onDone: done, extra, skip: ["respond"] }));
    }
    if (!shown.length) list.append(el("p", "No request matches this filter.", "muted"));
    root.append(section("Change-request inbox", "pm-inbox", filter, list));
  }

  function pending(root, d) {
    const decisions = d.requests.filter(r => ["awaiting_pm_review", "awaiting_review"].includes(r.status))
      .map(r => [r.request_id, r.status === "awaiting_pm_review" ? "Authorize, clarify or reject" : "Close or return for rework", r.description, r.priority || "—", r.target_date || "—"]);
    const assigned = d.requests.filter(r => r.assignee && !["closed", "rejected", "withdrawn"].includes(r.status))
      .map(r => [r.request_id, r.assignee + (r.assignee_role ? ` · ${r.assignee_role}` : ""), W().STATUS[r.status], r.acknowledged ? "Yes" : "No", r.target_date || "—"]);
    const tasks = d.tasks.filter(t => t.assignee || t.status !== "proposed").slice(0, 20).map(t => [t.title.slice(0, 90), `Stage ${t.riba_stage}`, t.assignee || "unassigned", t.status]);
    root.append(section("Pending decisions and assigned reviews", "pm-pending",
      el("h3", "Pending your decision"), decisions.length ? table(["Request", "Decision needed", "Description", "Priority", "Target"], decisions, "pm-decisions") : el("p", "Nothing is waiting for you.", "muted"),
      el("h3", "Assigned professional reviews"), assigned.length ? table(["Request", "Assignee", "Status", "Acknowledged", "Target"], assigned, "pm-assigned") : el("p", "No review is assigned.", "muted"),
      el("h3", "Rule-based review tasks in work"), tasks.length ? table(["Task", "Stage", "Assignee", "Status"], tasks) : el("p", `${d.tasks.length} proposed task(s); none assigned yet. Tasks are managed in Project Memory.`, "muted")));
  }

  function revisionReview(root, d, my) {
    const candidates = d.requests.filter(r => r.revised_revision_id);
    const box = el("div"), panel = section("Revision review: affected stages, responsibilities and planning", "pm-review", box);
    root.append(panel);
    const latest = latestComparison(d);
    const pairs = candidates.map(r => ({ key: r.request_id, label: `${r.request_id}: ${r.revision_id} → ${r.revised_revision_id}`, a: r.revision_id, b: r.revised_revision_id, request: r }));
    for (const c of d.data.comparisons) if (!pairs.some(p => p.a === c.rev_a && p.b === c.rev_b)) pairs.push({ key: c.comparison_id, label: `Stored comparison ${c.rev_a} → ${c.rev_b}`, a: c.rev_a, b: c.rev_b, request: null });
    if (!pairs.length) { box.append(el("p", "No revised model has been submitted and no comparison is stored.", "muted")); return; }
    if (!pairs.some(p => p.key === P.review)) P.review = (candidates.at(-1)?.request_id) || pairs.find(p => latest && p.a === latest.rev_a && p.b === latest.rev_b)?.key || pairs[0].key;
    const pick = el("select"); pick.id = "pm-review-pick"; pick.setAttribute("aria-label", "Revision to review"); for (const p of pairs) pick.append(new Option(p.label, p.key)); pick.value = P.review; pick.onchange = () => { P.review = pick.value; render().then(() => $("pm-review")?.scrollIntoView({ block: "start" })); };
    const pair = pairs.find(p => p.key === P.review);
    box.append(pick);
    const stored = d.data.comparisons.find(c => c.rev_a === pair.a && c.rev_b === pair.b);
    const rev = d.data.revisions.find(r => r.revision_id === pair.b), intro = introStage(d, pair.b);
    box.append(el("p", `${pair.b} · ${rev?.filename} was introduced at ${W().stageName(intro)} on ${W().when(rev?.submitted_utc)} UTC by ${rev?.author}. Rationale: ${rev?.rationale || "none recorded"}.`));
    const open = btn(stored ? "Open the comparison in Construction Intelligence" : "Run the PMI comparison", async () => {
      open.disabled = true;
      try { await W().compare(pair.a, pair.b); window.PMIShell.show("construct"); window.PMIConstruct.openCompare(); } catch (e) { fail(e); open.disabled = false; }
    }, "btn primary"); open.id = "pm-open-comparison";
    box.append(open);
    if (!stored) { box.append(el("p", "No impact result exists for this pair yet, so no stage is classified.", "notice info")); return; }
    const s = stored.summary;
    box.append(el("p", s.identical_bytes ? "The two files are identical: no new impact. Standing limitations are unchanged." :
      `${s.architectural_change_count} element change record(s). Storeys added: ${s.storeys_added?.join(", ") || "none"}; removed: ${s.storeys_removed?.join(", ") || "none"}. ${s.new_phases?.length || 0} new construction phase(s). ${s.counts?.unique_affected_activities ?? "—"} unique affected activities (${s.counts?.attribution_records ?? "—"} attribution records). ${s.counts?.unresolved ?? 0} unresolved.`));
    const impacts = W().stageImpact(W().factsFromSummary(s), intro);
    const base = d.programme.current_baseline?.stages, found = conflicts(d);
    const rows = W().RIBA.map((n, i) => {
      const im = impacts[i] || { code: "none", label: W().IMPACT.none, why: "The files are identical." };
      const stage = base?.[String(i)], raciRow = d.raci.find(x => x.level === "stage" && x.item_key === String(i));
      const letters = l => Object.entries(raciRow?.cells || {}).filter(([, v]) => v === l).map(([k]) => k).join(", ");
      const chip = el("span", im.label, `chip wf-impact-${im.code}`);
      const why = el("div"); why.append(el("div", im.why)); if (im.unresolved) why.append(el("span", W().IMPACT.unresolved, "chip pending"));
      const conflict = found.find(x => x[0] === i)?.[1]; if (conflict) why.append(el("div", `${W().IMPACT.deadline}: ${conflict}`, "wf-conflict"));
      return [`${i} · ${n}`, STAGE_STATUS[d.lifecycle.statuses[String(i)]], chip, why,
        `${stage?.responsible_role || letters("R") || "not assigned"} / ${stage?.accountable_role || letters("A") || "not assigned"}`,
        stage?.planned_start || stage?.planned_finish ? `${stage.planned_start || "—"} → ${stage.planned_finish || "open"}` : "not declared"];
    });
    box.append(table(["RIBA stage", "Declared status (unchanged by the revision)", "Impact", "Why", "Responsible / Accountable", "Planned"], rows, "pm-impacts"),
      el("p", "Planning implications: the comparison is untimed. No duration, delay or date shift is computed; revise planning targets yourself under Stages & programme.", "muted"));
    const dec = el("select"); dec.id = "pm-decision"; for (const v of MEM().state().roles.decision_scopes.revision_review) dec.append(new Option(v.replaceAll("_", " "), v)); dec.setAttribute("aria-label", "Revision review decision");
    const why = el("input"); why.id = "pm-decision-why"; why.placeholder = "Rationale (required)"; why.setAttribute("aria-label", "Rationale");
    const record = btn("Record revision review decision", async () => { try { await api("POST", `/projects/${d.project}/decisions`, { scope: "revision_review", decision: dec.value, revision_id: pair.b, rationale: why.value, actor: W().actor(), subject: pair.request?.request_id, evidence: pair.request ? { change_request_id: pair.request.request_id } : {} }); await done(`Revision review decision recorded for ${pair.b}.`); } catch (e) { fail(e); } }, "btn"); record.id = "pm-decision-record";
    const row = el("div", undefined, "row"); row.append(dec, why, record); box.append(el("h3", "Your project record"), row, el("p", "A project-record decision, not an engineering approval.", "muted"));
    const mine = d.decisions.filter(x => x.revision_id === pair.b);
    if (mine.length) box.append(table(["When (UTC)", "Actor", "Scope", "Decision", "Rationale"], mine.map(x => [W().when(x.ts), x.actor, x.scope.replaceAll("_", " "), x.decision.replaceAll("_", " "), x.rationale]), "pm-revision-decisions"));
  }

  /* ---- stage register --------------------------------------------------------------------------------------------------------------- */
  function stages(root, d) {
    const base = d.programme.current_baseline?.stages;
    const cur = el("select"); cur.id = "pm-focal"; cur.setAttribute("aria-label", "Current project stage"); cur.append(new Option("Not declared", ""));
    W().RIBA.forEach((n, i) => cur.append(new Option(`Stage ${i} · ${n}`, String(i)))); cur.value = d.lifecycle.focal_stage === null ? "" : String(d.lifecycle.focal_stage);
    const set = btn("Set current stage", async () => { try { await api("POST", `/projects/${d.project}/lifecycle`, { focal_stage: cur.value === "" ? null : +cur.value, actor: W().actor(), note: "Current stage declared on the PM dashboard" }); await done("Current project stage recorded. No stage status was changed."); } catch (e) { fail(e); } }, "btn"); set.id = "pm-focal-set";
    const focal = el("div", undefined, "row"); focal.append(el("b", "Current project stage"), cur, set, el("span", "Changing it never completes any stage.", "muted"));

    const rows = W().RIBA.map((n, i) => {
      const s = base?.[String(i)] || {};
      const edit = btn("Edit", () => { P.stage = i; render().then(() => $("pm-stage-form")?.scrollIntoView({ block: "center" })); }, "btn quiet wf-edit-stage"); edit.dataset.stage = i; edit.setAttribute("aria-pressed", String(P.stage === i));
      const status = el("span", STAGE_STATUS[d.lifecycle.statuses[String(i)]], `chip ${d.lifecycle.statuses[String(i)] === "completed" ? "verified" : d.lifecycle.statuses[String(i)] === "in_progress" ? "info" : "pending"}`);
      return [`${d.lifecycle.focal_stage === i ? "▶ " : ""}${i} · ${n}`, status, s.planned_start, s.planned_finish, s.deadline_type, s.responsible_role, s.accountable_role, s.actual_start, s.actual_finish, s.completion_rationale || "—", edit];
    });
    const form = stageForm(d);
    const hist = el("details"); hist.id = "pm-stage-history"; hist.append(el("summary", "Stage record history (earlier records are preserved)"));
    hist.ontoggle = async () => {
      if (!hist.open || hist.dataset.loaded) return; hist.dataset.loaded = "1";
      const [a, b] = await Promise.all([api("GET", `/projects/${d.project}/lifecycle/history`), api("GET", `/projects/${d.project}/programme/history`)]);
      const events = [...a.history.map(h => [h.ts, h.actor, `status record: ${Object.entries(JSON.parse(h.statuses_json)).filter(([, v]) => v !== "not_started").map(([k, v]) => `S${k} ${STAGE_STATUS[v]}`).join(", ") || "all not started"}; current ${h.focal_stage ?? "not declared"}`, h.note || ""]),
        ...b.history.map(h => { const s = h.stages[String(P.stage)]; return [h.ts, h.actor, `programme ${h.kind}: Stage ${P.stage} ${s.planned_start || "—"} → ${s.planned_finish || "—"}; actual ${s.actual_start || "—"} → ${s.actual_finish || "—"}`, h.reason || ""]; })].sort((x, y) => x[0].localeCompare(y[0]));
      hist.append(table(["When (UTC)", "Actor", "Record", "Note"], events.map(e => [W().when(e[0]), e[1], e[2], e[3]])));
    };
    const view = btn("Open the full lifecycle programme", () => window.PMIShell.show("life"), "btn"); view.id = "pm-open-programme";
    root.append(section("Stages and lifecycle programme", "pm-stages", focal,
      table(["RIBA stage", "Status", "Planned start", "Planned finish", "Deadline", "Responsible", "Accountable", "Actual start", "Actual finish", "Completion evidence", ""], rows, "pm-stage-table"), form, hist, view));
  }

  function stageForm(d) {
    const i = P.stage, base = d.programme.current_baseline?.stages, s = base?.[String(i)] || {}, status = d.lifecycle.statuses[String(i)];
    const form = el("div", undefined, "wf-form"); form.id = "pm-stage-form"; form.append(el("h3", `Stage ${i} · ${W().RIBA[i]}`));
    const grid = el("div", undefined, "wf-grid"); form.append(grid);
    const field = (label, control, id) => { control.id = id; const l = el("label", label, "wf-field"); l.append(control); grid.append(l); return control; };
    const date = v => { const x = el("input"); x.type = "date"; x.value = v || ""; return x; };
    const select = (options, v) => { const x = el("select"); for (const [a, b] of options) x.append(new Option(b, a)); x.value = v || ""; return x; };
    const roles = [["", "Not assigned"], ...MEM().state().roles.raci_roles.map(r => [r, r])];
    const f = {
      planned_start: field("Planned start", date(s.planned_start), "ps-planned-start"),
      planned_finish: field("Planned finish", date(s.planned_finish), "ps-planned-finish"),
      deadline_type: field("Deadline", select([["", "Not stated"], ["fixed", "Fixed"], ["flexible", "Flexible"]], s.deadline_type), "ps-deadline"),
      responsible_role: field("Responsible party", select(roles, s.responsible_role), "ps-responsible"),
      accountable_role: field("Accountable party", select(roles, s.accountable_role), "ps-accountable"),
      actual_start: field("Actual start (if known)", date(s.actual_start), "ps-actual-start"),
      actual_finish: field("Actual completion (if known)", date(s.actual_finish), "ps-actual-finish"),
    };
    const why = field("Completion rationale or supporting evidence", el("textarea"), "ps-rationale"); why.rows = 2; why.value = s.completion_rationale || "";
    const st = field("Declared status", select([["", "Leave unchanged"], ...["not_started", "in_progress", "completed", "on_hold"].map(v => [v, STAGE_STATUS[v]])], ""), "ps-status");
    const save = btn(`Save Stage ${i}`, async () => {
      const fields = {};
      for (const [k, c] of Object.entries(f)) if (c.value !== (s[k] || "")) fields[k] = c.value || null;
      if (why.value !== (s.completion_rationale || "")) fields.completion_rationale = why.value;
      if (!Object.keys(fields).length && !st.value) return fail(new Error("Nothing was changed."));
      try { await api("POST", `/projects/${d.project}/stages/${i}`, { fields, status: st.value || undefined, actor: W().actor(), note: why.value || undefined }); await done(`Stage ${i} record saved.`); } catch (e) { fail(e); }
    }, "btn primary"); save.id = "ps-save";
    form.append(el("p", `Currently declared: ${STAGE_STATUS[status]}. A completed status is a human-declared project record, not measured progress or engineering approval.`, "muted"), save);

    const prop = el("details"); prop.id = "ps-proposal"; prop.append(el("summary", "Propose revised start and finish dates (does not replace the original plan)"));
    const pg = el("div", undefined, "wf-grid"); prop.append(pg);
    const add = (label, control, id) => { control.id = id; const l = el("label", label, "wf-field"); l.append(control); pg.append(l); return control; };
    const latestProposal = d.programme.proposals.filter(p => !p.adopted).at(-1)?.stages[String(i)];
    const a = add("Proposed start", date(latestProposal?.planned_start || s.planned_start), "pp-start");
    const b = add("Proposed finish", date(latestProposal?.planned_finish || s.planned_finish), "pp-finish");
    const rv = add("Revision that motivates it", select(d.data.revisions.map(r => [r.revision_id, `${r.revision_id} · ${r.filename}`]), d.data.pointers.latest_submitted), "pp-revision");
    const reason = add("Reason (required)", el("input"), "pp-reason");
    const go = btn("Record proposal", async () => {
      if (!base) return fail(new Error("Declare the planned dates first, then propose revised ones."));
      const stagesCopy = JSON.parse(JSON.stringify(d.programme.proposals.filter(p => !p.adopted).at(-1)?.stages || base));
      Object.assign(stagesCopy[String(i)], { planned_start: a.value || null, planned_finish: b.value || null, open_ended: b.value ? false : stagesCopy[String(i)].open_ended });
      try { await api("POST", `/projects/${d.project}/programme/proposals`, { revision_id: rv.value, stages: stagesCopy, reason: reason.value, actor: W().actor() }); await done(`Proposed dates for Stage ${i} recorded. The original plan is unchanged.`); } catch (e) { fail(e); }
    }, "btn"); go.id = "pp-save";
    prop.append(go);
    form.append(prop);
    return form;
  }

  /* ---- RACI -------------------------------------------------------------------------------------------------------------------------- */
  function raci(root, d) {
    const roles = MEM().state().roles.raci_roles, matrix = Object.fromEntries(d.raci.map(r => [`${r.level}|${r.item_key}`, r]));
    const level = el("select"); level.id = "pm-raci-level"; level.setAttribute("aria-label", "RACI level");
    for (const [v, t] of [["stage", "RIBA stages"], ["change_request", "Change requests"], ["review_task", "Review tasks"]]) level.append(new Option(t, v)); level.value = P.level; level.onchange = () => { P.level = level.value; render().then(() => $("pm-raci")?.scrollIntoView({ block: "start" })); };
    const items = P.level === "stage" ? W().RIBA.map((n, i) => [String(i), `Stage ${i} · ${n}`])
      : P.level === "change_request" ? d.requests.map(r => [r.request_id, `${r.request_id} · ${r.description.slice(0, 50)}`])
        : d.tasks.slice(0, 40).map(t => [t.task_id, `Stage ${t.riba_stage} · ${t.title.slice(0, 60)}`]);
    const rows = items.map(([key, label]) => {
      const row = matrix[`${P.level}|${key}`];
      const cells = roles.map(role => {
        const letter = row?.cells[role] || "";
        const b = btn(letter || "·", async () => { const order = ["", "R", "A", "C", "I"]; try { await api("POST", `/projects/${d.project}/raci`, { level: P.level, item_key: key, role, letter: order[(order.indexOf(letter) + 1) % order.length], actor: W().actor() }); await done("RACI assignment recorded."); $("pm-raci")?.scrollIntoView({ block: "start" }); } catch (e) { fail(e); } }, "raci-cell");
        b.dataset.item = key; b.dataset.role = role; b.setAttribute("aria-label", `${label}, ${role}: ${letter || "unassigned"}`); return b;
      });
      return [label, ...cells, el("span", row ? (row.status === "complete" ? "complete" : row.problems.join("; ")) : "not assigned", `chip ${row?.status === "complete" ? "verified" : "pending"}`)];
    });
    root.append(section("RACI responsibility matrix", "pm-raci", el("p", "Click a cell to cycle Responsible → Accountable → Consulted → Informed → empty. Nobody is assigned automatically and no approval is implied.", "muted"), level,
      rows.length ? table(["Item", ...roles, "Check"], rows, "pm-raci-table") : el("p", P.level === "review_task" ? "No review task yet: propose tasks from a stored comparison in Project Memory." : "No change request yet.", "muted")));
  }

  function history(root, d) {
    root.append(section("Revision history", "pm-history", table(["Revision", "File", "SHA-256", "Parent", "Submitted (UTC)", "Actor", "Introduced at", "Change request", "Rationale"],
      d.data.revisions.map(r => { const h = el("span", r.ifc_sha256.slice(0, 12) + "…", "mono"); h.title = r.ifc_sha256; return [r.revision_id, r.filename, h, r.parent_revision_id || "none", W().when(r.submitted_utc), r.author, `Stage ${r.riba_stage}`, r.change_request_id || "—", r.rationale || "—"]; }), "pm-revisions")));
  }

  window.PMIShell?.on((type, v) => { if (type === "view" && v === "pm") { $("pm-root").replaceChildren(el("p", "Loading project records…", "muted")); render(); } else if (type === "view") P.epoch++; });
  window.PMIPM = { render, state: () => P };
})();
