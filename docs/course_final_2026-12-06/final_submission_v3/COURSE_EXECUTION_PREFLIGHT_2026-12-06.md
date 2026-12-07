# Course Scope and Sampling Execution Preflight

> **Superseded scope finding (2026-12-06):** The A3 mismatch stated below is no longer a blocker. The researcher clarified that this is an independently graded Final Course Project, not Assignment 3. See [`FINAL_PROJECT_SCOPE_CLARIFICATION_2026-12-06.md`](FINAL_PROJECT_SCOPE_CLARIFICATION_2026-12-06.md) and the current execution status in [`SAMPLING_RUNNER_OPERATIONS.md`](SAMPLING_RUNNER_OPERATIONS.md). The original text is retained below as the record of the earlier, now-corrected preflight.

**Decision: STOP before new paid inference.** The 114-request design remains frozen and authorized conditionally, but the user's stated scope and spending gates are not currently satisfied. No request in the sampling manifest was sent.

## 1. Course scope audit

### Primary course source

Inspected `/Users/nancywu/Downloads/hands-on-robot-learning-fall-2026-syllabus-and-policies.pdf` (11 pages), especially page 4. It says:

> “A3 Train or adapt a policy across multiple tasks and evaluate where transfer helps or fails.”

It also says:

> “Every assignment is submitted with a short report (<1 page unless specified otherwise), codebase, and more importantly data and evaluation logs, which include unedited videos of the robot runs you are reporting.”

The same section describes team assignments of up to three students and calls for a team contribution statement. The exact A3 wording is an assignment-specific scope; the report/code/log/video sentence applies to every assignment.

### Project artifacts and instructor feedback

- `docs/COURSE_PROJECT_PLAN.md` and `docs/RESEARCH_PROPOSAL.md` describe a synthetic contact/near-miss VLM study. They are project plans, not evidence of instructor approval or an approved substitution for A3.
- The local project tree and Downloads did not contain an instructor approval or assignment-specific Canvas handout. Read-only Gmail searches for the project title, course title, and “Assignment 3”/A3 with project terms returned no matching messages. This does not rule out feedback on Canvas or another platform.
- The current study does not train/adapt a policy across multiple tasks, evaluate transfer, or include unedited robot-run videos. Therefore the syllabus exposes a material course-compliance mismatch unless an instructor-approved alternative exists.

**Blocker:** the user must confirm and provide or identify the instructor's explicit approval of this synthetic VLM project as the course deliverable in place of the listed A3 and robot-run requirements. No approval is inferred from the user's research instructions, the proposal, or missing Canvas content.

## 2. Frozen sampling manifest checks

The public manifest `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/sampling_request_manifest_public.jsonl` was checked without changing it:

- SHA-256: `303712e781e9b21256cc66f2e4290af535a684c3abca97810698fb98975487cd`.
- 152 manifest rows total: 114 new requests (38 each Uniform, Random, Motion-based) plus 38 rows marked to reuse primary E2 as Oracle Event-aware.
- 152 unique request IDs; 16 selected frames and 16 ordered frame hashes per row.
- Pair/history IDs and selected frame hash lists are present; there are no label, answer, ground-truth, event-window, or simulator-state fields in the public rows.
- Prior manifest audit reports all source hashes verified, all selections label-free, pair-matched Uniform/Random controls, and exact E2 index equality for all 38 Oracle rows. The corresponding private frame map keeps event metadata out of model inputs.
- Frozen strategy rules are in `configs/sampling_baselines_v1.json`: Uniform uses rounded evenly spaced indices; Random uses seed `20261231 + zero_based_pair_index` and the same selected set within each pair; Motion ranks adjacent-frame mean absolute grayscale differences, ties by lower frame index, then restores chronological order; Oracle spans the simulator event opportunity window and is privileged.
- The 114 new calls compare the three non-oracle selectors; Oracle E2 is reused, not rerun.

**Manifest integrity passes.** This is not the same as an execution-ready runner check.

## 3. Model, processor, input, and memory preflight

- Intended model: `Qwen/Qwen2.5-VL-7B-Instruct`, revision `cc594898137f460bfe9f0759e9844b3ce807cfb5`; BF16; original SDPA; frozen primary prompt/preprocessing/generation settings; cached Modal checkpoint Volume `seeing-enough-qwen-cache`.
- Historical 16-frame primary E2 calls used 1280×720 source images, processor `image_grid_thw` of `[1,52,92]` per image, and 19,136 architecture-derived merged visual tokens per request. The diagnostic 16-frame preprocessing recorded `pixel_values` shape `[76544,1176]` and `input_ids`/attention-mask shape `[1,19314]`. These are historical reference measurements, not fresh processor runs on all three sampling manifests.
- All sampling source frames are drawn from the same frozen 1280×720 rendered histories and the frozen request rows contain 16 ordered frame hashes. Actual processor tensors for the not-yet-executed non-oracle selections have not been materialized in this audit; they must be logged by the runner before generation and compared with the historical shapes. Do not assume token equivalence from frame count alone.
- Historical H200 capacity: 139.81 GiB. Use the **maximum request** peaks: 85.30 GiB allocated and 89.68 GiB reserved. The primary status file's 34.02 GiB is the final request's allocation, not the run maximum. Historical 16-frame requests had a maximum allocated peak of 34.02 GiB; maximum reserved was 89.68 GiB in the already loaded worker.
- Existing Oracle reuse is supported by the manifest audit. The primary raw log has 38 existing E2 results under the same model revision, BF16, SDPA, prompt version, and pipeline configuration.

## 4. Execution-engine and checkpointing preflight

- `src/course_engine/modal_app_expanded_h200.py` has a 152-request primary allowlist. It rejects IDs outside that allowlist and duplicates within one worker, but is not a sampling-runner allowlist.
- `scripts/run_expanded_h200_primary.py` is explicitly the primary runner; it does not implement the frozen sampling manifest's 114-request workload.
- No dedicated sampling runner was found under `src/` or `scripts/`. Thus there is no verified end-to-end mechanism yet for sampling-manifest payload staging, persistent incremental checkpointing, cross-worker duplicate prevention, partial failure accounting, or safe resume. The frozen manifests alone are not an executable authorization boundary.
- A dedicated runner would need a strict 114-ID allowlist, reuse Oracle E2 without invoking it, append-only raw response and execution journals, atomic checkpoint updates, persistent duplicate detection, one sequential worker, zero automatic retries, and fail-closed prompt/model/config/hash checks. This is not implemented or tested here.

## 5. Cost and hard-limit check

- Historical primary observed incremental metered cost: `$7.37428078 / 152` ≈ `$0.04852` per request. A linear estimate for 114 calls is about `$5.53`; allowing for model/container startup and timing variance gives a planning range of approximately `$6–8`. Historical 16-frame E2 request wall time averaged 17.97 seconds, implying about 34.1 minutes of request wall time for 114 calls. Allow roughly 35–50 minutes all-in; the upper end uses the more conservative full-primary elapsed-time average and includes startup/runtime uncertainty.
- Current `modal billing summary --for 'this month' --json` returned workspace metered cost `$19.44361144` and billed cost `$0.00` after credits, with `$11.53147552` in deployed-app metering. This is a workspace/month snapshot, not an experiment-specific budget ledger.
- Modal documentation describes Workspace hard usage budgets and monthly net spend limits; Environment budgets are a separate feature and may be plan-limited. Billing reports are normally available within minutes and can have collection delays. The configured CLI can read a summary but cannot show or establish that a dedicated $10 limit for this run is active. No experiment-specific cap or enforcement setting was verified. A workspace-wide setting could affect unrelated work and was not changed.
- Because the requested `$10` is a **hard** limit, a planning estimate and after-the-fact summary do not suffice. No run-level hard cap is presently verified. Under the user's stop condition, do not launch until enforcement or a reliable owner-approved cap is verified.

## 6. Stop decision and required clarification

**STOP** before paid execution because (1) course scope approval is missing despite explicit syllabus requirements that appear unmet, (2) the dedicated runner/checkpoint/duplicate-prevention path is absent, and (3) a $10 hard cap is not verified. The 114-request authorization does not waive these conditions.

To resume, first provide/identify explicit course approval (or confirm that the project is not being submitted for A3), and confirm an enforceable $10 run limit or authorize a documented soft-stop policy if the instructor/user accepts that it is not a hard cap. After those gates, implement and offline-test only the dedicated sampling runner, then repeat a final manifest/model/input preflight. Do not run the pending 60-request or 72-request studies.

## Sources

- Local course syllabus page 4: `/Users/nancywu/Downloads/hands-on-robot-learning-fall-2026-syllabus-and-policies.pdf`.
- Local proposal and plan: `docs/RESEARCH_PROPOSAL.md`, `docs/COURSE_PROJECT_PLAN.md`.
- Frozen sampling config and manifest audit: `configs/sampling_baselines_v1.json`, `outputs/expanded_primary_h200_20261205/sampling_baselines_v1/sampling_manifest_audit.json`.
- Primary execution facts: `outputs/expanded_primary_h200_20261205/analysis_expanded_19_pairs/RESULTS_SUMMARY.md`, `outputs/expanded_primary_h200_20261205/execution_status.json`, `outputs/expanded_primary_h200_20261205/raw_outputs.jsonl`.
- Modal billing docs: https://modal.com/docs/guide/billing and https://modal.com/docs/guide/budgets. Billing documentation notes that usage reports can be delayed; budgets are configured at Workspace/Environment scope, not by this project runner.
