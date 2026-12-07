# Course Experiment Engine

## Offline dry run

The only run performed in this sprint uses `MockAdapter`; it is synthetic plumbing output, not a model result. It evaluated eight request records (two histories × E0–E3), returned the same fixed mock “Insufficient Evidence” payload, and performed no model imports, checkpoint loads, GPU allocation, or network calls.

```bash
python3 src/course_engine/runner.py --config configs/course_mock_dry_run.json
```

For a bounded smoke run, add `--max-requests 2`. Resume a partial run with the same config and `--resume`. The raw append-only log is the source of truth; a resume repairs the prediction mirror from the raw log and checks the config hash.

Outputs are written under `outputs/mock_dry_run/`:

- `raw_outputs.jsonl`: request ID, model ID, prompt hash/version, input frame count, raw response, parsed response, timing, and mock flag. No condition or ground-truth fields.
- `predictions.jsonl`: normalized prediction schema only. No condition or ground-truth fields.
- `analysis_rows.jsonl`: private post-run join with pair/history IDs, condition, answerability, ground-truth label, prediction, `frame_count`, and semicolon-joined absolute `frame_paths`. This file is written only once all manifest requests have outputs. Do not distribute it as a blinded reviewer packet.
- `checkpoint.json` and `run_config.json`: completed request IDs and config hash.

The analyzer can consume `analysis_rows.jsonl` directly. E1 and E2 frame budgets can be checked from `frame_count`; qualitative cards can use `frame_paths`.

## Real local Qwen adapter: prepared, gated, not executed

`Qwen25VLLocalAdapter` is lazy. It imports Transformers, qwen-vl-utils, and PyTorch only after all guards pass, uses the official Qwen2.5-VL chat pattern (processor chat template, `process_vision_info`, processor tensors, `model.generate`, trim prompt tokens, `batch_decode`), and sets `local_files_only=True` for both model and processor loads. It only receives local model-visible PNG paths. Model-card call shape is documented by the [official Qwen2.5-VL-7B-Instruct model card](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct).

The adapter requires **all** of the following before backend import or weight loading:

1. CLI `--authorize-real`.
2. Config `execution_authorized: true`.
3. CLI `--reviewer-gate PATH` to a JSON file with `status: PASS`, `pair_eligibility: PASS`, `reviewer_count: 2`, and two distinct reviewer records. Each record must include a unique `code`, Stage 1/Stage 2 locked response file paths, and their 64-character SHA-256 values. Paths may be absolute or relative to the gate JSON. The runner verifies that the files exist and recomputes each digest; it does not trust supplied hash strings.
4. Config `weights_path` naming an existing local directory and `local_files_only: true`.
5. Config `model_id: Qwen/Qwen2.5-VL-7B-Instruct`.

Before any backend import, the engine also rejects manifests that do not contain exactly two opposite histories per pair, all E0–E3 conditions, frozen frame budgets (1/16/16/32), the exact frozen E1/E2 indices, byte-identical E0/E1 observations, at least one changed E2 frame hash across the opposite histories, E2 covering the frozen event window, and E3 equal to chronological E1∪E2. It verifies each model-visible frame against its manifest SHA-256.

The supplied `configs/course_real_run_disabled.template.json` intentionally does **not** pass those guards (`execution_authorized` is false and `weights_path` is null). No reviewer PASS file exists. The exact launch command after reviewers pass and the user separately authorizes local inference is:

```bash
python3 src/course_engine/runner.py \
  --config configs/course_real_run_disabled.template.json \
  --authorize-real \
  --reviewer-gate /absolute/path/to/reviewer_gate_PASS.json
```

Before executing that command, set the template’s `execution_authorized` to `true`, `weights_path` to the already-downloaded local checkpoint directory, and `output_dir` to a new run directory; create the gate file only from completed independent reviews. The adapter has **not** been imported or exercised, and model, processor, image preprocessing, memory use, and generation behavior remain untested until a separately authorized run. Resume a genuinely started run by adding `--resume` to the same command. Do not run the real command while the current gate/config remains pending.

## Interfaces and safety

Every model request is a frozen allowlist: opaque request ID, question, ordered model-visible frame paths, prompt, and prompt version. The private manifest is used to make a separate analysis join; labels and condition names do not enter the request, prompt, raw output record, or predictions file. Independent conditions each use a fresh one-turn request. Sequential RQ4 remains separate and is not implemented in this runner.

Malformed or ambiguous answers become `invalid_response`; explicit “Insufficient Evidence” normalizes to `insufficient_evidence`. Missing optional confidence/evidence details are retained as null/empty fields and do not change the answer. No retries are automatic. Raw errors remain auditable and the checkpoint supports resuming outstanding requests.
