# Inference Resource Plan (Not Authorized)

**No weights have been downloaded and no GPU has been allocated.** This is a planning estimate, not a measured benchmark.

## Candidate baseline

`Qwen/Qwen2.5-VL-7B-Instruct` is the planned open-weight baseline. The Hugging Face repository currently lists a 16.6 GB model artifact and provides Transformers/vLLM examples; Transformers documentation shows multi-image and video inputs. Actual working memory depends on precision, image resolution, number of frames, attention backend, and batch size. [Model repository](https://huggingface.co/Qwen/Qwen2.5-VL-7B-Instruct) · [Transformers Qwen2.5-VL docs](https://huggingface.co/docs/transformers/main/model_doc/qwen2_5_vl) · [Technical report](https://arxiv.org/abs/2502.13923)

## Initial two-pair upper bound (if approved later)

- Four videos × (E0, E1, E2, and up to 8 reviewed E3-model conditions) = **44 independent turns** if every candidate passes external review. E3-source yields zero model turns.
- Optional sequential revision adds 8 E1/E2 turns across four video sessions. These are a separate evaluation mode and are not included in the 44 independent turns.
- At 448×448 RGB, the BF16 input tensor alone is approximately 1.15 MiB/frame: about 9.2/18.4/36.8/73.5 MiB for 8/16/32/64 frames. This excludes weights, patch tokens, activations, KV cache, allocator overhead, and runtime-specific memory. See [`E3_PREPROCESSING_AND_MEMORY.md`](E3_PREPROCESSING_AND_MEMORY.md).
- Reserve roughly 128 generated tokens per request for the structured response only as an initial planning value. Latency, memory, and cost require an approved measured run.

## Hardware planning

The model repository lists 16.6 GB of artifacts on disk. No dependable VRAM estimate is given: actual inference memory depends on backend, precision, visual tokenization, resolution, and frame count. After explicit user approval only, profile batch size one at each budget and report peak allocated/reserved memory, latency, and token count. No 24 GB guarantee is asserted. CPU-only inference and quantization are not selected.

Hosted adapters remain disabled; credentials, paid requests, weight downloads, GPU allocation, and inference have not been used. Any model execution needs separate explicit approval after the initial scientific and technical gates.

## Local environment readiness check (metadata only)

Checked without importing or loading model weights: Python 3.11.1 on macOS 26.5 arm64, 24 GiB system RAM; PyTorch 2.15.0 is installed, but `torch.backends.mps.is_available()` and `torch.cuda.is_available()` are both false. `transformers` and `qwen_vl_utils` are not installed. Pillow 10.4.0 and matplotlib 3.11.2 are installed. The Hugging Face cache contains no Qwen2.5-VL-7B checkpoint directory. Thus the configured local Qwen adapter cannot run in the current environment; this check did not inspect weights or allocate an accelerator. A compatible local checkpoint, runtime dependencies, and a supported compute device or separately validated CPU plan remain unresolved prerequisites.
