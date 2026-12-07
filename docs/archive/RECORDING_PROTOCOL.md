# Phase 1 Recording Protocol: 10 Paired Physical Histories

**ARCHIVED ALTERNATIVE — NOT THE ACTIVE PILOT.** This ten-pair manual recording plan is preserved for reference. The active proposal uses two existing-dataset pairs; see [`../REVISED_PILOT_PLAN.md`](../REVISED_PILOT_PLAN.md). Matched final frames do not establish ambiguity: E0 and E1 answerability must be reviewed directly.

## General procedure

Record 10 pairs (20 videos), two pairs per category. Use a fixed tripod camera, fixed lighting/background, same object and apparatus within pair, and a visible spatial reference/grid. Record one continuous take per history at 30 fps or higher. Choose a duration within 6–12 seconds and match total duration and hold durations exactly within each pair; place the event at approximately the same time. Avoid cuts, camera movement, spoken labels, visible clocks, audio cues, and distinctive clothing/hand cues; strip audio from model inputs. Reposition and reset between takes; randomize A/B recording order. Use neutral opaque file IDs assigned after recording. Preserve original files read-only and record hashes, dimensions, fps, duration, and capture date outside model prompts.

Use the same object, start pose, apparatus and final pose within each pair. Keep the manipulated event in the middle third when possible. Camera should make the event legible without revealing trial identity through shadows/reflections. Do not stage a fake “failure” that differs in unrelated hand motion. The event manipulation must be the only intended causal difference.

## Pair specifications

All questions are asked separately of each video. `yes`/`no` labels are opposite within a pair. Final-state constraints are targets to validate, not presumed evidence of ambiguity.

| Pair | Category | Question; A / B answers | Initial and final state | Critical event interval and action | Shortcut risks | Sufficiency checks |
|---|---|---|---|---|---|---|
| L01 | Lifting | “Was the object lifted clear of the surface at any point?” yes / no | Same small block starts and ends at marked table location/orientation; A lifts and returns; B remains on table. | Mid-clip separation through return; B approaches but never separates. | Hand occlusion, shadow mistaken for gap, hand height cue, residual pose error. | E2 shows gap plus return; E1 excludes lift interval. E0 final-frame match is checked, not presumed ambiguous. |
| L02 | Lifting | “Was the object lifted and then set back down?” yes / no | Same object starts on marked spot; both end at same spot/orientation. | A lifts clear, pauses, returns; B hand hovers/touches without lift. | Tiny vertical motion, hand trajectory, frame blur. | E2 spans separation and return; E1 lacks all separation evidence. Confirm full video supports A and B labels. |
| C01 | Contact | “Did the fingertip touch the sponge during the trial?” yes / no | Same secured sponge, same initial pose; both clips end with the same sponge and hand positions. | A fingertip visibly touches and lightly dents the sponge; B stops with a visible gap. | Fingertip occlusion, unclear dent/gap, hand path, shadow, accidental sponge movement. | Side view must show contact/dent vs gap; E1 excludes the matched contact/near-miss interval and still requires blinded insufficiency review. |
| C02 | Contact | “Did the hand touch the object during the trial?” yes / no | Same hand/object start and same final object pose. | A fingertip visibly contacts; B stops just short. | Contact hidden behind object; fingertip distance; skin/object color. | E2 has clear visible contact boundary; E1 excludes interval. Blinded reviewers must agree endpoint alone is not a reliable clue. |
| D01 | Displacement | “Was the object moved from its marked starting position?” yes / no | A returns object to start before final hold; B never moves it. Same initial/final pose. | A translate to marked destination and return; B remain at start. | Residual pose error, table markings, hand path, motion blur. | E2 captures departure or intermediate position; E1 only includes initial/final holds and is not automatically ambiguous—review explicitly. |
| D02 | Displacement | “Was the object displaced to the right during the interaction?” yes / no | A moves right then returns; B stays fixed; same final pose. | A reaches a clearly marked temporary position to right; B no displacement. | Mark visibility, parallax, finger position, tiny final offset. | E2 includes object relative to fixed grid at displaced position; E1 excludes interval and has matched endpoints. |
| N01 | Containment | “Was the object placed fully inside the container at any point?” yes / no | A puts object inside then removes it; B keeps it beside container; both end object beside container, container empty. | A object crosses rim and is visibly inside; B never crosses rim. | Container occlusion/depth, container shadow, endpoint object placement. | Use transparent-sided container or high camera angle; E2 shows object inside beyond rim; E1 excludes insertion interval. |
| N02 | Containment | “Was the object inside the container when its lid was closed?” yes / no | Same object starts and ends beside the same open container; both end with lid open and container empty. | A insert object, close lid, reopen and remove; B leave object outside, close/reopen the empty container. | Lid motion can reveal trial type; object may be occluded; hand/object placement and duration may leak answer. | E2 must show object inside at the instant the lid closes; E1 excludes that overlap interval. Reviewers check whether lid timing or hand pose alone leaks the answer. |
| R01 | Rotation | “Was the object rotated by at least a quarter turn?” yes / no | Asymmetric block with visible face marker; A rotates 90° then restores; B does not rotate; both same final orientation. | Rotation onset through intermediate orientation and restoration. | Symmetric object, marker visibility, in-plane translation, hand occlusion. | E2 shows marker orientation change; E1 excludes changed orientations. Use asymmetric marker and fixed camera. |
| R02 | Rotation | “Was the object turned over so its marked face pointed down?” yes / no | Same asymmetric object begins marked face up; A flips then restores; B stays face up; same final pose. | A face inversion while occluded only if full continuous motion and reappearance verify; prefer clear visible flip. | Hand concealment, object symmetry, marker occlusion, appearance shortcut. | E2 contains before/during/after face orientation evidence; E1 excludes the flip. Human reviewers verify event is visually decidable in E2. |

## Exact evidence conditions

Keep the original E3-source file immutable. Every derived condition has a manifest entry with the neutral source-video ID, SHA-256, source frame index, source timestamp, input order, question, and private answerability label.

- **E0 — final frame:** exactly the last decoded source frame. One image, one independent request. The question and frame alone go to the reviewer/model. E0 is labeled insufficient only if blinded reviewers find no shortcut and cannot resolve the history.
- **E1 — decisive interval excluded:** a chronological set of `k` frames selected outside the annotated decisive interval. It may include initial/final context only if it passes the same blinded ambiguity check. E1 is a controlled omission condition, not a claim about natural sampling.
- **E2 — decisive evidence present:** a chronological set of `k` frames that includes the annotated decisive visual event and enough context for two reviewers to judge the answer supported. `k` must equal E1's frame count for the same video whenever possible; resolution and preprocessing also match. E2 is evaluated independently in a fresh session and, optionally, used as the recovery batch in a separate E1→E2 session.
- **E3-source — full original:** complete, untrimmed, original-resolution video at source frame rate. Human reviewers use it to verify event labels, frame intervals, and whether E3-model candidates preserve enough evidence. E3-source is never sent to the model.
- **E3-model — bounded representation:** derived from E3-source at exactly 8, 16, 32, or 64 chronological frames. Produce uniform and evidence-preserving candidates. Two reviewers must independently judge each candidate sufficient before it is eligible for model evaluation. The evidence-preserving selector is an oracle diagnostic because it uses human event annotations; the uniform selector is the non-oracle baseline. Report the two policies separately.

The E0/E1/E2 comparisons use fresh independent requests for condition accuracy. E1→E2 sequential revision uses one session: first E1, then a separate batch of E2 frames. Do not count this session as an independent E2 evaluation. See `EXPERIMENT_PROTOCOL.md` for mode-specific metrics.

## Per-video capture checklist

1. Confirm pair-specific initial pose and camera framing using a setup checklist.
2. Start recording; hold initial state for 1 second.
3. Perform the scripted history once at natural, controlled speed; do not repeat within clip.
4. Hold final state for 1 second.
5. Verify technical quality only (focus, dropped frames, framing); do not selectively redo based on model response.
6. Record event start/end frame indices and timestamp, actual fps, object pose notes, deviations and file SHA-256.

## Shortcut and ambiguity review

Review each pair with filenames, timestamps, and A/B labels hidden. First review final frames only; then E1 frames only; then E2; finally full videos. Ask reviewers to predict the history and rate answerability (sufficient / insufficient / uncertain) with rationale. E0/E1 remain insufficient only if reviewers cannot reliably discriminate histories using the provided observations and question. Check object pose, hand pose, lighting, shadows, compression artifacts, duration, frame ordering, container contents, and visible trial marks for leakage. A matched final state is a control, not proof of observational aliasing. Flag or reject a pair if E0 or E1 reveals the answer through an incidental cue.

For E3-model, reviewers see candidate frame sequences at each budget with no policy or budget name, no event interval, and no answer label. Reject any candidate that omits evidence needed for the question. Keep reviewer packets separate from model request files.

## Data safeguards

Use consented adult participants if hands/body are recorded; do not capture faces or personal material. Keep participant key separate from video IDs. Raw video remains local and excluded from version control. Store event labels in a separate annotation file never supplied to the VLM.
