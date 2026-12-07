# Geometry Pilot v2 — Partial Formal Run Record

**Status: STOPPED; formal experiment incomplete.** The frozen 24-ID run was initiated after both synthetic compatibility checks passed and the updated planning estimate was within the approved envelope. Client connectivity failed during execution. No request was retried. No further cloud execution is authorized by this record.

## Frozen scope and preflight

- Manifest SHA-256: `a55503d81c734a91c555e64d58a7b39eb6c6ad798a8fb7ed93cb1c5f547da976` (unchanged).
- Exactly 24 unique IDs, eight per condition; local validation checked 256 source-frame files, 256 geometry rows, and zero unselected-frame accesses.
- Two synthetic compatibility checks passed: text-only and 16-image 1280×720 image-text. H200 139.81 GiB, BF16, SDPA, pinned model revision and dependency versions were observed. Both outputs parsed.
- Frozen v2 scoring remains descriptive full-history label scoring only. No condition-answerability, unsupported-answer, PIS, or physical-certification claims are scored.

## Execution and reconciliation

The local runner wrote one status row for each of the 24 unique IDs. The first visual-only request had completed before a local output-directory error; its durable remote result was recovered from the Modal Volume without rerunning. The runner then submitted the other 23 IDs sequentially. During the second call, the Modal client lost DNS/heartbeat connectivity; later calls returned connection or stopped-function errors. The app stopped. The persistent Volume contains **two** claims and **two** successful raw results; **22** IDs have no durable remote result.

| Status | Count | Interpretation |
|---|---:|---|
| Manifest requests | 24 | Frozen denominator |
| Local request/status rows | 24 | One row per unique manifest ID |
| Durable successful model outputs | 2 | One Visual-only and one Geometry-only, both recovered/preserved |
| Parser-valid durable outputs | 2 | Both parse under the frozen core parser |
| No durable output | 22 | Missing response, not an incorrect answer, abstention, or parser-invalid model output |
| Geometry-augmented durable outputs | 0 | No response available |
| Automatic retries | 0 | No request ID was submitted twice by the local runner |

Recovered outputs are from the same P008 history: Visual-only returned `Yes`; Geometry-only returned `Insufficient Evidence`. This is only one previously exposed history and cannot support a condition comparison. No substantive performance conclusion is drawn.

The Modal app log showed a heartbeat/DNS `ConnectionError` followed by `APP_STATE_STOPPED` errors. The local loop continued recording the remaining manifest IDs as failures after the app had stopped; this was a runner stop-handling defect. Those IDs did not acquire remote durable claims/results. The defect and all failed client records are retained. Do not treat the 22 missing responses as model failures. Any continuation requires explicit approval after fixing the runner to halt immediately on the first connectivity failure and reconcile durable ledgers before resuming.

## Cost and resources

Immediately after the run, Modal CLI billing reported:

- Metered: `$23.58361144`.
- Billed: `$0.00`.
- Credits adjustment: `−$21.65`.
- Increment since the pre-pilot CLI baseline (`$23.13361144`): approximately **$0.45 metered**.

Billing summaries can lag. The user-provided Usage & Billing screenshot showed a `$42.50` usage limit and `$0` charges before these attempts. No custom per-run spend limit was set; the `$8` budget remains a planning limit, not a provider-enforced cap. The observed metered increase is below the planning envelope, but this partial run did not complete the intended experiment.

## Preserved artifacts

- Frozen manifest and scoring key: unchanged.
- Initial startup failure and retry attempt records: retained under `outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility*`.
- Local formal attempt ledger: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_run_v2_2026-12-06/responses.jsonl`.
- Original first successful response and claim recovered from the Volume: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_run_v2_2026-12-06/recovery/`.
- Reconciled raw successes, 24-ID status table, and partial descriptive scoring: `outputs/method_development/geometry_guided_v2/pilot_v2/formal_run_v2_2026-12-06/reconciliation/`.
- Original local run completion record is retained and is supplemented by the remote-volume reconciliation; it is not overwritten.
- No finalized course submission files were modified.

## Decision

**HOLD further inference.** Do not retry or resume the 22 missing IDs without separate approval. Fix and offline-test fail-fast connectivity handling, then obtain approval to resume only IDs confirmed to have no durable remote claim/result. Preserve the two completed outputs and both failed ledgers unchanged.
