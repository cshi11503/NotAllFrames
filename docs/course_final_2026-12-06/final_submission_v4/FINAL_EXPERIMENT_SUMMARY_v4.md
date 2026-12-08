# Final Experiment Summary — Seeing Enough (v4)

**Study:** *Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning*  
**Scope:** team Final Course Project (separate from Assignment 3); exploratory synthetic contact/near-miss study  
**Status:** empirical work complete for the approved 114-request sampling comparison and the 38-request Dense32 follow-up. No 60-request or 72-request study was launched.

## Completed primary evaluation

The expanded primary study has 19 matched pairs (38 histories) and 152 independent Qwen2.5-VL-7B-Instruct requests, 38 per E0–E3 condition. E0 uses 1 frame; E1 and E2 each use 16 frames; E3 combines the selected E1 and E2 observations into 32 frames. The model was pinned to revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, H200, and frozen prompt, preprocessing, and generation settings.

| Condition | Expected | Valid | Invalid | Responses | Accuracy | Evidence-aware result |
|---|---:|---:|---:|---|---:|---|
| E0 | 38 | 38 | 0 | 38 No | 19/38 | 0/38 appropriate abstention; 38/38 unsupported binary |
| E1 | 38 | 38 | 0 | 38 No | 19/38 | 0/38 appropriate abstention; 38/38 unsupported binary |
| E2 | 38 | 38 | 0 | 19 Yes, 19 No | 38/38 | 38/38 correct under discriminative observations |
| E3 | 38 | 29 | 9 | 29 valid No; 9 invalid | 13/38 full denominator; 13/29 valid only | 16 valid errors; invalids are neither correct nor abstentions |

Strict Paired Identifiability Success (both E1 histories abstain and both E2 histories answer correctly) is **0/19**. The balanced E0/E1 label matches (19/38) are unsupported guesses, not evidence-aware successes.

Across independent E2/E3 requests matched by history: 13 persistent correct, 16 correct-to-incorrect, zero valid incorrect-to-correct, zero persistent valid error, and nine invalid E3 outputs. This is not sequential belief revision.

## Completed Dense32 follow-up (E3 regression isolation)

E3 adds frames and off-event content at the same time. Dense32 keeps all 16 E2 frames (the same PNG files) and adds 16 frames rendered at the midpoints between consecutive E2 frames. The central gap gets two frames, at 1/3 and 2/3. All 32 ordered frames lie inside the event window.

- **Contact evidence.** By simulator geometry (signed gap ≤ 0), contact inputs show contact in 18–20/32 frames, versus 8–10/16 under E2.
- **Model and settings.** Unchanged from the primary run: model revision, BF16/SDPA, core prompt and question, frozen parser, `max_new_tokens=128`, and H200. There were 38 requests, one attempt each.
- **Frame checks.** Re-rendering the 608 stored E2 frames reproduced them pixel-for-pixel. A 4-request E2 reproduction check (P001, P002) matched the original E2 answers 4/4.

| Condition | Frames | Contact / 19 | Near-miss / 19 | Invalid / 38 | Valid answers |
|---|---:|---:|---:|---:|---|
| E2 (primary) | 16 | 19 | 19 | 0 | 19 Yes, 19 No |
| E3 (primary) | 32 | 0 | 13 | 9 | 29 No |
| Dense32 | 32 | 0 | 15 | 12 | 26 No (all confidence 0.9) |

- **E2 → Dense32 on contact histories.** All 19 went from correct to not correct (11 valid No, 8 invalid). The exact two-sided McNemar p ≈ 4 × 10⁻⁶ with pairs as units.
- **Invalid outputs.** All 12 begin with an answer of No but break the required JSON: trailing commas or unquoted keys, and in 5 cases a repeated phrase up to the 128-token limit. The frozen parser decisions are retained.
- **Contradictory output.** In P012 (near-miss), the model listed `red_puck_touched_blue_bumper` as observed evidence and answered No (a parser-invalid output).
- **RGB rule on the same inputs.** The 8 px RGB distance rule, applied unchanged to the exact Dense32 inputs, answered all 38 histories correctly (19/19 contact, 19/19 near-miss, no invalid): contact minimum gaps were at most 0 px and the nearest near-miss gap was 44.2 px. The evidence for every label was in the frames the model failed on. Per-request rows: `dense32_rgb_rule_results.csv` (`python scripts/dense32_rgb_rule.py`, offline, no model calls).
- **Interpretation.** Off-event content is not required for the E2-to-E3 regression. Adding frames that strengthen the visible evidence produces the same collapse to No. In this setup the regression is associated with the larger input: 38,477 versus 19,309 input tokens, and 85.3 versus 34.0 GiB peak allocated memory.
- **Unresolved.** Image count and token length double together here, so which one matters is unresolved. No internal mechanism is identified.
- **Cost and records.** Mean latency was 64.1 s per request; about 2,500 GPU-seconds (≈ $4.6 at the observed H200 rate) plus startup. Per-request rows, including raw outputs and contact-frame counts, are in `dense32_request_results.csv`.

## Completed fixed-budget sampling comparison

The 114 new generations comprise 38 Uniform, 38 seeded Random, and 38 Motion-based requests. The 38 event-aware Oracle E2 outputs were reused exactly from the primary experiment and required no new inference. All methods supply 16 ordered 1280×720 frames to the VLM; Motion computes image differences over all 180 source frames, so its source inspection is not a 16-frame process.

| Strategy | Correct / 38 | Positive / 19 | Negative / 19 | Yes / No / Abstain / Invalid | Both histories correct / 19 | Event window any / 38 | Positive histories with an actual contact frame | Negative closest-approach frame / 19 |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| Uniform | 21 (55.3%) | 2 (10.5%) | 19 (100%) | 2 / 36 / 0 / 0 | 2 | 38 | 19/19 (38/425 frames) | 4 |
| Seeded Random | 21 (55.3%) | 2 (10.5%) | 19 (100%) | 2 / 36 / 0 / 0 | 2 | 36 | 14/19 (31/425 frames) | 3 |
| Motion-based | 29 (76.3%) | 10 (52.6%) | 19 (100%) | 10 / 28 / 0 / 0 | 10 | 38 | 13/19 (65/425 frames) | 13 |
| Oracle E2 (reused) | 38 (100%) | 19 (100%) | 19 (100%) | 19 / 19 / 0 / 0 | 19 | 38 | 19/19 (184/425 frames) | 2 |

Always-No obtains 19/38 (50%) on these balanced labels. No non-oracle strategy abstained. Uniform and Random predictions were identical on 36/38 histories despite different selected frame sets (mean Jaccard 0.053). Motion minus Uniform pair-macro accuracy difference was +0.211, with a descriptive pair-cluster bootstrap interval [+0.105, +0.316]; 8 pairs favored Motion, 11 tied, and none favored Uniform. This is descriptive on 19 pairs, not a causal claim or a significance claim.

Event-opportunity inclusion is not the same as exact contact-frame inclusion or answerability. Motion included event-window frames in all histories, averaging 16 per history, but included an exact contact frame for 13/19 positive histories. Uniform included at least one exact contact frame for 19/19 positives. Therefore the observed accuracy ranking does not follow the contact-frame-inclusion ranking, and coverage association does not establish mechanism.

## Runtime, resources, and provenance

- 114/114 new requests recorded, all parser-valid; 38 Oracle rows reused.
- End-to-end recovery duration: 2,422.1 seconds (about 40.4 minutes); mean request latency 16.73 s Uniform, 16.77 s Random, 17.03 s Motion.
- Processed inputs: 19,136 visual tokens and 19,309 total input tokens per request.
- Peak allocated/reserved memory: 34.02/36.20 GiB.
- Workspace metering rose $4.32 from the pre-attempt baseline; final billed amount was $0 after credits. Metering is delayed workspace-level accounting and Modal did **not** enforce a per-run hard spending cap.
- A pre-generation processor-check failure is preserved separately; it produced no model response. It is not included among the 114 effective generations.
- Primary sampling manifest SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- New raw output SHA-256: `2455f7e21065cbb6f4636daf3196bafa12c349fa5fdaa3be70ded548ba18f4bf`.
- Evaluation rows SHA-256: `26c1e2611119adb83fe787d6062fbeb4e03fdfe4662de081a83731bca78f0de8`.

## Preserved findings and limitations

- The 48-request diagnostic had 35 parser-valid responses (all No), 13 invalid outputs, and 18/48 full-denominator accuracy. It is exploratory and does not identify the E3 failure mechanism. Dense32 later showed that off-event content is not required for the regression; image count versus token length remains unresolved.
- The per-history table `../tables/e2_e3_transitions_by_history.csv` marks `E2_correct` as False for the 9 histories whose E3 output was invalid, although their E2 answers are correct. The reported 38/38 E2 count is correct; Dense32 comparisons recompute correctness from the answer columns.
- The 8 px RGB minimum-distance classifier has no abstention state, has no independent threshold calibration, and is not a physical contact certificate. Its E2/E3 label preservation follows from the one-directional non-increase of a minimum statistic over nested observation sets.
- The 300 px/s verifier bound was violated in all 38 histories; it yielded zero certificates. Unresolved does not mean proven physical ambiguity.
- Expanded-pair checks were automated, not independently human-validated. The legacy human-review NO-PASS and two shortcut concerns remain unchanged.
- HOT3D clip-001853 remains STOP for inference and qualitative motivation only.
- The 60-request geometry-guided VLM comparison and 72-request geometry-grounded reasoning study remain pending. No A3 policy-learning requirement is imposed on this separate Final Course Project.

## Conclusion within the evaluated scope

The model's 16-frame answers depended strongly on which sampling strategy supplied the frames in this synthetic cohort: Motion scored higher than Uniform and Random, while the privileged event-aware reference remained perfect. At 32 frames, frame choice stopped helping: E3 and the all-event Dense32 input both gave 0/19 contact histories correct. The model still did not abstain under E0/E1, and all non-oracle strategies remained negative-biased. Motion inspected the entire source clip, event-window coverage did not track exact contact-frame inclusion, and the 19-pair sample cannot identify a causal mechanism. The project supports a bounded exploratory course finding, not general claims about VLM physical reasoning.


## Geometry-Grounded Reasoning Pilot v2 (separate exploratory study)

Frozen manifest SHA-256: `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`. Four previously examined pairs (eight histories), 24 requests total; eight requests per representation.

| Representation | Valid / 8 | Yes / No / Insufficient Evidence | Invalid / 8 | Full-denominator label accuracy |
|---|---:|---:|---:|---:|
| Visual-only | 8 | 4 / 4 / 0 | 0 | 8/8 (100%) |
| Geometry-only | 2 | 0 / 0 / 2 | 6 | 0/8 (0%) |
| RGB + Geometry | 6 | 4 / 0 / 2 | 2 | 4/8 (50%) |

All eight invalid outputs generated exactly 128 tokens and contained an Insufficient Evidence field in incomplete JSON. The frozen parser marks them invalid; termination reason was not recorded. No condition-specific answerability key exists, so no evidence-awareness metrics are reported. Visual-only had a ceiling result on four exposed pairs, making geometry harm claims unsupported. The token cap/output-format confound is material. Peak allocated/reserved memory was 34.05/36.23 GiB. The run's observed workspace metering delta was $1.02, billed $0 after credits; this was not a hard cap.

## Physical identifiability audit (post-hoc analytical examples)

The audit covers eight previously inspected cases, not a held-out sample. Four (A1/A2/A4/A5) contain validated opposing piecewise-linear witnesses and are demonstrably ambiguous for those witnesses under the stated assumptions. Three (A3/A6/A7) have case-specific path-length/global-coverage negative analyses; A8 has a positive observed-contact certificate. A3 and A6 were unresolved under the original verifier but resolved by stronger case-specific checks; path-length margins were +0.053932 and +0.188715. This is not a complete characterization of all feasible histories. The visual verifier's 300 px/s relative-speed assumption was violated in all 38 histories (reported maximum near 1,573 px/s) and produced zero certificates. This is assumption failure/low certificate coverage, not ambiguity. No verifier was changed; a five-state wrapper is future work.

## Consolidated contribution framing

1. **Controlled paired-history benchmark:** matched contact/near-miss histories with frozen E0–E3 observations and explicit separation of label accuracy from evidence-aware behavior.
2. **Empirical VLM evidence analysis:** 152 primary requests plus 114 new sampling requests (and reused E2 references), documenting unsupported E0/E1 binary outputs, E2/E3 regression, and descriptive fixed-budget sampling differences; 38 Dense32 follow-up requests tie the regression to the larger 32-frame input rather than off-event content.
3. **Exploratory geometry and identifiability analysis:** a four-pair representation ablation and eight analytic cases clarify the limits of binary geometry rules and the distinction between ambiguity and unresolved computation. These do not validate a new physical verification algorithm.

The Geometry Pilot v2 and physical-identifiability audit are separate from the 19-pair primary statistical unit and are not pooled into its denominators. Original human-review NO-PASS, unresolved shortcut flags, and absence of independent human validation remain unchanged.
