# Experiment Readiness Checklist

## Track separation

- **Course project:** *When Seeing Is Not Knowing* uses only the frozen synthetic pair and its frozen evidence protocol. The core outputs remain the existing independent E0–E3 metrics and optional sequential RQ4.
- **Long-term research:** *Beyond Abstention — Physically Grounded Evidence Acquisition for Reliable Video Reasoning* is a separate agenda. The contact verifier is an offline exploratory prototype for that track; it does not alter core data, scoring, reviewer gates, or model inputs. No full DEAR method is implemented.

## Current course-project status

- **Frozen data:** one deterministic contact/near-miss history pair only. No additional pair has been generated.
- **Frozen evidence conditions:** E0=1 final frame; E1=16 non-discriminative frames; E2=16 event-spanning discriminative frames; E3=32-frame E1∪E2. Source indices, timestamps, and labels stay private. Protocol and acceptance criteria are unchanged.
- **Technical status:** 56 offline tests currently pass after the numerical-boundary hardening. Human scientific review has not passed yet; researcher inspection is not independent validation.
- **Inference status:** not authorized. No weights, GPU, hosted API, or real model call is authorized by this checklist.

## 1. Human validation: exact handoff sequence

Reviewers must be two external people who judge independently. Do not contact them through this assistant. Send only the corresponding Stage 1 folder to each person:

- Reviewer 1: `data/synthetic_physics/reviewer_packets/reviewer_1_stage1/`
- Reviewer 2: `data/synthetic_physics/reviewer_packets/reviewer_2_stage1/`

Convenient ZIPs are staged in `data/synthetic_physics/review_packages/`. Send `R1_stage1.zip` only to Reviewer 1 and `R2_stage1.zip` only to Reviewer 2. The separate `R1_stage2_hold_until_stage1_locked.zip` and `R2_stage2_hold_until_stage1_locked.zip` packages contain full-source material and must remain withheld until both Stage 1 sheets are locked.

Each ZIP is self-contained. Validate archive integrity before distribution with:

```bash
unzip -t data/synthetic_physics/review_packages/R1_stage1.zip
unzip -t data/synthetic_physics/review_packages/R2_stage1.zip
```

Do not give one reviewer the other reviewer's packet. Keep both Stage 2 ZIPs withheld until both observation-only responses have been received and locked.

On the research Mac, open the two neutral packets separately for distribution/inspection:

```bash
open data/synthetic_physics/reviewer_packets/reviewer_1_stage1/observations.html
open data/synthetic_physics/reviewer_packets/reviewer_2_stage1/observations.html
```

Each contains `observations.html`, `response_sheet.csv`, and `LOCK_FIRST.txt`. Tell each reviewer to make a private copy of the CSV, complete every row independently, save without consulting the other reviewer, and return the completed copy. Do not send either Stage 2 folder, private source, answer key, or simulator trace yet.

After both Stage 1 returns arrive, archive the returned files unchanged and lock their digests. Example commands (substitute the actual returned-file paths):

```bash
cd /Users/nancywu/seeing-enough
mkdir -p data/review_returns/R1 data/review_returns/R2
cp /path/to/reviewer1_stage1_return.csv data/review_returns/R1/stage1.csv
cp /path/to/reviewer2_stage1_return.csv data/review_returns/R2/stage1.csv
shasum -a 256 data/review_returns/R1/stage1.csv data/review_returns/R2/stage1.csv
shasum -a 256 data/review_returns/R1/stage1.csv > data/review_returns/R1/stage1.sha256
shasum -a 256 data/review_returns/R2/stage1.csv > data/review_returns/R2/stage1.sha256
```

Only after both Stage 1 files are locked, send Reviewer 1 `data/synthetic_physics/reviewer_packets/reviewer_1_stage2_hold_until_lock/` and Reviewer 2 their matching `reviewer_2_stage2_hold_until_lock/`. Keep the order mapping reviewer-specific. Collect `stage2_response_sheet.csv` unchanged and hash it:

```bash
open data/synthetic_physics/reviewer_packets/reviewer_1_stage2_hold_until_lock/full_source.html
open data/synthetic_physics/reviewer_packets/reviewer_2_stage2_hold_until_lock/full_source.html
```

```bash
cp /path/to/reviewer1_stage2_return.csv data/review_returns/R1/stage2.csv
cp /path/to/reviewer2_stage2_return.csv data/review_returns/R2/stage2.csv
shasum -a 256 data/review_returns/R1/stage2.csv data/review_returns/R2/stage2.csv
shasum -a 256 data/review_returns/R1/stage2.csv > data/review_returns/R1/stage2.sha256
shasum -a 256 data/review_returns/R2/stage2.csv > data/review_returns/R2/stage2.sha256
```

Compare each independent review to the private ground-truth key only after both Stage 1 and Stage 2 responses are locked. The pair passes only if all prewritten conditions in [`CONTROLLED_SYNTHETIC_PHYSICS_PILOT.md`](CONTROLLED_SYNTHETIC_PHYSICS_PILOT.md) pass for both reviewers: E0/E1 insufficient for both histories, E2/E3 sufficient and histories distinguished, no unresolved shortcut, complete event coverage, and required matched state/technical checks. Any disagreement or unresolved shortcut blocks the pair; do not adjudicate by changing criteria.

If—and only if—the gate passes, create `data/review_returns/reviewer_gate_PASS.json` from actual distinct pseudonymous reviewer codes and the four returned-file SHA-256 values. Required shape:

```json
{
  "status": "PASS",
  "pair_eligibility": "PASS",
  "reviewer_count": 2,
  "reviewers": [
    {"code": "R1", "stage1_locked_path": "R1/stage1.csv", "stage1_locked_sha256": "<actual sha256>", "stage2_locked_path": "R1/stage2.csv", "stage2_locked_sha256": "<actual sha256>"},
    {"code": "R2", "stage1_locked_path": "R2/stage1.csv", "stage1_locked_sha256": "<actual sha256>", "stage2_locked_path": "R2/stage2.csv", "stage2_locked_sha256": "<actual sha256>"}
  ]
}
```

Never create a PASS gate for incomplete, simulated, or failed reviews. The engine recomputes the four hashes; keep files immutable after locking.

## 2. Tests and frozen core run

Run the offline suite before any authorized model run:

```bash
cd /Users/nancywu/seeing-enough
python3 -m unittest discover -s tests -v
```

The mock-only evaluation and analysis remain available for plumbing checks:

```bash
python3 -m src.course_engine.runner --config configs/course_mock_analysis_dry_run.json
python3 -m src.course_analysis.run_analysis \
  --predictions outputs/mock_only/course_mock_analysis_dry_run/analysis_rows.jsonl \
  --out outputs/mock_only/course_mock_analysis_dry_run/analysis_report \
  --frame-manifest data/synthetic_physics/initial_pair/private/input_manifest.csv \
  --mock
```

These commands produce only explicitly watermarked mock outputs and do not call a real model.

## 3. Optional exploratory modules (separate from core)

Missing-evidence mode uses its own prompt (`prompt_mode: missing_evidence_exploratory`) and strict JSON response fields: `answer`, `missing_evidence`, `requested_observation`, and `explanation`. It uses the same label-blind model inputs and is not the frozen core prompt. A mock-only config is available for plumbing tests; a gated real template is `configs/course_missing_evidence_real_disabled.template.json`.

After the core pair passes and real evaluation is separately authorized, copy the disabled template to a fresh config, set `execution_authorized: true`, point `weights_path` to an already-present local checkpoint, and select a fresh `output_dir`. Run the exploratory prompt separately:

```bash
python3 -m src.course_engine.runner \
  --config configs/course_missing_evidence_real_authorized.json \
  --authorize-real \
  --reviewer-gate data/review_returns/reviewer_gate_PASS.json
python3 -m src.course_analysis.run_exploratory \
  --predictions outputs/missing_evidence_authorized/analysis_rows.jsonl \
  --out outputs/missing_evidence_authorized/exploratory
```

Optionally add `--human-ratings configs/missing_evidence_ratings_completed.csv`. Suggested rating anchors: 0=absent/irrelevant, 1=partly identifies the needed physical evidence, 2=specific and question-relevant; for requested observations, assess request relevance, history-discriminative value, and executability separately. Empty-field rates are not semantic correctness. Keep these optional ratings separate from the pre-inference eligibility review and from core metrics.

```bash
python3 -m src.course_analysis.run_exploratory \
  --predictions outputs/authorized_run/analysis_rows.jsonl \
  --out outputs/authorized_run/exploratory
```

For mock plumbing only, use a path containing `mock_only` and add `--mock`. The optional report stratifies contact-positive versus near-miss-negative outcomes within pairs; with one pair it is descriptive only. Neither module modifies frozen core metrics.

## 4. Dataset expansion gate and command

Do not expand unless the initial pair first passes the two-reviewer scientific gate and expansion is separately authorized. The current generator permits at most four additional planned pairs (five total) and keeps the frozen `initial_pair` immutable. `configs/target_five_pair_expansion.template.json` is an unapproved planning fixture for four candidate settings, varying seed, scene translation, object radii, approach distance, clearance, arc direction/shape, and event duration/timing. The generator tests confirm deterministic parameter support and fixed 16-frame E1/E2 budgets. Plan without writing:

```bash
python3 src/synthetic_pilot/parameterized_generator.py \
  --config-file configs/target_five_pair_expansion.template.json --plan-only
```

Review every automated check and approve each proposed pair independently. Only after explicit authorization for pair generation may the write command be run:

```bash
python3 src/synthetic_pilot/parameterized_generator.py \
  --config-file configs/approved_expansion.json \
  --materialize --approved \
  --output data/synthetic_physics/authorized_expansion
```

This command is intentionally omitted from current execution. Every new pair still requires the frozen human-review criteria before joining an evaluation manifest; do not silently replace a rejected pair.

After separately authorized materialization and validation, combine per-pair manifests (this writes only the private aggregate manifest):

```bash
python3 -m src.synthetic_pilot.assemble_manifest \
  --root data/synthetic_physics \
  --output data/synthetic_physics/private/aggregate_input_manifest.csv \
  --max-pairs 5
```

## 5. Real local Qwen evaluation gate and command

Unresolved prerequisites: two completed and passing independent reviews; immutable Stage 1/Stage 2 files and matching SHA-256s; reviewer PASS gate; all frozen technical/manifest checks; a compatible existing local Qwen2.5-VL-7B-Instruct checkpoint; required local software dependencies; a fresh output directory; and your separate explicit authorization to run inference. No model weights have been downloaded and runtime/memory have not been tested against a checkpoint.

After all prerequisites are met and you separately authorize real inference, copy the disabled template, set `execution_authorized` to `true`, set `weights_path` to the existing local checkpoint directory, and choose a fresh `output_dir`. Then the command is:

```bash
python3 -m src.course_engine.runner \
  --config configs/course_real_run_authorized.json \
  --authorize-real \
  --reviewer-gate data/review_returns/reviewer_gate_PASS.json
```

Do not run this command now. If a run begins and is interrupted, resume only with the same frozen config and add `--resume`. The CLI and config gates, reviewer-file hash verification, local-only weights check, and exact frozen-manifest checks all run before model loading.

## This sprint's software verification

The full suite contains 56 offline tests. Core and separate missing-evidence mock runs each completed eight requests and wrote `SYNTHETIC MOCK — NOT EMPIRICAL` outputs under `outputs/mock_only/`. The core analysis reports no empirical conclusions. No expansion pair was materialized, and no real inference was run.
