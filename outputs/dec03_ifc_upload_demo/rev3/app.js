"use strict";

const $ = id => document.getElementById(id);
const parts = ["original", "revised"];
const categories = ["modified", "unresolved", "added", "removed", "metadata_only", "unchanged"];
const colors = {modified:"#e7923b",added:"#349663",removed:"#bc4352",metadata_only:"#5686a9",unresolved:"#7656a7",unchanged:"#a1abba"};
const label = key => key.replaceAll("_", " ");
const limit = 12 * 1024 * 1024;
const viewer = $("viewer");
let report, selected, running, pointerEvents, drawVersion = 0;

function node(tag, value) {
  const el = document.createElement(tag);
  if (value !== undefined) el.textContent = value;
  return el;
}

function status(value, error = false) {
  $("status").textContent = value;
  $("status").classList.toggle("error", error);
}

function info(side, text) {
  $(side + "-info").textContent = text;
}

for (const side of parts) {
  $(side).addEventListener("change", () => {
    const file = $(side).files[0];
    info(side, file ? `${file.name} · ${file.size.toLocaleString()} bytes` : "IFC2X3 · up to 12 MiB");
  });
}

function fill(select, values, placeholder) {
  select.replaceChildren(new Option(placeholder, ""), ...values.map(value => new Option(label(value), value)));
}

function clearResult() {
  drawVersion++;
  pointerEvents?.abort();
  report = selected = null;
  $("results").hidden = true;
  $("isolate").checked = false;
  $("side").value = "overlay";
  $("rows").replaceChildren();
  $("detail").replaceChildren(node("p", "Select a row or a model element to inspect its evidence."));
  if (viewer.data) Plotly.purge(viewer);
  viewer.replaceChildren();
}

$("upload").addEventListener("reset", () => {
  running?.abort();
  running = null;
  $("analyze").disabled = false;
  for (const side of parts) info(side, "IFC2X3 · up to 12 MiB");
  clearResult();
  status("Choose the original and revised IFC files.");
});

function currentRows() {
  const cls = $("class").value, cat = $("category").value, isolate = $("isolate").checked;
  return report.rows.filter(row => (!cls || row.ifc_class === cls) && (!cat || row.category === cat)
      && (!isolate || row.category !== "unchanged"));
}

function appendMesh(trace, mesh) {
  const offset = trace.x.length;
  for (const [x,y,z] of mesh.vertices) {
    trace.x.push(x); trace.y.push(y); trace.z.push(z);
  }
  for (const [a,b,c] of mesh.faces) {
    trace.i.push(a+offset); trace.j.push(b+offset); trace.k.push(c+offset);
  }
}

function traces(rows) {
  const groups = new Map(), view = $("side").value;
  for (const row of rows) {
    const gid = row.global_id;
    const original = report.meshes.original[gid], revised = report.meshes.revised[gid];
    const chosen = view === "original" ? original : view === "revised" ? revised : revised || original;
    const before = view === "overlay" && original && revised && (row.changes.geometry || row.changes.placement);
    for (const [mesh, ghost] of [[chosen,false],[before && original,true]]) {
      if (!mesh) continue;
      const color = gid === selected ? "#008b87" : colors[row.category];
      const opacity = ghost ? .28 : row.category === "unchanged" && view === "overlay" ? .62 : 1;
      const key = `${gid}/${ghost}`;
      if (!groups.has(key)) groups.set(key, {type:"mesh3d",color,opacity,x:[],y:[],z:[],i:[],j:[],k:[],meta:gid,
        flatshading:true,hovertemplate:"%{meta}<extra></extra>"});
      appendMesh(groups.get(key), mesh);
    }
  }
  return [...groups.values()];
}

function framing(meshes) {
  const axes = ["x","y","z"];
  const bounds = axes.map(axis => {
    let min = Infinity, max = -Infinity;
    for (const mesh of meshes) for (const value of mesh[axis]) {
      min = Math.min(min,value); max = Math.max(max,value);
    }
    return meshes.length ? [min,max] : [-.5,.5];
  });
  const spans = bounds.map(([min,max]) => max-min);
  const total = Math.max(...spans) || 1;
  const aspectratio = Object.fromEntries(axes.map((axis,i) => [axis, Math.max(.015, spans[i]/total)]));
  const scale = Math.min(1.2, Math.max(.85, viewer.clientHeight / (viewer.clientWidth || 1) + .4));
  const camera = {eye:{x:1.55*scale,y:-1.55*scale,z:1.15*scale}, center:{x:0,y:0,z:0}, up:{x:0,y:0,z:1}};
  const ranges = Object.fromEntries(axes.map((axis,i) => {
    const [min,max] = bounds[i], padding = Math.max(total*.012, spans[i]*.06);
    return [axis,{range:[min-padding,max+padding], visible:false}];
  }));
  return {aspectratio,camera,ranges};
}

async function draw() {
  const version = ++drawVersion;
  const visible = traces(currentRows());
  if (!visible.length && !viewer.data) {
    viewer.replaceChildren(node("p", "No drawable geometry for this selection."));
    return;
  }
  const {aspectratio,camera,ranges} = framing(visible);
  await Plotly.react(viewer, visible, {
    showlegend:false, margin:{l:0,r:0,b:0,t:0}, paper_bgcolor:"#f1f6fa",
    scene:{aspectmode:"manual", aspectratio, bgcolor:"#f1f6fa", camera,
      xaxis:ranges.x, yaxis:ranges.y, zaxis:ranges.z},
    annotations:visible.length ? [] : [{text:"No drawable geometry for this selection.",showarrow:false,x:.5,y:.5}],
    uirevision:[$("side").value,$("class").value,$("category").value,$("isolate").checked].join("/"),
  }, {responsive:true, scrollZoom:true, displaylogo:false});
  if (version !== drawVersion) return;
  let hovered = null, pressed = null;
  for (const event of ["plotly_click","plotly_hover","plotly_unhover"]) viewer.removeAllListeners(event);
  const identity = event => viewer.data[event.points?.[0]?.curveNumber]?.meta;
  const pick = gid => { if (gid && gid !== selected && report?.rows.some(row => row.global_id === gid)) choose(gid, true); };
  viewer.on("plotly_click", event => pick(identity(event)));
  viewer.on("plotly_hover", event => { hovered = identity(event); });
  viewer.on("plotly_unhover", () => { hovered = null; });
  pointerEvents?.abort();
  pointerEvents = new AbortController();
  const capture = {capture:true, signal:pointerEvents.signal};
  viewer.addEventListener("pointerdown", event => {
    pressed = event.button === 0 && hovered && !event.target.closest(".modebar") ?
      {x:event.clientX,y:event.clientY,gid:hovered} : null;
  }, capture);
  viewer.addEventListener("pointerup", event => {
    if (pressed && Math.hypot(event.clientX-pressed.x,event.clientY-pressed.y) < 4) {
      const gid = pressed.gid;
      requestAnimationFrame(() => { if (version === drawVersion) pick(gid); });
    }
    pressed = null;
  }, capture);
}

function text(value) {
  if (value === undefined || value === null) return "—";
  return typeof value === "object" ? JSON.stringify(value, null, 2) : String(value);
}

function detail() {
  const row = report.rows.find(item => item.global_id === selected);
  $("detail").replaceChildren();
  $("detail").scrollTop = 0;
  if (!row) {
    $("detail").append(node("p", "Select a row or a model element to inspect its evidence."));
    return;
  }
  $("detail").append(node("h2", row.revised_name || row.original_name || row.global_id),
      node("p", `${row.global_id} · ${row.ifc_class} · ${row.confidence}`));
  const priority = ["authored_quantities","properties","geometry","placement","material"];
  const order = channel => priority.includes(channel) ? priority.indexOf(channel) : priority.length;
  for (const [channel, changes] of Object.entries(row.changes).sort(([a],[b]) => order(a)-order(b))) {
    $("detail").append(node("h3", label(channel)));
    if (report.evidence_sources[channel]) $("detail").append(node("p", report.evidence_sources[channel]));
    for (const change of changes) {
      const result = change.difference === undefined ? "" : ` · Δ ${change.difference}${change.percent === undefined ? "" : ` (${change.percent}%)`}`;
      const el = node("p", `${change.field}\n${text(change.original)} → ${text(change.revised)}${result}`);
      el.className = "detail-line";
      $("detail").append(el);
    }
  }
  if (Object.keys(row.diagnostics).length) $("detail").append(node("pre", text(row.diagnostics)));
  if (row.potential_reviews.length) $("detail").append(node("p", "Potential engineering review · " + row.potential_reviews.join(" ")));
  const accordion = node("details");
  accordion.append(node("summary", "Original and revised evidence"), node("pre", text({original:row.original_values,revised:row.revised_values})));
  $("detail").append(accordion);
}

function renderRows() {
  const rows = currentRows().sort((a,b) => categories.indexOf(a.category) - categories.indexOf(b.category));
  $("row-count").textContent = `${rows.length} elements`;
  $("rows").replaceChildren(...rows.map(row => {
    const tr = node("tr"), button = node("button", row.original_name === row.revised_name ?
      row.revised_name || row.global_id : `${row.original_name || "—"} / ${row.revised_name || "—"}`);
    button.type = "button";
    button.dataset.gid = row.global_id;
    button.onclick = () => choose(row.global_id);
    tr.classList.toggle("selected", row.global_id === selected);
    const name = node("td"); name.append(button);
    tr.append(name, node("td", label(row.category)), node("td", `${row.ifc_class} · ${row.global_id}`));
    return tr;
  }));
}

function choose(gid, fromViewer = false) {
  selected = gid;
  for (const button of $("rows").querySelectorAll("button")) {
    button.closest("tr").classList.toggle("selected", button.dataset.gid === gid);
    if (fromViewer && button.dataset.gid === gid) button.scrollIntoView({block:"nearest"});
  }
  detail();
  draw().catch(error => status(error.message, true));
}

for (const id of ["side","class","category","isolate"]) $(id).onchange = () => {
  if (!currentRows().some(row => row.global_id === selected)) selected = null;
  renderRows(); detail(); draw().catch(error => status(error.message, true));
};
$("clear").onclick = () => choose(null);
$("fit").onclick = () => {
  if (!report || !viewer.data) return;
  const {aspectratio,camera,ranges} = framing(viewer.data);
  Plotly.relayout(viewer, {"scene.camera":camera,"scene.aspectratio":aspectratio,
    "scene.xaxis.range":ranges.x.range,"scene.yaxis.range":ranges.y.range,"scene.zaxis.range":ranges.z.range})
    .catch(error => status(error.message, true));
};

$("upload").addEventListener("submit", async event => {
  event.preventDefault();
  const [a,b] = parts.map(id => $(id).files[0]);
  if (!a || !b || [a,b].some(file => file.size < 1 || file.size > limit || !/\.ifc$/i.test(file.name))) {
    status("Choose two nonempty .ifc files up to 12 MiB each.", true);
    return;
  }
  running?.abort();
  const request = new AbortController();
  running = request;
  clearResult();
  $("analyze").disabled = true;
  status("Uploading, parsing and generating model geometry…");
  const start = performance.now();
  const length = new DataView(new ArrayBuffer(4));
  length.setUint32(0, a.size);
  try {
    const reply = await fetch("/analyze", {method:"POST", signal:request.signal,
      headers:{"Content-Type":"application/octet-stream","X-Original-Name":encodeURIComponent(a.name),
        "X-Revised-Name":encodeURIComponent(b.name)},body:new Blob([length.buffer,a,b])});
    const output = await reply.json();
    if (running !== request) return;
    if (!reply.ok) throw new Error(output.error || "Model analysis failed.");
    report = output;
    for (const side of parts) info(side, `${report[side].name} · ${report[side].bytes.toLocaleString()} bytes · ${report[side].schema}`);
    fill($("class"), [...new Set(report.rows.map(row => row.ifc_class))].sort(), "All classes");
    fill($("category"), categories, "All categories");
    $("stats").replaceChildren(...categories.map(key => node("span", `${report.counts[key] || 0} ${label(key)}`)));
    $("results").hidden = false;
    renderRows();
    const viewerStart = performance.now();
    await draw();
    if (running !== request) return;
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    if (running !== request) return;
    report.timings.viewer_seconds = (performance.now() - viewerStart) / 1000;
    report.timings.upload_to_visible_seconds = (performance.now() - start) / 1000;
    status(`Comparison ready in ${report.timings.upload_to_visible_seconds.toFixed(2)} s · Geometry unavailable for ${report.original.geometry_failures} original and ${report.revised.geometry_failures} revised elements.`);
  } catch (error) {
    if (running === request) status(error.message, true);
  } finally {
    if (running === request) {
      $("analyze").disabled = false;
      running = null;
    }
  }
});

$("download").onclick = () => {
  const {meshes, ...evidence} = report;
  const url = URL.createObjectURL(new Blob([JSON.stringify(evidence,null,2)], {type:"application/json"}));
  const link = node("a"); link.href = url; link.download = "PMI_IFC_comparison.json"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

let planningRequest = 0;
const views = {model:"workspace",planning:"planning",ai:"research"};

async function checkPlanning() {
  const request = ++planningRequest;
  const frame = $("r0-frame"), open = $("open-r0"), message = $("planning-status");
  frame.hidden = open.hidden = true;
  message.textContent = "Checking authenticated R0…";
  try {
    const response = await fetch("/planning-status", {cache:"no-store"});
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (request !== planningRequest) return;
    message.textContent = result.message;
    if (result.ready === true && result.url === open.href) {
      if (frame.getAttribute("src") !== result.url) frame.src = result.url;
      frame.hidden = open.hidden = false;
    } else {
      frame.removeAttribute("src");
    }
  } catch {
    if (request !== planningRequest) return;
    frame.removeAttribute("src");
    message.textContent = "Planning status could not be checked. Use the jury launcher or the saved planning evidence.";
  }
}

for (const [key,section] of Object.entries(views)) {
  $(key+"-nav").onclick = () => {
    planningRequest++;
    for (const [other,target] of Object.entries(views)) {
      $(target).hidden = other !== key;
      $(other+"-nav").setAttribute("aria-pressed", String(other === key));
    }
    if (key === "model" && viewer.data) Plotly.Plots.resize(viewer);
    if (section === "planning") return checkPlanning();
  };
}
$("planning-retry").onclick = checkPlanning;
$("ai-design").onerror = () => { $("ai-status").hidden = false; };
