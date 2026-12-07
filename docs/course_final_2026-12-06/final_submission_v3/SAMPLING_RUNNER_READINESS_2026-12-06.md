# Frozen Sampling Comparison: Runner Readiness

**Status:** Local runner and manifest preflight passed. One H200 worker loaded the model, then stopped before generation on the first request because the runtime processor check used an inapplicable historical reference. No model response was generated. The check is corrected and covered by local tests, but the failed attempt is preserved and execution remains disabled pending explicit approval for controlled recovery/continuation.

## Course scope

Seeing Enough is the independent Final Course Project, not Assignment 3. The research scope is not blocked by A3's policy-transfer expectations. The scope amendment is recorded in `FINAL_PROJECT_SCOPE_CLARIFICATION_2026-12-06.md`. This does not change the legacy human-review NO-PASS or resolve the known shortcut concerns.

## Frozen experiment

- 114 new requests: 38 Uniform, 38 seeded Random, and 38 Motion-based.
- 38 Oracle Event-aware rows reuse valid primary E2 outputs and require no new inference.
- Every condition uses 16 chronologically ordered 1280×720 frames.
- Frozen model: Qwen2.5-VL-7B-Instruct revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`, BF16, SDPA, H200, frozen prompt and generation configuration.
- Public manifest SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- Label-free remote allowlist SHA-256: `dcb69df6d20f1938f17e461ce0e19fa4c1adc801acafc65fcdc839e88044da76`.
- Source frames total about 0.01051 GiB for the 114 new calls. The 38 Oracle rows reuse outputs.
- Oracle reuse artifact: `outputs/sampling_baselines_h200_20261206/oracle_reused_e2.jsonl`, SHA-256 `b22d46071a76b68c7b621e7a8a8721a941f213806e70304c311b4e32275ac677`.

## Implemented safeguards

The isolated runner verifies frozen configuration and frame hashes, strips private labels and strategy metadata from model payloads, runs a single sequential worker with zero retries, records durable per-request attempts/results, prevents duplicate generation using a persistent Volume claim, and preserves invalid outputs as invalid. Resume may recover a committed remote result; it will not automatically replay an interrupted request whose remote result is absent. Actual processor tensors and hashes are checked before generation. The config still has `execution_enabled: false`.

## Verification

- Python compilation: passed for runner, Modal adapter, CLI, and tests.
- Focused offline suite: 9/9 tests passed after correcting the text-token expectation. Tests use clearly marked mock responses and cover label-free payloads, the actual 19,309-token sampling input, rejection of the unrelated 19,314-token logical-negation shape, frozen input validation, cost guard behavior, journaling, resume, duplicate prevention, no-retry behavior, and invalid output handling.
- Local manifest, frame-integrity, model-config, rate, and billing preflight: `LOCAL_PREFLIGHT_PASS_NO_INFERENCE`.
- No paid app deployment, GPU allocation, model loading, or model inference was performed.

The historical logical-negation diagnostic used 19,136 visual tokens, `pixel_values` shape `[76544,1176]`, and input/mask shape `[1,19314]`. It is not the text-token reference for the frozen sampling question. The sampling prompt's actual pre-generation record is 19,136 visual tokens, the same pixel shape, and input/mask shape `[1,19309]`.

## Cost control and blocker

At the queried rates (H200 $4.99/GPU-hour, CPU $0.04730/core-hour, memory $0.008/GiB-hour for 4 CPU and 32 GiB), the conservative 5,010-second resource projection is $7.56 before a 20% buffer and miscellaneous allowance, or $9.18 buffered. The launcher checks an operational stop threshold of $9.25 against the prior workspace metering snapshot, polls metering every eight completed calls, and applies a 5,010-second cumulative runtime budget.

The cloud provider does not enforce a per-run $10 cap in the configured account. Workspace usage is a monthly, potentially delayed total that can include unrelated jobs. Runtime limits can overrun by a few seconds; worker/container failures also introduce residual billing risk. Thus `$9.25` is a conservative operational guard, not a guaranteed `$10` hard cap. If the previously authorized hard ceiling remains mandatory, the paid run remains blocked until a provider-enforced budget or equivalent isolated spending control is configured and verified. No automatic inference starts when a limit cannot be verified by the launcher.

## Bounded launch attempt

The researcher replied “continue” after the missing per-run provider cap was disclosed, so one launch attempt was made. H200 availability, 139.81 GiB reported GPU memory, BF16 support and model parameters, pinned model revision, PyTorch/Transformers versions, and active text/visual SDPA all passed. Model loading took 14.41 seconds. Before generation, request `eb9135fbb539b4f33b6f5b6c` was rejected and persisted because the runner expected text input shape `[1,19314]` from an unrelated diagnostic prompt. Actual preprocessing for the frozen sampling prompt yielded `[1,19309]` input IDs and attention mask. Pixel values were `[76544,1176]`, visual grid was 16 × `[1,52,92]`, visual-token count was 19,136, and all 16 source frames were 1280×720. The five-token text-length mismatch originated in the borrowed processor reference, which came from the diagnostic set's logical-negation question. The worker failed closed before `model.generate`.

The remote error, traceback, and processed-input metadata are preserved in `outputs/sampling_baselines_h200_20261206/first_failed_remote_response.json`; the local attempt/failure journal and terminal stop record are in `execution_records.jsonl` and `execution_status.json`. This request has one durable remote claim and an error result. The launcher has been returned to `execution_enabled: false`; its journal prevents restarting as if no attempt had occurred. No request was retried, and the remaining 113 were not submitted. Workspace metering moved from `$19.44361144` before the attempt to `$19.48361144` at the later snapshot, a `$0.04` metered increment; billed cost remained `$0.00` after credits. This is workspace-level delayed telemetry, not exact per-app attribution.

The local fix now expects 19,309 input tokens for the frozen sampling prompt and explicitly retains the 19,314-token diagnostic as a different, negated question. Fresh local preflight passed and wrote `outputs/sampling_baselines_h200_20261206/preflight_resume.json`. The original `preflight.json`, failed request record, and remote error result remain preserved. Because the one-shot runner correctly treats a failed request as terminal and its remote claim blocks replay, simply turning execution back on or invoking `--resume` will not continue the study. A separate, reviewable recovery path is required to preserve the failed attempt while resuming the other 113 and to handle the ungenerated first request without duplicate inference. No recovery path has been executed.

## Commands

Offline validation, with no model call:

```bash
python3 scripts/run_sampling_baselines_h200.py prepare-allowlist
python3 scripts/run_sampling_baselines_h200.py preflight
PYTHONPATH=src python3 -m unittest -v tests.test_sampling_runner
```

The current config is disabled and must remain disabled. The processor-reference check is corrected offline and tested without changing prompt, preprocessing, or frames. The normal `run` and `--resume` commands are intentionally blocked by the recorded failure. First prepare and review a versioned recovery path that archives the original claim/error and specifies whether the first request may be submitted once; only then, with separate explicit authorization, continue the remaining frozen requests. Do not reset or overwrite the durable claim/result or rerun the first request through the current launcher.

There is no currently valid launch command after this stopped attempt. The earlier invocation remains documented as the pre-attempt command; it must not be rerun as-is. Any post-failure recovery requires a separate reviewed command and explicit approval.

## Course deliverables

The individual contribution statement is prepared in `INDIVIDUAL_CONTRIBUTION_STATEMENT.md`. The final report, presentation, and speaking script still need a consistent update after a completed sampling experiment; this launch produced no model response to analyze. Preserve all current versions as historical artifacts when preparing that update.
