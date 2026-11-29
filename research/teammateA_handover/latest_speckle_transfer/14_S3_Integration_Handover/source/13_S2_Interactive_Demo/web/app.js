// S2 interactive Speckle-to-PMI demo. Data comes only from the local S2 server (/api/*); no token reaches the browser.
import * as THREE from "three";
import { OrbitControls } from "./vendor/three-0.170.0/OrbitControls.js";

const COLORS = { DIRECT: 0xd6453d, INDIRECT: 0xe8a33d, UNCHANGED: 0x4f8f6f, REFERENCE: 0x8a94a6 };
const state = { data: null, version: "V2", selected: null, meshes: new Map(), ghost: null };
const $ = (s) => document.querySelector(s);
const fmt = (x, d = 3) => (x === null || x === undefined ? "—" : Number(x).toFixed(d));
const signed = (x) => (Math.abs(x) < 5e-7 ? `<span class="muted">0</span>` :
  `<span class="${x > 0 ? "pos" : "neg"}">${x > 0 ? "+" : "−"}${Math.abs(x).toFixed(4)}</span>`);

// ---------- three.js scene (Speckle z-up, metres)
const canvas = $("#c");
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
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

function buildScene() {
  group.clear(); state.meshes.clear();
  const v = state.data.versions[state.version];
  for (const e of v.elements) {
    const color = COLORS[e.revision_status] ?? 0x999999;
    const mesh = new THREE.Mesh(geometryOf(e.geometry), new THREE.MeshStandardMaterial({ color, roughness: .75, transparent: true, opacity: e.structural_class === "SLAB" ? .55 : .95 }));
    mesh.userData = { id: e.pmi_element_id, base: color };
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
      lines.renderOrder = 10;                                  // V1 columns sit inside V2 columns: draw on top
      state.ghost.add(lines);
    }
    scene.add(state.ghost);
  }
  paintSelection();
}

function paintSelection() {
  for (const [id, m] of state.meshes) {
    const sel = id === state.selected;
    m.material.emissive = new THREE.Color(sel ? 0x2f5bea : 0x000000);
    m.material.emissiveIntensity = sel ? .55 : 0;
  }
  document.querySelectorAll("#tbl tbody tr").forEach((tr) => tr.classList.toggle("sel", tr.dataset.id === state.selected));
}

const ray = new THREE.Raycaster(); const ptr = new THREE.Vector2(); let down = null;
canvas.addEventListener("pointerdown", (ev) => { down = [ev.clientX, ev.clientY]; });
canvas.addEventListener("pointerup", (ev) => {
  if (!down || Math.hypot(ev.clientX - down[0], ev.clientY - down[1]) > 4) return;   // ignore orbit drags
  const r = canvas.getBoundingClientRect();
  ptr.set(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  ray.setFromCamera(ptr, camera);
  const hit = ray.intersectObjects([...state.meshes.values()], false)[0];
  select(hit ? hit.object.userData.id : null);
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
  document.querySelectorAll("#tbl tbody tr").forEach((tr) => tr.addEventListener("click", () => select(tr.dataset.id)));
}

function select(id) {
  state.selected = id; paintSelection();
  const e = state.data.versions[state.version].elements.find((x) => x.pmi_element_id === id);
  if (!e) { $("#props").innerHTML = `<p class="muted">Select an element in the 3D view or the table.</p>`; return; }
  const p = e.provenance;
  const row = (k, v, prov) => `<dt>${k}</dt><dd>${v}${prov ? `<span class="prov">${prov}</span>` : ""}</dd>`;
  $("#props").innerHTML = `<h2>${e.pmi_element_id} · ${e.structural_class} <span class="badge ${e.revision_status}">${e.revision_status}</span></h2><dl>
    ${row("PMI element ID", e.pmi_element_id, p.pmi_element_id)}
    ${row("Speckle application ID", `<code>${e.application_id}</code>`, p.application_id)}
    ${row("Rhino object GUID", `<code>${e.rhino_guid}</code>`, "identical to application ID (verified S1, 9/9 elements, V1 and V2)")}
    ${row("Version reference", `<code>${e.speckle_reference}</code>`, "version-specific; not a permanent identity")}
    ${row("IFC GlobalId", "<span class='muted'>not available</span>", p.ifc_global_id)}
    ${row("Storey", e.storey, p.storey)}
    ${row("Section", e.section, p.section)}
    ${row("Material", `${e.material} <span class="muted">(render: ${e.render_material})</span>`, p.material)}
    ${row("Gross volume", `${fmt(e.gross_m3, 4)} m³`, p.gross_m3)}
    ${row("Display-mesh volume", `${fmt(e.mesh_m3, 6)} m³`, "DERIVED by PMI: closed mesh, divergence theorem")}
    ${row("Net volume", `${fmt(e.net_m3, 4)} m³`, p.net_m3)}
    ${row("Δ vs V1", `gross ${signed(e.delta_gross_vs_v1_m3)} · net ${signed(e.delta_net_vs_v1_m3)} m³`, "")}
    ${row("Revision", e.revision_status, p.revision_status)}
    ${row("Work package", `${e.proposed_work_package} <span class="muted">(proposed, not approved)</span>`, "")}
  </dl>`;
}

// ---------- data loading and source labelling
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
  document.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.v === v)));
  $("#speckle").href = state.data.versions[v].viewer_url;
  sourceBar(state.data, extra); renderTable(); buildScene(); select(state.selected);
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

resize();
// Always start from the cached snapshot; LIVE data is only shown after "Refresh live from Speckle" in this session.
const q = new URLSearchParams(location.search);            // optional deep link: ?v=V1|V2&select=C01&ghost=1
if (q.get("v") === "V1" || q.get("v") === "V2") state.version = q.get("v");
if (q.get("ghost") === "1") $("#ghost").checked = true;
apply(await (await fetch("/api/dataset?source=cache")).json());
if (q.get("select")) select(q.get("select"));
loadEngineering();
