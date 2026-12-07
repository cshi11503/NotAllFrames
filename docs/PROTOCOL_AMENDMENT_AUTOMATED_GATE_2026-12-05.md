# Protocol Amendment — Automated Validation Gate for the Course Project

**Adopted:** 2026-12-05, by explicit project-lead authorization.  
**Scope:** exploratory VLM evaluation of the existing deterministic, one-pair synthetic contact/near-miss pilot only.

## Change

For this course-project run, a passing independent human-review eligibility decision is no longer a mandatory prerequisite. The pre-existing human-review NO-PASS decision remains unchanged and is not converted into a PASS. The four submitted Stage 1/Stage 2 sheets and their SHA-256 records remain immutable supplementary evidence.

The replacement prerequisite is a separate simulator-grounded automated validation record. It must pass the deterministic label/geometry, endpoint, evidence-budget, frame-coverage, rendering, integrity, input-order, and label-stripping checks defined by `src/synthetic_pilot/validate_automated_eligibility.py`. Any failed automated check blocks the exploratory run. Properties automation cannot establish must remain explicit in the record.

## Specific preserved human-review concern

R1 Stage 1 marked the E2 comparison (`T1-3BD9A6`) as having possible shortcut leakage and the E1 comparison (`T2-3DAF6F`) as uncertain, while both reason cells say “无”. R1 Stage 2 later reported no shortcut; R2 reported no shortcut. These responses and the original NO-PASS judgment remain preserved. The automated audit checks E1 byte identity and confines E2 pixel differences to the moving puck region. It cannot establish human answerability or decide whether a viewer may use event-window trajectory shape as an unintended semantic cue.

## Run authorization and scope

After the automated gate passes, the project lead authorizes exactly the frozen one-pair, eight-request independent E0–E3 Modal evaluation using the existing Qwen2.5-VL-7B-Instruct pinned revision, BF16 deployment, prompts, parser, and frame manifest. No prompt tuning, observation changes, expansion, hosted alternative, or extra requests are authorized. The run must use a fresh output directory and stay within the previously approved per-run $5 planning limit; this is a monitored budget, not a Modal-enforced account cap.

## Interpretation

Results are an exploratory synthetic pilot, not a fully human-validated benchmark and not evidence of generalization beyond this constructed pair. Report automated checks, unresolved human-review concerns, raw outputs, exact denominators, and all invalid/missing responses. Do not call the old human gate passed.
