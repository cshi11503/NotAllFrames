# Seeing Enough — Geometry-Grounded Reasoning Pilot v2 Results

**Status: Completed exploratory representation ablation; not independent validation.** This report uses only the frozen four-pair v2 manifest and the 24 preserved successful remote results. It does not alter or replace the finalized course submission.

## Scope and integrity

- Four previously examined physical-history pairs; eight histories.
- Three matched input representations: Visual-only, Geometry-only, and RGB + Geometry.
- Eight requests per condition; 24 unique request IDs; all 24 have durable raw results and all IDs match the frozen manifest SHA-256 `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`.
- Visual-only and RGB + Geometry each used the same 16 selected RGB frames per history. Geometry-only used the 16 observations derived from those selected frames. The source observations were identical across conditions within each history.
- Model and execution: Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`; H200 139.81 GiB; BF16; SDPA; PyTorch `2.6.0+cu124` (the pinned `2.6.0` release), Transformers `4.51.3`, qwen-vl-utils `0.0.10`; one sequential worker; 128 generated-token ceiling.
- Original startup failure, first partial-run errors, remote Volume results, and resumed raw responses are preserved separately. The two first successful results were not rerun. The 22 IDs without durable results were submitted once by the fail-fast continuation. The continuation finished 22/22 with no failures and no automatic retries.

## Main descriptive results

Full-history label accuracy uses all eight histories in each condition. Invalid parser outputs are not converted to answers or abstentions.

| Condition | Valid / expected | Yes | No | Insufficient Evidence | Invalid | Full-denominator accuracy | Contact | Near-miss | Both histories correct per pair |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Visual-only | 8/8 | 4 | 4 | 0 | 0 | 8/8 (100%) | 4/4 | 4/4 | 4/4 |
| Geometry-only | 2/8 | 0 | 0 | 2 | 6 | 0/8 (0%) | 0/4 | 0/4 | 0/4 |
| RGB + Geometry | 6/8 | 4 | 0 | 2 | 2 | 4/8 (50%) | 4/4 | 0/4 | 0/4 |

Valid-only binary accuracy was Visual-only 8/8, Geometry-only 0/0 (no valid binary answers), and RGB + Geometry 4/4. The last figure masks the negative-class failures; the full denominator and class-specific results are the appropriate summary. Ordinary paired correctness is not PIS: no condition-specific answerability labels were established, so PIS, correct-abstention, unsupported-answer, and evidence-sufficiency scores are not reported.

The frozen parser marked **8/24** responses invalid: six Geometry-only and two RGB + Geometry. Every invalid response ended at exactly 128 generated tokens and contained incomplete JSON. The adapter did not record a termination-reason field, so output-cap truncation is strongly indicated by the token counts and raw endings but the termination reason itself is unavailable. These remain invalid under the frozen parser; no alternate parsing was applied.

## Matched-history transitions

The VLM requests were independent calls, not a conversation or sequential answer revision.

- Visual-only → Geometry-only (8 histories): `Yes → Insufficient Evidence` 2; `No → invalid` 4; `Yes → invalid` 2.
- Visual-only → RGB + Geometry: `Yes → Yes` 4; `No → Insufficient Evidence` 2; `No → invalid` 2.
- Geometry-only → RGB + Geometry: `Insufficient Evidence → Yes` 2; `invalid → invalid` 2; `invalid → Yes` 2; `invalid → Insufficient Evidence` 2.

The augmented condition answered all four contact histories correctly and returned no valid `No` for the four near-miss histories. That is a descriptive pattern on four exposed pairs, not evidence that geometric text caused a particular reasoning failure. Geometry-only produced two valid abstentions and six cap-length invalid outputs; answerability was not independently established, so those abstentions cannot be called correct.

## Computation and input accounting

| Condition | Mean text input tokens | Visual tokens/request | Mean generation latency | Mean client elapsed | Max allocated memory |
|---|---:|---:|---:|---:|---:|
| Visual-only | 19,296 | 19,136 | 17.12 s | 22.03 s* | 34.02 GiB |
| Geometry-only | 3,643 | none | 3.03 s | 5.98 s* | 16.76 GiB |
| RGB + Geometry | 22,809 | 19,136 | 18.30 s | 26.66 s | 34.05 GiB |

Across the 24 requests, text input totaled 365,986 tokens, visual tokens totaled 306,176, and generated tokens totaled 2,503. All image requests processed 16 ordered source images at 1280×720. Overall peak allocated memory was 34.05 GiB. The maximum reported reserved memory was 36.23 GiB. Reserved memory is an allocator high-water measure and can retain cached blocks from earlier calls in the same worker; condition-separated reserved-memory values should not be read as isolated comparisons.

`*` Client elapsed means exclude the two responses recovered from durable Volume storage because client round-trip durations were not recorded for those calls. Generation latency is recorded for all outputs. The 22-request continuation took 409.56 seconds locally. Modal billing after execution reported metered `$24.15361144`, billed `$0.00`, and credits adjustment `−$22.22`. Relative to the recorded pre-phase metered baseline `$23.13361144`, the observed workspace metered increase was `$1.02`; this includes setup and failed attempts and cannot be allocated exactly per model request. The $8 amount was a planning limit, not a provider-enforced cap.

## Offline reference

The deterministic RGB minimum-distance rule remains an offline reference at 8/8 on these previously exposed histories. Its 8 px threshold is uncalibrated, it has no abstention, and it is not a physical contact certificate. Constant-No is 4/8. Neither baseline establishes generalization.

## Interpretation and limits

On these four previously examined pairs, Visual-only achieved 8/8 descriptive label accuracy, Geometry-only achieved 0/8 under the full denominator with six malformed cap-length outputs, and RGB + Geometry achieved 4/8. The small exposed sample does not establish that vision is generally better than explicit geometric input, nor identify a causal mechanism. The invalid-output pattern is consistent with the 128-token cap truncating verbose geometry-condition JSON; termination metadata is absent, so this remains a supported engineering diagnosis rather than a verified finish reason.

This pilot does not test evidence sufficiency or physical certification. Human answerability remains unvalidated; the legacy human-review NO-PASS and unresolved shortcut concerns remain in force. The original course submission, frozen v2 manifest, model settings, prompts, and prior experiments were not modified.

## Reproducibility artifacts

- Raw resumed outputs: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_resume_01_2026-12-06/responses.jsonl`.
- Frozen-parser scoring: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_resume_01_2026-12-06/scoring.json`.
- Execution analysis: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_resume_01_2026-12-06/final_execution_analysis.json`.
- Resume completion and accounting: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_resume_01_2026-12-06/completion.json`.
- Exact two-request live compatibility outputs: `outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_retry_01_2026-12-06/responses.jsonl`.
- Scoring implementation: `method_dev/geometry_guided_v2/score_pilot_v2.py`.
- Summary generator: `method_dev/geometry_guided_v2/summarize_formal_v2_results.py`.
