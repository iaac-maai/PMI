/* Client workspace: the actual registered IFC revisions in 3D, change requests and their status, and the revised proposal.
   Also owns the demonstration role switch and the role-specific navigation.
   DEMONSTRATION VIEW: the role is self-declared and not secure. No invented dates, costs, percentages or environmental figures. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const W = () => window.PMIRequests;
  const el = (...a) => W().el(...a), btn = (...a) => W().btn(...a);
  const V = () => window.PMIViewer3D;
  const C = { mode: "revised", step: 0, timer: null, viewers: [], epoch: 0, loading: false, pair: null, kind: "whole_model", storey: "", gid: "", revision: "", token: null, confirm: "", draft: { description: "", rationale: "" } };
  const STAGE = { completed: ["✓ Completed", "done"], in_progress: ["● In progress", "now"], not_started: ["○ Not started", "todo"], on_hold: ["⏸ On hold", "hold"], awaiting_review: ["◐ Awaiting review", "review"], not_applicable: ["– Not applicable", "na"] };
  const snap = () => window.PMIConstruct?.snapshot?.() || { models: {} };

  /* ---- role switch and role navigation --------------------------------------------------------------------------------------------- */
  const NAV = { professional: ["model", "eng", "construct", "life", "mem", "ai", "decide", "inbox"], project_manager: ["pm", "model", "construct", "life", "mem", "decide"], client: ["client", "decide"] };
  const HOME = { professional: "model", project_manager: "pm", client: "client" };
  function ensureRoleSwitch() {
    if ($("role-switch")) return;
    const ctx = $("context"); if (!ctx) return;
    const lab = document.createElement("label"); lab.className = "field"; const cap = document.createElement("span"); cap.className = "caps"; cap.textContent = "Demo role"; lab.append(cap);
    const sel = document.createElement("select"); sel.id = "role-switch"; sel.setAttribute("aria-label", "Demonstration role (not secure authentication)");
    for (const [v, t] of [["professional", "Professional"], ["project_manager", "Project manager"], ["client", "Client"]]) sel.append(new Option(t, v));
    sel.value = window.PMIMemory.role(); sel.onchange = () => { window.PMIMemory.setRole(sel.value); apply(true); };
    lab.append(sel); lab.title = "Demonstration of role-based interfaces. Self-declared; this is NOT secure authentication."; ctx.append(lab);
    const tag = document.createElement("span"); tag.className = "chip pending"; tag.textContent = "Demo roles · not secure"; tag.id = "role-tag"; ctx.append(tag);
  }
  function apply(goHome = false) {
    const role = window.PMIMemory.role(), nav = NAV[role] || NAV.professional;
    document.body.dataset.role = role;
    let n = 0;
    document.querySelectorAll("#tabs button").forEach(b => {
      const view = b.dataset.view; b.hidden = !nav.includes(view);
      const num = b.querySelector(".n"); if (num && !b.hidden && view !== "inbox" && view !== "client") num.textContent = role === "client" ? "" : String(++n).padStart(2, "0");
    });
    const current = window.PMIShell.state.view, allowed = nav.includes(current) || (current === "plan" && role === "professional");
    if (goHome || !allowed) window.PMIShell.show(HOME[role] || "model");
    if ($("role-switch")) $("role-switch").value = role;
    if (role === "professional") W()?.badge();
  }

  /* ---- view ------------------------------------------------------------------------------------------------------------------------ */
  function stopPlay() { if (C.timer) clearInterval(C.timer); C.timer = null; const b = $("cl-play"); if (b) { b.textContent = "▶ Play construction build-up"; b.setAttribute("aria-pressed", "false"); } }
  function dispose() { stopPlay(); for (const v of C.viewers) v.dispose(); C.viewers = []; }

  async function render() {
    const my = ++C.epoch; dispose(); C.loading = true;
    const root = $("client-root"); root.replaceChildren();
    root.append(el("div", "Client presentation · a demonstration of a simplified interface. Your role is self-declared and is not secure access control.", "notice info"));
    const loading = el("p", "Loading the project model…", "muted"); loading.id = "cl-loading"; root.append(loading);
    try { await build(root, my, loading); }
    catch (e) { if (my === C.epoch) { loading.remove(); empty(root, e.message); } }
    finally { if (my === C.epoch) C.loading = false; }
  }

  async function build(root, my, loading) {
    await window.PMIMemory.reload();
    const mem = window.PMIMemory.state(), data = mem.data, revs = data?.revisions || [];
    let A = null, B = null, ra = null, rb = null;
    if (revs.length) {
      const ids = revs.map(r => r.revision_id);
      let pair = C.pair && C.pair.every(x => !x || ids.includes(x)) ? C.pair : null;
      if (!pair) pair = [revs[0].revision_id, revs.length > 1 ? revs.at(-1).revision_id : null];
      if (!await W().showRevisions(pair[0], pair[1])) throw new Error("The registered revisions could not be loaded.");
      if (my !== C.epoch) return;
      ra = W().revision(pair[0]); rb = pair[1] && pair[1] !== pair[0] ? W().revision(pair[1]) : null;
    } else {
      const res = await window.PMIMemory.ensureModels();
      if (my !== C.epoch) return;
      if (!res.ok) { loading.remove(); return empty(root, res.reason); }
    }
    const s = snap(); A = s.models.original; B = s.models.revised || null;
    loading.remove();
    if (!A) return empty(root, "no-project");
    if (!B && C.mode !== "revised") C.mode = "revised";
    const R = B || A;
    if (data) root.append(W().projectPicker(() => { C.pair = null; C.confirm = ""; render(); }));
    const head = el("div", undefined, "cl-head");
    head.append(el("h2", data?.project?.name || R.gen.model.name.replace(/\.ifc$/i, "")),
      el("span", B ? `Comparing ${ra ? ra.revision_id + " · " + ra.filename : "the original design"} with ${rb ? rb.revision_id + " · " + rb.filename : "the revised design"}` : `Single design version loaded${ra ? " · " + ra.revision_id + " · " + ra.filename : ""}`, "muted"));
    root.append(head);

    /* 3D */
    const stage = el("section", undefined, "cl-stage"); root.append(stage);
    const bar = el("div", undefined, "cl-modes"); bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Model shown");
    const modes = B ? [["original", "Original design"], ["revised", "Revised design"], ["changes", "What changed"], ["both", "Side by side"]] : [["revised", "Design"]];
    for (const [k, t] of modes) { const x = btn(t, () => { C.mode = k; C.step = 0; stopPlay(); render(); }, "btn"); x.dataset.mode = k; x.setAttribute("aria-pressed", String(C.mode === k)); bar.append(x); }
    const fit = btn("Fit model", () => C.viewers.forEach(v => v.fit()), "btn quiet"); fit.id = "cl-fit"; bar.append(fit);
    stage.append(bar);
    const grid = el("div", undefined, C.mode === "both" ? "cl-views two" : "cl-views"); stage.append(grid);
    const mk = (m, label, diff, side) => {
      const box = el("div", undefined, "cl-viewer"); box.append(el("span", label, "cl-label")); const host = el("div", undefined, "cl-host"); box.append(host); grid.append(box);
      const v = V().create(host, { onPick: gid => pick(gid, side) }); C.viewers.push(v); return { v, m, diff, side };
    };
    const df = B ? V().diffModels(A, B) : null;
    const views = C.mode === "both" ? [mk(A, "Original", df?.baseline, "a"), mk(B, "Revised (changes highlighted)", df?.revised, "b")]
      : C.mode === "original" ? [mk(A, "Original design", null, "a")] : C.mode === "changes" ? [mk(R, "Revised design · changes highlighted", df.revised, "b")] : [mk(R, B ? "Revised design" : "Design", null, B ? "b" : "a")];
    const modelFor = side => (side === "a" ? A : B);
    const revisionOf = side => (side === "a" ? ra : rb);
    const shownSide = C.mode === "original" || !B ? "a" : "b";
    if (!C.revision || ![ra?.revision_id, rb?.revision_id].includes(C.revision)) C.revision = revisionOf(shownSide)?.revision_id || ra?.revision_id || "";
    const paint = async () => {
      for (const x of views) {
        const set = C.step ? null : W().targetSet(x.m, C.kind, C.storey, C.gid);
        const mode = x.diff ? { kind: "diff", diff: x.diff } : C.step > 0 ? { kind: "sequence", step: C.step } : { kind: "complete", step: 0 };
        await x.v.setMode({ ...mode, highlight: set && set.size ? set : null, selected: C.kind === "element" && !C.step ? C.gid : null });
      }
    };
    for (const x of views) await x.v.setModel(x.m);
    if (my !== C.epoch) return; await paint();

    /* construction build-up (illustrative order of the generated sequence; untimed) */
    const ctl = el("div", undefined, "cl-controls"); ctl.setAttribute("role", "group"); ctl.setAttribute("aria-label", "Construction build-up");
    const N = Math.max(...views.map(x => x.m.N), 0);
    const set = k => { C.step = Math.max(0, Math.min(N, k)); views.forEach(x => { x.diff = null; }); paint(); $("cl-step").textContent = C.step ? `Build-up step ${C.step} of ${N}` : "Complete building"; $("cl-scrub").value = C.step; };
    const add = (id, t, fn) => { const x = btn(t, fn); x.id = id; ctl.append(x); return x; };
    add("cl-play", "▶ Play construction build-up", () => { if (C.timer) return stopPlay(); if (C.step >= N) C.step = 0; $("cl-play").textContent = "⏸ Pause"; $("cl-play").setAttribute("aria-pressed", "true"); C.timer = setInterval(() => { if (C.step >= N) return stopPlay(); set(C.step + 1); }, 900); });
    add("cl-restart", "⏮ Restart", () => { stopPlay(); set(0); });
    add("cl-prev", "◀ Step", () => { stopPlay(); set(C.step - 1); }); add("cl-next", "Step ▶", () => { stopPlay(); set(C.step + 1); });
    const sc = el("input"); sc.type = "range"; sc.id = "cl-scrub"; sc.min = 0; sc.max = N; sc.value = 0; sc.setAttribute("aria-label", "Construction build-up position"); sc.oninput = () => { stopPlay(); set(+sc.value); }; ctl.append(sc);
    const st = el("span", "Complete building", "mono"); st.id = "cl-step"; ctl.append(st);
    add("cl-showchanges", "Show changes again", () => { stopPlay(); C.step = 0; render(); }).hidden = !B;
    stage.append(ctl, el("p", "The build-up shows the generated order of construction, not elapsed time. No programme dates are implied.", "muted"));

    function pick(gid, side) {
      const m = modelFor(side); if (!m?.el[gid]) return;
      C.kind = "element"; C.gid = gid; C.storey = m.el[gid].storey_name || ""; C.revision = revisionOf(side)?.revision_id || C.revision;
      fillTargets(); paint();
    }

    /* change request */
    const body = el("div", undefined, "cl-body"); root.append(body);
    const left = el("div"), right = el("div"); body.append(left, right);
    left.append(el("h3", "Request a change"));
    const form = el("div", undefined, "cl-request"); form.id = "cl-request"; left.append(form);
    let fillTargets = () => {};
    if (!data || !ra) {
      form.append(el("p", "A change request must be bound to a registered design version. Ask the project team to register the project and its IFC revision.", "notice info"));
    } else {
      const rv = el("select"); rv.id = "cr-revision"; for (const r of [ra, rb].filter(Boolean)) rv.append(new Option(`${r.revision_id} · ${r.filename}`, r.revision_id)); rv.value = C.revision;
      const kind = el("select"); kind.id = "cr-kind"; for (const [v, t] of [["whole_model", "The whole design"], ["storey", "A storey"], ["element", "One element"]]) kind.append(new Option(t, v));
      const storey = el("select"); storey.id = "cr-storey"; storey.setAttribute("aria-label", "Storey");
      const element = el("select"); element.id = "cr-element"; element.setAttribute("aria-label", "Element");
      const model = () => (rb && rv.value === rb.revision_id ? B : A);
      fillTargets = () => {
        rv.value = C.revision; kind.value = C.kind;
        const m = model(), storeys = V().storeyOrder(m);
        storey.replaceChildren(...storeys.map(x => new Option(x, x))); if (!storeys.includes(C.storey)) C.storey = storeys[0] || ""; storey.value = C.storey;
        const inStorey = m.gen.elements.filter(e => e.storey_name === C.storey);
        element.replaceChildren(...inStorey.map(e => new Option(`${e.short_id} · ${e.ifc_class.replace(/^Ifc/, "")}`, e.global_id)));
        if (!inStorey.some(e => e.global_id === C.gid)) C.gid = inStorey[0]?.global_id || ""; element.value = C.gid;
        storey.hidden = C.kind === "whole_model"; element.hidden = C.kind !== "element";
      };
      rv.onchange = () => { C.revision = rv.value; C.gid = ""; fillTargets(); paint(); };
      kind.onchange = () => { C.kind = kind.value; fillTargets(); paint(); };
      storey.onchange = () => { C.storey = storey.value; C.gid = ""; fillTargets(); paint(); };
      element.onchange = () => { C.gid = element.value; paint(); };
      const what = el("textarea"); what.id = "cr-description"; what.rows = 2; what.placeholder = "What would you like changed? (required)"; what.value = C.draft.description; what.oninput = () => { C.draft.description = what.value; };
      const why = el("textarea"); why.id = "cr-rationale"; why.rows = 2; why.placeholder = "Why? (required)"; why.value = C.draft.rationale; why.oninput = () => { C.draft.rationale = why.value; };
      const msg = el("p", "", "wf-msg"); msg.id = "cr-status"; msg.setAttribute("role", "status");
      const go = btn("Submit change request", async () => {
        go.disabled = true; msg.textContent = ""; C.confirm = ""; C.token ||= crypto.randomUUID();
        const request = { revision_id: C.revision, target_kind: C.kind, description: what.value, rationale: why.value, actor: W().actor(), client_token: C.token };
        if (C.kind === "storey") request.storey_name = C.storey;
        if (C.kind === "element") request.element_gid = C.gid;
        try {
          const created = await W().api("POST", `/projects/${mem.project}/change-requests`, request);
          C.token = null; C.draft = { description: "", rationale: "" };
          C.confirm = `Your request ${created.request_id} was submitted and saved. Status: ${W().STATUS[created.status]}.`;
          await render();
          $("cr-confirm")?.scrollIntoView({ block: "center" });
        } catch (e) { msg.textContent = e.message; msg.classList.add("error"); go.disabled = false; }
      }, "btn primary"); go.id = "cr-submit";
      const lab = (t, c) => { const l = el("label", t, "wf-field"); l.append(c); return l; };
      form.append(lab("Design version", rv), lab("What is it about?", kind), storey, element, el("p", "You can also click an element in the 3D view to select it.", "muted"), lab("Requested change", what), lab("Reason", why), go, msg);
      fillTargets();
    }
    if (C.confirm) { const box = el("div", C.confirm, "wf-confirm"); box.id = "cr-confirm"; box.setAttribute("role", "status"); left.append(box); }

    /* requests and their status */
    left.append(el("h3", "Your requests"));
    const list = el("div"); list.id = "cl-requests"; left.append(list);
    const requests = data ? await W().requests() : [];
    if (my !== C.epoch) return;
    if (!requests.length) list.append(el("p", "No change request has been recorded for this project.", "muted"));
    for (const r of [...requests].reverse()) {
      let extra = null;
      if (r.revised_revision_id) {
        extra = el("div", undefined, "wf-proposal");
        const view = btn(`Review the revised proposal (${r.revision_id} → ${r.revised_revision_id})`, () => { C.pair = [r.revision_id, r.revised_revision_id]; C.mode = "changes"; C.kind = "whole_model"; render(); window.scrollTo(0, 0); $("view-client").scrollTop = 0; }, "btn primary wf-review");
        const rr = W().revision(r.revised_revision_id);
        extra.append(view, el("p", `The team describes the revision as: ${rr?.rationale || "no description recorded"}. Check in the 3D view whether it answers your request.`, "muted"));
      }
      list.append(W().card(r, { onDone: async t => { C.confirm = t; await render(); }, extra }));
    }

    /* what changed, readiness, stages */
    right.append(el("h3", "What changed in the design"));
    const ul = el("ul", undefined, "client-list"), storeys = V().storeyOrder(R), added = B ? storeys.filter(x => !V().storeyOrder(A).includes(x)) : [];
    if (!B) ul.append(el("li", `One design version is loaded: ${storeys.length} storey${storeys.length === 1 ? "" : "s"}, ${R.gen.elements.length} building elements.`));
    else if (!df.counts.added && !df.counts.removed && !df.counts.modified) ul.append(el("li", "The two versions are identical in geometry: no design change was found."));
    else {
      ul.append(el("li", added.length ? `The building gains ${added.length} storey${added.length > 1 ? "s" : ""} (${added.join(", ")}).` : "No storeys were added."));
      ul.append(el("li", `${df.counts.added} building element${df.counts.added === 1 ? " was" : "s were"} added, ${df.counts.modified} changed and ${df.counts.removed} removed.`));
      const np = snap().impact?.data?.counts?.new_phases; if (np != null) ul.append(el("li", `Building this change needs ${np} new construction stage${np === 1 ? "" : "s"}.`));
    }
    right.append(ul, el("h3", "Building scope"));
    const by = {}; for (const e of R.gen.elements) by[e.ifc_class.replace(/^Ifc/, "")] = (by[e.ifc_class.replace(/^Ifc/, "")] || 0) + 1;
    const q = el("table", undefined, "cl-table"); const h = el("tr"); ["Element type", "Count"].forEach(x => h.append(el("th", x))); q.append(h);
    for (const [k, n] of Object.entries(by)) { const tr = el("tr"); tr.append(el("td", k), el("td", String(n))); q.append(tr); }
    right.append(el("p", `${storeys.length} storey${storeys.length === 1 ? "" : "s"}: ${storeys.join(", ")}.`), q);

    right.append(el("h3", "What is ready, and what is not"));
    const rd = el("table", undefined, "cl-table");
    for (const [k, v, c] of [["Design geometry", "Available from the IFC model", "chip verified"], ["Construction sequence", "Generated, untimed (order only)", "chip info"], ["Programme and dates", "No computed schedule exists: engineering inputs are pending", "chip pending"], ["Cost", "Not qualified: no cost has been produced for this model", "chip pending"], ["Environmental result", "Not available: no environmental data has been supplied", "chip pending"], ["Engineering approval", "Pending", "chip pending"]]) { const tr = el("tr"); tr.append(el("th", k)); const td = el("td"); td.append(el("span", v, c)); tr.append(td); rd.append(tr); }
    right.append(rd, el("h3", "Project stages"));
    const rail = el("ol", undefined, "cl-rail"); rail.id = "cl-rail"; right.append(rail);
    const lc = data ? await window.PMIMemory.lifecycle().catch(() => null) : null;
    const prog = data ? await W().api("GET", `/projects/${mem.project}/programme`).catch(() => null) : null;
    if (my !== C.epoch) return;
    W().RIBA.forEach((n, i) => { const stt = lc?.declared ? lc.statuses[String(i)] : null, [lab, cls] = stt ? STAGE[stt] : ["Not declared", "na"]; const li = el("li", undefined, `cl-stage-item ${cls}`); if (lc?.focal_stage === i) li.classList.add("focal");
      li.append(el("b", `Stage ${i}`), el("span", n), el("em", (lc?.focal_stage === i ? "▶ Current stage · " : "") + lab)); rail.append(li); });
    right.append(el("p", lc?.declared ? "Stage status is declared by the project manager (demonstration), not measured progress." : "The project manager has not declared the stage status yet.", "muted"));

    right.append(el("h3", "Target dates declared by the project manager"));
    if (prog?.current_baseline) {
      const base = prog.current_baseline.stages, pr = prog.proposals.at(-1), tb = el("table", undefined, "cl-table cl-prog"); tb.id = "cl-programme"; const hr = el("tr"); ["Stage", "Status", "Target", "Proposed change"].forEach(x => hr.append(el("th", x))); tb.append(hr);
      for (let i = 0; i < 8; i++) { const stg = base[String(i)], ps = pr?.stages[String(i)], tr = el("tr"); const sv = lc?.declared ? lc.statuses[String(i)] : null;
        const changed = ps && (ps.planned_start !== stg.planned_start || ps.planned_finish !== stg.planned_finish || ps.open_ended !== stg.open_ended);
        tr.append(el("td", `${i} · ${W().RIBA[i]}`), el("td", (lc?.focal_stage === i ? "▶ Current · " : "") + (sv ? STAGE[sv][0] : "Not declared")), el("td", stg.planned_start || stg.planned_finish || stg.open_ended ? `${stg.planned_start || "—"} → ${stg.open_ended ? "open-ended" : stg.planned_finish || "—"}${stg.deadline_type ? " (" + stg.deadline_type + ")" : ""}` : "Not declared"),
          el("td", changed ? `${ps.planned_start || "—"} → ${ps.open_ended ? "open-ended" : ps.planned_finish || "—"}${pr.adopted ? " (adopted)" : " (proposed, not adopted)"}` : "—")); tb.append(tr); }
      right.append(tb, el("p", (prog.current_baseline.is_demo ? "DEMONSTRATION programme for rehearsal: illustrative dates, not project data. " : "") + "These are planning targets set by the project manager. They are not a computed or approved construction schedule.", "muted"));
      const waiting = prog.proposals.filter(p => !p.adopted);
      if (waiting.length) { const box = el("div", undefined, "cl-attn"); box.id = "cl-attention"; box.append(el("b", "Needs your attention"), el("p", `The project team has proposed revised dates (${waiting.at(-1).changes.length} change${waiting.at(-1).changes.length === 1 ? "" : "s"}). Reason given: ${waiting.at(-1).reason}. Original target dates are kept on record. Nothing changes until the proposal is formally adopted; your decision below records your preference only.`)); right.append(box); }
    } else right.append(el("p", "No target dates have been declared yet. No dates are shown and none are assumed.", "muted"));
    window.PMILifecycle?.setContext(lc, prog);
    const cons = window.PMILifecycle?.consequences?.();
    if (cons && cons.facts && !cons.facts.identical && Object.keys(cons.stages).length) {
      right.append(el("h3", "What this change may mean for each stage"));
      const ul2 = el("ul", undefined, "cl-history"); ul2.id = "cl-consequences";
      for (const [i, r] of Object.entries(cons.stages)) { const sv = lc?.declared ? lc.statuses[i] : null; ul2.append(el("li", `Stage ${i} · ${W().RIBA[i]}${sv ? " (" + STAGE[sv][0].replace(/^\S+\s/, "").toLowerCase() + ")" : ""}: ${r.label}. ${r.text} This is a recommendation, not a confirmed delay.`)); }
      right.append(ul2, el("p", "Completed stages are not reopened automatically.", "muted"));
    }

    right.append(el("h3", "Design versions"));
    const hist = el("ol", undefined, "cl-history"); hist.id = "cl-versions";
    if (revs.length) revs.forEach(r => hist.append(el("li", `${r.revision_id} · ${r.filename} · ${r.submitted_utc.slice(0, 10)} · introduced at ${W().stageName(r.riba_stage)}${r.change_request_id ? " · answers " + r.change_request_id : ""}`)));
    else hist.append(el("li", `${A.gen.model.name}${B ? " → " + B.gen.model.name : ""} (loaded for this session; not registered in Project Memory)`));
    right.append(hist);

    /* scope preference: a separate record from change requests; the allowed values come from the server */
    right.append(el("h3", "Scope decision"), el("p", "Record whether you wish to proceed with the scope change shown. This records your preference only. It does not approve the engineering design or change any engineering status."));
    if (!(data && revs.length)) { right.append(el("p", "Decisions are recorded against a registered project.", "notice info")); return; }
    const sel = el("select"); sel.id = "client-decision"; for (const d of mem.roles.decision_scopes.client_scope) sel.append(new Option(d.replaceAll("_", " "), d));
    const why = el("input"); why.id = "client-why"; why.placeholder = "Your reason (required)";
    const msg = el("p"); msg.id = "client-status"; msg.setAttribute("role", "status");
    const go = btn("Record my decision", async () => { try { await W().api("POST", `/projects/${mem.project}/decisions`, { scope: "client_scope", decision: sel.value, revision_id: (rb || ra).revision_id, rationale: why.value, actor: W().actor() }); msg.textContent = "Your decision was recorded."; } catch (e) { msg.textContent = e.message; } }, "btn"); go.id = "client-record";
    const row = el("div", undefined, "row"); row.append(sel, why, go); right.append(row, msg);
  }

  function empty(root, reason) {
    const box = el("div", undefined, "cl-empty"); box.id = "cl-empty";
    box.append(el("h2", "No project model is loaded yet"), el("p", "The building is shown here as soon as the project team has registered a design in Project Memory, or compared two IFC files. Nothing needs to be uploaded again from this screen."));
    if (reason && reason !== "no-project") box.append(el("p", `Detail: ${reason}`, "muted"));
    const row = el("div", undefined, "row");
    const leave = v => { window.PMIMemory.setRole("professional"); apply(); window.PMIShell.show(v); };
    row.append(btn("Select a project (Project Memory)", () => leave("mem"), "btn primary"), btn("Compare two IFC files (Model Intelligence)", () => leave("model"), "btn primary"), btn("Check again", () => render()));
    box.append(row); root.append(box);
  }

  document.addEventListener("pmi-role-changed", () => { C.confirm = ""; C.pair = null; apply(); });
  document.addEventListener("pmi-memory-opened", () => { if ($("view-client") && !$("view-client").hidden && !C.loading) render(); });
  window.PMIShell.on((t, v) => { if (t === "view" && v === "client") render(); else if (t === "view") { C.epoch++; C.loading = false; dispose(); } });
  /* A clean browser opened directly on #client or #pm starts in that demonstration role. */
  const entry = { "#client": "client", "#pm": "project_manager" }[location.hash];
  window.addEventListener("DOMContentLoaded", () => { ensureRoleSwitch(); if (entry && !sessionStorage.getItem("pmi-demo-role")) { window.PMIMemory.setRole(entry); window.PMIShell.show(HOME[entry]); } apply(); if (window.PMIShell.state.view === "client") render(); });
  ensureRoleSwitch();
  window.PMIClient = { render, apply, state: () => C };
})();
