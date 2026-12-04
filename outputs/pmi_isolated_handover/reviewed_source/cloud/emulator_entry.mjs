import worker, { handleRequest } from "./worker.mjs";

// Used only by the explicit in-process emulator configuration. Wrangler main is worker.mjs.
export default {
  fetch(request,env) {
    if (env.PMI_LOCAL_FIXTURES !== "enabled" || !env.PMI_TEST_KEY ||
        request.headers.get("x-pmi-fixture-key") !== env.PMI_TEST_KEY) return worker.fetch(request,env);
    return handleRequest(request,env,async () => {
      const subject=request.headers.get("x-pmi-fixture-subject");
      if (!["fixture-manager","fixture-client","fixture-professional","fixture-outsider","fixture-native"].includes(subject)) return null;
      return {subject,registrar:subject==="fixture-manager",service:subject==="fixture-native"};
    });
  },
};
