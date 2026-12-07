# Amendment 001 — Replace external independent review with researcher assessment

**Date:** 2026-12-03  
**Project:** Seeing Enough, frozen two-pair MVP-PT pilot  
**Status:** Adopted at the project lead’s explicit direction in this session.

## Scope of change

This amendment removes the requirement for two external independent blinded reviewers. The project lead’s completed observation-only response sheet is accepted as the researcher’s assessment record. It does **not** count as independent, blinded, or inter-rater validation. The organizer/researcher must not describe the result as reviewer agreement or claim visual leakage has been independently ruled out.

The original protocol, gates, handoff, packets, and completed response file are preserved. This amendment supersedes only the external-reviewer-count and independent-review requirements in the active MVP workflow. It does not change the frozen research question, candidate pairs, labels, evidence conditions, acceptance criteria, or model restrictions.

## Active assessment procedure

1. Preserve the researcher sheet unchanged, with its receipt/copy date and SHA-256 recorded. The project copy is `data/annotations/private/researcher_review_response_2026-12-03.csv`.
2. Treat the ten observation-only rows as researcher assessments of the currently supplied E0 and E3-model frame candidates. Do not infer condition identity from filenames; the private key may be used by the organizer only to summarize results.
3. To evaluate the full-source history gate, the researcher records source-video event intervals, answer support, and initial/final state comparisons separately from the observation-only sheet. These are researcher annotations, not blind review.
4. Preserve all existing pass/fail rules except the requirement for two independent reviewers. A `yes` or `uncertain` shortcut-leakage finding, an uncertain sufficiency judgment, missing coverage, or missing evidence condition leaves that condition blocked. Do not turn uncertainty into a pass.
5. Report individual pair and condition results. Label all judgments `single-researcher assessment`; do not make independent validation claims.

## Assessment of the submitted sheet

The sheet has ten completed rows (five conditions for each frozen pair). The initial/final-state fields contain “not applicable (still images)”; those are retained as submitted and mean that these comparisons were not assessed from full-source clips.

- **Pair A (MVP-PT-A):** E0 and the 8-frame candidate are marked insufficient, with shortcut leakage uncertain. The 16-, 32-, and 64-frame candidates are marked distinguishable and shortcut leakage yes. Sufficiency is uncertain at 16/32 and sufficient at 64. No condition clears the unchanged no-unresolved-shortcut gate. E1/E2 have not been assessed.
- **Pair B (MVP-PT-B):** E0 is marked insufficient with shortcut leakage uncertain. For 8–64-frame candidates, shortcut leakage is marked yes. The negative side is marked insufficient or uncertain; it is not established by the supplied sparse observations. No condition clears the unchanged gates. E1/E2 have not been assessed.

These are the researcher’s recorded judgments, not independent validation. They do not authorize inference.

## Remaining gates before any inference request

- Complete the full-source history and opportunity-interval annotations for both frozen pairs; verify the frozen question/answer mapping and whether negative answers have complete support.
- Prepare E1 and E2 candidates with equal frame counts and run the existing offline label-stripping, evidence-generation, and budget checks. The current packet contains E0 and E3-model candidates only.
- Apply the unchanged shortcut and sufficiency criteria. Any unresolved shortcut or uncertain/insufficient E2 condition remains blocked.
- Freeze the eligible pair/condition manifest, prompt, model/version, decoding settings, and analysis plan.
- Obtain separate explicit authorization before model inference. No inference, weights, GPU, hosted requests, or expansion is authorized by this amendment.
