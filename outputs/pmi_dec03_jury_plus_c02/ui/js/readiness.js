/* Engineering input register: read-only evidence about what the generated graph still needs.
   Counts come from the generated graph of the loaded model. Source categories are a developer proposal and are not
   engineering-approved. Nothing here enables scheduling or records an approval. */
(() => {
  "use strict";
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  const label = v => String(v ?? "").replaceAll("_", " ");

  const SOURCES = {
    bim: "BIM-derived quantities", catalogue: "Construction catalogues", contractor: "Contractor and resource inputs",
    spec: "Engineering specifications", ml: "Potential machine-learning predictions (future, not validated)"
  };
  // code -> [primary source, secondary sources, required unit as defined by the engine, why required]
  const REGISTER = {
    formed_area: ["bim", ["spec"], "Area (unit not fixed by the engine)", "Formwork quantity and productivity need the formed contact area. Net surface area is not contact area, so it is not derived from geometry."],
    reinforcement_quantity: ["spec", ["bim"], "Mass (unit not fixed by the engine)", "Reinforcement placing needs a quantity from detailing or a schedule. Geometry alone does not define it."],
    concrete_specification: ["spec", ["bim"], "Grade or specification mapping", "Pouring, curing and release criteria depend on the concrete specification. A material label in the model is not a specification."],
    productivity_formwork: ["catalogue", ["contractor", "ml"], "Not defined by the engine", "Converts formed area and crew into working time. Required before any duration exists."],
    productivity_rebar: ["catalogue", ["contractor", "ml"], "Not defined by the engine", "Converts reinforcement quantity and crew into working time."],
    removal_productivity: ["catalogue", ["contractor", "ml"], "Not defined by the engine", "Striking and support removal rates."],
    supply_and_placement_rate: ["contractor", ["catalogue", "ml"], "Not defined by the engine", "Concrete supply and placement capacity governs pour duration and waiting."],
    crew_composition: ["contractor", [], "Crew definition", "Resource demand and feasibility need the crew that performs each activity."],
    curing_basis: ["spec", [], "Basis or criterion", "Curing requirements follow the specification and conditions. No curing time is assumed."],
    strength_release_criterion: ["spec", [], "Strength criterion", "Defines when formwork or props may be released. No criterion is assumed."],
    striking_criterion: ["spec", [], "Criterion", "Defines when formwork or temporary support may be removed."],
    inspection_basis: ["spec", [], "Inspection requirement", "Defines what is inspected, by whom, and what releases the next step."],
    joint_method: ["spec", [], "Construction joint method", "Interface-specific joint preparation depends on a declared joint method and physical interface identity."],
    temporary_works_design: ["spec", [], "Temporary works design", "Props and temporary support need an engineer-designed scheme. Their presence here is a rule-based placeholder."]
  };

  function chips(parent, items) {
    const row = el("div", undefined, "impact-counters");
    for (const [text, cls] of items) row.append(el("span", text, `chip ${cls || ""}`));
    parent.append(row);
  }

  function table(parent, header, rows) {
    const t = el("table"), head = el("tr");
    header.forEach(h => head.append(el("th", h)));
    const thead = el("thead"); thead.append(head); t.append(thead);
    const body = el("tbody");
    for (const r of rows) { const tr = el("tr"); r.forEach(c => tr.append(el("td", String(c)))); body.append(tr); }
    t.append(body); parent.append(t);
  }

  function storeyIndex(gen) {
    const map = {};
    for (const s of gen.storeys || []) for (const id of s.element_ids || []) map[id] = s.name;
    for (const e of gen.elements || []) if (!(e.global_id in map)) map[e.global_id] = e.storey_name || e.storey || null;
    return map;
  }

  function render(m, box, helpers = {}) {
    const gen = m.gen, r = gen.readiness, b = gen.binding;
    const activities = gen.activities || [];
    box.append(el("h3", "Engineering input register"));
    chips(box, [["Timed schedule: blocked", "blocked"], ["D13 active", "pending"], ["88 approvals pending", "pending"]]);
    box.append(el("p", b.engineering_evidence_bound
      ? `Registered ${String(b.project).toUpperCase()} ${b.revision}: engineering evidence is bound, still pending approval, hypothetical.`
      : "No registered engineering evidence is attached to this model. An uploaded or renamed file never inherits registered evidence.", "muted"));

    // Categories versus individual values (do not add overlapping counts).
    const slots = activities.reduce((n, a) => n + (a.required_inputs || []).filter(i => i.status === "missing").length, 0);
    const needing = activities.filter(a => (a.required_inputs || []).some(i => i.status === "missing")).length;
    box.append(el("h4", "Missing categories versus missing values"));
    table(box, ["Measure", "Count"], [
      ["Missing input categories", r.missing_inputs.length],
      ["Activities with at least one missing input (unique)", `${needing} of ${activities.length}`],
      ["Missing activity-level input slots (activity × input)", slots]
    ]);
    box.append(el("p", "Per-input activity counts overlap: one activity needs several inputs. Do not add them together as affected activities.", "muted"));

    // Register grouped by primary source.
    box.append(el("h4", "Input register by potential source"));
    const groups = {};
    for (const x of r.missing_inputs) { const k = (REGISTER[x.code] || ["spec"])[0]; (groups[k] ||= []).push(x); }
    for (const key of ["bim", "catalogue", "contractor", "spec", "ml"]) {
      const rows = groups[key] || [];
      if (!rows.length) continue;
      const section = el("details", undefined, "impact-block"); section.open = key !== "ml";
      section.append(el("summary", `${SOURCES[key]} · ${rows.length} categor${rows.length === 1 ? "y" : "ies"}`));
      for (const x of rows) {
        const info = REGISTER[x.code] || ["spec", [], "Not defined by the engine", x.description];
        const card = el("details", undefined, "impact-block");
        card.append(el("summary", `${x.code} · ${x.activities} activities`));
        const dl = el("dl", undefined, "impact-facts");
        for (const [k, v] of [
          ["Input", x.description], ["Current availability", b.engineering_evidence_bound ? "Missing from the engine inputs; see bound evidence for registered values" : "Missing (no value supplied)"],
          ["Required unit", info[2]], ["Potential source", [SOURCES[info[0]], ...info[1].map(s => SOURCES[s])].join(" · ")],
          ["Affected activity types", x.activity_types.join(", ")], ["Qualification status", "Not qualified · approvals pending"], ["Why required", info[3]]]) {
          dl.append(el("dt", k), el("dd", v));
        }
        card.append(dl); section.append(card);
      }
      box.append(section);
    }
    box.append(el("p", "Source categories are a developer proposal for orientation. They are not engineering-approved and do not create approvals.", "muted"));

    // Activity generation breakdown (live).
    box.append(el("h4", "How activities were generated"));
    const byType = {}, byClass = {};
    for (const a of activities) {
      byType[a.type] = (byType[a.type] || 0) + 1;
      const ids = a.element_ids || [];
      const cls = ids.length === 1 && m.el[ids[0]] ? m.el[ids[0]].ifc_class : "multi-element";
      (byClass[cls] ||= new Set()).add(a.type);
    }
    table(box, ["Activity type", "Activities"], Object.entries(byType).map(([k, v]) => [k, v]));
    const elementsCount = (gen.elements || []).length;
    const equal = Object.entries(byType).filter(([, v]) => v === elementsCount).map(([k]) => k);
    box.append(el("p", `${equal.length ? equal.join(", ") + " each equal the element count (" + elementsCount + "): one activity per cast element." : "No activity type equals the element count."} ` +
      `Lifecycle types by IFC class: ${Object.entries(byClass).map(([c, s]) => `${c} ${s.size}`).join(" · ")}. ` +
      "Classes share one cast-in-place reinforced concrete template; only beams and slabs add temporary support. Joint and temporary-support counts follow contacts and rules, not a separate methodology per class.", "muted"));

    // Dependency confidence (live).
    box.append(el("h4", "Dependency candidates"));
    const edges = gen.dependencies.edges || [];
    const byKind = {}, withLag = edges.filter(e => e.lag !== null && e.lag !== undefined).length;
    for (const e of edges) byKind[e.kind] = (byKind[e.kind] || 0) + 1;
    table(box, ["Relationship kind", "Rule-derived candidates"], Object.entries(byKind).map(([k, v]) => [label(k), v]));
    box.append(el("p", `${edges.length} candidates in total. Status: ${Object.entries(r.dependency_status_counts || {}).map(([k, v]) => `${v} ${label(k)}`).join(" · ") || "unavailable"}. ` +
      `${withLag} carry a lag value; unknown lag stays null. A candidate is not a confirmed construction relationship.`, "muted"));

    // Unresolved contacts, distinguishing physical contact, support candidates and ordering.
    const un = gen.unresolved_relationships || [], storeys = storeyIndex(gen);
    const cross = un.filter(u => storeys[u.a] !== storeys[u.b]).length;
    const pairs = {};
    for (const u of un) { const k = [m.el[u.a]?.ifc_class, m.el[u.b]?.ifc_class].sort().join(" – "); pairs[k] = (pairs[k] || 0) + 1; }
    box.append(el("h4", "Contact relationships"));
    table(box, ["Concept", "Count"], [
      ["Physical contacts detected (geometric)", (gen.contacts || []).length],
      ["Support candidates (contact with a possible support direction, unverified)", (gen.support_candidates || []).length],
      ["Contacts left unresolved (no ordering created)", un.length],
      ["of which cross-storey", cross],
      ["Construction-ordering edges derived from rules", edges.length]
    ]);
    box.append(el("p", `Unresolved contacts by class pair: ${Object.entries(pairs).map(([k, v]) => `${k} ${v}`).join(" · ") || "none"}. ` +
      "Cross-storey contacts that stay unresolved can stop an impact from propagating to the next level. Support directions are not invented and no edge is forced.", "muted"));

    // Link to AI Research.
    box.append(el("h4", "Where machine learning could contribute later"));
    const ml = el("ul", undefined, "plain");
    for (const t of [
      "Activity durations, productivity and resource waiting time: only after a model is trained on activity-level data and validated. Not implemented; no prediction is shown here.",
      "The historical MLP predicts total project duration of whole projects. It must not be used as an activity-duration predictor.",
      "Any learned value would first pass engineering qualification, then constrained scheduling. See AI Research, section D.",
      "Nothing on this page, and nothing in the construction sequence, uses a neural network."]) ml.append(el("li", t));
    box.append(ml);
    if (helpers.extra) helpers.extra(box);
  }

  window.PMIReadiness = { render };
})();
