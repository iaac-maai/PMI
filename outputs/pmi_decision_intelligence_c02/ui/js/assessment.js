/* Geometry, preliminary and qualified assessment. Every number shown comes from the server; nothing is calculated or filled in here.
   A value that is not calculated is written as such and never drawn as zero. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const W = () => window.PMIRequests, MEM = () => window.PMIMemory;
  const el = (...a) => W().el(...a), btn = (...a) => W().btn(...a);
  const MODELS = ["V1", "V2", "V3"];
  const SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"];  // reference categorical order
  const STATUS = { complete_for_listed_items: "Complete for the listed items", partial: "PARTIAL", not_calculated: "Not calculated" };
  const STATE = { hypothetical: "Hypothetical", source_unqualified: "From source · not qualified", submitted: "Submitted with source", reviewed: "Reviewed · not qualified", qualified: "Qualified" };
  const S = { epoch: 0, mode: "geometry", model: "V1", evidence: null, data: null, library: null, result: null, alternatives: null, axes: ["cost", "time"], surface: "exposed", name: "",
    request: { crews: {}, products: [], areas: "" }, policy: "balanced", weights: { cost: 34, environment: 33, time: 33 }, limits: {}, bc3: null };

  async function api(method, path, body) {
    const headers = { "X-PMI-Demo-Role": MEM().role() };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    const r = await fetch("/api/v1/decision/assessment" + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { const e = new Error(j.error || `Service answered ${r.status}`); e.code = j.code; throw e; }
    return j;
  }

  const num = (v, d = 0) => (v === null || v === undefined ? "Not calculated" : Number(v).toLocaleString("en-GB", { maximumFractionDigits: d, minimumFractionDigits: 0 }));
  const signed = (v, d = 0) => (v === null || v === undefined ? "Not calculated" : `${v > 0 ? "+" : ""}${num(v, d)}`);
  const cls = c => String(c).replace(/^Ifc/, "");
  const section = (id, title, note) => { const s = el("section", undefined, "as-section"); s.id = id; s.append(el("h2", title)); if (note) s.append(el("p", note, "muted")); return s; };
  const table = (head, rows, id, numeric = []) => {
    const t = el("table", undefined, "as-table"); if (id) t.id = id;
    const tr = el("tr"); head.forEach((h, i) => tr.append(el("th", h, numeric.includes(i) ? "num" : ""))); t.append(tr);
    for (const r of rows) { const x = el("tr"); r.forEach((c, i) => { const d = el("td", undefined, numeric.includes(i) ? "num" : ""); if (c instanceof Node) d.append(c); else d.textContent = c ?? "—"; x.append(d); }); t.append(x); }
    const wrap = el("div", undefined, "as-scroll"); wrap.append(t); return wrap;
  };
  const details = (id, summary, ...children) => { const d = el("details"); d.id = id; d.append(el("summary", summary), ...children); return d; };
  const tiles = (id, rows) => { const g = el("div", undefined, "as-tiles"); g.id = id; for (const [label, value, hint, tone] of rows) { const t = el("div", undefined, `as-tile ${tone || ""}`); t.append(el("span", label, "caps"), el("b", value), el("span", hint || "", "muted")); g.append(t); } return g; };
  const field = (label, control) => { const l = el("label", label, "wf-field"); l.append(control); return l; };
  const input = (id, attrs = {}) => { const i = el("input"); i.id = id; Object.assign(i, attrs); return i; };
  const select = (id, options, value) => { const s = el("select"); s.id = id; for (const [v, t] of options) s.append(new Option(t, v)); if (value !== undefined) s.value = value; return s; };
  const say = (text, error = false) => { const m = $("as-message"); if (m) { m.textContent = text; m.classList.toggle("error", error); } };
  const act = (fn, doing) => async () => { say(doing || "Working…"); try { await fn(); } catch (e) { say(e.message, true); } };
  const professional = () => MEM().role() === "professional";

  /* ---- charts ------------------------------------------------------------------------------------------------------------------------- */
  const svg = (tag, attrs = {}, text) => { const n = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v); if (text !== undefined) n.textContent = text; return n; };
  function grouped(id, title, categories, series, digits = 0) {
    const fig = el("figure", undefined, "as-figure"); fig.id = id; fig.append(el("figcaption", title));
    if (series.length > 1) { const legend = el("div", undefined, "as-legend"); series.forEach(s => { const i = el("span"); const sw = el("i"); sw.style.background = s.color; i.append(sw, el("span", s.name)); legend.append(i); }); fig.append(legend); }
    const all = series.flatMap(s => categories.map(c => s.values[c])).filter(v => typeof v === "number");
    if (!all.length) { fig.append(el("p", "Not calculated: no input yet. No bar is drawn.", "as-na")); return fig; }
    const W0 = 460, left = 112, right = 78, bar = 13, gap = 2, pad = 9, group = series.length * (bar + gap) + pad, max = Math.max(...all, 1e-9);
    const s = svg("svg", { viewBox: `0 0 ${W0} ${categories.length * group + 4}`, role: "img", "aria-label": `${title}. The same values are listed in a table.` });
    categories.forEach((c, i) => {
      const top = i * group + 2;
      s.append(svg("text", { x: left - 8, y: top + (group - pad) / 2 + 4, "text-anchor": "end", class: "as-axis" }, cls(c)));
      series.forEach((row, j) => {
        const y = top + j * (bar + gap), v = row.values[c];
        if (typeof v !== "number") { s.append(svg("text", { x: left + 4, y: y + 11, class: "as-axis" }, "not calculated")); return; }
        const w = Math.max(v > 0 ? 1.5 : 0, (W0 - left - right) * v / max);
        const r = svg("rect", { x: left, y, width: w, height: bar, rx: 3, fill: row.color }); r.append(svg("title", {}, `${row.name} · ${cls(c)}: ${num(v, digits)}`));
        s.append(r, svg("text", { x: left + w + 5, y: y + 11, class: "as-value" }, num(v, digits)));
      });
      s.append(svg("line", { x1: left, x2: left, y1: top - 2, y2: top + group - pad, class: "as-base" }));
    });
    fig.append(s); return fig;
  }
  const byModel = (pick) => MODELS.map((m, i) => ({ name: m, color: SERIES[i], values: pick(m) }));
  const union = (...objects) => [...new Set(objects.flatMap(o => Object.keys(o)))];

  /* ---- geometry ----------------------------------------------------------------------------------------------------------------------- */
  function geometry(root) {
    const E = S.evidence, comps = Object.keys(E.components);
    const head = section("as-models", "What the three models contain", E.models.V1.note);
    head.append(table(["Model", "Elements", "Net concrete m³", "Gross m³ (before overlap removal)", "Formable surface m² (exposed)", "Formable m² (no deduction)", "Face contacts", "Contact area m²"],
      MODELS.map(v => { const m = E.models[v], t = m.total; return [m.label, num(t.elements), num(t.net_m3, 3), num(t.gross_m3, 3), num(t.formable_exposed_m2, 2), num(t.formable_gross_m2, 2), num(m.contacts.count), num(m.contacts.area_m2, 2)]; }),
      "as-summary", [1, 2, 3, 4, 5, 6, 7]));
    const two = el("div", undefined, "as-two");
    two.append(grouped("as-chart-volume", "Net concrete volume by component, m³", comps, byModel(v => Object.fromEntries(comps.map(c => [c, E.models[v].by_component[c].net_m3]))), 1),
      grouped("as-chart-surface", "Exposed formable surface by component, m²", comps, byModel(v => Object.fromEntries(comps.map(c => [c, E.models[v].by_component[c].formable_exposed_m2]))), 1));
    head.append(two, el("p", E.models.V1.surface_rule, "muted"), el("p", `Contacts computed from the solids ${MODELS.every(v => E.models[v].contacts.match_ifc_relations) ? "match" : "DO NOT MATCH"} the IfcRelConnectsElements declared in each file. Material: ${E.models.V1.materials.join(", ")}.`, "muted"));
    root.append(head);

    const rev = section("as-revisions", "What each revision changes");
    for (const [key, d] of Object.entries(E.differences)) {
      const box = el("div", undefined, "as-block"); box.dataset.pair = key; box.append(el("h3", `${d.from} → ${d.to} · ${E.models[d.to].label}`));
      box.append(tiles(`as-diff-${d.to}`, [["Added", num(d.added.length), "elements"], ["Modified", num(d.modified.length), "geometry, role or surface"], ["Removed", num(d.removed.length), "elements"],
        ["Net concrete", `${signed(d.change.net_m3, 3)} m³`, "geometry-derived"], ["Formable surface", `${signed(d.change.formable_exposed_m2, 2)} m²`, "exposed"], ["Contacts", signed(d.contacts_change.count), `${signed(d.contacts_change.area_m2, 2)} m²`]]));
      box.append(table(["Component", "Elements", "Net concrete m³", "Formable surface m²"], comps.map(c => [E.components[c], signed(d.by_component[c].elements), signed(d.by_component[c].net_m3, 3), signed(d.by_component[c].formable_exposed_m2, 2)]), null, [1, 2, 3]));
      const dims = a => a.map(x => Number(x).toLocaleString("en-GB", { maximumFractionDigits: 3 })).join(" × ");
      if (d.modified.length) box.append(details(`as-modified-${d.to}`, `Modified elements (${d.modified.length})`, table(["Element", "Class", "Storey", "Old size m", "New size m", "Net m³ change", "Surface m² change", "What changed"],
        d.modified.map(m => [m.key, cls(m.class), m.storey, dims(m.old_size_m), dims(m.new_size_m), signed(m.net_m3_change, 3), signed(m.formable_exposed_m2_change, 2), m.changed.join(", ").replace(/_/g, " ")]), null, [5, 6])));
      if (d.added.length) box.append(details(`as-added-${d.to}`, `Added elements (${d.added.length})`, table(["Element", "Class", "Storey", "Size m", "Net m³"], d.added.map(m => [m.key, cls(m.class), m.storey, dims(m.size_m), num(m.net_m3, 3)]), null, [4])));
      const g = E.graph?.pairs?.[key];
      if (g) {
        box.append(el("h4", "Construction activities and dependencies (untimed graph, not a programme)"),
          tiles(`as-graph-${d.to}`, [["Activities", `${num(g.baseline.activities)} → ${num(g.revised.activities)}`, "generated"], ["Dependencies", `${num(g.baseline.dependencies)} → ${num(g.revised.dependencies)}`, "generated"],
            ["Affected activities", num(g.affected_activities), "need reassessment"], ["Dependencies added", num(g.dependency_changes.added), `${num(g.dependency_changes.removed)} removed`],
            ["Dependencies touching affected", num(g.dependencies_touching_affected_activities), "in the revised graph"], ["Phases affected", num(g.phases_affected.length), ""]]),
          details(`as-types-${d.to}`, "Activities by type", table(["Activity type", d.from, d.to], union(g.baseline.activities_by_type, g.revised.activities_by_type).map(t => [t.replace(/_/g, " "), num(g.baseline.activities_by_type[t] || 0), num(g.revised.activities_by_type[t] || 0)]), null, [1, 2])),
          el("p", `Affected phases: ${g.phases_affected.join("; ") || "none"}.`, "muted"));
      } else box.append(el("p", "Activity graph evidence has not been built for these model bytes.", "muted"));
      rev.append(box);
    }
    root.append(rev);

    const storey = section("as-storeys", "Storey and element quantities");
    const pick = select("as-model-pick", MODELS.map(v => [v, E.models[v].label]), S.model); pick.onchange = () => { S.model = pick.value; render(); };
    storey.append(field("Model", pick));
    const m = E.models[S.model];
    storey.append(table(["Storey", "Component", "Elements", "Net m³", "Gross m³", "Formable m² (exposed)", "Formable m² (gross)"],
      m.by_storey.flatMap(s => comps.filter(c => s.by_component[c].elements).map(c => { const t = s.by_component[c]; return [s.storey, E.components[c], num(t.elements), num(t.net_m3, 3), num(t.gross_m3, 3), num(t.formable_exposed_m2, 2), num(t.formable_gross_m2, 2)]; })), "as-storey-table", [2, 3, 4, 5, 6]));
    storey.append(details("as-elements", `All ${m.elements.length} elements of ${S.model}`, table(["Element", "Class", "Storey", "Size x × y × z (m)", "Net m³", "Gross m³", "Exposed m²", "Contact m²", "IFC GlobalId"],
      m.elements.map(e => [e.key, cls(e.class), e.storey, e.size_m.join(" × "), num(e.net_m3, 3), num(e.gross_m3, 3), num(e.formable_exposed_m2, 2), num(e.contact_m2, 2), e.gid]), "as-element-table", [4, 5, 6, 7])),
      el("p", `File ${m.file} · sha256 ${m.sha256}`, "muted"));
    root.append(storey);
  }

  /* ---- preliminary: inputs ------------------------------------------------------------------------------------------------------------ */
  const fieldSpec = id => S.data.fields.find(f => f.field === id);
  const appliesName = (spec, a) => (a === "all" ? "All" : spec.applies === "component" ? S.data.components[a] : a[0].toUpperCase() + a.slice(1));
  const actor = () => { const v = ($("as-name")?.value || "").trim(); S.name = v; return v; };

  function readiness() {
    const g = el("div", undefined, "as-ready"); g.id = "as-ready";
    for (const r of S.data.readiness) {
      const done = r.have === r.needed, t = el("div", undefined, `as-tile ${done ? "ok" : r.have ? "part" : "none"}`);
      t.append(el("span", r.objective, "caps"), el("b", `${r.have} / ${r.needed}`), el("span", done ? "all inputs present" : r.have ? "partial: calculates what it can" : "nothing entered", "muted"));
      t.title = r.missing.join("; "); g.append(t);
    }
    return g;
  }

  async function reload() { S.data = await api("GET", "/inputs"); S.result = null; S.alternatives = null; await render(); }

  function inputForm() {
    const box = el("div", undefined, "as-form"); box.id = "as-form";
    const groups = {}; for (const f of S.data.fields) (groups[f.group] ||= []).push(f);
    const which = el("select"); which.id = "as-field";
    for (const [g, list] of Object.entries(groups)) { const o = document.createElement("optgroup"); o.label = g; for (const f of list) o.append(new Option(`${f.label} (${f.unit})`, f.field)); which.append(o); }
    const applies = el("select"); applies.id = "as-applies";
    const value = input("as-value", { type: "text", inputMode: "decimal", placeholder: "Value" });
    const unit = input("as-unit", { type: "text", readOnly: true });
    const basis = el("select"); basis.id = "as-basis";
    const meta = Object.fromEntries([["source", "Source (document, quotation, database item)"], ["edition", "Edition"], ["location", "Location"], ["price_date", "Price or reference date"], ["assumptions", "Assumptions"]].map(([k, p]) => [k, input(`as-${k}`, { type: "text", placeholder: p })]));
    const sourceItem = el("select"); sourceItem.id = "as-source-item";
    const refresh = () => {
      const f = fieldSpec(which.value);
      applies.replaceChildren(...S.data.applies[f.applies].map(a => new Option(appliesName(f, a), a)));
      unit.value = f.unit;
      basis.replaceChildren(...(f.bases || ["not applicable"]).map(b => new Option(b, f.bases ? b : ""))); basis.disabled = !f.bases;
      const kind = which.value.endsWith("_factor") ? "co2_kg_per_unit" : which.value.endsWith("_productivity") ? (which.value === "pump_productivity" ? "plant_hours_per_unit" : "labour_hours_per_unit") : ["concrete_rate", "rebar_rate", "formwork_rate"].includes(which.value) ? "price_eur" : null;
      const per = f.unit.split("/").pop();
      const items = kind ? S.library.entries.filter(e => e.unit === per && e[kind] !== null && e[kind] !== undefined) : [];
      sourceItem.replaceChildren(new Option(items.length ? `Choose a source item (${items.length})` : "No source item in the repository", ""), ...items.map(e => new Option(`${e.catalogue} ${e.code.slice(0, 12)} · ${Number(e[kind]).toLocaleString("en-GB", { maximumFractionDigits: 3 })} · ${e.description.slice(0, 70)}`, e.id)));
    };
    which.onchange = refresh;
    const row1 = el("div", undefined, "as-grid"); row1.append(field("Input", which), field("Applies to", applies), field("Value", value), field("Unit", unit), field("Basis", basis));
    const row2 = el("div", undefined, "as-grid"); for (const [k, i] of Object.entries(meta)) row2.append(field(k.replace("_", " "), i));
    const save = btn("Save this value", act(async () => {
      await api("POST", "/inputs", { field: which.value, applies_to: applies.value, value: value.value.trim().replace(",", "."), unit: unit.value, basis: basis.value, actor: actor(), ...Object.fromEntries(Object.entries(meta).map(([k, i]) => [k, i.value])) });
      await reload(); say("Value saved. It is not approved.");
    }), "btn primary"); save.id = "as-save"; save.disabled = !professional();
    const adopt = btn("Use the source item's value", act(async () => {
      if (!sourceItem.value) throw new Error("Choose a source item first.");
      await api("POST", "/adopt", { library_id: sourceItem.value, field: which.value, applies_to: applies.value, actor: actor() }); await reload(); say("Value copied from the source with its edition and file digest. Not qualified.");
    }), "btn quiet"); adopt.id = "as-adopt"; adopt.disabled = !professional();
    const row3 = el("div", undefined, "as-row"); row3.append(save, field("Or take it from the source files", sourceItem), adopt);
    box.append(row1, row2, row3); refresh(); return box;
  }

  const base64 = file => new Promise((resolve, reject) => { const r = new FileReader(); r.onload = () => resolve(String(r.result).split(",")[1] || ""); r.onerror = () => reject(new Error("The file could not be read.")); r.readAsDataURL(file); });

  function importer() {
    const box = el("div", undefined, "as-form");
    const file = input("as-import-file", { type: "file", accept: ".csv,.xlsx" });
    const go = btn("Import CSV or XLSX", act(async () => {
      if (!file.files[0]) throw new Error("Choose a CSV or XLSX file.");
      const r = await api("POST", "/import", { filename: file.files[0].name, content_base64: await base64(file.files[0]), actor: actor() });
      await reload(); say(`${r.added.length} value(s) imported. None is approved.`);
    }), "btn quiet"); go.id = "as-import"; go.disabled = !professional();
    const link = el("a", "Download the empty template (CSV)"); link.href = "#"; link.id = "as-template";
    link.onclick = act(async () => { const r = await fetch("/api/v1/decision/assessment/template.csv", { headers: { "X-PMI-Demo-Role": MEM().role() } }); const a = document.createElement("a"); a.href = URL.createObjectURL(await r.blob()); a.download = "pmi_assessment_inputs_template.csv"; a.click(); say("Template downloaded."); });
    const one = el("div", undefined, "as-row"); one.append(field("Table of values", file), go, link); box.append(one);
    const bc3 = input("as-bc3-file", { type: "file", accept: ".bc3" }), query = input("as-bc3-query", { type: "text", placeholder: "Search words or code" }), results = el("div"); results.id = "as-bc3-results";
    const open = btn("List items of a BC3 file", act(async () => {
      if (!bc3.files[0]) throw new Error("Choose a BC3 file.");
      const payload = { filename: bc3.files[0].name, content_base64: await base64(bc3.files[0]), query: query.value };
      const r = await api("POST", "/bc3", payload);
      const target = select("as-bc3-field", S.data.fields.filter(f => /^(concrete|rebar|formwork)_(rate|productivity|factor)$/.test(f.field)).map(f => [f.field, `${f.label} (${f.unit})`]));
      const comp = select("as-bc3-applies", S.data.applies.component.map(a => [a, appliesName({ applies: "component" }, a)]));
      const edition = input("as-bc3-edition", { type: "text", placeholder: "Edition" }), location = input("as-bc3-location", { type: "text", placeholder: "Location" });
      const line = el("div", undefined, "as-row"); line.append(field("Fill input", target), field("For", comp), field("Edition", edition), field("Location", location));
      results.replaceChildren(el("p", `${r.items.length} priced item(s) shown of ${r.concepts} records.`, "muted"), line, table(["Code", "Unit", "EUR", "Labour h", "Description", ""], r.items.slice(0, 60).map(i => {
        const use = btn("Use", act(async () => { await api("POST", "/bc3/adopt", { ...payload, code: i.code, field: target.value, applies_to: comp.value, edition: edition.value, location: location.value, actor: actor() }); await reload(); say(`${i.code} imported. Not qualified.`); }), "btn quiet");
        use.disabled = !professional(); return [i.code, i.unit, num(i.price_eur, 2), num(i.labour_hours_per_unit, 3), i.description, use]; }), null, [2, 3]));
      say("BC3 file read. Nothing is stored until you press Use.");
    }), "btn quiet"); open.id = "as-bc3-open";
    const two = el("div", undefined, "as-row"); two.append(field("BC3 price file (BEDEC, BCCA or your own)", bc3), field("Search", query), open);
    box.append(two, results, el("p", "BEDEC content is under the ITeC licence: it is read locally and must not be redistributed.", "muted"));
    return box;
  }

  function valuesTable() {
    const rows = S.data.records.slice().sort((a, b) => a.field.localeCompare(b.field) || a.applies_to.localeCompare(b.applies_to)).map(r => {
      const f = fieldSpec(r.field), actions = el("div", undefined, "as-row tight");
      const withdraw = btn("Withdraw", act(async () => { await api("POST", "/inputs", { field: r.field, applies_to: r.applies_to, value: null, unit: r.unit, actor: actor() }); await reload(); say("Value withdrawn; its history is kept."); }), "btn quiet"); withdraw.disabled = !professional(); actions.append(withdraw);
      if (["submitted", "source_unqualified"].includes(r.state)) { const review = btn("Mark reviewed", act(async () => { await api("POST", `/inputs/${r.input_id}/review`, { outcome: "reviewed", comment: "Reviewed against the stated source.", actor: actor() }); await reload(); say("Marked reviewed. This is not an approval."); }), "btn quiet"); review.disabled = !professional(); actions.append(review); }
      const src = el("div"); src.append(el("span", r.source || "No source")); const extra = [r.edition, r.location, r.price_date].filter(Boolean).join(" · "); if (extra) src.append(el("span", extra, "muted as-block-line")); if (r.assumptions) src.append(el("span", r.assumptions, "muted as-block-line"));
      return [f.label, appliesName(f, r.applies_to), typeof r.value === "number" ? `${num(r.value, 4)} ${r.unit}` : r.value, r.basis || "—", el("span", STATE[r.state] || r.state, `as-state ${r.state}`), src, r.actor, actions];
    });
    return rows.length ? table(["Input", "Applies to", "Value", "Basis", "Status", "Source and assumptions", "Entered by", ""], rows, "as-values", [2]) : el("p", "No value has been entered yet.", "muted");
  }

  /* ---- preliminary: results ----------------------------------------------------------------------------------------------------------- */
  function resultsView() {
    const r = S.result, box = el("div"); box.id = "as-results";
    const totals = el("div", undefined, "as-three");
    for (const v of MODELS) {
      const m = r.models[v], card = el("article", undefined, "as-card"); card.dataset.model = v;
      card.append(el("h3", S.evidence.models[v].label));
      for (const [label, value, unit, status] of [["Preliminary cost", m.cost.total, "EUR", m.cost.status], ["Embodied carbon A1-A3", m.carbon.total, "kgCO2e", m.carbon.status], ["Labour effort", m.labour.person_hours, "person-hours", m.labour.status], ["Working-hour bound", m.hours.overall_working_hours, "hours", m.hours.status]]) {
        const line = el("div", undefined, "as-total"); line.append(el("span", label, "caps"), el("b", value === null ? "Not calculated" : `${num(value)} ${unit}`), el("span", STATUS[status], `as-state ${status}`)); card.append(line);
      }
      totals.append(card);
    }
    box.append(totals);
    const comps = Object.keys(S.evidence.components);
    const two = el("div", undefined, "as-two");
    const items = union(...MODELS.map(v => r.models[v].cost.by_item));
    two.append(grouped("as-chart-cost-item", "Cost by item, EUR", items, byModel(v => r.models[v].cost.by_item)),
      grouped("as-chart-cost-component", "Cost by component, EUR", union(...MODELS.map(v => r.models[v].cost.by_component)), byModel(v => r.models[v].cost.by_component)),
      grouped("as-chart-carbon", "Embodied carbon A1-A3 by component, kgCO2e", comps, byModel(v => r.models[v].carbon.by_component)),
      grouped("as-chart-labour", "Labour effort by trade, person-hours", union(...MODELS.map(v => r.models[v].labour.by_trade)), byModel(v => r.models[v].labour.by_trade)),
      grouped("as-chart-hours", "Working-hour bound by resource, hours", union(...MODELS.map(v => r.models[v].hours.bounds)), byModel(v => Object.fromEntries(Object.entries(r.models[v].hours.bounds).filter(([, b]) => b.working_hours !== null).map(([k, b]) => [k, b.working_hours])))));
    box.append(two, el("p", r.models.V1.hours.note, "muted"));
    const diff = [];
    for (const [key, d] of Object.entries(r.differences)) for (const [label, k, unit] of [["Cost", "cost", "EUR"], ["Carbon A1-A3", "carbon", "kgCO2e"], ["Labour effort", "labour", "person-hours"]]) {
      const x = d[k]; diff.push([key.replace(":", " → "), label, x ? `${num(x.from)} ${unit}` : "Not calculated", x ? `${num(x.to)} ${unit}` : "Not calculated", x ? `${signed(x.change)} ${unit}` : "Not calculated", x ? `${signed(x.percent, 1)} %` : "—", x ? STATUS[x.status] : "—"]);
    }
    box.append(el("h3", "What each revision does to the preliminary figures"), table(["Revision", "Measure", "V1", "Revised", "Difference", "%", "Completeness"], diff, "as-differences", [2, 3, 4, 5]));
    const gaps = {}; for (const m of r.models.V1.missing) (gaps[`${m.item}|${m.reason}`] ||= new Set()).add(m.component === "All" ? "all" : (S.evidence.components[m.component] || m.component).toLowerCase());
    const missing = el("div", undefined, "as-missing"); missing.id = "as-missing";
    if (Object.keys(gaps).length) { const u = el("ul"); for (const [k, set] of Object.entries(gaps)) { const [item, reason] = k.split("|"); u.append(el("li", `${item} (${[...set].join(", ")}): ${reason}`)); } missing.append(el("h3", "Left out of the totals above"), u); }
    box.append(missing);
    const outside = r.models.V1.carbon.outside_boundary;
    if (outside.total !== null) box.append(el("p", `Not in the A1-A3 total: ${MODELS.map(v => `${v} ${num(r.models[v].carbon.outside_boundary.total)} kgCO2e`).join(", ")} of ${Object.keys(outside.by_item).join(", ")} factors. ${outside.note}`, "muted"));
    if (r.models.V1.reuse) box.append(el("p", `Formwork reuse (V1): ${num(r.models.V1.reuse.formed_area_m2)} m² formed with ${num(r.models.V1.reuse.panel_area_m2)} m² of panels needs ${num(r.models.V1.reuse.uses_required, 2)} uses each${r.models.V1.reuse.uses_permitted ? `; ${r.models.V1.reuse.uses_permitted} permitted` : ""}. ${r.models.V1.reuse.note}`, "muted"));
    box.append(details("as-excluded", `Not part of this scope at all (${r.excluded.length})`, el("p", r.excluded.join("; ") + ".")));
    const m = r.models[S.model];
    const pick = select("as-line-model", MODELS.map(v => [v, v]), S.model); pick.onchange = () => { S.model = pick.value; render(); };
    box.append(details("as-lines", "Calculation lines (storey and component)", field("Model", pick),
      table(["Storey", "Component", "Item", "Quantity", "Unit", "Rate EUR", "Cost EUR"], m.cost.lines.map(l => [l.storey, cls(l.component), l.item, num(l.quantity, 3), l.unit, num(l.rate, 3), num(l.value, 2)]), "as-cost-lines", [3, 5, 6]),
      table(["Storey", "Component", "Item", "Quantity", "Unit", "Factor kgCO2e", "kgCO2e"], m.carbon.lines.map(l => [l.storey, cls(l.component), l.item, num(l.quantity, 3), l.unit, num(l.factor, 4), num(l.value, 1)]), "as-carbon-lines", [3, 5, 6])));
    const states = Object.entries(r.input_states).map(([k, n]) => `${n} ${(STATE[k] || k).toLowerCase()}`).join(", ");
    const save = btn("Save this calculation in Project Memory", act(async () => { const s = await api("POST", "/runs", { actor: actor(), options: { formwork_surface: S.surface } }); say(`Saved as ${s.run_id}. It cannot be changed.`); }), "btn quiet"); save.id = "as-save-run";
    box.append(el("p", `Inputs used: ${states || "none"}. Inputs digest ${r.inputs_digest.slice(0, 12)}…, calculation code ${r.code_digest.slice(0, 12)}…. ${r.note}`, "muted"), save);
    return box;
  }

  /* ---- preliminary: alternatives ------------------------------------------------------------------------------------------------------ */
  const AXES = { cost: "Cost (EUR)", environment: "Carbon (kgCO2e, A1-A3)", time: "Working-hour bound (h)" };
  function scatter(a) {
    const [kx, ky] = S.axes, rows = a.alternatives.filter(c => c.feasibility === "feasible" && c.values[kx] !== null && c.values[ky] !== null);
    const fig = el("figure", undefined, "as-figure"); fig.id = "as-pareto"; fig.append(el("figcaption", `Trade-off: ${AXES[kx]} against ${AXES[ky]}`));
    if (!a.evaluated_objectives.includes(kx) || !a.evaluated_objectives.includes(ky) || !rows.length) { fig.append(el("p", "Not evaluated: both objectives are needed for every alternative.", "as-na")); return fig; }
    const span = k => { const v = rows.map(c => c.values[k]), lo = Math.min(...v), hi = Math.max(...v), p = (hi - lo || Math.abs(hi) || 1) * 0.08; return [lo - p, hi + p]; };
    const [x0, x1] = span(kx), [y0, y1] = span(ky), W0 = 520, H = 300, L = 70, B = 40, T = 12, R = 16;
    const X = v => L + (W0 - L - R) * (v - x0) / (x1 - x0), Y = v => H - B - (H - B - T) * (v - y0) / (y1 - y0);
    const s = svg("svg", { viewBox: `0 0 ${W0} ${H}`, role: "img", "aria-label": "Trade-off chart. Filled points are non-dominated. The same values are in the table below." });
    for (const f of [0.1, 0.5, 0.9]) { const xv = x0 + (x1 - x0) * f, yv = y0 + (y1 - y0) * f; s.append(svg("line", { x1: L, x2: W0 - R, y1: Y(yv), y2: Y(yv), class: "as-gridline" }), svg("text", { x: L - 6, y: Y(yv) + 4, "text-anchor": "end", class: "as-axis" }, num(yv)), svg("text", { x: X(xv), y: H - B + 16, "text-anchor": "middle", class: "as-axis" }, num(xv))); }
    s.append(svg("line", { x1: L, x2: W0 - R, y1: H - B, y2: H - B, class: "as-base" }), svg("text", { x: (W0 + L) / 2, y: H - 6, "text-anchor": "middle", class: "as-axis" }, AXES[kx]), svg("text", { x: 12, y: H / 2, transform: `rotate(-90 12 ${H / 2})`, "text-anchor": "middle", class: "as-axis" }, AXES[ky]));
    // dominated first, leaders last: where points coincide in this projection the more relevant one stays visible
    const layer = c => (a.leaders.includes(c.id) ? 2 : c.pareto ? 1 : 0);
    for (const c of [...rows].sort((p, q) => layer(p) - layer(q))) {
      const lead = a.leaders.includes(c.id), dot = svg("circle", { cx: X(c.values[kx]), cy: Y(c.values[ky]), r: lead ? 8 : 5.5, fill: c.pareto ? SERIES[0] : "#fff", stroke: lead ? "#EF382D" : SERIES[0], "stroke-width": lead ? 3 : 1.5, "data-alternative": c.id });
      dot.append(svg("title", {}, `${c.id} ${c.title}\n${AXES.cost}: ${num(c.values.cost)}\n${AXES.environment}: ${num(c.values.environment)}\n${AXES.time}: ${num(c.values.time, 1)}\n${c.pareto ? "Non-dominated" : "Dominated"}`)); s.append(dot);
    }
    const flat = S.axes.filter(k => new Set(rows.map(c => c.values[k])).size === 1).map(k => `${AXES[k]} is the same for every alternative with the current inputs.`);
    fig.append(s, el("p", ["Filled: non-dominated on all calculated objectives. Hollow: dominated. Red ring: leads on your priorities. Alternatives with identical values overlap.", ...flat].join(" "), "muted")); return fig;
  }

  function alternativesView() {
    const box = section("as-alternatives", "Alternatives from declared construction variables", "Same model, same quantities, same item scope. Only crews, pumps, the concrete product and the panel strategy vary.");
    const values = Object.fromEntries(S.data.records.map(r => [`${r.field}|${r.applies_to}`, r.value]));
    const form = el("div", undefined, "as-form");
    const row = el("div", undefined, "as-row");
    const model = select("as-alt-model", MODELS.map(v => [v, S.evidence.models[v].label]), S.model); model.onchange = () => { S.model = model.value; }; row.append(field("Model", model));
    for (const t of ["formwork", "rebar", "concrete"]) {
      const top = values[`crews_available|${t}`] ?? values["crews_available|all"];
      const i = input(`as-crews-${t}`, { type: "number", min: 1, max: top || 1, disabled: !top, value: top ? (S.request.crews[t] || top) : "", placeholder: "not entered" });
      i.onchange = () => { S.request.crews[t] = +i.value; }; row.append(field(`${t} crews, 1 to…`, i));
    }
    const areas = input("as-areas", { type: "text", value: S.request.areas, placeholder: "e.g. 300, 450" }); areas.onchange = () => { S.request.areas = areas.value; }; row.append(field("Panel areas to try, m² (optional)", areas));
    const products = el("select"); products.id = "as-products"; products.multiple = true; products.size = 4;
    for (const e of S.library.entries.filter(e => e.group === "concrete" && e.catalogue === "OEKOBAUDAT")) { const o = new Option(`${num(e.co2_kg_per_unit)} kg · ${e.location} · ${e.description} · ${e.code.slice(0, 8)}`, e.id); o.selected = S.request.products.includes(e.id); products.append(o); }
    products.onchange = () => { S.request.products = [...products.selectedOptions].map(o => o.value); };
    form.append(row, field("Concrete datasets to compare (procurement choice; unqualified)", products));
    const row2 = el("div", undefined, "as-row");
    const policy = select("as-policy", Object.entries(S.data.policies), S.policy); policy.onchange = () => { S.policy = policy.value; rank(); }; row2.append(field("Priorities", policy));
    for (const k of ["cost", "environment", "time"]) { const i = input(`as-weight-${k}`, { type: "range", min: 0, max: 100, value: S.weights[k] }); i.onchange = () => { S.weights[k] = +i.value; S.policy = "custom"; $("as-policy").value = "custom"; rank(); }; row2.append(field(`${k} weight`, i)); }
    for (const [key, spec] of Object.entries(S.data.constraints)) {
      if (spec.type === "set") continue;
      const i = input(`as-limit-${key}`, { type: "number", min: 0, value: S.limits[key] ?? "", placeholder: "none" }); i.onchange = () => { if (i.value === "") delete S.limits[key]; else S.limits[key] = +i.value; rank(); }; row2.append(field(`${spec.label} (hard)`, i));
    }
    for (const [key, text] of Object.entries(S.data.requirements)) { const c = input(`as-lock-${key}`, { type: "checkbox", checked: (S.limits.locked || []).includes(key) }); c.onchange = () => { const set = new Set(S.limits.locked || []); if (c.checked) set.add(key); else set.delete(key); if (set.size) S.limits.locked = [...set]; else delete S.limits.locked; rank(); }; row2.append(field(text, c)); }
    form.append(row2);
    const go = btn("Generate and calculate alternatives", act(generate), "btn primary"); go.id = "as-generate"; form.append(go);
    box.append(form);
    const out = el("div"); out.id = "as-alt-results"; box.append(out);
    if (S.alternatives) drawAlternatives(out);
    return box;
  }

  async function generate() {
    const areas = S.request.areas.split(/[,;\s]+/).filter(Boolean).map(Number);
    if (areas.some(a => !Number.isFinite(a))) throw new Error("Panel areas must be numbers.");
    const variables = { crews: Object.fromEntries(Object.entries(S.request.crews).filter(([, v]) => v)), concrete_products: S.request.products, formwork_areas: areas };
    const constraints = Object.fromEntries(Object.entries(S.limits).map(([k, v]) => [k, { value: v, mode: "hard" }]));
    S.alternatives = await api("POST", "/alternatives", { version: S.model, variables, policy: S.policy, weights: S.weights, constraints, surface: S.surface });
    if (!S.axesPicked) {  // start on the objectives that actually differ; the user can choose any pair
      const varies = Object.keys(AXES).filter(k => new Set(S.alternatives.alternatives.filter(c => c.feasibility === "feasible" && c.values[k] !== null).map(c => c.values[k])).size > 1);
      S.axes = [...varies, ...Object.keys(AXES).filter(k => !varies.includes(k))].slice(0, 2);
    }
    drawAlternatives($("as-alt-results")); say(`${S.alternatives.combinations} alternatives calculated.`);
  }
  // changing priorities or limits re-ranks the same variables; the values themselves are recalculated identically from the same inputs
  const rank = () => { if (S.alternatives) act(generate, "Re-ranking the same alternatives…")(); };

  // a tie is information: say which declared variables make no difference to what is being ranked, rather than listing a winner
  function tieNote(a, lead) {
    if (lead.length < 2) return "";
    const ranked = Object.keys(a.weights).filter(k => a.weights[k] > 0 && a.evaluated_objectives.includes(k));
    if (!ranked.length || ranked.some(k => new Set(lead.map(c => c.values[k])).size > 1)) return "";
    const names = { crews_formwork: "formwork crews", crews_rebar: "rebar crews", crews_concrete: "concrete crews", pumps: "pumps", concrete_product: "concrete dataset", formwork: "panel area" };
    const vary = Object.keys(lead[0].choice).filter(k => new Set(lead.map(c => String(c.choice[k]))).size > 1).map(k => names[k] || k);
    const others = Object.keys(AXES).filter(k => !ranked.includes(k) && new Set(lead.map(c => c.values[k])).size > 1).map(k => AXES[k]);
    return `${lead.length} alternatives tie: ${vary.join(", ")} make no difference to ${ranked.map(k => AXES[k]).join(" and ")} with the current inputs.`
      + (others.length ? ` They do differ in ${others.join(" and ")}; give that some weight to separate them.` : "");
  }

  function drawAlternatives(out) {
    const a = S.alternatives; if (!out || !a) return;
    const verdict = el("div", undefined, "as-verdict"); verdict.id = "as-verdict";
    const lead = a.alternatives.filter(c => a.leaders.includes(c.id));
    verdict.append(el("span", `${a.combinations} calculated · ${a.alternatives.filter(c => c.feasibility === "feasible").length} feasible · model ${a.version}`, "caps"),
      el("p", lead.length ? `Leads on "${S.data.policies[a.policy]}": ${lead.slice(0, 4).map(c => `${c.id} (${c.title})`).join("; ")}${lead.length > 4 ? ` and ${lead.length - 4} with identical values` : ""}. A different priority can change this.` : (a.not_ranked_reason || "No leader.")));
    const x = select("as-axis-x", Object.entries(AXES), S.axes[0]), y = select("as-axis-y", Object.entries(AXES), S.axes[1]);
    x.onchange = () => { S.axes[0] = x.value; S.axesPicked = true; drawAlternatives(out); }; y.onchange = () => { S.axes[1] = y.value; S.axesPicked = true; drawAlternatives(out); };
    const axes = el("div", undefined, "as-row"); axes.append(field("Horizontal", x), field("Vertical", y));
    // one bar per different result: alternatives with identical cost, carbon and hours would only repeat each other
    const seen = new Map(); for (const c of a.alternatives) { const key = JSON.stringify([c.values, c.status]); if (!seen.has(key)) seen.set(key, c); }
    const shown = [...seen.values()].slice(0, 8);
    const two = el("div", undefined, "as-two");
    for (const [k, label] of Object.entries(AXES)) two.append(grouped(`as-alt-${k}`, `${label}: ${shown.length} of ${seen.size} different results`, shown.map(c => c.id), [{ name: label, color: SERIES[0], values: Object.fromEntries(shown.filter(c => c.values[k] !== null).map(c => [c.id, c.values[k]])) }], k === "time" ? 1 : 0));
    const outcome = { leads: "Leads", eligible: "Eligible", not_feasible: "Not feasible", excluded_by_limit: "Excluded by a hard limit" };
    verdict.dataset.leaders = a.leaders.join(",");
    const tie = tieNote(a, lead); if (tie) verdict.append(el("p", tie, "as-tie"));
    out.replaceChildren(verdict, axes, scatter(a), two,
      table(["ID", "Variables", "Cost EUR", "Carbon kgCO2e", "Hour bound", "Outcome", "Pareto", "Rank", "Notes"], a.alternatives.map(c => [c.id, c.title, num(c.values.cost), num(c.values.environment), num(c.values.time, 1), outcome[c.status], c.pareto === null ? "Not evaluated" : c.pareto ? "Yes" : "No", c.rank ?? "—",
        [...c.reasons, ...c.checks.filter(k => k.state !== "satisfied").map(k => `${k.label}: ${k.text}`), ...c.notes].join(" ")]), "as-alt-table", [2, 3, 4, 7]));
    if (a.sensitivity) out.append(el("p", `Across priority mixes: ${Object.entries(a.sensitivity.share).slice(0, 5).map(([k, v]) => `${k} leads ${Math.round(v * 100)}%`).join(", ")}. ${a.sensitivity.note}`, "muted"));
    out.append(el("p", `Inputs digest ${a.inputs_digest.slice(0, 12)}…. No sequence, Gantt chart or completion date: timed planning of these models is not authorized (D13).`, "muted"));
  }

  function preliminary(root) {
    const banner = el("div", undefined, "as-banner"); banner.id = "as-banner"; banner.append(el("b", "PRELIMINARY SCENARIO"), el("span", S.data.note)); root.append(banner);
    root.append(readiness());
    const inputs = section("as-inputs", "Engineering inputs", professional() ? "Enter your own values, copy one from a source file, or import a table. Nothing is approved by entering it." : "Switch to the professional demonstration role to enter or change values. You can calculate and compare.");
    const top = el("div", undefined, "as-row");
    const name = input("as-name", { type: "text", value: S.name, placeholder: "Your name (recorded with each value)" }); name.oninput = () => { S.name = name.value; };
    const fill = btn("Fill the gaps from the source files", act(async () => { const r = await api("POST", "/adopt-proposed", { actor: actor() }); await reload(); say(`${r.added} source-derived value(s) added with a mapping proposed by the developer, not by an engineer.`); }), "btn quiet"); fill.id = "as-fill"; fill.disabled = !professional();
    top.append(field("Entered by", name), fill, el("span", "Uses a developer-proposed BEDEC / BCCA / ÖKOBAUDAT mapping. It never replaces a value you entered. Reinforcement content has no source and stays empty.", "muted"));
    inputs.append(top, inputForm(), details("as-import-box", "Import CSV, XLSX or BC3", importer()), details("as-values-box", `Current values (${S.data.records.length})`, valuesTable()));
    root.append(inputs);
    if (S.library.problems.length) root.append(el("div", S.library.problems.join(" "), "notice"));
    const calc = section("as-calculation", "Calculation");
    const surface = select("as-surface", [["exposed", "Exposed surface (contacts deducted)"], ["gross", "Face areas with no deduction"]], S.surface); surface.onchange = () => { S.surface = surface.value; S.result = null; render(); };
    const go = btn("Calculate V1, V2 and V3", act(async () => { S.result = await api("POST", "/calculate", { options: { formwork_surface: S.surface } }); await render(); say("Calculated from the current values."); }), "btn primary"); go.id = "as-calculate"; go.disabled = !S.data.records.length;
    const line = el("div", undefined, "as-row"); line.append(field("Formwork quantity", surface), go);
    calc.append(line); if (S.result) calc.append(resultsView()); else calc.append(el("p", S.data.records.length ? "Press Calculate to see cost, carbon, labour and hour results." : "Enter at least one value, or fill the gaps from the source files, then calculate.", "muted"));
    root.append(calc, alternativesView(), needed());
  }

  function needed() {
    const box = section("as-needed", "Engineering inputs still to obtain");
    const rows = S.data.readiness.flatMap(r => r.missing.map(m => [r.objective, m]));
    const have = new Set(S.data.records.map(r => r.field));
    const qualify = S.data.records.filter(r => r.state !== "qualified").length;
    box.append(rows.length ? table(["Needed for", "Missing value"], rows, "as-needed-table") : el("p", "Every calculation input has a value.", "muted"),
      el("p", `${qualify} entered value(s) are unqualified. Also needed before any qualified result: an approved measurement convention, ${have.has("rebar_ratio") ? "a bar schedule or rebar model replacing the assumed content, " : "a reinforcement bar schedule or rebar model, "}project quotations, product EPDs for the chosen concrete and steel, and a qualification authority.`, "muted"));
    return box;
  }

  async function qualified(root) {
    const q = await api("GET", "/qualified");
    const box = section("as-qualified", "Qualified engineering assessment", "Only independently qualified inputs may be used here. Preliminary values are never carried over.");
    box.append(tiles("as-qualified-tiles", [["Qualified inputs", num(q.qualified_inputs), "needed before any figure"], ["Pending approvals", "88", "unchanged"], ["Result", "Not eligible", "no figure is produced", "none"]]));
    const u = el("ul"); u.id = "as-blockers"; for (const b of q.blockers) u.append(el("li", b));
    box.append(u, details("as-q-fields", `Values that would need qualification (${q.fields_needing_qualification.length})`, el("p", q.fields_needing_qualification.join("; ") + ".")));
    root.append(box);
  }

  async function render(mode) {
    if (mode) S.mode = mode;
    const root = $("as-root"); if (!root) return;
    const my = ++S.epoch, view = root.closest(".view"), y = view?.scrollTop || 0;  // the workspace panel scrolls, not the window
    const open = new Set([...root.querySelectorAll("details[open]")].map(d => d.id)), message = $("as-message")?.textContent || "";
    if (!root.firstChild) root.append(el("p", "Loading the registered models…", "muted"));
    try {
      S.evidence ||= await api("GET", "/evidence");
      if (S.mode === "preliminary") { S.data = await api("GET", "/inputs"); S.library ||= await api("GET", "/library"); }
      if (my !== S.epoch) return;
      const fresh = el("div", undefined, "as-stack"), status = el("p", message, "wf-msg"); status.id = "as-message"; status.setAttribute("role", "status");
      root.replaceChildren(status, fresh);
      if (S.mode === "geometry") geometry(fresh); else if (S.mode === "preliminary") preliminary(fresh); else await qualified(fresh);
      for (const id of open) { const d = $(id); if (d) d.open = true; }
      root.dataset.ready = S.mode; if (view) view.scrollTop = y;
    } catch (e) { if (my === S.epoch) root.replaceChildren(el("div", e.message, "notice blocked")); }
  }

  window.PMIAssessment = { render, state: () => S, modes: ["geometry", "preliminary", "qualified"] };
})();
