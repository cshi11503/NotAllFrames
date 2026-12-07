# Geometry Pilot v2 — Conditional Execution Gate

**Decision: STOP before deployment/inference.**  
Date: 2026-12-06. The research scope and descriptive scoring were accepted. The budget and live endpoint gates did not pass. No v2 model request, deployment, GPU allocation, or cloud submission was made.

## Gate results

| Gate | Result | Evidence |
|---|---|---|
| Frozen manifest hash | PASS | `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976`; sidecar matches. |
| 24 requests / unique IDs / 8 per condition | PASS | Offline validator. |
| Selected-frame-only geometry | PASS | 256 geometry records, source index/hash provenance, zero unselected frame accesses; no velocity/rate fields. |
| Same source observations across representations | PASS | Validator confirms 16 indices and source-file hashes agree across all three conditions per history. |
| No labels/private state in model inputs | PASS | Strict remote payload allowlist; labels and local paths remain offline. |
| Offline geometry classifier reference | PASS | Reused selected-frame 8px rule is 8/8 on exposed histories; Constant-No is 4/8. Descriptive only, no certification. |
| Frozen model revision and generation settings | PASS (static) | Qwen revision `cc594898137f460bfe9f0759e9844b3ce807cfb`, BF16, SDPA, `max_new_tokens=128`, no added generation overrides. |
| Mock text-only/image-text endpoint contract | PASS (mock only) | Eleven offline tests pass. Text-only passes `images=None`; no dummy image. |
| Actual deployed text-only/image-text endpoint compatibility | NOT VERIFIED | No remote deployment or mounted pinned processor run. |
| Actual Modal spend limit/headroom | NOT VERIFIED | Read-only CLI summary lacks cap/headroom; browser host unavailable. |

## Modal billing check

Executed read-only: `.venv-modal/bin/modal billing summary --for 'this month' --json`.

Returned current-month values:

- Metered cost: **$23.13361144**
- Billed cost: **$0.00**
- Credits adjustment: **−$21.20**
- Network egress allowance adjustment: **−$0.00809589**
- Free storage adjustment: **−$1.92551555**

`modal workspace settings list` showed default environment `main` and image-builder version only. It does not expose usage budget, net spend limit, available credits or remaining headroom. The browser access host was unavailable, so the Usage & Billing page could not be checked. The billing result does **not** establish that sufficient credits or an adequate hard cap remain.

## Resource envelope

No additional paid compatibility check was performed. The previously configured inference envelope is H200, 4 vCPU, 32 GiB host RAM, one container, 300 s startup timeout, 60 s per request, 120 s scale-down, zero retries, 24 unique allowlisted calls and at most 128 generated tokens per call. Its gross-compute maximum estimate is 1,860 s (31 minutes), approximately **$2.76 base / $4.83 at 1.75× regional pricing**. This covers the 24-request run and does not include a separate live compatibility job. Pricing is variable; these amounts are not an enforced per-job limit. Current pricing is at [Modal pricing](https://modal.com/pricing). Modal documents workspace-level monthly usage and net-spend controls at [Modal budget docs](https://modal.com/docs/guide/budgets).

To satisfy the conditional approval, the workspace owner must provide/verify the current usage budget, net spend limit, and available headroom in Usage & Billing. Any additional live compatibility check must then be separately counted and costed inside that verified envelope. Separately, actual processor/runtime compatibility must be validated before the 24 formal calls. No formal request was started and no failed request exists.

## Reproducibility and validation

- `python3 method_dev/geometry_guided_v2/validate_pilot_v2.py` — PASS; 24 requests, zero unselected frame reads, source-observation matching, baseline and leakage checks.
- `python3 -m unittest discover -s method_dev/geometry_guided_v2/tests -v` — **11 passed**.
- `python3 -m py_compile method_dev/geometry_guided_v2/*.py src/course_engine/modal_app_geometry_v2.py` — PASS.
- v1 manifest hash rechecked as `22dc4be8d9b49544ecb64241345f685e1237e00d722fdfbbc905d84ce046b9cf`; unchanged.
- No changes to the finalized course submission.

The accepted scoring scope remains descriptive event-label accuracy and representation comparison. Unsupported-answer rates, correct abstention, PIS, evidence sufficiency, and physical certification remain excluded.
