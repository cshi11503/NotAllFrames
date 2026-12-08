# Seeing Enough: Not All Frames Matter

**Seeing Enough** is a Final Course Project studying whether a vision-language model can tell when visual evidence supports a physical-event judgment. The experiments use controlled synthetic histories of contact and near-miss interactions. The project is exploratory: it does not establish general VLM behavior or validate a general-purpose physical reasoning method.

## Final course submission

The current, versioned submission is [`docs/course_final_2026-12-06/final_submission_v4/`](docs/course_final_2026-12-06/final_submission_v4/). The earlier v3 package is preserved.

- [Research report (PDF)](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Report_v4.pdf)
- [Editable LaTeX source](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Report_v4.tex) and [bibliography](docs/course_final_2026-12-06/final_submission_v4/references.bib)
- [Presentation](docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Presentation_v4.html) and [speaker notes](docs/course_final_2026-12-06/final_submission_v4/Speaker_Notes_v4.md)
- [Experiment summary](docs/course_final_2026-12-06/final_submission_v4/FINAL_EXPERIMENT_SUMMARY_v4.md)
- [Team contribution statement](docs/course_final_2026-12-06/final_submission_v4/TEAM_CONTRIBUTION_STATEMENT_v4.md)
- [Reproducibility checklist](docs/course_final_2026-12-06/final_submission_v4/FINAL_REPRODUCIBILITY_CHECKLIST_v4.md)
- [Submission instructions](docs/course_final_2026-12-06/final_submission_v4/SUBMISSION_INSTRUCTIONS_v4.md)
- [Requirements and final review audits](docs/course_final_2026-12-06/final_submission_v4/COURSE_REQUIREMENTS_AUDIT_v4.md)

The package also contains proposal materials, figures, source files, audit records, and third-party attribution. Its [package README](docs/course_final_2026-12-06/final_submission_v4/README_FINAL_SUBMISSION_v4.md) lists the contents and PDF rebuild command.

## Experimental design

The primary evaluation contains 19 matched contact/near-miss pairs (38 histories) and 152 independent model requests. Each pair has opposing simulator labels for the same physical-event question. The evidence conditions are:

| Condition | Model-visible observations |
| --- | --- |
| E0 | One final frame |
| E1 | 16 event-excluding frames |
| E2 | 16 event-focused frames |
| E3 | 32 frames combining E1 and E2 observations |

E1 and E2 have equal frame budgets. E2 and E3 were evaluated as independent requests, not as sequential dialogue or belief updates.

## Main findings

- **E0/E1:** The model answered “No” for every history in both conditions. Appropriate abstention was 0/38 in each; unsupported binary answers were 38/38. The 19/38 raw label matches per condition are not evidence-aware successes.
- **E2:** 38/38 correct under event-focused observations.
- **E3:** 13/38 correct over the full denominator (13/29 among valid outputs); 9 of 38 outputs were parser-invalid. The Dense32 follow-up below shows the regression does not need the off-event frames.
- **Paired Identifiability Success:** 0/19 pairs.
- **Fixed-budget sampling:** 114 new requests compared Uniform, seeded Random, and Motion-based sampling; the 38 Oracle E2 responses were reused. Accuracy was 21/38 for Uniform, 21/38 for Random, 29/38 for Motion-based, and 38/38 for the privileged Oracle reference. These are descriptive results on the same 19 pairs; they do not show that event coverage caused the accuracy differences.

The 48-request diagnostic, 24-request Geometry-Grounded Reasoning Pilot v2, and eight-case physical-identifiability audit are separate exploratory studies. Their samples and denominators are not pooled with the primary results. Consult the experiment summary for detailed counts, transitions, costs, and limitations.

## Follow-up: Dense32 isolates the E3 regression

[Dense32](docs/dense32_followup_2026-12-07/README.md) tests whether the E3 regression comes from the off-event frames or from the 32-frame input itself. It keeps the 16 E2 frames and adds 16 frames rendered between them, all inside the event window. Contact inputs then show contact in 18–20 of 32 frames, compared with 8–10 of 16 under E2. The model, prompt, and settings are unchanged.

- **Dense32:** 0/19 contact histories correct, the same as E3 and down from 19/19 under E2. Near-miss accuracy was 15/19, and 12 of 38 outputs were parser-invalid. All 26 valid answers were "No" with confidence 0.9. Every invalid output also began with "No".
- **RGB rule on the same inputs:** 38/38 correct, as for E2 and E3, so the frames still contain the evidence the model misses.
- **Interpretation:** off-event content is not needed for the regression. Within this setup, the failure is associated with the larger input: 32 frames, or about 38k tokens instead of 19k. Frame selection matters within a 16-frame budget, but at 32 frames the model's answer no longer depends on the visual evidence. Whether image count or token length is responsible remains unresolved.

This is a separate exploratory study (38 new requests plus a 4-request reproduction check) whose results are not pooled with the primary study. It is included in the v4 package: report Section VI-C, slide 8, and the experiment summary.

## Scientific limitations

The legacy independent human-review decision remains **NO-PASS**. A later automated-validation amendment authorized exploratory evaluation but did not change that decision. The expanded 19-pair dataset received automated construction checks, not independent human validation; visual shortcut concerns remain unresolved. The study uses one model and one synthetic event type. No statistical significance, broad generalization, or causal mechanism is established.

The RGB 8-pixel minimum-distance rule is an uncalibrated threshold classifier, not a physical contact certificate. The 300 px/s bound used by the physical verifier was violated in all 38 histories and yielded zero certificates. An unresolved result does not prove physical ambiguity. HOT3D clip-001853 was stopped as an inference candidate and is retained only as qualitative motivation; its image attribution is in [`THIRD_PARTY_ATTRIBUTION_v4.md`](docs/course_final_2026-12-06/final_submission_v4/THIRD_PARTY_ATTRIBUTION_v4.md).

## Offline analysis

The project code is organized under `src/`, with analysis and build scripts under `scripts/` and tests under `tests/`. These commands operate on existing records or build report artifacts; they do not launch model inference:

```bash
python3 scripts/analyze_expanded_primary.py
python3 scripts/analyze_e3_mechanism_diagnostic.py
python3 scripts/build_course_final_figures.py
python3 scripts/render_course_report_pdf.py
python3 -m unittest discover -s tests
python3 scripts/dense32_experiment.py results   # Dense32 follow-up summary (needs local outputs/dense32_v1)
```

See the final package README for rebuilding the v4 LaTeX report. The 60-request geometry-guided VLM comparison and 72-request geometry-grounded reasoning study were not run.

## Data handling

Raw videos, private labels, reviewer returns, model weights, credentials, and local execution records are excluded from version control. Frozen manifests and analysis artifacts are retained where appropriate. Automated checks and model outputs should not be treated as substitutes for independent human validation.
