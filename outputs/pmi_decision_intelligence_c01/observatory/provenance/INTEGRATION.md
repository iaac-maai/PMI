# PMI Intelligence Observatory V2

Open the standalone `index.html` in a current desktop browser. It embeds the evidence and Plotly.js and works offline. The source and evidence hashes are documented in `PROVENANCE.md` and `evidence-sha256.json`.

## Integrate individual views

Copy the `modules/` directory and the Plotly license into a static asset location in the existing workspace. Serve those files over HTTP(S) with the app. Each visualization mounts into a host-owned container and can be disposed when its route unmounts. No iframe or backend is required.

```html
<div id="pmi-research-views"></div>
<script src="/pmi-observatory/plotly.min.js"></script>
<script type="module">
  import { mountVisualizations } from "/pmi-observatory/observatory.mjs";
  const handle = await mountVisualizations(
    document.getElementById("pmi-research-views"),
    { ids: ["gnn", "regression", "schedule"] }
  );
  // In a routed app, call handle.dispose() when leaving this view.
</script>
```

| Module ID | Contents |
|---|---|
| `gnn` | Physical BIM graph · revision, storey and IFC filters, V1 → V2 and V1 → V3 comparisons |
| `training` | Saved MLP architecture and run histories |
| `regression` | Default 2D observed-vs-predicted plot, optional 3D residuals, grouped validation comparison |
| `predictions-3d` | 3D comparison of MLP, Ridge and fitted mean |
| `dataset` | Dataset lineage Sankey |
| `schedule` | Controlled CPM and CP-SAT dependency graph and timelines |

`mountVisualizations(target, { ids, evidence, plotly })` also accepts an app-provided Plotly instance and a preloaded evidence snapshot. Use `loadEvidence()` to explicitly fetch the supplied snapshot. Default assets are resolved relative to `observatory.mjs`. Styles use CSS scoping in modern browsers. Pareto and local imports belong to the standalone research dashboard.

The standalone view checks WebGL at startup. Without WebGL, the BIM graph uses its 2D elevation, the schedule shows a 2D dependency view, regression keeps its 2D default, and the estimator comparison renders as a 2D scatter. For browser review, use UTC and Europe/Madrid on the same saved timeline to confirm that the local timestamp labels change and the elapsed duration stays fixed.
