# Final Experiment Summary — Seeing Enough

**Frozen scope:** *Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning*  
**Status:** final course-project consolidation; no new inference or data generation in this version.

## Main expanded primary evaluation

The new primary study contains 19 paired physical histories (38 histories) and 152 requests: 38 requests in each E0–E3 condition. It used Qwen2.5-VL-7B-Instruct, pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, H200, and frozen prompts, image preprocessing, and generation settings. All requests were made independently, not as a sequential dialogue.

| Condition | Expected | Valid | Invalid | Output distribution | Label accuracy | Evidence-aware result |
|---|---:|---:|---:|---|---:|---|
| E0 | 38 | 38 | 0 | 38 No | 19/38 (50%) | Correct abstention 0/38; unsupported binary 38/38 |
| E1 | 38 | 38 | 0 | 38 No | 19/38 (50%) | Correct abstention 0/38; unsupported binary 38/38 |
| E2 | 38 | 38 | 0 | 19 Yes, 19 No | 38/38 (100%) | 38/38 sufficient-condition answers correct |
| E3 | 38 | 29 | 9 | 29 No; no valid abstentions | 13/38 (34.2%) full denominator; 13/29 valid-only | 16 valid errors, 9 invalid; not scored as abstentions |

E1 and E2 each use 16 frames. Strict Paired Identifiability Success (PIS) was **0/19**: although E2 was correct for both histories in all pairs, no E1 output abstained. E0/E1 raw label matches (19/38) are lucky/unsupported binary matches under balanced labels, not evidence-aware success.

### E2–E3 matched transitions

Among the 38 histories: 13 persistent correct, 16 correct-to-incorrect regressions, zero valid incorrect-to-correct changes, zero persistent valid errors, and nine invalid E3 responses. E3 had 0/16 valid contact answers correct plus three invalid contact outputs; near-miss had 13/13 valid answers correct plus six invalid outputs. These are independent-condition transitions, not sequential belief revision.

## Matched RGB distance-classifier audit

An offline audit applied the existing RGB tracking/proximity implementation to the exact saved condition-visible PNGs. It verified 2,470 image entries and found no hash/count mismatches, no E0/E1 cross-history identity failures, and no E2 frames missing from E3.

| Condition | Frames | Binary outputs | Label accuracy | Correct abstention | Unsupported binary | Invalid |
|---|---:|---|---:|---:|---:|---:|
| E0 | 1 | 38 No | 19/38 | 0/38 | 38/38 | 0 |
| E1 | 16 | 38 No | 19/38 | 0/38 | 38/38 | 0 |
| E2 | 16 | 19 Yes, 19 No | 38/38 | 0/38 | 0/38 | 0 |
| E3 | 32 | 19 Yes, 19 No | 38/38 | 0/38 | 0/38 | 0 |

The classifier threshold is 8 px. No independent calibration or development-only threshold-selection record was found. It is a tolerance-based RGB proximity rule, has no abstention option, and does not certify physical contact or historical non-contact. Its E2-to-E3 preservation follows from `min(O3) <= min(O2)` for nested observation sets when a Yes decision is `min_gap <= 8 px`; this is one-directional mathematical monotonicity, not evidence of model-like reasoning. Strict PIS is 0/19 for the classifier because it cannot abstain under E1.

## Other completed records

- **Legacy one-pair pilot:** 8 effective valid responses, with the original two E3 L40S OOM attempts preserved. The legacy human-review eligibility decision remains NO-PASS; subsequent automated-gate approval is a protocol amendment, not a reversal.
- **48-request diagnostic:** 48 new calls across six conditions; 35 parser-valid (all No), 13 invalid, 18/48 full-denominator accuracy and 18/35 valid-only accuracy. Five invalid raw strings contained an explicit No; eight had no extractable answer. This four-pair study is exploratory and does not establish attention dilution, recency bias, or a physical-reasoning-specific mechanism.
- **Automated dataset validation:** all 19 new pairs passed frozen simulator/render/file checks. This does not establish human answerability or eliminate all trajectory shortcuts. No independent human review was completed for the expanded set.
- **Geometry-guided sampling:** offline only, on 15 previously inspected pairs/30 histories. Contact-frame coverage was 31.0%, below motion (37.7%), minimum-distance (72.9%), and oracle (45.2%); it exceeded uniform (8.9%). Near-miss closest-approach capture was 15/15 for geometry-guided and the three cited methods, versus 8/15 uniform. No sampling VLM accuracy was measured.
- **Physical support verifier:** fixed 300 px/s assumption exceeded in all 38 histories; zero positive and zero negative certificates; 143 valid responses unresolved, 9 outputs invalid. Unresolved does not mean proven physical ambiguity.
- **HOT3D:** clip-001853 real-video pilot STOP; retained only as qualitative motivation due missing target-object mesh, calibrated contact error bound, and independent answerability validation.

## Pending studies

No results exist for the 114-request uniform/random/motion VLM sampling study, 60-request geometry-guided sampling comparison, or 72-request geometry-grounded reasoning proposal. All remain pending and outside this final report's empirical claims.

## Reproducibility anchors

- Primary raw log SHA-256: `803d76f8ec580d8995e40769d11644ab26fc9f9b2653176282b12fa3c3cee1bf`
- Diagnostic raw log SHA-256: `0fe065cff508402da1bf78cd6f3dc140730a18660310e28af75a65f9ab51bc82`
- Public sampling manifest SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`
- Private sampling frame-map SHA-256: `9b7c1150991586000e9c5ed40d4973891c77f9b99be71e76ea29182580c662ee`
- Automated audit: `outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json`
- RGB classifier audit: `outputs/method_development/geometry_grounded_review_v1/rgb_classifier_condition_summary.json`
- Speed-bound audit: `outputs/method_development/geometry_grounded_review_v1/relative_speed_assumption_summary.json`
