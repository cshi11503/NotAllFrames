# Final Package Review Audit — v4

## Scope and preservation

- `final_submission_v3` was used as the baseline and was not edited.
- v4 was created as a separate directory.
- No inference, GPU execution, dataset generation, physical-verifier change, or pending 12-case CPU pilot was performed for this submission.
- Frozen v2 geometry results and the physical-identifiability audit were copied into `audit/` as supporting records; original source records remain in the repository.

## Results consistency

- Primary cohort: 19 pairs / 38 histories / 152 requests, 38 per E0–E3.
- E0 and E1: all No; 19/38 raw label matches; no appropriate abstention; unsupported binary outputs 38/38 per condition.
- E2: 38/38. E3: 13/38 full denominator, 13/29 valid-only, 16 valid errors, 9 invalid.
- PIS: 0/19. E2 and E3 are independent requests.
- Sampling: 114 new requests; Uniform 21/38, seeded Random 21/38, Motion 29/38; Oracle E2 38/38 is reused, not rerun.
- Geometry Pilot v2: Visual-only 8/8, Geometry-only 0/8, RGB+Geometry 4/8. Eight of 24 outputs are invalid; each reached the 128-token ceiling and contains Insufficient Evidence in incomplete JSON. Frozen parser outcomes remain unchanged.
- Eight-case analytic audit: four cases with validated opposing witnesses; three negative-identifiable under case-specific stronger checks; one positive certificate. The audit is exploratory and does not establish global characterization.
- The 300 px/s visual speed assumption failed on 38/38 histories and resulted in zero certificates; this is not treated as ambiguity.

## Mathematical and scientific language

- The minimum observed distance statistic is described as **non-increasing** under set inclusion. A thresholded Yes cannot flip to No; overall accuracy is not claimed monotone.
- Unresolved, inconsistent, and ambiguous are distinguished.
- The five-state verifier is explicitly proposed future work; no novel verifier is claimed.
- The legacy human-review NO-PASS, unresolved shortcut flags, and absence of independent validation are retained.
- The HOT3D pilot remains STOP and is qualitative context only.

## Build and visual checks

- The LaTeX source compiled successfully with local Tectonic to a seven-page PDF after the requested editorial revisions.
- The abstract now foregrounds the research question and three main findings without listing secondary-study counts. The discussion states three contributions; the conclusion emphasizes the observed findings and scope limits.
- Sampling results are split into separate accuracy/response and post-hoc coverage tables. The stale pending-approval annotation in Figure 6 was replaced with the completed-request status. Dollar amounts are escaped as text, the minimum-statistic statement says non-increase, and the disclosure refers to the three named authors.
- All seven PDF pages were rendered at 1.25x and inspected as a montage, with revised tables and final pages checked at full page scale. References are reduced to scriptsize to keep the final reference on page seven; tables and plots remain readable, and the identifiability audit table fits the two-column width. Minor underfull-box notices remain; no overfull-box, undefined-control, or unresolved-citation error remained on the successful final build.
- Geometry and identifiability plots are vector PDF with PNG versions.
- The 14-slide HTML deck has valid slide structure and its referenced local image/document assets exist. A live browser preview could not be run because the computer-use browser host was unavailable in this session; static paths and slide numbering were checked. The user can open the self-contained HTML deck in a browser to confirm local rendering.
- One-page proposal and nine-page original proposal presentation are included in `proposal_materials/`; their early sampling focus and original team attribution are disclosed.

## Course requirements

The grading breakdown (40% total: proposal presentation 5%, one-page proposal 5%, final presentation 15%, final report 15%) comes from the researcher's supplied scope clarification. The local syllabus did not expose a separate Final Project rubric; A3-only requirements are not imposed. The original proposal artifacts are included for the separately graded proposal components.
