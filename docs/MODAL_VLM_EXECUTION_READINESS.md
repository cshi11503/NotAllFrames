# Modal VLM execution readiness

Status: **Modal path installed and synthetic-smoke-tested; course inference still unauthorized**. This path leaves the frozen E0–E3 manifest, question, prompt builder, parser, private join, and local logging in the existing course runner. The adapter sends only the frozen prompt, ordered selected image bytes, an opaque request ID, and the pinned model revision. It does not send the private manifest, labels, condition names, reviewer returns, or analysis join.

For the current reviewer intake/locking, Stage 2 release, eligibility gate, and disabled benchmark config, see [Course review and benchmark handoff](COURSE_REVIEW_AND_BENCHMARK_HANDOFF.md). The current state is unchanged: no reviewer returns, no eligibility PASS, and no benchmark inference authorization.

## Independent reviewer handoff

Send each person only their matching archive:

- Reviewer 1: `/Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R1_stage1.zip`
- Reviewer 2: `/Users/nancywu/seeing-enough/data/synthetic_physics/review_packages/R2_stage1.zip`

The matching Desktop copies are under `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_1/` and `/Users/nancywu/Desktop/Seeing_Enough_Manual_Review/Reviewer_2/`.

Both archives were checked with ZIP CRC validation. Each contains 133 files: 130 observation PNGs, `stage1/observations.html`, `stage1/response_sheet.csv`, and `stage1/LOCK_FIRST.txt`. All 130 image links resolve inside the archive. The archives contain no Stage 2 files, hidden answer key, simulator trajectory file, or other reviewer response. The rendered observations themselves are intentionally visible evidence; the claim here concerns hidden labels/trajectory metadata, not hiding the images under review.

Instructions to each reviewer:

1. Keep the two reviewers separate; do not share answers or discuss the packet before submitting.
2. Extract your own ZIP while preserving its folders; open `stage1/observations.html` in a browser.
3. Complete your own `stage1/response_sheet.csv` using only these observations. Do not infer or research the hidden histories.
4. Return only the completed CSV to the researcher. The researcher stores it as `data/review_returns/R1/stage1.csv` or `R2/stage1.csv`, records its SHA-256, and makes the locked copy immutable.
5. Do not send Stage 2 to either reviewer until both Stage 1 responses are returned, checked, and locked. Then send each reviewer only their corresponding Stage 2 archive and collect/hash the separate response.

Useful local commands after the two CSVs arrive:

```sh
mkdir -p data/review_returns/R1 data/review_returns/R2
cp /path/to/R1_completed_stage1.csv data/review_returns/R1/stage1.csv
cp /path/to/R2_completed_stage1.csv data/review_returns/R2/stage1.csv
shasum -a 256 data/review_returns/R1/stage1.csv data/review_returns/R2/stage1.csv
```

Do not compare responses against private labels until both reviewers have completed the required stages. No responses have been fabricated or received here. Current status remains **review gate pending**.

## Modal implementation

- Runner adapter: `src/course_engine/runner.py` (`modal_qwen25_vl`, lazy-loaded after the gates).
- Isolated remote app: `src/course_engine/modal_app.py`.
- Disabled run template: `configs/course_modal_real_run_disabled.template.json` (`execution_authorized` is false).
- Local control-plane pin: `requirements-modal.txt`.
- Remote image pins: `requirements-modal-image.txt` and `requirements-modal-download-image.txt`.
- Frozen Hugging Face repo revision: `cc594898137f460bfe9f0759e9844b3ce807cfb5`.

The existing adapter continues to make one independent E0/E1/E2/E3 request per manifest row. It reuses `make_prompt`, `parse_response`, frame hashes, output schema, checkpointing, and local raw-output log. No answer labels are accepted by the adapter. The existing equal 16-frame E1/E2 validation remains active. The remote worker has one container maximum and accepts up to 32 images per request, matching the frozen manifest's maximum.

### Suggested resource profile

Use one NVIDIA L40S (48 GB marketed; 44.44 GiB visible to CUDA), 4 CPU cores, and 32 GiB host memory. Modal recommends the L40S as an inference starting point and documents its 48 GB VRAM. The Qwen 7B BF16 checkpoint is 16.6 GB on disk; BF16 parameters alone occupy roughly 15.5 GiB before activations, KV cache, and vision inputs. The 32-frame synthetic smoke reached 15.63 GiB allocated and 15.79 GiB reserved, leaving ample observed headroom on this fixed smoke input. Qwen's official Transformers example uses BF16 and the supported `Qwen2_5_VLForConditionalGeneration` path; the adapter uses `torch_dtype="auto"` (the checkpoint config is BF16) and does not force a different attention backend.

The GPU image pins Python 3.11, PyTorch 2.6.0 / torchvision 0.21.0, Transformers 4.51.3, Accelerate 1.6.0, `qwen-vl-utils` 0.0.10, Pillow 11.1.0, and `huggingface_hub` 0.36.2. The separate CPU download image pins `huggingface_hub` 0.30.2. Transformers 4.51.3 documents Qwen2.5-VL and BF16; the GPU image pins built successfully in Modal during the authorized synthetic smoke work below. The adapter uses `torch_dtype="auto"` as the existing local adapter does and does not force a different attention backend. The model load/inference path has now completed synthetic smoke checks; no course observations were used.

Modal recommends storing model weights in a persistent Volume. The version-2 Volume `seeing-enough-qwen-cache` now contains the checkpoint at the pinned revision. CPU-only prefetch completed in **3 min 12 sec**. A second read-only Volume check confirmed the revision marker, all five indexed Safetensors shards, and total shard size **16,584,414,560 bytes**. A GPU worker loaded the model and processor successfully. The checkpoint remains remote; it was not downloaded to the local machine. The deployed app is [seeing-enough-qwen25vl](https://modal.com/apps/nancywu2004/main/deployed/seeing-enough-qwen25vl); it has no active tasks when checked.

### Input transfer and output retrieval

The current manifest has 8 independent requests (two histories × four conditions), 130 image instances total. Summed PNG payload is **813,440 bytes (0.78 MiB)** before transport framing and prompt bytes: E0 12,528; E1 200,588; E2 199,868; E3 400,456 bytes. The request carries image bytes in manifest order, not local file paths. Response text returns synchronously to the runner, which stores raw output and parsed output locally in the configured output directory. The private key and joined analysis rows remain local.

### Synthetic smoke results and cost

Both smoke runs used only deterministic synthetic PNGs generated by the test helper. They did not use frozen observations or the course question. Remote SHA-256 sequences exactly matched local frame order; the remote worker also decoded the expected final-center pixels for all three input sizes. The 32-frame case equals the largest group in the frozen manifest. All six raw outputs parsed as valid core-schema JSON and were written locally; see [the latest smoke log](</Users/nancywu/seeing-enough/outputs/modal_smoke/synthetic_smoke_20261205T014046Z.jsonl>).

| Synthetic input | Model answer | Expected from generated pixels | Generation latency | End-to-end call | Peak allocated / reserved |
| --- | --- | --- | ---: | ---: | ---: |
| 1 image, final square red | Yes | Yes | 2.48 s | 21.55 s (includes cold startup/load) | 15.50 / 15.54 GiB |
| 16 ordered images, final square blue | No | No | 1.52 s | 1.67 s | 15.56 / 15.64 GiB |
| 32 ordered images, final square red | No | Yes | 1.52 s | 1.69 s | 15.63 / 15.79 GiB |

First model+processor load took **21.89 s**; a subsequent cold-container load took **14.82 s**. The repeated 32-frame response indicates a model-side error on this simple smoke prompt despite verified byte order and correctly decoded final pixels. Treat this only as an I/O/runtime smoke failure signal, not as a course result or a scientific measurement.

The authenticated Modal `billing rates` command reports L40S **$1.95/hour**, CPU **$0.0473/core-hour**, and memory **$0.008/GiB-hour**. For this container profile the rate is about **$2.395/hour**. The configured smoke bounds are one 15-minute startup plus three 5-minute calls per app; a second smoke run was also performed. The CPU prefetch timeout is 30 minutes. The failure-free compute ceiling from these configured timeouts for both smoke runs and one prefetch is about **$2.62**, excluding image-build/account-specific charges; actual use was much shorter. This is a projection, not an enforced hard cap. Modal does not provide a hard $5 account-wide cap through the settings inspected; infrastructure rescheduling may still occur despite `retries=0`.

The latest billing summary reports **$6.3546 metered this month and $0 billed** across the account. The initial pre-task summary was $6.2831 metered; the visible cumulative delta is about **$0.0715**, though billing updates are delayed and the summary is account-wide. It showed $5.15 in credit adjustments applied this month, not a remaining-credit balance. The CLI does not expose the available credit balance, so I cannot verify remaining credits. All ephemeral runs are stopped with zero active tasks; the deployed app has zero tasks and no active GPU worker. The persistent checkpoint Volume and deployed scale-to-zero app remain for later gated use.

## Commands, after separate approvals only

The setup and synthetic smoke commands below have been executed under your authorization. The final runner command remains gated by the two-stage reviewer PASS and your separate course-inference authorization.

```sh
# Local control plane (Python 3.11); no model backend is installed locally.
python3.11 -m venv .venv-modal
source .venv-modal/bin/activate
python -m pip install -r requirements-modal.txt

# Already completed: setup, v2 Volume creation, pinned checkpoint prefetch, and verification.
modal run src/course_engine/modal_app.py::prefetch_model
modal run --write-result outputs/modal_checkpoint_audit.json \
  src/course_engine/modal_app.py::verify_model_cache

# Authorized unrelated synthetic smoke (1, 16, and 32 images; no benchmark data):
modal run src/course_engine/modal_app.py::smoke_test

# Deployment completed; no GPU class instance is kept warm while idle.
modal deploy src/course_engine/modal_app.py
```

After both independent Stage 1 and Stage 2 reviews are locked and the frozen eligibility gate is PASS, and after separate approval for real model inference and paid GPU execution:

1. After the review and eligibility gates pass, copy `configs/course_modal_benchmark_pending.json` to `configs/course_modal_benchmark_authorized.json`.
2. In that copy only, change `execution_authorized` to `true`; retain the exact model ID, revision, question, prompt mode, manifest, and E0–E3 selection. Set a fresh `output_dir` for this run.
3. Ensure `data/review_returns/reviewer_gate_PASS.json` exists and verifies actual two-reviewer PASS records and SHA-256s. The runner currently requires the Stage 1 **and** Stage 2 locked return files from both reviewers.
4. Run once, serially:

```sh
source .venv-modal/bin/activate
python3 -m src.course_engine.runner \
  --config configs/course_modal_real_run_authorized.json \
  --authorize-real \
  --reviewer-gate data/review_returns/reviewer_gate_PASS.json
```

For this first run, do not pass `--resume` and do not reuse an output directory containing prior records. If any request fails, stop and inspect the raw log before deciding whether a new authorized retry is warranted; the current runner checkpoints failures as invalid responses and will not automatically retry them.

## Remaining blockers

1. Receive two independent Stage 1 submissions, lock them, then release and complete the corresponding Stage 2 reviews.
2. Apply the frozen eligibility criteria; create the PASS gate only if both reviewers pass.
3. Obtain separate authorization for course benchmark inference and its spending budget.
4. Monitor the first full run against the approved spend/time limit; Modal does not enforce an aggregate $5 cap.
5. Preserve the run config, pinned model revision, source hash, raw outputs, and billing/run logs.

The authorized synthetic checkpoint-download and GPU-smoke actions are recorded in the audit and smoke JSONL outputs. They are separate from course-project evaluation. No frozen course observation was sent to Modal.
