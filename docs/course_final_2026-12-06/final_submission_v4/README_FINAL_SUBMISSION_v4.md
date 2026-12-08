# Seeing Enough — Final Submission v4

This is a separately versioned final course package. `final_submission_v3` was preserved and not edited by this finalization.

## Main deliverables

- `Seeing_Enough_Final_Report_v4.pdf` — final paper.
- `Seeing_Enough_Final_Report_v4.tex`, `references.bib`, `IEEEtran.cls`, and `figures/` — editable source.
- `Seeing_Enough_Final_Presentation_v4.html` — local interactive deck; open in a browser and navigate with arrow keys.
- `Speaker_Notes_v4.md` — speaking script aligned with the 15-slide deck.
- `FINAL_EXPERIMENT_SUMMARY_v4.md` — results and denominators, including the Dense32 follow-up.
- `dense32_request_results.csv` — per-request Dense32 results (answers, raw outputs, contact-frame counts); `figures/15_dense32_contact_frames.png` is the slide 8 frame strip.
- `dense32_rgb_rule_results.csv` — the 8 px RGB rule applied to the same Dense32 inputs (38/38 correct).
- `TEAM_CONTRIBUTION_STATEMENT_v4.md` — team contribution and AI-use statement.
- `FINAL_REPRODUCIBILITY_CHECKLIST_v4.md` — frozen hashes and integrity checks.
- `SUBMISSION_INSTRUCTIONS_v4.md`, `COURSE_REQUIREMENTS_AUDIT_v4.md`, `REFERENCE_AUDIT_v4.md`, and `FINAL_REVIEW_AUDIT_v4.md`.
- `proposal_materials/` — preserved one-page proposal and proposal pitch for separately graded proposal components.
- `THIRD_PARTY_ATTRIBUTION_v4.md` — HOT3D source and CC BY-SA 4.0 attribution for the qualitative frames.
- `audit/` — source audits and project-scope clarification.

## Rebuild PDF

From the repository root:

```bash
/Users/nancywu/.local/bin/tectonic --keep-logs --keep-intermediates \
  --outdir docs/course_final_2026-12-06/final_submission_v4 \
  docs/course_final_2026-12-06/final_submission_v4/Seeing_Enough_Final_Report_v4.tex
```

Any Tectonic install works; the path above is the original author's. No inference, dataset generation, or verifier execution is part of document rebuilding. The report records the expanded synthetic study, the Geometry Pilot v2, and the eight-case physical-identifiability audit as separate evidence tiers. It retains the human-review NO-PASS and does not claim a validated novel verifier.
