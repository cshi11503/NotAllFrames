# Frozen 114-Request Sampling Runner

## Scope and safety

This runner is isolated from the 152-request primary application and is frozen to 114 new calls: 38 each for Uniform, seeded Random, and Motion-based sampling. The 38 Oracle Event-aware rows reuse valid, frame-identical primary E2 outputs and do not call the model.

Model inputs contain only an opaque request ID, the frozen prompt, ordered RGB bytes, and SHA-256 hashes. The remote allowlist contains only request IDs, frame counts, and hashes. Strategy names, pair/history identities, labels, event windows, and simulator state remain local. Model identity, prompt, BF16, SDPA, H200, image resolution, 16-frame ordering, and generation length are fail-closed validated.

## Local commands

From the repository root:

```bash
python3 scripts/run_sampling_baselines_h200.py prepare-allowlist
python3 scripts/run_sampling_baselines_h200.py preflight
```

These commands perform only offline hashing and a non-inference Modal rate/billing lookup. The current frozen allowlist SHA-256 is `dcb69df6d20f1938f17e461ce0e19fa4c1adc801acafc65fcdc839e88044da76`. The preflight record is `outputs/sampling_baselines_h200_20261206/preflight.json`.

## Execution command after paid execution is approved

The sampling config currently has `execution_enabled: false`. After all spending terms are approved, enable that field in `configs/sampling_baselines_h200_20261206.json`, then:

```bash
SEEING_ENOUGH_PAID_EXECUTION_APPROVED=YES_114_REQUESTS python3 scripts/run_sampling_baselines_h200.py run
```

The launcher runs a temporary Modal app inside a Python context; it does not deploy a persistent app. It refuses to run unless the config is enabled and the one-run approval flag is present. It performs a fresh input/config/billing preflight before any model request. It will not invoke the 60- or 72-request studies.

## Checkpointing and duplicate prevention

- The local controller fsyncs an `attempt_started` journal row before each remote call and writes each raw response, local evaluation join, and terminal result immediately.
- On the existing `seeing-enough-qwen-cache` Volume, the remote worker commits a per-ID claim before model generation and commits each result afterwards.
- A duplicate call with a committed result returns the cached result. A claim without a result returns an error and does not generate again.
- Modal is configured with one H200 container, sequential local calls, 30-second function timeout, 900-second startup timeout, 120-second scale-down window, and `retries=0`. Modal may reschedule work after a container crash; the committed claim prevents a rescheduled request from running generation a second time once the method has created its claim. If the claim has no committed result, the study stops with that request unresolved. A crash before the claim is committed remains a platform-level startup risk and is another reason the cost guard is not a hard cap.
- Resume uses a read-only remote result lookup. It can recover a committed result after local disconnection, then proceed. Failed attempts are not retried and require inspection before any further action.
- Raw invalid model responses are preserved as invalid, never recoded as abstentions. Mock-only outputs are explicitly marked and are confined to offline tests.

## Cost control

The current Modal rate snapshot is H200 `$4.99/GPU-hour`, CPU `$0.04730/core-hour`, and memory `$0.008/GiB-hour`; with 4 CPU cores and 32 GiB requested memory, the effective rate used is `$5.4352/hour`.

The frozen operational projection assumes at most 35 seconds per request (30-second function timeout plus a five-second platform-overrun allowance), 900 seconds startup, 120 seconds scale-down, a 20% rate buffer, and `$0.10` miscellaneous allowance:

- 5,010 projected resource seconds.
- `$7.56` pre-buffer estimate.
- `$9.18` buffered estimate.
- Stop threshold: `$9.25`; prior approved planning limit: `$10`.

The controller checks the remaining worst-case estimate before every call, enforces a 5,010-second cumulative wall budget, and polls workspace metered usage every eight completed calls. If current metering plus conservative remaining cost reaches `$9.25`, it stops. No model request is automatically retried. The output records explicitly state that the provider does **not** enforce a per-run cap.

This mechanism is a conservative operational guard, not a guarantee of a hard `$10` maximum. Modal documents that function timeouts may run a few seconds beyond their configured value. Modal workspace budgets are monthly caps across the workspace; environment budgets cap monthly compute and are available only on Team/Enterprise. Neither is a per-run `$10` cap. No isolated per-run hard cap is configured. If the hard `$10` limit remains mandatory, do not run until a compatible provider-level control is configured and verified. If the researcher accepts the documented soft stop instead, obtain that explicit approval before enabling execution.

## Current status

- Dedicated runner and app implemented; one bounded H200 worker started and loaded the frozen model. The first request failed closed before generation because the input-token check incorrectly reused a processor reference from a different logical-negation prompt.
- The mismatch and all remote preprocessing diagnostics are preserved in `outputs/sampling_baselines_h200_20261206/first_failed_remote_response.json`; local attempt/failure and stop records remain in the same output directory.
- The processor check was corrected offline to 19,309 tokens for this exact frozen prompt; 9 offline unit/integration tests pass. Fresh local preflight passes and writes `preflight_resume.json` without overwriting the original preflight record.
- No model response was generated, no request was retried, and the remaining 113 requests were not submitted. The configuration is again `execution_enabled: false`.
- A workspace metering snapshot changed by `$0.04` (billed `$0.00` after credits); it does not provide exact per-app attribution. There is no provider-enforced per-run $10 cap.
- The runner's terminal-failure and persistent-claim safeguards now require a separate, reviewed recovery path to preserve the first failed claim while considering resumption. Do not invoke the pre-attempt `run` or `--resume` commands unchanged. See `SAMPLING_RUNNER_READINESS_2026-12-06.md` for the current stop status and approval requirement.
