"""Isolated Modal app for the gated Qwen2.5-VL course evaluation.

This module is not imported by the local runner. Deploy/invoke it only after
separate approval for model-weight download and paid remote inference.
"""
from __future__ import annotations

import binascii
import hashlib
import json
import struct
import time
import zlib
from io import BytesIO
from datetime import datetime, timezone
from pathlib import Path

import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
# Frozen Hugging Face repository revision; do not silently track a moving branch.
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
MODEL_DIR = f"{VOLUME_MOUNT}/Qwen2.5-VL-7B-Instruct"
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"

app = modal.App("seeing-enough-qwen25vl")
model_volume = modal.Volume.from_name(VOLUME_NAME, version=2)

base_image = modal.Image.debian_slim(python_version="3.11").uv_pip_install(
    "torch==2.6.0",
    "torchvision==0.21.0",
    "transformers==4.51.3",
    "accelerate==1.6.0",
    "qwen-vl-utils==0.0.10",
    "Pillow==11.1.0",
    "huggingface_hub==0.36.2",
)
download_image = modal.Image.debian_slim(python_version="3.11").uv_pip_install(
    "huggingface_hub==0.30.2",
)


@app.function(
    image=download_image,
    cpu=4,
    memory=32768,
    timeout=1800,
    retries=0,
    volumes={VOLUME_MOUNT: model_volume},
)
def prefetch_model() -> str:
    """Explicit, CPU-only checkpoint cache operation; never called by evaluation."""
    from huggingface_hub import snapshot_download

    target = Path(MODEL_DIR)
    resolved = Path(snapshot_download(
        repo_id=MODEL_ID,
        revision=MODEL_REVISION,
        local_dir=str(target),
        token=False,
    ))
    index_file = resolved / "model.safetensors.index.json"
    if not index_file.is_file():
        raise RuntimeError("Checkpoint index missing after download")
    weight_map = json.loads(index_file.read_text(encoding="utf-8")).get("weight_map", {})
    shard_names = sorted(set(weight_map.values()))
    required = ["config.json", "preprocessor_config.json", "tokenizer.json", "tokenizer_config.json"]
    missing = [name for name in required if not (resolved / name).is_file()]
    missing.extend(name for name in shard_names if not (resolved / name).is_file())
    if not shard_names or missing:
        raise RuntimeError(f"Checkpoint incomplete; missing files: {missing}")
    weight_bytes = sum((resolved / name).stat().st_size for name in shard_names)
    audit = {
        "model_id": MODEL_ID,
        "revision": MODEL_REVISION,
        "snapshot_path": str(resolved),
        "weight_shards": shard_names,
        "weight_shard_count": len(shard_names),
        "weight_bytes": weight_bytes,
        "required_files_present": required,
    }
    (resolved / ".seeing_enough_checkpoint_audit.json").write_text(
        json.dumps(audit, indent=2) + "\n", encoding="utf-8"
    )
    Path(REVISION_MARKER).write_text(MODEL_REVISION + "\n", encoding="ascii")
    model_volume.commit()
    return json.dumps(audit)


@app.function(
    image=download_image,
    cpu=1,
    memory=1024,
    timeout=60,
    retries=0,
    volumes={VOLUME_MOUNT: model_volume},
)
def verify_model_cache() -> str:
    """Read-only verification of the committed revision and all indexed shards."""
    model_volume.reload()
    target = Path(MODEL_DIR)
    marker = Path(REVISION_MARKER)
    audit_path = target / ".seeing_enough_checkpoint_audit.json"
    if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
        raise RuntimeError("Checkpoint revision marker mismatch")
    if not audit_path.is_file():
        raise RuntimeError("Checkpoint audit record missing")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if audit.get("model_id") != MODEL_ID or audit.get("revision") != MODEL_REVISION:
        raise RuntimeError("Checkpoint audit identifies a different model revision")
    missing = [name for name in audit.get("weight_shards", []) if not (target / name).is_file()]
    if missing:
        raise RuntimeError(f"Checkpoint shards missing after Volume reload: {missing}")
    audit["verified_after_volume_reload"] = True
    audit["all_shards_present"] = True
    return json.dumps(audit)


@app.cls(
    image=base_image,
    gpu="L40S",
    cpu=4,
    memory=32768,
    max_containers=1,
    scaledown_window=120,
    timeout=300,
    startup_timeout=900,
    retries=0,
    volumes={VOLUME_MOUNT: model_volume},
)
class Qwen25VLInference:
    """One persistent GPU worker; exact prompt and image bytes are caller supplied."""

    @modal.enter()
    def load_model(self) -> None:
        started = time.perf_counter()
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        import torch
        from qwen_vl_utils import process_vision_info

        marker = Path(REVISION_MARKER)
        if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
            raise RuntimeError("Pinned Qwen checkpoint is absent or has the wrong revision; run prefetch_model after approval")
        self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            MODEL_DIR,
            torch_dtype="auto",
            device_map="auto",
            local_files_only=True,
        )
        self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
        self.process_vision_info = process_vision_info
        if not torch.cuda.is_available():
            raise RuntimeError("Expected a CUDA GPU in the Modal inference container")
        self.torch = torch
        self.model_load_seconds = time.perf_counter() - started
        self.gpu_name = torch.cuda.get_device_name(0)
        self.gpu_total_memory_gib = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)

    def _infer(self, prompt: str, image_bytes: list[bytes], expected_revision: str) -> dict:
        if expected_revision != MODEL_REVISION:
            raise RuntimeError("Client and deployed model revisions differ")
        if not image_bytes or len(image_bytes) > 32:
            raise ValueError("Unexpected image count for frozen E0-E3 protocol")
        from PIL import Image

        torch = self.torch
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        preprocess_started = time.perf_counter()
        images = []
        received_frame_sha256 = []
        decoded_center_rgb = []
        for payload in image_bytes:
            received_frame_sha256.append(hashlib.sha256(payload).hexdigest())
            with Image.open(BytesIO(payload)) as image:
                rgb = image.convert("RGB")
                decoded_center_rgb.append(list(rgb.getpixel((rgb.width // 2, rgb.height // 2))))
                images.append(rgb)
        content = [{"type": "image", "image": image} for image in images]
        content.append({"type": "text", "text": prompt})
        messages = [{"role": "user", "content": content}]
        templated = self.processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        image_inputs, video_inputs = self.process_vision_info(messages)
        inputs = self.processor(
            text=[templated], images=image_inputs, videos=video_inputs,
            padding=True, return_tensors="pt",
        ).to(self.model.device)
        preprocess_seconds = time.perf_counter() - preprocess_started
        torch.cuda.synchronize()
        inference_started = time.perf_counter()
        generated = self.model.generate(**inputs, max_new_tokens=128)
        torch.cuda.synchronize()
        inference_seconds = time.perf_counter() - inference_started
        trimmed = [out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated)]
        raw = self.processor.batch_decode(
            trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0]
        return {
            "raw_output": raw,
            "frame_count": len(image_bytes),
            "received_frame_sha256": received_frame_sha256,
            "decoded_center_rgb_in_received_order": decoded_center_rgb,
            "preprocess_seconds": preprocess_seconds,
            "inference_seconds": inference_seconds,
            "model_load_seconds": self.model_load_seconds,
            "gpu_name": self.gpu_name,
            "gpu_total_memory_gib": self.gpu_total_memory_gib,
            "peak_allocated_gib": torch.cuda.max_memory_allocated() / (1024 ** 3),
            "peak_reserved_gib": torch.cuda.max_memory_reserved() / (1024 ** 3),
        }

    @modal.method()
    def infer(
        self, prompt: str, image_bytes: list[bytes], request_id: str,
        expected_revision: str,
    ) -> str:
        """Benchmark adapter: return only raw model text to the local runner."""
        _ = request_id  # opaque; it contains no pair, history, condition, or label
        return self._infer(prompt, image_bytes, expected_revision)["raw_output"]

    @modal.method()
    def smoke_infer(
        self, prompt: str, image_bytes: list[bytes], expected_revision: str,
    ) -> dict:
        """Synthetic-only diagnostics; includes timing and CUDA peak-memory stats."""
        return self._infer(prompt, image_bytes, expected_revision)


def _png_solid_square(is_red: bool, index: int, width: int = 96, height: int = 96) -> bytes:
    """Create an unrelated synthetic PNG with a large red or blue central square."""
    white, ink = (245, 245, 245), ((220, 25, 35) if is_red else (20, 70, 210))
    rows = []
    for y in range(height):
        row = bytearray([0])  # PNG filter type 0
        for x in range(width):
            color = ink if 20 <= x < 76 and 20 <= y < 76 else white
            # A tiny black frame-index code at top is diagnostic only; the target
            # question asks about the final image, never the encoded index.
            if y < 8 and x < 40 and bool(index & (1 << (x // 8))):
                color = (0, 0, 0)
            row.extend(color)
        rows.append(bytes(row))

    def chunk(kind: bytes, data: bytes) -> bytes:
        payload = kind + data
        return struct.pack(">I", len(data)) + payload + struct.pack(">I", binascii.crc32(payload) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + chunk(b"IEND", b"")
    )


def _smoke_prompt() -> str:
    return (
        "Look at the ordered synthetic images. Is the large central square in the "
        "last image red? Return one JSON object with exactly these keys: answer, "
        "confidence, observed_evidence, missing_evidence, requested_observation. "
        "answer must be Yes, No, or Insufficient Evidence; confidence must be 0 to 1; "
        "the evidence fields must be arrays of short visible facts; requested_observation "
        "must be a specific view or null. This is only a visual I/O smoke check."
    )


@app.local_entrypoint()
def smoke_test() -> None:
    """Run three unrelated synthetic requests: 1, 16, and maximum 32 frames."""
    from src.course_engine.runner import parse_response

    cases = [
        ("single_image", 1, True),
        ("sixteen_frames", 16, False),
            ("manifest_maximum_32_frames", 32, True),
    ]
    remote = Qwen25VLInference()
    out_dir = Path("outputs/modal_smoke")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_file = out_dir / f"synthetic_smoke_{stamp}.jsonl"
    with out_file.open("w", encoding="utf-8") as log:
        for name, count, expected_yes in cases:
            # Create deterministic alternating colors with the known target only
            # on the local side; the remote receives pixels and a visual question.
            payloads = [
                _png_solid_square(i % 2 == 0 or (count == 32 and i == 31), i)
                for i in range(count)
            ]
            ordered_hashes = [hashlib.sha256(payload).hexdigest() for payload in payloads]
            if len(set(ordered_hashes)) != count:
                raise RuntimeError("Synthetic test frame identities are not unique")
            started = time.perf_counter()
            result = remote.smoke_infer.remote(_smoke_prompt(), payloads, MODEL_REVISION)
            end_to_end_seconds = time.perf_counter() - started
            if result["received_frame_sha256"] != ordered_hashes:
                raise RuntimeError("Remote frame byte ordering differs from local request ordering")
            target_rgb = [220, 25, 35] if expected_yes else [20, 70, 210]
            if result["decoded_center_rgb_in_received_order"][-1] != target_rgb:
                raise RuntimeError("Remote preprocessing did not decode the expected final synthetic frame")
            parsed = parse_response(result["raw_output"])
            row = {
                "synthetic_smoke_only": True,
                "not_course_empirical": True,
                "test_name": name,
                "expected_yes_local_only": expected_yes,
                "frame_count": count,
                "ordered_frame_sha256": ordered_hashes,
                "raw_output": result["raw_output"],
                "parsed_response": parsed.__dict__,
                "end_to_end_seconds": end_to_end_seconds,
                **{k: v for k, v in result.items() if k != "raw_output"},
            }
            log.write(json.dumps(row, ensure_ascii=False) + "\n")
            log.flush()
            print(json.dumps({k: row[k] for k in (
                "test_name", "frame_count", "raw_output", "parsed_response",
                "end_to_end_seconds", "preprocess_seconds", "inference_seconds",
                "model_load_seconds", "gpu_name", "gpu_total_memory_gib",
                "peak_allocated_gib", "peak_reserved_gib",
            )}, ensure_ascii=False))
    print(f"Synthetic-only smoke log: {out_file.resolve()}")
