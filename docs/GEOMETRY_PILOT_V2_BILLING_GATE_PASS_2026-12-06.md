# Geometry Pilot v2 — Billing Gate Amendment (Screenshot Verified)

Date: 2026-12-06. This amendment supplements, and does not erase, the earlier CLI-only STOP record.

## Account evidence supplied by the workspace owner

The Usage & Billing screenshot for the active `nancywu2004` workspace and Dec 1–31, 2026 cycle shows:

- Total usage: **$21.20**; credits applied: **−$21.20**; total charges/spend: **$0.00**.
- Current plan: Starter, **$30.00** included compute credits per month.
- Usage limit: **$42.50** with `$21.20 / $42.50` consumed, leaving **$21.30** displayed usage-limit headroom.
- The spend-limit control says **Set spend limit**, so no separate custom spend cap is shown.
- The UI notes the next payment occurs at $10 in charges and the limit auto-raises after that point.

The remaining included-credit estimate is `$30.00 − $21.20 = $8.80`, assuming the shown total usage and included compute-credit counters refer to the same current cycle. The separate CLI billing summary continues to show `$23.13361144` metered and `$0` billed; its adjustments include −$21.20 credits, free storage, and egress allowance. These are different billing presentation fields and are preserved without conflating metered amount with charges or remaining credits.

## Published rate and bounded planning estimate

Read-only authenticated CLI rates on this date: H200 `$4.99/GPU-hour`; two physical CPU cores approximately `$0.0000262/second`; 32 GiB host memory approximately `$0.00007104/second`. The deployment has no fixed region; use Modal's published maximum regional multiplier of **1.75×** for the estimate.

Configured worker-time ceilings:

- Two compatibility requests: one cold start (300 s) + 2×60 s request ceilings + 120 s scale-down = 540 s.
- Twenty-four formal requests: one cold start (300 s) + 24×60 s request ceilings + 120 s scale-down = 1,860 s.
- Combined ceiling: 2,400 s (40 min). This assumes one sequential H200 worker for each phase and no automatic retries.

At the returned combined H200/CPU/RAM rate of `$0.00148324/s`, 2,400 s is `$3.56` base, or `$6.23` at 1.75×. A 20% contingency for build/operational overhead yields a planning total of **$7.48**, within the user's **$8 planning envelope** and below the screenshot's displayed headroom. This is an estimate, **not a provider-enforced cap**. The run must stop if updated telemetry or elapsed resource use projects total incremental cost above $8.

## Gate decision

**Gate 1 PASS, conditional on live cost monitoring.** No account settings were changed. The prior STOP remains part of the audit history. Proceed to exactly two live synthetic compatibility requests; only if both pass and the updated estimate stays within $8 may the separately approved 24-request formal run proceed.

No v2 benchmark model request is included in this billing amendment.
