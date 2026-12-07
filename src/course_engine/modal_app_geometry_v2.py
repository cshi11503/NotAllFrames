"""Geometry pilot v2 endpoint. Deploy only after separate authorization.

Supports image-text (Visual-only/Augmented) and text-only (Geometry-only)
requests, with strict allowlisting, source-byte checks and at-most-once claims.
No labels or condition names are passed to the model.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import os
import sys
import traceback
from io import BytesIO
from pathlib import Path
import modal

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
MODEL_DIR = "/models/Qwen2.5-VL-7B-Instruct"
VOLUME_NAME = "seeing-enough-qwen-cache"
VOLUME_MOUNT = "/models"
RUN_ROOT = Path("/models/.seeing_enough_geometry_pilot_v2")
ALLOWLIST_PATH = Path("/root/geometry_pilot_v2_allowlist.json")
COMPAT_ALLOWLIST_PATH = Path("/root/geometry_pilot_v2_compat_allowlist.json")
COMPAT_RUN_ROOT = Path("/models/.seeing_enough_geometry_pilot_v2_compat")
COMPAT_FRAME_COUNT = 16

def _resolve_source_root() -> Path:
    """Find the local repo root without assuming Modal's remote single-file path depth."""
    file_path = Path(__file__).resolve()
    for candidate in file_path.parents:
        if (candidate / "method_dev/geometry_guided_v2/endpoint_contract.py").is_file():
            return candidate
    cwd = Path.cwd().resolve()
    for candidate in (cwd, *cwd.parents):
        if (candidate / "method_dev/geometry_guided_v2/endpoint_contract.py").is_file():
            return candidate
    # Remote worker imports only need the staged endpoint contract and absolute
    # allowlist paths. Local entrypoints resolve the repository above.
    return Path("/root")


_source_root = _resolve_source_root()
sys.path.insert(0, str(_source_root / "method_dev/geometry_guided_v2"))
from endpoint_contract import (claim_once, generate_frozen, prepare_processor_inputs,
                               verify_allowlisted_payload)  # noqa: E402

_allowlist_local = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/endpoint_allowlist_v2.json"

app = modal.App("seeing-enough-geometry-pilot-v2-h200-sdpa")
model_volume = modal.Volume.from_name(VOLUME_NAME, version=2)
image = (
    modal.Image.debian_slim(python_version="3.11")
    .uv_pip_install(
        "torch==2.6.0", "torchvision==0.21.0", "transformers==4.51.3",
        "accelerate==1.6.0", "qwen-vl-utils==0.0.10", "Pillow==11.1.0",
        "huggingface_hub==0.36.2",
    )
)
_compat_allowlist_local = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_2026-12-06/compatibility_allowlist.json"
_image_env = {}
if _allowlist_local.is_file():
    _allowlist_sha = json.loads(_allowlist_local.read_text())["manifest_sha256"]
    _image_env["GEOMETRY_V2_MANIFEST_SHA256"] = _allowlist_sha
if _compat_allowlist_local.is_file():
    _compat_sha = hashlib.sha256(_compat_allowlist_local.read_bytes()).hexdigest()
    _image_env["GEOMETRY_V2_COMPAT_ALLOWLIST_SHA256"] = _compat_sha
if _image_env:
    image = image.env(_image_env)
# Modal requires all local-file layer instructions to follow package/build steps.
if _allowlist_local.is_file():
    image = image.add_local_file(str(_allowlist_local), remote_path=str(ALLOWLIST_PATH))
    image = image.add_local_file(
        str(_source_root / "method_dev/geometry_guided_v2/endpoint_contract.py"),
        remote_path="/root/endpoint_contract.py",
    )
if _compat_allowlist_local.is_file():
    image = image.add_local_file(str(_compat_allowlist_local), remote_path=str(COMPAT_ALLOWLIST_PATH))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_json_atomic(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(value, f, ensure_ascii=False, allow_nan=False, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _compatibility_runtime_gate(response: dict, input_kind: str) -> dict:
    diagnostics = response.get("diagnostics", {})
    torch_version = str(diagnostics.get("torch_version", ""))
    # PyTorch exposes its CUDA build as a PEP 440 local suffix (e.g. 2.6.0+cu124).
    # The frozen dependency pin is the upstream release, not that build suffix.
    torch_base = torch_version.split("+", 1)[0]
    return {
        "preflight_passed": diagnostics.get("preflight_passed") is True,
        "cuda_available": diagnostics.get("cuda_available") is True,
        "gpu_h200": "H200" in str(diagnostics.get("gpu_name", "")),
        "gpu_memory_at_least_130_gib": isinstance(diagnostics.get("gpu_memory_gib"), (float, int))
            and diagnostics["gpu_memory_gib"] >= 130,
        "model_revision_match": diagnostics.get("model_revision") == MODEL_REVISION,
        "bf16_active": diagnostics.get("model_parameter_dtype") == "torch.bfloat16",
        "text_sdpa_active": diagnostics.get("resolved_text_attention") == "sdpa",
        "visual_sdpa_active": diagnostics.get("visual_uses_sdpa") is True,
        "torch_pinned": torch_base == "2.6.0",
        "transformers_pinned": diagnostics.get("transformers_version") == "4.51.3",
        "qwen_utils_pinned": diagnostics.get("qwen_vl_utils_version") == "0.0.10",
        "generated_token_cap_respected": isinstance(diagnostics.get("generated_token_count"), int)
            and diagnostics["generated_token_count"] <= 128,
        "attention_mask_recorded": diagnostics.get("attention_mask_shape") is not None,
        "image_input_recorded": (input_kind == "text-only" and diagnostics.get("frame_count") == 0)
            or (input_kind == "image-text" and diagnostics.get("frame_count") == COMPAT_FRAME_COUNT
                and (diagnostics.get("visual_token_count") or 0) > 0),
    }


@app.cls(image=image, gpu="H200", cpu=4, memory=32768, max_containers=1,
        scaledown_window=120, timeout=60, startup_timeout=300, retries=0,
        volumes={VOLUME_MOUNT: model_volume})
class GeometryPilotV2Inference:
    @modal.enter()
    def load(self) -> None:
        self.model = self.processor = None
        self.process_vision_info = None
        self.runtime = {"model_id": MODEL_ID, "expected_revision": MODEL_REVISION,
                        "requested_dtype": "bfloat16", "requested_attention": "sdpa",
                        "preflight_passed": False}
        self.init_error = None
        try:
            import torch
            from qwen_vl_utils import process_vision_info
            from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
            self.torch = torch
            self.runtime.update({"torch_version": torch.__version__,
                                 "transformers_version": __import__("transformers").__version__,
                                 "qwen_vl_utils_version": __import__("importlib.metadata", fromlist=["version"]).version("qwen-vl-utils"),
                                 "python_version": __import__("platform").python_version(),
                                 "cuda_available": torch.cuda.is_available()})
            if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
                raise RuntimeError("CUDA with BF16 support is required")
            props = torch.cuda.get_device_properties(0)
            self.runtime.update({"gpu_name": props.name, "gpu_memory_gib": props.total_memory / 1024**3})
            if "H200" not in props.name or props.total_memory / 1024**3 < 130:
                raise RuntimeError("Expected H200 with at least 130 GiB")
            if not ALLOWLIST_PATH.is_file():
                raise RuntimeError("v2 allowlist was not staged; refusing execution")
            allowlist = json.loads(ALLOWLIST_PATH.read_text())
            if allowlist.get("manifest_sha256") != os.environ.get("GEOMETRY_V2_MANIFEST_SHA256"):
                raise RuntimeError("allowlist manifest hash is not bound to deployment configuration")
            if len(allowlist.get("requests", {})) != 24:
                raise RuntimeError("expected an exact 24-ID allowlist")
            self.allowlist = allowlist["requests"]
            if not COMPAT_ALLOWLIST_PATH.is_file():
                raise RuntimeError("synthetic compatibility allowlist was not staged")
            compat_raw = COMPAT_ALLOWLIST_PATH.read_bytes()
            if _sha(compat_raw) != os.environ.get("GEOMETRY_V2_COMPAT_ALLOWLIST_SHA256"):
                raise RuntimeError("synthetic compatibility allowlist hash mismatch")
            compat_allowlist = json.loads(compat_raw)
            if compat_allowlist.get("purpose") != "synthetic_endpoint_compatibility_only" or len(compat_allowlist.get("requests", {})) != 2:
                raise RuntimeError("expected exactly two synthetic compatibility IDs")
            if set(compat_allowlist["requests"]) != {"compat-text-only-v2", "compat-image-text-v2"}:
                raise RuntimeError("unexpected compatibility request IDs")
            self.compat_allowlist = compat_allowlist["requests"]
            model_volume.reload()
            existing_claims = {p.stem for p in (RUN_ROOT / "claims").glob("*.json")}
            existing_results = {p.stem for p in (RUN_ROOT / "results").glob("*.json")}
            if existing_claims - set(self.allowlist) or existing_results - set(self.allowlist):
                raise RuntimeError("formal v2 ledger contains IDs outside the frozen allowlist")
            if existing_results - existing_claims:
                raise RuntimeError("formal v2 result exists without its durable at-most-once claim")
            marker = Path(MODEL_DIR) / ".seeing_enough_revision"
            checkpoint_audit = Path(MODEL_DIR) / ".seeing_enough_checkpoint_audit.json"
            if not marker.is_file() or marker.read_text().strip() != MODEL_REVISION:
                raise RuntimeError("cached model revision marker missing or mismatched")
            audit = json.loads(checkpoint_audit.read_text())
            if audit.get("model_id") != MODEL_ID or audit.get("revision") != MODEL_REVISION:
                raise RuntimeError("checkpoint audit mismatch")
            self.runtime["model_revision"] = audit["revision"]
            missing = [name for name in audit.get("weight_shards", []) if not (Path(MODEL_DIR) / name).is_file()]
            if not audit.get("weight_shards") or missing:
                raise RuntimeError(f"checkpoint incomplete: {missing}")
            import time
            start = time.perf_counter()
            self.model = Qwen2_5_VLForConditionalGeneration.from_pretrained(
                MODEL_DIR, torch_dtype=torch.bfloat16, device_map="auto",
                local_files_only=True, attn_implementation="sdpa")
            self.processor = AutoProcessor.from_pretrained(MODEL_DIR, local_files_only=True)
            self.process_vision_info = process_vision_info
            self.runtime["model_load_seconds"] = time.perf_counter() - start
            self.runtime["model_parameter_dtype"] = str(self.model.dtype)
            self.runtime["resolved_text_attention"] = getattr(self.model.config, "_attn_implementation", None)
            visual = getattr(self.model, "visual", None)
            if visual is None:
                visual = getattr(getattr(self.model, "model", None), "visual", None)
            if visual is None or not getattr(visual, "blocks", None):
                raise RuntimeError("visual attention modules unavailable for inspection")
            visual_source = inspect.getsource(type(visual.blocks[0].attn).forward)
            self.runtime["visual_uses_sdpa"] = "scaled_dot_product_attention" in visual_source
            if (self.model.dtype != torch.bfloat16 or self.runtime["resolved_text_attention"] != "sdpa"
                    or not self.runtime["visual_uses_sdpa"]):
                raise RuntimeError("BF16/SDPA verification failed")
            self.runtime["preflight_passed"] = True
            print(json.dumps({"event": "geometry_v2_preflight", **self.runtime}), flush=True)
        except BaseException as exc:
            self.init_error = {"type": type(exc).__module__ + "." + type(exc).__name__,
                               "message": str(exc), "traceback": traceback.format_exc()}
            import sys
            print(json.dumps({"event": "geometry_v2_initialization_failed", "error": self.init_error,
                              "runtime": self.runtime}), file=sys.stderr, flush=True)

    @modal.method()
    def infer(self, request_id: str, prompt: str, image_bytes: list[bytes],
              expected_frame_sha256: list[str]) -> str:
        if not self.runtime.get("preflight_passed"):
            return json.dumps({"ok": False, "error": self.init_error, "diagnostics": self.runtime})
        try:
            verify_allowlisted_payload(request_id, prompt, image_bytes,
                                        expected_frame_sha256, self.allowlist)
        except PermissionError as exc:
            return json.dumps({"ok": False, "error": {"type": "AllowlistError", "message": str(exc)}})
        except ValueError as exc:
            return json.dumps({"ok": False, "error": {"type": "InputIntegrityError", "message": str(exc)}})
        actual_hashes = [_sha(b) for b in image_bytes]
        claims = RUN_ROOT / "claims" / f"{request_id}.json"
        result_path = RUN_ROOT / "results" / f"{request_id}.json"
        model_volume.reload()
        if result_path.is_file():
            return result_path.read_text()
        try:
            claim_once(claims, request_id, self.allowlist.keys())
        except FileExistsError:
            return json.dumps({"ok": False, "error": {"type": "DuplicateRequest", "message": "claim exists; no retry"}})
        except PermissionError as exc:
            return json.dumps({"ok": False, "error": {"type": "AllowlistError", "message": str(exc)}})
        model_volume.commit()
        diagnostics = {"request_id": request_id, "frame_count": len(image_bytes),
                      "ordered_frame_sha256": actual_hashes, "image_dimensions": [],
                      "prompt_sha256": _sha(prompt.encode()),
                      "processor_tensor_shapes": {}, "input_token_count": None,
                      "visual_token_count": None}
        try:
            from PIL import Image
            import time
            images = []
            for raw in image_bytes:
                with Image.open(BytesIO(raw)) as im:
                    diagnostics["image_dimensions"].append(list(im.size))
                    images.append(im.convert("RGB"))
            prep_start = time.perf_counter()
            cpu_inputs = prepare_processor_inputs(self.processor, self.process_vision_info, prompt, images)
            diagnostics["preprocess_seconds"] = time.perf_counter() - prep_start
            diagnostics["processor_tensor_shapes"] = {
                k: list(v.shape) for k, v in cpu_inputs.items() if hasattr(v, "shape")
            }
            if "input_ids" not in cpu_inputs or "attention_mask" not in cpu_inputs:
                raise RuntimeError("processor omitted required text inputs or attention mask")
            diagnostics["input_token_count"] = int(cpu_inputs["input_ids"].shape[-1])
            diagnostics["attention_mask_shape"] = list(cpu_inputs["attention_mask"].shape)
            grid = cpu_inputs.get("image_grid_thw")
            diagnostics["image_grid_thw"] = grid.tolist() if grid is not None else None
            if grid is not None:
                merge = int(getattr(self.model.config.vision_config, "spatial_merge_size", 2))
                diagnostics["visual_token_count"] = sum(int(t)*int(h)*int(w)//merge**2 for t,h,w in grid.tolist())
            inputs = cpu_inputs.to(self.model.device)
            self.torch.cuda.synchronize(); self.torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            generated = generate_frozen(self.model, inputs)
            self.torch.cuda.synchronize()
            diagnostics["generation_seconds"] = time.perf_counter() - start
            diagnostics["generated_token_count"] = int(generated.shape[-1] - inputs.input_ids.shape[-1])
            diagnostics["peak_allocated_gib"] = self.torch.cuda.max_memory_allocated()/1024**3
            diagnostics["peak_reserved_gib"] = self.torch.cuda.max_memory_reserved()/1024**3
            raw = self.processor.batch_decode(generated[:, inputs.input_ids.shape[-1]:],
                skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
            result = {"ok": True, "request_id": request_id, "raw_output": raw,
                      "diagnostics": {**self.runtime, **diagnostics}}
        except BaseException as exc:
            result = {"ok": False, "request_id": request_id,
                      "error": {"type": type(exc).__module__ + "." + type(exc).__name__,
                                "message": str(exc), "traceback": traceback.format_exc()},
                      "diagnostics": {**self.runtime, **diagnostics}}
        _write_json_atomic(result_path, result)
        model_volume.commit()
        return json.dumps(result, ensure_ascii=False, allow_nan=False)

    @modal.method()
    def infer_compat(self, request_id: str, prompt: str, image_bytes: list[bytes],
                     expected_frame_sha256: list[str]) -> str:
        """One-shot synthetic compatibility request; isolated from formal IDs/results."""
        if not self.runtime.get("preflight_passed"):
            return json.dumps({"ok": False, "error": self.init_error,
                               "diagnostics": self.runtime}, ensure_ascii=False)
        spec = self.compat_allowlist.get(request_id)
        if spec is None:
            return json.dumps({"ok": False, "error": {"type": "AllowlistError",
                "message": "request ID is outside the two synthetic compatibility IDs"}})
        if _sha(prompt.encode()) != spec["prompt_sha256"]:
            return json.dumps({"ok": False, "error": {"type": "InputIntegrityError",
                "message": "compatibility prompt hash mismatch"}})
        if expected_frame_sha256 != spec["frame_sha256"] or len(image_bytes) != len(expected_frame_sha256):
            return json.dumps({"ok": False, "error": {"type": "InputIntegrityError",
                "message": "compatibility image count/order mismatch"}})
        actual_hashes = [_sha(b) for b in image_bytes]
        if actual_hashes != expected_frame_sha256:
            return json.dumps({"ok": False, "error": {"type": "InputIntegrityError",
                "message": "compatibility image bytes differ from synthetic allowlist"}})
        result_path = COMPAT_RUN_ROOT / "results" / f"{request_id}.json"
        claim_path = COMPAT_RUN_ROOT / "claims" / f"{request_id}.json"
        model_volume.reload()
        if result_path.is_file():
            return json.dumps({"ok": False, "error": {"type": "DuplicateRequest",
                "message": "compatibility result already exists; no repeat"}})
        try:
            claim_once(claim_path, request_id, self.compat_allowlist.keys())
        except FileExistsError:
            return json.dumps({"ok": False, "error": {"type": "DuplicateRequest",
                "message": "compatibility request was already claimed; no retry"}})
        model_volume.commit()
        diagnostics = {"request_id": request_id, "compatibility_only": True,
            "frame_count": len(image_bytes), "ordered_frame_sha256": actual_hashes,
            "image_dimensions": [], "prompt_sha256": _sha(prompt.encode()),
            "processor_tensor_shapes": {}, "input_token_count": None,
            "visual_token_count": None, "max_new_tokens": 128}
        try:
            from PIL import Image
            import time
            images = []
            for raw in image_bytes:
                with Image.open(BytesIO(raw)) as im:
                    diagnostics["image_dimensions"].append(list(im.size))
                    images.append(im.convert("RGB"))
            prep_start = time.perf_counter()
            cpu_inputs = prepare_processor_inputs(self.processor, self.process_vision_info,
                                                  prompt, images)
            diagnostics["preprocess_seconds"] = time.perf_counter() - prep_start
            diagnostics["processor_tensor_shapes"] = {k: list(v.shape)
                for k, v in cpu_inputs.items() if hasattr(v, "shape")}
            if "input_ids" not in cpu_inputs or "attention_mask" not in cpu_inputs:
                raise RuntimeError("processor omitted input IDs or attention mask")
            diagnostics["input_token_count"] = int(cpu_inputs["input_ids"].shape[-1])
            diagnostics["attention_mask_shape"] = list(cpu_inputs["attention_mask"].shape)
            grid = cpu_inputs.get("image_grid_thw")
            diagnostics["image_grid_thw"] = grid.tolist() if grid is not None else None
            if grid is not None:
                merge = int(getattr(self.model.config.vision_config, "spatial_merge_size", 2))
                diagnostics["visual_token_count"] = sum(int(t)*int(h)*int(w)//merge**2
                                                          for t, h, w in grid.tolist())
            inputs = cpu_inputs.to(self.model.device)
            self.torch.cuda.synchronize()
            self.torch.cuda.reset_peak_memory_stats()
            start = time.perf_counter()
            generated = generate_frozen(self.model, inputs)
            self.torch.cuda.synchronize()
            diagnostics["generation_seconds"] = time.perf_counter() - start
            diagnostics["generated_token_count"] = int(generated.shape[-1] - inputs.input_ids.shape[-1])
            diagnostics["peak_allocated_gib"] = self.torch.cuda.max_memory_allocated()/1024**3
            diagnostics["peak_reserved_gib"] = self.torch.cuda.max_memory_reserved()/1024**3
            raw = self.processor.batch_decode(generated[:, inputs.input_ids.shape[-1]:],
                skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
            result = {"ok": True, "request_id": request_id, "raw_output": raw,
                      "diagnostics": {**self.runtime, **diagnostics}}
        except BaseException as exc:
            result = {"ok": False, "request_id": request_id,
                "error": {"type": type(exc).__module__ + "." + type(exc).__name__,
                          "message": str(exc), "traceback": traceback.format_exc()},
                "diagnostics": {**self.runtime, **diagnostics}}
        _write_json_atomic(result_path, result)
        model_volume.commit()
        return json.dumps(result, ensure_ascii=False, allow_nan=False)


@app.local_entrypoint()
def run_compatibility() -> None:
    """Run exactly two synthetic requests once; stop on any failed response."""
    import time
    compat_root = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_2026-12-06"
    attempt_root = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_retry_01_2026-12-06"
    manifest_path = compat_root / "compatibility_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest_sha = _sha(manifest_path.read_bytes())
    if manifest_sha != (compat_root / "compatibility_manifest.sha256").read_text().split()[0]:
        raise RuntimeError("local compatibility manifest integrity failed")
    results_path = attempt_root / "responses.jsonl"
    if results_path.exists() or (attempt_root / "compatibility_pass.json").exists():
        raise RuntimeError("retry attempt output exists; refusing duplicate execution")
    attempt_root.mkdir(parents=True, exist_ok=True)
    expected = ["compat-text-only-v2", "compat-image-text-v2"]
    if [r["request_id"] for r in manifest["requests"]] != expected:
        raise RuntimeError("compatibility run must contain exactly two frozen requests")
    handle = GeometryPilotV2Inference()
    started = time.time()
    for row in manifest["requests"]:
        images = [p.read_bytes() for p in (compat_root / rel for rel in row["image_paths"])]
        request_start = time.time()
        try:
            raw = handle.infer_compat.remote(row["request_id"], row["prompt"], images,
                                              row["frame_sha256"])
            response = json.loads(raw)
        except BaseException as exc:
            response = {"ok": False, "request_id": row["request_id"],
                "client_error": {"type": type(exc).__name__, "message": str(exc)},
                "client_elapsed_seconds": time.time() - request_start}
        response["client_elapsed_seconds"] = time.time() - request_start
        response["input_kind"] = row["input_kind"]
        response["source_input_sha256"] = row["input_sha256"]
        if response.get("ok"):
            from src.course_engine.runner import parse_response
            parsed = parse_response(response.get("raw_output", ""), "core")
            response["parse_valid"] = bool(parsed.valid)
            response["parsed_answer"] = parsed.answer
            response["runtime_gate"] = _compatibility_runtime_gate(response, row["input_kind"])
        with results_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
            f.flush(); os.fsync(f.fileno())
        print(json.dumps({"compatibility_request": row["request_id"],
                          "ok": response.get("ok"),
                          "runtime": response.get("diagnostics", {}).get("gpu_name"),
                          "elapsed_seconds": response["client_elapsed_seconds"]}), flush=True)
        if (not response.get("ok") or not response.get("parse_valid")
                or not all(response.get("runtime_gate", {}).values())):
            raise RuntimeError("compatibility request failed; stop without retry")
    gate = {"status": "PASS", "requests": expected,
        "manifest_sha256": manifest["manifest_sha256"],
        "duration_seconds": time.time()-started,
        "note": "synthetic compatibility only; not evaluation output"}
    gate_path = attempt_root / "compatibility_pass.json"
    with gate_path.open("x", encoding="utf-8") as f:
        json.dump(gate, f, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())


@app.local_entrypoint()
def run_compatibility_image_text() -> None:
    """Continue the one approved pair of checks, submitting only the pending image-text request."""
    import time
    compat_input = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_2026-12-06"
    attempt_root = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_retry_01_2026-12-06"
    manifest = json.loads((compat_input / "compatibility_manifest.json").read_text())
    rows = {r["request_id"]: r for r in manifest["requests"]}
    response_path = attempt_root / "responses.jsonl"
    if not response_path.is_file():
        raise RuntimeError("text-only request record missing; refusing to submit image-text request")
    saved = [json.loads(line) for line in response_path.read_text().splitlines() if line.strip()]
    if len(saved) != 1 or saved[0].get("request_id") != "compat-text-only-v2":
        raise RuntimeError("expected exactly one prior text-only record; refusing duplicate or expanded checks")
    first = dict(saved[0])
    first["runtime_gate"] = _compatibility_runtime_gate(first, "text-only")
    if not first.get("ok") or not first.get("parse_valid") or not all(first["runtime_gate"].values()):
        raise RuntimeError("text-only compatibility did not pass; image-text request not submitted")
    row = rows["compat-image-text-v2"]
    if row["input_kind"] != "image-text" or len(row["image_paths"]) != COMPAT_FRAME_COUNT:
        raise RuntimeError("image-text synthetic fixture mismatch")
    images = [(compat_input / rel).read_bytes() for rel in row["image_paths"]]
    if [_sha(b) for b in images] != row["frame_sha256"]:
        raise RuntimeError("synthetic image fixture hash/order mismatch")
    handle = GeometryPilotV2Inference()
    request_start = time.time()
    try:
        raw = handle.infer_compat.remote(row["request_id"], row["prompt"], images, row["frame_sha256"])
        response = json.loads(raw)
    except BaseException as exc:
        response = {"ok": False, "request_id": row["request_id"],
            "client_error": {"type": type(exc).__name__, "message": str(exc)}}
    response["client_elapsed_seconds"] = time.time() - request_start
    response["input_kind"] = row["input_kind"]
    response["source_input_sha256"] = row["input_sha256"]
    if response.get("ok"):
        from src.course_engine.runner import parse_response
        parsed = parse_response(response.get("raw_output", ""), "core")
        response["parse_valid"] = bool(parsed.valid)
        response["parsed_answer"] = parsed.answer
        response["runtime_gate"] = _compatibility_runtime_gate(response, "image-text")
    with response_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
        f.flush(); os.fsync(f.fileno())
    if (not response.get("ok") or not response.get("parse_valid")
            or not all(response.get("runtime_gate", {}).values())):
        raise RuntimeError("image-text compatibility failed; stop without retry")
    # Store the corrected version-suffix interpretation separately; never rewrite
    # the original text-only response record.
    assessment = {"status": "PASS", "request_ids": ["compat-text-only-v2", "compat-image-text-v2"],
        "text_only": {"runtime_gate": first["runtime_gate"],
            "torch_runtime_version": first.get("diagnostics", {}).get("torch_version"),
            "parse_valid": first.get("parse_valid"), "request_elapsed_seconds": first.get("client_elapsed_seconds")},
        "image_text": {"runtime_gate": response["runtime_gate"],
            "torch_runtime_version": response.get("diagnostics", {}).get("torch_version"),
            "parse_valid": response.get("parse_valid"), "request_elapsed_seconds": response.get("client_elapsed_seconds")},
        "manifest_sha256": _sha((compat_input / "compatibility_manifest.json").read_bytes()),
        "note": "two synthetic compatibility requests only; no evaluation inputs"}
    path = attempt_root / "compatibility_pass.json"
    with path.open("x", encoding="utf-8") as f:
        json.dump(assessment, f, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())


@app.local_entrypoint()
def run_formal() -> None:
    """Run each frozen formal request once after separate compatibility and budget gates."""
    import time
    from method_dev.geometry_guided_v2.endpoint_contract import remote_payload

    pilot_root = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2"
    compat_root = pilot_root / "live_compatibility_retry_01_2026-12-06"
    run_root = pilot_root / "formal_run_v2_2026-12-06"
    compat_gate = json.loads((compat_root / "compatibility_pass.json").read_text())
    budget_gate = json.loads((pilot_root / "formal_budget_gate_v2.json").read_text())
    if compat_gate.get("status") != "PASS":
        raise RuntimeError("synthetic live compatibility gate did not pass")
    if (budget_gate.get("status") != "PASS" or budget_gate.get("manifest_sha256") !=
            _sha((pilot_root / "pilot_manifest_v2.json").read_bytes()) or
            budget_gate.get("projected_total_usd", 1e9) > 8.0):
        raise RuntimeError("updated billing/resource gate missing or exceeds approved $8 planning envelope")
    result_path = run_root / "responses.jsonl"
    if (run_root / "completion.json").exists():
        raise RuntimeError("formal v2 run is already complete; refusing duplicate execution")
    manifest_path = pilot_root / "pilot_manifest_v2.json"
    if _sha(manifest_path.read_bytes()) != (pilot_root / "pilot_manifest_v2.sha256").read_text().split()[0]:
        raise RuntimeError("frozen v2 manifest hash mismatch")
    manifest = json.loads(manifest_path.read_text())
    if len(manifest.get("requests", [])) != 24:
        raise RuntimeError("formal v2 manifest must contain exactly 24 requests")
    run_root.mkdir(parents=True, exist_ok=True)
    existing_rows = []
    if result_path.exists():
        existing_rows = [json.loads(line) for line in result_path.read_text().splitlines() if line.strip()]
    existing_ids = [row.get("request_id") for row in existing_rows]
    expected_ids = [row["request_id"] for row in manifest["requests"]]
    if len(existing_ids) != len(set(existing_ids)) or set(existing_ids) - set(expected_ids):
        raise RuntimeError("local checkpoint contains duplicate or out-of-manifest IDs")
    handle = GeometryPilotV2Inference()
    response_count, failure_count = len(existing_rows), sum(not row.get("ok") for row in existing_rows)
    newly_submitted = 0
    start_all = time.time()
    for req in manifest["requests"]:
        if req["request_id"] in set(existing_ids):
            print(json.dumps({"request_id": req["request_id"], "skipped": "already checkpointed",
                              "reason": "at-most-once resume"}), flush=True)
            continue
        # This is host-side loading only. The remote payload contains opaque ID,
        # prompt, ordered image bytes and their public hashes, never labels.
        image_by_hash = {}
        for relative, digest in zip(req["selected_frame_paths_local_only"],
                                   req["model_input"]["frame_sha256"]):
            image_by_hash[digest] = (_source_root / relative).read_bytes()
        request_id, prompt, images, hashes = remote_payload(req, image_by_hash)
        request_start = time.time()
        try:
            raw = handle.infer.remote(request_id, prompt, images, hashes)
            response = json.loads(raw)
        except BaseException as exc:
            response = {"ok": False, "request_id": request_id,
                "client_error": {"type": type(exc).__name__, "message": str(exc)}}
        response["client_elapsed_seconds"] = time.time() - request_start
        # Condition/pair metadata is local analysis metadata only.
        response["condition_local_only"] = req["condition_local_only"]
        response["pair_id_local_only"] = req["pair_id_local_only"]
        response["history_id_local_only"] = req["history_id_local_only"]
        with result_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
            f.flush(); os.fsync(f.fileno())
        response_count += 1
        newly_submitted += 1
        failure_count += int(not response.get("ok"))
        print(json.dumps({"request_id": request_id, "attempted": response_count,
            "expected": 24, "ok": response.get("ok"),
            "elapsed_seconds": response["client_elapsed_seconds"]}), flush=True)
    if response_count != 24:
        raise RuntimeError(f"formal ledger has {response_count}/24 responses; no completion marker written")
    completion = {"status": "COMPLETED_WITH_FAILURES" if failure_count else "COMPLETED",
        "manifest_sha256": _sha(manifest_path.read_bytes()), "attempted_once": response_count,
        "newly_submitted_in_this_invocation": newly_submitted,
        "expected": 24, "failures": failure_count, "automatic_retries": 0,
        "duration_seconds": time.time() - start_all,
        "note": "each frozen request attempted once; failures preserved; no substitutions"}
    run_root.mkdir(parents=True, exist_ok=True)
    with (run_root / "completion.json").open("x", encoding="utf-8") as f:
        json.dump(completion, f, indent=2); f.write("\n"); f.flush(); os.fsync(f.fileno())
    print(json.dumps(completion, indent=2), flush=True)


@app.local_entrypoint()
def run_formal_resume() -> None:
    """Resume only manifest IDs absent from the reconciled durable-result ledger.

    This continuation fails closed on the first client/remote failure, preserving
    all prior attempts and never resubmitting a known successful ID.
    """
    import time
    from method_dev.geometry_guided_v2.endpoint_contract import (
        remote_payload, verify_allowlisted_payload,
    )

    pilot_root = _source_root / "outputs/method_development/geometry_guided_v2/pilot_v2"
    compat_root = pilot_root / "live_compatibility_retry_01_2026-12-06"
    original_run = pilot_root / "formal_run_v2_2026-12-06"
    resume_root = pilot_root / "formal_resume_01_2026-12-06"
    compat_gate = json.loads((compat_root / "compatibility_pass.json").read_text())
    budget_gate = json.loads((pilot_root / "formal_resume_budget_gate_v2.json").read_text())
    manifest_path = pilot_root / "pilot_manifest_v2.json"
    manifest_hash = _sha(manifest_path.read_bytes())
    if compat_gate.get("status") != "PASS":
        raise RuntimeError("live synthetic compatibility gate is not PASS")
    if (manifest_hash != (pilot_root / "pilot_manifest_v2.sha256").read_text().split()[0]
            or budget_gate.get("status") != "PASS"
            or budget_gate.get("manifest_sha256") != manifest_hash
            or budget_gate.get("projected_total_usd", 1e9) > 8.0):
        raise RuntimeError("manifest or updated $8 planning budget gate failed")
    if (resume_root / "responses.jsonl").exists() or (resume_root / "completion.json").exists():
        raise RuntimeError("resume attempt already exists; do not repeat")

    manifest = json.loads(manifest_path.read_text())
    if len(manifest.get("requests", [])) != 24:
        raise RuntimeError("resume expects exactly 24 frozen request IDs")
    prior_path = original_run / "reconciliation/effective_remote_successes.jsonl"
    prior = [json.loads(line) for line in prior_path.read_text().splitlines() if line.strip()]
    prior_ids = [row.get("request_id") for row in prior]
    allowlist = json.loads((pilot_root / "endpoint_allowlist_v2.json").read_text())["requests"]
    expected_ids = [row["request_id"] for row in manifest["requests"]]
    if len(prior_ids) != len(set(prior_ids)) or set(prior_ids) - set(expected_ids):
        raise RuntimeError("reconciled successes contain duplicate or out-of-manifest IDs")
    # Before resuming, the persisted first attempt must reconcile to exactly the
    # two remote successes already downloaded from Modal's durable Volume.
    if len(prior_ids) != 2:
        raise RuntimeError("expected exactly two durable successes before resume")

    resume_root.mkdir(parents=True, exist_ok=False)
    result_path = resume_root / "responses.jsonl"
    with result_path.open("x", encoding="utf-8") as stream:
        for row in prior:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        stream.flush(); os.fsync(stream.fileno())
    handle = GeometryPilotV2Inference()
    success_ids = set(prior_ids)
    pending = [req for req in manifest["requests"] if req["request_id"] not in success_ids]
    if len(pending) != 22:
        raise RuntimeError(f"expected 22 pending IDs after reconciliation, got {len(pending)}")
    failures = 0
    start_all = time.monotonic()
    newly_submitted = 0
    for req in pending:
        elapsed = time.monotonic() - start_all
        if elapsed >= 1740:
            failures += 1
            with result_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"ok": False, "request_id": req["request_id"],
                    "client_error": {"type": "WallTimeBudgetExhausted", "message": "1740-second resume limit reached; remaining IDs not submitted"}}, ensure_ascii=False) + "\n")
                stream.flush(); os.fsync(stream.fileno())
            break
        image_by_hash = {}
        for relative, digest in zip(req["selected_frame_paths_local_only"], req["model_input"]["frame_sha256"]):
            image_by_hash[digest] = (_source_root / relative).read_bytes()
        request_id, prompt, images, hashes = remote_payload(req, image_by_hash)
        verify_allowlisted_payload(request_id, prompt, images, hashes, allowlist)
        started = time.time()
        try:
            response = json.loads(handle.infer.remote(request_id, prompt, images, hashes))
        except BaseException as exc:
            response = {"ok": False, "request_id": request_id,
                "client_error": {"type": type(exc).__name__, "message": str(exc)}}
        response["client_elapsed_seconds"] = time.time() - started
        response["condition_local_only"] = req["condition_local_only"]
        response["pair_id_local_only"] = req["pair_id_local_only"]
        response["history_id_local_only"] = req["history_id_local_only"]
        with result_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(response, ensure_ascii=False, allow_nan=False) + "\n")
            stream.flush(); os.fsync(stream.fileno())
        newly_submitted += 1
        print(json.dumps({"request_id": request_id, "newly_submitted": newly_submitted,
            "pending_total": len(pending), "ok": response.get("ok"),
            "elapsed_seconds": response["client_elapsed_seconds"]}), flush=True)
        # Fail fast. No subsequent IDs are sent after a transport or model error.
        if not response.get("ok"):
            failures += 1
            break

    all_rows = [json.loads(line) for line in result_path.read_text().splitlines() if line.strip()]
    all_ids = [row.get("request_id") for row in all_rows]
    expected = set(expected_ids)
    completed = len(all_ids) == len(set(all_ids)) == 24 and set(all_ids) == expected
    summary = {"status": "COMPLETED" if completed and not failures else "PARTIAL_STOPPED",
        "manifest_sha256": manifest_hash, "expected_unique_ids": 24,
        "prior_durable_successes_seeded": len(prior_ids),
        "newly_submitted": newly_submitted, "response_or_error_records": len(all_rows),
        "unique_ids_recorded": len(set(all_ids)), "failures": failures,
        "automatic_retries": 0, "fail_fast": True,
        "duration_seconds": time.monotonic() - start_all,
        "note": "only IDs absent from the reconciled remote-success set were submitted; stop on first failure"}
    completion_path = resume_root / "completion.json"
    with completion_path.open("x", encoding="utf-8") as stream:
        json.dump(summary, stream, indent=2); stream.write("\n"); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps(summary, indent=2), flush=True)
