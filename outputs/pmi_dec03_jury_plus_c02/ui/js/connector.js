/* Connector browser workspace: /?connector=<project_key> loads the project's active revision through the NORMAL upload workflow.
   The stored baseline and revision bytes are fetched from the local server, verified against their SHA-256, placed into the same
   file inputs a person would use, and the existing "Analyze revisions" form is submitted. Nothing is injected into the application state. */
(() => {
  const key = new URLSearchParams(location.search).get("connector");
  if (!key || !/^[a-f0-9]{32}$/.test(key)) return;
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const banner = document.createElement("div");
  banner.setAttribute("role", "status");
  banner.style.cssText = "position:fixed;right:16px;bottom:44px;z-index:9999;max-width:420px;background:#FAF9F5;border:1px solid #173CCB;border-left:5px solid #EF382D;padding:10px 14px;font:13px/1.4 system-ui,sans-serif;color:#0E1A4D;box-shadow:0 2px 10px rgba(14,26,77,.18)";
  const say = (text, bad) => { banner.textContent = text; banner.style.borderLeftColor = bad ? "#B3261E" : "#173CCB"; if (!banner.isConnected) document.body.append(banner); };
  const hex = async buf => [...new Uint8Array(await crypto.subtle.digest("SHA-256", buf))].map(b => b.toString(16).padStart(2, "0")).join("");

  async function activate() {
    say("Connector project: waiting for the active revision…");
    let info = null;
    for (let i = 0; i < 40 && !info; i++) {
      const reply = await fetch(`/api/v1/connector/projects/${key}/active`);
      if (reply.ok) info = await reply.json();
      else if (reply.status === 404 && (await reply.json().catch(() => ({}))).code === "no_active_revision") await sleep(2000);
      else throw new Error(`Connector project unavailable (service ${reply.status}).`);
    }
    if (!info) throw new Error("No revision finished analysis within 80 s. Check the operation status.");
    const files = [];
    for (const side of ["baseline", "revised"]) {
      const reply = await fetch(info[side].url);
      if (!reply.ok) throw new Error(`Could not read the stored ${side} model (service ${reply.status}).`);
      const buf = await reply.arrayBuffer();
      if (await hex(buf) !== info[side].sha256) throw new Error(`The stored ${side} model does not match its registered fingerprint.`);
      files.push(new File([buf], info[side].file_name, { type: "application/octet-stream" }));
    }
    document.getElementById("nav-enter")?.click();
    for (const [id, file] of [["original", files[0]], ["revised", files[1]]]) {
      const input = document.getElementById(id), transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      input.dispatchEvent(new Event("change", { bubbles: true }));
    }
    say(`Connector project "${info.name}" · ${info.active_revision_id}: loaded through the normal upload workflow. Untimed analysis; engineering review required; D13 active.`);
    document.getElementById("mi-upload").requestSubmit();
  }
  window.addEventListener("load", () => setTimeout(() => activate().catch(error => say(error.message, true)), 700));
})();
