# Geometry Pilot v2 — Resource Envelope

Configuration encoded in the isolated endpoint: H200; 4 vCPU; 32 GiB host memory; BF16; SDPA; pinned Qwen2.5-VL-7B-Instruct revision; one container; no retries; 128 output tokens/request; maximum 24 allowlisted IDs; 60 s per call; 300 s startup timeout; 120 s scale-down. The unique-ID durable claim means at most 24 generations, each capped at 128 tokens: total generated tokens ≤3,072.

Maximum configured billable-time estimate, assuming 300 s startup + 24×60 s method calls + 120 s teardown = 1,860 s. Current official pricing checked 2026-12-06: H200 `$0.001386/s`, 2 physical CPU cores `$0.0000262/s`, and 32 GiB memory `$0.00007104/s`, total `$0.00148324/s`. Estimated gross compute `$2.76` at base or `$4.83` at 1.75× region pricing. This is a conservative capacity estimate, not a provider-enforced job cap; no workspace credits, bill, current headroom, or spend limit was queried. [Pricing](https://modal.com/pricing).

The prior H200 run’s $7.37428 / 152-request metered delta linearly extrapolates to about $1.16 for 24 requests before cold start and price/region variation. This is only a historical estimate. Prompt lengths are 543 chars Visual-only, 11,696–11,815 Geometry-only, and 11,680–11,799 Augmented. Exact token counts, visual tokens, latency, memory and actual costs await authorized endpoint execution.

Modal documents workspace-wide monthly usage/spend controls, not a pilot-only spend cap. Before any paid run, account owner should inspect and set a workspace limit/headroom with awareness of effects on concurrent workloads. No paid execution is authorized by this document. [Budget documentation](https://modal.com/docs/guide/budgets).
