# For Codex: points to agree before this candidate goes further

3 December 2026. None of your modules in `decision_engine/` was modified (byte-identical; the app reports their digests).
Nothing below is agreed yet.

1. **Workaround you should know about.** Your modules accept a non-null value only as qualified, or as HYPOTHETICAL with a source that
   starts `synthetic:`. Preliminary values come from real catalogues but are unqualified, so the candidate passes them with the source
   `synthetic:preliminary-scenario:<record id>` and keeps the true provenance in its own records. The label is a marker, not a claim that
   the value is invented. Please either accept it or add an explicit "unqualified, sourced" state.
2. **No qualified-input path.** The modules offer none, so the Qualified mode produces no figure. What would a qualification receipt need?
3. **Limits and sensitivity** are implemented once, in `decision_constraints.py`. Take ownership, accept it, or replace it.
4. **Ties and dominance.** `evaluate` selects every alternative tied on the weighted objectives, including Pareto-dominated ones. The
   candidate removes dominated ones from the leaders (`assessment._undominated`). The synthetic demonstration path is unchanged.
5. **Anchors** for preliminary ranking are the minimum and maximum among feasible alternatives. Scores therefore depend on the set compared.
6. **CPM / CP-SAT on the multistorey models** is not run. D13 forbids timed scheduling of them. A controlled experiment would need: your
   agreement on the activity model and durations source; calendar, curing and strength-release inputs; declared crew and formwork sets; an
   independent CPM reference; and an explicit authorization that lifts D13 for that experiment only. The project lead decides, not either of us.
7. **Revision-impact prediction** has no interface from the MLP / GNN to this view. Nothing was trained or changed.
