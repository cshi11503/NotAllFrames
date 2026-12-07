# H200 E3 Recovery Success Audit

Both previously failed E3 requests completed successfully in separate fresh H200 workers after fixing the Modal return boundary. The remote function now returns plain JSON text, so the local Modal client no longer tries to deserialize PyTorch exception classes.

- Request `2c3b9b8915502748d15b081e` (contact history): **No**, confidence 0.9; ground truth Yes; incorrect.
- Request `4da6c50435273a33bcff68dc` (near-miss history): **No**, confidence 0.9; ground truth No; correct.
- E3 sufficient-condition accuracy: **1/2**. Both raw response texts and all ordered frame hashes are in the recovery output JSONL.
- Device: NVIDIA H200, 139.813 GiB. BF16 and original SDPA were verified, including `Qwen2_5_VLVisionSdpaAttention`. Peak allocated/reserved memory was 85.303/89.682 GiB for each request.
- Model revision: `cc594898137f460bfe9f0759e9844b3ce807cfb5`; PyTorch `2.6.0+cu124`; Transformers `4.51.3`.
- Inference latency: 65.703 s and 65.806 s; worker wall time: 86.793 s and 91.820 s.
- No successful E0–E2 request was rerun. The original two L40S OOM records and two earlier H200 deserialization failures remain preserved.
- Account meter rose from $6.98640586 before the H200 recovery sequence to $7.82640586 after it: observed account-wide metered delta $0.84, with $0 billed after credits. This is not an isolated per-request invoice or a provider-enforced cap; it is within the approved $3 planning limit. All H200 tasks are stopped.

Machine-readable diagnostics: `H200_E3_RECOVERY_SUCCESS_AUDIT_2026-12-05.json`. Successful records: `../outputs/course_qwen_modal_e3_recovery_h200_sdpa_20261205_run4_serialized/recovery_attempts.jsonl`.
