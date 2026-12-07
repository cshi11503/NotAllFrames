# Final Submission Package — Version 3

This directory contains the updated course paper and presentation after completion of the frozen 114-request sampling comparison. Use the v3 artifacts below as the current versions. Version 2 PDFs, source, notes, raw results, reviewer records, and pre-run audit materials remain preserved for provenance.

## Main deliverables

- `Seeing_Enough_Final_Report_v3.pdf` — six-page, two-column course report.
- `Seeing_Enough_Final_Report_v3.tex` and `references.bib` — editable source and bibliography.
- `Seeing_Enough_Final_Presentation_v3.html` — 12-slide interactive presentation; use arrow keys or the on-page controls.
- `Speaker_Notes_v3.md` — updated speaking script aligned to the v3 deck.
- `INDIVIDUAL_CONTRIBUTION_STATEMENT.md` — individual contribution and AI-use statement.
- `FINAL_EXPERIMENT_SUMMARY_v3.md` — consolidated final counts, findings, cost, and limitations.
- `FINAL_REPRODUCIBILITY_CHECKLIST_v3.md` — hashes, settings, audit assertions, and limitations.
- `FINAL_PROJECT_COMPLETION_REPORT.md` — course-scope, evidence, and submission-readiness summary.
- `FRAME_SELECTION_EVALUATION.md` — completed matched sampling comparison and separate offline coverage study.
- `SAMPLING_COMPARISON_RESULTS.md` — full strategy metrics and guardrails.
- `figures/12_sampling_results.pdf` and `.png` — final experiment figure, generated from the frozen outputs.

## Source experiment records

The 114 new generations and their associated records remain in:

`/Users/nancywu/seeing-enough/outputs/sampling_baselines_h200_20261206/recovery_01/`

The analysis tables, plot, and run audit are in its `analysis_v1/` child directory. The frozen public sampling manifest remains under `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/`. The first pre-generation failure is preserved in the parent attempt directory and did not produce a model response.

To verify the current deliverables and frozen result counts without running inference:

```bash
python3 docs/course_final_2026-12-06/final_submission_v3/verify_final_package_v3.py
```

To rebuild the PDF, from the repository root:

```bash
/Users/nancywu/.local/bin/tectonic --keep-logs --keep-intermediates \
  --outdir docs/course_final_2026-12-06/final_submission_v3 \
  docs/course_final_2026-12-06/final_submission_v3/Seeing_Enough_Final_Report_v3.tex
```

The reproducible analysis script is `scripts/analyze_sampling_baselines_h200.py`. It writes into the existing `analysis_v1/` output directory, so run it only on a separate working copy if you need to regenerate the analysis. Do not rerun model inference as part of document verification.

## Historical records and pending work

`COURSE_EXECUTION_PREFLIGHT_2026-12-06.md`, `SAMPLING_RUNNER_READINESS_2026-12-06.md`, and `SAMPLING_RUNNER_OPERATIONS.md` are dated pre-run / execution-control records. They describe the earlier preflight and failure before the separate completed recovery run. For actual outcomes use `SAMPLING_COMPARISON_RESULTS.md`, `run_audit.json`, and the raw recovery records.

The 60-request geometry-guided VLM comparison and 72-request geometry-grounded reasoning study were not run. No further inference is authorized or needed for the current course package. The legacy human-review NO-PASS remains unchanged; the expanded 19-pair dataset was not independently human-validated.
