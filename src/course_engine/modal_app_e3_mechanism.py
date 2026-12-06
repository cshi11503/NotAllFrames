"""Isolated H200 runner for the preapproved 48-request E3 mechanism study.

The model call is intentionally identical to the frozen primary call. This app
adds diagnostics around preprocessing and generation without changing kwargs.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import time
import traceback
from io import BytesIO
from pathlib import Path

import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
MODEL_DIR = "/models/Qwen2.5-VL-7B-Instruct"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
REMOTE_ALLOWLIST = "/root/e3_mechanism_allowlist.json"

_path = Path(__file__).resolve()
_candidate = _path.parents[2] / "outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/e3_mechanism_allowlist.json" if len(_path.parents) > 2 else None
LOCAL_ALLOWLIST = _candidate if _candidate and _candidate.is_file() else None

app = modal.App("seeing-enough-e3-mechanism-h200-sdpa")
volume = modal.Volume.from_name(VOLUME_NAME, version=2)
image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install(
        "torch==2.6.0", "torchvision==0.21.0", "transformers==4.51.3",
        "accelerate==1.6.0", "qwen-vl-utils==0.0.10", "Pillow==11.1.0",
        "huggingface_hub==0.36.2",
    )
)
if LOCAL_ALLOWLIST is not None:
    image = image.add_local_file(str(LOCAL_ALLOWLIST), remote_path=REMOTE_ALLOWLIST)


@app.cls(
    image=image, gpu="H200", cpu=4, memory=32768, max_containers=1,
    scaledown_window=120, timeout=300, startup_timeout=900, retries=0,
    volumes={VOLUME_MOUNT: volume},
)
class E3MechanismDiagnostic:
    @modal.enter()
    def initialize(self) -> None:
        self.runtime: dict = {
            "model_id": MODEL_ID, "expected_revision": MODEL_REVISION,
            "requested_dtype": "bfloat16", "requested_attention": "sdpa",
            "preflight_passed": False,
        }
        self.seen: set[str] = set()
        try:
            import torch
            import transformers
            from qwen_vl_utils import process_vision_info
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

            self.torch = torch
            self.runtime.update({"torch_version": torch.__version__,
                                 "transformers_version": transformers.__version__,
                                 "cuda_available": torch.cuda.is_available(),
                                 "bf16_supported": torch.cuda.is_bf16_supported()})
            if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
                raise RuntimeError("CUDA/BF16 preflight failed")
            props = torch.cuda.get_device_properties(0)
            self.runtime.update({"gpu_name": props.name, "gpu_total_memory_gib": props.total_memory / 1024**3})
            if "H200" not in props.name or props.total_memory / 1024**3 < 130:
                raise RuntimeError(f"Expected H200 >=130 GiB; got {props.name}, {props.total_memory/1024**3:.2f} GiB")

            allowlist_obj = json.loads(Path(REMOTE_ALLOWLIST).read_text())
            if allowlist_obj.get("request_count") != 48 or len(allowlist_obj.get("requests", {})) != 48:
                raise RuntimeError("Mechanism allowlist must contain exactly the 48 frozen diagnostic IDs")
            self.allowlist = allowlist_obj["requests"]
            marker = Path(MODEL_DIR) / ".seeing_enough_revision"
            audit_path = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
            if not marker.is_file() or marker.read_text().strip() != MODEL_REVISION:
                raise RuntimeError("Cached checkpoint revision marker mismatch")
            audit = json.loads(audit_path.read_text())
            if audit.get("model_id") != MODEL_ID or audit.get("revision") != MODEL_REVISION:
                raise RuntimeError("Checkpoint audit does not match pinned model revision")
            if any(not (Path(MODEL_DIR) / shard).is_file() for shard in audit.get("weight_shards", [])):
                raise RuntimeError("Checkpoint has missing weight shards")

            started = time.perf_counter()
            self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                MODEL_DIR, torch_dtype=torch.bfloat16, device_map="auto",
                local_files_only=True, attn_implementation="sdpa",
            )
            self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
            self.vision = process_vision_info
            self.runtime["model_load_seconds"] = time.perf_counter() - started
            self.runtime["model_revision"] = audit["revision"]
            self.runtime["model_parameter_dtype"] = str(self.model.dtype)
            self.runtime["resolved_text_attention"] = getattr(self.model.config, "_attn_implementation", None)
            visual = getattr(self.model, "visual", None) or getattr(getattr(self.model, "model", None), "visual", None)
            if visual is None or not getattr(visual, "blocks", None):
                raise RuntimeError("Cannot inspect visual attention class")
            attention = visual.blocks[0].attn
            self.runtime["visual_attention_class"] = type(attention).__name__
            self.runtime["visual_forward_uses_sdpa"] = "scaled_dot_product_attention" in inspect.getsource(type(attention).forward)
            self.runtime["vision_spatial_merge_size"] = getattr(getattr(self.model.config, "vision_config", None), "spatial_merge_size", None)
            if (self.model.dtype != torch.bfloat16 or self.runtime["resolved_text_attention"] != "sdpa"
                    or not self.runtime["visual_forward_uses_sdpa"]):
                raise RuntimeError("Fail-closed BF16/SDPA verification failed")
            self.runtime["preflight_passed"] = True
            print(json.dumps({"event": "mechanism_preflight_passed", **self.runtime}), flush=True)
        except BaseException as exc:
            self.init_error = {"error_type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
            import sys
            print(json.dumps({"event": "mechanism_initialization_failed", "error": self.init_error,
                              "runtime": self.runtime}), file=sys.stderr, flush=True)

    @staticmethod
    def _tensor_hash(tensor) -> str:
        import torch
        value = tensor.detach().contiguous().cpu()
        raw = value.view(torch.uint8).numpy().tobytes()
        header = f"{value.dtype}|{tuple(value.shape)}|".encode()
        return hashlib.sha256(header + raw).hexdigest()

    @modal.method()
    def infer(self, request_id: str, prompt: str, image_bytes: list[bytes], expected_hashes: list[str]) -> str:
        if not self.runtime.get("preflight_passed"):
            return json.dumps({"ok": False, "error": getattr(self, "init_error", {
                "error_type": "InitializationError", "message": "Preflight did not pass", "traceback": ""}),
                "diagnostics": self.runtime})
        if request_id not in self.allowlist:
            return json.dumps({"ok": False, "error": {"error_type": "AllowlistError", "message": "ID not in 48-request allowlist"}})
        if request_id in self.seen:
            return json.dumps({"ok": False, "error": {"error_type": "DuplicateRequestError", "message": "Request already attempted"}})
        self.seen.add(request_id)
        spec = self.allowlist[request_id]
        if spec.get("frame_sha256") != expected_hashes or spec.get("frame_count") != len(image_bytes):
            return json.dumps({"ok": False, "error": {"error_type": "AllowlistInputMismatch", "message": "Frame list differs from allowlist"}})
        try:
            received_hashes = [hashlib.sha256(b).hexdigest() for b in image_bytes]
            if received_hashes != expected_hashes:
                raise ValueError("Received image bytes/order do not match manifest hashes")
            from PIL import Image
            images = []
            for payload in image_bytes:
                with Image.open(BytesIO(payload)) as image:
                    images.append(image.convert("RGB"))
            messages = [{"role": "user", "content": [
                *[{"type": "image", "image": image} for image in images],
                {"type": "text", "text": prompt},
            ]}]
            templated = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            image_inputs, video_inputs = self.vision(messages)
            cpu_inputs = self.processor(text=[templated], images=image_inputs, videos=video_inputs,
                                        padding=True, return_tensors="pt")
            grids = cpu_inputs.get("image_grid_thw")
            grid_rows = grids.detach().cpu().tolist() if grids is not None else None
            pixel = cpu_inputs.get("pixel_values")
            pixel_meta = None if pixel is None else {
                "shape": list(pixel.shape), "dtype": str(pixel.dtype), "device_before_transfer": str(pixel.device),
                "sha256_dtype_shape_and_bytes": self._tensor_hash(pixel),
            }
            ids = cpu_inputs.get("input_ids")
            mask = cpu_inputs.get("attention_mask")
            input_ids_shape = list(ids.shape) if ids is not None else None
            total_input_tokens = int(ids.numel()) if ids is not None else None
            attention_shape = list(mask.shape) if mask is not None else None
            merge = self.runtime.get("vision_spatial_merge_size")
            merged_visual_tokens = None
            patch_grid_cells = None
            if grid_rows:
                patch_grid_cells = sum(int(t) * int(h) * int(w) for t, h, w in grid_rows)
                if merge:
                    merged_visual_tokens = sum((int(t) * int(h) * int(w)) // (int(merge) ** 2)
                                               for t, h, w in grid_rows)
            inputs = cpu_inputs.to(self.model.device)
            torch = self.torch
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            started = time.perf_counter()
            # Identical inference call and generation kwargs to the frozen run.
            generated = self.model.generate(**inputs, max_new_tokens=128)
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - started
            generated_ids = generated[0][len(inputs.input_ids[0]):]
            generated_token_count = int(generated_ids.numel())
            eos = self.model.generation_config.eos_token_id
            eos_ids = set(eos if isinstance(eos, list) else ([eos] if eos is not None else []))
            last_token = int(generated_ids[-1]) if generated_token_count else None
            if last_token is not None and last_token in eos_ids:
                termination = "eos_token"
            elif generated_token_count >= 128:
                termination = "max_new_tokens"
            else:
                termination = "other_or_unknown_stop"
            raw = self.processor.batch_decode([generated_ids], skip_special_tokens=True,
                                              clean_up_tokenization_spaces=False)[0]
            return json.dumps({"ok": True, "raw_output": raw, "diagnostics": {
                **self.runtime, "request_id": request_id, "input_frame_count": len(image_bytes),
                "received_frame_sha256": received_hashes,
                "source_frame_resolution_per_frame": [list(image.size) for image in images],
                "source_resolutions_unique": sorted({tuple(image.size) for image in images}),
                "image_grid_thw": grid_rows, "patch_grid_cells": patch_grid_cells,
                "spatial_merge_size": merge, "merged_visual_token_count_architecture_derived": merged_visual_tokens,
                "input_ids_shape": input_ids_shape, "total_input_tokens": total_input_tokens,
                "attention_mask_shape": attention_shape, "pixel_values": pixel_meta,
                "generated_token_count": generated_token_count, "generation_termination": termination,
                "last_generated_token_id": last_token, "inference_seconds": elapsed,
                "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                "peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
                "gpu_free_memory_after_gib": torch.cuda.mem_get_info(0)[0] / 1024**3,
            }}, ensure_ascii=False, allow_nan=False)
        except BaseException as exc:
            error = {"error_type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
            import sys
            print(json.dumps({"event": "mechanism_inference_failed", "request_id": request_id,
                              "error": error}), file=sys.stderr, flush=True)
            return json.dumps({"ok": False, "error": error,
                               "diagnostics": {**self.runtime, "request_id": request_id,
                                               "input_frame_count": len(image_bytes)}})
