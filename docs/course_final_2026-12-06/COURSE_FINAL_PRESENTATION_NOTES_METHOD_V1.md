# Speaker Notes — Not All Frames Matter

## 1. Title

This is a course-scale exploratory study of whether a video-language model distinguishes evidence quantity from evidence value in a controlled synthetic contact task. It is not an RSS submission and makes no novelty claim.

## 2. Motivation

The question is not simply whether more frames help. Frames can add scene content without revealing a short event. We compare equal-budget non-event and event-centered observations and keep evidence-aware behavior separate from lucky correctness.

## 3. Controlled task

There are 19 new physical-history pairs. Each has a contact and a near-miss history with opposite simulator-derived answers. E0/E1 across the two histories are byte-identical under the frozen construction. Automated checks passed, but the expanded set had no independent human review. The legacy human-review NO-PASS remains in the record.

## 4. Evidence conditions and primary results

E0 is one final frame, E1 is 16 event-excluding frames, E2 is 16 event-focused frames, and E3 is the 32-frame E1+E2 reference. E1/E2 have the same frame budget. Under E0/E1, all 76 outputs were unsupported “No” answers: no abstentions. Under E2, all 38 histories were correct. PIS was 0/19 because the model never abstained under E1.

## 5. E3 regression

E3 had 29 valid outputs: 13 correct and 16 incorrect; nine were parser-invalid. Among matched histories, 16 went from correct E2 answers to incorrect E3 answers, 13 remained correct, and nine E3 outputs were invalid. E2 and E3 were separate requests, not sequential updating. The pattern is real for this run; the cause is not known.

## 6. Diagnostic conditions

The 48-request diagnostic used four selected pairs and six conditions. All 35 parser-valid outputs were “No.” Thirteen were invalid. Five invalid raw responses contained an explicit No; eight had no extractable answer. Event First and Event Last both scored 4/8, but parser validity was 6/8 versus 8/8. Reverse-question conditions change the target proposition. The interventions are too small and confounded to establish a mechanism. Do not describe the pattern as attention dilution, recency bias, or a general physical reasoning deficit.

## 7. Limits

The main study is 19 pairs from one deterministic 2D construction and one model. It does not establish generalization or statistical significance. Human answerability and all trajectory shortcuts were not verified. The original one-pair reviewer NO-PASS was not overturned by the later automated-gate amendment. The 114 sampling model requests remain pending; offline coverage is not model performance.

## 8. HOT3D feasibility screen

The separate screen inspected only five already acquired Aria clip archives. The strongest visual candidate is an eraser interaction in clip-001853: the hand is already holding the object at frame zero; the visible release transition is approximately frames 45–53. Hand poses and a UmeTrack hand shape are present, but the target object mesh is not in the clip archive, so no hand-object surface-distance trace or verified contact label is available. E0/E1 show the object resting later, and E1 shows contact with a different object. Those observations do not establish whether target contact occurred earlier. A careful answer would likely be insufficient evidence, but answerability was not independently validated. The real-video model pilot is stopped; this clip is qualitative motivation only.

## 9. Offline RGB tracking and frame selection

After freezing the model experiments, we implemented a deterministic color-based tracker and geometry-guided 16-frame selector. It processes full RGB clips but does not access labels, hidden trajectories, event intervals, E2 indices, or previous model responses. Tracking had no failures across 6,840 synthetic frames; mean center error was 0.87 pixels and mean estimated surface-gap error was 0.429 pixels against simulator geometry used only after tracking. These results rely on a controlled red/blue disk renderer and do not establish general-purpose visual tracking.

On P005–P019, geometry-guided sampling covered 31.0% of contact frames versus 8.9% for uniform and captured the near-miss closest approach within two frames for 15/15 histories versus 8/15 for uniform. It did not dominate motion, minimum-distance, or oracle event-aware sampling on contact-frame coverage. It selected fewer tightly clustered frames than motion/minimum-distance, but more than uniform. This is a tradeoff across metrics, not an overall win.

## 10. RGB classifier and physical verifier

A simple threshold on the minimum selected-frame RGB surface gap classified all 30 histories correctly for geometry-guided, uniform, motion, minimum-distance, and oracle samplers; this is a tolerance-based proximity rule, not exact contact. It means we cannot claim the VLM adds value on this slice. The existing verifier produced no certificates: its fixed 300 pixels/second relative-speed assumption was exceeded by all 38 histories in post-hoc evaluation. Verifier support therefore remains unresolved and cannot be presented as successful validation.

## 11. Close

The strongest VLM result remains the separation between answer correctness and evidence-aware behavior: event-centered E2 produced correct answers, while E0/E1 elicited unsupported binary answers. Adding frames in E3 coincided with substantial regression. The offline method adds evidence that simple image geometry can select useful observations relative to uniform sampling, but does not establish a VLM gain or sound contact certificate. Keep the conclusion narrow, retain invalid outputs, and present all unresolved validation concerns.
