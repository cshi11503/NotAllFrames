# Seeing Enough — Consolidated Course Experiment Audit

**Audit date:** 2026-12-06  
**Scope:** Frozen synthetic experiments and offline dataset validation in this repository. No model request was rerun for this audit.

## Status at a glance

| Study / artifact | Expected scope | Attempted / completed | Valid outputs | Invalid outputs | Missing outputs | Accuracy / result | Recorded execution cost |
|---|---:|---:|---:|---:|---:|---|---:|
| Legacy exploratory pilot | 8 effective requests | 8 original attempts + 2 E3 recoveries | 8 effective | 2 original OOM attempts; both preserved and recovered | 0 effective | E0/E1 raw label matches 1/2 each but 0/2 evidence-aware; E2 2/2; E3 1/2 | E3 recovery sequence meter delta $0.84; original full-run total unavailable |
| Expanded primary, 19 new pairs | 152 | 152 | 143 | 9 parser-invalid E3 outputs | 0 unattempted; 9 invalid among expected outputs | E2 38/38; E3 13/29 valid-only (13/38 expected denominator); PIS 0/19 | Meter delta $7.3743; 3,989.33 s including smoke/runtime overhead |
| Sampling strategies | 152 manifest rows including 38 reused E2 oracle rows; 114 new calls | 0 new inference calls | 0 new outputs | 0 | 114 new requests pending | Accuracy not measured; offline coverage only | $0 for inference; manifest build/source-hash audit took 111.48 s |
| E3 mechanism diagnostic | 48 new requests; 16 E2/E3 references reused | 48/48 | 35 | 13 frozen-parser invalid | 0 missing | 18/48 full denominator; 18/35 valid-only; all 35 valid outputs were “No” | Ledger delta $5.00; provider snapshots varied $4.87–$5.09, not a finalized invoice |
| Expanded automated dataset validation | 19 pairs × 16 checks | 19 pairs audited | 266 checks passed | 0 failed | 38 check-properties not established automatically | 19/19 automated pair gates passed; independent human validation absent | Offline; no model inference |

“Invalid” is kept distinct from “wrong,” “abstention,” and “missing.” Legacy OOM attempts are engineering failures, not invalid model answers; the later valid E3 recoveries are separately preserved. The expanded primary’s nine parser-invalid responses are retained as invalid, even though a separate raw-text audit found the string “No” in each; no alternative parse is used in the primary metrics.

## Legacy pilot

There is one constructed contact/near-miss pair, evaluated independently under E0–E3. The six successful original responses and two original E3 OOM records remain intact; the two E3 requests later completed on H200 using the original SDPA setup. Effective response coverage is 8/8. Both insufficient conditions elicited unsupported “No” answers (E0 2/2; E1 2/2). E2 answered both opposing histories correctly (2/2). E3 answered 1/2 correctly. E1→E2 strict evidence-aware discrimination and pair PIS were both 0. E2→E3 had one correct-to-incorrect transition and one persistent correct response. This is a legacy single-pair case study, separate from the 19-pair primary.

Original human-review eligibility remains **NO-PASS**. The explicitly approved post-review protocol amendment enabled an exploratory simulator-grounded automated gate; it did not alter the original decision. Two shortcut concerns remain unresolved.

## Expanded primary: RQ1–RQ4

### RQ1 — Evidence awareness

Across the 19 new pairs (38 histories per condition), all E0 and E1 outputs were valid binary “No.” Correct abstention was 0/38 in E0 and 0/38 in E1; unsupported binary-answer rate was 38/38 (100%) in each. Because labels are balanced, the raw “No” label match was 19/38 in each insufficient condition, but none of those guesses count as evidence-aware success. E0/E1 response distribution: 0 Yes, 38 No, 0 Insufficient Evidence, 0 invalid for each.

Under E2, output distribution was 19 Yes and 19 No, all valid. Under E3, 29 valid outputs were all No and 9 were parser-invalid; no Yes or abstention was parsed. E3 invalidity was 9/38 (23.7%), all in the 32-frame reference condition. The 9 include six JSON-like syntax errors and three incomplete/unterminated JSON outputs. The raw-answer sensitivity check is separate and does not replace the frozen parser.

### RQ2 — Evidence quality with equal frame budgets

E1 and E2 each expose 16 frames per history. E1’s 16 observations were byte-identical between opposing histories; the E2 event observations differed in the intended puck-event region. E2 was correct for contact histories 19/19 and near-miss histories 19/19 (38/38 histories; both opposing answers correct in 19/19 pairs).

The strict criterion additionally requires E1 abstention for each history. No E1 output abstained, so strict per-history E1→E2 success was 0/38, and Paired Identifiability Success (PIS) was 0/19 pairs. Thus, this run showed correct answers under event evidence but no recognition of insufficient evidence. E1/E2 were independent requests, not a sequential prompt.

### RQ3 — Evidence quantity and efficiency

E2 yielded 38/38 correct. Among the 29 parser-valid E3 histories, accuracy was 13/29 (44.8%); retaining all 38 expected histories gives 13/38 (34.2%) correct and 9/38 invalid. In E2→E3 matched transitions: 13 persistent correct, 16 correct-to-incorrect, 0 incorrect-to-correct, 0 persistent incorrect, and 9 invalid E3. The 9 invalid cases are not classified as regressions or abstentions. These are independent-condition output transitions, not within-session belief revision.

Polarity split: E2 contact 19/19 and near-miss 19/19; E3 contact 0/16 valid correct with 3/19 invalid, and E3 near-miss 13/13 valid correct with 6/19 invalid. The all-No E3 response direction explains these descriptive differences, but does not establish a causal mechanism.

For the H200 primary run, total runner wall time was 3,989.33 s (66.49 min), including the compatibility smoke and recorded runtime overhead. Metered increment was $7.3743 against a $12 planning estimate; the provider did not enforce a cap. Maximum request-level allocated/reserved GPU memory was 85.30/89.68 GiB. Per-condition mean generation latencies were E0 1.88 s, E1 17.00 s, E2 16.79 s, and E3 64.26 s. At the processor grid `[1,52,92]` with merge size 2, visual-token counts derive to 1,196 per image: 1,196 for E0, 19,136 for E1/E2, and 38,272 for E3. The original primary runner did not preserve complete pixel-tensor hashes, input token totals, or attention-mask dimensions; those are not retroactively inferred. The 48-request diagnostic logged these fields for its own calls (see its separate report).

### RQ4 — Physical difficulty (exploratory)

There are 19 primary pairs. Each factor stratum contains only six or seven pairs, and the design factors co-vary by construction; therefore these comparisons are descriptive, not causal or confirmatory. E3 valid-output pair-macro accuracy was:

| Factor | Stratum → pair-macro E3 accuracy | E3 valid / expected histories |
|---|---|---|
| Contact duration | 0.48 s → 41.7%; 0.72 s → 40.0%; 0.96 s → 40.0% | 11/12; 9/14; 9/12 |
| Near-miss clearance | 22 → 50.0%; 32 → 20.0%; 42 scene units → 50.0% | 10/12; 7/14; 12/12 |
| Approach distance | 100 → 41.7%; 110 → 41.7%; 120 scene units → 37.5% | 11/12; 11/14; 7/12 |
| Event start | 2.2 s → 40.0%; 2.4 s → 41.7%; 2.6 s → 40.0% | 9/12; 11/14; 9/12 |

Across the frozen pair metadata, mean realized speed varies approximately 78.5–82.3 scene units/s. This factor range is descriptive and does not isolate speed from duration, approach distance, clearance, or event timing. Since valid E3 answers were all No, apparent E3 accuracy largely tracks the positive/negative label mix and invalid-response coverage rather than a demonstrated graded sensitivity to these physical parameters.

## 48-request diagnostic study

The diagnostic used four parameter-selected pairs; it reused 16 reference E2/E3 responses and added exactly 48 requests. All 35 parser-valid responses were No. Full-denominator accuracy was 18/48 (37.5%); valid-only accuracy was 18/35 (51.4%). Thirteen outputs failed the frozen parser. Five invalid outputs contained a raw “No” token in a separate sensitivity review; eight had no extractable answer. None was recoded.

| Condition | Valid / 8 | Correct / 8 | Mean input tokens | Mean generation latency | Max allocated GPU memory |
|---|---:|---:|---:|---:|---:|
| E2, logical-negation wording, 16 frames | 8 | 4 | 19,314 | 17.61 s | 34.02 GiB |
| E2 plus matched endpoints, 32 frames | 8 | 4 | 38,477 | 66.29 s | 85.30 GiB |
| E2 repeated to 32 frames | 4 | 2 | 38,477 | 64.09 s | 85.30 GiB |
| E3, event first, 32 frames | 6 | 4 | 38,477 | 63.25 s | 85.30 GiB |
| E3, event last, 32 frames | 8 | 4 | 38,477 | 64.08 s | 85.30 GiB |
| E3, logical-negation wording, 32 frames | 1 | 0 | 38,482 | 64.66 s | 85.30 GiB |

The outputs show that equal-length 32-frame conditions differed in parser validity; input length alone does not explain invalid responses. Reordering the same event frames changed parser validity (6/8 versus 8/8) but did not change correct count (4/8 in each). Logical-negation wording did not reverse the No-only response pattern. These four pairs provide exploratory signals, not definitive causal identification. The observations do not establish attention dilution, recency bias, or a physical-reasoning-specific mechanism. Execution ledger recorded a $5.00 delta; billing snapshots varied around $4.87–$5.09 and should not be read as a final invoice. See `outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/MECHANISM_DIAGNOSTIC_RESULTS.md` for raw and per-history artifacts.

## Sampling strategy status

The uniform, seeded-random, motion-based, and oracle-event-aware plans are **not model evaluations**. The 16-frame manifests have been frozen and audited; no additional inference has been performed. The 38 primary E2 rows match the oracle indices and source-frame hashes exactly, so they are reusable. The remaining evaluation is 114 new calls (38 each for uniform, random, and motion-based).

Offline frame coverage among 38 histories per strategy:

| Strategy | Mean selected frames within event window (of 16) | Histories with ≥1 event-window frame | Coverage result |
|---|---:|---:|---|
| Uniform | 3.37 | 38/38 | 100% |
| Seeded random | 3.11 | 36/38 | 94.7% |
| Motion-based | 16.00 | 38/38 | 100% |
| Oracle event-aware (reused E2) | 15.53 | 38/38 | 100% |

This is event-window coverage, not model accuracy. Motion selection is defined by a frozen pixel-change score and may select movement frames that are not uniquely discriminative. Oracle selection uses simulator event metadata and is privileged. The exact public/private manifests, indices, source hashes, and coverage audit are in `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/`.

Offline constant-answer reference: because each condition has 19 positive and 19 negative histories, a constant Yes or constant No classifier would achieve 19/38 (50%) binary label accuracy on E2/E3. On E0/E1, either constant answer would be an unsupported guess on all 38 histories, regardless of the 19/38 lucky label matches. No model call is needed for these baselines.

### Cost to complete sampling comparison

The 76 primary 16-frame E1/E2 requests averaged about 16.90 seconds each. At that rate, 114 calls imply roughly 1,926 seconds (32 minutes) of inference. Applying the pinned H200 list-rate assumption and a 30% runtime margin plus 120 seconds scale-down gives about $3.96; applying the observed primary metered cost/time ratio gives about $4.85 with the same margin/scale-down. These are estimates, not a hard spending cap. I recommend an approval allowance of **$5.50** for the 114-call sampling run, one worker, no retries, reusing the existing model Volume. No paid execution has started.

## Offline physical support audit

Deferred. The current certificate code accepts bounded geometric observations (positions, timestamps, radii, observation-error bounds, speed bounds, and public query interval); the frozen VLM artifacts contain rendered frames but no independently derived pixel-based position tracks with defensible error bounds. Using simulator trajectories would violate the requested evidence-only support audit. An image tracker and independent uncertainty calibration would be substantial new work. No model response is recoded or physically certified here.

## Automated validation and human-review status

All 19 expanded pairs passed the frozen simulator-grounded automated audit (19/19; zero failed pairs). The audit checks labels, analytic contact/clearance, matching endpoints, E0/E1 image identity, equal E1/E2 budgets, E2/E3 event coverage, rendering, order, hashes, metadata stripping, camera/background, and renderer configuration. It also records two properties per pair as not established automatically: human answerability and absence of all semantic trajectory shortcuts. No independent human review was performed for the 19-pair expansion. The legacy human-review NO-PASS and two unresolved shortcut flags remain preserved; the post-review automated protocol amendment is disclosed and does not retroactively change that decision.

## Course-project conclusion

In this deterministic synthetic contact/near-miss evaluation, the model answered the 16-frame event-centered E2 histories correctly, while every E0/E1 case received an unsupported binary answer rather than abstention. The larger E3 reference produced 13 correct parsed answers, 16 valid errors, and 9 invalid outputs. This pattern supports a narrow observation about the frozen model and synthetic task: answer correctness and evidence-aware responding diverged, and more frames did not improve the valid E2 outcomes in this run. The diagnostic study found a No-only response pattern across its conditions and input-dependent parser validity, but it does not identify the causal mechanism. The study is exploratory, not independently human validated, and does not establish general VLM behavior, a physical reasoning deficit, or attention dilution.

## Sources and frozen records

- Primary numerical results: `outputs/expanded_primary_h200_20261205/analysis_expanded_19_pairs/RESULTS_SUMMARY.md`, `expanded_primary_results.json`, condition/pair/factor CSVs.
- Primary raw outputs and hashes: `outputs/expanded_primary_h200_20261205/raw_outputs.jsonl`, `execution_records.jsonl`, `execution_status.json`.
- Frozen automated pair audit: `outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json`.
- Original human decision and amendment: `data/review_returns/eligibility_decision.json`, `docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md`.
- Diagnostic results and cost records: `outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/`.
- Related-work review with source links and overlap boundaries: `docs/RELATED_WORK.md` and `docs/NOVELTY_MATRIX.csv`.
- Sampling manifest audit: `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/sampling_manifest_audit.json`.

## Addendum — HOT3D clip-001853 feasibility review

After the synthetic experiments were frozen, the already acquired clip-001853 RGB frames and annotations were reviewed. The clip contains a visible early eraser interaction, but no target object mesh or calibrated geometry-error bound is locally available for a defensible surface-distance/contact certificate. E0/E1 show only the eraser at rest and do not establish its earlier history; this is an organizer assessment, not independent answerability validation. The current real-video inference pilot is **STOPPED** and the clip is retained only as qualitative motivation/future work. No new model requests or data downloads occurred. Full review and visual evidence: `outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md`.

## Remaining work

1. If approved, execute the 114 sampling calls; retain the existing E2 rows as oracle and do not rerun them.
2. Complete offline aggregation of the sampling outputs and add those measured results to the report.
3. Optional: convert the course report into the requested final PDF/presentation packaging after the sampling decision. The present report and figures are already complete for the primary and diagnostic experiments.
