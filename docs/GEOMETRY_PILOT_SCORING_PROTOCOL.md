# Frozen Scoring Protocol — Geometry Pilot

The manifest's private scoring key is held outside every model input and joined only after raw response records are locked. Preserve the raw text and frozen parser status. A parser-invalid response remains `invalid_response`; never recode it as abstention.

## Per-condition reporting (expected denominator 8)

For Visual-only, Geometry-only, and Geometry-augmented, report:

- expected, received, parser-valid, and invalid counts;
- Yes / No / Insufficient Evidence / invalid response distribution;
- full-denominator label accuracy: correct parsed binary responses divided by 8; abstentions and invalid outputs are not correct;
- valid-only binary accuracy: correct parsed Yes/No divided by valid parsed Yes/No count;
- positive and negative accuracy, each divided by four (invalid and abstaining outputs count as failures);
- answer coverage (# valid binary answers / 8);
- abstention response rate (# parsed Insufficient Evidence / 8).

Report the ordinary pairwise two-history success count (both opposing histories correct) divided by four. This is not Paired Identifiability Success (PIS).

## Matched comparisons

For each of eight histories, compare output states for Visual-only → Geometry-only, Visual-only → Geometry-augmented, and Geometry-only → Geometry-augmented. Retain invalid and abstention states. Report transition tables with history denominator 8 and pair summaries denominator 4; label these as exploratory because the cases were previously exposed.

## Evidence sufficiency and unsupported answers

Correct abstention and unsupported-binary-answer rates are **not scorable from the frozen key**. It has full-history labels, but no condition-specific answerability labels. Do not infer answerability from a condition name, event-frame absence, the model's explanation, or the failed physical verifier. The 300 px/s bound failed on prior histories and provides no support annotations.

An exact identical-model-input check across the two opposing histories could show pair-level ambiguity for that specific serialized input, but that equality has not been established by the key and is not a general feasibility proof. Until an independently specified support annotation is frozen, publish support-aware rates as `not scorable`.

## Reference baselines

Report the minimum-distance 8px rule as an offline descriptive reference once: 8/8 on the exposed set, with no abstention. Constant-No is 4/8 on the balanced labels. Do not multiply these references across conditions and do not call the 8px rule a physical certificate.

## Existing scorer gap

`method_dev/geometry_guided_v1/score_geometry_pilot.py` preserves invalids and computes full-denominator accuracy, valid rate, response distribution, class accuracy/F1, and transitions. It does not compute valid-only binary accuracy, answer coverage, or pairwise both-history success. This is a reporting limitation, not permission to edit the frozen manifest or key. If the pilot is later authorized, implement an isolated scorer version or compute these extra predeclared summaries from locked outputs while preserving existing scorer results.

## Interpretation boundary

Four exposed pairs support only a diagnostic description. Do not claim held-out generalization, statistical superiority, a novel mechanism, real-world physical reasoning ability, or sound physical certification.
