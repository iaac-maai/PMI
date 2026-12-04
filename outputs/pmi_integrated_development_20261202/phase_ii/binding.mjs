// Optional frontend client for Claude. Existing Option A files are preserved.
export function evidenceClient(fetcher = fetch) {
  const pending = new Map();
  async function fetchCurrent(key, path, expected, project, revision) {
    pending.get(key)?.abort();
    const request = new AbortController();
    pending.set(key, request);
    try {
      const response = await fetcher(path, {
        signal: request.signal, cache: "no-store",
        headers: expected ? {"X-PMI-Source-Sha256": expected} : {},
      });
      if (pending.get(key) !== request) return null;
      const value = await response.json();
      if (pending.get(key) !== request) return null;
      if (!response.ok) throw new Error(value.error || "Evidence service unavailable.");
      const c = value.context;
      if (value.schema_version !== "pmi-phase-ii-snapshot/1" ||
          !/^[a-f0-9]{64}$/.test(value.snapshot_sha256) ||
          c?.project !== project || c?.revision !== revision ||
          (expected && c?.source_model_sha256 !== expected)) {
        throw new Error("The evidence does not match the selected project and revision.");
      }
      return value;
    } catch (error) {
      if (request.signal.aborted || pending.get(key) !== request) return null;
      throw error;
    }
  }
  return {
    engineering(revision, sha) {
      // Selecting a different revision invalidates any in-flight element request.
      pending.get("element")?.abort();
      pending.delete("element");
      return fetchCurrent("engineering", `/api/v2/projects/s4/${encodeURIComponent(revision)}/workspace`,
                          sha, "s4", revision);
    },
    element(revision, sha, gid) {
      if (!/^[0-3][0-9A-Za-z_$]{21}$/.test(gid)) throw new Error("Invalid IFC GlobalId.");
      return fetchCurrent("element", `/api/v2/projects/s4/${encodeURIComponent(revision)}/elements/${gid}`,
                          sha, "s4", revision);
    },
    research() {
      return fetchCurrent("research", "/api/v2/research", null, "phase-a", "C02");
    },
  };
}
