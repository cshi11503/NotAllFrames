# Seeing Enough: Not All Frames Matter

Course project on physical evidence sufficiency in embodied video reasoning. The frozen study asks whether a vision-language model distinguishes observations that identify a contact event from equally numerous observations that do not.

## Current empirical status

- **Expanded synthetic primary:** 19 contact/near-miss history pairs; 152 independent requests. E0/E1 correct abstention was 0/76 and unsupported binary answering was 76/76. E2 accuracy was 38/38. E3 accuracy was 13/38 over the expected denominator (13/29 among valid outputs), with 9 parser-invalid responses. Paired Identifiability Success was 0/19.
- **Separate diagnostic:** 48 requests across six conditions; 35 passed the frozen parser, all 35 answered No, 18/48 were correct over the full denominator, and 13 were invalid. These four-pair results are exploratory and do not identify a causal mechanism.
- **Human review:** the legacy pair's original independent-review decision remains NO-PASS. The later automated-validation amendment did not change that record. The expanded 19-pair study did not receive independent human validation; visual shortcut concerns remain.
- **Sampling baselines:** 114 uniform, random, and motion-based requests remain pending and were not run. Offline event-coverage audits are not VLM results.
- **HOT3D:** clip-001853 was stopped as an inference candidate and is retained only as qualitative motivation. No original HOT3D archives are included in this repository.

New to the project? Start with the [researcher handoff](docs/course_final_2026-12-06/PROJECT_HANDOFF_FOR_NEW_RESEARCHERS.md). Also see the [final course report PDF](docs/course_final_2026-12-06/COURSE_FINAL_REPORT.pdf), [report source](docs/course_final_2026-12-06/COURSE_FINAL_REPORT.md), [presentation](docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION.html), [speaker notes](docs/course_final_2026-12-06/COURSE_FINAL_PRESENTATION_NOTES.md), and [reproducibility checklist](docs/course_final_2026-12-06/FINAL_REPRODUCIBILITY_CHECKLIST.md).

## Code and offline reproduction

The code is organized under `src/`, with command-line and artifact-building scripts under `scripts/`, tests under `tests/`, and pinned dependency notes in `requirements*.txt`.

From the repository root, the principal offline analysis commands are:

```bash
python3 scripts/analyze_expanded_primary.py
python3 scripts/analyze_e3_mechanism_diagnostic.py
python3 scripts/build_course_final_figures.py
python3 scripts/render_course_report_pdf.py
```

These commands analyze existing records or build report artifacts; they do not run model inference. The final reports and plots contain the frozen results. Raw model logs, private label joins, reviewer submissions, source clips, model weights, and local Modal credentials are intentionally excluded from version control.

To run the offline tests, install the dependencies in `requirements.txt` and run:

```bash
python3 -m unittest discover -s tests
```

## Scientific boundaries

This is an exploratory synthetic study with one physical event type, one model, and 19 primary pair-level units. It does not establish general VLM behavior, statistical significance, or a cause for the E2-to-E3 regression. The E0/E1 unsupported answers and E2/E3 results are reported separately; parser-invalid outputs are not silently recoded. The physical verifier and conflict-graph experiments are preliminary development work, not evidence that a verifier improves model performance. No novelty claim is made.

## Data and third-party material

Raw videos, private annotations, reviewer materials, model outputs, and local execution records are excluded by `.gitignore`. The report includes selected HOT3D-derived imagery for qualitative context only; attribution and applicable terms are documented in [`docs/course_final_2026-12-06/THIRD_PARTY_ATTRIBUTION.md`](docs/course_final_2026-12-06/THIRD_PARTY_ATTRIBUTION.md). Do not treat the HOT3D example as a validated contact label or an evaluated real-video result.
