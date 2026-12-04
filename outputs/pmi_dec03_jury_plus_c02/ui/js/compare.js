/* Construction Intelligence comparison in plain language. Every figure is read from the assessment computed for the selected IFC
   pair (window.PMIImpact.result()); nothing is hardcoded. Raw records stay available by export and in the technical inspector. */
(() => {
  "use strict";
  const el = (t, x, c) => { const e = document.createElement(t); if (x !== undefined && x !== null) e.textContent = x; if (c) e.className = c; return e; };
  const list = v => (Array.isArray(v) ? v : []);
  const cls = c => String(c || "").replace(/^Ifc/, "");
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const CATEGORY = { added: "element added", removed: "element removed", physical_interface: "contact or interface with a neighbour changed", geometry: "geometry changed", placement: "position changed", material: "material changed", quantities: "authored quantities changed", attributes: "attributes changed", classification: "classification changed", type: "type changed", spatial: "storey assignment changed" };
  const STATUS = { NO_IDENTIFIED_IMPACT: "No identified impact within current coverage", DIRECTLY_AFFECTED: "Direct change", INTERFACE_AFFECTED: "Interface-only change", POTENTIALLY_AFFECTED: "Potential downstream impact",
    ENGINEERING_REASSESSMENT_REQUIRED: "Engineering reassessment required", NEW_PHASE: "New construction phase", REMOVED_PHASE: "Removed construction phase", UNRESOLVED: "Unresolved evidence" };
  const KIND = { ADDED_SCOPE: "new work for added elements", REMOVED_SCOPE: "work removed with removed elements", DIRECT_ELEMENT_SEMANTIC: "its own element changed", DIRECT_ELEMENT_GEOMETRY: "its own element's geometry changed",
    INTERFACE_CHANGE: "a contact or joint with a changed element differs", UPSTREAM_REASSESSMENT: "it follows changed work in the proposed sequence", POTENTIAL_DOWNSTREAM: "possible downstream effect", GENERATED_GRAPH_CHANGE: "the generated activity graph itself differs" };
  const words = (map, key) => map[key] || String(key).replaceAll("_", " ").toLowerCase();

  function table(headers, rows, id) {
    const wrap = el("div", undefined, "wf-scroll"), t = el("table", undefined, "wf-table"); if (id) t.id = id;
    const head = el("thead"), h = el("tr"); headers.forEach(x => h.append(el("th", x))); head.append(h); t.append(head);
    const body = el("tbody");
    for (const cells of rows) { const tr = el("tr"); for (const c of cells) { const td = el("td"); if (c instanceof Node) td.append(c); else td.textContent = c ?? "—"; tr.append(td); } body.append(tr); }
    t.append(body); wrap.append(t); return wrap;
  }
  const section = (title, ...kids) => { const s = el("section", undefined, "wf-panel"); s.append(el("h3", title), ...kids); return s; };

  function summarise(generation) {
    const by = {};
    for (const e of generation.elements) by[cls(e.ifc_class)] = (by[cls(e.ifc_class)] || 0) + 1;
    const levels = new Map(generation.elements.map(e => [e.storey_name, 0]));
    for (const e of generation.elements) levels.set(e.storey_name, levels.get(e.storey_name) + 1);
    const volume = generation.elements.reduce((s, e) => s + (e.quantities?.volume_m3_geometry || 0), 0);
    return { by, levels, volume, elements: generation.elements.length, phases: generation.phases.length, activities: generation.activities.length, dependencies: generation.dependencies.edges.length };
  }

  function tree(summary, items, limit = 12) {
    const d = el("details"); d.append(el("summary", summary));
    const ul = el("ul"); for (const x of items.slice(0, limit)) ul.append(el("li", x));
    if (items.length > limit) ul.append(el("li", `… and ${items.length - limit} more (see the export)`, "muted"));
    d.append(ul); return d;
  }

  function render(models, box) {
    const assessment = window.PMIImpact?.result?.();
    const root = el("div", undefined, "cmp-root"); root.id = "cmp-root"; box.append(root);
    const shas = [models.original?.gen.binding.model_sha256, models.revised?.gen.binding.model_sha256];
    const matches = assessment && assessment.context.baseline_sha256 === shas[0] && assessment.context.revised_sha256 === shas[1];
    if (!models.revised) { root.append(el("p", "Load an original and a revised IFC to compare their construction intelligence.", "muted")); return; }
    if (!matches) {
      const go = el("button", "Run the revision comparison for this pair", "btn primary"); go.type = "button"; go.id = "cmp-run";
      const status = el("p", "", "muted"); status.setAttribute("role", "status");
      go.onclick = async () => { go.disabled = true; status.textContent = "Tracing revision impacts for the loaded pair…"; try { await window.PMIImpact.assessFiles(window.PMIConstruct.files(), shas); window.PMIConstruct.openCompare(); } catch (e) { status.textContent = e.message; go.disabled = false; } };
      root.append(el("p", "No impact assessment exists for the loaded pair yet.", "muted"), go, status); return;
    }
    const data = assessment.data, a = data.generations.baseline.generation, b = data.generations.revised.generation;
    const sa = summarise(a), sb = summarise(b), gc = data.graph_changes, counts = data.counts || {}, acc = data.activity_accounting || {};
    const names = [a.model.name, b.model.name];
    const elA = new Map(a.elements.map(e => [e.global_id, e])), elB = new Map(b.elements.map(e => [e.global_id, e]));
    const label = id => { const e = elB.get(id) || elA.get(id); return e ? `${e.name || e.short_id} · ${cls(e.ifc_class)} · ${e.storey_name}` : id; };
    const changes = list(data.architectural_changes);
    const added = changes.filter(c => c.source_status === "added"), removed = changes.filter(c => c.source_status === "removed");
    const interfaceOnly = changes.filter(c => !["added", "removed"].includes(c.source_status) && c.categories.every(x => x === "physical_interface"));
    const modified = changes.filter(c => !["added", "removed"].includes(c.source_status) && !interfaceOnly.includes(c));
    const unchanged = [...elB.keys()].filter(id => elA.has(id) && !changes.some(c => c.element_id === id)).length;

    const head = el("div", undefined, "cmp-head");
    head.append(el("h2", `${names[0]} → ${names[1]}`), el("span", `Original sha256 ${shas[0].slice(0, 12)}… · Revised sha256 ${shas[1].slice(0, 12)}…`, "mono muted"),
      el("p", "Untimed assessment of a proposed construction graph. It is not an engineering approval and gives no duration, delay or cost.", "muted"));
    const exp = el("button", "Export raw records (JSON)", "btn quiet"); exp.type = "button"; exp.id = "cmp-export";
    exp.onclick = () => { const url = URL.createObjectURL(new Blob([JSON.stringify(assessment, null, 1)], { type: "application/json" })); const x = el("a"); x.href = url; x.download = "pmi_comparison_records.json"; x.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); };
    head.append(exp); root.append(head);

    const lead = data.identical_bytes ? "The two files are identical byte for byte: there is no architectural change and no new construction impact. The standing limitations below existed already."
      : !changes.length ? "No element-level change was identified between the two files within the current coverage."
        : `${plural(added.length, "element")} added, ${plural(removed.length, "element")} removed, ${plural(modified.length, "element")} modified and ${plural(interfaceOnly.length, "element")} with an interface-only change. ${plural(counts.unique_affected_activities || 0, "unique construction activity")} affected.`;
    const p = el("p", lead.replace("activity" + "s", "activities"), "cmp-lead"); p.id = "cmp-lead"; root.append(p);

    const delta = (x, y) => (y - x > 0 ? `+${y - x}` : String(y - x));
    root.append(section("Original and revised building", table(["", "Original", "Revised", "Change"], [
      ["Building elements", sa.elements, sb.elements, delta(sa.elements, sb.elements)], ["Storeys with elements", sa.levels.size, sb.levels.size, delta(sa.levels.size, sb.levels.size)],
      ["Geometry volume (preview, m³)", sa.volume.toFixed(2), sb.volume.toFixed(2), (sb.volume - sa.volume >= 0 ? "+" : "") + (sb.volume - sa.volume).toFixed(2)],
      ["Construction phases", sa.phases, sb.phases, delta(sa.phases, sb.phases)], ["Activities", sa.activities, sb.activities, delta(sa.activities, sb.activities)], ["Dependencies", sa.dependencies, sb.dependencies, delta(sa.dependencies, sb.dependencies)]], "cmp-summary"),
      table(["Storey", "Elements (original)", "Elements (revised)"], [...new Set([...sa.levels.keys(), ...sb.levels.keys()])].map(n => [n, sa.levels.get(n) ?? "not present", sb.levels.get(n) ?? "not present"]), "cmp-storeys"),
      table(["Element type", "Original", "Revised"], [...new Set([...Object.keys(sa.by), ...Object.keys(sb.by)])].sort().map(k => [k, sa.by[k] || 0, sb.by[k] || 0]))));

    const why = c => c.categories.map(x => words(CATEGORY, x)).join("; ");
    const rowsFor = items => items.map(c => `${label(c.element_id)} — ${why(c)}`);
    root.append(section("Elements",
      table(["Added", "Removed", "Modified", "Interface-only", "Unchanged"], [[added.length, removed.length, modified.length, interfaceOnly.length, unchanged]], "cmp-elements"),
      el("p", "Direct changes alter the element itself. Interface-only means the element is the same but its contact with a changed neighbour differs.", "muted"),
      ...[["Added elements", added], ["Removed elements", removed], ["Direct changes (modified)", modified], ["Interface-only changes", interfaceOnly]].filter(x => x[1].length).map(([t, items]) => tree(`${t} (${items.length})`, rowsFor(items), 25))));

    const q = list(data.element_quantity_comparison).filter(x => x.absolute_change);
    root.append(section("Geometry and quantity differences",
      q.length ? table(["Element", "Quantity", "Original", "Revised", "Change"], q.slice(0, 30).map(x => [label(x.element_id), x.quantity.replaceAll("_", " "), `${x.before.value} ${x.before.unit}`, `${x.after.value} ${x.after.unit}`, `${x.absolute_change > 0 ? "+" : ""}${+x.absolute_change.toFixed(4)}`]), "cmp-quantities")
        : el("p", "No volume difference among elements present in both files. Added and removed elements are counted above.", "muted")));

    const phaseName = new Map([...a.phases, ...b.phases].map(x => [x.id, x.name]));
    const graph = ["phases", "work_packages", "activities", "dependencies", "interfaces"].map(k => [{ phases: "Construction phases", work_packages: "Work packages", activities: "Activities", dependencies: "Dependency relationships", interfaces: "Physical interfaces" }[k], list(gc[k]?.added).length, list(gc[k]?.removed).length, list(gc[k]?.modified).length]);
    const named = (k, side) => list(gc[k]?.[side]).map(x => x.name || x.after?.name || x.before?.name || x.code || x.id);
    root.append(section("Construction phases, work packages and dependencies", table(["", "Added", "Removed", "Changed"], graph, "cmp-graph"),
      ...[["New phases", named("phases", "added")], ["Removed phases", named("phases", "removed")], ["Changed phases", named("phases", "modified")], ["New work packages", named("work_packages", "added")], ["Removed work packages", named("work_packages", "removed")], ["Changed work packages", named("work_packages", "modified")]].filter(x => x[1].length).map(([t, items]) => tree(`${t} (${items.length})`, items))));

    const kinds = Object.entries(acc.by_primary_kind || {});
    const activity = section("Affected activities",
      table(["Unique affected activities", "Attribution records (reasons)"], [[counts.unique_affected_activities ?? 0, counts.attribution_records ?? 0]], "cmp-activities"),
      el("p", "An activity is counted once. An attribution record is one reason an activity is affected, so there are usually many more records than activities.", "muted"));
    if (kinds.length) activity.append(table(["Main reason", "Unique activities"], kinds.map(([k, v]) => [words(KIND, k), v])));
    root.append(activity);

    const mitigation = list(data.mitigation);
    const affected = list(data.phases).filter(x => x.status !== "NO_IDENTIFIED_IMPACT" || x.affected_activity_ids?.length);
    const phaseRows = affected.map(x => {
      const reasons = Object.entries(x.affected_activities_by_kind || {}).map(([k, v]) => `${Array.isArray(v) ? v.length : v} activities because ${words(KIND, k)}`);
      const kindsOnly = !reasons.length ? list(x.impact_kinds).map(k => words(KIND, k)) : reasons;
      const touched = list(x.element_ids).filter(id => changes.some(c => c.element_id === id));
      const explain = `${kindsOnly.join("; ") || "listed by the impact engine"}${touched.length ? `. Changed elements in this phase: ${touched.slice(0, 3).map(label).join(" | ")}${touched.length > 3 ? ` and ${touched.length - 3} more` : ""}` : ""}.`;
      return [x.name || phaseName.get(x.id), list(x.statuses).length ? x.statuses.map(s => words(STATUS, s)).join(", ") : words(STATUS, x.status), x.affected_activity_ids?.length ?? 0, explain];
    });
    root.append(section("Why each phase is affected", phaseRows.length ? table(["Phase", "Classification", "Unique activities", "Plain-language reason"], phaseRows, "cmp-phases") : el("p", "No phase has an identified impact within current coverage.", "muted"),
      el("p", "A phase not listed has no identified impact within current coverage. That is not proof it is unaffected.", "muted")));

    const unresolved = [];
    for (const [side, cov] of Object.entries(data.readiness?.coverage || {})) for (const issue of cov.issues || []) unresolved.push(`${side === "baseline" ? "Original" : "Revised"}: ${issue}`);
    if (counts.unresolved) unresolved.unshift(`${counts.unresolved} attribution record(s) are unresolved.`);
    if (list(data.generations.revised.generation.unresolved_relationships).length) unresolved.push(`${data.generations.revised.generation.unresolved_relationships.length} contact relationships in the revised model have no verified support direction, so they create no ordering.`);
    const missing = [...new Set(mitigation.flatMap(m => m.missing_inputs || []))];
    if (missing.length) unresolved.push(`Engineering inputs not supplied: ${missing.map(m => m.replaceAll("_", " ")).join(", ")}.`);
    const ul = el("ul"); ul.id = "cmp-unresolved"; for (const u of unresolved) ul.append(el("li", u));
    root.append(section("Unresolved evidence", unresolved.length ? ul : el("p", "None reported by the engine.", "muted")));

    const actions = new Map();
    for (const m of mitigation) { const k = `${m.discipline}|${m.review_action}`; actions.set(k, (actions.get(k) || 0) + 1); }
    root.append(section("Recommended review actions", actions.size ? table(["Discipline", "Action", "Records", "Approval"], [...actions].map(([k, n]) => [...k.split("|"), n, "Pending"]), "cmp-actions") : el("p", "No review action is raised for this pair.", "muted")));

    const tech = el("details", undefined, "wf-tech"); tech.id = "cmp-technical"; tech.append(el("summary", "Technical evidence (for developers and engineers)"));
    tech.append(table(["Field", "Value"], [["Rule version", data.rule_version], ["Qualification", data.qualification_status], ["Graph source", data.graph_source], ["Assessment id", assessment.context.assessment_id]]));
    const pick = el("select"); pick.setAttribute("aria-label", "Raw record section"); for (const k of Object.keys(data).filter(k => !["generations", "impacts", "mitigation", "source_records"].includes(k))) pick.append(new Option(k, k));
    const pre = el("pre", "", "wf-pre"); const show = () => { pre.textContent = (JSON.stringify(data[pick.value], null, 1) || "").slice(0, 20000); }; pick.onchange = show;
    tech.ontoggle = () => { if (tech.open) show(); };
    tech.append(pick, pre); root.append(tech);
  }

  window.PMICompare = { render };
})();
