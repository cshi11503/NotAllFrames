# When Seeing Is Not Knowing: Physical Identifiability in Video-Language Models

**Project subtitle:** Seeing Enough: Evidence Sufficiency and Recovery in Embodied Video Reasoning

**Course scope:** four days. **Current phase:** Day 1 only. **Inference:** not authorized.

## Research questions

- **RQ1 — Recognition of observational ambiguity:** Does a VLM abstain when its observations are compatible with opposing constructed physical histories?
- **RQ2 — Sensitivity to discriminative observations:** Under the frozen equal 16-frame budget, does E2 change judgments more appropriately than non-discriminative E1?
- **RQ3 — Recovery when histories become distinguishable:** Does performance recover when reviewers validate the observations as sufficient to distinguish the histories?
- **RQ4 — Sequential belief revision (optional):** In a separate sequential test, does the model revise appropriately from E1 to E2? Do this only after independent-condition RQ1–RQ3 are complete.

Physical identifiability is defined relative to a finite constructed set of histories and the model-visible observations: an answer is ambiguous when observationally equivalent histories imply opposite answers. This pilot tests that property only for its frozen contact/near-miss pair; it makes no claim about global physical identifiability. The central contrast concerns the **discriminative value** of new observations, not their quantity. The initial case remains one deterministic synthetic contact event and one matched opposite-history pair. Expansion to at most five pairs requires passing the frozen scientific and technical gates. A small result is a proof-of-concept/case study, not a broad population estimate.

The forced-choice accuracy ceiling is 50% for balanced opposite labels when both histories induce identical model-visible observation distributions, under equal priors and no side-channel leakage. This statement excludes abstention and does not apply if prompts, filenames, metadata, or other inputs reveal the history.

## Preserved research components

The project retains the evidence-controlled framework, equal-budget E1/E2 comparison, empirical evaluation, failure taxonomy and qualitative analysis, and discussion of embodied AI, active perception, and robotics implications. PIS requires both histories to abstain at E1 and both to answer correctly at E2. DEAR (Discriminative Evidence Acquisition and Revision) is repositioned as a proposed future identifiability-aware active-perception framework over competing physical hypotheses and minimal discriminative observations; no implementation, training, or algorithmic novelty claim is in scope.

## Four-day schedule and authorization gates

1. **Day 1 — Build and independently validate evidence conditions.** Generate deterministic source histories and E0–E3 sets; run offline technical checks; obtain two genuine independent blinded reviews. Day 1 scientific validation remains pending until both reviewers complete and lock their own judgments.
2. **Day 2 — Freeze and evaluate.** Freeze code, pair, evidence indices, prompts, and manifest only after Day 1 passes. Model evaluation requires separate explicit authorization. One pretrained VLM only; no weight download, GPU, or hosted execution before that approval.
3. **Day 3 — Analyze.** Reuse independent-condition responses for RQ1–RQ3; report pair-level results and uncertainty limits; create figures and qualitative failure taxonomy. Run sequential E1→E2 only if core evaluation is complete and time permits.
4. **Day 4 — Communicate.** Finalize the report and presentation, including validity limits and the conceptual DEAR discussion.

If human or technical validation fails, report a feasibility result and do not interpret invalid model outputs as evidence.

## Current status

Day 1 generated one contact/near-miss pair as lossless PNG timelines and E0–E3 candidate inputs. The offline infrastructure sprint now passes 36 tests, including simulator geometry, frozen evidence budgets, label stripping, reviewer gates, metrics, and mock reporting. The researcher inspected the E2 contact sheets for layout/clipping; this is not independent scientific validation. Two independent human reviewers have not yet reviewed the materials. No model call, weight download, GPU allocation, video dataset acquisition, or hosted API call has occurred. The archived MVP track is preserved and untouched.
