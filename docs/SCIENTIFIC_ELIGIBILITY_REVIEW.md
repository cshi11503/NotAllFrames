# Frozen two-pair pilot: scientific eligibility review

**Scope remains frozen:** the two MVP-PT pairs and four immutable source clips already approved. This review does not alter acceptance criteria, relabel rows, add clips, or authorize inference. Acquisition integrity and CPU decode are accepted as complete; the scientific gates remain open.

## What can be concluded now

The organizer inspected decoded frame samples and source metadata. The observations below are preliminary screening notes, not independent judgments. No external reviewer has submitted a response. No pair or condition is approved. Exact event boundaries, sufficiency, pairwise ambiguity, and shortcut leakage require the two independent blinded reviews.

### Pair A — repeated launches on a slanted plane

| Criterion | Preliminary organizer screen | Eligibility status |
|---|---|---|
| Physical event and extent | The frozen question asks for a count (4 vs. 3) of launches. The clip durations are 26.299 s and 24.785 s. Sampled frames show setup/repositioning followed by several manipulation/action phases across much of the middle and later clip. Approximate setup is around 6–10 s; potential launch evidence appears distributed over roughly 10–22 s. These are coarse visual estimates, not frame-annotated event boundaries. | Event localization **not established**; likely multiple event intervals rather than one decisive instant. |
| Initial state | Both show a tabletop setup with a person, orange/yellow objects, books/props, and a slanted surface. Sampled first frames suggest a shared general setting; exact object positions and orientations are not identical by visual inspection. | Exact match **not established**; reviewer comparison required. |
| Final state | Final sampled arrangements visibly differ in the books/plane and object placements. | Matched-final-state criterion **at risk**. |
| Background/camera | Same general room/table setup and similar view/resolution. Clip lengths differ by about 1.51 s; timing, hand posture, setup actions, end pose, and motion residue could correlate with the correct count. | Shared scene reduces one confound; temporal and endpoint leakage remain plausible. |
| E0 and answer leakage | A final frame cannot show how many launches occurred. However, different final arrangements or lingering motion may identify which frozen clip is being viewed and thereby act as a pair-specific label shortcut. | E0 pair ambiguity and leakage **unreviewed**. |
| E1/E2 feasibility | A count of 3 vs. 4 may require seeing several launches. A valid E2 must support the full count, including the additional event on one side; a few isolated launch frames may not establish that there were no other launches. E1 can have the same number of frames but must remain non-discriminative. | Equal frame counts are technically possible; **scientific feasibility is uncertain** until reviewers localize all relevant launches and validate both conditions. |
| Lower count support | The “3” answer requires coverage sufficient to establish the entire relevant sequence, not merely observing three launches. | Sparse observations may not support it; E3-source can support it only if the full sequence is judged clear. |

**Preliminary disposition:** hold for blinded review. If reviewers find endpoints or setup actions identify the side, or cannot validate equal-budget E1 insufficiency/E2 count sufficiency, reject this frozen pair. Do not shorten the criterion after seeing their responses.

### Pair B — whether a ball leaves the table at least once

| Criterion | Preliminary organizer screen | Eligibility status |
|---|---|---|
| Physical event and extent | The frozen question concerns a transient fall-off event and catch (yes) versus no fall-off (no). Both clips are about 14.3 s. Sampled frames show ball/person interaction through substantial portions of each clip, but the precise fall/catch interval has not been annotated. | A positive event may be localizable; exact onset, offset, and opportunities **not established**. |
| Initial and final states | The visible arrangements of the table objects differ. At the ends, both appear to leave a ball on the tabletop, but its placement and the surrounding objects differ. | Initial and final state matching **at serious risk**. |
| Background/camera | The clips show markedly different view orientation, room/background, table covering and layout, lighting, and object placement. Both are 1280×720, but the shared resolution does not remove these scene differences. | Serious scene-level confound; likely pair identity is readily visible. |
| E0 and answer leakage | A last frame showing the ball on the table cannot establish whether it left the table earlier. Pair-specific scene features or end placement could reveal which member is shown without showing the queried event. | E0 insufficiency is plausible, but **shortcut-free pair ambiguity is unreviewed and doubtful**. |
| E1/E2 feasibility | A short fall/catch event could be localized for the positive history. E1 can omit it and E2 can include it with equal frame counts. But a negative “never fell” answer requires coverage of the entire period in which a fall could occur; a sparse set of stills may miss a brief departure. | Positive-event intervention is plausible; equal-budget comparison for both histories is **not yet scientifically established**. |
| Negative-answer support | Absence cannot be inferred from “no fall visible in selected sparse frames.” Reviewers must judge whether the selected observations cover the complete opportunity period. If not, the negative answer is not supported under that condition. | The “no” answer is unsupported by current candidates; full-source review is needed. |

**Preliminary disposition:** high risk of rejection. If reviewers identify scene/camera/object-layout cues as distinguishing the histories, or cannot affirm complete temporal coverage for the negative answer, reject this frozen pair. No replacement is automatic.

## Blinded reviewer handoff

The prepared observation-only packets show E0 and E3-model frame candidates at 8, 16, 32, and 64 frames. They do **not** yet contain E1/E2. The separate full-source follow-up contains copies of the same four source clips and must be withheld until the observation-only responses are locked.

1. Select two external reviewers who will work independently. Do not count the organizer as a reviewer.
2. Send Reviewer 1 only the contents of [`reviewer_01/`](../data/reviewer_packets/reviewer_01/) and the neutral [review instructions](REVIEWER_INSTRUCTIONS_NEUTRAL.md). Send Reviewer 2 only [`reviewer_02/`](../data/reviewer_packets/reviewer_02/) and the same instructions. Each folder contains an `index.html`, opaque observation images, and its own blank `response_sheet.csv`.
3. Do **not** send the private packet key, ground-truth annotations, acquisition mapping, condition-generation manifests, the other reviewer’s files, or either full-source follow-up folder at this stage. Do not explain which view corresponds to which evidence budget. The pages show source questions/options and anonymous X/Y observations; frame quantity is visible because it is part of the observation.
4. Ask each reviewer to complete every observation-only row alone, save a separate response copy, and return it without discussing judgments. Do not coach, reconcile, or reveal labels.
5. On receipt, copy each response unchanged into access-controlled `data/annotations/private/reviews/`, record receipt time and SHA-256, and mark the copy read-only. Keep each reviewer’s response separate. Do not expose either response to the other reviewer before both are locked.
6. Only after both observation-only responses are locked, send each reviewer their corresponding folder under [`full_source_followup/`](../data/reviewer_packets/full_source_followup/), plus the neutral instructions and that folder’s `response_sheet.csv`. It asks about initial/final state matching, answerability from complete histories, visual/audio shortcuts, timestamped event intervals, and whether the full opportunity period is visible for a negative answer.
7. Lock those full-source forms the same way. Compare the two independent reviews against the **existing** gates in [`PILOT_GATES.md`](PILOT_GATES.md). Any disagreement, uncertainty, missed event, or unresolved shortcut leaves the pair/condition uncleared; do not use organizer judgment as a tie-breaker.

No reviewer outreach has been sent. No reviewer judgments are present or simulated.

## Current gate result

| Pair | Current scientific decision |
|---|---|
| A | **Not approved.** Await two blinded reviews; end-state and distributed-count concerns remain. |
| B | **Not approved.** Await two blinded reviews; scene confounds and negative-coverage concerns are substantial. |

Even if both pairs pass review, this only clears the specified pair/condition gates. It does not authorize model inference or dataset expansion; those remain subject to separate approval.

## Amendment 001 addendum — researcher response sheet (2026-12-03)

At the project lead’s explicit direction, the requirement for two external independent reviewers is removed for this pilot. The prior review and handoff above are preserved as the pre-amendment record. The completed sheet is accepted as a **single-researcher, non-blinded assessment**, not as independent validation. The exact file and SHA-256 are recorded in [`amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md`](amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md).

The submitted sheet records E0 and E3-model frame-candidate judgments only; it does not assess E1/E2 or full-source initial/final state matching. Pair A has shortcut leakage marked `yes` for its 16-, 32-, and 64-frame candidates and `uncertain` for E0/8 frames. Pair B has shortcut leakage marked `yes` for 8–64 frames and `uncertain` for E0; its negative-side judgments remain insufficient or uncertain. Thus **neither pair is cleared for inference** under the unchanged evidence and shortcut criteria. Full-source history/interval annotations and equal-budget E1/E2 remain outstanding. The researcher’s `not applicable (still images)` entries for initial/final state are retained as submitted and are not treated as state-match assessments.
