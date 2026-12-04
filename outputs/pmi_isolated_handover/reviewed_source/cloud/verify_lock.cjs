const fs = require("node:fs");
const read = p => JSON.parse(fs.readFileSync(p,"utf8").replace(/^\uFEFF/,""));
const lock = read("package-lock.json"), proof = read("toolchain_verified.json");
for (const [name, expected] of Object.entries(proof)) {
  const item = lock.packages["node_modules/" + name];
  if (!item || item.integrity !== expected.integrity || item.version !== expected.version) throw Error(name+" lock fingerprint mismatch");
  console.log("Verified lock: " + name + " " + item.version);
}
