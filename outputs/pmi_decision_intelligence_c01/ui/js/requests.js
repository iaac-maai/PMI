/* Shared workflow pieces used by the Client, Project manager and Professional interfaces. All three read the same Project Memory
   through the same API: there is no second store and no per-role copy of project state. Role switching is a self-declared
   demonstration, not secure authorization. Nothing here approves an engineering item or changes D13.
   Also: the professional's assigned-request inbox. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const el = (t, x, c) => { const e = document.createElement(t); if (x !== undefined && x !== null) e.textContent = x; if (c) e.className = c; return e; };
  const btn = (text, fn, cls = "btn") => { const b = el("button", text, cls); b.type = "button"; b.onclick = fn; return b; };
  const MEM = () => window.PMIMemory;
  const RIBA = ["Strategic Definition", "Preparation and Briefing", "Concept Design", "Spatial Coordination", "Technical Design", "Manufacturing and Construction", "Handover", "Use"];
  const STATUS = { submitted: "Submitted", awaiting_pm_review: "Awaiting PM review", clarification_requested: "Clarification requested", authorized_for_review: "Authorized for professional review",
    assigned: "Assigned", in_progress: "In progress", revised_model_submitted: "Revised model submitted", awaiting_review: "Awaiting review", closed: "Closed", rejected: "Rejected", withdrawn: "Withdrawn" };
  const STEPS = ["submitted", "awaiting_pm_review", "authorized_for_review", "assigned", "in_progress", "revised_model_submitted", "awaiting_review", "closed"];
  const ACTIONS = { authorize: "Authorize professional review", reject: "Reject", request_clarification: "Request clarification", provide_clarification: "Send clarification", withdraw: "Withdraw request",
    assign: "Assign", set_priority: "Set priority / target date", acknowledge: "Acknowledge assignment", start: "Declare work in progress", respond: "Send response", link_revision: "Link revised revision",
    request_review: "Send revised model for review", client_feedback: "Send feedback on the proposal", return_for_rework: "Return for rework", close: "Close request", client_decision: "Record my decision on the revised proposal" };
  const NEEDS_TEXT = ["client_decision", "authorize", "reject", "request_clarification", "provide_clarification", "withdraw", "respond", "client_feedback", "return_for_rework", "close"];
  const actor = () => sessionStorage.getItem("pmi-actor") || "";
  const stageName = s => (s === null || s === undefined ? "Not declared" : `Stage ${s} · ${RIBA[+s]}`);
  const when = ts => String(ts || "").slice(0, 16).replace("T", " ");

  /* ---- stage impact classification (independent of completion status) ---------------------------------------------------------------- */
  const IMPACT = { confirmed: "Confirmed scope change", potential: "Potential impact", reassess: "Reassessment recommended", deadline: "Deadline conflict on record",
    none: "No identified impact within current coverage", unresolved: "Unresolved evidence" };
  const RULES = { // review rules; a stage without an entry is not flagged. Earlier stages are flagged only where a rule names them.
    storey: { 1: "A storey was added or removed: review the brief and floor-area scope", 2: "Architectural design revision", 3: "Structural and services coordination review",
      4: "Technical design and quantity reassessment", 6: "Inspection and handover review", 7: "Operational requirements review" },
    elements: { 2: "Architectural design revision", 3: "Coordination review of the changed elements", 4: "Technical design and quantity reassessment" },
  };
  /** facts: {identical, storeyChange, elementChange, unresolved}; intro: RIBA stage at which the revision was registered, or null. */
  function stageImpact(facts, intro) {
    const out = {};
    if (!facts || facts.identical || !(facts.storeyChange || facts.elementChange)) return out;
    const table = facts.storeyChange ? RULES.storey : RULES.elements, prefix = facts.storeyChange ? "LR-S" : "LR-E";
    for (let i = 0; i < 8; i++) {
      let code = "none", why = "No review rule is triggered by the observed changes. This is not proof the stage is unaffected.", rule = null;
      if (i === 5) { code = "confirmed"; why = "The generated construction scope differs between the compared revisions."; rule = "computed comparison"; }
      else if (i === intro) { code = "confirmed"; why = "The design change was introduced at this stage (recorded when the revision was registered)."; rule = "revision record"; }
      else if (table[i]) { code = intro !== null && i < intro ? "reassess" : "potential"; why = table[i] + (code === "potential" ? ". No delay is claimed." : ". A completed stage is not reopened automatically."); rule = prefix + i; }
      out[i] = { code, label: IMPACT[code], why, rule, unresolved: i === 5 && !!facts.unresolved };
    }
    return out;
  }
  /** A deadline conflict needs evidence on record: a later actual finish, or a proposed finish later than a fixed deadline. Elapsed time alone is not evidence. */
  function deadlineConflict(stage, proposed) {
    if (!stage?.planned_finish) return null;
    if (stage.actual_finish && stage.actual_finish > stage.planned_finish) return `Actual completion ${stage.actual_finish} is after the planned finish ${stage.planned_finish}.`;
    if (stage.deadline_type === "fixed" && proposed?.planned_finish && proposed.planned_finish > stage.planned_finish) return `Proposed finish ${proposed.planned_finish} is later than the fixed deadline ${stage.planned_finish}.`;
    return null;
  }
  /** Facts from a stored comparison summary (project records only; no models needed). */
  function factsFromSummary(summary) {
    if (!summary) return null;
    return { identical: !!summary.identical_bytes, storeyChange: !!(summary.storeys_added?.length || summary.storeys_removed?.length), elementChange: summary.architectural_change_count > 0, unresolved: !!summary.counts?.unresolved };
  }

  /* ---- project data ----------------------------------------------------------------------------------------------------------------- */
  const api = (method, path, body, headers) => MEM().api(method, path, body, headers);
  const pid = () => MEM().state().project;
  const requests = async () => (pid() ? (await api("GET", `/projects/${pid()}/change-requests`)).requests : []);
  const revision = id => MEM().state().data?.revisions.find(r => r.revision_id === id) || null;

  function projectPicker(onChange) {
    const state = MEM().state(), box = el("div", undefined, "wf-picker");
    const sel = el("select"); sel.setAttribute("aria-label", "Project"); sel.className = "wf-project";
    for (const p of state.list || []) sel.append(new Option(`${p.name} · ${p.revision_count} revision(s)`, p.project_id));
    sel.value = state.project || "";
    sel.onchange = async () => { state.project = sel.value; state.open = null; sessionStorage.setItem("pmi-project", sel.value); await MEM().reload(); onChange(); };
    const who = el("input"); who.className = "wf-actor"; who.placeholder = "Your name (recorded as declared, not authenticated)"; who.value = actor(); who.setAttribute("aria-label", "Your name");
    who.oninput = () => sessionStorage.setItem("pmi-actor", who.value);
    box.append(el("label", "Project", "caps muted"), sel, who);
    return box;
  }

  /** Load exactly the stored IFC revisions named (never session files): a stored comparison when one exists, otherwise the stored bytes. */
  async function showRevisions(aId, bId = null) {
    const C = window.PMIConstruct, a = revision(aId), b = bId && bId !== aId ? revision(bId) : null;
    if (!a) return false;
    const shown = () => { const m = C.snapshot().models; return m.original?.gen.binding.model_sha256 === a.ifc_sha256 && (b ? m.revised?.gen.binding.model_sha256 === b.ifc_sha256 : !m.revised); };
    while (C.isBusy()) await new Promise(r => setTimeout(r, 150));
    if (shown()) return true;
    const stored = b && MEM().state().data.comparisons.find(c => c.rev_a === a.revision_id && c.rev_b === b.revision_id);
    if (stored) { await MEM().openComparison(stored.comparison_id); return shown(); }
    const file = async r => { const res = await fetch(`/api/v1/memory/projects/${pid()}/revisions/${r.revision_id}/ifc`, { headers: { "X-PMI-Demo-Role": MEM().role() } }); if (!res.ok) throw new Error("The stored IFC is unavailable."); return new File([await res.blob()], r.filename, { type: "application/octet-stream" }); };
    await C.loadFiles(b ? [await file(a), await file(b)] : [await file(a)]);
    return shown();
  }

  /* ---- request card ------------------------------------------------------------------------------------------------------------------ */
  function stepper(r) {
    const ol = el("ol", undefined, "wf-steps"); ol.setAttribute("aria-label", "Request progress");
    const reached = new Set(r.history.map(e => e.to_status).filter(Boolean));
    for (const s of STEPS) { const li = el("li", STATUS[s]); if (reached.has(s)) li.classList.add("done"); if (r.status === s) { li.classList.add("now"); li.setAttribute("aria-current", "step"); } ol.append(li); }
    if (!STEPS.includes(r.status)) ol.append(el("li", STATUS[r.status], "now off"));
    return ol;
  }
  function targetText(r) {
    if (r.target_kind === "storey") return `Storey ${r.storey_name}`;
    if (r.target_kind === "element") return `${r.element_label} · GlobalId ${r.element_gid}`;
    return "Whole model";
  }
  function historyList(r) {
    const d = el("details", undefined, "wf-history"); d.append(el("summary", `Decision history · ${r.history.length} entries${r.chain_valid ? " · hash chain verified" : " · CHAIN BROKEN"}`));
    const ol = el("ol");
    for (const e of r.history) {
      const li = el("li");
      li.append(el("b", `${when(e.ts)} · ${e.actor} (${e.role}) · ${(ACTIONS[e.action] || e.action).replaceAll("_", " ")}${e.to_status ? " → " + STATUS[e.to_status] : ""}`));
      const extra = [e.data.assignee && `assigned to ${e.data.assignee}${e.data.assignee_role ? " (" + e.data.assignee_role + ")" : ""}`, e.data.priority && `priority ${e.data.priority}`, e.data.target_date && `target ${e.data.target_date}`, e.data.revision_id && `revision ${e.data.revision_id}`].filter(Boolean).join(" · ");
      if (extra) li.append(el("div", extra, "muted"));
      if (e.rationale) li.append(el("div", e.rationale));
      ol.append(li);
    }
    d.append(ol); return d;
  }

  /** Forms for the actions the server says this role may take now. `skip` hides actions that have their own interface. */
  function actionPanel(r, onDone, { skip = [] } = {}) {
    const box = el("div", undefined, "wf-actions"), first = ["authorize", "assign", "acknowledge", "start", "request_review", "close", "provide_clarification", "client_decision"], rank = a => (first.indexOf(a) + 1) || 99;
    const actions = (r.valid_actions || []).filter(a => !skip.includes(a) && a !== "link_revision" && !(a === "acknowledge" && r.acknowledged)).sort((a, b) => rank(a) - rank(b));
    if (!actions.length) { box.append(el("p", ["closed", "rejected", "withdrawn"].includes(r.status) ? "This request is finished; no further action is possible." : "No action is available to your role at this status.", "muted")); return box; }
    const select = el("select"); select.className = "wf-action"; select.setAttribute("aria-label", `Action for ${r.request_id}`);
    for (const a of actions) select.append(new Option(ACTIONS[a], a));
    const text = el("textarea"); text.rows = 2; text.className = "wf-why"; text.setAttribute("aria-label", "Rationale");
    const assignee = el("input"); assignee.className = "wf-assignee"; assignee.placeholder = "Responsible professional (name)"; assignee.value = r.assignee || ""; assignee.setAttribute("aria-label", "Assignee name");
    const role = el("select"); role.className = "wf-assignee-role"; role.setAttribute("aria-label", "Assignee discipline"); role.append(new Option("Discipline (optional)", ""));
    for (const x of MEM().state().roles?.raci_roles || []) if (x !== "Client") role.append(new Option(x, x));
    role.value = r.assignee_role || "";
    const priority = el("select"); priority.className = "wf-priority"; priority.setAttribute("aria-label", "Priority"); priority.append(new Option("Priority (optional)", ""));
    for (const p of ["low", "normal", "high", "urgent"]) priority.append(new Option(p, p));
    const target = el("input"); target.type = "date"; target.className = "wf-target"; target.setAttribute("aria-label", "Target response date");
    const targetBox = el("label", "Target response date ", "wf-inline"); targetBox.append(target);
    const decision = el("select"); decision.className = "wf-decision"; decision.setAttribute("aria-label", "Decision on the revised proposal");
    for (const v of MEM().state().roles?.decision_scopes.client_scope || []) decision.append(new Option(v.replaceAll("_", " "), v));
    const msg = el("p", "", "wf-msg"); msg.setAttribute("role", "status");
    const go = btn("Record", async () => {
      go.disabled = true; msg.textContent = "";
      const body = { action: select.value, rationale: text.value, actor: actor() };
      if (select.value === "client_decision") body.decision = decision.value;
      if (select.value === "assign") { body.assignee = assignee.value; body.assignee_role = role.value || undefined; }
      if (["authorize", "assign", "set_priority"].includes(select.value)) { body.priority = priority.value || undefined; body.target_date = target.value || undefined; }
      try { await api("POST", `/projects/${pid()}/change-requests/${r.request_id}/events`, body); await onDone(`${r.request_id}: ${ACTIONS[select.value]} recorded.`); }
      catch (e) { msg.textContent = e.message; msg.classList.add("error"); go.disabled = false; }
    }, "btn primary wf-record");
    const sync = () => {
      const a = select.value;
      assignee.hidden = role.hidden = a !== "assign"; decision.hidden = a !== "client_decision"; priority.hidden = targetBox.hidden = !["authorize", "assign", "set_priority"].includes(a);
      text.placeholder = NEEDS_TEXT.includes(a) ? "Rationale (required)" : "Note (optional)";
    };
    select.onchange = sync; sync();
    const row = el("div", undefined, "row"); row.append(select, decision, assignee, role, priority, targetBox);
    const row2 = el("div", undefined, "row"); row2.append(text, go);
    box.append(row, row2, msg);
    if (actions.includes("authorize")) box.append(el("p", "Authorization permits a professional to review the request. It is not an engineering approval.", "muted"));
    return box;
  }

  function card(r, { onDone, actions = true, skip = [], extra = null } = {}) {
    const a = el("article", undefined, "wf-card"); a.dataset.request = r.request_id; a.dataset.status = r.status;
    const head = el("div", undefined, "wf-card-head");
    head.append(el("b", r.request_id, "mono"), el("span", STATUS[r.status], `chip ${r.status === "closed" ? "verified" : ["rejected", "withdrawn"].includes(r.status) ? "blocked" : "pending"} wf-status`));
    if (r.priority) head.append(el("span", `priority ${r.priority}`, "chip info"));
    if (r.target_date) head.append(el("span", `target response ${r.target_date}`, "chip info"));
    a.append(head, el("h3", r.description), el("p", r.rationale), stepper(r));
    const dl = el("dl", undefined, "wf-facts");
    const rev = revision(r.revision_id);
    for (const [k, v] of [["About", targetText(r)], ["IFC revision", `${r.revision_id}${rev ? " · " + rev.filename : ""} · sha256 ${r.ifc_sha256.slice(0, 12)}…`], ["Submitted", `${when(r.ts)} UTC · ${r.actor_kind === "unknown" ? "no name given" : r.actor} · ${r.submitted_role.replace("_", " ")} demonstration role (not authenticated)`],
      ["RIBA stage at submission", stageName(r.riba_stage)], ["Assigned professional", r.assignee ? `${r.assignee}${r.assignee_role ? " · " + r.assignee_role : ""}${r.acknowledged ? " · acknowledged" : ""}` : "Not assigned"],
      ["Revised revision", r.revised_revision_id ? `${r.revised_revision_id} · ${revision(r.revised_revision_id)?.filename || ""}` : "None submitted"]]) dl.append(el("dt", k), el("dd", v));
    a.append(dl, historyList(r));
    if (extra) a.append(extra);
    if (actions) a.append(actionPanel(r, onDone, { skip }));
    return a;
  }

  /* ---- professional: assigned-request inbox ---------------------------------------------------------------------------------------- */
  const I = { selected: null, viewer: null, message: "", epoch: 0, busy: false };
  const mine = r => !!r.assignee && !["rejected", "withdrawn"].includes(r.status);
  function disposeInbox() { I.viewer?.dispose(); I.viewer = null; }

  async function renderInbox() {
    const root = $("inbox-root"); if (!root) return;
    const my = ++I.epoch;
    await MEM().reload(); const list = (await requests()).filter(mine);
    if (my !== I.epoch) return;
    disposeInbox(); root.replaceChildren();
    root.append(el("div", "Professional demonstration view. Requests appear here only after a project manager authorizes and assigns them. The role is self-declared; this is not secure authorization.", "notice info"), projectPicker(renderInbox));
    const msg = el("p", I.message, "wf-msg"); msg.id = "inbox-status"; msg.setAttribute("role", "status"); root.append(msg);
    badge();
    if (!list.length) { root.append(el("div", "No request is assigned in this project.", "wf-empty")); return; }
    if (!list.some(r => r.request_id === I.selected)) I.selected = (list.find(r => r.status !== "closed") || list[0]).request_id;
    const grid = el("div", undefined, "wf-split"), side = el("div", undefined, "wf-list"), main = el("div"); grid.append(side, main); root.append(grid);
    for (const r of list) {
      const b = btn("", () => { I.selected = r.request_id; I.message = ""; renderInbox(); }, "wf-item"); b.dataset.request = r.request_id; b.setAttribute("aria-pressed", String(r.request_id === I.selected));
      b.append(el("b", r.request_id, "mono"), el("span", STATUS[r.status], "chip pending"), el("span", r.description), el("span", `Assigned to ${r.assignee}`, "muted"));
      side.append(b);
    }
    const r = list.find(x => x.request_id === I.selected);
    const done = async t => { I.message = t; await renderInbox(); };
    const extra = el("div");
    if (r.status === "in_progress") extra.append(revisedForm(r, done));
    if (r.revised_revision_id) {
      const run = btn("Run / open the PMI comparison", async () => { run.disabled = true; try { await compare(r.revision_id, r.revised_revision_id); window.PMIShell.show("construct"); window.PMIConstruct.openCompare(); } catch (e) { msg.textContent = e.message; run.disabled = false; } }, "btn primary wf-compare");
      extra.append(el("h4", "Comparison"), el("p", `${r.revision_id} → ${r.revised_revision_id} through the normal PMI comparison pipeline.`, "muted"), run);
    }
    main.append(card(r, { onDone: done, extra }));
    const cells = (MEM().state().raci?.matrix || []).find(x => x.level === "change_request" && x.item_key === r.request_id)?.cells;
    main.append(el("p", "RACI for this request: " + (cells && Object.keys(cells).length ? Object.entries(cells).map(([k, v]) => `${v} ${k}`).join(" · ") : "not assigned by the project manager"), "muted wf-raci"));
    const locate = el("section", undefined, "wf-locate"); locate.append(el("h3", `Locate the geometry · ${r.revision_id}`));
    const note = el("p", "Loading the associated revision…", "muted"); const host = el("div", undefined, "wf-viewer"); host.id = "inbox-viewer"; locate.append(note, host); main.append(locate);
    try {
      if (!await showRevisions(r.revision_id)) throw new Error("The associated revision could not be loaded.");
      if (my !== I.epoch) return;
      const m = window.PMIConstruct.snapshot().models.original;
      I.viewer = window.PMIViewer3D.create(host, {});
      await I.viewer.setModel(m);
      const set = targetSet(m, r.target_kind, r.storey_name, r.element_gid);
      await I.viewer.setMode({ kind: r.target_kind === "whole_model" ? "complete" : "class", step: 0, highlight: set, selected: r.target_kind === "element" ? r.element_gid : null });
      note.textContent = set ? `${set.size} element(s) highlighted: ${targetText(r)}.` : "The request concerns the whole model.";
    } catch (e) { note.textContent = e.message; }
  }

  function targetSet(m, kind, storey, gid) {
    if (kind === "element") return new Set([gid]);
    if (kind === "storey") return new Set(m.gen.elements.filter(e => e.storey_name === storey).map(e => e.global_id));
    return null;
  }

  async function compare(a, b) {
    const result = await api("POST", `/projects/${pid()}/comparisons`, { a, b });
    await MEM().reload();
    await MEM().openComparison(result.comparison_id);
    return result;
  }

  function revisedForm(r, done) {
    const box = el("div", undefined, "wf-revised"); box.append(el("h4", "Submit the revised model"));
    const file = el("input"); file.type = "file"; file.accept = ".ifc"; file.className = "wf-file"; file.setAttribute("aria-label", "Revised IFC file");
    const why = el("textarea"); why.rows = 2; why.className = "wf-revision-why"; why.placeholder = "What this revision actually changes, and what it does not (required)"; why.setAttribute("aria-label", "Revision rationale");
    const msg = el("p", "", "wf-msg"); msg.setAttribute("role", "status");
    const go = btn("Register revision and link to this request", async () => {
      const f = file.files[0];
      if (!f) { msg.textContent = "Choose an IFC file."; return; }
      if (why.value.trim().length < 3) { msg.textContent = "Describe what this revision actually changes."; return; }
      go.disabled = true; msg.textContent = "Registering, linking and comparing…";
      try {
        const up = await api("POST", `/projects/${pid()}/revisions`, f, { "X-File-Name": encodeURIComponent(f.name), "X-Author": encodeURIComponent(actor()), "X-Change-Request": r.request_id, "X-Revision-Rationale": encodeURIComponent(why.value.trim()), "X-Source-Application": "browser upload" });
        const rid = up.revision.revision_id;
        await api("POST", `/projects/${pid()}/change-requests/${r.request_id}/events`, { action: "link_revision", revision_id: rid, actor: actor() });
        await compare(r.revision_id, rid);
        await done(`${rid} registered at ${stageName(up.revision.riba_stage)}, linked to ${r.request_id} and compared with ${r.revision_id}.`);
      } catch (e) { msg.textContent = e.message; msg.classList.add("error"); go.disabled = false; }
    }, "btn primary wf-submit-revision");
    box.append(file, why, go, msg);
    const later = (MEM().state().data?.revisions || []).filter(x => x.seq > (revision(r.revision_id)?.seq || 0));
    if (later.length) {
      const sel = el("select"); sel.className = "wf-existing"; sel.setAttribute("aria-label", "Already registered revision"); for (const x of later) sel.append(new Option(`${x.revision_id} · ${x.filename}`, x.revision_id));
      const link = btn("Link this registered revision", async () => { try { await api("POST", `/projects/${pid()}/change-requests/${r.request_id}/events`, { action: "link_revision", revision_id: sel.value, actor: actor() }); await done(`${sel.value} linked to ${r.request_id}.`); } catch (e) { msg.textContent = e.message; msg.classList.add("error"); } }, "btn quiet wf-link");
      const row = el("div", undefined, "row"); row.append(el("span", "or", "muted"), sel, link); box.append(row);
    }
    return box;
  }

  async function badge() {
    const b = $("tab-inbox"); if (!b) return;
    try { const open = (await requests()).filter(r => mine(r) && r.status !== "closed").length; b.querySelector(".wf-count").textContent = open ? ` (${open})` : ""; } catch { /* service not reachable: leave the label as it is */ }
  }

  window.PMIShell?.on((type, v) => { if (type === "view" && v === "inbox") { disposeInbox(); $("inbox-root").replaceChildren(el("p", "Loading assigned requests…", "muted")); renderInbox(); } else if (type === "view") { I.epoch++; disposeInbox(); } });

  window.PMIRequests = { RIBA, STATUS, IMPACT, stageImpact, deadlineConflict, factsFromSummary, stageName, when, el, btn, actor, api, requests, revision, projectPicker, showRevisions, targetSet, targetText, card, compare, renderInbox, badge };
})();
