# Endpoint Compatibility Audit — Geometry Pilot

Audit date: 2026-12-06. Static/source-level inspection only; no GPU, remote submission, model request, or dependency installation.

## Target configuration

- Qwen/Qwen2.5-VL-7B-Instruct revision: `cc594898137f460bfe9f0759e9844b3ce807cfb`
- Existing H200 deployment: BF16, SDPA, pinned environment.
- Conditions require image+text (Visual-only), text only (Geometry-only), and image+text+structured text (Geometry-augmented).

## Findings

The existing endpoint code paths in `src/course_engine/modal_app_expanded_h200.py`, `src/course_engine/modal_app_sampling_h200.py`, and the older `src/course_engine/modal_app.py` are not reusable as-is. Their inference methods reject empty image inputs or enforce fixed image counts. The sampling endpoint expects 16 images; primary endpoints construct image content and invoke `process_vision_info` for visual payloads. There is no geometry-pilot remote adapter or 24-ID allowlist.

The local `Qwen25VLLocalAdapter` in `src/course_engine/runner.py` has a conceptual text-only route when `ordered_frame_paths` is empty, but it loads model dtype automatically and is not the frozen remote BF16/H200 runtime. It does not establish deployed compatibility.

Static inspection of official Transformers 4.51.3 Qwen2.5-VL source shows `Qwen2_5_VLProcessor.__call__` declares optional `images=None` and `videos=None`, forwards text to tokenization, and conditionally prepares vision inputs. The Qwen model forward signatures make visual tensors optional. `qwen-vl-utils.process_vision_info` has a no-visual-input path returning no image/video items. This supports a likely text-only route in the library, but does not prove that the exact mounted processor, tokenizer chat template, remote function wrapper, attention-mask handling, or generation method works end-to-end.

Official source references:

- [Transformers 4.51.3 Qwen2.5-VL processor](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen2_5_vl/processing_qwen2_5_vl.py)
- [Transformers 4.51.3 Qwen2.5-VL model](https://github.com/huggingface/transformers/blob/v4.51.3/src/transformers/models/qwen2_5_vl/modeling_qwen2_5_vl.py)

## Offline tests and limits

Command run: `python3 -m unittest discover -s method_dev/geometry_guided_v1/tests -v`  
Result: 8 tests passed. These tests cover geometry tracking, deterministic selection, condition prompt/schema consistency, and frozen manifest alignment. They do **not** mock the Modal endpoint, instantiate the pinned processor, or verify text-only `input_ids`, attention masks, device transfer, generation, or parsing through that endpoint.

The local Python environment has Torch 2.15 but no Transformers, qwen-vl-utils, Hugging Face tokenizer cache, or pinned checkpoint package environment. No dependencies were installed and no checkpoint was opened or downloaded.

## Required versioned implementation before execution

Add an isolated geometry-pilot adapter that:

1. accepts only the three frozen condition values and exactly the 24 frozen request IDs;
2. serializes only allowlisted prompt/question/model input fields and, for visual conditions, the corresponding ordered RGB image bytes;
3. supplies `images=None` and `videos=None` for Geometry-only without a dummy image;
4. records processor keys/shapes, input token counts, visual token metadata when present, generation arguments, raw output, and parser status;
5. verifies BF16, model revision, SDPA, H200, and max-new-token cap before generation;
6. returns structured errors and rejects duplicate IDs; and
7. has mocked tests for all three modalities and the no-label/no-private-metadata contract.

No live smoke test is currently justified as a prerequisite from the static library API alone. If a reviewer later requires an endpoint-level live smoke, it must be proposed separately with its own request count, runtime and cost, and must use unrelated synthetic text-only content. It is not authorized by this audit.
