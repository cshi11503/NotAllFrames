"""Isolated, explicitly gated FlashAttention-2 recovery worker for the two E3 OOMs.

This app is deliberately separate from the frozen L40S/SDPA deployment. It keeps
the model, processor, prompt, image-byte, ordering, and generation path unchanged;
only the attention implementation and Modal app/class identity differ.
Do not invoke without separate paid-execution approval.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import json
import sys
import time
import traceback
from io import BytesIO

import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
MODEL_DIR = "/models/Qwen2.5-VL-7B-Instruct"
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"

app = modal.App("seeing-enough-qwen25vl-e3-recovery-fa2")
volume = modal.Volume.from_name(VOLUME_NAME, version=2)

# The devel image supplies nvcc for the pinned Torch 2.6.0 CUDA 12.4 build.
# FlashAttention is pinned; no other inference dependency is changed.
image = (
    modal.Image.from_registry(
        "nvidia/cuda:12.4.1-devel-ubuntu22.04",
        add_python="3.11",
    )
    .apt_install("build-essential", "ninja-build")
    .uv_pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        "transformers==4.51.3",
        "accelerate==1.6.0",
        "qwen-vl-utils==0.0.10",
        "Pillow==11.1.0",
        "huggingface_hub==0.36.2",
    )
    .run_commands(
        "python -m pip install --no-build-isolation flash-attn==2.7.4.post1"
    )
)


@app.cls(
    image=image,
    gpu="L40S",
    cpu=4,
    memory=32768,
    max_containers=1,
    scaledown_window=2,
    timeout=180,
    startup_timeout=120,
    retries=0,
    volumes={VOLUME_MOUNT: volume},
)
class Qwen25VLE3RecoveryFA2:
    @modal.enter()
    def load_model(self) -> None:
        self.ready = False
        self.model = None
        self.processor = None
        self.torch = None
        self.runtime_diagnostics = {
            "model_id": MODEL_ID,
            "model_revision": MODEL_REVISION,
            "requested_dtype": "torch.bfloat16",
            "requested_attention": "flash_attention_2",
            "cuda_available": None,
            "torch_version": None,
            "transformers_version": None,
            "flash_attn_version": None,
            "gpu_name": None,
            "gpu_total_memory_gib": None,
            "gpu_free_memory_gib": None,
            "parameter_dtype": None,
            "resolved_text_attention": None,
            "visual_attention_class": None,
        }
        try:
            from pathlib import Path
            import torch
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
            from qwen_vl_utils import process_vision_info

            self.torch = torch
            self.runtime_diagnostics["torch_version"] = torch.__version__
            self.runtime_diagnostics["transformers_version"] = importlib.metadata.version("transformers")
            self.runtime_diagnostics["flash_attn_version"] = importlib.metadata.version("flash-attn")
            self.runtime_diagnostics["cuda_available"] = torch.cuda.is_available()
            if not torch.cuda.is_available():
                raise RuntimeError("CUDA unavailable in recovery container")
            self.runtime_diagnostics["gpu_name"] = torch.cuda.get_device_name(0)
            total, free = torch.cuda.mem_get_info(0)
            self.runtime_diagnostics["gpu_total_memory_gib"] = total / 1024**3
            self.runtime_diagnostics["gpu_free_memory_gib"] = free / 1024**3
            if "L40S" not in self.runtime_diagnostics["gpu_name"]:
                raise RuntimeError(f"Expected L40S; got {self.runtime_diagnostics['gpu_name']}")
            if not torch.cuda.is_bf16_supported():
                raise RuntimeError("L40S reports BF16 unsupported")

            marker = Path(REVISION_MARKER)
            if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
                raise RuntimeError("Pinned checkpoint revision marker mismatch")
            audit_path = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
            if not audit_path.is_file():
                raise RuntimeError("Checkpoint audit missing")
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            if audit.get("model_id") != MODEL_ID or audit.get("revision") != MODEL_REVISION:
                raise RuntimeError("Checkpoint audit model/revision mismatch")
            missing = [n for n in audit["weight_shards"] if not (Path(MODEL_DIR) / n).is_file()]
            if missing:
                raise RuntimeError(f"Checkpoint shards missing: {missing}")

            self.model_load_started = time.perf_counter()
            self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                MODEL_DIR,
                torch_dtype=torch.bfloat16,
                device_map="auto",
                local_files_only=True,
                attn_implementation="flash_attention_2",
            )
            self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
            self.process_vision_info = process_vision_info
            self.resolved_attention_implementation = getattr(
                self.model.config, "_attn_implementation", None
            )
            visual = getattr(self.model, "visual", None)
            if visual is None:
                visual = getattr(getattr(self.model, "model", None), "visual", None)
            if visual is None or not getattr(visual, "blocks", None):
                raise RuntimeError("Could not inspect Qwen visual encoder attention blocks")
            self.visual_attention_class = visual.blocks[0].attn.__class__.__name__
            self.runtime_diagnostics["resolved_text_attention"] = self.resolved_attention_implementation
            self.runtime_diagnostics["visual_attention_class"] = self.visual_attention_class
            self.runtime_diagnostics["parameter_dtype"] = str(self.model.dtype)
            if self.resolved_attention_implementation != "flash_attention_2":
                raise RuntimeError(f"Resolved attention is {self.resolved_attention_implementation!r}")
            if self.visual_attention_class != "Qwen2_5_VLVisionFlashAttention2":
                raise RuntimeError(f"Resolved visual class is {self.visual_attention_class!r}")
            if self.model.dtype != torch.bfloat16:
                raise RuntimeError(f"Expected BF16 parameters, found {self.model.dtype}")
            self.model_load_seconds = time.perf_counter() - self.model_load_started
            self.runtime_diagnostics["model_load_seconds"] = self.model_load_seconds
            total, free = torch.cuda.mem_get_info(0)
            self.runtime_diagnostics["gpu_total_memory_gib"] = total / 1024**3
            self.runtime_diagnostics["gpu_free_memory_gib"] = free / 1024**3
            self.ready = True
        except Exception as exc:
            self.initialization_error = {
                "error_type": type(exc).__module__ + "." + type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            }
            print(json.dumps({
                "event": "fa2_recovery_model_initialization_failed",
                "error": self.initialization_error,
                "runtime_diagnostics": self.runtime_diagnostics,
            }, ensure_ascii=False), file=sys.stderr, flush=True)

    def _infer(self, prompt: str, image_bytes: list[bytes], expected_revision: str,
               *, require_e3: bool = True) -> dict:
        if not self.ready:
            return {
                "ok": False,
                "error": getattr(self, "initialization_error", {
                    "error_type": "InitializationStateError",
                    "message": "model did not initialize",
                    "traceback": "",
                }),
                "runtime_diagnostics": self.runtime_diagnostics,
            }
        if expected_revision != MODEL_REVISION:
            return {"ok": False, "error": {
                "error_type": "RevisionMismatch", "message": "Model revision mismatch", "traceback": ""
            }, "runtime_diagnostics": self.runtime_diagnostics}
        if require_e3 and len(image_bytes) != 32:
            return {"ok": False, "error": {
                "error_type": "InvalidRecoveryInput", "message": "E3 must contain 32 frames", "traceback": ""
            }, "runtime_diagnostics": self.runtime_diagnostics}
        if not image_bytes or len(image_bytes) > 32:
            return {"ok": False, "error": {
                "error_type": "InvalidInput", "message": "Input must contain 1-32 frames", "traceback": ""
            }, "runtime_diagnostics": self.runtime_diagnostics}
        torch = self.torch
        try:
            from PIL import Image
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            prep_started = time.perf_counter()
            images = []
            frame_hashes = []
            for payload in image_bytes:
                frame_hashes.append(hashlib.sha256(payload).hexdigest())
                with Image.open(BytesIO(payload)) as im:
                    images.append(im.convert("RGB"))
            content = [{"type": "image", "image": im} for im in images]
            content.append({"type": "text", "text": prompt})
            messages = [{"role": "user", "content": content}]
            templated = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            image_inputs, video_inputs = self.process_vision_info(messages)
            inputs = self.processor(
                text=[templated], images=image_inputs, videos=video_inputs,
                padding=True, return_tensors="pt",
            ).to(self.model.device)
            prep_s = time.perf_counter() - prep_started
            torch.cuda.synchronize()
            start = time.perf_counter()
            generated = self.model.generate(**inputs, max_new_tokens=128)
            torch.cuda.synchronize()
            infer_s = time.perf_counter() - start
            trimmed = [out[len(inp):] for inp, out in zip(inputs.input_ids, generated)]
            raw = self.processor.batch_decode(
                trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
            )[0]
            total, free = torch.cuda.mem_get_info(0)
            return {
                "ok": True,
                "raw_output": raw,
                "received_frame_sha256": frame_hashes,
                "frame_count": len(image_bytes),
                "preprocess_seconds": prep_s,
                "inference_seconds": infer_s,
                **self.runtime_diagnostics,
                "gpu_free_memory_after_gib": free / 1024**3,
                "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
                "peak_reserved_gib": torch.cuda.max_memory_reserved() / 1024**3,
            }
        except Exception as exc:
            diagnostics = dict(self.runtime_diagnostics)
            try:
                total, free = torch.cuda.mem_get_info(0)
                diagnostics["gpu_total_memory_gib"] = total / 1024**3
                diagnostics["gpu_free_memory_gib"] = free / 1024**3
                diagnostics["peak_allocated_gib"] = torch.cuda.max_memory_allocated() / 1024**3
                diagnostics["peak_reserved_gib"] = torch.cuda.max_memory_reserved() / 1024**3
            except Exception:
                pass
            error = {
                "error_type": type(exc).__module__ + "." + type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            }
            print(json.dumps({
                "event": "fa2_recovery_inference_failed",
                "error": error,
                "runtime_diagnostics": diagnostics,
                "frame_count": len(image_bytes),
                "require_e3": require_e3,
            }, ensure_ascii=False), file=sys.stderr, flush=True)
            return {"ok": False, "error": error, "runtime_diagnostics": diagnostics}

    @modal.method()
    def infer(self, prompt: str, image_bytes: list[bytes], request_id: str,
              expected_revision: str) -> dict:
        # A second local allowlist layer is maintained in recover_e3.py.
        if request_id not in {"2c3b9b8915502748d15b081e", "4da6c50435273a33bcff68dc"}:
            raise ValueError("Request ID is not in the frozen E3 recovery allowlist")
        return self._infer(prompt, image_bytes, expected_revision)

    @modal.method()
    def smoke_infer(self, prompt: str, image_bytes: list[bytes],
                    expected_revision: str) -> dict:
        """Unrelated synthetic I/O check; only use synthetic local images."""
        if not 1 <= len(image_bytes) <= 32:
            raise ValueError("Smoke input must contain 1-32 synthetic frames")
        # Smoke checks share identical preprocessing and generation code but are
        # not accepted by the recovery driver or written as benchmark evidence.
        return self._infer(prompt, image_bytes, expected_revision, require_e3=False)
