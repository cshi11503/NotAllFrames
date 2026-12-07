# Course Completion Handoff — 2026-12-04

## Executive status

The course project is ready for independent human review, but **not ready for model evaluation**. The active course dataset is one deterministic synthetic contact/near-miss pair. Its frame candidates and offline evaluation pipeline exist. Two external blinded reviews, a passing eligibility decision, a compatible local model runtime/checkpoint, and separate explicit inference authorization are still required. No model result is available; all existing course-engine mock outputs are labeled mock and are not empirical evidence.

The older MVP-PT investigation is archived and separate. Its researcher response sheet is not a substitute for the two required course-pilot reviewers and does not alter the active synthetic-pair protocol.

## Research summary

### Motivation and questions

Video-language models often see only a subset of a physical event. This project asks whether the model distinguishes new observations that discriminate between opposing physical histories from an equal number of observations that do not.

- **RQ1 — Ambiguity recognition:** Does the model abstain when its observations remain compatible with both contact and near-miss histories?
- **RQ2 — Evidence discrimination:** With the same 16-frame budget, does it respond more appropriately to event-spanning E2 than non-discriminative E1?
- **RQ3 — Evidence recovery:** Does it answer correctly when sufficient discriminative evidence is available?
- **RQ4 — Sequential belief revision (optional):** After independent E0–E3 evaluation, does it revise appropriately when E2 follows E1 in one session?

The principal comparison is evidence value at equal observation quantity. The initial sample is one pair and must be described as a proof-of-concept/case study.

### Identifiability and insufficiency

For observations (D) and fixed public assumptions, let (F(D)) be the set of physically feasible histories and (q(h)) the answer implied by history (h). The feasible answer set is (A(D)=\{q(h):h\in F(D)\}\). If both “yes” and “no” occur in (A(D)), the answer is ambiguous under those assumptions; if only one occurs, it is identifiable. A verifier's `UNRESOLVED` output is different: it says its available certificate and witness procedures did not establish an answer. It is not itself evidence of physical ambiguity.

### Mathematical guarantees and their scope

- The current 2D circle verifier can certify contact when an observed relative-position uncertainty ball is wholly inside the contact region.
- A negative certificate requires a conservative separation lower bound over every interval covering the complete query window. The interval Lipschitz lower bound is sufficient, but can be conservative.
- Exact-validated opposing contact and non-contact histories prove ambiguity for the specified observations and assumptions. A failed search for an opposing history does not prove uniqueness.
- The path-length certificate used in the diagnostic audit can rule out contact when the minimum path length needed to reach the contact region exceeds the speed budget, including uncovered query-window boundaries. Its positive margin is a sound exclusion under its stated geometry, speed, uncertainty, and coverage assumptions; a nonpositive margin is inconclusive.
- The forced-choice 50% bound applies only to balanced opposing histories with identical model-visible observation distributions and no side-channel leakage. It does not score abstention and is not a model result.

### Existing physical-certificate development experiments

The CPU density study used 18 deterministic analytic settings (nine contact, nine near-miss), 180 verifier evaluations, and 720 selector checkpoints; it is separate from the VLM benchmark. No false certificate occurred. Under complete coverage, contact certification reached 100% by eight observations. At 32 observations, near-miss negative certification was 66.7% overall: 0.20/0.50 clearances were certifiable in the configured cases, while 0.05 clearance remained unresolved. Incomplete-coverage near misses remained unresolved. Physical-guided sampling matched uniform and longest-unresolved sampling at the reported budgets; this is a result for the tested fixture family only.

The answer-identifiability audit froze eight post-hoc cases. A1, A2, A4, and A5 have validated opposing histories; A3 and A6 were identifiable as “no” under the fixed assumptions despite the original verifier being unresolved; A7 was a negative-certificate control and A8 a positive-certificate control. The audit is diagnostic, not held out. It did not enumerate the complete space of all continuous feasible paths.

The reasoning-versus-observation study compared C0 original evidence, C1 stronger reasoning on the same observations, C2 a redundant observation, and C3 a witness-separating observation. C1 resolved A3/A6 as “no” without new observations and confirmed ambiguity in A1/A2/A4/A5. C2 did not help the original verifier resolve A3/A6. C3 sometimes removed the selected opposing witness, but did not establish the complete answer set in A2. Exact-rational supplemental branches corrected binary64 representation failures without relaxing zero-error assumptions; original failed runs remain preserved.

### Cascade and conflict-graph development results

The frozen cascade is an engineering baseline: fast certificates first, then stronger reasoning, then a candidate observation when opposing histories support it, followed by abstention or preservation of the last sound status. On the eight diagnostic cases it used reasoning to resolve A3/A6, preserved the A7/A8 fast certificates, and remained unresolved or ambiguous in cases where its evidence/proofs did not establish a unique answer. This is not an independent evaluation or a generally optimal policy.

The single-pair conflict-graph prototype initially could not test multi-history value because each ambiguous case had one opposing pair. A separate one-observation development comparison then used 16 validated histories per answer class for A1/A2/A4/A5. Conflict-graph and pairwise selection produced identical guaranteed separation and exact-center exposed/held-out edge elimination in all 20 case-size cells. Neither produced a correct or incorrect certificate. For 640 outcomes per method, each had 160 proven ambiguities and 480 computationally unresolved outcomes. The graph/pairwise timestamp difference at A1 was a frozen tie-break difference, present even with one history per class. This is a negative development result, not a reason to modify the frozen graph or claim the method is ineffective in general.

### Limits and future work

The physical work is synthetic, low-dimensional, and uses bounded-error kinematics and finite validated witness sets. It does not demonstrate VLM ability, real-world perception, robotics performance, complete reachability, or generalization. The human reviewers have not yet established that the rendered evidence is scientifically eligible. Global feasible-history characterization and any future multi-history acquisition study remain future research tasks; no additional physical experiment is planned before the course VLM evaluation is addressed.

## Current data and reviewer status

The active course data are **candidate observations, not yet human-approved evidence**:

- Two opposing synthetic histories: contact (“yes”) and near miss (“no”).
- 180 private source PNG frames per history (360 total); no MP4 is present. The source frames and private manifests/key are human-validation material and must not be exposed as model inputs.
- 130 label-stripped model-visible PNGs: per history E0=1 final frame, E1=16 non-event frames, E2=16 event-spanning frames, and E3=32 chronological E1∪E2 frames.
- E1/E2 have equal frame counts. E0/E1 are intended to be identical across histories; E2 is intended to contain the discriminative event; these remain subject to the unchanged validation criteria.
- `data/synthetic_physics/initial_pair/private/input_manifest.csv` contains private labels and mappings. The engine derives a label-free model request from the validated manifest; do not send this CSV to reviewers or edit it.

Two separate Stage 1 review packages are ready:

- Reviewer 1: [R1 Stage 1 ZIP](</Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R1_stage1.zip>) and [unpacked packet](</Users/nancywu/seeing-enough/data/synthetic_physics/reviewer_packets/reviewer_1_stage1/observations.html>).
- Reviewer 2: [R2 Stage 1 ZIP](</Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R2_stage1.zip>) and [unpacked packet](</Users/nancywu/seeing-enough/data/synthetic_physics/reviewer_packets/reviewer_2_stage1/observations.html>).
- Full-source Stage 2 materials are [R1 Stage 2](</Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R1_stage2_hold_until_stage1_locked.zip>) and [R2 Stage 2](</Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R2_stage2_hold_until_stage1_locked.zip>). Keep both withheld until **both** Stage 1 responses are locked.

No returned reviewer files, `data/review_returns/` archive, or `reviewer_gate_PASS.json` exists. No reviewer has been contacted by this assistant.

### Exact review requirements before inference

1. Two external reviewers independently complete their own observation-only Stage 1 response sheets. Send only R1's Stage 1 packet to Reviewer 1 and only R2's to Reviewer 2. Do not send keys, private source traces, or the other reviewer's packet.
2. Receive both returns, preserve each unchanged, and record SHA-256 digests. Do not reveal full-source materials before both Stage 1 returns are locked.
3. Only then provide each reviewer the corresponding Stage 2 full-source packet. Each reviewer separately assesses event timing, sufficient evidence, negative-answer opportunity coverage, initial/final state matching, and shortcut leakage. Preserve and hash both Stage 2 returns.
4. The pair passes only if both reviewers meet the frozen criteria: E0/E1 insufficient for both histories; E2/E3 sufficient and correctly distinguishing both histories; no unresolved shortcut; complete event coverage; matched scene/state and technical conditions. Disagreement or uncertainty blocks the pair. Researcher annotations do not count as independent review.
5. Create the reviewer PASS gate only from actual, distinct reviewer returns and actual hashes, and only after the frozen eligibility decision passes. The inference runner verifies the response files and digests.
6. The offline technical preflight and tests must pass. Then freeze the config, prompt, manifest, local model checkpoint/revision, decoding settings, and analysis outputs. Real inference still requires separate explicit authorization.

## Model and runtime readiness

Planned baseline: Qwen2.5-VL-7B-Instruct via the local Transformers adapter. The adapter is present but has not been imported or tested with weights. The current machine is Python 3.11.1 on macOS 26.5 arm64 with 24 GiB RAM. PyTorch 2.15.0 is installed, but CUDA and MPS are unavailable; `transformers` and `qwen_vl_utils` are absent; no Qwen checkpoint is in the local Hugging Face cache. The config still has `execution_authorized: false` and `weights_path: null`.

For the initial one-pair core evaluation, the planned independent experiment is **8 requests** (two histories × E0–E3), presenting **130 image frames total** across those requests. At a planning cap of 128 generated tokens per response, that is at most 1,024 generated tokens. E3-source is human-only and creates no model request. The local inference service cost would be $0 per request, but wall-clock duration and actual memory cannot be credibly estimated from this Mac because the checkpoint/backend are absent and the adapter has not been executed. The Qwen artifact is documented at approximately 16.6 GB on disk; this is not a VRAM/RAM sufficiency estimate. No hosted or paid route is configured or authorized.

Current offline tests were previously recorded as passing (60 total in the latest conflict-graph report); this turn did not rerun the full suite. The four conflict-graph unit tests were run during the preceding comparison and passed. All mock outputs stay under `outputs/mock_only/` and must not be reported as empirical results.

## Operational sequence and exact commands

### A. Validate and distribute Stage 1

From the project root:

```bash
cd /Users/nancywu/seeing-enough
unzip -t data/synthetic_physics/review_packages/R1_stage1.zip
unzip -t data/synthetic_physics/review_packages/R2_stage1.zip
```

Manually send each ZIP to its matching external reviewer. Each reviewer completes `response_sheet.csv` independently, saves an unchanged copy, and returns it. Do not send Stage 2 yet.

### B. Lock Stage 1 and then Stage 2

After both Stage 1 returns arrive, store the exact returned files and compute hashes (replace the source paths with the actual returns):

```bash
mkdir -p data/review_returns/R1 data/review_returns/R2
cp /path/to/reviewer1_stage1_return.csv data/review_returns/R1/stage1.csv
cp /path/to/reviewer2_stage1_return.csv data/review_returns/R2/stage1.csv
shasum -a 256 data/review_returns/R1/stage1.csv data/review_returns/R2/stage1.csv
```

Only after both are immutable and hashed, send each reviewer their matching Stage 2 ZIP. Collect and hash `stage2.csv` in the same reviewer-specific directories. Compare responses to the private key only after Stage 2 returns are also locked. Do not create a PASS gate if any criteria fail or remain uncertain.

### C. Preflight and optional mock plumbing

After reviews, run the offline suite and the existing label-free mock path if a final plumbing rerun is useful:

```bash
python3 -m unittest discover -s tests -v
python3 -m src.course_engine.runner --config configs/course_mock_analysis_dry_run.json
python3 -m src.course_analysis.run_analysis \
  --predictions outputs/mock_only/course_mock_analysis_dry_run/analysis_rows.jsonl \
  --out outputs/mock_only/course_mock_analysis_dry_run/analysis_report \
  --frame-manifest data/synthetic_physics/initial_pair/private/input_manifest.csv \
  --mock
```

This produces mock plumbing output only, not a model result.

### D. Real local inference, only after all gates and separate authorization

After the two-reviewer PASS gate exists and the user separately authorizes inference, copy the disabled template to a fresh config, then set `execution_authorized: true`, `weights_path` to an already-present compatible local checkpoint, and `output_dir` to a new directory. Keep `local_files_only: true` and the frozen model ID. Then launch:

```bash
python3 -m src.course_engine.runner \
  --config configs/course_real_run_authorized.json \
  --authorize-real \
  --reviewer-gate data/review_returns/reviewer_gate_PASS.json
```

Analyze only after the run completes:

```bash
python3 -m src.course_analysis.run_analysis \
  --predictions outputs/real_qwen_authorized/analysis_rows.jsonl \
  --out outputs/real_qwen_authorized/analysis_report \
  --frame-manifest data/synthetic_physics/initial_pair/private/input_manifest.csv
```

The first command is **not runnable now** and is intentionally not executed in this handoff. No model weights, GPU, hosted API, or inference may be used until the requirements above and the separate authorization are satisfied.

## Course report outline

1. **Abstract:** leave pending until validation and real outputs.
2. **Introduction:** motivation, identifiability formulation, RQ1–RQ4; distinguish evidence quantity from value.
3. **Related work:** report verified overlap and open distinctions; no novelty claim.
4. **Methods:** synthetic contact/near-miss histories, frozen E0–E3, equal 16-frame E1/E2 budgets, model and prompt, reviewer gates, metrics, pair-level analysis.
5. **Validation and sample flow:** reviewer judgments, eligibility decision, manifest hashes. Pending.
6. **Results:** RQ1 ambiguity recognition; RQ2 E1/E2 and PIS; RQ3 recovery; optional RQ4. Keep all subsections explicitly pending until real evaluation.
7. **Failure analysis:** unsupported guessing, evidence insensitivity, unnecessary abstention, sufficient-evidence errors, invalid/missing responses.
8. **Discussion:** limits of the one-pair case study; cautious embodied-AI/robotics implications.
9. **Future concept:** DEAR as a proposed future framework only, not implemented or evaluated.
10. **Reproducibility and conclusion:** frozen hashes, checkpoint and software metadata, denominators, commands; conclusion pending.

## Presentation outline

1. **Question:** does the model use discriminative physical evidence, not merely more frames?
2. **Identifiability:** two constructed histories and the meaning of ambiguous versus unresolved.
3. **Controlled evidence:** show E0/E1/E2/E3 budgets; mark all evidence labels provisional until review passes.
4. **Validation gate:** two reviewers, two stages, leakage and negative-evidence requirements.
5. **Evaluation plan:** RQ1–RQ3 core, PIS; optional sequential RQ4 separate.
6. **Readiness:** candidate data exists; no independent reviews, compatible Qwen runtime, or authorization yet.
7. **Results:** explicitly “pending” until a valid authorized run; no mock output in the empirical slide.
8. **Limitations and next steps:** one synthetic pair, local machine blocker, and prerequisites.
9. **Future direction:** DEAR conceptual slide, clearly future work.

## Archive note

The multi-history conflict-graph result and outstanding complete-feasible-set questions are recorded as future tasks in [`archive/FUTURE_RESEARCH_TASKS_PHYSICAL_IDENTIFIABILITY.md`](archive/FUTURE_RESEARCH_TASKS_PHYSICAL_IDENTIFIABILITY.md). They are not active experimental work before the course evaluation.
