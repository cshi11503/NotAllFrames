# Final Reproducibility Checklist — Version 2

## Frozen empirical records

- [x] Legacy one-pair pilot preserved separately: six original valid outputs, two original L40S E3 OOM attempts, and two successful H200 E3 recoveries (8 effective outputs).
- [x] Expanded primary raw output log preserved: 152 unique requests; SHA-256 `803d76f8ec580d8995e40769d11644ab26fc9f9b2653176282b12fa3c3cee1bf`.
- [x] Primary model provenance preserved: Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, H200, frozen prompts/preprocessing/generation settings.
- [x] 48-request diagnostic log preserved: SHA-256 `0fe065cff508402da1bf78cd6f3dc140730a18660310e28af75a65f9ab51bc82`; parser decisions unchanged.
- [x] Sampling manifests preserved; no model sampling outputs exist. Public manifest SHA-256 `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- [x] Automated dataset audit preserved: `outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json`, 19/19 automated pass.
- [x] Original reviewer returns and hashes, original human eligibility NO-PASS, automated-gate amendment, and shortcut concerns preserved.
- [x] Supplemental RGB condition audit preserved: `outputs/method_development/geometry_grounded_review_v1/rgb_classifier_condition_summary.json`.
- [x] Relative-speed assumption audit preserved: `outputs/method_development/geometry_grounded_review_v1/relative_speed_assumption_summary.json`.

## Numerical consistency

- [x] E0/E1 each have 38/38 binary No outputs for direct VLM and RGB rule; each has 0 appropriate abstentions and 38 unsupported answers.
- [x] E0/E1 raw label matches are separately shown as 19/38 and not counted as evidence-aware success.
- [x] E2 has 38/38 correct for both systems, with 16 frames/history.
- [x] E3 direct VLM: 13/38 full-denominator correct, 13/29 valid-only correct, 16 valid wrong, 9 invalid.
- [x] E3 RGB classifier: 38/38 binary label correct; no invalids and no abstention capability.
- [x] PIS reported 0/19 for VLM; strict classifier four-cell criterion is 0/19 because E1 abstention is unavailable.
- [x] Direct VLM E2-to-E3 transitions: 13 persistent correct, 16 correct-to-incorrect, zero valid improvements, nine invalid.
- [x] RGB classifier E2-to-E3 predictions are preserved by its nested-set minimum rule; this is not reported as learned physical reasoning.
- [x] Threshold (8 px) is identified as not independently calibrated; classifier is distinguished from physical certification.
- [x] The 300 px/s bound failure and zero-certificate results are reported; unresolved is not called physical ambiguity.
- [x] Geometry-guided sampling is secondary and compared with stronger simple contact-coverage baselines.
- [x] HOT3D clip-001853 STOP, legacy human-review NO-PASS, unresolved shortcuts, and no independent review of 19 pairs are disclosed.
- [x] Pending studies (114, 60, 72 requests) are not reported as completed.

## Finalization checks

- [x] No new model calls, GPU jobs, datasets, or experimental pairs were created for this package.
- [x] The final report is an editable LaTeX source with a bundled bibliography and figures.
- [x] PDF built using local Tectonic in cached-only mode; build logs and PDF page count are recorded in `BUILD_AUDIT_v2.md`.
- [x] Final corrected PDF SHA-256: `78bdd9544137bdd39c9d2066afd1f815c09db22575d780c1152796ff405b5fa0`; Desktop copy verified against this hash.
- [x] PDF pages rendered locally and visually inspected; the Abstract is complete, the mathematical statement says non-increase, and E2/E3 are described as independent conditions.
- [x] Presentation and speaker notes use only frozen findings.
- [x] The researcher clarified that this is the separately graded independent Final Course Project, not A3; A3-specific policy-transfer and robot-run requirements are not imposed. See `FINAL_PROJECT_SCOPE_CLARIFICATION_2026-12-06.md`.
- [x] Individual contribution statement prepared at `INDIVIDUAL_CONTRIBUTION_STATEMENT.md`.
- [ ] Final report, presentation, and speaking notes still need updating after the frozen 114-request sampling comparison is authorized and completed.
- [ ] The 114-request run still lacks a provider-enforced per-run $10 cap; the local `$9.25` operational stop is documented but not a hard guarantee.
