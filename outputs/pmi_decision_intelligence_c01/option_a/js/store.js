/* Shared client state and the versioned API client.
   Contract: outputs/pmi_integrated_development_20261202/07_FRONTEND_API_HANDOVER.md (evidence version pmi-integrated-evidence/1).
   JSON resources are {context, data}. Same-origin only. The store guarantees that project / revision / selection cannot be
   inconsistent: any change of project clears the selection, and views re-render from the store, never from their own copies. */
(() => {
  "use strict";
  const listeners = new Set();
  const state = {
    project: "s4",            // "s4" (registered IFC4 pair) | "external" (an uploaded pair with no registered engineering link)
    revision: "V1",           // meaningful only for s4
    selectedGid: null,        // exact, case-sensitive GlobalId; always belongs to the loaded comparison
    constructed: null,        // null | {names, project, sha256s}: what Construction Intelligence generated for
    loaded: null              // null | {kind:'s4'|'external', origin:'reference'|'upload', names:[a,b], schemas:[a,b], contexts, pair}
  };
  const emit = (type, detail) => { for (const fn of [...listeners]) { try { fn(type, detail, state); } catch (e) { console.error(e); } } };
  const on = fn => { listeners.add(fn); return () => listeners.delete(fn); };

  function set(patch, why = "state") {
    const before = { ...state };
    if ("project" in patch && patch.project !== state.project) { state.selectedGid = null; patch = { ...patch, selectedGid: null }; }
    Object.assign(state, patch);
    for (const k of Object.keys(patch)) if (before[k] !== state[k]) emit(k, state[k]);
    emit("any", why);
  }

  class ApiError extends Error { constructor(status, message) { super(message); this.status = status; } }

  async function get(path, { signal } = {}) {
    let reply;
    try { reply = await fetch(path, { cache: "no-store", signal }); }
    catch (e) { if (e.name === "AbortError") throw e; throw new ApiError(0, "The local PMI service could not be reached."); }
    let body = null;
    try { body = await reply.json(); } catch { /* non-JSON */ }
    if (!reply.ok) throw new ApiError(reply.status, body?.error || `Service answered ${reply.status}.`);
    if (!body || typeof body !== "object") throw new ApiError(reply.status, "The service returned an unreadable response.");
    return body;
  }

  const cache = new Map();
  async function cached(path) {
    if (!cache.has(path)) cache.set(path, get(path).catch(e => { cache.delete(path); throw e; }));
    return cache.get(path);
  }

  const REV = ["V1", "V2"];
  const s4 = {
    engineering: r => cached(`/api/v1/projects/s4/${r}/engineering`),
    dependencies: r => cached(`/api/v1/projects/s4/${r}/dependencies`),
    readiness: r => cached(`/api/v1/projects/s4/${r}/readiness`),
    comparison: () => cached(`/api/v1/projects/s4/V1/comparison`),
    geometry: r => cached(`/api/v1/projects/s4/${r}/geometry`)
  };

  const fmt = (v, d = 2) => v === null || v === undefined ? "—" : Number(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  const sgn = (v, d = 2) => v === null || v === undefined ? "—" : (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toLocaleString(undefined, { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (a, b) => a === 0 || a === null || b === null ? "—" : sgn((b - a) / a * 100, 2) + " %";
  const short = (h, n = 8) => h ? h.slice(0, n) + "…" : "—";

  window.PMI = { state, set, on, get, cached, ApiError, s4, REV, fmt, sgn, pct, short, clearCache: () => cache.clear() };
})();
