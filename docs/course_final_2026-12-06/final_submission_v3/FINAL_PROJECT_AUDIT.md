# Final Project Audit

This consolidated audit combines the initial read-only review of frozen records with the separately authorized sampling run completed later on 2026-12-06. Source of truth remains the raw request ledgers and manifests; this document does not replace them. No dataset changes or raw-output recoding occurred.

## Experiment status

| Study | Status and denominator | Result / boundary | Repetition decision |
|---|---|---|---|
| Legacy synthetic pilot | 8 logical requests; 6 succeeded on original attempts, 2 E3 OOMs retained, then exactly those 2 recovered once on H200+SDPA. Final effective set: 8/8 valid responses. There were 10 attempts including failures and recovery. | E0/E1 0/4 appropriate abstentions and 4/4 unsupported binary answers; E2 2/2 correct; E3 1/2 correct. PIS 0/1. Independent E2/E3 conditions. Original NO-PASS unchanged; protocol amendment enabled exploratory use. | Complete; do not rerun. Original OOM and recovery records preserved. |
| Expanded primary | 19 new pairs, 38 histories, 152 unique requests; 38 each E0–E3. 143 valid, 9 invalid (all E3). | E0 and E1: all No, 0/38 appropriate abstentions, 38/38 unsupported binary answers each; raw label match 19/38 each, not evidence-aware success. E2 38/38 correct. E3 13/38 full denominator correct; among valid 13/29, with 16 valid errors and 9 invalid. PIS 0/19. Pair transitions: 13 persistent correct, 16 valid regressions, 0 valid improvements, 9 invalid. | Complete; no request should be repeated. |
| 48-request mechanism diagnostic | 48 new requests over P001, P006, P008, P019; 16 E2/E3 responses reused as references, not rerun. 35/48 parser-valid; 13 invalid. | Valid responses all No; 18/48 full-denominator correct, 18/35 valid-only. Five invalid raw strings included “No”; eight had no extractable answer. Conditions were small and partly confounded; no mechanism established. | Complete exploratory diagnostic; preserve original parser results. |
| Sampling baselines, 114 requests | Complete: 114 new generations (38 Uniform, 38 seeded Random, 38 Motion-based), plus 38 exact Oracle E2 rows reused from the primary run. | Full-denominator accuracy: 21/38 Uniform, 21/38 Random, 29/38 Motion, 38/38 reused Oracle. All new responses valid; no abstentions. Pair bootstrap and coverage metrics are in `SAMPLING_COMPARISON_RESULTS.md`. | Complete; preserve raw outputs and analysis. No 60/72-request runs. |
| Geometry-guided sampling | Offline only, P005–P019: 15 previously model-inspected pairs / 30 histories; exactly 16 selected frames from 180 scanned RGB frames. No new VLM calls. A separate v1 tracking/selection audit also reports 19 pairs / 38 histories; keep cohorts separate. | On the 30-history subset, contact-frame coverage 31.0%; Uniform 8.9%, Motion 37.7%, minimum-distance 72.9%, Oracle 45.2%. Negative closest approach within ±2 frames: geometry 15/15, Uniform 8/15. RGB threshold classifier 30/30 for geometry, uniform, motion, minimum-distance, oracle; this is a tolerance rule and not a certificate. No VLM benefit measured. | Offline result complete; not independent held-out evidence. |
| RGB minimum-distance audit | Exact saved model-visible PNGs; 19 pairs / 38 histories / 2,470 condition images, zero hash/count errors, zero E0/E1 byte-identity failures, and E2 frames retained in E3. | Binary rule `Yes iff minimum estimated gap <= 8 px`; 19/38 E0/E1 label matches (all No), 38/38 E2/E3. No abstention; threshold lacks independent calibration and is not physical contact certification. | Complete, retrospective; no tuning or rerun. |
| Physical support verifier | Post-hoc check over 38 histories. | Fixed 300 px/s relative-speed assumption exceeded in all 38 histories; zero certificates. 143 valid model responses remain unresolved under this verifier; 9 invalid responses remain invalid. Failure to certify is not proof of ambiguity. | Failed assumption preserved; no replacement speed bound or certificates claimed. |
| Real-video feasibility | HOT3D clip-001853 bounded review only; no VLM inference. | STOP for the proposed real-video pilot: object mesh, calibrated contact error bounds, and independent answerability support unavailable. Qualitative motivation only. | Complete feasibility decision; no more videos acquired. |

## Automated dataset gate and human-review status

The read-only validation record reports 19/19 pairs passing automated checks, with 16 checks per pair for labels, analytic contact/clearance, initial/final state, E0/E1 identity, equal E1/E2 budgets, E2/E3 coverage, image hashes, order, label stripping, and rendering consistency. Two properties are explicitly null/unresolved: unintended trajectory shortcuts and human answerability. Expanded pairs received no independent human validation. Preserve the original one-pair human-review **NO-PASS** and its two shortcut concerns; the subsequent automated-gate amendment did not reverse that record.

## Provenance and discrepancies to retain

- Primary raw output: `outputs/expanded_primary_h200_20261205/raw_outputs.jsonl` (152 rows; SHA-256 recorded in `analysis_expanded_19_pairs/RESULTS_SUMMARY.md`). Model revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`; BF16; original SDPA; H200; zero retries. Observed incremental Modal meter: $7.37428078; not a provider-enforced cap.
- Primary `execution_status.json` field `last_peak_allocated_gib=34.02` is the last-request value, not the maximum. The result summary reports maximum request peak allocated/reserved of 85.30/89.68 GiB. Do not conflate the status field with a run-wide maximum.
- `runtime_since_first_smoke_seconds` includes compatibility-smoke/runtime overhead; use request-level inference times for inference-only totals.
- Original primary records preserve source frame order and hashes. The original primary calls did not record complete processed pixel-tensor hashes, so exact tensor-byte identity across preprocessing cannot be retroactively asserted. The later 48-call diagnostic recorded pixel tensors, but that is a distinct experiment.
- Sampling event-coverage manifests are private/post-selection audit products; never pass them as model inputs.

## Claims supportable now

Supported only for this exploratory synthetic setup: E0/E1 all-No behavior; perfect E2 classification for the chosen model; E3 valid-answer regression and invalid outputs; RGB threshold rule's condition-level behavior; offline sampling coverage trade-offs; and zero verifier certificates under a violated speed assumption.

Not established: human answerability, absence of all shortcuts, a causal mechanism for E3 decline, general VLM failure, physical contact certification by the 8 px rule, benefit of sampling methods for VLM accuracy, or independent generalization.

## Course requirement note

The researcher clarified that this work is the independent Final Course Project, worth 40% (proposal presentation 5%, one-page proposal 5%, final presentation 15%, final report/paper 15%), and is not Assignment 3. A3-specific policy-learning and robot-run-video requirements are therefore not applied. This final submission includes the report, presentation, speaker notes, code/evaluation records, and an individual contribution statement. The exact Final Project Canvas rubric was not present in the audited workspace; compliance is assessed against the supplied grading breakdown and project scope, not inferred A3 requirements.

## Audit decision

The frozen sampling comparison is now complete within the user's 114-generation authorization. The final package reports the 19-pair results separately from the legacy pilot, preserves all prior failures and human-review records, and leaves the 60-request geometry-guided and 72-request geometry-grounded studies unexecuted. No further inference is required for course submission.
