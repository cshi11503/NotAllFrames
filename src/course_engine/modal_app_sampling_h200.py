"""Dedicated, at-most-once Modal worker for the frozen 114 sampling requests.

The worker accepts only opaque request IDs, the frozen prompt, ordered image
bytes, and their hashes. A separate subdirectory in the existing checkpoint
Volume holds durable claims/results; model checkpoint paths are never changed.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import traceback
from io import BytesIO
from pathlib import Path

import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
# Frozen prompt + 16 image placeholders, measured in the bounded H200
# preprocessing attempt before generation. This is text-sequence length, not
# visual-token count; do not borrow it from the logical-negation diagnostic.
EXPECTED_INPUT_TOKENS_16_FRAME_FROZEN_PROMPT = 19309
MODEL_DIR = "/models/Qwen2.5-VL-7B-Instruct"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"
ALLOWLIST_REMOTE = "/root/sampling_baselines_h200_allowlist.json"
RUN_NAMESPACE = "sampling_baselines_v1_recovery_01"
LEDGER_ROOT = Path(f"/models/.seeing_enough_{RUN_NAMESPACE}")

_module_path = Path(__file__).resolve()
_root = _module_path.parents[2]
_allowlist_candidate = _root / "configs/sampling_baselines_h200_allowlist.json"
ALLOWLIST_LOCAL = _allowlist_candidate if _allowlist_candidate.is_file() else None

app = modal.App("seeing-enough-sampling-baselines-h200-sdpa-recovery-01")
model_volume = modal.Volume.from_name(VOLUME_NAME, version=2)
base_image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install(
        "torch==2.6.0", "torchvision==0.21.0", "transformers==4.51.3",
        "accelerate==1.6.0", "qwen-vl-utils==0.0.10", "Pillow==11.1.0",
        "huggingface_hub==0.36.2",
    )
)
if ALLOWLIST_LOCAL is not None:
    base_image = base_image.add_local_file(str(ALLOWLIST_LOCAL), remote_path=ALLOWLIST_REMOTE)


def _atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, allow_nan=False, sort_keys=True)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_result(request_id: str) -> dict | None:
    path = LEDGER_ROOT / "results" / f"{request_id}.json"
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@app.cls(
    image=base_image, gpu="H200", cpu=4, memory=32768,
    max_containers=1, scaledown_window=120, timeout=30,
    startup_timeout=900, retries=0, volumes={VOLUME_MOUNT: model_volume},
)
class SamplingQwen25VLInference:
    """One sequential worker. A committed claim blocks model re-execution."""

    @modal.enter()
    def load_model(self) -> None:
        self.volume = model_volume
        self.model = None
        self.processor = None
        self.init_error = None
        self.runtime = {
            "model_id": MODEL_ID, "expected_revision": MODEL_REVISION,
            "requested_dtype": "bfloat16", "requested_attention": "sdpa",
            "preflight_passed": False,
        }
        try:
            import torch
            from qwen_vl_utils import process_vision_info
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

            self.torch = torch
            self.runtime.update({
                "torch_version": torch.__version__,
                "transformers_version": __import__("transformers").__version__,
                "cuda_available": torch.cuda.is_available(),
            })
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA is unavailable")
            props = torch.cuda.get_device_properties(0)
            self.runtime.update({
                "gpu_name": props.name,
                "gpu_total_memory_gib": props.total_memory / 1024**3,
                "bf16_supported": torch.cuda.is_bf16_supported(),
            })
            if "H200" not in props.name or props.total_memory / 1024**3 < 130:
                raise RuntimeError("Expected H200 with at least 130 GiB")
            if not torch.cuda.is_bf16_supported():
                raise RuntimeError("GPU does not support BF16")
            if ALLOWLIST_LOCAL is None and not Path(ALLOWLIST_REMOTE).is_file():
                raise RuntimeError("The frozen sampling allowlist was not staged in the image")
            allowlist = json.loads(Path(ALLOWLIST_REMOTE).read_text(encoding="utf-8"))
            if allowlist.get("study_id") != "sampling-baselines-v1" or allowlist.get("request_count") != 114 or len(allowlist.get("requests", {})) != 114:
                raise RuntimeError("Sampling remote allowlist must contain exactly 114 opaque IDs")
            for request_id, spec in allowlist["requests"].items():
                if len(request_id) != 24 or spec.get("frame_count") != 16 or len(spec.get("frame_sha256", [])) != 16:
                    raise RuntimeError("Malformed allowlist entry")
            self.allowlist = allowlist["requests"]

            marker = Path(REVISION_MARKER)
            audit_path = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
            if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
                raise RuntimeError("Cached model revision marker is absent or mismatched")
            checkpoint = json.loads(audit_path.read_text(encoding="utf-8"))
            if checkpoint.get("model_id") != MODEL_ID or checkpoint.get("revision") != MODEL_REVISION:
                raise RuntimeError("Existing checkpoint Volume contains a different model revision")
            missing = [x for x in checkpoint.get("weight_shards", []) if not (Path(MODEL_DIR) / x).is_file()]
            if not checkpoint.get("weight_shards") or missing:
                raise RuntimeError(f"Pinned model checkpoint is incomplete: {missing}")

            import time
            load_start = time.perf_counter()
            self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                MODEL_DIR, torch_dtype=torch.bfloat16, device_map="auto",
                local_files_only=True, attn_implementation="sdpa",
            )
            self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
            self.process_vision_info = process_vision_info
            self.runtime["model_load_seconds"] = time.perf_counter() - load_start
            self.runtime["model_revision"] = checkpoint["revision"]
            self.runtime["model_parameter_dtype"] = str(self.model.dtype)
            self.runtime["resolved_text_attention"] = getattr(self.model.config, "_attn_implementation", None)
            visual = getattr(self.model, "visual", None)
            if visual is None:
                visual = getattr(getattr(self.model, "model", None), "visual", None)
            if visual is None or not getattr(visual, "blocks", None):
                raise RuntimeError("Cannot inspect visual attention implementation")
            visual_forward = inspect.getsource(type(visual.blocks[0].attn).forward)
            self.runtime["visual_attention_class"] = type(visual.blocks[0].attn).__name__
            self.runtime["visual_forward_uses_sdpa"] = "scaled_dot_product_attention" in visual_forward
            if self.model.dtype != torch.bfloat16 or self.runtime["resolved_text_attention"] != "sdpa" or not self.runtime["visual_forward_uses_sdpa"]:
                raise RuntimeError("Fail-closed BF16/SDPA validation failed")
            self.runtime["preflight_passed"] = True
            print(json.dumps({"event": "sampling_h200_preflight_passed", **self.runtime}), flush=True)
        except BaseException as exc:
            self.init_error = {"error_type": type(exc).__module__ + "." + type(exc).__name__,
                               "message": str(exc), "traceback": traceback.format_exc()}
            import sys
            print(json.dumps({"event": "sampling_h200_initialization_failed", "error": self.init_error,
                              "runtime": self.runtime}, ensure_ascii=False), file=sys.stderr, flush=True)

    @modal.method()
    def infer(self, request_id: str, prompt: str, image_bytes: list[bytes], expected_hashes: list[str]) -> str:
        if not self.runtime.get("preflight_passed"):
            return json.dumps({"ok": False, "error": self.init_error or {"error_type": "InitializationError", "message": "preflight failed"}, "diagnostics": self.runtime})
        allow = self.allowlist.get(request_id)
        if allow is None:
            return json.dumps({"ok": False, "error": {"error_type": "AllowlistError", "message": "Request ID is not in the 114-ID allowlist"}})
        if len(image_bytes) != 16 or len(expected_hashes) != 16 or allow.get("frame_sha256") != expected_hashes:
            return json.dumps({"ok": False, "error": {"error_type": "InputIntegrityError", "message": "Frame count/order differs from frozen allowlist"}})
        received_hashes = [_sha(b) for b in image_bytes]
        if received_hashes != expected_hashes:
            return json.dumps({"ok": False, "error": {"error_type": "InputIntegrityError", "message": "Received image bytes differ from frozen hashes"}})

        model_ledger = LEDGER_ROOT / "claims" / f"{request_id}.json"
        result_path = LEDGER_ROOT / "results" / f"{request_id}.json"
        self.volume.reload()
        cached = _read_result(request_id)
        if cached is not None:
            cached["cached_result"] = True
            return json.dumps(cached, ensure_ascii=False, allow_nan=False)
        model_ledger.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(str(model_ledger), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return json.dumps({"ok": False, "error": {"error_type": "ClaimedNoResult", "message": "Request has a durable claim but no result; refusing duplicate model execution"}})
        with os.fdopen(fd, "w", encoding="utf-8") as claim:
            json.dump({"request_id": request_id, "frame_sha256": received_hashes,
                       "state": "claimed_before_model_execution"}, claim, sort_keys=True)
            claim.write("\n")
            claim.flush()
            os.fsync(claim.fileno())
        self.volume.commit()

        preprocess_diagnostics: dict = {}
        try:
            from PIL import Image
            import time
            images, image_sizes = [], []
            for payload in image_bytes:
                with Image.open(BytesIO(payload)) as opened:
                    image_sizes.append(list(opened.size))
                    images.append(opened.convert("RGB"))
            messages = [{"role": "user", "content": [
                *[{"type": "image", "image": image} for image in images],
                {"type": "text", "text": prompt},
            ]}]
            prep_start = time.perf_counter()
            templated = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            image_inputs, video_inputs = self.process_vision_info(messages)
            cpu_inputs = self.processor(text=[templated], images=image_inputs, videos=video_inputs,
                                        padding=True, return_tensors="pt")
            preprocess_seconds = time.perf_counter() - prep_start
            input_shapes, tensor_dtypes, tensor_hashes = {}, {}, {}
            for key, value in cpu_inputs.items():
                if hasattr(value, "shape"):
                    input_shapes[key] = list(value.shape)
                    tensor_dtypes[key] = str(value.dtype)
                    tensor_hashes[key] = hashlib.sha256(value.detach().contiguous().numpy().tobytes()).hexdigest()
            grid = cpu_inputs.get("image_grid_thw")
            grid_values = grid.tolist() if grid is not None else None
            merge_size = int(getattr(getattr(self.model.config, "vision_config", None), "spatial_merge_size", 2))
            visual_tokens = sum(int(t) * int(h) * int(w) // (merge_size ** 2) for t, h, w in grid_values) if grid_values else None
            input_token_count = int(cpu_inputs["input_ids"].shape[-1])
            attention_dims = list(cpu_inputs["attention_mask"].shape) if "attention_mask" in cpu_inputs else None
            preprocess_diagnostics = {
                "input_frame_count": len(image_bytes), "input_image_sizes": image_sizes,
                "received_frame_sha256": received_hashes,
                "processor_tensor_shapes": input_shapes, "processor_tensor_dtypes": tensor_dtypes,
                "processor_tensor_sha256": tensor_hashes,
                "image_grid_thw": grid_values, "visual_token_count": visual_tokens,
                "total_input_token_count": input_token_count,
                "attention_mask_dimensions": attention_dims,
                "preprocess_seconds": preprocess_seconds,
            }
            if (image_sizes != [[1280, 720]] * 16
                    or grid_values != [[1, 52, 92]] * 16
                    or input_shapes.get("pixel_values") != [76544, 1176]
                    or input_shapes.get("input_ids") != [1, EXPECTED_INPUT_TOKENS_16_FRAME_FROZEN_PROMPT]
                    or input_shapes.get("attention_mask") != [1, EXPECTED_INPUT_TOKENS_16_FRAME_FROZEN_PROMPT]
                    or visual_tokens != 19136):
                raise RuntimeError("Actual processed input differs from the frozen 16-frame E2 reference; generation was not started")
            inputs = cpu_inputs.to(self.model.device)
            torch = self.torch
            torch.cuda.synchronize()
            allocated_before = torch.cuda.memory_allocated() / 1024**3
            torch.cuda.reset_peak_memory_stats()
            infer_start = time.perf_counter()
            generated = self.model.generate(**inputs, max_new_tokens=128)
            torch.cuda.synchronize()
            inference_seconds = time.perf_counter() - infer_start
            output_tokens = int(generated.shape[-1] - inputs.input_ids.shape[-1])
            last_token_id = int(generated[0, -1].item())
            eos_ids = self.model.generation_config.eos_token_id
            eos_ids = {int(eos_ids)} if isinstance(eos_ids, int) else {int(x) for x in (eos_ids or [])}
            if output_tokens >= 128:
                termination = "max_new_tokens"
            elif last_token_id in eos_ids:
                termination = "eos_token"
            else:
                termination = "stopped_before_max; exact cause unavailable without changing generation return settings"
            raw = self.processor.batch_decode(generated[:, inputs.input_ids.shape[-1]:],
                                              skip_special_tokens=True,
                                              clean_up_tokenization_spaces=False)[0]
            result = {
                "ok": True, "request_id": request_id, "raw_output": raw,
                "diagnostics": {
                    **self.runtime, "request_id": request_id,
                    **preprocess_diagnostics,
                    "generated_token_count": output_tokens,
                    "last_generated_token_id": last_token_id,
                    "generation_termination": termination,
                    "preprocess_seconds": preprocess_seconds,
                    "inference_seconds": inference_seconds,
                    "allocated_gib_before_generation": allocated_before,
                    "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                    "peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
                    "frame_order": "input list order; verified against ordered allowlist hashes",
                },
            }
        except BaseException as exc:
            result = {"ok": False, "request_id": request_id,
                      "error": {"error_type": type(exc).__module__ + "." + type(exc).__name__,
                                "message": str(exc), "traceback": traceback.format_exc()},
                      "diagnostics": {**self.runtime, **preprocess_diagnostics,
                                      "request_id": request_id,
                                      "received_frame_sha256": received_hashes}}
            import sys
            print(json.dumps({"event": "sampling_h200_inference_failed", "request_id": request_id,
                              "error": result["error"]}, ensure_ascii=False), file=sys.stderr, flush=True)
        _atomic_json(result_path, result)
        self.volume.commit()
        return json.dumps(result, ensure_ascii=False, allow_nan=False)


@app.function(
    image=modal.Image.debian_slim(python_version="3.11"), cpu=0.25,
    memory=256, timeout=15, retries=0,
    volumes={VOLUME_MOUNT: model_volume},
)
def lookup_committed_result(request_id: str) -> str | None:
    """Read-only lookup for recovering an already-committed result; never infers."""
    model_volume.reload()
    value = _read_result(request_id)
    return json.dumps(value, ensure_ascii=False, allow_nan=False) if value is not None else None

