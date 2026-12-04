/* Application shell: landing ⇄ platform, four-workspace navigation, persistent project/revision context. */
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const views = ["model", "eng", "construct", "plan", "ai", "life", "mem", "client", "pm", "inbox", "decide"];   // "plan" has no tab: it is reached from AI Research
  const state = { view: "model", rev: "V1", project: "s4" };
  const listeners = [];

  function show(view, push = true) {
    if (!views.includes(view)) view = "model";
    state.view = view;
    const marked = view === "plan" ? "ai" : view;
    for (const v of views) {
      const panel = $("view-" + v), tab = $("tab-" + v);
      if (panel) panel.hidden = v !== view;
      if (tab) { tab.setAttribute("aria-selected", String(v === marked)); tab.tabIndex = v === marked ? 0 : -1; }
    }
    if (push) history.replaceState(null, "", "#" + view);
    emit("view", view);
  }
  function emit(type, value) { for (const fn of listeners) fn(type, value, state); }
  function on(fn) { listeners.push(fn); }

  /* wipe transition landing → platform (cobalt layer; instant under reduced motion) */
  function wipe(then) {
    if (reduced) { then(); return; }
    const w = document.createElement("div");
    w.style.cssText = "position:fixed;inset:0;background:#173CCB;z-index:99;clip-path:inset(0 100% 0 0);transition:clip-path 380ms cubic-bezier(.2,.7,.2,1)";
    document.body.append(w);
    requestAnimationFrame(() => { w.style.clipPath = "inset(0 0 0 0)"; });
    setTimeout(() => {
      then();
      w.style.transition = "clip-path 420ms cubic-bezier(.2,.7,.2,1)";
      requestAnimationFrame(() => { w.style.clipPath = "inset(0 0 0 100%)"; });
      setTimeout(() => w.remove(), 460);
    }, 400);
  }

  function enter(view = "model") {
    wipe(() => {
      document.body.classList.replace("mode-intro", "mode-app");
      window.PMIIntro?.stop();
      window.scrollTo(0, 0);
      show(view);
    });
  }
  function home() {
    wipe(() => {
      document.body.classList.replace("mode-app", "mode-intro");
      history.replaceState(null, "", location.pathname);
      window.PMIIntro?.reset();
    });
  }

  for (const v of views) $("tab-" + v)?.addEventListener("click", () => show(v));
  $("cp-back")?.addEventListener("click", () => show("ai"));
  $("tabs").addEventListener("keydown", e => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!step) return;
    const tabs = [...$("tabs").querySelectorAll("button")].filter(b => !b.hidden), i = tabs.findIndex(b => b.getAttribute("aria-selected") === "true");
    const next = tabs[(i + step + tabs.length) % tabs.length]; show(next.dataset.view); next.focus();
  });
  $("home").addEventListener("click", home);
  $("wordmark").addEventListener("click", e => { e.preventDefault(); window.PMIIntro?.reset(); });
  $("nav-enter").addEventListener("click", () => enter("model"));
  $("nav-platform").addEventListener("click", () => enter("model"));
  $("enter-big").addEventListener("click", () => enter("model"));
  $("skip").addEventListener("click", () => enter("model"));
  $("nav-about").addEventListener("click", () => { $("about").hidden = false; $("about-close").focus(); });
  $("about-close").addEventListener("click", () => { $("about").hidden = true; });
  document.querySelectorAll("#workspace-tags [data-go]").forEach(b => b.addEventListener("click", () => enter(b.dataset.go)));
  /* project / revision context lives in PMI.state (store.js). The selectors only reflect and edit it. */
  const S = () => window.PMI.state;
  function syncContext() {
    const s = S();
    $("ctx-project").value = s.project;
    $("ctx-rev").value = s.revision;
    $("ctx-rev").disabled = s.project !== "s4";
    $("ctx-rev").title = s.project === "s4" ? "" : "Revisions exist only for the registered S4 pair";
    const l = s.loaded;
    const c = s.constructed;
    $("sb-loaded").textContent = [l ? `Model · ${l.kind === "s4" ? "S4 registered pair" : "external upload"} · ${l.names.join(" ↔ ")}` : "", c ? `Generated · ${c.names.join(" ↔ ")}` : ""].filter(Boolean).join("  |  ") || "No model loaded";
  }
  $("ctx-project").addEventListener("change", e => window.PMI.set({ project: e.target.value }, "selector"));
  $("ctx-rev").addEventListener("change", e => window.PMI.set({ revision: e.target.value }, "selector"));
  window.PMI.on(() => { syncContext(); state.rev = S().revision; });
  syncContext();

  window.PMIShell = { enter, show, on, state };

  // deep link, e.g. #plan opens the platform directly (operator convenience; skips the introduction)
  const hash = location.hash.slice(1);
  if (views.includes(hash)) {
    document.body.classList.replace("mode-intro", "mode-app");
    show(hash, false);
    window.addEventListener("DOMContentLoaded", () => window.PMIIntro?.stop());
    window.addEventListener("load", () => window.PMIIntro?.stop());
  } else {
    show("model", false);
  }
})();
