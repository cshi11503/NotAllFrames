"""Modal app for the Dense32 follow-up experiment (E2 control + Dense32).

Self-contained so it works on a fresh Modal account:
  * `download_model` puts the pinned Qwen2.5-VL checkpoint into a Modal Volume (CPU only).
  * `Dense32Model.infer` runs the same model call as the frozen primary/E3-mechanism runs:
    pinned revision, BF16, SDPA, one user message of ordered images + prompt, greedy
    defaults, max_new_tokens=128, on an H200.

Driven by scripts/dense32_experiment.py; not meant to be run directly.
"""
from __future__ import annotations

import json
import time
import traceback
from io import BytesIO
from pathlib import Path

import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
MODEL_DIR = f"{VOLUME_MOUNT}/Qwen2.5-VL-7B-Instruct"
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"

app = modal.App("seeing-enough-dense32")
volume = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True, version=2)
gpu_image = modal.Image.debian_slim(python_version="3.11").uv_pip_install(
    "torch==2.6.0", "torchvision==0.21.0", "transformers==4.51.3",
    "accelerate==1.6.0", "qwen-vl-utils==0.0.10", "Pillow==11.1.0",
    "huggingface_hub==0.36.2",
)
download_image = modal.Image.debian_slim(python_version="3.11").uv_pip_install("huggingface_hub==0.30.2")


@app.function(image=download_image, cpu=4, memory=16384, timeout=1800, retries=0,
              volumes={VOLUME_MOUNT: volume})
def download_model() -> str:
    """Download the pinned checkpoint once; no-op if it is already cached."""
    marker = Path(REVISION_MARKER)
    if marker.is_file() and marker.read_text().strip() == MODEL_REVISION:
        return "already cached"
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=MODEL_ID, revision=MODEL_REVISION, local_dir=MODEL_DIR, token=False)
    marker.write_text(MODEL_REVISION + "\n")
    volume.commit()
    return "downloaded"


@app.cls(image=gpu_image, gpu="H200", cpu=4, memory=32768, max_containers=1,
         scaledown_window=120, timeout=300, startup_timeout=900, retries=0,
         volumes={VOLUME_MOUNT: volume})
class Dense32Model:
    @modal.enter()
    def load(self) -> None:
        import torch
        from qwen_vl_utils import process_vision_info
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration

        if Path(REVISION_MARKER).read_text().strip() != MODEL_REVISION:
            raise RuntimeError("Cached checkpoint is not the pinned revision; run download first")
        self.torch = torch
        self.vision = process_vision_info
        self.gpu_name = torch.cuda.get_device_properties(0).name
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            MODEL_DIR, torch_dtype=torch.bfloat16, device_map="auto",
            local_files_only=True, attn_implementation="sdpa",
        )
        self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)

    @modal.method()
    def infer(self, prompt: str, image_bytes: list[bytes]) -> str:
        try:
            from PIL import Image
            images = []
            for payload in image_bytes:
                with Image.open(BytesIO(payload)) as im:
                    images.append(im.convert("RGB"))
            messages = [{"role": "user", "content": [
                *[{"type": "image", "image": im} for im in images],
                {"type": "text", "text": prompt},
            ]}]
            templated = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            image_inputs, video_inputs = self.vision(messages)
            inputs = self.processor(text=[templated], images=image_inputs, videos=video_inputs,
                                    padding=True, return_tensors="pt").to(self.model.device)
            torch = self.torch
            torch.cuda.reset_peak_memory_stats()
            started = time.perf_counter()
            generated = self.model.generate(**inputs, max_new_tokens=128)
            elapsed = time.perf_counter() - started
            new_ids = generated[0][len(inputs.input_ids[0]):]
            raw = self.processor.batch_decode([new_ids], skip_special_tokens=True,
                                              clean_up_tokenization_spaces=False)[0]
            return json.dumps({"ok": True, "raw_output": raw, "diagnostics": {
                "gpu_name": self.gpu_name, "frame_count": len(images),
                "input_tokens": int(inputs.input_ids.numel()),
                "generated_tokens": int(new_ids.numel()),
                "inference_seconds": elapsed,
                "peak_allocated_gib": torch.cuda.max_memory_allocated() / 1024**3,
            }})
        except BaseException as exc:
            return json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}",
                               "traceback": traceback.format_exc()})
