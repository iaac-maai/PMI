/* 03 Construction Planning. Embeds the UNMODIFIED authenticated R0 viewer (separate loopback service on 8765) in a large
   pane with a resizable height. Availability comes from /planning-status (Codex's verified readiness probe); nothing is
   simulated here. The controlled fallback is a different fixture and is never merged into this pane. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const P = window.PMI;
  let request = 0;

  async function check() {
    const mine = ++request, frame = $("r0-frame"), open = $("open-r0"), empty = $("cp-empty"), split = $("cp-split"), box = $("cp-status");
    frame.hidden = open.hidden = split.hidden = true; empty.hidden = false;
    box.innerHTML = '<p class="muted">Checking authenticated R0…</p>';
    try {
      const response = await fetch("/api/v1/projects/r0-reference/5-minute/planning", { cache: "no-store" });
      if (!response.ok) throw new Error();
      const body = await response.json(); const r = body.data || body; const rc = body.context || {};
      if (mine !== request) return;
      const ready = r.ready === true && typeof r.url === "string" && r.url === open.href;
      box.innerHTML = `<p><span class="chip ${ready ? "verified" : "pending"}">${ready ? "Authenticated R0 ready" : "Not available"}</span></p><p style="margin-top:8px;font-size:var(--fs-1)"></p><dl class="provrow" style="margin-top:8px"><dt>Reference</dt><dd>${rc.project || "r0-reference"} · ${rc.revision || "5-minute"}</dd><dt>Source</dt><dd class="mono">${(rc.source_model_sha256 || "").slice(0, 12)}…</dd></dl>`;
      box.querySelectorAll("p")[1].textContent = r.message || "";
      if (ready) {
        if (frame.getAttribute("src") !== r.url) frame.src = r.url;
        frame.hidden = open.hidden = split.hidden = false; empty.hidden = true;
      } else frame.removeAttribute("src");
    } catch {
      if (mine !== request) return;
      frame.removeAttribute("src");
      box.innerHTML = '<p><span class="chip blocked">Status unknown</span></p><p style="margin-top:8px;font-size:var(--fs-1)">Planning status could not be checked. Use the jury launcher or the saved planning evidence.</p>';
    }
  }

  // resizable pane height (drag the hatched handle)
  const split = $("cp-split"), stage = $("cp-stage");
  split.addEventListener("pointerdown", e => {
    e.preventDefault(); split.setPointerCapture(e.pointerId);
    const startY = e.clientY, startH = $("r0-frame").getBoundingClientRect().height;
    const move = ev => { const h = Math.max(260, startH + (ev.clientY - startY)); $("r0-frame").style.flex = "none"; $("r0-frame").style.height = h + "px"; stage.style.overflow = "auto"; };
    const up = () => { split.removeEventListener("pointermove", move); split.removeEventListener("pointerup", up); };
    split.addEventListener("pointermove", move); split.addEventListener("pointerup", up);
  });
  $("planning-retry").addEventListener("click", check);
  const banner = () => {
    const s = P.state, b = $("cp-banner");
    const scope = s.project === "s4" ? `The selected S4 revision (${s.revision}) is <b>not</b> scheduled here.` : "No S4 revision is associated with this pane.";
    b.innerHTML = `<b>CONTROLLED REFERENCE R0</b><span>A registered five-minute controlled fixture (3 elements, 21 activities). ${scope} It is not the construction plan of any uploaded or S4 model. The untimed sequence generated from a model is in <a href="#construct" id="cp-go">Construction Intelligence</a>.</span>`;
    b.querySelector("#cp-go").onclick = ev => { ev.preventDefault(); window.PMIShell.show("construct"); };
    $("cp-chips").innerHTML = '<span class="chip info">Controlled reference R0</span><span class="chip blocked">Not an S4 schedule</span><span class="chip pending">S4 scheduling not authorized</span>';
  };
  P.on(t => { if (t === "project" || t === "revision") banner(); }); banner();
  $("cp-wide").addEventListener("click", () => { const on = $("cp-main").classList.toggle("wide"); $("cp-wide").setAttribute("aria-pressed", String(on)); $("cp-wide").textContent = on ? "Show side panel" : "Widen viewer"; });
  window.PMIShell?.on((type, v) => { if (type === "view") { if (v === "plan") check(); else request++; } });
  if (window.PMIShell?.state.view === "plan") check();
})();
