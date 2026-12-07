# Presentation Outline — When Seeing Is Not Knowing

**Keep the results slide explicitly pending until the review gate passes and an authorized real-model run completes.**

1. **Title and question** — Can a VLM respond to discriminative physical evidence rather than simply more observations?
2. **Why identifiability matters** — competing contact and near-miss histories; define ambiguity versus verifier `UNRESOLVED`.
3. **Frozen synthetic case** — the bounded bumper-pass event and shared scene setup.
4. **Evidence intervention** — E0 final frame; E1 16 non-event frames; E2 16 event-spanning frames; E3 32-frame union. Mark evidence sufficiency provisional until external review.
5. **Scientific controls** — two independent reviewers, staged blind review, negative evidence coverage, shortcut checks, no researcher-as-independent-reviewer.
6. **Model and analysis** — frozen Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, deployed Modal L40S adapter, BF16-compatible runtime; independent E0–E3 core; RQ4 sequential analysis optional and separate; pair-level endpoints including PIS.
7. **Readiness and blockers** — Stage 1 packages are ready and copied to Desktop; no reviewer returns or eligibility PASS exist; Stage 2 is withheld. Modal setup and unrelated synthetic smoke tests are complete, checkpoint cache preserved, no GPU job active. Benchmark remains unauthorized.
8. **Results** — leave blank / “pending.” Do not show synthetic mock outputs as empirical model findings.
9. **Interpretation and limitations** — if results become available, state case-study scope, denominators, uncertainty, and failure types; avoid generalization claims.
10. **Engineering note** — 32-frame smoke mismatch is an engineering observation only; it is not a benchmark result and is excluded from scientific conclusions.
11. **Future direction** — DEAR as a proposed identifiability-aware evidence-acquisition framework, clearly not implemented or evaluated here.
12. **Next steps** — complete independent Stage 1 reviews, release and complete Stage 2 only after both Stage 1 returns lock, pass frozen eligibility, obtain separate inference/spend authorization, then run and analyze.
