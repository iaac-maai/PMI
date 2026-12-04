# Known limitations and integration dependencies

## Limitations

1. **No real objective values.** Cost, carbon, time and feasibility are unavailable for every real revision.
2. **No alternative generation.** Alternatives are the submitted revision, hand-registered proposals, or the fixed synthetic list. Nothing optimizes or searches.
3. **No programme.** No Gantt, critical path, completion date, sequence or resource-conflict view for alternatives. The time figure is a working-hour capacity bound, in the demonstration only.
4. **Resource allocation, cost and carbon breakdowns exist only for the synthetic scenario.** Material, waste, transport and reuse are line items there, not separate analyses.
5. **No alternative geometry in the demonstration.** 3D changes only for a proposal linked to a registered later IFC.
6. **Quantity differences are IFC solid volume only.**
7. **Constraints:** a completion date can never be checked; "locked elements" are four requirement categories in the demonstration, not individual IFC elements.
8. **Sensitivity** sweeps priority weights only; no input uncertainty.
9. **Roles are self-declared.** No authentication or tenant isolation. A client can still reach inherited Project Memory read routes.
10. **A professional cannot yet supply engineering inputs** (Phase C).
11. **Client view** shows objective totals; it hides rates, breakdowns and declared limits. There is no export.
12. **No backup or recovery procedure** for decision records beyond the SQLite files.
13. A comparison for the context panel is started by hand and takes a minute or two.
14. Not tested: other browsers, narrow screens, screen readers, concurrent users.
15. R0, connector and live-inference behaviour is inherited from C02; only the C02 workflow suite was rerun here, not its correction, jury-plus, connector or authenticated-R0 suites.

## Integration dependencies

| Needed | From | Unblocks |
|---|---|---|
| Review and formal handover of the decision modules; destination (`pmi_core/decision` was proposed) | Codex, lead | Phase B |
| Engine support for hard limits and sensitivity, or acceptance of the adapter's | Codex | Phase B |
| Licensed rate lines, quantity convention | Nandini, quantity surveyor | Cost |
| EPD / factor rows, mappings, boundary | Nandini, LCA reviewer | Carbon |
| Productivity, crews, calendar, holds; D13 release for scheduling | Planning engineer, lead | Time, programme views |
| Engineering feasibility authority and trusted receipt store | Engineering reviewer | Any real ranking |
| Alternative IFC models | Design team | 3D comparison of alternatives |

D13 is active. All 88 engineering approvals remain pending; this candidate has no action that changes either.
