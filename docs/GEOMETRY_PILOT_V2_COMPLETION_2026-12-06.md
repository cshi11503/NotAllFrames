# Geometry Pilot v2 — Completion Record

The resumed run completed the frozen 24-request set after preserving and skipping the two earlier durable successes. The continuation generated the other 22 IDs once, with no errors and no automatic retries. The final local ledger contains 24 unique request IDs; the Modal Volume contains 24 matching claims and 24 durable result files. The manifest hash remains `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`.

## Final outcomes

- Visual-only: 8/8 parser-valid, 8/8 descriptive full-history label accuracy; 4/4 contact and 4/4 near-miss; 4/4 pairs with both histories correct.
- Geometry-only: 2/8 parser-valid, both valid outputs were `Insufficient Evidence`; six outputs were malformed after reaching the 128-token ceiling; 0/8 descriptive full-history label accuracy; 0/4 pairs with both histories correct.
- RGB + Geometry: 6/8 parser-valid, four `Yes`, two valid `Insufficient Evidence`, two malformed at the token ceiling; 4/8 full-history accuracy (4/4 contact, 0/4 near-miss); 0/4 pairs with both histories correct.
- All eight parser-invalid outputs reached 128 generated tokens and ended with incomplete JSON. The exact finish reason was not recorded.
- Condition-specific answerability was not established. Evidence-sufficiency, appropriate-abstention, unsupported-answer, PIS, and certification metrics remain unreported.

The result is an exploratory descriptive ablation over four previously examined pairs. It is not independent validation and does not establish a causal benefit or harm from geometry representations. The malformed geometry-condition responses are a substantial output-format limitation under the frozen 128-token cap.

## Runtime and cost

- 22-request resume wall time: 409.56 s; one H200, BF16, SDPA, model revision and preprocessing remained frozen.
- Maximum allocated memory across requests: 34.05 GiB; allocator reserved high-water: 36.23 GiB.
- Latest Modal billing snapshot: metered `$24.15361144`, billed `$0.00`, credits adjustment `−$22.22`; the increase relative to the pre-phase metered baseline was about `$1.02`. This is workspace-level metered usage, including compatibility and failed/startup attempts; Modal did not provide a per-request cost ledger.
- No geometry-pilot GPU job remains active.

## Records

See `docs/GEOMETRY_PILOT_V2_RESULTS_2026-12-06.md` for the consolidated analysis. Raw outputs, reconciliation, scoring, run manifests, and accounting remain in `outputs/method_development/geometry_guided_v2/pilot_v2/`. The prior partial-run and failed-attempt records remain unchanged. The finalized course report, slides, and other course deliverables were not modified.

## Recommendation

**STOP further v2 inference expansion on this manifest.** Treat the completed results as a small descriptive development pilot. Any future geometry representation experiment requires a separately approved, versioned protocol that addresses output truncation before additional requests are run; do not alter these frozen results or retroactively change the scoring.
