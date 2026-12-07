# Archived Future Research Tasks — Physical Identifiability

**Status:** archived and deferred while the course project is completed. Preserve the linked code, configs, data, and results unchanged. Do not rerun the multi-history comparison, increase witness counts, redesign the graph selector, or start another physical experiment as part of the course handoff.

This material belongs to the separate long-term research track **Beyond Abstention: Physically Grounded Evidence Acquisition for Reliable Video Reasoning**. Its preserved roadmap is Diagnose (physical identifiability), Understand (evidence sufficiency and positive/negative asymmetry), then Solve (counterexample-guided evidence acquisition). These phases are future directions, not course-project claims or current execution tasks.

## Frozen negative development result

The one-observation finite multi-history comparison is preserved at:

- [`multi-history comparison report`](../../outputs/development/multi_history_comparison_one_observation_v1/REPORT.md)
- [`all numerical outcomes`](../../outputs/development/multi_history_comparison_one_observation_v1/results.json)
- [`summary table`](../../outputs/development/multi_history_comparison_one_observation_v1/summary.csv)
- [`frozen input manifest`](../../outputs/development/multi_history_comparison_one_observation_v1/manifest.json)
- [`runner`](../../src/run_multi_history_comparison.py)

It evaluated A1/A2/A4/A5, 1/2/4/8/16 histories per answer class, and uniform, seeded random, pairwise, and the accepted conflict-graph selector at one observation. Pairwise and conflict graph tied in guaranteed finite-pair separation and exact-center witness elimination across all cases and sizes; neither yielded a sound event certificate. This result is negative for these development fixtures. It does not establish general failure of graph-based reasoning.

The 128 exact-validated witnesses remain frozen in [`validated_witness_sets.json`](../../outputs/development/multi_history_feasibility_v1/validated_witness_sets.json). The conflict implementation and prior eight-case results remain frozen in [`igro_conflict_policy_v1`](../../outputs/development/igro_conflict_policy_v1/RESULTS.md).

## Pending identifiability audit questions

The targeted eight-case audit is complete, but exact characterization of the full feasible continuous-history set remains open. The preserved diagnostic is [`answer_identifiability_audit_v1`](../../outputs/development/answer_identifiability_audit_v1/AUDIT_REPORT.md). Its piecewise-linear witnesses prove ambiguity when opposing paths validate; finite witness coverage and failed searches do not prove global uniqueness or infeasibility.

Deferred questions:

1. Which unresolved cases are genuinely ambiguous over the full bounded-speed continuous path set, versus unresolved only because the available certificates are conservative?
2. Can exact or certified reachability characterize answer feasibility under the same bounded observation errors and contact semantics without treating solver failure as proof?
3. What measurable signal, without privileged access to the true answer set, would justify spending compute on stronger reasoning versus acquiring a new observation?
4. Under a separately reviewed protocol, do diverse feasible history sets produce observation-selection benefits beyond pairwise selection, and do those benefits yield sound answer certificates rather than finite-graph contraction alone?

These are future research tasks, not current claims or approved experiments. Revisit only after the authorized course evaluation is addressed and a new scope is explicitly approved.
