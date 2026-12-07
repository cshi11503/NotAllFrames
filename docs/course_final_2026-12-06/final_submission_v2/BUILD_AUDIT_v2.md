# Build and Finalization Audit — Version 2

## Artifact build

- PDF source: `Seeing_Enough_Final_Report_v2.tex`
- Bibliography: `references.bib`
- Build: `/Users/nancywu/.local/bin/tectonic --only-cached --keep-logs --keep-intermediates --outdir docs/course_final_2026-12-06/final_submission_v2 docs/course_final_2026-12-06/final_submission_v2/Seeing_Enough_Final_Report_v2.tex`
- Result: successful local compile; 4-page two-column PDF.
- Tectonic reported underfull-box/font fallback warnings in the frozen toolchain. The final log contains no overfull-box warning, undefined citations, or unresolved image reference. The rendered pages were inspected at full-page resolution; tables, plots, captions, margins, and page breaks are within the page bounds.
- Corrections included in this build: the Abstract now ends with a complete sentence; the minimum-distance statement says **non-increase**; the Abstract, results, captions, and conclusion identify E2/E3 as independent conditions, not sequential belief revision.
- PDF SHA-256: `78bdd9544137bdd39c9d2066afd1f815c09db22575d780c1152796ff405b5fa0`.
- The corrected PDF was copied to `/Users/nancywu/Desktop/Seeing_Enough_Final_Report_v2.pdf`; its hash matches the repository PDF.

## Numerical verification

`python3 docs/course_final_2026-12-06/final_submission_v2/verify_final_package_v2.py` passed. The checks join final claims to frozen condition metrics, pair results, E2/E3 history transitions, the supplemental RGB classifier summary, and the speed-bound audit. It confirmed: 152 expected requests; 38 expected per condition; E3 29 valid/9 invalid; PIS 0/19; 13 persistent-correct, 16 regression, and 9 invalid E2/E3 transitions; RGB accuracy 0.50/0.50/1.00/1.00 for E0–E3; 8 px classifier threshold; and 38/38 histories exceeding the declared 300 px/s assumption.

## Figure and presentation checks

- `MPLBACKEND=Agg python3 docs/course_final_2026-12-06/final_submission_v2/build_final_assets.py` regenerated two comparison figures from frozen primary metrics and the saved RGB audit JSON; the other figures are copied unmodified from the frozen course bundle.
- `python3 docs/course_final_2026-12-06/final_submission_v2/build_presentation_v2.py` built a 12-slide HTML presentation from the existing course deck and copied local assets. Static checks found all 12 referenced local assets. E2/E3 slide text describes separate condition outcomes rather than a sequential update.
- The computer-use/browser preview service was unavailable during finalization, so the HTML deck's interactive presentation mode could not be visually screenshot-tested. The report PDF itself was visually inspected page by page, and HTML links/resources passed local existence checks.

## Preserved scope

No new data, model responses, human judgments, GPU work, or paid requests were generated. Frozen source results and prior reports remain unchanged. The 114-, 60-, and 72-request studies remain pending.
