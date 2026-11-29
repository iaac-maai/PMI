// S4 app (derived from the S2 demo). Data comes only from the local server (/api/*); no token reaches the browser.
// PMI renderer of Speckle display meshes - NOT the official Speckle viewer.
import * as THREE from "three";
import { OrbitControls } from "./vendor/three-0.170.0/OrbitControls.js";

const COLORS = { DIRECT: 0xd6453d, INDIRECT: 0xe8a33d, UNCHANGED: 0x4f8f6f, REFERENCE: 0x8a94a6 };
const PLAY = { not_started: 0xd0d5dd, in_progress: 0x2f5bea, completed: 0x1f7a4d, unlinked: 0xf2f4f7 };
const NO_SCHEDULE = "Schedule data not available — awaiting authorized PMI engine output.";
const state = { data: null, version: "V2", selected: new Set(), isolated: null, meshes: new Map(), ghost: null,
  identity: {}, schedules: {}, playT: null, playing: false, playTimer: null, listeners: new Set() };
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = (x, d = 3) => (x === null || x === undefined ? "—" : Number(x).toFixed(d));
const na = (x) => (x === null || x === undefined ? `<span class="muted">not available</span>` : esc(x));
const signed = (x) => (Math.abs(x) < 5e-7 ? `<span class="muted">0</span>` :
  `<span class="${x > 0 ? "pos" : "neg"}">${x > 0 ? "+" : "−"}${Math.abs(x).toFixed(4)}</span>`);

// ---------- three.js scene (Speckle z-up, metres)
const canvas = $("#c");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(window.devicePixelRatio);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf6f7f9);
THREE.Object3D.DEFAULT_UP.set(0, 0, 1);
const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 500);
camera.up.set(0, 0, 1);
camera.position.set(-9, -11, 9);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(3, 3, 1.75);
scene.add(new THREE.HemisphereLight(0xffffff, 0x8899aa, 1.6));
const sun = new THREE.DirectionalLight(0xffffff, 1.4); sun.position.set(-6, -10, 14); scene.add(sun);
const grid = new THREE.GridHelper(14, 14, 0xcfd5de, 0xe3e7ee); grid.rotation.x = Math.PI / 2; grid.position.set(3, 3, 0); scene.add(grid);
const group = new THREE.Group(); scene.add(group);

function resize() {
  const r = canvas.parentElement.getBoundingClientRect();
  renderer.setSize(r.width, r.height, false); camera.aspect = r.width / r.height; camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);
(function loop() { controls.update(); renderer.render(scene, camera); requestAnimationFrame(loop); })();

function geometryOf(g) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(g.vertices, 3));
  geo.setIndex(g.triangles);
  geo.computeVertexNormals();
  return geo;
}

const elements = () => state.data.versions[state.version].elements;
const schedule = () => state.schedules[state.version];
const scheduleReady = () => schedule()?.status === "AVAILABLE";

function buildScene() {
  group.clear(); state.meshes.clear();
  for (const e of elements()) {
    const color = COLORS[e.revision_status] ?? 0x999999;
    const mesh = new THREE.Mesh(geometryOf(e.geometry), new THREE.MeshStandardMaterial({ color, roughness: .75, transparent: true, opacity: e.structural_class === "SLAB" ? .55 : .95 }));
    mesh.userData = { id: e.pmi_element_id, applicationId: e.application_id, base: color, baseOpacity: mesh.material.opacity };
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry), new THREE.LineBasicMaterial({ color: 0x1d2430, transparent: true, opacity: .35 }));
    mesh.add(edges);
    group.add(mesh); state.meshes.set(e.pmi_element_id, mesh);
  }
  if (state.ghost) { scene.remove(state.ghost); state.ghost = null; }
  if ($("#ghost").checked && state.version === "V2") {
    state.ghost = new THREE.Group();
    for (const e of state.data.versions.V1.elements.filter((x) => x.structural_class === "COLUMN")) {
      const lines = new THREE.LineSegments(new THREE.EdgesGeometry(geometryOf(e.geometry)),
        new THREE.LineBasicMaterial({ color: 0x1438c9, depthTest: false, transparent: true, opacity: .9 }));
      lines.renderOrder = 10;
      state.ghost.add(lines);
    }
    scene.add(state.ghost);
  }
  paint();
}

// ---------- element states for playback: only from engine dates and engine element links
function elementStates(sched, tMs) {
  const out = {};
  for (const e of elements()) out[e.pmi_element_id] = "unlinked";
  if (!sched || sched.status !== "AVAILABLE" || tMs === null) return out;
  const byId = Object.fromEntries(sched.activities.map((a) => [a.id, a]));
  for (const [el, ids] of Object.entries(sched.element_activities)) {
    const acts = ids.map((i) => byId[i]).filter((a) => a && a.start && a.finish);
    if (!acts.length || !(el in out)) continue;
    const s = Math.min(...acts.map((a) => Date.parse(a.start))), f = Math.max(...acts.map((a) => Date.parse(a.finish)));
    out[el] = tMs < s ? "not_started" : tMs >= f ? "completed" : "in_progress";
  }
  return out;
}

function paint() {
  const playMode = $("#playcolors").checked && scheduleReady() && state.playT !== null;
  const st = playMode ? elementStates(schedule(), state.playT) : null;
  for (const [id, m] of state.meshes) {
    const sel = state.selected.has(id);
    m.visible = !state.isolated || state.isolated.has(id);
    m.material.color.setHex(playMode ? PLAY[st[id]] : m.userData.base);
    m.material.opacity = playMode && st[id] === "unlinked" ? .25 : m.userData.baseOpacity;
    m.material.emissive = new THREE.Color(sel ? 0x2f5bea : 0x000000);
    m.material.emissiveIntensity = sel ? .55 : 0;
    m.userData.playState = st ? st[id] : null;
  }
  document.querySelectorAll("#tbl tbody tr").forEach((tr) => tr.classList.toggle("sel", state.selected.has(tr.dataset.id)));
  const acts = new Set([...state.selected].flatMap((e) => schedule()?.element_activities?.[e] ?? []));
  document.querySelectorAll("#gantt .row[data-aid]").forEach((r) => r.classList.toggle("sel", acts.has(r.dataset.aid)));
  $("#isolate").disabled = state.selected.size === 0;
}

function emit(source) {
  const detail = { selected: [...state.selected].sort(), isolated: state.isolated ? [...state.isolated].sort() : null, version: state.version, source };
  state.listeners.forEach((fn) => fn(detail));
  window.dispatchEvent(new CustomEvent("pmi:selection", { detail }));
}

// ---------- selection API (programmatic and UI)
function select(ids, { add = false, source = "api" } = {}) {
  const list = (Array.isArray(ids) ? ids : ids ? [ids] : []).filter((i) => state.meshes.has(i));
  if (!add) state.selected.clear();
  list.forEach((i) => (add && state.selected.has(i) && list.length === 1 ? state.selected.delete(i) : state.selected.add(i)));
  paint(); renderProps(); emit(source);
}
function isolate(ids) { const s = ids ?? [...state.selected]; state.isolated = s.length ? new Set(s) : null; paint(); emit("isolate"); }
function reset() {
  state.selected.clear(); state.isolated = null;
  document.querySelectorAll("#gantt .row.picked").forEach((r) => r.classList.remove("picked"));
  paint(); renderProps(); emit("reset");
}

const ray = new THREE.Raycaster(); const ptr = new THREE.Vector2(); let down = null;
canvas.addEventListener("pointerdown", (ev) => { down = [ev.clientX, ev.clientY]; });
canvas.addEventListener("pointerup", (ev) => {
  if (!down || Math.hypot(ev.clientX - down[0], ev.clientY - down[1]) > 4) return;   // ignore orbit drags
  const r = canvas.getBoundingClientRect();
  ptr.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hit = ray.intersectObjects([...state.meshes.values()].filter((m) => m.visible), false)[0];
  const multi = ev.ctrlKey || ev.metaKey || ev.shiftKey;
  if (hit) select(hit.object.userData.id, { add: multi, source: "mouse" });
  else if (!multi) select([], { source: "mouse" });
});

// ---------- table, properties, provenance
function renderTable() {
  const v = state.data.versions[state.version];
  $("#tbl tbody").innerHTML = v.elements.map((e) => `<tr data-id="${e.pmi_element_id}">
    <td><b>${e.pmi_element_id}</b></td><td>${e.structural_class}</td><td>${e.section}</td>
    <td><span class="badge ${e.revision_status}">${e.revision_status}</span></td>
    <td class="n">${fmt(e.gross_m3)}</td><td class="n">${fmt(e.net_m3, 4)}</td>
    <td class="n">${signed(e.delta_gross_vs_v1_m3)}</td><td class="n">${signed(e.delta_net_vs_v1_m3)}</td></tr>`).join("");
  const v1 = state.data.versions.V1;
  $("#tbl tfoot").innerHTML = `<tr><td colspan="4">Total ${state.version}</td><td class="n">${fmt(v.gross_total_m3)}</td><td class="n">${fmt(v.net_total_m3)}</td>
    <td class="n">${signed(v.gross_total_m3 - v1.gross_total_m3)}</td><td class="n">${signed(v.net_total_m3 - v1.net_total_m3)}</td></tr>`;
  document.querySelectorAll("#tbl tbody tr").forEach((tr) => tr.addEventListener("click", (ev) =>
    select(tr.dataset.id, { add: ev.ctrlKey || ev.metaKey || ev.shiftKey, source: "table" })));
}

function renderProps() {
  const ids = [...state.selected].sort();
  if (!ids.length) { $("#props").innerHTML = `<p class="muted">Select an element in the 3D view, the table or the Gantt (Ctrl+click for several).</p>`; return; }
  if (ids.length > 1) {
    $("#props").innerHTML = `<h2>${ids.length} elements selected</h2><p>${ids.join(", ")}</p>` + scheduleLinks(ids); return;
  }
  const e = elements().find((x) => x.pmi_element_id === ids[0]);
  const p = e.provenance;
  const x = state.identity[`${state.version}|${e.pmi_element_id}`] || {};
  const row = (k, v, prov) => `<dt>${k}</dt><dd>${v}${prov ? `<span class="prov">${prov}</span>` : ""}</dd>`;
  $("#props").innerHTML = `<h2>${e.pmi_element_id} · ${e.structural_class} <span class="badge ${e.revision_status}">${e.revision_status}</span></h2><dl>
    ${row("PMI element ID", e.pmi_element_id, p.pmi_element_id)}
    ${row("Speckle application ID", `<code>${e.application_id}</code>`, p.application_id)}
    ${row("Rhino object GUID", `<code>${e.rhino_guid}</code>`, "identical to application ID (verified S1, 9/9 elements, V1 and V2)")}
    ${row("Version reference", `<code>${e.speckle_reference}</code>`, "version-specific; not a permanent identity")}
    ${row("IFC GlobalId", x.ifc_global_id_computational ? `<code>${x.ifc_global_id_computational}</code>` : na(null),
      "DERIVED (compress of application ID); S4 computational IFC " + esc(x.computational_ifc_file || ""))}
    ${row("Official viewer object ID", esc(x.official_viewer_object_id || "UNVERIFIED"), "manual protocol; never inferred")}
    ${row("Storey", e.storey, p.storey)}
    ${row("Section", e.section, p.section)}
    ${row("Material", `${e.material} <span class="muted">(render: ${e.render_material})</span>`, p.material)}
    ${row("Gross volume", `${fmt(e.gross_m3, 4)} m³`, p.gross_m3)}
    ${row("Display-mesh volume", `${fmt(e.mesh_m3, 6)} m³`, "DERIVED by PMI: closed mesh, divergence theorem")}
    ${row("Net volume", `${fmt(e.net_m3, 4)} m³`, p.net_m3 + " · equals the S4 computational IFC solid volume")}
    ${row("Δ vs V1", `gross ${signed(e.delta_gross_vs_v1_m3)} · net ${signed(e.delta_net_vs_v1_m3)} m³`, "")}
    ${row("Revision", e.revision_status, p.revision_status)}
    ${row("Work package (S1 proposal)", `${e.proposed_work_package} <span class="muted">(proposed, not approved; not a PMI engine package)</span>`, "")}
  </dl>` + scheduleLinks(ids);
}

function scheduleLinks(ids) {
  const s = schedule();
  if (!scheduleReady()) return `<h3>Construction packages and activities</h3><p class="muted" id="links-empty">${esc(s?.message || NO_SCHEDULE)}</p>`;
  const byId = Object.fromEntries(s.activities.map((a) => [a.id, a]));
  const pk = [...new Set(ids.flatMap((i) => s.element_packages[i] ?? []))];
  const acts = [...new Set(ids.flatMap((i) => s.element_activities[i] ?? []))].map((i) => byId[i]);
  return `<h3>Construction packages and activities (engine output)</h3>
    <div>Packages: ${pk.length ? pk.map((p) => `<code>${esc(p)}</code>`).join(" ") : `<span class="muted">none linked</span>`}</div>
    <table class="mini" id="links"><thead><tr><th>Activity</th><th>Kind</th><th>Start</th><th>Finish</th></tr></thead><tbody>
    ${acts.map((a) => `<tr data-aid="${esc(a.id)}"><td><code>${esc(a.label || a.id)}</code></td><td>${esc(a.kind)}</td><td>${na(a.start)}</td><td>${na(a.finish)}</td></tr>`).join("")
      || `<tr><td colspan="4" class="muted">no activities linked</td></tr>`}</tbody></table>`;
}

// ---------- schedule: Gantt, playback, comparison
function timeline() {
  const s = schedule();
  if (!scheduleReady() || !s.summary.first_activity_start || !s.summary.last_activity_finish) return null;
  return [Date.parse(s.summary.first_activity_start), Date.parse(s.summary.last_activity_finish)];
}

function fmtTime(ms) {
  const tz = schedule()?.summary?.timezone;
  try {
    const f = new Intl.DateTimeFormat("en-GB", { timeZone: tz || "UTC", dateStyle: "medium", timeStyle: "short" });
    return `${f.format(new Date(ms))} ${tz ? esc(tz) : "UTC (engine timezone not provided)"}`;
  } catch { return new Date(ms).toISOString(); }
}

function renderSchedule() {
  const s = schedule();
  const banner = $("#schedbanner");
  stop();
  if (!scheduleReady()) {
    banner.className = s?.status === "REJECTED" ? "err" : "";
    banner.innerHTML = s?.status === "REJECTED" ? `<b>REJECTED</b> · ${esc(s.message)}` : esc(NO_SCHEDULE);
    $("#gantt").innerHTML = `<p class="muted empty">${esc(NO_SCHEDULE)}</p>`;
    state.playT = null;
    ["#play", "#reset-play", "#slider", "#speed"].forEach((q) => ($(q).disabled = true));
    $("#playdate").textContent = "—";
    renderResources(); paint(); return;
  }
  const sm = s.summary;
  banner.className = s.fixture ? "fixture" : "ok";
  banner.innerHTML = (s.fixture ? `<b>SYNTHETIC TEST FIXTURE — NOT PMI ENGINE OUTPUT</b> · ` : `<b>PMI engine output</b> (${esc(sm.contract_version)}) · `) +
    `${state.version} · proof ${esc(sm.proof_status)} / ${esc(sm.schedule_scope)} · source IFC <code>${esc(sm.source_ifc_sha256).slice(0, 12)}…</code> · ` +
    `approvals PENDING ${sm.pending_approvals} · real project eligible: ${String(sm.real_project_eligible)}` +
    (s.warnings.length ? ` · <b>${s.warnings.length} warning(s)</b>: ${esc(s.warnings.join("; "))}` : "");
  const [t0, t1] = timeline();
  const span = Math.max(1, t1 - t0);
  const byPk = new Map();
  for (const a of s.activities) { if (!byPk.has(a.package_id)) byPk.set(a.package_id, []); byPk.get(a.package_id).push(a); }
  let html = `<div class="axis"><span>${fmtTime(t0)}</span><span>${fmtTime(t1)}</span></div>`;
  for (const [pk, acts] of byPk) {
    const els = s.packages.find((p) => p.id === pk)?.element_ids ?? [];
    html += `<div class="pkg" data-pk="${esc(pk)}">Package <code>${esc(pk ?? "none")}</code> · elements ${esc(els.join(", ") || "none")}</div>`;
    for (const a of acts.slice().sort((x, y) => Date.parse(x.start) - Date.parse(y.start))) {
      const has = a.start && a.finish;
      const l = has ? ((Date.parse(a.start) - t0) / span) * 100 : 0, w = has ? Math.max(.3, ((Date.parse(a.finish) - Date.parse(a.start)) / span) * 100) : 0;
      html += `<div class="row" data-aid="${esc(a.id)}" title="${esc(a.id)}"><div class="lab"><code>${esc(a.label || a.id)}</code> <span class="muted">${esc(a.kind)} · ${esc(a.element_ids.join(", ") || "no element link")}</span></div>
        <div class="track">${has ? `<div class="bar ${esc(a.kind)} ${a.cpm_critical ? "crit" : ""}" style="left:${l}%;width:${w}%"></div>` : `<span class="muted">dates not available</span>`}</div></div>`;
    }
  }
  html += `<div class="cursor" id="cursor"></div>`;
  $("#gantt").innerHTML = html;
  document.querySelectorAll("#gantt .row[data-aid]").forEach((r) => r.addEventListener("click", (ev) => selectActivities([r.dataset.aid], ev.ctrlKey || ev.metaKey || ev.shiftKey)));
  ["#play", "#reset-play", "#slider", "#speed"].forEach((q) => ($(q).disabled = false));
  setTime(t0);
}

function selectActivities(aids, add = false) {
  const s = schedule(); if (!scheduleReady()) return;
  const els = s.activities.filter((a) => aids.includes(a.id)).flatMap((a) => a.element_ids);
  select(els, { add, source: "gantt" });
  document.querySelectorAll("#gantt .row[data-aid]").forEach((r) => r.classList.toggle("picked", aids.includes(r.dataset.aid)));
}

function setTime(ms) {
  const tl = timeline(); if (!tl) return;
  state.playT = Math.min(Math.max(ms, tl[0]), tl[1]);
  const frac = (state.playT - tl[0]) / Math.max(1, tl[1] - tl[0]);
  $("#slider").value = String(Math.round(frac * 1000));
  $("#playdate").textContent = fmtTime(state.playT);
  const c = $("#cursor"); if (c) c.style.left = `calc(16px + var(--lab) + (100% - var(--lab) - 32px) * ${frac})`;   // 16px = #gantt padding
  paint();
  renderResources();
}
function renderResources() {
  const s = schedule();
  const ledger = scheduleReady() ? s.summary.resource_occupancy : null;
  const cap = scheduleReady() ? s.summary.resource_input || {} : {};
  if (!ledger || !ledger.length) {
    $("#resources").innerHTML = `<h3>Resource usage</h3><p class="muted" id="resources-empty">${scheduleReady() ? "not available in this engine output" : esc(NO_SCHEDULE)}</p>`;
    return;
  }
  const t = state.playT;
  const ids = [...new Set(ledger.map((r) => r.resource_id))].sort();
  const rows = ids.map((rid) => {
    const rs = ledger.filter((r) => r.resource_id === rid);
    const now = t === null ? null : rs.filter((r) => Date.parse(r.start) <= t && t < Date.parse(r.finish)).reduce((a, r) => a + r.demand, 0);
    const c = cap[rid]?.capacity;
    return `<tr data-rid="${esc(rid)}"><td><code>${esc(rid)}</code></td><td class="n">${c ?? `<span class="muted">not available</span>`}</td>
      <td class="n">${now ?? "—"}</td><td class="n">${rs.length}</td><td>${esc(rs[0].unit ?? "")}</td></tr>`;
  }).join("");
  $("#resources").innerHTML = `<h3>Resource usage (engine occupancy ledger)</h3><table class="mini"><thead><tr><th>Resource</th>
    <th class="n">Capacity</th><th class="n">Demand at playback time</th><th class="n">Ledger rows</th><th>Unit</th></tr></thead><tbody>${rows}</tbody></table>
    <p class="muted">Demand = sum of engine ledger rows active at the playback time; capacity from engine resource input.</p>`;
}
function stop() { state.playing = false; clearInterval(state.playTimer); $("#play").textContent = "▶ Play"; }
function play() {
  const tl = timeline(); if (!tl) return;
  if (state.playing) return stop();
  if (state.playT >= tl[1]) setTime(tl[0]);
  state.playing = true; $("#play").textContent = "❚❚ Pause";
  state.playTimer = setInterval(() => {
    const hoursPerSecond = Number($("#speed").value);
    setTime(state.playT + hoursPerSecond * 3600e3 / 10);
    if (state.playT >= tl[1]) stop();
  }, 100);
}

async function renderComparison() {
  const r = await (await fetch("/api/schedule/compare")).json();
  if (!r.rows.length) { $("#compare").innerHTML = `<h3>Programme and cost: V1 vs V2</h3><p class="muted" id="compare-empty">${esc(NO_SCHEDULE)}</p>`; return; }
  const v = (x) => (x === null || x === undefined ? `<span class="muted">not available</span>` : typeof x === "number" ? x.toLocaleString("en-GB") : esc(x));
  $("#compare").innerHTML = `<h3>Programme and cost: V1 vs V2 ${r.fixture ? `<span class="badge DIRECT">SYNTHETIC FIXTURE</span>` : ""}</h3>
    <table class="mini"><thead><tr><th>Engine value</th><th class="n">V1 (${esc(r.V1_status)})</th><th class="n">V2 (${esc(r.V2_status)})</th><th class="n">V2 − V1</th></tr></thead><tbody>
    ${r.rows.map((x) => `<tr data-metric="${esc(x.metric)}"><td>${esc(x.metric)}</td><td class="n">${v(x.V1)}</td><td class="n">${v(x.V2)}</td><td class="n">${v(x.difference)}</td></tr>`).join("")}
    </tbody></table><p class="muted">Only values produced by the PMI engine are shown; nothing is estimated here. Missing values stay unavailable.</p>`;
}

async function loadSchedules() {
  for (const v of ["V1", "V2"]) state.schedules[v] = await (await fetch(`/api/schedule?version=${v}`)).json();
}

// ---------- source labelling, version switching
function sourceBar(d, extra = "") {
  const live = d.served_source === "LIVE_API_RETRIEVAL";
  const bar = $("#sourcebar");
  bar.className = live ? "live" : "";
  const v = d.versions[state.version];
  bar.innerHTML = `<b>${live ? "LIVE API RETRIEVAL" : "CACHED DEMONSTRATION SNAPSHOT"}</b> · retrieved ${d.source.retrieved_at_utc} via
    <code>${d.source.method}</code> · ${state.version} = <code>${v.version_id}</code> (${v.representation}, <code>${v.referenced_object}</code>) ·
    inventory SHA-256 <code>${v.inventory_sha256.slice(0, 12)}…</code> ${extra}`;
}

function apply(d, extra) {
  state.data = d;
  $("#pid").textContent = d.source.project_id; $("#mid").textContent = d.source.model_id;
  $("#v1id").textContent = d.versions.V1.version_id; $("#v2id").textContent = d.versions.V2.version_id;
  setVersion(state.version, extra);
}

function setVersion(v, extra = "") {
  state.version = v;
  state.isolated = null;
  document.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === v)));
  $("#speckle").href = state.data.versions[v].viewer_url;
  sourceBar(state.data, extra); renderTable(); buildScene(); renderSchedule(); renderProps(); emit("version");
}

async function loadEngineering() {
  const r = await (await fetch("/api/engineering")).json();
  if (r.status !== "RECEIVED") { $("#eng").innerHTML = `<h2>Engineering configuration</h2><span class="muted">${r.message}</span>`; return; }
  const ok = r.validation.identifiers_valid;
  $("#eng").innerHTML = `<h2>Engineering configuration <span class="badge ${ok ? "UNCHANGED" : "DIRECT"}">${ok ? "IDs match S1" : "ID MISMATCH"}</span></h2>
    <div class="muted">Received <code>${r.file}</code> · displayed as <b>HYPOTHETICAL, NOT APPROVED</b></div>
    <pre style="white-space:pre-wrap;font-size:11px">${JSON.stringify(r.validation.checks, null, 1)}</pre>`;
}

document.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => setVersion(b.dataset.v)));
$("#ghost").addEventListener("change", buildScene);
$("#playcolors").addEventListener("change", paint);
$("#isolate").addEventListener("click", () => isolate());
$("#reset").addEventListener("click", reset);
$("#play").addEventListener("click", play);
$("#reset-play").addEventListener("click", () => { stop(); const tl = timeline(); if (tl) setTime(tl[0]); });
$("#slider").addEventListener("input", () => { const tl = timeline(); if (tl) setTime(tl[0] + (Number($("#slider").value) / 1000) * (tl[1] - tl[0])); });
$("#refresh").addEventListener("click", async () => {
  const btn = $("#refresh"); btn.disabled = true; btn.textContent = "Retrieving V1 + V2 from Speckle…";
  try {
    const r = await fetch("/api/refresh", { method: "POST" });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || r.statusText);
    apply(d);
  } catch (err) {
    $("#sourcebar").className = "err";
    $("#sourcebar").innerHTML += ` · <b>Live refresh failed:</b> ${String(err.message).replace(/</g, "&lt;")} — still showing the previous data.`;
  } finally { btn.disabled = false; btn.textContent = "Refresh live from Speckle"; }
});

// ---------- public control API for the PMI renderer (programmatic selection / highlight / isolation / events)
window.PMI = {
  select: (ids, opts) => select(ids, opts), isolate: (ids) => isolate(ids), reset: () => reset(),
  setVersion: (v) => setVersion(v), selectActivities: (aids, add) => selectActivities(aids, add), setTime: (ms) => setTime(ms),
  play: () => play(), stop: () => stop(),
  on: (fn) => { state.listeners.add(fn); return () => state.listeners.delete(fn); },
  state: () => ({ version: state.version, selected: [...state.selected].sort(), isolated: state.isolated ? [...state.isolated].sort() : null,
    visible: [...state.meshes].filter(([, m]) => m.visible).map(([k]) => k).sort(),
    meshKeys: Object.fromEntries([...state.meshes].map(([k, m]) => [k, m.userData.applicationId])),
    playStates: Object.fromEntries([...state.meshes].map(([k, m]) => [k, m.userData.playState])), playT: state.playT,
    playing: state.playing, schedule: state.schedules[state.version], timeline: timeline() }),
  elementStates: (t) => elementStates(schedule(), t), NO_SCHEDULE,
};

resize();
const q = new URLSearchParams(location.search);            // optional deep link: ?v=V1|V2&select=C01&ghost=1
if (q.get("v") === "V1" || q.get("v") === "V2") state.version = q.get("v");
if (q.get("ghost") === "1") $("#ghost").checked = true;
for (const r of await (await fetch("/api/identity")).json()) state.identity[`${r.version_label}|${r.pmi_element_id}`] = r;
await loadSchedules();
apply(await (await fetch("/api/dataset?source=cache")).json());   // always start from the cached snapshot
if (q.get("select")) select(q.get("select").split(","));
await renderComparison();
await loadEngineering();
window.PMI.ready = true;
window.dispatchEvent(new Event("pmi:ready"));
if (q.get("selftest") === "1") import("./selftest.js");
