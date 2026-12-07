# Speaker Notes — Final Course Presentation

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

The 48-request diagnostic used four parameter-selected pairs and six conditions. All 35 parser-valid responses were No; 13 were parser-invalid. Five invalid raw strings included No, while eight had no extractable answer. Event First and Event Last had equal accuracy but different parser validity. These interventions do not establish attention dilution, recency bias, or a physical-reasoning-specific mechanism.

## Slide 8 — Frozen sampling comparison

The 114-request comparison is complete: 38 Uniform, 38 seeded Random, and 38 Motion-based outputs; the 38 Oracle E2 outputs were reused from the primary run. All new outputs were valid. Accuracy was 21/38 for Uniform and Random, 29/38 for Motion, and 38/38 for the privileged Oracle reference. All methods used 16 VLM frames, but Motion inspected the full 180-frame source clip to compute image differences. Its event-window coverage was high, but it included fewer positive contact histories with an exact contact frame than Uniform. The results are descriptive on 19 pairs and do not show that event-window coverage caused the accuracy difference. Observed workspace metering rose $4.32, with zero billed after credits; Modal did not enforce a per-run hard cap.

## Slide 9 — HOT3D feasibility

The real-video candidate clip-001853 is STOP for this pilot. We lack the object mesh, calibrated geometry error bounds, verified contact timing, and independent answerability evidence. We did not run VLM inference on this clip. It is qualitative motivation only.

## Slide 10 — Geometry-guided sampling

This offline selector uses RGB-derived object tracks and scans all 180 frames before choosing 16. It covered 31.0 percent of contact frames versus 8.9 percent for uniform, and captured near-miss closest approach in 15/15 histories versus 8/15 uniform. The tracker had no misses in this controlled renderer. These measurements do not establish VLM gains or real-world tracking.

## Slide 11 — Sampling and verifier comparison

Motion and minimum-distance sampling have higher positive contact-frame coverage than geometry-guided: 37.7 and 72.9 percent, compared with 31.0 percent. The simple proximity classifier is strong on the inspected slice but does not abstain; the 8-pixel threshold is uncalibrated. The fixed 300-pixel-per-second physical verifier bound was exceeded for every history, so it produced zero certificates. Unresolved does not mean ambiguity.

## Slide 12 — Conclusion

The direct model answers correctly under event-centered E2 but does not abstain under E0/E1. Across independent E2 and E3 conditions, VLM accuracy is lower under E3. In the additional equal-budget comparison, Motion-based sampling exceeded Uniform and Random accuracy on this cohort, while the reused event-aware E2 reference remained perfect. The RGB min-distance rule has perfect E2/E3 accuracy here but does not solve evidence insufficiency; its identical E2/E3 labels follow from the minimum aggregation rule. We cannot infer a causal mechanism or broad model behavior. The 60-request geometry-guided VLM comparison and 72-request geometry-grounded reasoning proposal remain pending and were not run.

## Course-scope amendment

The researcher clarified that this is the separate Final Course Project, not A3. The A3 multi-task policy-transfer requirement is not part of this project scope. The legacy human-review decision remains NO-PASS, and the later automated-validation amendment did not reverse it. The 19-pair expansion has no independent human validation, and trajectory shortcuts remain unresolved. The individual contribution statement is included with the final package.
