# Prioritized Execution Plan After Phase 0

**Current gate:** Phase 0 audit and all feasible offline records are complete. No additional model calls, paid cloud execution, dataset changes, or method implementation were started. This plan separates existing evidence from work that would require separate approval.

## P0 — Essential, offline, ready now

1. Correct and verify the final report (completed in this iteration): complete Abstract; change the minimum-statistic statement to non-increase; clarify E2/E3 are independent condition requests, not sequential updates.
2. Freeze a traceability map from each report/table/figure claim to the primary JSON/CSV/raw request records. Source records already exist; no request reruns are warranted.
3. Verify the presentation uses the corrected independent-condition wording and only frozen results.
4. Reconcile the execution metadata issue: `last_peak_allocated_gib` in the primary status file is 34.02 GiB for the final request, while request-level maximum is 85.30 GiB. Keep both meanings explicit; do not rewrite frozen logs.
5. Confirm with the course instructor that the synthetic VLM study is accepted for the course assignment. The available syllabus describes multi-task policy learning/transfer and robot-run video deliverables that this project does not include; assignment-specific instructions were unavailable.

**Stop condition:** any mismatch in a reported count, figure denominator, output validity, or source hash is corrected in derived materials only, never in raw records.

## P1 — Highest research value, requires separate execution approval

### A. Frozen sampling comparison — 114 new calls

- Inputs: existing frozen manifest with 19 pairs / 38 histories; 16 frames per history; Uniform, seeded Random, Motion-based. Reuse exact frozen E2 outputs as privileged Oracle Event-aware reference (38 existing requests), if a dedicated runner confirms request-to-frame identity.
- Count: 114 new inference calls; 38 per new strategy; no new dataset or model.
- Environment: pinned Qwen2.5-VL revision, BF16, SDPA; retain fixed prompt/preprocessing/generation configuration and hardware where feasible.
- Cost: primary observed incremental meter was $7.3743/152 ≈ $0.0485 per request. Straight-line 114-call estimate ≈ $5.53; allow approximately $6–8 for startup, retries (should be zero), and runtime variation. This is a planning estimate, not a provider-enforced cap.
- Value: directly tests whether offline event/closest-approach coverage differences translate to VLM answer quality; currently this link is unknown.
- Risks: 38 history observations are paired within 19 pairs; event-aware oracle is privileged; source scanning cost is distinct from 16-frame VLM input; geometry-guided and minimum-distance need a separate matched manifest if included.
- Stop: manifest/input/hash mismatch, prompt/config change, or projected spend beyond a separately approved budget. No automatic retry or GPU switch.

### B. Geometry-guided VLM comparison — 60 calls, separate approval

- Existing proposal covers P005–P019 (15 previously inspected pairs / 30 histories) and compares geometry-guided against a limited set of matched 16-frame alternatives. The 30-pair/history cohort is retrospective and not blind. Do not combine with 38-history sampling results without harmonizing the exact cases and frame selection.
- Cost: approximate $2.91 by the observed per-request average; budget $3–5 including startup/variance. The exact frozen request count and runner still need review before any request.
- Value: estimates VLM accuracy for the method already measured offline. Offline coverage suggests simpler Motion and Minimum-distance baselines exceed geometry-guided on positive contact-frame coverage; therefore a negative result is plausible and informative.
- Decision: lower priority than 114-call comparison; avoid both if the course deadline cannot support a careful frozen comparison.

### C. Evidence-Gated Physical Reasoning (EGPR) — offline prototype first

- No current sound verifier result supports positive/negative certification: the frozen 300 px/s bound is exceeded on all 38 histories and certificate coverage is zero. Do not replace the bound with an evaluation-fitted threshold.
- A retrospective offline prototype can report `supported / contradicted / unresolved` using actual observed RGB-derived positions only if measurement uncertainty and motion bounds can be justified independently. Current artifacts do not establish such bounds. Otherwise implement a transparent heuristic diagnostic only, label it non-certifying, and compare with Always Abstain and the 8 px RGB rule on already-seen cases; explicitly call it retrospective and non-generalizing.
- No new VLM calls are required to test post-hoc support flags against frozen responses. Do not use hidden labels, trajectories, or event intervals as method inputs; use labels only for offline scoring.
- Expected scientific value: tests whether geometric evidence changes support/abstention classification beyond binary proximity. Main risk: no defensible uncertainty bounds, producing no supported cases.
- Decision: do not claim an evaluated physical-verification method unless assumptions and calibration provenance are established before scoring.

## P2 — Optional, not needed to answer the current course question

- Additional E3 diagnostics: not recommended. Existing 48-call study already has 16-frame E2/32-frame manipulations, same-set order, reverse wording, and Endpoint32; it weakens length-alone explanations but does not identify mechanism.
- Independent human validation: valuable but no additional human review is required by current course scope; the legacy NO-PASS must remain disclosed, and expanded data must remain labeled non-human-validated.
- Additional datasets, event types, models, training, or real-world acquisition: out of scope.

## Recommended next action

Finish the corrected final report/presentation and confirm assignment scope. If the instructor and researcher still want one new empirical comparison, authorize the already frozen 114-request sampling study only after a separate preflight and explicit spend approval. Keep the 60-call geometry comparison and any EGPR work separate; do not launch them concurrently or combine cohorts opportunistically.
