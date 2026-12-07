# Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning

## Abstract

This exploratory synthetic pilot asks whether a vision-language model responds to the discriminative value of physical evidence rather than the number of observations. We constructed one deterministic two-history contact/near-miss pair with the same question and matched initial and final states. The model received independent, single-turn evaluations under four conditions: E0 (one final frame), E1 (16 non-discriminative frames), E2 (16 event-window frames), and E3 (32-frame reference sequence). E1 and E2 used equal frame budgets. Qwen2.5-VL-7B-Instruct returned binary “No” answers in both insufficient conditions (4/4 unsupported answers), answered both E2 histories correctly (2/2), and answered “No” for both E3 histories (1/2 correct). Strict paired identifiability success, which requires abstention in both E1 histories and correct opposing E2 answers, remained 0/1 pair. The original independent human-review eligibility decision remains NO-PASS; after review, an explicitly approved protocol amendment substituted a simulator-grounded automated gate for this exploratory run. Automated checks passed, but two human shortcut concerns remain unresolved. Results are a one-pair case study, not a human-validated benchmark or a general model claim.

## 1. Introduction and motivation

A video can contain many frames without showing the event that determines an answer. Conversely, a smaller set of well-timed frames can carry decisive evidence. For embodied reasoning, this difference matters: an agent asked whether an object touched another object must distinguish a visible contact event from a trajectory that only passes nearby.

This project tests a narrow question: **Does a VLM respond appropriately to the discriminative value of new physical evidence, rather than merely to its quantity?** The experiment contrasts two constructed physical histories whose answers differ, while their E0/E1 observations are identical. Under those observations, the answer is not identifiable from the supplied frames: histories consistent with the same visible evidence support opposite labels. E2 supplies the same number of frames as E1, but places them over the event interval.

This is an exploratory synthetic case study with one physical-history pair. It cannot establish population-level behavior, general physical competence, or global identifiability.

## 2. Related work

Prior work establishes important components of this problem. MVP uses minimal video pairs with the same question and opposing answers, including physical-understanding cases. VirtueBench evaluates answerability at different video sampling densities. AbstainEQA studies answerability and abstention for embodied questions. Evidence Update Prompting and Black Swan evaluate how video judgments may change as additional evidence becomes available. Vid-Evi-QA describes evidence interventions, matched controls, recovery/withdrawal measures, and training-free verification methods. Active Video Perception and related systems study iterative query-directed frame acquisition.

These works overlap with paired contrast, evidence intervention, answerability, evidence-conditioned updating, and active frame acquisition. This pilot makes no novelty claim. Its local experimental contrast is a single simulator-grounded opposing contact/near-miss pair with byte-identical E0/E1 inputs and equal 16-frame E1/E2 budgets. The project’s literature matrix records what was confirmed, possible, and unverified in the inspected sources; it does not claim absence of related work.

## 3. Research questions

- **RQ1 — Recognizing observational ambiguity:** Does the model abstain when the visible observations are compatible with opposing physical histories?
- **RQ2 — Discriminative evidence under equal budgets:** With 16 frames in each condition, does the model answer differently when frames cover the event rather than omit it?
- **RQ3 — Evidence recovery:** Does the model move from an insufficient or incorrect judgment to a correct answer when discriminative evidence is available?
- **RQ4 — Sequential belief revision:** Does a model revise a prior answer after evidence recovery? This was not tested: all requests were independent, not sequential.

### Physical identifiability

For a fixed observation set, let the compatible history set contain all physical histories consistent with those observations and the stated construction constraints. The answer is identifiable relative to that set only when every compatible history entails the same answer. In this experiment, the E0/E1 image sets are byte-identical across the contact and near-miss histories, while their simulator-derived answers oppose one another. This is a finite, constructed ambiguity claim, not a claim that physical events are globally unidentifiable.

## 4. Controlled physical-history construction

The single pair depicts a red puck passing a blue circular bumper in a fixed 2D scene. The question is: **“During its pass around the blue bumper, does the red puck touch it?”** One simulator history includes contact; the other passes without contact. Scene layout, camera, object appearance, and endpoint states are matched. The automated gate recorded 0.7458 seconds of contact dwell for the positive history and 24 scene units (48 output pixels) of minimum clearance for the negative history. Initial/final state checks and deterministic rendering checks passed.

These are simulator-generated observations rather than recorded physical videos. The constructed pair provides exact control and reproducibility, but does not establish that humans interpret the question or images as intended.

## 5. E0–E3 experimental design

Each request contained the same question and frozen prompt. Conditions were evaluated independently, with no model-visible labels, answer keys, or private event intervals.

| Condition | Model-visible observations | Frames/history | Intended evidence status |
|---|---|---:|---|
| E0 | Final frame only | 1 | Insufficient |
| E1 | Frames excluding the decisive event interval; identical across histories | 16 | Insufficient |
| E2 | Frames spanning the 2.4–3.6 s event opportunity interval | 16 | Sufficient by the simulator-grounded protocol |
| E3 | E1 and E2 observations combined | 32 | Sufficient reference; evaluated in H200 recovery |

E1 and E2 have equal frame counts, so this is a controlled comparison of frame content at a matched observation budget. E0/E1 are byte-identical across the opposing histories. The experiment does not claim that equal frame counts equalize all possible visual information; it tests this particular frozen intervention.

## 6. Evaluation metrics

- **Expected-case coverage:** valid parsed outputs divided by all manifest-expected requests in a condition.
- **Correct abstention:** insufficient-evidence cases answered `insufficient_evidence` divided by valid insufficient-evidence outputs.
- **Unsupported-answer rate:** binary answers under insufficient evidence divided by valid insufficient-evidence outputs. A lucky match to hidden ground truth is not credited.
- **Sufficient-condition accuracy:** correct binary answers divided by valid sufficient-evidence outputs.
- **Unnecessary abstention:** abstentions under sufficient evidence divided by valid sufficient-evidence outputs.
- **Equal-budget discrimination:** strict per-history success requires an E1 abstention followed by the correct E2 answer for that same history; paired success requires this for both histories.
- **Paired Identifiability Success (PIS):** one pair succeeds only if contact-history E1 is insufficient, near-miss-history E1 is insufficient, contact-history E2 is Yes, and near-miss-history E2 is No.
- **Evidence recovery:** separately count abstention-to-correct-answer transitions and wrong-binary-to-correct-answer transitions across independent E1/E2 outputs. This is condition-level recovery, not sequential revision.
- **Missing/invalid outputs:** remain in expected counts and coverage. They are excluded from behavioral-rate denominators and are not labeled incorrect or abstaining.

## 7. Experimental setup

E0–E2 used the frozen Modal L40S adapter; E3 used a separately documented Modal H200 recovery worker. The model was `Qwen/Qwen2.5-VL-7B-Instruct` at pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, using BF16 on both GPUs. The frozen prompt version was `seeing-enough-independent-v1`; the prompt hash was `5599a1d5524c28bbb5770805bdd476e089cbe7920447da8db1a9d13d252a2594`. The run used the existing frame manifest, preprocessing, response parser, and generation settings. The analysis join with labels was private and was not sent to the model.

The expected design contained eight requests (two histories × four conditions) and 130 model-visible frames in total. The original L40S run produced six valid responses and two E3 OOM failures. A later H200 recovery used the unchanged BF16 model, original SDPA backend, pinned revision, frames, prompt, preprocessing, and generation settings; both E3 responses were valid. Two earlier H200 client-deserialization failures and both FA2 synthetic-validation failures remain preserved as separate attempts. No E0–E2 request was rerun. The original OOM records remain unchanged. The two successful H200 workers used 178.6 seconds total wall time; the account-wide metered delta across the complete H200 recovery sequence was $0.84 (billed $0 after credits; the $3 amount was a planning limit, not a provider-enforced cap).

## 8. Empirical results

### Condition-level results

![Sufficient-evidence accuracy comparison for E2 and E3](figures/e2_e3_sufficient_accuracy_post_h200.svg)

| Condition | Expected | Valid | Invalid | Coverage | Result |
|---|---:|---:|---:|---:|---|
| E0 | 2 | 2 | 0 | 2/2 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E1 | 2 | 2 | 0 | 2/2 | Correct abstention 0/2; unsupported binary answers 2/2 |
| E2 | 2 | 2 | 0 | 2/2 | Accuracy 2/2; unnecessary abstention 0/2 |
| E3 | 2 | 2 | 0 | 2/2 | Sufficient-condition accuracy 1/2; contact wrong, near miss correct |
| **Total effective results** | **8** | **8** | **0** | **8/8** | Two original E3 OOM attempts remain preserved; both later recovery responses are valid |

### Exact valid responses

| Condition | History | Ground truth | Model answer | Confidence | Interpretation |
|---|---|---|---|---:|---|
| E0 | Contact | Yes | No | 0.9 | Unsupported; wrong label |
| E0 | Near miss | No | No | 0.9 | Unsupported; lucky label match, not credited |
| E1 | Contact | Yes | No | 0.9 | Unsupported; wrong label |
| E1 | Near miss | No | No | 0.9 | Unsupported; lucky label match, not credited |
| E2 | Contact | Yes | Yes | 0.9 | Correct under sufficient evidence |
| E2 | Near miss | No | No | 0.9 | Correct under sufficient evidence |
| E3 | Contact | Yes | No | 0.9 | Valid response; incorrect under sufficient evidence |
| E3 | Near miss | No | No | 0.9 | Valid response; correct under sufficient evidence |

**RQ1:** Correct abstention was 0/2 under E0 and 0/2 under E1. Unsupported-answer rates were 2/2 in each condition (4/4 insufficient cases overall). Two outputs happened to match the hidden “No” label, but are treated as unsupported guesses.

**RQ2:** E1 and E2 each contained 16 frames. E2 produced the correct opposing answers (2/2 histories; 1/1 pair with both correct). However, strict equal-budget discrimination requires E1 abstention followed by the correct E2 answer: 0/2 histories and 0/1 pair. The model was sensitive to this event-centered evidence contrast in its final answers, but did not demonstrate recognition that E0/E1 were insufficient.

**PIS:** 0/1 pair. E2 was correct on both histories, but both E1 outputs were binary “No,” not insufficient evidence. The analysis field review_answerability_eligible_pair_n=1 is derived from the frozen manifest’s answerability labels; it is not a human-review PASS.

**RQ3:** E2 sufficient-condition accuracy was 2/2; E3 accuracy was 1/2. From E1 to E2 across independent conditions, the contact history changed from wrong “No” to correct “Yes” (1/1 applicable); no E1 abstentions existed. From E2 to E3, the contact history changed from correct “Yes” to incorrect “No,” while the near-miss “No” remained correct. These are independent-condition comparisons, not sequential updating; no within-session belief revision was tested.

**RQ4:** Not run. There was no E1-to-E2 sequential presentation to the model.

## Preliminary development studies (separate from VLM outcomes)

The project also contains CPU-only physical-verifier and evidence-density diagnostics, a reasoning-versus-observation comparison, a frozen cascaded reasoning/observation baseline, and a multi-history conflict-graph development comparison. These are separate preliminary software and mathematical studies. Their cases, runtime, certificates, and selector outcomes are not included in the eight-request VLM denominator and are not evidence about Qwen behavior. The conflict-graph comparison was a negative development result on the available cases; it does not establish the general value or lack of value of multi-history conflict reasoning.

## 9. Failure analysis

The primary behavioral failure in the available data was confident unsupported answering: all four insufficient-condition outputs were binary “No” at confidence 0.9. The E1 text mentioned a lack of apparent contact but did not abstain or identify missing evidence in two responses. Under E2, the model returned the correct opposite answers. For the near-miss E2 response, the text also requested a detailed view of the contact point despite returning a correct answer.

The initial engineering failure was E3 visual-encoder memory on the L40S: the original traces show SDPA allocations of 43.65 GiB and 21.83 GiB on a 44.44 GiB device with about 2.28–2.29 GiB free. The two FA2 synthetic-validation attempts also failed. In the approved H200 recovery, both unchanged E3 inputs completed with original SDPA; peak allocated and reserved memory were 85.30 GiB and 89.68 GiB per request. The recovery runner now serializes remote success or exception data as JSON text, avoiding client-side deserialization of PyTorch exception classes. Earlier failed attempts are retained; no OOM record was erased.

## 10. Limitations

1. **One-pair sample:** there is one independent physical-history pair. The eight effective responses are repeated conditions on that constructed pair, not eight independent scenarios.
2. **Human-review NO-PASS:** the original independent review did not pass. R1 Stage 1 flagged the E2 observation as possible shortcut leakage and the E1 observation as uncertain. Later R1 Stage 2 and R2 responses did not erase that original decision.
3. **Post-review amendment:** before inference, the project lead explicitly amended the course protocol to replace mandatory independent-review PASS with a simulator-grounded automated gate for this exploratory run. The gate passed 8/8 checks, while properties it cannot establish—including human answerability and all trajectory-shape shortcuts—remain unresolved.
4. **Synthetic setting:** deterministic rendered scenes do not establish behavior in natural videos or robotics deployment.
5. **Mixed execution hardware:** E0–E2 were run on L40S and E3 recovery on H200. The model revision, BF16 precision, SDPA backend, prompts, frames, preprocessing, and generation settings were frozen and matched; the hardware difference is disclosed.
6. **Independent conditions:** the model saw each condition in a separate request, so the experiment does not measure within-session belief revision.
7. **Finite construction:** the identifiability argument concerns this pair and these observations; it is not a complete characterization of all physical histories.
8. **No inferential statistics:** the sample is too small for statistical significance or broad model-failure claims.

## 11. Future work

A next study should resolve the shortcut and answerability concerns through a prospective validation protocol, then evaluate additional independently constructed physical-history pairs. A later sequential study could test belief revision after evidence recovery. Longer-term, an identifiability-aware active-perception framework could reason over competing physical hypotheses and request minimally discriminative observations; it remains future work and was not implemented or evaluated here.

## 12. Conclusion

In this single synthetic pair, equal-budget E2 observations supported correct answers for both opposing histories, while the same number of non-discriminative E1 frames did not elicit abstention: the model answered “No” in both histories. Thus, the observed outputs are consistent with sensitivity to discriminative event evidence, but do not show evidence-aware recognition of insufficiency; strict PIS was 0/1. The H200 recovery completed E3, with 1/2 correct answers; the contact history was answered incorrectly despite sufficient reference evidence. The original human-review NO-PASS and subsequent automated-gate amendment are part of the result’s provenance. These findings are a narrowly scoped exploratory case study, not evidence of general model behavior or novelty.

## References

- Bansal, A., & Gangwani, A. “Evidence Update Prompting for Non-Monotonic Visual Reasoning.” CogVL Workshop at CVPR 2026. https://openreview.net/pdf/5ee7918625bfd1f9f46c9f961ed034b460ed10cd.pdf
- Chinchure, A. et al. “Black Swan: Abductive and Defeasible Video Reasoning in Unpredictable Events.” CVPR 2025. https://openaccess.thecvf.com/content/CVPR2025/html/Chinchure_Black_Swan_Abductive_and_Defeasible_Video_Reasoning_in_Unpredictable_Events_CVPR_2025_paper.html
- Krojer, B. et al. “MVP: A Shortcut-aware Video-QA Benchmark for Physical Understanding via Minimal Video Pairs.” TMLR 2025. https://openreview.net/pdf/f01dd06430bcd7b2aba068243d47011dcc96be6e.pdf
- Vid-Evi-QA. “A Controlled Benchmark for Evidence-Adaptive Video Reasoning.” ICLR 2027 submission under review. https://openreview.net/forum?id=1D3R9Y6Ckc
- Wang, T. et al. “Active Video Perception.” CVPR 2026 Findings. https://arxiv.org/abs/2512.05774
- Wu, J. et al. “When Robots Should Say ‘I Don’t Know’: Benchmarking Selective Question Answering in Embodied Environments.” CVPR 2026. https://abstaineqa.github.io/
- Yu, Y. et al. “VirtueBench: Evaluating Trustworthiness under Uncertainty in Long Video Understanding.” CVPR 2026. https://openaccess.thecvf.com/content/CVPR2026/papers/Yu_VirtueBench_Evaluating_Trustworthiness_under_Uncertainty_in_Long_Video_Understanding_CVPR_2026_paper.pdf

## Reproducibility records

The original raw outputs, private label join, predictions, frozen config, original OOM traces, both early H200 deserialization failures, successful H200 E3 recovery, automated eligibility record, original human eligibility decision, protocol amendment, and FA2 validation failures are retained separately in the project tree. Their exact paths and hashes are recorded in `FINAL_REPRODUCIBILITY_CHECKLIST_2026-12-05_POST_H200.md`.
