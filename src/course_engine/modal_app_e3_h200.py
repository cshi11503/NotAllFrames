"""Bounded H200 / original-SDPA recovery for the two frozen E3 OOM requests."""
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
REVISION_MARKER = f"{MODEL_DIR}/.seeing_enough_revision"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
CONTACT_ID = "2c3b9b8915502748d15b081e"
NEARMISS_ID = "4da6c50435273a33bcff68dc"

app = modal.App("seeing-enough-qwen25vl-e3-recovery-h200-sdpa")
volume = modal.Volume.from_name(VOLUME_NAME, version=2)
image = modal.Image.debian_slim(python_version="3.11").uv_pip_install(
    "torch==2.6.0",
    "torchvision==0.21.0",
    "transformers==4.51.3",
    "accelerate==1.6.0",
    "qwen-vl-utils==0.0.10",
    "Pillow==11.1.0",
    "huggingface_hub==0.36.2",
)


def _run_one(
    request_id: str,
    prompt: str,
    image_bytes: list[bytes],
    expected_revision: str,
    expected_frame_sha256: list[str],
) -> dict:
    """Load and run one request; fail closed before generation on any mismatch."""
    diagnostics = {
        "request_id": request_id,
        "model_id": MODEL_ID,
        "expected_model_revision": MODEL_REVISION,
        "requested_dtype": "bfloat16",
        "requested_attention": "sdpa",
        "cuda_available": False,
        "gpu_name": None,
        "gpu_total_memory_gib": None,
        "gpu_free_memory_gib": None,
        "bf16_supported": False,
        "parameter_dtype": None,
        "loaded_model_revision": None,
        "resolved_text_attention": None,
        "visual_attention_class": None,
        "visual_forward_uses_sdpa": False,
        "input_frame_count": len(image_bytes),
        "received_frame_sha256": [],
        "preflight_passed": False,
    }
    try:
        import torch
        from PIL import Image
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        from qwen_vl_utils import process_vision_info

        diagnostics["torch_version"] = torch.__version__
        diagnostics["transformers_version"] = __import__("transformers").__version__
        diagnostics["cuda_available"] = torch.cuda.is_available()
        if not diagnostics["cuda_available"]:
            raise RuntimeError("CUDA unavailable; H200 recovery cannot proceed")
        props = torch.cuda.get_device_properties(0)
        free, total = torch.cuda.mem_get_info(0)
        diagnostics["gpu_name"] = props.name
        diagnostics["gpu_total_memory_gib"] = total / (1024 ** 3)
        diagnostics["gpu_free_memory_gib"] = free / (1024 ** 3)
        diagnostics["bf16_supported"] = torch.cuda.is_bf16_supported()
        if "H200" not in props.name:
            raise RuntimeError(f"Expected H200; received {props.name}")
        if diagnostics["gpu_total_memory_gib"] < 130.0:
            raise RuntimeError(
                "H200 capacity check failed: expected approximately 141 GB "
                f"(at least 130 GiB), received {diagnostics['gpu_total_memory_gib']:.2f} GiB"
            )
        if not diagnostics["bf16_supported"]:
            raise RuntimeError("GPU does not report BF16 support")
        if request_id not in {CONTACT_ID, NEARMISS_ID}:
            raise ValueError("Request ID is not in the frozen E3 allowlist")
        if expected_revision != MODEL_REVISION:
            raise RuntimeError("Client supplied a model revision different from the frozen revision")
        if len(image_bytes) != 32 or len(expected_frame_sha256) != 32:
            raise ValueError("Each authorized E3 request must contain exactly 32 frames")
        received = [hashlib.sha256(b).hexdigest() for b in image_bytes]
        diagnostics["received_frame_sha256"] = received
        if received != expected_frame_sha256:
            raise RuntimeError("E3 frame bytes or chronological ordering differ from the frozen manifest")

        marker = Path(REVISION_MARKER)
        audit_path = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
        if not marker.is_file() or marker.read_text(encoding="ascii").strip() != MODEL_REVISION:
            raise RuntimeError("Pinned model revision marker missing or mismatched in Modal Volume")
        if not audit_path.is_file():
            raise RuntimeError("Pinned checkpoint audit missing in Modal Volume")
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        if audit.get("model_id") != MODEL_ID or audit.get("revision") != MODEL_REVISION:
            raise RuntimeError("Modal Volume checkpoint audit does not match the frozen model")
        missing = [name for name in audit.get("weight_shards", [])
                   if not (Path(MODEL_DIR) / name).is_file()]
        if not audit.get("weight_shards") or missing:
            raise RuntimeError(f"Pinned checkpoint is incomplete; missing shards: {missing}")
        diagnostics["loaded_model_revision"] = audit["revision"]

        started = time.perf_counter()
        model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
            MODEL_DIR,
            torch_dtype=torch.bfloat16,
            device_map="auto",
            local_files_only=True,
            attn_implementation="sdpa",
        )
        processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
        diagnostics["model_load_seconds"] = time.perf_counter() - started
        diagnostics["parameter_dtype"] = str(model.dtype)
        diagnostics["resolved_text_attention"] = getattr(
            model.config, "_attn_implementation", None
        )
        visual = getattr(model, "visual", None)
        if visual is None:
            visual = getattr(getattr(model, "model", None), "visual", None)
        if visual is None or not getattr(visual, "blocks", None):
            raise RuntimeError("Could not inspect the loaded Qwen visual encoder")
        attn = visual.blocks[0].attn
        visual_source = inspect.getsource(type(attn).forward)
        diagnostics["visual_attention_class"] = type(attn).__name__
        diagnostics["visual_forward_uses_sdpa"] = "scaled_dot_product_attention" in visual_source
        if model.dtype != torch.bfloat16:
            raise RuntimeError(f"Expected BF16 model parameters, got {model.dtype}")
        if diagnostics["resolved_text_attention"] != "sdpa":
            raise RuntimeError(
                "SDPA backend verification failed: "
                f"{diagnostics['resolved_text_attention']!r}"
            )
        if not diagnostics["visual_forward_uses_sdpa"]:
            raise RuntimeError("Visual encoder forward does not call PyTorch SDPA")
        diagnostics["preflight_passed"] = True
        print(json.dumps({
            "event": "h200_e3_runtime_preflight_passed",
            "diagnostics": diagnostics,
        }), flush=True)

        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        prep_started = time.perf_counter()
        images = []
        for payload in image_bytes:
            with Image.open(BytesIO(payload)) as image_in:
                images.append(image_in.convert("RGB"))
        messages = [{"role": "user", "content": [
            *[{"type": "image", "image": im} for im in images],
            {"type": "text", "text": prompt},
        ]}]
        templated = processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        image_inputs, video_inputs = process_vision_info(messages)
        inputs = processor(
            text=[templated], images=image_inputs, videos=video_inputs,
            padding=True, return_tensors="pt",
        ).to(model.device)
        diagnostics["preprocess_seconds"] = time.perf_counter() - prep_started
        torch.cuda.synchronize()
        infer_started = time.perf_counter()
        generated = model.generate(**inputs, max_new_tokens=128)
        torch.cuda.synchronize()
        diagnostics["inference_seconds"] = time.perf_counter() - infer_started
        trimmed = [
            out_ids[len(in_ids):]
            for in_ids, out_ids in zip(inputs.input_ids, generated)
        ]
        raw = processor.batch_decode(
            trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0]
        diagnostics["peak_allocated_gib"] = torch.cuda.max_memory_allocated() / 1024**3
        diagnostics["peak_reserved_gib"] = torch.cuda.max_memory_reserved() / 1024**3
        free, total = torch.cuda.mem_get_info(0)
        diagnostics["gpu_free_memory_after_gib"] = free / 1024**3
        diagnostics["gpu_total_memory_gib"] = total / 1024**3
        return {"ok": True, "raw_output": raw, "diagnostics": diagnostics}
    except Exception as exc:
        import sys
        err = {
            "error_type": type(exc).__module__ + "." + type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(),
        }
        print(json.dumps({"event": "h200_e3_recovery_failed",
                          "error": err, "diagnostics": diagnostics}), file=sys.stderr, flush=True)
        return {"ok": False, "raw_output": "", "error": err, "diagnostics": diagnostics}


def _run_one_json(*args, **kwargs) -> str:
    """Keep remote exception classes (notably torch.OutOfMemoryError) off the wire.

    Modal's remote-exception serializer can require the exception's defining module
    on the client. The local client intentionally does not install torch. Serialize
    every result as plain JSON text, and catch BaseException at the function edge
    so even failures outside _run_one's ordinary Exception handler are observable.
    """
    try:
        result = _run_one(*args, **kwargs)
    except BaseException as exc:  # noqa: BLE001 - worker boundary must be serializable
        request_id = args[0] if args else kwargs.get("request_id", "unknown")
        result = {
            "ok": False,
            "raw_output": "",
            "error": {
                "error_type": type(exc).__module__ + "." + type(exc).__name__,
                "message": str(exc),
                "traceback": traceback.format_exc(),
            },
            "diagnostics": {"request_id": request_id, "worker_boundary_caught": True},
        }
        import sys
        print(json.dumps({"event": "h200_e3_worker_boundary_failed", **result}),
              file=sys.stderr, flush=True)
    # JSON text uses only built-in string/number/bool/null values and cannot cause
    # the client to import torch while reconstructing a remote result/exception.
    return json.dumps(result, ensure_ascii=False, allow_nan=False)


# Each allowlisted request is a distinct Modal Function and is invoked once.
# This gives each E3 request a separate isolated worker and a fresh model load.
@app.function(
    image=image, gpu="H200", cpu=4, memory=32768,
    timeout=480, startup_timeout=180, retries=0, max_containers=1,
    volumes={VOLUME_MOUNT: volume},
)
def recover_contact_e3(
    request_id: str, prompt: str, image_bytes: list[bytes],
    expected_revision: str, expected_frame_sha256: list[str],
) -> str:
    if request_id != CONTACT_ID:
        return json.dumps({"ok": False, "raw_output": "", "error": {
            "error_type": "ValueError", "message": "Contact worker accepts only its frozen E3 request ID"
        }, "diagnostics": {"request_id": request_id}}, ensure_ascii=False)
    return _run_one_json(request_id, prompt, image_bytes, expected_revision, expected_frame_sha256)


@app.function(
    image=image, gpu="H200", cpu=4, memory=32768,
    timeout=480, startup_timeout=180, retries=0, max_containers=1,
    volumes={VOLUME_MOUNT: volume},
)
def recover_nearmiss_e3(
    request_id: str, prompt: str, image_bytes: list[bytes],
    expected_revision: str, expected_frame_sha256: list[str],
) -> str:
    if request_id != NEARMISS_ID:
        return json.dumps({"ok": False, "raw_output": "", "error": {
            "error_type": "ValueError", "message": "Near-miss worker accepts only its frozen E3 request ID"
        }, "diagnostics": {"request_id": request_id}}, ensure_ascii=False)
    return _run_one_json(request_id, prompt, image_bytes, expected_revision, expected_frame_sha256)
