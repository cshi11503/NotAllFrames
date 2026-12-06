# Final Course Project — Reproducibility Checklist

## Frozen empirical records

- [x] Legacy effective pilot responses: 8/8 valid; two original E3 OOM attempts remain in the original log and the two H200 recoveries remain separately archived.
- [x] Expanded primary: 152 unique requests; raw response log SHA-256 `803d76f8ec580d8995e40769d11644ab26fc9f9b2653176282b12fa3c3cee1bf`.
- [x] Expanded primary model config: Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, original SDPA, H200, frozen prompt/preprocessing/generation settings.
- [x] Diagnostic run: 48 requests; raw response log SHA-256 `0fe065cff508402da1bf78cd6f3dc140730a18660310e28af75a65f9ab51bc82`.
- [x] Condition-level diagnostic audit: six conditions, 48 new requests, 16 reused E2/E3 references, per-condition validity/answers/accuracy and matched transitions; frozen parser decisions unchanged.
- [x] Sampling public manifest: SHA-256 `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`; private frame map SHA-256 `9b7c1150991586000e9c5ed40d4973891c77f9b99be71e76ea29182580c662ee`.
- [x] Primary request manifest and result joins remain under `data/synthetic_physics/expanded_contact_study_v1/`; no labels or condition names were added to the model-facing request manifest.
- [x] Automated pair audit: `outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json`, 19/19 automated pass, 0 failed, human review not performed.
- [x] Legacy human-review NO-PASS, all four reviewer submissions/hashes, and the post-review automated-gate amendment remain unchanged in their original files.

## Scoring and reporting

- [x] Parser-invalid outputs are not silently recoded. E3 primary: 9/38 invalid. Diagnostic: 13/48 invalid.
- [x] Insufficient-condition label matches are not credited as evidence-aware answers.
- [x] E2/E3 are analyzed as independent-condition outputs, not sequential belief revision.
- [x] Pair-level results use the 19 physical-history pairs as primary units; small physical-factor strata are labeled exploratory.
- [x] Invalid E3 outputs are separated from semantic wrong answers and abstentions.
- [x] Legacy one-pair results are reported separately from the 19-pair expanded primary.
- [x] Sampling coverage is explicitly labeled offline-only; no sampling-model accuracy is reported.
- [x] Cost observations and planning estimates are distinguished; no provider-enforced spending cap is claimed.
- [x] Automated checks are not described as human answerability validation or proof against all visual shortcuts.
- [x] HOT3D clip-001853 screen is isolated as feasibility work, not VLM evidence. Visual contact, wrist-center proximity, mesh surface separation, and verified contact are distinguished.
- [x] Real-video inference on clip-001853 is stopped; no extra clips or object model library were downloaded. The 114 sampling requests remain pending.

## Regeneration commands

From the repository root:

```bash
python3 scripts/analyze_expanded_primary.py
python3 scripts/analyze_e3_mechanism_diagnostic.py
python3 scripts/build_course_final_figures.py
```

The first two commands recreate offline summaries from preserved outputs; they do not run inference. The figure builder creates the dated course artifact bundle from the frozen analysis files. Sampling manifests were generated and audited offline by:

```bash
python3 scripts/build_sampling_baseline_manifests.py
```

This is an offline file/hash operation and does not call the model, but it writes the frozen sampling directory; run only if intentionally regenerating those artifacts. A future sampling run needs separate paid-execution approval and a dedicated allowlisted runner; the 114 calls have not been launched. The estimate and exact authorization scope are in `SAMPLING_BASELINE_EXECUTION_REQUEST.md`.

## Files

- Final report: `docs/course_final_2026-12-06/COURSE_FINAL_REPORT.md`
- Consolidated experiment audit: `docs/course_final_2026-12-06/CONSOLIDATED_EXPERIMENT_AUDIT.md`
- Figures: `docs/course_final_2026-12-06/figures/`
- Tables: `docs/course_final_2026-12-06/tables/`
- Primary outputs: `outputs/expanded_primary_h200_20261205/`
- Diagnostic outputs: `outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/`
- Condition-level diagnostic audit: `outputs/expanded_primary_h200_20261205/diagnostic_condition_audit_2026-12-06/`
- HOT3D bounded review: `outputs/expanded_primary_h200_20261205/real_hoi_feasibility/hot3d_selected/HOT3D_CLIP_001853_BOUNDED_REVIEW_2026-12-06.md`
- Course presentation: `docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION.html`
- Speaker notes: `docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION_NOTES.md`
- Sampling manifests (no inference): `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/`
- Sampling execution request (not authorized or launched): `docs/course_final_2026-12-06/SAMPLING_BASELINE_EXECUTION_REQUEST.md`

## Known pending items

- 114 paid sampler requests (uniform, seeded random, motion-based): pending explicit approval. The 38 oracle E2 results are reusable and must not be rerun.
- Human review of the 19-pair expansion: not required by the approved exploratory amendment; none was performed. The original one-pair NO-PASS remains part of the report.
- Offline physical support audit: deferred because defensible visible-object tracks and independent uncertainty bounds are unavailable without additional tracking/calibration work.
- Real-video contact pilot: stopped. clip-001853 is preserved as qualitative motivation/future work; a target object mesh and validated hand/object error bounds are missing, and the sampled E0/E1 answerability assessment is not independently validated.
