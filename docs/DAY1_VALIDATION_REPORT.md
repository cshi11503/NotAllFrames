# Day 1 Synthetic Pilot Validation Report

**Decision:** technical build passes; scientific eligibility remains pending two independent blinded reviewers. No model inference or expansion is authorized by this result.

## Generated candidate

- Event: one finite red-puck/blue-bumper contact versus near-miss interaction.
- Question: “During its pass around the blue bumper, does the red puck touch it?” The wording bounds the proposition to the designed pass without revealing the outcome or exact interval.
- Two opposing deterministic histories; 6 s, 30 fps, 1280×720 output; 180 source frames per history.
- Full source represented as immutable lossless PNG timelines. No encoded video is included.
- E0: frame 179, 1 frame. E1: 16 pre/post-event frames. E2: 16 event-window frames. E3: chronological union of E1/E2, 32 frames.
- E1 and E2 are equal-budget. E0/E1 frame bytes and source indices match across the histories. E2 spans the full 2.4–3.6 s opportunity window.
- Positive ground truth: swept-circle contact for at least 0.40 s. Negative ground truth: no contact, at least 24 scene units / 48 output pixels (1.5 puck radii) minimum surface clearance.
- Initial and final positions and rendered frames match across histories. All intended fixed scene parameters are shared.

## Technical checks

- `python3 -m unittest discover -s tests -v`: **16 passed**.
- Regenerated all 360 source frames in a temporary directory: all **360/360 SHA-256 frame hashes reproduced**.
- Integration checks cover condition counts/timestamps, equal E1/E2 budget, full event-window coverage, E0/E1 equality, simulator labels and margin, initial/final matching, label stripping, rendered object placement, blinded packet contents, and existing pair-weighted evaluation/revision metrics.
- Researcher visually inspected E1/E2 contact sheets. This only checks gross layout and clipping; it does not establish independent answerability or shortcut-free evidence.
- A first rendering pass put objects out of bounds because the coordinate scale was applied twice. Visual inspection caught this, geometry/rendering constants were corrected, data regenerated, and the tests then passed. The current version is the corrected output; prior partial output was overwritten by the generator.

## Reviewer status and gate

Two separate Stage 1 packets and two matching, held Stage 2 packets are prepared under `data/synthetic_physics/reviewer_packets/`. No packets have been sent and no reviewer responses exist. The private ground-truth key remains separate.

The pair is **not scientifically approved** until both reviewers independently lock Stage 1, then complete Stage 2, and both meet the prewritten criteria. In particular, reviewers must judge E0/E1 insufficient, E2/E3 sufficient for both histories, distinguish both answers from visible event/clearance evidence, and report no unresolved shortcut. The researcher’s own inspection is not counted as an independent review.

## Restrictions honored

No dataset downloads, model weights, GPU allocation, hosted API calls, or model inference. No additional pair or event was created. The archived MVP materials were not modified.
