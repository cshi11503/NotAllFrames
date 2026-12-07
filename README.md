# Seeing Enough: Not All Frames Matter

This repository contains the code, frozen records, and final deliverables for an independent graduate Final Course Project on physical evidence sufficiency in embodied video reasoning. The study uses controlled synthetic contact/near-miss histories and one vision-language model. It is an exploratory course study, not a claim of general VLM behavior or a validated physical reasoning method.

## Final submission

The versioned final package is [`docs/course_final_2026-12-06/final_submission_v4/`](docs/course_final_2026-12-06/final_submission_v4/).

- [Final report PDF](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Report_v4.pdf)
- [Editable LaTeX source](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Report_v4.tex) and [bibliography](docs/course_final_2026-12-06/final_submission_v4/references.bib)
- [Presentation](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Presentation_v4.html) and [speaker notes](docs/course_final_2026-12-06/final_submission_v4/Speaker_Notes_v4.md)
- [Experiment summary](docs/course_final_2026-12-06/final_submission_v4/FINAL_EXPERIMENT_SUMMARY_v4.md)
- [Individual contribution statement](docs/course_final_2026-12-06/final_submission_v4/INDIVIDUAL_CONTRIBUTION_STATEMENT_v4.md)
- [Reproducibility checklist](docs/course_final_2026-12-06/final_submission_v4/FINAL_REPRODUCIBILITY_CHECKLIST_v4.md)
- [Submission instructions](docs/course_final_2026-12-06/final_submission_v4/SUBMISSION_INSTRUCTIONS_v4.md)
- [Course requirements audit](docs/course_final_2026-12-06/final_submission_v4/COURSE_REQUIREMENTS_AUDIT_v4.md)

The package also preserves the proposal materials, audit records, figures, source files, and third-party attribution. See its [README](docs/course_final_2026-12-06/final_submission_v4/README_FINAL_SUBMISSION_v4.md). The prior `final_submission_v3` is retained unchanged.

## Main empirical results

The primary evaluation covers 19 matched pairs (38 histories) and 152 independent requests, with 38 requests in each evidence condition. E0 uses one frame; E1 and E2 each use 16 frames; E3 uses 32 frames combining E1 and E2 observations.

- **E0 and E1:** 19/38 raw label matches in each condition; all 38 responses per condition were unsupported binary answers, with no appropriate abstentions.
- **E2:** 38/38 correct.
- **E3:** 13/38 correct over the full denominator; 13/29 among valid responses, with nine parser-invalid responses.
- **Strict PIS:** 0/19 pairs.
- **Fixed-budget sampling:** 114 new requests completed for Uniform, seeded Random, and Motion-based sampling; the 38 Oracle E2 responses were reused. Accuracy was 21/38 for Uniform, 21/38 for Random, 29/38 for Motion, and 38/38 for Oracle E2.

The 48-request diagnostic, 24-request Geometry-Grounded Reasoning Pilot v2, and eight-case physical-identifiability audit are separate exploratory studies; their denominators are not pooled with the 19-pair primary evaluation. Detailed numbers and limitations are in the [experiment summary](docs/course_final_2026-12-06/final_submission_v4/FINAL_EXPERIMENT_SUMMARY_v4.md).

## Research limitations

The legacy independent human-review decision remains **NO-PASS**. The expanded synthetic pairs received automated checks but no independent human validation, and shortcut concerns remain unresolved. Results cover one synthetic event type and one model. E2 and E3 were independent requests, not sequential belief updates. The observed E2/E3 difference does not establish its cause. The RGB 8-pixel rule is an uncalibrated threshold classifier, not a physical contact certificate. The failed 300 px/s verifier assumption yielded zero certificates; unresolved status is not proof of physical ambiguity.

HOT3D clip-001853 was stopped as a candidate for inference and is used only as qualitative motivation. Source-image attribution is documented in [THIRD_PARTY_ATTRIBUTION_v4.md](docs/course_final_2026-12-06/final_submission_v4/THIRD_PARTY_ATTRIBUTION_v4.md).

## Offline reproduction

The main implementation is under `src/`; command-line analysis and artifact scripts are under `scripts/`; tests are under `tests/`. The following commands analyze existing records or build report assets; they do not launch model inference:

```bash
python3 scripts/analyze_expanded_primary.py
python3 scripts/analyze_e3_mechanism_diagnostic.py
python3 scripts/build_course_final_figures.py
python3 scripts/render_course_report_pdf.py
```

Run the offline test suite with:

```bash
python3 -m unittest discover -s tests
```

To rebuild the v4 report PDF, follow the command in the [v4 package README](docs/course_final_2026-12-06/final_submission_v4/README_FINAL_SUBMISSION_v4.md).

## Data and privacy

Raw videos, private annotations, reviewer returns, model weights, credentials, and local execution records are excluded from version control. Frozen manifests and public-facing analysis artifacts are retained where appropriate. Do not treat model outputs, automated checks, or qualitative examples as a substitute for the unresolved independent human validation.
