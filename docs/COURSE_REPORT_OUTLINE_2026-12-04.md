# Report Outline — When Seeing Is Not Knowing

**Empirical model results are pending.** Do not fill the results or conclusion sections with mock outputs or development-only physics results.

1. **Abstract** — pending scientific validation and authorized VLM evaluation.
2. **Introduction** — motivation; physical identifiability; RQ1 ambiguity recognition, RQ2 equal-budget evidence discrimination, RQ3 recovery, optional RQ4 sequential revision. Frame the target as discriminative evidence value, not frame quantity.
3. **Related work** — concise evidence-conditioned video QA, temporal/physical reasoning, abstention and evidence acquisition. Note confirmed overlap and unresolved distinctions; no novelty claim.
4. **Methods**
   - One deterministic 2D contact/near-miss pair and question.
   - Frozen evidence conditions E0=1, E1=16, E2=16, E3=32 frames; E1/E2 equal budget.
   - Human validation and shortcut/negative-evidence gates.
   - Frozen model: Qwen2.5-VL-7B-Instruct, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`; Modal L40S, BF16-compatible deployed adapter, pinned dependencies, frozen prompt and preprocessing. Infrastructure smoke checks are complete; course inference is pending both review stages, eligibility PASS, and separate execution authorization.
   - Independent E0–E3 evaluation; optional sequential E1→E2 kept separate.
   - Metrics: abstention, unsupported answer, sufficient-evidence accuracy, recovery, paired consistency, PIS, invalid/missing coverage.
5. **Validation and sample flow** — reviewer counts, staged lock hashes, eligibility outcome, technical checks. Currently pending: no independent review returns have been received; Stage 2 remains withheld.
6. **Results**
   - RQ1: E0/E1 ambiguity behavior. Pending.
   - RQ2: equal-budget E1/E2 comparison and PIS. Pending.
   - RQ3: E2/E3 sufficient-condition accuracy and recovery. Pending.
   - RQ4: sequential revision, or “not run.” Pending.
   - Failure taxonomy and qualitative examples from actual authorized outputs only. Pending.
7. **Discussion** — interpret the one-pair result as a case study; separate model behavior from physical-verifier development; discuss embodied AI and robotics implications as hypotheses.
8. **Limitations** — one synthetic pair, reviewer dependence, no broad physical/generalization claim, no transfer claim, and distinction between finite constructed identifiability and global physical identifiability.
9. **Future conceptual framework** — DEAR as future work, not implemented/evaluated; no novelty claim.
10. **Engineering note** — the unrelated 32-frame synthetic smoke test returned an incorrect answer despite verified input ordering. Report only as an infrastructure/model-smoke observation; exclude it from benchmark evidence and scientific conclusions.
11. **Reproducibility and conclusion** — hashes, checkpoint/software, exact denominators, exclusions, command, and conclusion. Pending.
