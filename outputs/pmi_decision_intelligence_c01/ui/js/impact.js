/* Isolated impact workspace. The service supplies the classification and every evidence path. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const workspace = crypto.randomUUID();
  const P = window.PMI;
  const construct = window.PMIConstruct;
  const palette = { direct: "#EF382D", interface: "#173CCB", potential: "#FFC6BF", none: "#C8D6FF", unresolved: "#8B74A5" };
  const labels = { direct: "Direct element change", interface: "Interface change only", potential: "Potential impact or reassessment", none: "No identified impact within current coverage", unresolved: "Unresolved evidence" };
  const KIND_TEXT = {
    DIRECT_ELEMENT_GEOMETRY: "Changed element geometry, dimensions or quantity",
    DIRECT_ELEMENT_SEMANTIC: "Changed construction-relevant property, role or storey assignment",
    INTERFACE_CHANGE: "Changed contact between elements (the elements themselves are unchanged). Geometric contact is not confirmed structural support",
    GENERATED_GRAPH_CHANGE: "Generated activities or dependencies differ between revisions",
    ADDED_SCOPE: "Added construction scope", REMOVED_SCOPE: "Removed construction scope",
    UPSTREAM_REASSESSMENT: "Upstream engineering reassessment through support, joint or retention relations",
    POTENTIAL_DOWNSTREAM: "Potential downstream consequence through support, joint or temporary-works edges",
    UNRESOLVED_EVIDENCE: "Comparison or identity evidence is unresolved"
  };
  const statuses = {
    DIRECTLY_AFFECTED: ["direct", "Direct"], POTENTIALLY_AFFECTED_DOWNSTREAM: ["potential", "Downstream"],
    ENGINEERING_REASSESSMENT_REQUIRED: ["potential", "Reassess"], NEW_PHASE: ["direct", "New"],
    REMOVED_PHASE: ["direct", "Removed"], INTERFACE_CHANGE_AFFECTED: ["interface", "Interface"],
    NO_IDENTIFIED_IMPACT: ["none", "No identified impact"], UNRESOLVED: ["unresolved", "Unresolved"]
  };
  let epoch = 0;
  let source = null;
  let controller = null;
  let result = null;
  let phaseFilter = "all";
  let overlay = null;

  const label = value => String(value ?? "").replaceAll("_", " ").toLowerCase();
  const list = value => Array.isArray(value) ? value : [];
  const text = value => typeof value === "string" ? value : JSON.stringify(value) ?? "Unavailable";
  const node = (tag, content, cls) => {
    const element = document.createElement(tag);
    if (content !== undefined) element.textContent = content;
    if (cls) element.className = cls;
    return element;
  };
  function button(content, action, cls = "btn") {
    const control = node("button", content, cls);
    control.type = "button";
    control.addEventListener("click", action);
    return control;
  }
  const requestHeaders = () => ({ "X-PMI-Workspace": workspace, "X-PMI-Upload-Sequence": String(epoch) });
  const phases = () => list(result?.data.phases);
  const records = () => list(result?.data.impacts);
  const phaseId = (row, revision) => revision === "baseline" ? row.baseline_phase_id : row.revised_phase_id;
  const phaseGeometry = (row, revision) => row?.geometry_by_revision?.[revision] || row;

  function clear() {
    epoch++;
    controller?.abort();
    controller = null;
    source = result = overlay = null;
    phaseFilter = "all";
    $("mi-impact").hidden = $("mi-impact-open").hidden = true;
    $("mi-impact-analyze").disabled = false;
    $("mi-generate").textContent = "Generate construction phases →";
    construct.clearImpact();
  }

  function use(comparison, files) {
    source = { files, pair: [comparison.original.sha256, comparison.revised.sha256] };
    $("mi-impact").hidden = false;
    analyze();
  }

  function upload(files) {
    if (!files) return { headers: { "Content-Type": "application/json" }, body: JSON.stringify({ registered: "s4" }) };
    const [original, revised] = files;
    const prefix = new DataView(new ArrayBuffer(4));
    prefix.setUint32(0, original.size);
    return {
      headers: { "Content-Type": "application/octet-stream", "X-Original-Name": encodeURIComponent(original.name), "X-Revised-Name": encodeURIComponent(revised.name) },
      body: new Blob([prefix.buffer, original, revised])
    };
  }

  async function analyze() {
    if (!source || controller) return;
    const request = new AbortController();
    const current = source;
    const currentEpoch = epoch;
    controller = request;
    const status = $("mi-impact-status");
    const retry = $("mi-impact-analyze");
    retry.disabled = true;
    $("mi-generate").disabled = true;
    $("mi-impact-open").hidden = true;
    status.textContent = "Generating both construction graphs and tracing revision impacts…";
    try {
      const { headers, body } = upload(current.files);
      const authoredHeaders = { ...headers, ...requestHeaders() };
      let reply;
      for (let attempt = 0; attempt < 4; attempt++) {
        reply = await fetch("/api/v1/impact/assess", { method: "POST", headers: authoredHeaders, body, signal: request.signal });
        if (reply.status !== 429 || request.signal.aborted) break;
        await new Promise(resolve => setTimeout(resolve, 200 * (attempt + 1)));
      }
      const assessment = await reply.json().catch(() => ({}));
      if (epoch !== currentEpoch || source !== current || controller !== request) return;
      if (!reply.ok) throw new Error(assessment.error || `Service answered ${reply.status}.`);
      const { context, data } = assessment;
      if (context?.workspace_id !== workspace || !context.assessment_id || !data?.generations ||
          context.baseline_sha256 !== current.pair[0] || context.revised_sha256 !== current.pair[1] ||
          data.generations.baseline?.generation?.binding?.model_sha256 !== current.pair[0] ||
          data.generations.revised?.generation?.binding?.model_sha256 !== current.pair[1]) {
        throw new Error("The result does not match the current workspace and two revision fingerprints.");
      }
      result = assessment;
      overlay = indexOverlay();
      if (await construct.adopt(assessment) === false) throw new Error("Construction Intelligence is processing another request. Retry when it is ready.");
      if (epoch !== currentEpoch || source !== current || controller !== request) return;
      $("mi-impact-open").hidden = false;
      $("mi-generate").textContent = "Open construction impact →";
      const [direct, potential, unresolved, iface] = countStates();
      const unique = result.data.counts?.unique_affected_activities;
      status.textContent = `${direct} direct · ${iface} interface-only · ${potential} potential or review · ${unresolved} unresolved phase(s)` +
        `${unique === undefined ? "" : ` · ${unique} unique affected activities`}. Untimed impact assessment.`;
      updateContext(current);
    } catch (error) {
      if (epoch !== currentEpoch || controller !== request || error.name === "AbortError") return;
      result = overlay = null;
      construct.clearImpact();
      $("mi-generate").textContent = "Generate construction phases →";
      status.textContent = `Construction impact unavailable. The architectural comparison is still available. ${error.message}`;
    } finally {
      if (controller === request) { controller = null; retry.disabled = false; $("mi-generate").disabled = false; }
    }
  }

  function countStates() {
    let direct = 0, potential = 0, unresolved = 0, iface = 0;
    for (const phase of phases()) {
      const state = list(phase.statuses).length ? phase.statuses : [phase.status];
      if (state.some(s => statuses[s]?.[0] === "direct")) direct++;
      if (state.includes("INTERFACE_CHANGE_AFFECTED") && !state.some(x => statuses[x]?.[0] === "direct")) iface++;
      if (state.some(s => statuses[s]?.[0] === "potential")) potential++;
      if (state.includes("UNRESOLVED")) unresolved++;
    }
    return [direct, potential, unresolved, iface];
  }

  function phaseStatus(row) {
    return statuses[row.status || row.primary_status] || statuses[list(row.statuses)[0]] || statuses.UNRESOLVED;
  }

  function markPhase(control, revision, id) {
    const phase = overlay?.[revision].phases.get(id);
    if (!phase) return;
    const [state, caption] = phaseStatus(phase);
    control.classList.add("impact-mark");
    control.dataset.impact = state;
    control.append(node("span", caption, "impact-badge"));
    if (state !== "unresolved" && list(phase.statuses).includes("UNRESOLVED")) {
      control.classList.add("impact-incomplete");
      control.lastChild.title = "Evidence unresolved";
      control.lastChild.textContent += " · ?";
    }
  }

  function recordState(record) {
    const kind = String(record.classification ?? "").toUpperCase();
    if (kind.includes("UNRESOLVED")) return "unresolved";
    if (kind.startsWith("DIRECT")) return record.impact_kind === "INTERFACE_CHANGE" ? "interface" : "direct";
    return "potential";
  }

  function put(map, id, status) {
    const order = ["none", "unresolved", "potential", "interface", "direct"];
    if (id && order.indexOf(status) > order.indexOf(map.get(id))) map.set(id, status);
  }

  function indexOverlay() {
    const out = {};
    for (const revision of ["baseline", "revised"]) {
      const index = { phases: new Map(), elements: new Map(), activities: new Map(), edges: new Map() };
      for (const row of phases()) {
        if (!phaseId(row, revision)) continue;
        index.phases.set(phaseId(row, revision), row);
        const geometry = phaseGeometry(row, revision);
        for (const id of list(geometry.direct_element_ids)) put(index.elements, id, "direct");
        for (const id of list(geometry.potential_element_ids)) put(index.elements, id, "potential");
      }
      for (const row of records().filter(r => r.revision === revision || !r.revision)) {
        const state = recordState(row);
        for (const id of list(row.activity_ids)) put(index.activities, id, state);
        const elementIds = list(row.element_ids);
        if (state !== "direct") for (const gid of elementIds.length ? elementIds : [row.element_id]) put(index.elements, gid, state);
        for (const edge of list(row.path?.edges)) put(index.edges, typeof edge === "string" ? edge : edge.id || edge.edge_id, state);
      }
      out[revision] = index;
    }
    return out;
  }

  function facts(box, rows) {
    const dl = node("dl", undefined, "impact-facts");
    for (const [heading, value] of rows) {
      if (value === undefined || value === null || (Array.isArray(value) && !value.length)) continue;
      dl.append(node("dt", heading), node("dd", typeof value === "string" ? value : text(value)));
    }
    if (dl.childElementCount) box.append(dl);
  }

  function disclosure(box, title, payload, render = text) {
    if (payload == null || typeof payload === "object" && !Object.keys(payload).length) return;
    const details = node("details", undefined, "impact-block");
    details.append(node("summary", title), node("pre", render(payload)));
    box.append(details);
  }

  const json = x => JSON.stringify(x, null, 2);
  const activityName = (m, id) => m.act[id] ? `${m.act[id].type} · ${m.act[id].name}` : String(id);
  const elementName = (m, id) => m.el[id] ? `${m.el[id].short_id} · ${m.el[id].ifc_class}` : String(id);

  function renderDependency(m, edge, box, select) {
    box.append(node("h3", "Dependency evidence"), node("p", edge.rationale || "No rationale was supplied."));
    const ends = node("div", undefined, "impact-list");
    for (const [dir, id] of [["Predecessor", edge.predecessor], ["Successor", edge.successor]]) {
      ends.append(button(`${dir} · ${activityName(m, id)}`, () => select({ kind: "activity", id }), "act-row"));
    }
    box.append(ends);
    facts(box, [["Edge ID", edge.id], ["Relationship", `${edge.relation} · ${label(edge.kind)}`], ["Qualification", label(edge.status)],
      ["Lag (as recorded)", edge.lag ?? "Unavailable"], ["Rule", edge.rule_id]]);
    disclosure(box, "Source evidence", edge.evidence, json);
  }

  function explain(m, row, select, revision) {
    const source = result.data.source_records?.[row.source_record_id];
    const sameRevision = !row.revision || row.revision === revision;
    const details = node("details", undefined, "impact-block");
    const side = row.revision === "baseline" ? "original" : "revised";
    details.append(node("summary", `${label(row.category)} · ${label(row.classification)} · ${side} graph`));
    if (row.recommended_review_action) details.append(node("p", text(row.recommended_review_action)));
    const trigger = row.source_element_id ? elementName(m, row.source_element_id) : source?.interface_id;
    const consequence = list(row.element_ids).map(id => elementName(m, id)).join(", ");
    facts(details, [["Trigger", trigger], ["Affected element(s)", consequence || undefined], ["Comparison origin", label(source?.origin || row.source_change?.origin)], ["Rule", row.rule_id],
      ["Qualification", label(row.qualification_status)], ["Review discipline", row.discipline], ["Missing evidence", row.missing_evidence]]);
    disclosure(details, "Original and revised evidence", { original: row.before ?? source?.before, revised: row.after ?? source?.after }, json);
    disclosure(details, "Provenance", source?.evidence ?? row.evidence, json);
    disclosure(details, "Engineering provenance", source?.provenance ?? row.engineering_provenance, json);
    if (row.path) {
      const path = node("div", undefined, "impact-list");
      path.append(node("strong", `Dependency path · ${label(row.path.direction)}`));
      const candidates = list(row.path.candidate_edge_ids).length;
      if (candidates || row.path.graph_coverage === "INCOMPLETE") {
        const conditions = [candidates ? `${candidates} candidate edge(s)` : "", row.path.graph_coverage === "INCOMPLETE" ? "incomplete graph coverage" : ""].filter(Boolean);
        path.append(node("p", `Review path · ${conditions.join(" · ")}`, "muted"));
      }
      for (const id of list(row.path.activity_ids)) {
        const activity = button(sameRevision ? activityName(m, id) : id, () => select({ kind: "activity", id }), "act-row");
        activity.disabled = !sameRevision || !m.act[id];
        path.append(activity);
      }
      for (const edge of list(row.path.edges)) {
        const id = typeof edge === "string" ? edge : edge.id || edge.edge_id;
        if (sameRevision && m.gen.dependencies.edges.some(e => e.id === id)) {
          path.append(button(`Inspect edge · ${label(edge.kind || id)}`, () => select({ kind: "dependency", id }), "act-row"));
        } else {
          const provenance = result.data.path_edge_records?.[row.revision]?.[id] || edge;
          disclosure(path, `Edge evidence · ${label(edge.kind || id)}`, provenance, json);
        }
      }
      details.append(path);
    }
    return details;
  }

  async function exportEvidence(control) {
    if (!result) return;
    const active = result;
    const { assessment_id: id, project_id: project, baseline_sha256: a, revised_sha256: b } = active.context;
    control.disabled = true;
    try {
      const query = new URLSearchParams({ a, b, project });
      const response = await fetch(`/api/v1/impact/${encodeURIComponent(id)}/export?${query}`, { cache: "no-store", headers: requestHeaders() });
      if (!response.ok) throw new Error(`Evidence export failed (service ${response.status}).`);
      const payload = await response.blob();
      if (active !== result) return;
      const url = URL.createObjectURL(payload);
      const link = node("a"); link.href = url; link.download = `PMI_construction_impact_${a.slice(0, 8)}_${b.slice(0, 8)}.json`; link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      if (active === result) control.after(node("p", error.message, "error"));
    } finally { control.disabled = false; }
  }

  function quantities(box, data, selectedIds) {
    const items = list(data.quantity_comparison);
    if (items.length) {
      box.append(node("h4", "Original and revised quantities"));
      const table = node("table"), header = node("tr");
      for (const title of ["Quantity", "Original", "Revised", "Change"]) header.append(node("th", title));
      const head = node("thead"), body = node("tbody");
      head.append(header);
      for (const q of items) {
        const row = node("tr");
        for (const value of [`${label(q.key)} (${q.unit})`, P.fmt(q.before, 3), P.fmt(q.after, 3), P.sgn(q.absolute_change, 3)]) row.append(node("td", value));
        row.firstChild.title = `${label(q.classification)} · ${label(q.approval_state)}`;
        body.append(row);
      }
      table.append(head, body);
      box.append(table, node("p", "Registered engineering evidence · all quantities pending approval.", "muted"));
      disclosure(box, "Quantity bases and qualification", items, json);
    }
    const selected = list(data.element_quantity_comparison).filter(q => selectedIds.includes(q.element_id || q.global_id));
    disclosure(box, "Selected element quantity evidence", selected, json);
  }

  function reviews(box, data, selected, revision) {
    const coverage = Object.entries(data.joint_coverage_summary?.[revision] || {});
    if (coverage.length) {
      box.append(node("h4", "Joint-operation coverage"));
      for (const [orientation, row] of coverage) {
        box.append(node("p", `${label(orientation)} · ${row.endpoint_reachable}/${row.declared_bounds} endpoint paths · ${row.interface_specific_chains}/${row.declared_bounds} element-pair chains (no physical interface IDs declared)`));
      }
    }
    disclosure(box, "Interface and joint-operation evidence", data.joint_coverage?.[revision], json);
    const ids = new Set(selected.map(row => row.id));
    const actions = new Map();
    for (const review of list(data.mitigation).filter(row => ids.has(row.impact_id))) {
      const key = `${review.rule_id}/${review.discipline}`;
      if (!actions.has(key)) actions.set(key, review);
    }
    if (actions.size) {
      const details = node("details", undefined, "impact-block");
      details.append(node("summary", `Mitigation review actions · ${actions.size}`));
      for (const row of actions.values()) {
        details.append(node("h4", `${row.rule_id} · ${row.discipline}`), node("p", row.review_action));
        facts(details, [["Approval", row.approval_state], ["Missing inputs", row.missing_inputs]]);
      }
      box.append(details);
    }
  }

  function assessedCategories(box, phase) {
    const categories = new Map();
    for (const [category, assessment] of Object.entries(phase.categories)) {
      if (!categories.has(assessment)) categories.set(assessment, []);
      categories.get(assessment).push(label(category));
    }
    const details = node("details", undefined, "impact-block");
    details.append(node("summary", "Assessed categories"));
    facts(details, [...categories].map(([assessment, values]) => [label(assessment), values.join(", ")]));
    box.append(details);
  }

  function readiness(box, data, revision) {
    const state = data.readiness;
    if (!state) return;
    const coverage = state.coverage?.[revision];
    const bound = state.engineering_evidence_bound?.[revision];
    box.append(node("h4", "Engineering readiness"));
    facts(box, [["Graph coverage", label(coverage?.state)], ["Evidence", bound ? "Registered engineering evidence · pending" : "No registered engineering evidence for this revision"],
      ["Timed scheduling", state.timed_schedule_eligible ? "Eligible" : "Blocked under D13"]]);
    disclosure(box, "Readiness inputs and limits", { coverage, engineering_missing_inputs: state.engineering_missing_input_register?.[revision] }, json);
  }

  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const revisionName = (name, fallback) => (String(name || "").match(/V\d+/i) || [fallback])[0].toUpperCase();

  function updateContext(current) {
    const holder = $("context");
    if (!holder || !result) return;
    const registered = result.context.project_id === "s4";
    const a = registered ? "V1" : revisionName(current?.files?.[0]?.name, "Original");
    const b = registered ? "V2" : revisionName(current?.files?.[1]?.name, "Revised");
    let banner = $("ctx-compare");
    if (!banner) {
      banner = node("span", undefined, "chip info"); banner.id = "ctx-compare";
      banner.setAttribute("aria-label", "Revision comparison in this workspace"); holder.prepend(banner);
    }
    banner.textContent = `Comparison ${a} → ${b}`;
    banner.title = "Global revision context for every workspace. Use Original / Revised in Construction Intelligence to choose which geometry is shown.";
    const picker = $("ctx-rev")?.closest("label");
    if (picker) picker.hidden = !registered;
  }

  function updateBrief(selectedPhase, revision) {
    const brief = $("cn-brief");
    if (!brief) return;
    if (!result) { brief.textContent = ""; return; }
    const { counts } = result.data;
    const [direct, potential, unresolved, iface] = countStates();
    const a = $("ctx-compare")?.textContent.replace("Comparison ", "") || "";
    const parts = [`${a ? a + " · " : ""}viewing ${revision === "baseline" ? "original" : "revised"} geometry`,
      `${direct} direct · ${iface} interface-only · ${potential} reassess/downstream · ${unresolved} unresolved phase(s)`,
      `${counts.unique_affected_activities} unique affected activities (${counts.attribution_records} attribution records)`];
    brief.replaceChildren(node("strong", parts.join("  |  ")));
    if (selectedPhase) {
      const kinds = list(selectedPhase.impact_kinds).map(k => KIND_TEXT[k]).filter(Boolean);
      brief.append(node("span", ` Selected: ${selectedPhase.name} · ${phaseStatus(selectedPhase)[1]}. ${kinds.length ? kinds[0] + "." : "No identified impact within the current dependency coverage."}`));
    }
  }

  function summaryCard(box, data, revision) {
    const [direct, potential, unresolved, iface] = countStates();
    const c = data.counts, acc = data.activity_accounting;
    box.append(node("h3", "What changed"));
    const scope = acc?.unique_affected_activities_by_scope || {};
    const scopeText = Object.entries(scope).map(([k, v]) => `${v} ${label(k)}`).join(" · ");
    facts(box, [
      ["Changed elements", `${acc?.unique_changed_source_elements ?? 0} with direct changes`],
      ["Affected phases", `${direct} direct · ${iface} interface-only · ${potential} reassessment or downstream · ${unresolved} unresolved · ${c.new_phases} new · ${c.removed_phases} removed`],
      ["Unique affected activities", `${c.unique_affected_activities}${scopeText ? ` (${scopeText})` : ""}`],
      ["Attribution records", `${c.attribution_records}. These are reasons, not activities: one activity can have many reasons`]
    ]);
    const actions = node("div", undefined, "impact-actions");
    actions.append(button("Export impact evidence", e => exportEvidence(e.currentTarget)), button("Analyze again", analyze));
    box.append(actions);
    box.append(node("p", "No identified impact means none was found within the current dependency coverage. It is not proof that a phase is unaffected: missing or unresolved relationships can stop propagation.", "muted"));
  }

  function phaseCard(box, m, phase, revision, select) {
    const card = node("section", undefined, "impact-block phase-explain");
    const storeys = list(m.phase?.[phase.id]?.storeys).join(", ");
    card.append(node("h3", phase.name));
    const state = phaseStatus(phase);
    const heading = node("p"); heading.append(node("span", state[1], "impact-badge"), document.createTextNode(` ${storeys ? "Storey " + storeys + " · " : ""}${list(phase.statuses).map(label).join(" · ")}`));
    card.append(heading);
    const kinds = list(phase.impact_kinds);
    const why = node("ul", undefined, "plain");
    const byKind = phase.affected_activities_by_kind || {};
    for (const kind of kinds) why.append(node("li", `${KIND_TEXT[kind] || label(kind)} · ${plural(byKind[kind] || 0, "activity")}`));
    if (!kinds.length) why.append(node("li", "No revision impact was identified for this phase within the current dependency coverage."));
    card.append(node("h4", "Why it is affected"), why);
    const geometry = phaseGeometry(phase, revision);
    const changed = list(geometry.direct_element_ids).filter(id => m.el[id]);
    card.append(node("h4", `Changed elements · ${changed.length}`));
    const elements = node("div", undefined, "impact-list");
    for (const id of changed.slice(0, 6)) elements.append(button(elementName(m, id), () => select({ kind: "element", id })));
    if (changed.length > 6) elements.append(node("span", `+${changed.length - 6} more in the evidence register below`, "muted"));
    if (changed.length) card.append(elements);
    const unique = list(phase.affected_activity_ids).length;
    card.append(node("h4", "Associated activities"), node("p", `${unique} of ${list(phase.activity_ids).length} activities in this phase (unique, revision-scoped). Select a changed element to list them.`));
    const withPath = records().filter(r => r.revision === revision && r.path && list(phase.impact_ids).includes(r.id));
    const edges = new Set(withPath.flatMap(r => list(r.path.edges).map(e => e.id)));
    card.append(node("h4", "Dependency paths"), node("p", withPath.length
      ? `${withPath.length} propagation record(s) over ${edges.size} distinct dependency edge(s). All are rule-derived candidates; graph coverage is ${label(phase.coverage)}.`
      : "No dependency path reaches this phase from a changed element in the current graph. This reflects graph connectivity, not proof of independence."));
    card.append(node("h4", "Engineering uncertainty"), node("p", `Graph coverage: ${label(phase.coverage)}. Contacts are geometric evidence, not confirmed support. Timed consequences are not assessed (D13).`));
    const reviews = new Map();
    for (const review of list(result.data.mitigation).filter(row => list(phase.impact_ids).includes(row.impact_id))) {
      const key = `${review.rule_id}|${review.discipline}`;
      if (!reviews.has(key)) reviews.set(key, review);
    }
    card.append(node("h4", "Recommended review actions"));
    const actions = node("ul", undefined, "plain");
    for (const review of [...reviews.values()].slice(0, 4)) actions.append(node("li", `${review.discipline}: ${review.review_action}`));
    if (!reviews.size) actions.append(node("li", "Confirm the dependency coverage before relying on a no-impact reading."));
    card.append(actions, node("p", "Approvals remain pending. Nothing here is an engineering decision.", "muted"));
    box.append(card);
  }

  function render(m, box, revision, selection, select) {
    if (!result) { box.append(node("p", "Compare two IFC revisions to assess construction impact.")); return; }
    const { data } = result;
    const phase = selection?.kind === "phase" ? overlay[revision].phases.get(selection.id) : null;
    const geometry = phaseGeometry(phase, revision);
    updateContext(source);
    updateBrief(phase, revision);
    if (phase) phaseCard(box, m, phase, revision, select); else summaryCard(box, data, revision);
    if (selection?.kind === "dependency") {
      const edge = m.gen.dependencies.edges.find(e => e.id === selection.id);
      if (edge) renderDependency(m, edge, box, select);
    }
    if (phase) {
      assessedCategories(box, phase);
    } else if (selection?.kind === "element") {
      box.append(node("h4", elementName(m, selection.id)));
      const q = m.el[selection.id]?.quantities;
      if (q) disclosure(box, "Geometry-derived preview quantities", q, json);
    } else if (selection?.kind === "activity") {
      box.append(node("h4", activityName(m, selection.id)));
    }
    const current = records().filter(r => r.revision === revision || !r.revision);
    const candidates = selection?.kind === "phase" || selection?.kind === "element" ? records() : current;
    const selected = candidates.filter(row => {
      if (!selection) return true;
      if (selection.kind === "element") return row.source_element_id === selection.id || row.element_id === selection.id || list(row.element_ids).includes(selection.id);
      if (selection.kind === "activity") return list(row.activity_ids).includes(selection.id) || list(row.path?.activity_ids).includes(selection.id);
      if (selection.kind === "phase") return list(phase?.impact_ids).includes(row.id) || row.revision === revision && list(row.phase_ids).includes(selection.id);
      if (selection.kind === "dependency") return list(row.path?.edges).some(edge => (typeof edge === "string" ? edge : edge.id || edge.edge_id) === selection.id);
      return true;
    }).sort((a, b) => Number(b.revision === revision) - Number(a.revision === revision));
    if (selection && !selected.length) box.append(node("p", "No identified revision impact for this selection. Review coverage and missing evidence below.", "muted"));
    if (selection && selected.length) {
      box.append(node("h4", `Explanations · ${selected.length}`));
      selected.slice(0, 20).forEach((row, i) => { const details = explain(m, row, select, revision); details.open = i === 0; box.append(details); });
      if (selected.length > 20) box.append(node("p", "The JSON export contains every explanation.", "muted"));
      const pathExamples = selected.filter(row => row.path && row.revision === revision);
      if (pathExamples.length) {
        box.append(node("h4", "Dependency impact paths"));
        for (const direction of ["forward", "reverse"]) {
          const sample = pathExamples.find(row => row.path.direction === direction);
          if (sample) box.append(explain(m, sample, select, revision));
        }
      }
    }
    const filter = node("select"); filter.id = "impact-filter"; filter.setAttribute("aria-label", "Filter phase impact");
    for (const [value, caption] of [["all", "All phase classifications"], ...Object.entries(labels)]) filter.append(new Option(caption, value));
    filter.value = phaseFilter;
    filter.addEventListener("change", () => { phaseFilter = filter.value; construct.refreshImpact(); $("impact-filter")?.focus(); });
    const allPhases = node("details", undefined, "impact-block");
    allPhases.append(node("summary", `All phases · ${phases().length} (also shown in the sequence)`), filter);
    box.append(allPhases);
    const rows = node("div", undefined, "impact-list");
    for (const p of phases().filter(p => phaseFilter === "all" || phaseStatus(p)[0] === phaseFilter)) {
      const id = phaseId(p, revision), target = id ? revision : p.revised_phase_id ? "revised" : "baseline";
      const targetId = id || phaseId(p, target);
      if (!targetId) continue;
      const control = button(id ? p.name : `${p.name} · ${target === "baseline" ? "original" : "revised"}`, () => construct.selectPhase(target, targetId), "impact-phase");
      control.setAttribute("aria-pressed", String(Boolean(id && phase === p)));
      markPhase(control, target, targetId);
      rows.append(control);
    }
    allPhases.append(rows);
    const activityIds = [...new Set(selected.filter(row => !row.revision || row.revision === revision).flatMap(row => list(row.activity_ids)))].filter(id => m.act[id]);
    if (activityIds.length) {
      const details = node("details", undefined, "impact-block");
      details.append(node("summary", `Affected activities · ${activityIds.length}`));
      const affected = node("div", undefined, "impact-list");
      for (const id of activityIds) affected.append(button(`${activityName(m, id)} · ${labels[overlay[revision].activities.get(id)] || "Review"}`, () => select({ kind: "activity", id }), "act-row"));
      details.append(affected);
      box.append(details);
    }
    const technical = node("details", undefined, "impact-block");
    technical.append(node("summary", "Technical evidence: quantities, readiness, interfaces, dependencies"));
    quantities(technical, data, selection?.kind === "element" ? [selection.id] : [...list(geometry?.direct_element_ids), ...list(geometry?.potential_element_ids)]);
    readiness(technical, data, revision);
    reviews(technical, data, selected, revision);
    disclosure(technical, "Changed physical interfaces", data.graph_changes?.interfaces, json);
    disclosure(technical, "Changed dependencies", data.graph_changes?.dependencies, json);
    disclosure(technical, "Comparison limitations (not revision impacts)", data.readiness?.comparison_limitations, json);
    disclosure(technical, "Engineering binding change (not a revision impact)", data.readiness?.engineering_binding_change, json);
    box.append(technical);
  }

  $("mi-impact-analyze").addEventListener("click", analyze);
  $("mi-impact-open").addEventListener("click", construct.openImpact);
  P.on((name, value) => { if (name === "loaded" && !value && source) clear(); });
  /** Open an assessment that was stored in project memory (computed earlier, never recomputed here) in the normal construction/impact workspace. */
  async function adoptStored(assessment) {
    epoch++; controller?.abort(); controller = null; source = null;
    result = assessment; overlay = indexOverlay();
    if (await construct.adopt(assessment) === false) { result = overlay = null; throw new Error("Construction Intelligence is processing another request. Retry when it is ready."); }
    $("mi-impact-open").hidden = false;
    return true;
  }
  /** Assess the pair already loaded in Construction Intelligence (used by the comparison view when none exists yet). */
  async function assessFiles(files, pair) {
    if (controller) throw new Error("An assessment is already running.");
    if (!pair?.[0] || !pair?.[1]) throw new Error("Load an original and a revised model first.");
    const registered = !files || files.length < 2;
    source = { files: registered ? null : files, pair }; $("mi-impact").hidden = false;
    await analyze();
    if (!result) throw new Error($("mi-impact-status").textContent || "Construction impact is unavailable.");
  }
  window.PMIImpact = {
    assessFiles, adoptStored, clear, use, requestHeaders, result: () => result, markPhase, render, renderDependency,
    color: state => palette[state] || palette.none,
    stateLabel: state => labels[state] || labels.none,
    legend: Object.entries(palette).map(([state, color]) => [color, labels[state]]),
    elementStates: revision => overlay?.[revision].elements,
    activityState: (revision, id) => overlay?.[revision].activities.get(id),
    edgeState: (revision, id) => overlay?.[revision].edges.get(id)
  };
})();
