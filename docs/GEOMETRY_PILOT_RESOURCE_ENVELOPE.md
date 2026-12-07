# Geometry Pilot Resource and Spending Envelope

Audit date: 2026-12-06. This is a planning estimate, not authorization or a task-specific spending cap.

## Frozen request bounds

- Exactly 24 unique manifest IDs maximum; one sequential worker; no retries or replacements.
- Maximum 128 generated tokens per request, total output-token ceiling 3,072 if the runner enforces the request and cumulative caps.
- No compatible cached requests claimed.
- Frozen visual payload consists of 16 RGB frames for Visual-only and Geometry-augmented; Geometry-only is text-only. Audited image bytes are about 1.51 MiB total across the 16-image history inputs repeated for the visual and augmented conditions (small relative to model/runtime costs).
- Actual prompt token counts are not available offline: the local environment has no Transformers/tokenizer cache for this checkpoint. Character counts are not token counts. Geometry-only/augmented prompts are approximately 16.2k characters due to 16 structured measurements; exact counts must be logged by the mounted pinned tokenizer before generation.

## Modal pricing basis and estimate

Official Modal pricing page checked 2026-12-06 lists H200 SXM at `$0.001386/s`, CPU at `$0.0000131` per physical core-second, and memory at `$0.00000222/GiB-second`. Modal bills application loading, active processing, and configured scale-down; region selection may apply a 1.15–1.75× base-price multiplier. Prices and capacity are time/region dependent. See [Modal pricing](https://modal.com/pricing).

Using the existing H200 configuration estimate of 4 vCPU (2 physical cores) and 32 GiB, combined base rate is approximately:

`0.001386 + 2×0.0000131 + 32×0.00000222 = $0.00148324/second`

For a prospective bounded sequential runner: at most 180 s cold start + 24×35 s request allowance (30 s call timeout + 5 s handling) + 120 s scale-down = 1,140 billable seconds (19 min). Estimated compute is about `$1.69` at base rates and up to about `$2.96` at 1.75× region multiplier, before any applicable storage/other charges. This estimate is intentionally more conservative than a simple request-count extrapolation; actual runtime may exceed it if the resource envelope is not enforced.

The runner can enforce count, unique IDs, per-request token max, cumulative token max, single worker, wall-clock stop, and no retries. It cannot by itself guarantee an absolute provider bill ceiling. Modal documents hard Workspace budgets and monthly net spend limits; budget enforcement applies at the workspace/billing-cycle level, not as an isolated one-job cap. The current account’s limit, credits, remaining headroom, ownership permissions, and environment plan have not been checked or changed. See [Modal budgets](https://modal.com/docs/guide/budgets). A future authorization should require a verified workspace-level spend limit/headroom that can absorb this job, or remain on HOLD.

## Execution gate and ledger

Before any execution, a dedicated runner must persist per-request: request ID, condition, immutable prompt hash, selected frame hashes/order, actual token counts, processed tensor shape/digest, raw output, parser state, elapsed time, GPU peak memory, and an estimated cost entry. It must check completion state before starting, reject duplicate IDs, flush after each result, and stop on the first exception or global time/token limit. Do not auto-retry. Keep scoring key offline until the raw response set is locked.

No live cost, credit, or provider-account query was made in this offline audit. No GPU or inference was launched.
