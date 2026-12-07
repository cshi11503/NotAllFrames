# Day 1 Independent Review Handoff

The generated scenes and metrics have **not** received human validation. Two reviewers must review independently; the researcher who generated the scenes is not a substitute reviewer. Do not proceed to model evaluation or expand to more pairs until the pair passes the frozen gate in `CONTROLLED_SYNTHETIC_PHYSICS_PILOT.md`.

## What to send

- Reviewer 1: only `data/synthetic_physics/reviewer_packets/reviewer_1_stage1/`.
- Reviewer 2: only `data/synthetic_physics/reviewer_packets/reviewer_2_stage1/`.
- Do not send the project source, `data/synthetic_physics/initial_pair/private/`, the other reviewer’s packet, or either `reviewer_*_stage2_hold_until_lock/` folder at first.

Each Stage 1 folder contains `observations.html`, `response_sheet.csv`, and `LOCK_FIRST.txt`. Open the HTML locally in a browser, inspect each comparison without consulting the other reviewer, fill every row of the CSV, and return it without discussing answers. “Insufficient” and “uncertain” are valid. Ask reviewers to describe visible physical evidence and suspected shortcuts, rather than infer hidden labels.

## Lock Stage 1 before source reveal

When **both** reviewers have returned their completed sheets:

1. Save each original response file unchanged in a private review archive.
2. Compute and record SHA-256 for each file and record the return time. A simple command is `shasum -a 256 response_sheet.csv`.
3. Do not reconcile disagreements, change answers, or tell reviewers the ground truth.
4. Only after both records are locked, send each reviewer their matching `reviewer_N_stage2_hold_until_lock/` folder.

Stage 2 has a Play/Pause full-source browser view and a separate `stage2_response_sheet.csv`. It maps each reviewer’s own Stage 1 X/Y ordering to full source, but still contains no ground-truth label or event interval. Reviewers record event start/end estimates, answerability, state matching, whether E2 spans and supports the event, shortcuts, and rationale. Preserve Stage 1 unchanged.

## Return and decision

Keep the two reviewers’ files separate. Return both Stage 1 sheets and both Stage 2 sheets to the researcher. The researcher can then compare independent judgments against the private simulator key and traces. The pair passes only under the prewritten criteria; any unresolved disagreement, shortcut, failed E2 negative judgment, or technical mismatch blocks the pair. Do not edit acceptance criteria after seeing reviewer responses.

The packet files are currently staged locally and have not been sent. No reviewer responses are present or simulated.
