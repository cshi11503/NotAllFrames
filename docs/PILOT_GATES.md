# Initial two-pair existing-dataset pilot gates

**Active amendment:** Amendment 001 removes the two-external-reviewer requirement at the project lead’s explicit direction. The researcher’s assessments are single-rater, non-blinded evidence and do not count as independent validation. See [`amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md`](amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md). The pre-amendment gate file is preserved in [`archive/PILOT_GATES_PRE_AMENDMENT.md`](archive/PILOT_GATES_PRE_AMENDMENT.md).

## Frozen scope

The exact two MVP-PT pairs and four acquired source clips remain frozen. No replacement, expansion, label changes, or research-question redesign. Passing these gates would not itself authorize inference.

## Active eligibility gates

1. **Integrity and provenance:** preserve originals; record source identity privately, hashes, decode metadata, frame rates, durations, dimensions, frame indices, timestamps, and transforms.
2. **Pair and history labels:** verify the same frozen question and opposing answers against the source annotations and full-source histories; record event intervals and the full opportunity period for negative answers.
3. **E0:** researcher judges final-frame observations insufficient and identifies no unresolved answer shortcut.
4. **E1:** researcher judges the equal-budget selected observations insufficient to distinguish/support the opposing answers, with no unresolved shortcut.
5. **E2:** researcher can recover both correct answers from the same number of frames as E1, based on the relevant physical evidence and without shortcut leakage. If evidence cannot fit the fixed budget, the pair fails this comparison.
6. **E3-source/E3-model:** E3-source checks the full history. Assess each E3-model budget separately; it is eligible only if the researcher marks it sufficient and shortcut-free.
7. **Leakage:** strip labels, source IDs, filenames, condition names, sampling policy, annotation intervals, and metadata. A `yes` or `uncertain` shortcut finding blocks that condition until resolved under a preregistered rule; do not override it after seeing outcomes.
8. **Single-researcher record:** retain the researcher’s completed response sheet and timestamp/hash. Mark every decision as a single-researcher assessment. No external reviewer is required under Amendment 001; no independent-validation claim may be made.
9. **Offline technical checks:** validate label stripping, evidence generation, equal-budget comparisons, and metric implementation before inference.

Any failed or uncertain applicable gate blocks that pair/condition. Keep both pairs blocked until all relevant conditions pass and the user separately authorizes inference. No model downloads, GPU allocation, hosted requests, or inference are currently authorized.
