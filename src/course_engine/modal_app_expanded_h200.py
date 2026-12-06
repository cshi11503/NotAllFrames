"""Dedicated, serial H200/SDPA application for the frozen 19-pair expansion.

The application receives only an opaque request ID, the frozen prompt, ordered
image bytes, and ordered public SHA-256 values. It never sees the private key,
answer labels, condition, pair ID, or physical metadata.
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
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"
ALLOWLIST_REMOTE = "/root/expanded_primary_h200_allowlist.json"

# Modal imports this module both on the submitting workstation and inside the
# deployed container. Only the workstation has the repository layout needed to
# stage a local file; the remote image already contains the staged allowlist.
_module_path = Path(__file__).resolve()
_candidate_allowlist = (
    _module_path.parents[2] / "configs/expanded_primary_h200_allowlist.json"
    if len(_module_path.parents) > 2 else None
)
ALLOWLIST_LOCAL = _candidate_allowlist if _candidate_allowlist and _candidate_allowlist.is_file() else None

app = modal.App("seeing-enough-expanded-primary-h200-sdpa")
model_volume = modal.Volume.from_name(VOLUME_NAME, version=2)
base_image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        "transformers==4.51.3",
        "accelerate==1.6.0",
        "qwen-vl-utils==0.0.10",
        "Pillow==11.1.0",
        "huggingface_hub==0.36.2",
    )
)
if ALLOWLIST_LOCAL is not None:
    base_image = base_image.add_local_file(str(ALLOWLIST_LOCAL), remote_path=ALLOWLIST_REMOTE)


@app.cls(
    image=base_image,
    gpu="H200",
    cpu=4,
    memory=32768,
    max_containers=1,
    scaledown_window=120,
    timeout=300,
    startup_timeout=900,
    retries=0,
    volumes={VOLUME_MOUNT: model_volume},
)
class ExpandedQwen25VLInference:
    """One model-loaded worker; calls are serialized and request IDs are at-most-once."""

    @modal.enter()
    def load_model(self) -> None:
        self.model = None
        self.processor = None
        self.process_vision_info = None
        self.seen_request_ids: set[str] = set()
        self.runtime = {
            "model_id": MODEL_ID,
            "expected_revision": MODEL_REVISION,
            "requested_dtype": "bfloat16",
            "requested_attention": "sdpa",
            "cuda_available": False,
            "gpu_name": None,
            "gpu_total_memory_gib": None,
            "bf16_supported": False,
            "model_parameter_dtype": None,
            "resolved_text_attention": None,
            "visual_attention_class": None,
            "visual_forward_uses_sdpa": False,
            "model_revision": None,
            "model_load_seconds": None,
            "preflight_passed": False,
        }
        try:
            import torch
            from qwen_vl_utils import process_vision_info
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

            self.torch = torch
            self.runtime["torch_version"] = torch.__version__
            self.runtime["transformers_version"] = __import__("transformers").__version__
            self.runtime["cuda_available"] = torch.cuda.is_available()
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA is unavailable")
            props = torch.cuda.get_device_properties(0)
            self.runtime["gpu_name"] = props.name
            self.runtime["gpu_total_memory_gib"] = props.total_memory / 1024**3
            self.runtime["bf16_supported"] = torch.cuda.is_bf16_supported()
            if "H200" not in props.name or self.runtime["gpu_total_memory_gib"] < 130:
                raise RuntimeError(f"Expected H200 with >=130 GiB; got {props.name}, {self.runtime['gpu_total_memory_gib']:.2f} GiB")
            if not self.runtime["bf16_supported"]:
                raise RuntimeError("H200 reports no BF16 support")

            allowlist = json.loads(Path(ALLOWLIST_REMOTE).read_text(encoding="utf-8"))
            if (allowlist.get("study_id") != "seeing-enough-contact-v1"
                    or allowlist.get("request_count") != 152
                    or len(allowlist.get("requests", {})) != 152):
                raise RuntimeError("Expanded request allowlist is not the frozen 152-request manifest")
            self.allowlist = allowlist["requests"]

            marker = Path(REVISION_MARKER)
            audit_path = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
            if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
                raise RuntimeError("Cached model revision marker is absent or mismatched")
            if not audit_path.is_file():
                raise RuntimeError("Pinned checkpoint audit is absent from the existing Volume")
            checkpoint = json.loads(audit_path.read_text(encoding="utf-8"))
            if checkpoint.get("model_id") != MODEL_ID or checkpoint.get("revision") != MODEL_REVISION:
                raise RuntimeError("Existing Volume checkpoint does not match the frozen model revision")
            missing = [name for name in checkpoint.get("weight_shards", [])
                       if not (Path(MODEL_DIR) / name).is_file()]
            if not checkpoint.get("weight_shards") or missing:
                raise RuntimeError(f"Pinned checkpoint is incomplete: {missing}")

            started = time.perf_counter()
            self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                MODEL_DIR,
                torch_dtype=torch.bfloat16,
                device_map="auto",
                local_files_only=True,
                attn_implementation="sdpa",
            )
            self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
            self.process_vision_info = process_vision_info
            self.runtime["model_load_seconds"] = time.perf_counter() - started
            self.runtime["model_revision"] = checkpoint["revision"]
            self.runtime["model_parameter_dtype"] = str(self.model.dtype)
            self.runtime["resolved_text_attention"] = getattr(self.model.config, "_attn_implementation", None)
            visual = getattr(self.model, "visual", None)
            if visual is None:
                visual = getattr(getattr(self.model, "model", None), "visual", None)
            if visual is None or not getattr(visual, "blocks", None):
                raise RuntimeError("Cannot inspect Qwen visual attention implementation")
            attention = visual.blocks[0].attn
            self.runtime["visual_attention_class"] = type(attention).__name__
            self.runtime["visual_forward_uses_sdpa"] = (
                "scaled_dot_product_attention" in inspect.getsource(type(attention).forward)
            )
            if self.model.dtype != torch.bfloat16:
                raise RuntimeError(f"Expected BF16 model parameters, got {self.model.dtype}")
            if self.runtime["resolved_text_attention"] != "sdpa" or not self.runtime["visual_forward_uses_sdpa"]:
                raise RuntimeError("Fail-closed SDPA check failed for text or visual attention")
            self.runtime["preflight_passed"] = True
            print(json.dumps({"event": "expanded_h200_runtime_preflight_passed", **self.runtime}), flush=True)
        except BaseException as exc:  # return structured diagnostics from subsequent calls
            self.init_error = {
                "error_type": type(exc).__module__ + "." + type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            }
            import sys
            print(json.dumps({"event": "expanded_h200_model_init_failed", "error": self.init_error,
                              "runtime": self.runtime}), file=sys.stderr, flush=True)

    def _infer(self, request_id: str, prompt: str, image_bytes: list[bytes],
               expected_hashes: list[str], *, smoke: bool = False) -> str:
        if not self.runtime.get("preflight_passed"):
            return json.dumps({"ok": False, "error": getattr(self, "init_error", {
                "error_type": "InitializationError", "message": "H200 model preflight did not pass", "traceback": ""
            }), "diagnostics": self.runtime}, ensure_ascii=False)
        if not smoke:
            expected = self.allowlist.get(request_id)
            if expected is None:
                return json.dumps({"ok": False, "error": {"error_type": "AllowlistError", "message": "Request ID is outside the frozen 152-ID allowlist", "traceback": ""}}, ensure_ascii=False)
            if request_id in self.seen_request_ids:
                return json.dumps({"ok": False, "error": {"error_type": "DuplicateRequestError", "message": "Request ID was already attempted by this worker", "traceback": ""}}, ensure_ascii=False)
            if (expected.get("frame_count") != len(image_bytes)
                    or expected.get("frame_sha256") != expected_hashes):
                return json.dumps({"ok": False, "error": {"error_type": "InputIntegrityError", "message": "Frame count/order/hash differs from the frozen allowlist", "traceback": ""}}, ensure_ascii=False)
            self.seen_request_ids.add(request_id)
        try:
            if not image_bytes or len(image_bytes) > 32 or len(image_bytes) != len(expected_hashes):
                raise ValueError("Unexpected frame count for the frozen E0-E3 conditions")
            received = [hashlib.sha256(payload).hexdigest() for payload in image_bytes]
            if received != expected_hashes:
                raise ValueError("Received frame bytes/order differ from expected SHA-256 values")
            from PIL import Image
            images = []
            for payload in image_bytes:
                with Image.open(BytesIO(payload)) as opened:
                    images.append(opened.convert("RGB"))
            messages = [{"role": "user", "content": [
                *[{"type": "image", "image": image} for image in images],
                {"type": "text", "text": prompt},
            ]}]
            templated = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            image_inputs, video_inputs = self.process_vision_info(messages)
            inputs = self.processor(
                text=[templated], images=image_inputs, videos=video_inputs,
                padding=True, return_tensors="pt",
            ).to(self.model.device)
            grids = inputs.get("image_grid_thw")
            grid_values = grids.detach().cpu().tolist() if grids is not None else None
            torch = self.torch
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            started = time.perf_counter()
            generated = self.model.generate(**inputs, max_new_tokens=128)
            torch.cuda.synchronize()
            elapsed = time.perf_counter() - started
            trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated)]
            raw = self.processor.batch_decode(
                trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
            )[0]
            return json.dumps({
                "ok": True,
                "raw_output": raw,
                "diagnostics": {
                    **self.runtime,
                    "request_id": request_id if not smoke else "synthetic_compatibility_smoke",
                    "input_frame_count": len(image_bytes),
                    "received_frame_sha256": received,
                    "image_grid_thw": grid_values,
                    "inference_seconds": elapsed,
                    "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                    "peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
                    "gpu_free_memory_after_gib": torch.cuda.mem_get_info(0)[0] / 1024**3,
                    "smoke_only": smoke,
                },
            }, ensure_ascii=False, allow_nan=False)
        except BaseException as exc:
            error = {"error_type": type(exc).__module__ + "." + type(exc).__name__,
                     "message": str(exc), "traceback": traceback.format_exc()}
            import sys
            print(json.dumps({"event": "expanded_h200_inference_failed", "request_id": request_id,
                              "error": error}, ensure_ascii=False), file=sys.stderr, flush=True)
            return json.dumps({"ok": False, "error": error,
                               "diagnostics": {**self.runtime, "request_id": request_id,
                                               "input_frame_count": len(image_bytes), "smoke_only": smoke}},
                              ensure_ascii=False)

    @modal.method()
    def infer(self, request_id: str, prompt: str, image_bytes: list[bytes],
              expected_hashes: list[str]) -> str:
        """Return a JSON string only; no framework exception type crosses the worker boundary."""
        return self._infer(request_id, prompt, image_bytes, expected_hashes, smoke=False)

    @modal.method()
    def smoke_infer(self, prompt: str, image_bytes: list[bytes], expected_hashes: list[str]) -> str:
        """Synthetic-only full-resolution 32-frame compatibility and memory check."""
        return self._infer("synthetic_compatibility_smoke", prompt, image_bytes, expected_hashes, smoke=True)
