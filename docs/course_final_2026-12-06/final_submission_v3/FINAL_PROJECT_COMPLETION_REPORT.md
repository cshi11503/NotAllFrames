# Final Project Completion Report

## Course scope

Seeing Enough is the independent Final Course Project, not Assignment 3. The scope follows the student's supplied grading breakdown: proposal presentation (5%), one-page proposal (5%), final presentation (15%), and final report/paper (15%). A3 policy-learning and robot-run-video requirements are not applied. This package contains the completed final paper, presentation, speaking notes, contribution statement, code/data provenance, and reproducibility records. The exact Final Project Canvas rubric was not available in this workspace; this report makes no claim beyond the supplied requirements.

## What the study establishes

On the 19-pair synthetic contact/near-miss cohort, the VLM answered No for every E0 and E1 history: zero appropriate abstentions and 38 unsupported binary answers in each condition. It scored 38/38 in E2, but E2 was an independent condition and the strict Paired Identifiability Success score was 0/19. Under independent E3 requests, it scored 13/38 full-denominator (13/29 among valid outputs), with 16 valid wrong answers and nine invalid responses.

The completed 114-generation fixed-budget comparison found 21/38 accuracy for Uniform, 21/38 for seeded Random, and 29/38 for Motion-based sampling; 38 event-aware Oracle E2 outputs were reused from the primary evaluation. All 114 new responses were valid and none abstained. Motion's higher accuracy is descriptive for this cohort. Because Motion scanned all 180 source frames, selected visual content differed in multiple correlated ways, and event-window coverage did not track exact contact-frame inclusion, these results do not establish a causal sampling mechanism.

## What remains unsupported

The study does not establish human answerability for the expanded dataset, eliminate trajectory shortcuts, explain E3 regression, or show general VLM physical-reasoning failure. The RGB 8 px rule is an uncalibrated proximity threshold, not a contact certificate. The 300 px/s verifier assumption failed on all 38 histories and returned zero certificates; unresolved verifier status is not demonstrated ambiguity. The expanded dataset has no independent human validation. The legacy one-pair human-review NO-PASS and its shortcut flags remain unchanged.

The geometry-guided 60-request VLM comparison and 72-request geometry-grounded reasoning proposal remain unexecuted. HOT3D clip-001853 remains STOP for a real-video pilot. No model weights, datasets, physical event types, or VLM families were added for this final iteration.

## Execution and cost record

The authorized sampler comparison completed with 114/114 generations in 2,422.1 seconds on H200 using the pinned Qwen2.5-VL-7B-Instruct revision, BF16, original SDPA, and frozen prompts and preprocessing. Mean latency was 16.73/16.77/17.03 seconds for Uniform/Random/Motion; peak allocated/reserved GPU memory was 34.02/36.20 GiB. The workspace meter increased by $4.32; final billed cost was $0 after credits. The provider did not enforce a per-run hard cap, so the metering delta is reported as an observed workspace-level cost estimate rather than a guaranteed per-job charge. A separate pre-generation processor assertion failure is preserved; it produced no response and is not counted among the 114.

## Course submission readiness

**Ready as a complete exploratory Final Course Project package**, subject to the student checking any Canvas-specific submission mechanics and attaching the proposal presentation and one-page proposal if the course portal asks for them separately. The empirical narrative is bounded, all reported counts map to frozen request records, the PDF was rendered and visually inspected, and the 12-slide HTML deck was structurally checked with all local assets present. A live browser screenshot check of the HTML was unavailable because the computer-use browser host was down. An individual contribution statement is included. The project preserves the negative findings and human-review limitation rather than presenting them as solved.
