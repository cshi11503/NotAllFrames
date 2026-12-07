# Geometry Pilot v2 — Billing Gate Addendum

**Result: FAIL / STOP before any deployment or inference.** Read-only account checks were performed on 2026-12-06. No endpoint was deployed and no model request was run.

## Values visible through the Modal CLI

`.venv-modal/bin/modal billing summary --for 'this month' --json` reported:

- Metered cost: `$23.13361144`
- Billed cost: `$0.00`
- Credits adjustment applied: `-$21.20`
- Network egress allowance: `-$0.00809589`
- Free storage adjustment: `-$1.92551555`

`.venv-modal/bin/modal billing rates --json` reported H200 at `$4.99/GPU-hour`, CPU at `$0.04730/core-hour`, host memory at `$0.008/GiB-hour`, and volume storage at `$0.09/GiB-month`. The current v2 endpoint does not pin a Modal region. The regional selection multiplier and exact deployed region therefore remain unconfirmed; the previously budgeted estimate used the published up-to-1.75× regional factor.

`.venv-modal/bin/modal workspace settings list` exposes only the default environment (`main`) and image-builder version (`2026.10`). It does not report usage budget, net-spend limit, remaining applicable credits, or spend headroom. The browser host was unavailable when attempting the read-only Usage & Billing inspection. The `$21.20` line is a credit adjustment already applied, not a balance of remaining credits.

## Planning estimate (not a hard cap)

Using the rates returned by the CLI and the current endpoint's bounded 31-minute maximum, the 24 formal calls estimate to about `$2.76` at the returned rates. A separately identified two-call live-compatibility allocation of up to nine minutes estimates to about `$0.80`; combined compute is approximately `$3.56` before regional variation and image-build/other overhead. At 1.75×, this becomes approximately `$6.23`, leaving about `$1.77` within the proposed `$8` planning budget for overhead. This remains a planning calculation, not a provider-enforced job limit; the current region and account headroom are unknown.

Modal's public budget documentation describes workspace-cycle usage/spend controls, but no account-specific control values were available through the authenticated CLI check. The browser-based account settings could not be inspected. See [Modal budget docs](https://modal.com/docs/guide/budgets) and [current pricing](https://modal.com/pricing).

## Stop condition

Because the actual workspace spend limit, remaining headroom, and applicable credit balance could not be verified, the user's Gate 1 stop condition applies. No live text-only/image-text compatibility checks and no formal v2 requests were launched. The frozen manifest remains unchanged; there are zero compatibility requests and zero formal requests in this phase.

**Manual requirement to resume:** the user must inspect Modal Usage & Billing for the active workspace and confirm its usage budget, net-spend limit, available remaining headroom/credits, and the selected region/rate. After that is confirmed, re-estimate the full `$8` envelope. Do not set or modify billing limits without the user's separate instruction.
