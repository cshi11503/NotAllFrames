# Seeing Enough: Research Proposal

## Working question

When a VLM receives new visual evidence about a physical interaction, does its answer respond to that evidence's discriminative value, rather than merely to the quantity of observations?

## Motivation and positioning

Sparse frames can omit brief physical events, and visually similar final scenes can follow different histories. This pilot varies whether a fixed-size observation set contains evidence that distinguishes opposite physical histories. It asks whether the model abstains when that distinction is absent and answers or appropriately updates when the distinguishing evidence appears. Evidence count is held constant in the central E1/E2 comparison where feasible. This framing is an empirical question and makes no novelty claim.

## Design

The earlier ten-pair/five-category manual protocol is archived. The current proposal is an initial two-pair existing-dataset pilot using MVP human-object annotations, pending approval and lawful individual-clip access. The two candidate pairs have not been inspected as videos and have not passed scientific or technical gates. Matched benchmark pairs do not establish E0/E1 ambiguity: two external blinded reviewers must assess the actual observations and shortcut cues. No larger acquisition or inference is authorized.

Conditions: E0 final frame; E1 observations excluding decisive evidence; E2 equal-count observations containing decisive evidence; E3-source original video for human validation; and E3-model 8/16/32/64-frame derived sequences. Independent-condition evaluation tests responses to observation sets. Optional E1→E2 sequential revision is a separate analysis of answer changes after recovery. Human-selected evidence-preserving frames are an oracle diagnostic, not a deployable selector.

## Questions and hypotheses

1. Under equal observation budgets, does replacing non-discriminative observations with decisive physical evidence change answerability and model responses?
2. On observations that external reviewers judge insufficient, does the model abstain or provide an unsupported answer?
3. After decisive evidence is made available, does the model revise appropriately, and how often does it persist in or introduce an error?

Hypotheses: sparse sampling can omit history-discriminating evidence; the model may answer despite insufficiency; discriminative evidence may improve grounded responses more than irrelevant evidence. These are hypotheses, not results.

## Contribution and limits

If feasible, this is a small controlled diagnostic of physical-history answerability and response calibration. It is not a new general abstention benchmark or frame-selection algorithm. Human manipulation is not robot data. Ten pairs support feasibility conclusions only. No empirical findings exist yet.

## Stop/proceed criteria

Set thresholds using development examples before evaluation. Continue beyond feasibility only if full-evidence labels are answerable, annotation rules distinguish histories reliably, and natural sampling produces a meaningful ambiguous subset. Otherwise revise or report a negative feasibility result; do not attribute full-evidence failures to sampling.
