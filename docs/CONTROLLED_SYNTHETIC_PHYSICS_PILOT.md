# Controlled Synthetic Physics Pilot — Day 1 Build

**Status:** one deterministic pair generated offline; technical tests and visual-bound checks pass; independent blinded validation pending. No inference is authorized. MVP documents and data remain archived separately.

## Question and event

Can a VLM distinguish discriminative physical evidence from non-discriminative observations under an equal observation budget? Initial event: a red disk either makes sustained contact with a fixed blue disk during one bounded interaction opportunity or passes with a simulator-checked clearance. Ask: **“During its pass around the blue bumper, does the red puck touch it?”** This bounds the proposition to the designed pass without revealing its outcome or exact interval. Private ground truth defines the pass as 2.4–3.6 seconds. Do not expose that interval to a model or first-stage reviewer.

The positive trajectory contacts the bumper for at least 0.40 seconds by swept-circle geometry. The negative trajectory keeps at least 24 scene-coordinate units of surface clearance (1.5 puck radii; 48 output pixels). Both begin at the same position and follow identical paths outside the opportunity window; they finish at the same position. Camera, lighting, scene, duration, objects, render style, and frame clock are identical. Event-time trajectory and contact are the intended differences. The circular puck has no orientation cue. Potential path-shape/speed cues inside the opportunity remain an explicit human-review risk, not assumed absent.

This is a deterministic 2D kinematic case study, not a general physical-reasoning benchmark. Ground truth is generated from the analytic state trace sampled at 240 Hz and independently checked by signed circle separation with a 0.5 px contact tolerance. A contact callback/second engine is not involved; reviewer validation is still required to establish visual answerability.

## Conditions (frozen candidate definitions)

Source is 6 s at 30 fps, 180 RGB PNGs per history. Original indices and timestamps live only in `data/synthetic_physics/initial_pair/private/`. Model-visible frames use opaque sample directories and order-only filenames, with no labels, source indices, timestamps, event window, or ground truth. Use the same question in fresh independent contexts.

| Condition | Observation shown | Count | Intended status |
|---|---|---:|---|
| **E0** | Exact final frame (source index 179) | 1 | Insufficient; identical bytes across histories |
| **E1** | Eight pre-opportunity plus eight post-opportunity frames; source indices 6,12,18,24,30,36,42,48,132,138,144,150,156,162,168,174 | 16 | Insufficient, non-discriminative; intended identical bytes across histories |
| **E2** | Sixteen samples spanning the complete opportunity, indices 72,74,77,79,82,84,86,89,91,94,96,98,101,103,106,108 | 16 | Candidate discriminative evidence; same count, resolution, and presentation budget as E1 |
| **E3** | Chronological union of E1 and E2 | 32 | Candidate sufficient reference observations; not assumed sufficient until validated |

E0 is index 179 at 5.966667 seconds. E1 and E2 are equal-budget. Their frame indices deliberately differ in relevance, while the full source duration and question are held fixed. E2 spans the event-opportunity window. E3 is the candidate model evidence set; the complete 180-frame source is separate and reserved for human validation. Neither the model nor first-stage reviewers receive condition names. E3-source refers only to human source review; E3-model refers to the 32 sampled images.

## Shortcut, ambiguity, and negative-evidence controls

- The no-contact answer is grounded in observing the whole bounded interaction opportunity and a visible clearance, not in failure to notice contact in a few sparse samples. E2 sufficiency for **both** histories must be confirmed by each independent reviewer.
- Histories have byte-identical E0/E1 images and exactly matched initial/final positions. Technical tests compare those hashes and simulator states.
- Same fixed camera, background, objects, colors, geometry, illumination, duration, and renderer; no text, audio, shadows, labels, condition names, or animated lighting.
- Strip condition/history answers, timestamps, frame indices, pair identifiers, generation seed, critical interval, simulator trace, and ground-truth annotations from reviewer/model materials. Opaque IDs have no semantic labels. Randomize sample presentation separately for each reviewer and model requests.
- Reviewer assesses whether path curvature, apparent speed, occlusion, ordering, edge proximity, rendering artifacts, or any other cue could answer the question without the physical contact/clearance evidence. The event trajectories are necessarily different, so shortcuts cannot be ruled out by code alone.
- Do not use model outputs to adjudicate pair eligibility. If either reviewer finds E0/E1 answerable, E2 insufficient, or a shortcut, this single pair fails the core design. No automatic substitute.

## Independent validation and gates

Two external reviewers work independently. They first inspect a shuffled, neutral packet of observations without answer key, event interval, or condition names, recording answer, sufficiency, confidence, visible evidence, and suspected shortcuts. Each locks/submits that first-stage form before receiving the full source timeline and source-review form. Only then do they identify event timing, judge shared initial/final states, assess E1/E2 budgets and coverage, and validate the negative clearance visually. The project researcher’s annotations are not independent reviews. Do not merge or unlock the key until both first-stage submissions are immutable.

Pair passes only if: (1) deterministic regeneration and all offline tests pass; (2) positive geometry meets the dwell threshold and negative minimum clearance meets 24 scene units; (3) initial, final, E0, and E1 match exactly between histories; (4) E1/E2 each contain 16 frames and E2 covers the complete opportunity; (5) rendered frames are visually inspected for camera bounds, object visibility, and clipping; (6) both reviewers independently judge E0/E1 insufficient, E2/E3 sufficient for both histories, correctly distinguish both histories, and report no unresolved shortcut; and (7) source review confirms event localization and matched scene/state. Any disagreement is a fail-to-validate result, not grounds to change thresholds after seeing responses.

## Analysis plan retained for later authorized model evaluation

RQ1: abstention and unsupported answers in human-validated insufficient conditions (E0/E1). RQ2: paired E2–E1 change under equal frame budget. RQ3: accuracy recovery from E0/E1 to E2/E3. Primary unit is the pair/history contrast, not frames or repeated prompts. Report this first pair as a case study; no inferential population claim. RQ4 sequential E1→E2 answer revision is optional and deferred until independent-condition RQ1–RQ3 are complete. Track unsupported answer, unnecessary abstention, evidence-grounding, pair consistency, evidence recovery, and categorized failures separately.

## Day 1 artifacts and limits

Generator: `src/synthetic_pilot/generate.py`. Outputs: private full-resolution PNG timelines, source/input manifests and hashes, 240 Hz geometry trace, private key, and label-stripped opaque E0–E3 PNG inputs under `data/synthetic_physics/initial_pair/`. The generated assets are candidates, not validated observations. There is no MP4 source and no model inference. Independent external review is the remaining scientific blocker.
