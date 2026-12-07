# Researcher handoff: frozen two-pair MVP pilot

**Active amendment:** the project lead has removed the two-external-reviewer requirement. The completed response sheet is retained as a single-researcher assessment only; it is not blind or independent validation. See [`Amendment 001`](amendments/AMENDMENT-001_SOLO_RESEARCHER_REVIEW.md). The earlier handoff is preserved at [`MVP_RESEARCHER_HANDOFF_PRE_AMENDMENT.md`](archive/MVP_RESEARCHER_HANDOFF_PRE_AMENDMENT.md).

## Current status

The dataset work is already done for this pilot: four frozen MVP source clips and their generated observations are in the project. No new dataset search or manual processing of source bytes is needed.

The researcher’s ten-row observation-only sheet is stored at `data/annotations/private/researcher_review_response_2026-12-03.csv` (SHA-256: `d93a5c23acb585c5770959ca8ff0243dcb0b7475a9fe2ed88c5062e704b03b59`). It records E0 and E3-model frame-candidate judgments; initial/final state entries say “not applicable (still images)” and do not assess full-source matching.

- **Pair A:** E0 and 8-frame candidates are marked insufficient; shortcut leakage is uncertain. The 16/32/64-frame candidates are marked as shortcut leakage `yes`; sufficiency is uncertain at 16/32 and sufficient at 64. No condition clears the no-unresolved-shortcut gate.
- **Pair B:** E0 leakage is uncertain; 8/16/32/64-frame candidates are marked shortcut leakage `yes`. The negative side is insufficient or uncertain on the sparse observations. No condition clears the gates.

**Both pairs remain blocked for inference.** These are the researcher’s assessments, not independent reviewer results.

## Remaining work before an inference request

1. Assess the four full-source clips for actual event histories, event intervals, initial/final states, and complete opportunity coverage for negative answers. Record these as researcher annotations.
2. Create E1/E2 candidates with matched frame counts. The current observation packets do not contain E1/E2.
3. Apply the unchanged sufficiency, negative-evidence, and shortcut criteria. Any `yes` or `uncertain` shortcut finding blocks the affected condition unless resolved under a preregistered rule.
4. Complete the existing offline technical checks and freeze the eligible condition manifest, prompt, model/version, decoding settings, and analysis plan.
5. Obtain separate explicit authorization before any model inference. This handoff authorizes no inference, downloads, GPU, hosted API calls, or dataset expansion.

The original two-pair eligibility assessment remains in [`SCIENTIFIC_ELIGIBILITY_REVIEW.md`](SCIENTIFIC_ELIGIBILITY_REVIEW.md); the latest offline visual screen is [`MVP_OFFLINE_VISUAL_SCREEN_2026-12-03.md`](MVP_OFFLINE_VISUAL_SCREEN_2026-12-03.md); active gates are in [`PILOT_GATES.md`](PILOT_GATES.md). Reviewer packets remain preserved but are no longer required by the amended workflow.
