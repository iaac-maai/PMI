// Exercise the real interface script against mocked DOM and readiness replies.
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const path = require("node:path");
const elements = new Map();
const get = id => {
  if (!elements.has(id)) elements.set(id, {
    hidden: true, clientHeight: 470, clientWidth: 720,
    setAttribute(name, val) { this[name] = val; },
    getAttribute(name) { return this[name]; },
    removeAttribute(name) { delete this[name]; },
    addEventListener() {},
  });
  return elements.get(id);
};
get("open-r0").href = "http://127.0.0.1:8765/";
let result, resized = false, fitted;
const context = vm.createContext({
  document: {getElementById: get},
  fetch: async () => ({ok:true, json:async () => result}),
  Plotly: {Plots:{resize() { resized = true; }},
    relayout(_viewer, layout) { fitted = layout; return Promise.resolve(); }},
});
vm.runInContext(fs.readFileSync(path.join(__dirname, "app.js"), "utf8"), context);

(async () => {
  result = {ready:false, message:"Authenticated R0 is unavailable."};
  await get("planning-nav").onclick();
  assert.equal(get("planning").hidden, false);
  assert.equal(get("r0-frame").hidden, true);
  assert.match(get("planning-status").textContent, /unavailable/);
  result = {ready:true, url:"http://127.0.0.1:8771/", message:"unexpected service"};
  await get("planning-retry").onclick();
  assert.equal(get("r0-frame").hidden, true);
  result = {ready:true, url:get("open-r0").href, message:"Authenticated R0 replay is ready."};
  await get("planning-retry").onclick();
  assert.equal(get("r0-frame").src, get("open-r0").href);
  assert.equal(get("r0-frame").hidden, false);
  get("ai-nav").onclick();
  assert.equal(get("research").hidden, false);
  assert.equal(get("planning").hidden, true);
  get("ai-design").onerror();
  assert.equal(get("ai-status").hidden, false);
  get("viewer").data = [{x:[-10,15],y:[20,20],z:[1,3]}];
  get("model-nav").onclick();
  assert.equal(get("workspace").hidden, false);
  assert.equal(get("research").hidden, true);
  assert.equal(resized, true);
  vm.runInContext("report = {}", context);
  get("fit").onclick();
  assert.ok(fitted["scene.xaxis.range"][0] < -10 && fitted["scene.xaxis.range"][1] > 15);
  assert.ok(fitted["scene.yaxis.range"][1] > fitted["scene.yaxis.range"][0]);
  assert.equal(vm.runInContext("categories.at(-1)", context), "unchanged");
  console.log("Model Intelligence, Planning ready/unavailable/wrong port, AI Research, Fit Model and row ordering passed.");
})().catch(error => { console.error(error); process.exitCode = 1; });
