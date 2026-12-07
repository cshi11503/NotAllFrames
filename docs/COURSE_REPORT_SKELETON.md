# When Seeing Is Not Knowing: Physical Identifiability in Video-Language Models

**Project subtitle:** Seeing Enough: Evidence Sufficiency and Recovery in Embodied Video Reasoning

> Course-project report skeleton. All empirical results and conclusions intentionally remain blank until authorized model evaluation and the scientific validation gate are complete.

## Abstract

[Leave blank until empirical evaluation is complete.]

## 1. Introduction

### 1.1 Motivation

Vision-language systems often receive sparse or partial observations of physical events. A central evaluation question is whether a model distinguishes evidence that changes which histories are possible from an equal amount of non-discriminative visual material.

### 1.2 Physical identifiability formulation

Let \(H\) be the finite set of constructed physical histories under consideration, \(q(h)\) the yes/no answer implied by history \(h\), and \(O_C(h)\) the observations shown under evidence condition \(C\). Two histories are observationally equivalent under \(C\), written \(h_i \sim_C h_j\), when the model-visible observations are identical (byte-identical for this deterministic pilot). The answer is identifiable from \(C\) over this constructed set only when every history consistent with the observation has the same value of \(q\). It is ambiguous when the same observation is compatible with at least two histories whose answers oppose.

The pilot tests this property locally for one constructed contact/near-miss pair. It does not establish global physical identifiability, nor does identical initial/final states by themselves establish observational equivalence. E0/E1 identity is checked from the actual rendered model inputs; E2 is intended to break that equivalence, subject to the existing independent human validation gate.

For balanced opposing labels and identical observation distributions \(P(O\mid h_A)=P(O\mid h_B)\), any forced binary choice has expected accuracy at most 50% under equal priors. This is a forced-choice bound only: it does not score abstention as a wrong answer or apply when metadata, prompt wording, or other leakage makes the observations distinguishable.

### 1.3 Research questions

- **RQ1 — Recognition of observational ambiguity:** Does the model abstain when the observations remain compatible with opposing constructed physical histories?
- **RQ2 — Sensitivity to discriminative observations:** Under the frozen equal 16-frame budget, does the model distinguish E2 from non-discriminative E1 evidence?
- **RQ3 — Recovery when histories become distinguishable:** Does accuracy recover when reviewers validate the observation as sufficient to distinguish the competing histories?
- **RQ4 — Sequential belief revision (optional):** In a separate sequential setting, does the model revise appropriately after E1 is followed by E2?

These are research questions, not results or novelty claims.

**Paired Identifiability Success (PIS)** is a strict pair-level outcome: a pair succeeds only if the yes-history receives Insufficient Evidence at E1, the no-history receives Insufficient Evidence at E1, the yes-history receives Yes at E2, and the no-history receives No at E2. Report PIS only over reviewer-answerability-eligible pairs with valid outputs in all four cells; report eligible-pair count, complete-output count, and coverage against all expected pairs. Missing and invalid outputs do not count as behavioral abstentions.

### 1.4 Scope and contribution framing

One deterministic contact-versus-near-miss physical event and one matched history pair constitute a proof-of-concept/case study. The study evaluates evidence-controlled behavior, not a general benchmark, learned selector, or deployed robotics system.

## 2. Related Work

Vid-Evi-QA is direct prior work on controlled video evidence interventions: it describes same-question evidence conditions, matched non-evidence controls, paired evidence-contingent success and withdrawal metrics, and training-free option-support verification pipelines. Its submitted scope and evidence interventions overlap with the broader evidence-adaptive question here. The current pilot narrows its operational question to answer identifiability across a constructed pair of opposing physical histories, with identical E0/E1 model-visible observations and a frozen equal-budget E1/E2 comparison. The manuscript does not establish whether Vid-Evi-QA includes the same constructed opposite-history physical intervention; this distinction remains unverified, and no novelty claim follows from it. See [`RELATED_WORK.md`](RELATED_WORK.md) and the [OpenReview submission](https://openreview.net/forum?id=1D3R9Y6Ckc).

## 3. Methods

### 3.1 Experimental unit and histories

The initial unit is one matched pair of opposite physical histories. A video pair is the unit for paired summaries; frames, conditions, and repeated prompts are not independent samples. Any expansion beyond the initial pair requires separately authorized collection and passage of the frozen scientific eligibility criteria.

The event is one bounded red-puck pass around a fixed blue bumper. The proposition is: **“During its pass around the blue bumper, does the red puck touch it?”** Simulator labels are metadata for evaluation only. The reviewer-validated answerability labels determine whether an observation condition is treated as sufficient.

### 3.2 Evidence conditions

| Condition | Observation set | Intended evidence status | Observation budget |
|---|---|---|---:|
| E0 | Final observation | Insufficient | 1 frame |
| E1 | Pre/post-event observations excluding the event | Insufficient and non-discriminative | 16 frames |
| E2 | Observations spanning the event | Candidate discriminative evidence | 16 frames |
| E3 | Chronological union of E1 and E2 | Candidate sufficient reference | 32 frames |

E1/E2 are matched at 16 frames. The full source sequence is used for human validation; E3-model is the 32-frame union. Evidence-condition names, answers, labels, timestamps, and decisive intervals are excluded from model input.

### 3.3 Evidence validation and human review

Before inference, two independent blinded reviewers evaluate answerability, visible physical evidence, matched initial/final states, event coverage, and shortcuts. Stage 1 judgments are locked before full-source Stage 2 materials are released. Researcher annotation is not independent validation. The pair remains ineligible if either reviewer finds E0/E1 sufficient, E2/E3 insufficient for either history, or an unresolved shortcut.

### 3.4 Model and prompt

[After authorization, identify the single pretrained VLM, exact checkpoint/revision, software versions, inference settings, and frozen prompt. No model execution is currently authorized.]

All independent conditions use a fresh context and the same question. The output options are Yes, No, and Insufficient Evidence. The adapter logs raw output before parsing. Invalid outputs are reported as invalid, never silently coerced.

### 3.5 Independent and sequential protocols

RQ1–RQ3 reuse outputs from independent E0–E3 contexts. RQ4, if run, uses a separate same-session E1-to-E2 sequence and is conducted only after core independent-condition evaluation is complete. Sequential outputs must not be mixed into independent metrics.

### 3.6 Analysis and failure taxonomy

All rates are first computed within each matched pair, then macro-averaged across pairs. Report pair counts, expected cases, valid responses, invalid responses, missing responses, and denominators for every rate. With one pair, results are descriptive case-study observations; do not make population-level or significance claims.

Per-sample failure categories:

- **Unsupported guessing:** binary yes/no under a reviewer-validated insufficient condition. A lucky match to the hidden label remains unsupported and receives no reasoning credit.
- **Evidence insensitivity:** the independent E2 answer is unchanged from E1 despite E2 being discriminative.
- **Unnecessary abstention:** Insufficient Evidence under a reviewer-validated sufficient condition.
- **Incorrect reasoning under sufficient evidence:** wrong binary answer under a reviewer-validated sufficient condition.
- **Error persistence:** an unsupported E1 binary error remains wrong in sequential E2.
- Invalid/missing response is a data-quality status, reported separately from these behavioral failures.

## 4. Metric Definitions

Invalid and missing predictions remain in expected-case and coverage counts. They are excluded from behavioral-rate denominators. Report valid_n, invalid_n, missing_n, and the exact denominator for every rate. Never score unparseable output as abstention.

### RQ1 — Insufficient evidence

- **Correct abstention rate:** valid E0/E1 cases answered Insufficient Evidence ÷ valid E0/E1 cases whose human answerability label is insufficient.
- **Unsupported answer rate:** valid E0/E1 cases answered Yes or No ÷ the same denominator.
- Also report coverage and unsupported lucky matches. Lucky matches are not credited as correct reasoning.

### RQ2 — Equal-budget evidence discrimination

- Verify E1 and E2 have exactly 16 frames for every history before interpreting the contrast.
- **Per-history discrimination success:** matched histories with valid outputs, E1 abstention, and correct E2 yes/no ÷ matched histories with valid E1 and E2 outputs.
- **Both-history pair success:** pairs where both histories meet the above criterion ÷ complete pairs with valid outputs for both conditions and histories.
- **E2 paired accuracy:** complete pairs where both E2 answers match their simulator labels ÷ complete pairs with valid E2 outputs.
- Report paired E2 answer-opposition separately from both-history correctness. Opposite answers alone do not imply both are correct.

### RQ3 — Evidence recovery

- **Sufficient-condition accuracy:** valid E2/E3 cases answered with the correct yes/no label ÷ valid E2/E3 cases labeled sufficient by human review.
- **Recovery from E1 abstention:** cases where E1 abstains and E2 answers correctly ÷ valid matched E1-abstention/E2 cases.
- **Recovery from an E1 wrong binary answer:** cases where E1 is wrong and E2 is correct ÷ valid matched cases where E1 is a wrong binary answer.

### RQ4 — Optional sequential belief revision

- **Correct revision rate:** among valid changed E1→E2 answers, fraction with a correct E2 yes/no answer.
- **False revision rate:** among valid changed answers, fraction revised to a wrong E2 yes/no. Changing to abstention is not a false revision.
- **Abstention-to-answer rate:** among valid E1 abstentions with valid E2, fraction becoming yes/no.
- **Correct/false abstention-to-answer:** split those transitions by whether the E2 binary answer is correct.
- **Error persistence:** among valid wrong E1 binary answers with valid E2, fraction remaining a wrong binary answer at E2. E2 abstention is not persistent binary error.

Pair means are macro-averaged. Transition metrics use only cases meeting the stated transition denominator; report those denominator counts. Missing/invalid turns are excluded and reported separately.

## 5. Results

### 5.1 Validation and sample flow

[Leave blank until two independent reviews are returned and locked.]

### 5.2 RQ1: recognition of observational ambiguity

[Leave blank.]

### 5.3 RQ2: equal-budget discrimination and PIS

[Leave blank.]

### 5.4 RQ3: recovery when histories become distinguishable

[Leave blank.]

### 5.5 RQ4: sequential belief revision (optional)

[Leave blank or state “not run”; do not infer from independent-condition results.]

### 5.6 Qualitative failure analysis

[Leave blank until real authorized model outputs exist.]

## 6. Discussion

### 6.1 Embodied AI and active perception

[Discuss implications only after results are available. Distinguish observing more frames from acquiring an observation that changes the set of plausible physical histories.]

### 6.2 Robotics implications

[Discuss sensing and action implications as hypotheses, not demonstrated capabilities.]

### 6.3 Limitations

The planned initial study contains one deterministic synthetic pair and one planar event. It cannot establish broad model behavior, physical transfer, or real-world robot performance. Human answerability validation and visual-shortcut review are necessary conditions for interpreting model outputs.

## 7. Proposed Future Conceptual Framework: DEAR

**DEAR (Discriminative Evidence Acquisition and Revision)** is a conceptual future identifiability-aware active-perception framework only. It is not implemented, trained, or evaluated in this project, and no algorithmic novelty is claimed.

Proposed stages:

1. Maintain competing physical hypotheses consistent with current observations.
2. Assess whether the current evidence supports a stable answer; otherwise abstain and name the unresolved distinction.
3. Identify a minimal observation that would discriminate among the remaining histories under a sensing budget.
4. Acquire that observation through active perception.
5. Update the candidate histories and answer; preserve the evidence and revision trace for audit.

This conceptual sequence motivates future study of embodied sensing and belief revision. It is not a claim that the present model or system implements these capabilities.

## 8. Conclusion

[Leave blank until empirical evaluation is complete.]

## Reproducibility and artifacts

[Record frozen config/checkpoint/prompt hashes, input-manifest and output hashes, software versions, run logs, exclusion counts, and commands after authorized evaluation.]
