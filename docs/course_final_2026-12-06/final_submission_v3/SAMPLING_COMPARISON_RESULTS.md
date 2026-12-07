# Frozen 16-Frame Sampling Comparison — Results

This is the 19-pair expanded cohort only. Oracle E2 outputs are reused from the frozen primary experiment; only Uniform, Seeded Random, and Motion-based required 114 new generations. The earlier pre-generation failure is preserved separately and is not an extra generated response.

All four methods contain 38 histories (19 pairs, 19 positive and 19 negative). Per-method accuracy uses the full 38-history denominator; pair-macro accuracy gives each two-history pair equal weight. This small synthetic set supports descriptive comparisons, not broad generalization.

## Results

| Strategy | Correct / 38 | Valid / 38 | Yes | No | Abstain | Invalid | Positive acc. | Negative acc. | Both histories correct pairs | Any event-window frame | Mean event-window frames | Pos. with actual contact frame | Neg. with closest-approach frame | Mean infer sec | Peak allocated GiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Uniform | 21/38 (55.3%) | 38/38 | 2 | 36 | 0 | 0 | 10.5% | 100.0% | 2/19 | 38/38 | 3.37 | 19/19 (38/425 frames) | 4/19 | 16.73 | 34.02 |
| Seeded random | 21/38 (55.3%) | 38/38 | 2 | 36 | 0 | 0 | 10.5% | 100.0% | 2/19 | 36/38 | 3.11 | 14/19 (31/425 frames) | 3/19 | 16.77 | 34.02 |
| Motion-based | 29/38 (76.3%) | 38/38 | 10 | 28 | 0 | 0 | 52.6% | 100.0% | 10/19 | 38/38 | 16.00 | 13/19 (65/425 frames) | 13/19 | 17.03 | 34.02 |
| Oracle E2 (reused) | 38/38 (100.0%) | 38/38 | 19 | 19 | 0 | 0 | 100.0% | 100.0% | 19/19 | 38/38 | 15.53 | 19/19 (184/425 frames) | 2/19 | 16.79 | 34.02 |

## Pair-matched transitions relative to Oracle E2

| Strategy | Valid-history transitions (Oracle → strategy) | Pairs both fully correct (strategy) | Strategy-only fully correct pairs | Oracle-only fully correct pairs | Oracle correct → strategy incorrect | Oracle incorrect → strategy correct |
|---|---|---:|---:|---:|---:|---:|
| Uniform | `{"correct_to_correct": 21, "correct_to_incorrect": 17}` | 2/19 | 0/19 | 17/19 | 17 | 0 |
| Seeded random | `{"correct_to_correct": 21, "correct_to_incorrect": 17}` | 2/19 | 0/19 | 17/19 | 17 | 0 |
| Motion-based | `{"correct_to_correct": 29, "correct_to_incorrect": 9}` | 10/19 | 0/19 | 9/19 | 9 | 0 |

## Matched comparison between non-oracle methods

| Comparison | Pair-mean accuracy difference | Pair bootstrap 95% interval | Pairs better / tied / worse | Identical model answers | Identical selected sets | Mean frame-set Jaccard |
|---|---:|---:|---:|---:|---:|---:|
| Seeded random minus Uniform | +0.000 | [-0.079, +0.079] | 1/17/1 | 36/38 | 0/38 | 0.053 |
| Motion-based minus Uniform | +0.211 | [+0.105, +0.316] | 8/11/0 | 30/38 | 0/38 | 0.049 |
| Motion-based minus Seeded random | +0.211 | [+0.079, +0.342] | 9/9/1 | 28/38 | 0/38 | 0.041 |

## Interpretation guardrails

Event-opportunity-window coverage, exact simulator contact-frame coverage, and closest-approach frame coverage are reported separately. Frame inclusion alone does not establish that a human or model can answer the question. The Oracle column is privileged and reuses prior E2 results; it is not an additional deployable method or a new inference condition. Motion sampling inspected source imagery to compute image differences; its 16-frame VLM budget does not represent only 16 source observations. The sampling comparison does not establish causal effects of event coverage because selected inputs differ in many correlated ways.

The recovery generated 114/114 validly recorded requests in 2422.1 seconds. Workspace metering changed by $4.32 from the pre-attempt baseline to the final snapshot; billed amount was zero after credits. The first, pre-generation processor-check failure cost is included in that workspace delta. Metering is workspace-level and may be delayed; it is not exact per-app attribution, and no provider-enforced per-run cap was active.

## Reproducibility artifacts

- `raw_outputs.jsonl`: all 114 raw VLM outputs and per-request processor, runtime, and memory diagnostics.
- `evaluation_rows.jsonl`: frozen parser answer and evaluation label join.
- `oracle_reused_e2.jsonl`: 38 valid prior E2 outputs with source hashes.
- `request_level_results.csv`: request results joined to simulator-only coverage evaluation.
- `strategy_summary.csv`: strategy-level metrics.
- `paired_transitions.csv`: history and pair-level transitions versus Oracle E2.
- `pair_method_comparisons.csv`: within-pair bootstrap differences and frame-set overlap.
- `sampling_results.pdf` / `.png`: reproducible strategy accuracy and coverage figure.
- `run_audit.json`: completion, hashes, metering snapshots, and provenance.
- Failed pre-generation attempt remains in the parent directory and is not overwritten.
