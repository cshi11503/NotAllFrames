# Team Contribution Statement — Final Course Project v4

**Team:** Casey Shi, Ariel Li, Nancy Wu
**Project:** *Not All Frames Matter: Physical Evidence Sufficiency in Embodied Video Reasoning*

This is a three-person team Final Course Project, graded separately from Assignment 3. All three members are named on the original proposal presentation and one-page proposal (`proposal_materials/`) and as authors of the final report.

## Contributions

**Nancy Wu**
- Defined and revised the project scope.
- Designed and froze the contact/near-miss benchmark and the E0–E3 evidence conditions.
- Managed the dataset, reviewer, and inference authorization records.
- Ran or supervised the primary, diagnostic, sampling-baseline, and Geometry Pilot v2 model evaluations.
- Audited the raw outputs and parser decisions; performed the analysis and interpretation of those studies.
- Prepared the report, figures, presentation, and reproducibility package.

**Ariel Li**
- Designed and ran the Dense32 follow-up, which tests whether the E2-to-E3 regression is caused by off-event frames or by the larger 32-frame input (38 requests, plus a 4-request E2 reproduction check).
- Regenerated the dataset from code and verified it pixel-for-pixel against the frozen frames.
- Analyzed the Dense32 results.
- Integrated Dense32 and its connection to the fixed-budget sampling results into the report (Section VI-C, Discussion, Conclusion), the presentation, and the experiment summary.

**Casey Shi**
- Created the project's GitHub repository.
- *[Team to complete before submission: Casey's contributions.]*

## AI assistance

AI coding assistants were used for implementation support, offline analysis scripts, debugging, and editorial and document preparation:

- OpenAI Codex, for the primary-study work.
- Anthropic Claude Code, for the Dense32 follow-up code, its analysis, and its report and slide text.

The team reviewed the resulting artifacts and is responsible for the research decisions, code, and claims. AI assistance did not provide or simulate independent human-review judgments.
