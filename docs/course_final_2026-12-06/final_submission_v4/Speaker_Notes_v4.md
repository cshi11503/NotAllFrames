# Speaker Notes — Final Course Presentation v4


## Slide 1 — Title

This is a course-scale exploratory study of evidence sufficiency in a controlled synthetic contact task. The main result compares a VLM with a simple RGB distance rule. It is not an RSS submission and makes no novelty claim.


## Slide 2 — Motivation

More frames can add observations without showing the event needed to answer. We compare evidence sets with equal frame counts and report a correct binary guess separately from an answer supported by the visible evidence.


## Slide 3 — Controlled task

The expanded dataset contains 19 pairs. Each pair has a contact history and a near-miss history with opposite simulator labels and the same question. E0 and E1 images are identical across the pair. E1 and E2 both have 16 frames; E3 is their combined 32-frame reference, not the full source video.


## Slide 4 — Primary evidence sufficiency

Across E0 and E1, the VLM answered No on all 76 requests: zero correct abstentions and 76 unsupported binary answers. It had 38/38 correct E2 answers. PIS was zero because PIS requires abstention on both E1 histories as well as correct E2 answers.


## Slide 5 — Direct VLM versus RGB classifier

The offline classifier uses visible RGB frames and an 8-pixel minimum-gap threshold. On E0/E1, it also says No for all 38 histories, giving zero abstentions and 38 unsupported binary answers each condition. The 19/38 raw label matches are a balanced-label artifact, not sufficiency. Both methods are 38/38 on E2. Under E3 the VLM has 13/38 correct, while the rule has 38/38. The 8-pixel threshold was not independently calibrated and is not a physical contact certificate.


## Slide 6 — Regression and monotonicity

In independent requests, VLM E2 was 38/38 correct, while E3 had 13 correct, 16 valid wrong, and nine invalid responses. Matched across histories, there are 16 E2-correct/E3-wrong transitions and 13 persistent-correct outcomes. The RGB threshold rule returns the same labels under E2 and E3 because E3 contains the E2 observations and its statistic is the minimum observed gap. Adding items to a set cannot increase that minimum, so a thresholded Yes cannot flip to No between the conditions. This does not guarantee accuracy or demonstrate learned physical reasoning.


## Slide 7 — Diagnostic study

The 48-request diagnostic used four parameter-selected pairs and six conditions. All 35 parser-valid responses were No; 13 were parser-invalid. Five invalid raw strings included No, while eight had no extractable answer. Event First and Event Last had equal accuracy but different parser validity. These interventions do not establish attention dilution, recency bias, or a physical-reasoning-specific mechanism. Note that every 32-frame variant got 0/4 contact histories right, which motivated the Dense32 follow-up on the next slide.


## Slide 8 — Dense32 follow-up

E3 changed two things at once: it doubled the frame count and added off-event frames. Dense32 separates them. It keeps the same 16 E2 frames and adds 16 frames rendered between them, so every frame is inside the event; contact inputs show contact in 18–20 of 32 frames instead of 8–10 of 16. The result matched E3: 0/19 contact histories correct, down from 19/19 under E2. All 26 valid answers were No with the same 0.9 confidence, and all 12 invalid outputs also began with No. In the frame strip, the grey frames alone get Yes; adding the orange frames, which show even more contact, gets No. So off-event content is not what breaks the model; the failure goes with the larger input. We cannot yet say whether image count or token length matters, because both double together, and we make no mechanism claim.


## Slide 9 — Frozen sampling comparison

The 114-request comparison is complete: 38 Uniform, 38 seeded Random, and 38 Motion-based outputs; the 38 Oracle E2 outputs were reused from the primary run. All new outputs were valid. Accuracy was 21/38 for Uniform and Random, 29/38 for Motion, and 38/38 for the privileged Oracle reference. All methods used 16 VLM frames, but Motion inspected the full 180-frame source clip to compute image differences. Its event-window coverage was high, but it included fewer positive contact histories with an exact contact frame than Uniform. The results are descriptive on 19 pairs and do not show that event-window coverage caused the accuracy difference. Observed workspace metering rose $4.32, with zero billed after credits; Modal did not enforce a per-run hard cap.


## Slide 10 — HOT3D feasibility

The real-video candidate clip-001853 is STOP for this pilot. We lack the object mesh, calibrated geometry error bounds, verified contact timing, and independent answerability evidence. We did not run VLM inference on this clip. It is qualitative motivation only. The displayed RGB sequence imagery is from HOT3D-Clips clip-001853 and is credited under CC BY-SA 4.0 in the slide and `THIRD_PARTY_ATTRIBUTION_v4.md`.


## Slide 11 — Geometry-guided sampling

This offline selector uses RGB-derived object tracks and scans all 180 frames before choosing 16. It covered 31.0 percent of contact frames versus 8.9 percent for uniform, and captured near-miss closest approach in 15/15 histories versus 8/15 uniform. The tracker had no misses in this controlled renderer. These measurements do not establish VLM gains or real-world tracking.


## Slide 12 — Sampling and verifier comparison

Motion and minimum-distance sampling have higher positive contact-frame coverage than geometry-guided: 37.7 and 72.9 percent, compared with 31.0 percent. The simple proximity classifier is strong on the inspected slice but does not abstain; the 8-pixel threshold is uncalibrated. The fixed 300-pixel-per-second physical verifier bound was exceeded for every history, so it produced zero certificates. Unresolved does not mean ambiguity.


## Slide 13 — Geometry Pilot v2

This is a separate 24-request representation pilot on four pairs that had already been examined. The full-denominator results are 8/8 visual-only, 0/8 geometry-only, and 4/8 RGB plus geometry. Eight responses were invalid under the frozen parser; each hit the 128-token limit and included Insufficient Evidence in incomplete JSON. The adapter did not record the termination reason. We keep those outputs invalid. Because visual-only was at ceiling and no condition-specific answerability labels exist, this is not evidence that geometry harms reasoning and cannot support evidence-sufficiency metrics.


## Slide 14 — Physical Identifiability Audit

The eight analytic cases show the difference between physical ambiguity and an incomplete verifier. Four cases have validated opposing histories, which establish ambiguity for those particular witnesses. Three cases have negative path-length or coverage analyses under frozen assumptions; one has a positive observed-contact certificate. The original verifier remained unresolved on A3 and A6, even though stronger case-specific checks support a negative answer. The separate visual-verifier speed bound of 300 pixels per second failed on all 38 histories, so its zero certificates do not establish ambiguity. The five-state verifier is proposed future work, not an implemented contribution.


## Slide 15 — Conclusion (v4)

The project has three bounded contributions: a paired-history benchmark; empirical analysis of evidence insufficiency, sampling, and independent-condition regression, including Dense32; and exploratory geometry and identifiability analyses. Dense32 ties the E3 regression to the larger 32-frame input rather than off-event content, but we do not claim a validated novel verifier, independent generalization, or an internal mechanism for the regression. Reiterate that the original human-review status remains NO-PASS.


## Course-scope amendment

The researcher clarified that this is the separate Final Course Project, not A3. The A3 multi-task policy-transfer requirement is not part of this project scope. The legacy human-review decision remains NO-PASS, and the later automated-validation amendment did not reverse it. The 19-pair expansion has no independent human validation, and trajectory shortcuts remain unresolved. The individual contribution statement is included with the final package.


