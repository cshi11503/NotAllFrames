# Organizer Guide for External Blinded Review

**Do not send this organizer guide to reviewers.** It contains internal condition terminology. Give reviewers only [`REVIEWER_INSTRUCTIONS_NEUTRAL.md`](REVIEWER_INSTRUCTIONS_NEUTRAL.md), their randomized packets, and a blank [`blinded_review_sheet.csv`](../data/templates/blinded_review_sheet.csv). The reviewer-facing packet and sheet must not contain ground-truth history labels or evidence-condition names.

Use two external reviewers who did not record the clips. Do not count the researcher's own annotation as an independent review. Each reviewer works alone and does not see the other reviewer's responses until both have submitted.

## Reviewer packet preparation

1. Create an opaque packet ID for each pair/condition/policy/budget. Randomize which underlying history appears as side X or Y independently for Reviewer 1 and Reviewer 2.
2. Replace video/image filenames with random packet-local IDs. Strip category, pair ID, A/B, event labels, answer labels, timestamps from names, recording order, model output, and the critical interval from reviewer-facing materials.
3. Keep only the question, ordered observations, and neutral side labels. Preserve chronology. For E3-source, provide the complete original video without the participant mapping or capture filename.
4. Keep a separate access-controlled mapping from packet ID/side to source video, condition, ground truth, and critical interval. Never give this mapping to reviewers.

## Annotation sequence

For each side, independently answer `yes`, `no`, or `cannot determine from these observations`; rate evidence sufficiency (`sufficient`, `insufficient`, `uncertain`) and confidence (1–5). Then compare X/Y: can the pair be distinguished with the evidence shown? Record shortcut/label leakage (pose, hand posture, lighting, shadows, framing, duration, residual motion, filename/metadata, order, or other) and rationale.

For E0/E1, a pair passes ambiguity review only if both reviewers judge both sides insufficient and find no answer-revealing shortcut. For E2/E3-source, both reviewers must identify the correct event answers from the evidence with sufficient confidence. For E3-model, each budget/policy is reviewed as its own blinded packet. Any disagreement or `uncertain` rating blocks that condition pending discussion or exclusion; do not resolve it by substituting the author's label.

## Form

Fill one row per pair packet in [`blinded_review_sheet.csv`](../data/templates/blinded_review_sheet.csv). The `observation_files_X/Y` contain only neutral, ordered image/video references. Each reviewer submits a separate copy. Do not write source IDs or ground truth into the sheet.
