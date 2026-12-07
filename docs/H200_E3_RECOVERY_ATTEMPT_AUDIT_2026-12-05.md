# H200 E3 Recovery Attempt Audit

**Outcome: unsuccessful; E3 remains missing.** Exactly one isolated H200 + original SDPA attempt was made for each previously failed request. Neither attempt returned a usable model response. No E0–E2 requests or successful earlier requests were rerun.

## Configuration and integrity

- GPU: NVIDIA H200, requested as H200 141 GB.
- Attention: original PyTorch SDPA; FlashAttention 2 was not used.
- Model: `Qwen/Qwen2.5-VL-7B-Instruct`, pinned revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`.
- Precision: BF16.
- Runtime: PyTorch `2.6.0+cu124`; Transformers `4.51.3`.
- Both requests used the original 32 full-resolution E3 frames. Ordered frame hashes matched the frozen manifests; prompts, preprocessing, and generation configuration remained unchanged.
- The second worker verified CUDA, BF16 parameters, H200 identity/capacity, SDPA resolution, and the Qwen visual SDPA attention class. It reported 139.813 GiB total GPU memory, 139.299 GiB free before inference, and 11.314 seconds model load time.

## Request outcomes

| Request | Worker | Result |
|---|---|---|
| `2c3b9b8915502748d15b081e` | Fresh H200 worker, one attempt | Model shards loaded, but the caller received `modal.exception.DeserializationError`: local `torch` module unavailable. No raw output or remote runtime diagnostics were returned. |
| `4da6c50435273a33bcff68dc` | Separate fresh H200 worker, one attempt | Runtime preflight passed, then the same client-side `DeserializationError` occurred. No raw model output was returned. |

The deserialization failure is not a model answer, abstention, incorrect answer, or evidence of OOM. Available records do not establish whether generation completed remotely before result transfer failed.

## Cost and preservation

- Modal metered balance before the attempts: `$6.98640586`.
- After the attempts: `$7.16640586`.
- Observed incremental metered delta: `$0.18`; billed cost after credits: `$0.00`.
- The `$3` amount was a planning limit, not a provider-enforced hard cap.
- No active H200 work remains. No further GPU jobs were launched.
- All five pre-recovery deliverables are preserved byte-identically in [`pre_recovery_2026-12-05`](pre_recovery_2026-12-05/). Their source and snapshot hashes match. Because recovery did not succeed, no post-recovery versions or updated empirical analysis were produced.
- The original six valid responses, both original E3 OOM records, reviewer NO-PASS, and automated-validation protocol amendment remain unchanged.

## Records

- Machine-readable audit: [`H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.json`](H200_E3_RECOVERY_ATTEMPT_AUDIT_2026-12-05.json)
- First attempt: [`run2 output`](../outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run2/)
- Second attempt and runtime diagnostics: [`run3 output`](../outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run3/)
