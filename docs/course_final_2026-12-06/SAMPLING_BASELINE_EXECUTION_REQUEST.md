# Sampling Baseline — Execution Approval Request

**Status:** Offline manifests frozen and validated; no sampler inference has been run.

## Exact proposed scope

- 114 new calls total: 38 Uniform, 38 seeded Random, 38 Motion-based.
- 19 pairs × 2 histories × 3 new strategies, with 16 frames for every request.
- Reuse the 38 valid primary E2 responses as the Oracle Event-aware baseline. Exact frame-index and frame-hash equality was verified for all 38 histories; do not rerun them.
- Same Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, H200, prompt, processor, image resolution, and generation settings as the expanded primary.
- Sequential single worker, zero automatic retries, request-ID allowlist, at-most-once durable journal, fresh output directory, label-free model-facing manifest.
- Primary comparison uses the same 16-frame budget. Record selection runtime separately from model runtime. Report event coverage, accuracy, parser validity, answer distribution, and observed metered cost.

## Frozen input integrity

- Public request manifest SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- Private frame map SHA-256: `9b7c1150991586000e9c5ed40d4973891c77f9b99be71e76ea29182580c662ee`.
- Motion-score digest: `7b299f767dbf906afc7ab673efab6048cdd0f6c72d883605a340f3fc67ee73da`.
- Public manifest has 152 rows including 38 reusable oracle E2 rows and 114 new request IDs. The audit confirmed label-free payload fields, source hashes, frame ordering, 16-frame budget, and unique IDs.
- Frozen strategy details are in `configs/sampling_baselines_v1.json`; audit is `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/sampling_manifest_audit.json`.

## Offline selection coverage (not model performance)

Uniform: 38/38 histories include an event-window frame (mean 3.37 frames). Seeded random: 36/38 (mean 3.11). Motion-based: 38/38 (mean 16.00). Reused Oracle E2: 38/38 (mean 15.53). Coverage does not establish that the selected frames are sufficient or that the model will answer correctly.

## Budget estimate

The primary E1/E2 mean generation time was about 16.90 seconds per 16-frame call. Estimated model time for 114 calls is approximately 1,926 seconds (32 minutes), plus container startup and shutdown.

- Frozen H200 list-rate estimate with 30% runtime headroom and 120 seconds scale-down: approximately **$3.96**.
- Projection using the observed primary metered cost/time ratio with the same headroom: approximately **$4.85**.
- Requested planning allowance: **$5.50** for exactly these 114 calls, including reasonable startup overhead. This is not a provider-enforced spending cap.

No GPU call has been made for this study. The existing primary runner is hard-coded to the 152-request E0–E3 manifest and does not safely accept the separate sampler request allowlist. A dedicated 114-request runner and final preflight must be prepared before any approved execution. There is therefore no safe launch command yet; this file is an approval request, not an execution script.
