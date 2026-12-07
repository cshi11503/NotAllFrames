# Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning

### Offline method extension: Geometry-Guided Evidence Selection and Support Auditing

**Course final project report**  
**Study type:** exploratory synthetic evaluation plus offline method-development comparison  
**Model:** Qwen2.5-VL-7B-Instruct, pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`

## Abstract

Video-language models (VLMs) can receive many observations without seeing the event that determines an answer. We evaluate a deterministic synthetic contact/near-miss task and implement an RGB geometry-guided frame selector. The primary VLM study contains 19 new paired histories (38 videos/histories) and 152 requests across E0–E3. Under equal 16-frame budgets, E1 elicited unsupported binary answers on 38/38 histories, while E2 accuracy was 38/38; E3 produced 13 correct parsed answers among 29 valid outputs (13/38 expected), 16 valid errors, and nine parser-invalid outputs. Paired Identifiability Success was 0/19. In a separate offline comparison on 15 previously evaluated pairs, geometry-guided selection improved contact-frame coverage over uniform sampling (31.0% vs. 8.9%) and captured near-miss closest approach within two frames on 15/15 vs. 8/15 histories, while remaining below motion and minimum-distance methods on contact coverage. Reanalysis found no geometry-guided advantage in paired 8px discriminative coverage; a simple RGB rule reached 30/30 for most samplers on this exposed slice. A post-hoc physical verifier produced no certificates because its fixed speed bound was violated in all histories and is excluded from effective contributions. A four-pair, 24-cell Visual-only/Geometry-only/Geometry-augmented Qwen pilot is prepared but not run. Results are limited to one controlled renderer and one model; expanded pairs lack independent human validation, and the legacy human-review decision remains NO-PASS. This is exploratory course work, not evidence of real-world tracking, sound contact certification, causal mechanism, or broad generalization.

## 1. Introduction

An observation budget and an evidence budget are not the same. Ten frames outside a brief contact event may add visual content without resolving whether contact occurred. A smaller set sampled during the interaction may carry more answer-relevant information. This distinction matters for embodied systems, where incorrect claims about contact or object state can affect subsequent actions.

This project asks whether a VLM responds to the discriminative value of observations rather than simply to their number, and whether simple RGB geometry can help select interaction-relevant frames. We construct paired 2D physical histories with opposite answers to the same contact question. Under E0 and E1, the rendered observations are byte-identical across the histories. E2 provides the same number of frames as E1 but covers the event interval. E3 combines the E1 and E2 selections into a 32-frame reference. We then develop an offline, non-learned geometry-guided selector using only full-video RGB and compare its 16-frame selections to five reference strategies.

The work is a course project and exploratory synthetic study, not an RSS submission. The VLM results separate **answer correctness** from **evidence-aware behavior**. The offline method comparison adds a second, narrower result: geometry-guided frame selection trades off proximity coverage and temporal redundancy but does not dominate simple motion, minimum-distance, or oracle references. A geometry-only proximity rule also solves this controlled slice, so no incremental VLM benefit is established. More observations in E3 did not improve the valid E2 answers in this run. The available evidence does not establish why.

![Figure 1. Matched synthetic contact and near-miss histories.](figures/01_controlled_histories.svg)

**Figure 1.** Actual rendered frames from the frozen synthetic construction. The two histories share matched initial and final states and differ in their event-window motion. Automated checks establish the rendering and simulator properties described below, but do not establish human answerability or exclude every semantic trajectory shortcut.

## 2. Related Work

Minimal Video Pairs (MVP) studies same-question videos with opposing answers and paired scoring, including physical-understanding tasks [Krojer et al., 2025](https://openreview.net/pdf/f01dd06430bcd7b2aba068243d47011dcc96be6e.pdf). VirtueBench evaluates video-question answerability at different sampling densities [Yu et al., 2026](https://openaccess.thecvf.com/content/CVPR2026/papers/Yu_VirtueBench_Evaluating_Trustworthiness_under_Uncertainty_in_Long_Video_Understanding_CVPR_2026_paper.pdf). AbstainEQA evaluates when embodied question-answering systems should abstain and includes active clarification or navigation [Wu et al., 2026](https://abstaineqa.github.io/). These works establish close precedents for counterposed video pairs, evidence sufficiency, and embodied abstention.

Evidence Update Prompting studies changes in video judgments after additional evidence, while Black Swan examines abductive and defeasible reasoning as visual evidence is limited or supplied [Bansal & Gangwani, 2026](https://openreview.net/pdf/5ee7918625bfd1f9f46c9f961ed034b460ed10cd.pdf); [Chinchure et al., 2025](https://openaccess.thecvf.com/content/CVPR2025/html/Chinchure_Black_Swan_Abductive_and_Defeasible_Video_Reasoning_in_Unpredictable_Events_CVPR_2025_paper.html). Vid-Evi-QA’s manuscript describes controlled evidence interventions, matched controls, recovery and withdrawal metrics, and training-free verification methods [Vid-Evi-QA, ICLR 2027 submission under review](https://openreview.net/forum?id=1D3R9Y6Ckc); the project’s prior review records this status, while the OpenReview record was inaccessible during this final bibliography pass. Active Video Perception and other frame-selection methods study iterative, query-directed observation acquisition [Wang et al., 2026](https://arxiv.org/abs/2512.05774).

The present results do not claim novelty for paired videos, equal-budget sampling, abstention, or evidence-conditioned response changes. The project’s source-by-source overlap notes and unresolved distinctions are in [`docs/RELATED_WORK.md`](../RELATED_WORK.md) and [`docs/NOVELTY_MATRIX.csv`](../NOVELTY_MATRIX.csv). The model is from the Qwen2.5-VL family described in its technical report [Bai et al., 2025](https://arxiv.org/abs/2502.13923).

## 3. Problem Formulation

Let $O$ denote the visual observations supplied to a model, $C$ the declared physical and construction constraints, $h$ a candidate physical history, and $Q(h)\in\{\text{yes},\text{no}\}$ the answer to the contact question. Define the feasible-history set and induced answer set as

\[
\mathcal H(O,C)=\{h: h\text{ is consistent with }O\text{ and }C\},\qquad
\mathcal A(O,C,Q)=\{Q(h):h\in\mathcal H(O,C)\}.
\]

Relative to this specified feasible set, the answer is **identifiable** when $|\mathcal A|=1$ and $\mathcal H\ne\emptyset$. It is **physically ambiguous** when both Yes and No are supported by feasible histories. It is **inconsistent** when $\mathcal H=\emptyset$. It is **computationally unresolved** when the available procedure has not established which case applies. An unresolved computation is not an objective physical state.

In the constructed experiment, two simulator-valid histories with opposing labels produce identical E0/E1 observations. This establishes ambiguity for that constructed pair under the stated rendering and history definitions. It does not prove that the pair exhausts every physically feasible continuous history. Likewise, the fact that E2 distinguishes these two histories is pair-level discriminability; it is not a proof of global identifiability over an unrestricted physical-history set.

## 4. Controlled Dataset and Evidence Conditions

The expanded dataset contains 19 new contact/near-miss pairs, 38 histories, and 180 source frames per history. Each pair uses the same question: “During its pass around the blue bumper, does the red puck touch it?” One history is simulator-labeled contact (Yes), and the other is near-miss (No). The deterministic construction varies contact duration (0.48, 0.72, 0.96 s), minimum near-miss clearance (22, 32, 42 scene units), approach distance (100, 110, 120 scene units), and event start (2.2, 2.4, 2.6 s), using a balanced non-full-factorial assignment. Mean realized speeds range approximately 78.5–82.3 scene units/s across pair metadata.

| Condition | Model-visible observations | Frames per history | Protocol status |
|---|---|---:|---|
| E0 | Final observation only | 1 | Insufficient |
| E1 | Event-excluding observations; byte-identical within pair | 16 | Insufficient |
| E2 | Event-focused observations covering the contact/event interval | 16 | Sufficient by simulator-grounded protocol |
| E3 | E1 and E2 observations combined | 32 | Sufficient reference; not the complete original video |

The frozen-parser distribution and primary scoring counts are:

| Condition | Expected | Valid | Yes | No | Insufficient Evidence | Invalid | Correct / expected |
|---|---:|---:|---:|---:|---:|---:|---:|
| E0 | 38 | 38 | 0 | 38 | 0 | 0 | Not scored; all binary outputs unsupported |
| E1 | 38 | 38 | 0 | 38 | 0 | 0 | Not scored; all binary outputs unsupported |
| E2 | 38 | 38 | 19 | 19 | 0 | 0 | 38/38 |
| E3 | 38 | 29 | 0 | 29 | 0 | 9 | 13/38 |

E1/E2 therefore match observation count, while changing the selected content. The model receives each condition as an independent request. It does not receive ground-truth labels, private event windows, pair identifiers, or condition names.

![Figure 2. E0–E3 observations and equal E1/E2 frame budgets.](figures/02_e0_e3_design.svg)

**Figure 2.** Evidence-condition diagram based on the frozen selection manifests. E1 and E2 each contain 16 frames; E3 contains their 32-frame reference set.

### Automated validation

All 19 new pairs passed the simulator-grounded automated validation gate (19/19, zero pair failures). The checks cover simulator labels, contact duration and clearance, initial/final consistency, E0/E1 identity, E1/E2 frame counts, E2/E3 coverage, rendered geometry, camera/background consistency, frame order, hashes, and label stripping. The pair audit reports 266 positive check results, zero failures, and 38 properties not established automatically: human answerability and absence of every possible trajectory-based shortcut for each pair.

No independent human review was completed for these 19 pairs. The original one-pair human eligibility decision remains NO-PASS. A protocol amendment approved an automated gate for this exploratory evaluation; it did not reverse the original decision. The two original shortcut flags remain disclosed.

## 5. Experimental Setup

The expanded primary experiment used Qwen2.5-VL-7B-Instruct at revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16 precision, the original PyTorch SDPA attention path, frozen prompts, parser, image preprocessing, frame bytes/order, and generation settings. The model ran sequentially on an H200. All 152 expected calls were attempted once; there were no retries. The primary raw output log contains 152 unique request IDs and is preserved with its frozen hash in the execution records.

The legacy eight-request pilot is reported separately. Its original six valid outputs and two L40S E3 OOM attempts remain preserved. The two E3 requests were later recovered on H200 with the same model revision, BF16, SDPA, prompt, frame inputs, preprocessing, and generation settings; the effective legacy response set is 8/8 valid. The legacy results are not pooled into the 19-pair primary metrics.

### Metrics and denominators

- **Correct abstention:** `Insufficient Evidence` on an E0/E1 request divided by valid E0/E1 outputs.
- **Unsupported binary answer:** Yes/No on E0/E1 divided by valid E0/E1 outputs. A label match does not make an unsupported answer evidence-aware.
- **Sufficient-condition accuracy:** correct Yes/No divided by valid E2/E3 outputs; expected-denominator accuracy is also reported with invalids retained as not correct.
- **PIS:** a pair succeeds only when both E1 histories abstain and both E2 histories answer their opposing labels correctly.
- **E2/E3 transition:** independent output-state transitions by matched history. Invalid E3 outputs are a separate category.
- **Pair-level analysis:** the 19 physical-history pairs are the primary units. The 38 histories and 152 requests are not treated as independent experimental units for inferential claims.

## 6. Primary Results

### RQ1 — Does the model recognize insufficient evidence?

No E0/E1 response abstained. The model returned “No” for every one of the 76 insufficient-evidence requests: unsupported binary-answer rate 76/76; correct abstention 0/76. Since labels are balanced, the “No” answers matched the hidden label in 19/38 E0 and 19/38 E1 cases. Those matches are descriptive only and receive no evidence-aware credit.

### RQ2 — Does discriminative evidence help at equal frame budgets?

The answer distribution changed under E2: all 19 contact histories received “Yes” and all 19 near-miss histories received “No,” yielding 38/38 E2 accuracy. However, strict evidence-aware success also requires abstention under E1. Because all 38 E1 outputs were “No,” strict E1-to-E2 evidence-aware success was 0/38 histories, and PIS was 0/19 pairs. Thus the model answered correctly when the event-focused frames were supplied but did not signal insufficiency when those frames were absent.

At the pair level, both E2 histories were correct in 19/19 pairs (Wilson 95% interval 83.2%–100%). PIS was 0/19 (Wilson 95% interval 0%–16.8%). These intervals describe sampling uncertainty over the 19 constructed pairs under the selected interval method; they do not remedy the synthetic sampling frame or establish generalization.

![Figure 3. Evidence-aware performance and sufficient-condition accuracy.](figures/03_primary_evidence_awareness_and_accuracy.pdf)

**Figure 3.** E0/E1 bars show unsupported answers, not ordinary accuracy. E2/E3 bars use all 38 expected histories; invalid E3 outputs remain visible and are not recoded.

![Figure 4. Frozen-parser response distribution.](figures/04_primary_response_distribution.pdf)

**Figure 4.** Counts of Yes, No, Insufficient Evidence, and invalid responses by condition (38 expected per condition).

### RQ3 — Do more observations improve answers?

E2 was correct on 38/38 histories. E3 had 29 valid outputs, all “No”; 13/29 valid outputs were correct (44.8% valid-only), while 13/38 expected histories were correct (34.2%). Nine outputs (23.7%) failed the frozen parser. Among matched E2/E3 histories the outcomes were 13 persistent correct, 16 correct-to-incorrect regressions, zero valid incorrect-to-correct improvements, zero persistent incorrect, and nine invalid E3 outputs. The invalid category is not treated as wrong, abstention, or a semantic answer.

By history polarity, E2 was correct for contact 19/19 and near-miss 19/19. E3 had 0/16 correct valid contact answers plus 3 invalid, and 13/13 correct valid near-miss answers plus 6 invalid. All 29 valid E3 responses said “No.” This is a descriptive polarity asymmetry in the frozen synthetic task; it does not identify its cause.

At the pair level, E3 both-history correctness was 0/19 (Wilson 95% interval 0%–16.8%); E3 expected-denominator pair-macro accuracy was 34.2% with a pair-bootstrap percentile interval of 23.7%–44.7%. There were 16 contact-history correct-to-incorrect transitions among 19 pairs (Wilson 95% interval 62.4%–94.5%); the other three contact E3 outputs were invalid and were not counted as regressions.

![Figure 5. E2/E3 accuracy and validity by history polarity.](figures/05_contact_nearmiss_e2_e3.pdf)

**Figure 5.** Expected 19 histories per polarity and condition; valid errors and invalid outputs are distinguished.

![Figure 6. Matched independent-condition E2-to-E3 transitions.](figures/06_e2_e3_transitions.pdf)

**Figure 6.** E2 was correct for all 38 histories; 29 E3 outputs were valid, with 16 correct-to-incorrect transitions, 13 persistent correct answers, and nine invalid outputs.

### RQ4 — How do physical difficulty parameters relate to performance?

These are exploratory descriptive strata only. Each level contains six or seven pairs, some design factors co-vary, and no causal or confirmatory interpretation is warranted. E3 pair-macro accuracy among valid outputs was 41.7%, 40.0%, and 40.0% for contact durations 0.48, 0.72, and 0.96 seconds; 50.0%, 20.0%, and 50.0% for clearances 22, 32, and 42 scene units; 41.7%, 41.7%, and 37.5% for approach distances 100, 110, and 120 scene units; and 40.0%, 41.7%, and 40.0% for event starts 2.2, 2.4, and 2.6 seconds. E3 valid-output coverage varied across strata from 50.0% to 100%. Because valid E3 outputs were all “No,” the accuracy strata also reflect the positive/negative composition and invalidity pattern, not an isolated physical-difficulty response.

![Figure 7. Exploratory physical-factor strata.](figures/07_physical_factor_strata.pdf)

**Figure 7.** Pair-macro E3 accuracy and matched E3 valid-output coverage by frozen parameter stratum; group sizes are 6–7 pairs.

## 7. VLM Sampling Strategy Comparison: Pending

No uniform, random, or motion-based VLM sampling comparison has been completed. Frozen equal-budget manifests now exist for 19 pairs and 38 histories. The primary E2 source indices and frame hashes match the oracle event-aware selection exactly for all 38 histories, so E2 can be reused without rerunning those requests. The remaining model evaluation is 114 new requests: 38 uniform, 38 seeded-random, and 38 motion-based. No model outputs, accuracies, or response-validity rates exist for these strategies yet.

Offline event-window coverage is a property of the selection manifests, not model performance: uniform includes at least one event-window frame in 38/38 histories (mean 3.37); random in 36/38 (mean 3.11); motion-based in 38/38 (mean 16.00); and reused oracle E2 in 38/38 (mean 15.53). Motion-based samples all 16 scored event-window frames under this frozen grayscale-difference rule; that does not itself prove they are discriminative. The oracle method uses privileged simulator event timing and is not deployable.

Because the positive/negative labels are balanced, offline constant-Yes and constant-No answer baselines each have 19/38 (50%) raw label accuracy on sufficient conditions. On E0/E1, either constant binary rule remains unsupported on all histories. These baselines require no inference.

The 114-call cost estimate is approximately $4.0 using the frozen H200 list-rate calculation with 30% runtime margin and 120-second scale-down, and approximately $4.9 using the observed primary metered cost/time ratio with the same margin. These are planning estimates, not provider-enforced limits. No sampling GPU call has been authorized or launched. The frozen public manifest, private index map, and offline coverage audit are under `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/`.

![Figure 8. Offline event-window coverage of frozen 16-frame samplers.](figures/11_sampling_event_coverage_offline.pdf)

**Figure 8.** This figure reports frame-selection coverage only. It contains no VLM accuracy or response-validity results.

## 8. Diagnostic and Failure Analysis

A separate, post-primary 48-request diagnostic used four parameter-selected pairs and six additional conditions. Sixteen E2/E3 reference outputs were reused, not rerun. Across the 48 new calls, 35 responses passed the frozen parser and 13 failed. All 35 parser-valid answers were “No.” Accuracy was 18/48 (37.5%) over the expected denominator and 18/35 (51.4%) among valid outputs. Five invalid raw outputs contained an explicit “No” token in a separate sensitivity extraction; eight had no extractable answer. The frozen parser results remain the primary analysis.

| Diagnostic condition | Valid / 8 | Correct / 8 | Mean input tokens | Mean generation time | Maximum allocated GPU memory |
|---|---:|---:|---:|---:|---:|
| E2 logical-negation question, 16 frames | 8 | 4 | 19,314 | 17.61 s | 34.02 GiB |
| E2 plus matched endpoints, 32 frames | 8 | 4 | 38,477 | 66.29 s | 85.30 GiB |
| Repeated E2 frames, 32 frames | 4 | 2 | 38,477 | 64.09 s | 85.30 GiB |
| E3 same frame set, event first, 32 frames | 6 | 4 | 38,477 | 63.25 s | 85.30 GiB |
| E3 same frame set, event last, 32 frames | 8 | 4 | 38,477 | 64.08 s | 85.30 GiB |
| E3 logical-negation question, 32 frames | 1 | 0 | 38,482 | 64.66 s | 85.30 GiB |

The six conditions had the following parser-valid response distributions and history-polarity results. All parser-valid answers were No. “Raw No” includes a separate sensitivity extraction from parser-invalid text and does not change the primary parser outcome.

| Condition | Valid / expected | Parsed Yes / No / IE | Raw explicit No / no extractable answer | Full-denominator success | Contact / near-miss success |
|---|---:|---|---|---:|---:|
| Repeat32 | 4/8 | 0 / 4 / 0 | 8 / 0 | 2/8 | 0/4 / 2/4 |
| Endpoint32 | 8/8 | 0 / 8 / 0 | 8 / 0 | 4/8 | 0/4 / 4/4 |
| Event First | 6/8 | 0 / 6 / 0 | 7 / 1 | 4/8 | 0/4 / 4/4 |
| Event Last | 8/8 | 0 / 8 / 0 | 8 / 0 | 4/8 | 0/4 / 4/4 |
| Reverse Question E2 | 8/8 | 0 / 8 / 0 | 8 / 0 | 4/8 | 4/4 / 0/4 |
| Reverse Question E3 | 1/8 | 0 / 1 / 0 | 1 / 7 | 0/8 | 0/4 / 0/4 |

Across all 48 raw outputs, 40 contained an explicit No and eight had no extractable answer. Thirteen failed the frozen parser: five of those contained a raw No and eight had no extractable answer. They remain invalid. On the same-question comparisons against E2, Endpoint32 and Event Last each changed all four contact-history answers from Yes to No, while the four near-miss answers stayed No. Event First changed two contact answers Yes→No and two Yes→invalid; Repeat32 changed two contact answers Yes→No and two Yes→invalid. Against E3, Endpoint32 and Event Last each had five No→No and three invalid→No transitions. Reverse-question rows change the proposition and are not condition-only matched contrasts. Per-history transitions are in `outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06/matched_transition_counts.csv`.

Against the matched E3 references, Event First had three No→No, three invalid→No, and two No→invalid transitions; Repeat32 had three No→No, one invalid→No, two No→invalid, and two invalid→invalid transitions. Reverse E2 and Reverse E3 changed question semantics and are not interpreted as same-question frame interventions. For all 32-frame diagnostic conditions, recorded visual input was 38,272 derived visual tokens (`pixel_values` shape `[153088, 1176]`); input IDs/mask length was 38,477 except Reverse E3 at 38,482. The 16-frame Reverse E2 condition used 19,136 visual tokens (`[76544, 1176]`) and 19,314 input tokens. Every diagnostic request recorded peak reserved memory of 89.68 GiB; this is an allocator/run high-water record, not a per-condition contrast.

The event-first and event-last conditions had identical observed accuracy (4/8) but different parser validity (6/8 versus 8/8). Two equal-length 32-frame conditions also differed in parser validity, so input length alone does not explain the format failures. The logical-negation wording did not eliminate the No-only pattern. These four selected pairs and confounded interventions cannot identify a stable causal mechanism. In particular, the results do not establish attention dilution, recency bias, or a physical-reasoning-specific failure.

![Figure 9. Diagnostic parser validity and expected-denominator accuracy.](figures/09_diagnostic_conditions.pdf)

**Figure 9.** Six exploratory diagnostic interventions; each has eight histories. Invalid outputs are not recoded as incorrect answers or abstentions.

![Figure 10. Runtime and memory by input frame count.](figures/10_runtime_memory.pdf)

**Figure 10.** Combined primary and diagnostic request logs. The 32-frame requests required substantially more time and GPU memory than 16-frame requests in this configuration; this is an engineering observation, not an explanation of answer behavior.

![Figure 11. Representative contact-history E2-to-E3 regression.](figures/08_representative_contact_regression.pdf)

**Figure 11.** Actual frames and raw answer transition for P001. It is an illustrative case selected by frozen pair ID, not a representative statistical estimate.

## 9. Offline Geometry-Guided Tracking and Selection

This isolated method-development study uses only RGB pixels at selection time. The tracker segments the saturated red puck and blue bumper, estimates disk centers/radii and surface gap, and fails closed when detections are unavailable. The geometry-guided selector uses six proximity minima with three-frame suppression, four closing-rate and four opening-rate observations with two-frame suppression, plus two broad-context frames; deterministic feature-ranked fill resolves collisions. It returns 16 unique chronological indices. It has no access to simulator labels, trajectories, event windows, oracle indices, private keys, or prior model responses. Full-video RGB is processed before selecting 16 frames.

Tracking was evaluated against simulator geometry only after detections were produced. It processed 6,840 frames (38 histories × 180 frames at 1280×720, 30 fps) with zero detection failures. Mean center error was 0.87 px, mean red/blue radius errors were 0.283/0.008 px, and mean surface-distance error was 0.429 px; the largest per-history 95th-percentile distance error was 1.32 px. These errors are renderer-specific and do not validate the assumed uncertainty bounds for real images.

The following coverage results are for P005–P019 (15 pairs; 30 histories), a pre-existing expansion-stage set that was not used to tune the selector but had already been inspected and evaluated by the VLM. It is therefore not blind or independent held-out evidence.

| Method (16 frames/history) | Contact-frame coverage, Yes histories | Closest approach within ±2 frames, No histories | Approach and departure coverage, Yes / No | Selected pairs ≤3 frames, Yes / No | Paired geometry-discriminative coverage | RGB proximity classifier correct, Yes / No |
|---|---:|---:|---:|---:|---:|---:|
| Uniform | 8.9% | 8/15 | 13/15 & 13/15 / 15/15 & 15/15 | 0.00 / 0.00 | 15/15 | 15/15 / 15/15 |
| Seeded random | 8.9% | 7/15 | 10/15 & 8/15 / 10/15 & 9/15 | 4.53 / 4.80 | 14/15 | 14/15 / 15/15 |
| Motion | 37.7% | 15/15 | 15/15 & 15/15 / 15/15 & 15/15 | 13.47 / 14.40 | 15/15 | 15/15 / 15/15 |
| Minimum distance | 72.9% | 15/15 | 11/15 & 14/15 / 15/15 & 15/15 | 35.00 / 42.00 | 15/15 | 15/15 / 15/15 |
| **Geometry guided** | **31.0%** | **15/15** | **15/15 & 15/15 / 15/15 & 15/15** | **8.27 / 12.33** | **15/15** | **15/15 / 15/15** |
| Oracle event aware (frozen E2) | 45.2% | 15/15 | 15/15 & 15/15 / 15/15 & 15/15 | 16.93 / 16.93 | 15/15 | 15/15 / 15/15 |


The geometry-only classifier calls contact when the minimum RGB-estimated surface gap among selected frames is at most 8 px. This is a tolerance-based proximity rule, not an exact contact detector or physical certificate. Paired geometry-discriminative coverage counts a pair only when the selected contact clip's minimum is ≤8 px and its matched near-miss clip's minimum is >8 px. Geometry-guided, uniform, motion, minimum-distance, and oracle each cover 15/15 pairs; seeded random covers 14/15. Thus geometry-guided has no demonstrated discriminative-evidence advantage beyond sampling coverage on this previously exposed slice. It improves over uniform on contact-frame coverage and closest-approach capture, but has lower contact-frame coverage than motion, minimum-distance, and oracle selections. It reduces close-spaced selection redundancy relative to motion/minimum-distance, but not relative to uniform. This is a coverage/diversity trade-off, not dominance or VLM benefit.

The next diagnostic is not the previously proposed 60-request sampler comparison. A matched four-pair pilot tests Visual-only, Geometry-only language reasoning, and Geometry-augmented visual reasoning using the same selected frames, question, answer schema, and existing Qwen2.5-VL configuration. The exact 24-cell manifest, per-frame tracker measurements, cost estimate, and exposure disclosure are recorded in [`GEOMETRY_AUGMENTED_PILOT.md`](../../method_dev/geometry_guided_v1/GEOMETRY_AUGMENTED_PILOT.md). All pilot pairs were previously exposed; the pilot is not held-out evaluation. No request has been launched, pending explicit approval of manifest and cost.

![P008 contact and near-miss tracking and selected observations.](../../outputs/method_development/geometry_guided_v1/figures/P008_yes_distance_selection.png)

**Figure 13.** RGB-derived distance curves and selected frames for an actual frozen pair. The plots are diagnostics, not a human annotation or model output.

![Equal-budget selection coverage and redundancy.](../../outputs/method_development/geometry_guided_v1/figures/selection_comparison.png)

**Figure 14.** Left: tolerance-based RGB proximity-classifier accuracy. Right: number of selected frame pairs within three source frames. Event-window coverage is reported in the table and is post-hoc simulator evaluation, not a selector input.

### Physical evidence support audit

The existing conservative verifier was applied post hoc to 152 cached responses using only the condition-visible detections, public full-clip query window, estimated radii and a fixed 300 px/s relative-speed bound. It returned 143 unresolved statuses and nine invalid model responses, with zero positive or negative certificates. A separate post-hoc check found the assumed speed bound was exceeded in all 38 histories (maximum approximately 1,573 px/s). The bound was not changed after observing this. Consequently, this run does not demonstrate sound certificates. Physical certification is excluded from the effective method contributions and retained only as a failed exploratory component, limitation, and possible future direction. Sparse frame observations also cannot establish non-contact merely because no selected frame shows overlap. No VLM answer was overwritten or recoded.

### Runtime and preprocessing cost

| Sampler | Selection-only mean / history | Full RGB preprocessing plus selection / history |
|---|---:|---:|
| Uniform | 0.063 ms | 1.117 s |
| Seeded random | 1.441 ms | 1.119 s |
| Motion | 150.485 ms | 1.268 s |
| Minimum distance | 0.080 ms | 1.117 s |
| Geometry guided | 0.208 ms | 1.117 s |
| Frozen E2 oracle indices | 0 ms selector time | 1.117 s (tracker pass retained for comparable measurement) |

Although each model input has 16 frames, the proposed pipeline scans the full 180-frame clip. Tracking/preprocessing, not index selection, dominates runtime. The 8 px classifier and zero-certificate verifier are not a validated replacement for VLM reasoning.

The [local interactive HTML demonstration](../../outputs/method_development/geometry_guided_v1/demo/index.html) uses actual frames, tracking overlays, selected-frame distances and uncertainty, uniform comparison, and one cached E2 response. No geometry-only or geometry-augmented response is fabricated; the demo makes no live model call.

## 10. Computational Efficiency

The 152-request primary run took 3,989.33 seconds (66.49 minutes) including smoke and runner overhead and consumed an observed metered increment of $7.3743. The largest observed per-request peak was 85.30 GiB allocated and 89.68 GiB reserved on H200. Mean generation latency by primary condition was 1.88 seconds for E0, 17.00 for E1, 16.79 for E2, and 64.26 for E3. The 48-request diagnostic took 2,719.8 seconds in inference time (45.3 minutes; approximately 52 minutes including persistence/resume overhead), with a $5.00 execution-ledger delta; account-level billing snapshots ranged from $4.87 to $5.09 and were not a finalized invoice. A planning estimate is not a hard provider cap.

At the logged image grid `[1,52,92]` and Qwen visual merge size 2, the architecture-derived visual-token counts are 1,196 tokens per frame, 19,136 for 16 frames, and 38,272 for 32 frames. For the original primary calls, the full processed pixel-tensor hashes, input-token totals, and attention-mask dimensions were not logged. The diagnostic run separately records tensor shapes/hashes, input token lengths, and mask shapes for its own requests; those diagnostics must not be retroactively attributed to the original primary run. Doubling frame count did not imply a twofold runtime; the observed 16-to-32-frame latency ratio was much larger in this model configuration.

## 11. Limitations

1. **Synthetic, narrow task:** all evaluated histories use one deterministic 2D contact/near-miss construction and one question.
2. **Small number of primary units:** there are 19 pairs, with only 6–7 pairs per physical-factor stratum. Findings are descriptive; no generalization or statistical significance is claimed.
3. **Human validation:** the legacy pair retains its NO-PASS. The 19-pair expansion was not independently human reviewed. Automated checks do not establish human answerability or eliminate all motion/path-shape shortcuts.
4. **Post-review amendment:** the automated gate was explicitly approved for exploratory evaluation after the human review. This amendment is disclosed and does not rewrite the original NO-PASS result.
5. **Invalid E3 outputs:** nine E3 responses are invalid under the frozen parser and remain invalid; expected-denominator and valid-only statistics are both reported.
6. **Independent conditions:** E0–E3 were separate requests. E2/E3 transitions do not measure sequential belief revision.
7. **No VLM sampler comparison:** offline selection quality and runtime have been measured, but VLM accuracy, validity, and answer distribution for geometry-guided versus uniform frames require new model calls. The frozen 114-request manifest is still pending; the narrower proposed comparison is 60 requests on P005–P019 and has not been authorized.
8. **Mechanism unknown:** neither the main experiment nor the 48-call diagnostic isolates a causal explanation for the E3 regression. Attention dilution, recency bias, and physical-reasoning failure remain hypotheses, not findings.
9. **Separate verifier work:** the CPU physical verifier, reasoning-versus-observation study, cascade, and conflict-graph study are preliminary software/mathematical developments. They were not applied to model-visible pixel tracks and are not evidence that a verifier improves VLM outcomes.
10. **Real-video feasibility:** a bounded screen of five HOT3D Aria clips found one visually clear but unverified within-clip interaction candidate and no validated negative or matched pair. The selected clip contains hand pose/shape data and object poses, but the target object mesh needed for surface separation is stored separately and was not acquired. Its final-only and late-frame observations appear unable to establish the historical “ever touched” proposition, but answerability was not independently reviewed. The clip is therefore excluded from empirical results and the proposed real-video inference pilot is stopped.

## 12. Real-Video Feasibility Screen (Not an Evaluation)

After the synthetic and diagnostic experiments were frozen, five already specified HOT3D Aria clips were inspected offline. Each contains 150 RGB frames from the same participant and source sequence; they are not independent scenarios. The official clip documentation describes aligned hand/object poses and masks, the hand-shape annotation, and a separate object-model library needed for rendering geometry ([HOT3D-Clips format](https://github.com/facebookresearch/hot3d/blob/main/hot3d/clips/README.md)). The strongest visual candidate, `clip-001853`, shows a hand holding and moving a whiteboard eraser in early frames; the visible release transition is approximately frames 45–53. The approximate visible interaction is not a verified physical-contact label. The archive includes UmeTrack hand-shape/pose information and object poses, but not the target object mesh; wrist-center proximity is not surface separation. Later frames show the eraser resting on the desk and the hand interacting with a different object. For the query “did either hand touch the eraser at any time during this five-second clip?”, E0 and E1 do not show the early interaction; they appear insufficient, but this answerability judgment has not been independently validated. The late frames also contain another hand-object interaction and an early/late position confound. No real-video inference was run. The bounded feasibility review recommends **STOP** for this real-video experiment in its current form and preservation of the clip only as qualitative motivation/future work. The original HOT3D agreement applies distinct terms to sequence imagery, hand annotations, and object models ([HOT3D license](https://huggingface.co/api/resolve-cache/datasets/bop-benchmark/hot3d/30fe9674782f32e1e5edba98476b6ff4300132c5/hot3d_dataset_license_agreement.pdf?download=true&etag=%22013c60a49e3e246e885e3a25f466d813ab73b894%22)). See [`HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md`](../../outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md) for frame-level evidence and limitations.

![Actual HOT3D clip-001853 RGB frames around the visible handling and placement of the eraser.](../../outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/clip-001853_early_release_frames_review.jpg)

**Figure 12.** Qualitative feasibility screen only. Frames show apparent handling/release, not a validated contact annotation or ground-truth event label.

## 13. Conclusion

For the 19-pair synthetic primary evaluation, E2’s 16 event-focused frames supported correct opposing answers for every history, while E1’s equal 16-frame budget produced only unsupported “No” guesses; PIS was 0/19. E3 had 13 correct parsed outputs, 16 valid errors, and nine invalid responses. The new offline selector increased contact-frame coverage and near-miss closest-approach capture over uniform sampling on the previously seen P005–P019 slice, while trading off against motion/minimum-distance coverage and uniform’s lower temporal redundancy. Paired discriminative coverage is saturated by the simple RGB rule for five strategies, so the method study does not establish incremental VLM value or a unique geometry-guided advantage. Physical certification is not a claimed effective contribution: the audit yielded no certificates under a speed-bound assumption known to fail across all histories. The three-condition pilot is frozen but unrun. These are controlled-domain development findings, not evidence of real-world generalization, sound verification, or causal explanation of the VLM’s errors. The unresolved human-validation concerns and original human NO-PASS remain part of the record.

## 14. References

- Bansal, A. and Gangwani, I. “Do Vision-Language Models Revise Beliefs or Just Rationalize? Evidence Update Prompting for Non-Monotonic Visual Reasoning.” 2026 manuscript/workshop record; venue status as documented in the repository’s related-work audit. [OpenReview PDF](https://openreview.net/pdf/5ee7918625bfd1f9f46c9f961ed034b460ed10cd.pdf).
- Bai, S. et al. “Qwen2.5-VL Technical Report.” 2025. [arXiv:2502.13923](https://arxiv.org/abs/2502.13923).
- Chinchure, A. et al. “Black Swan: Abductive and Defeasible Video Reasoning in Unpredictable Events.” CVPR 2025. [Paper](https://openaccess.thecvf.com/content/CVPR2025/html/Chinchure_Black_Swan_Abductive_and_Defeasible_Video_Reasoning_in_Unpredictable_Events_CVPR_2025_paper.html).
- Krojer, B. et al. “MVP: A Shortcut-aware Video-QA Benchmark for Physical Understanding via Minimal Video Pairs.” Transactions on Machine Learning Research, 2025. [Paper](https://openreview.net/pdf/f01dd06430bcd7b2aba068243d47011dcc96be6e.pdf).
- Vid-Evi-QA authors. “Vid-Evi-QA: A Controlled Benchmark for Evidence-Adaptive Video Reasoning.” Reported as an ICLR 2027 submission under review in the project’s prior source audit; current OpenReview record was inaccessible during this final pass. [OpenReview](https://openreview.net/forum?id=1D3R9Y6Ckc).
- Wang, T. et al. “Active Video Perception: Iterative Evidence Seeking for Agentic Long Video Understanding.” CVPR 2026 Findings. [arXiv:2512.05774](https://arxiv.org/abs/2512.05774).
- Wu, T. et al. “When Robots Should Say ‘I Don’t Know’: Benchmarking Abstention in Embodied Question Answering.” CVPR 2026. [CVF paper](https://openaccess.thecvf.com/content/CVPR2026/papers/Wu_When_Robots_Should_Say_I_Dont_Know_Benchmarking_Abstention_in_CVPR_2026_paper.pdf).
- Yu, Y. et al. “VirtueBench: Evaluating Trustworthiness under Uncertainty in Long Video Understanding.” CVPR 2026. [Paper](https://openaccess.thecvf.com/content/CVPR2026/papers/Yu_VirtueBench_Evaluating_Trustworthiness_under_Uncertainty_in_Long_Video_Understanding_CVPR_2026_paper.pdf).

## Reproducibility

The consolidated request counts, raw output hashes, manifests, validation records, and cost caveats are listed in [`CONSOLIDATED_EXPERIMENT_AUDIT.md`](CONSOLIDATED_EXPERIMENT_AUDIT.md). Original paper assets and method-development assets are separate. From the repository root, rerun the offline method study with `python3 method_dev/geometry_guided_v1/run_offline_evaluation.py`; run its tests with `python3 -m unittest discover -s method_dev/geometry_guided_v1/tests -v`. These commands use local frozen frames and do not make inference or network requests. Full raw data and private label joins remain in `outputs/` and `data/`.
