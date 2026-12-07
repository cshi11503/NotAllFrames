# Build and Finalization Audit — Version 3

## Updated artifacts

- Report source: `Seeing_Enough_Final_Report_v3.tex`.
- Bibliography: `references.bib`.
- PDF: `Seeing_Enough_Final_Report_v3.pdf`.
- Presentation: `Seeing_Enough_Final_Presentation_v3.html` (12 slides).
- Speaking script: `Speaker_Notes_v3.md`.
- Reproducibility checker: `verify_final_package_v3.py`.

## Report build

Built from the repository root with:

```bash
/Users/nancywu/.local/bin/tectonic --keep-logs --keep-intermediates \
  --outdir docs/course_final_2026-12-06/final_submission_v3 \
  docs/course_final_2026-12-06/final_submission_v3/Seeing_Enough_Final_Report_v3.tex
```

The PDF contains six two-column pages. It was rendered page by page and inspected as a contact sheet plus full-resolution checks of pages 1, 3, 5, and 6. The Abstract is complete, the sampling table was scaled to the text width, figures and captions are in bounds, and the references continue cleanly onto page 6. The TeX log has underfull-box and font-substitution warnings from the local cached toolchain; no overfull-box or undefined-citation warning remains. A cached-only first build could not locate the `cmsy5` font; the normal local Tectonic build fetched the missing font and completed.

The HTML presentation has 12 slides and all local image/link targets exist. A live browser preview was not available (computer-use browser host unavailable), so its rendering was not screenshot-verified. The existing HTML CSS uses scrollable slide bodies to keep content accessible if it exceeds the viewport.

PDF SHA-256: `7971925757026a7bffd3a35a77ea34757754c9c2f3df82953e3a2257daf5b9ac`.

## Numerical and package verification

`python3 docs/course_final_2026-12-06/final_submission_v3/verify_final_package_v3.py` passed:

- 114 unique valid newly generated outputs, 38 per non-oracle strategy.
- Oracle E2 reused and hash-checked; no duplicate Oracle inference.
- Raw outputs, evaluation rows, and public manifest hashes match the frozen run audit.
- Report PDF contains the updated sampling counts and preserved NO-PASS status.
- Presentation has 12 slides and all 12 referenced local resources exist.

The sampling analysis source is `scripts/analyze_sampling_baselines_h200.py`; the raw generations remain under `outputs/sampling_baselines_h200_20261206/recovery_01/`. Document verification did not issue inference, cloud, or GPU calls.

## Sampling run provenance

The user said “continue” after the lack of provider-enforced hard per-run spending cap had been disclosed. The bounded recovery run completed 114 generations in 2,422.1 seconds. Workspace metering increased $4.32; final billed amount was $0 after credits. This is workspace-level, potentially delayed metering, not an enforceable per-run cap. One separate processor assertion failure occurred before generation and remains preserved. No 60- or 72-request experiment was run.
