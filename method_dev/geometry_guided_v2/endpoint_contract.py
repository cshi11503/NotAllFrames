"""Pure Python endpoint contract helpers; safe for offline mock tests."""
from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any, Callable, Sequence


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def make_user_message(prompt: str, images_rgb: Sequence[Any]) -> list[dict]:
    content = [{"type": "image", "image": image} for image in images_rgb]
    content.append({"type": "text", "text": prompt})
    return [{"role": "user", "content": content}]


def prepare_processor_inputs(processor: Any, process_vision_info: Callable,
                            prompt: str, images_rgb: Sequence[Any]) -> Any:
    """Match the frozen Qwen chat-template path without fabricating images."""
    messages = make_user_message(prompt, images_rgb)
    templated = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    if images_rgb:
        image_inputs, video_inputs = process_vision_info(messages)
    else:
        # Explicitly avoid a dummy visual token/image for Geometry-only.
        image_inputs, video_inputs = None, None
    return processor(text=[templated], images=image_inputs, videos=video_inputs,
                     padding=True, return_tensors="pt")


def generate_frozen(model: Any, inputs: Any) -> Any:
    """Preserve the frozen call: max token cap only, no generation overrides."""
    return model.generate(**inputs, max_new_tokens=128)


def remote_payload(request: dict, image_bytes_by_hash: dict[str, bytes]) -> tuple[str, str, list[bytes], list[str]]:
    """Build only the endpoint allowlist fields; strip condition and private metadata."""
    required = {"request_id", "prompt", "model_input"}
    if not required.issubset(request):
        raise ValueError("request lacks required frozen fields")
    model_input = request["model_input"]
    if set(model_input) != {"question", "prompt", "frame_sha256", "structured_observations"}:
        raise ValueError("unexpected model_input fields")
    if model_input["prompt"] != request["prompt"]:
        raise ValueError("prompt mismatch")
    hashes = list(model_input["frame_sha256"])
    images = []
    for frame_hash in hashes:
        if frame_hash not in image_bytes_by_hash:
            raise FileNotFoundError(f"frame bytes missing: {frame_hash}")
        images.append(image_bytes_by_hash[frame_hash])
    return request["request_id"], request["prompt"], images, hashes


def verify_allowlisted_payload(request_id: str, prompt: str, image_bytes: Sequence[bytes],
                               expected_frame_sha256: Sequence[str], allowlist: dict) -> None:
    """Validate request identity and byte provenance before any generation."""
    spec = allowlist.get(request_id)
    if spec is None:
        raise PermissionError("request ID is outside the frozen allowlist")
    if sha256(prompt.encode()) != spec["prompt_sha256"]:
        raise ValueError("prompt hash mismatch")
    if list(expected_frame_sha256) != spec["frame_sha256"] or len(image_bytes) != len(spec["frame_sha256"]):
        raise ValueError("frame count/order mismatch")
    if [sha256(payload) for payload in image_bytes] != spec["frame_sha256"]:
        raise ValueError("image-byte hash mismatch")


class AtMostOnceClaims:
    """In-process duplicate guard. Production endpoint also persists claims to Volume."""
    def __init__(self, allowed_ids: Sequence[str]):
        self.allowed = frozenset(allowed_ids)
        self.claimed: set[str] = set()
        self.lock = threading.Lock()

    def claim(self, request_id: str) -> None:
        with self.lock:
            if request_id not in self.allowed:
                raise PermissionError("request ID is outside the frozen allowlist")
            if request_id in self.claimed:
                raise FileExistsError("duplicate request ID refused")
            self.claimed.add(request_id)


def claim_once(path: Path, request_id: str, allowed_ids: Sequence[str]) -> None:
    """Atomically persist a claim before generation; a claim is never retried."""
    if request_id not in set(allowed_ids):
        raise PermissionError("request ID is outside the frozen allowlist")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump({"request_id": request_id, "state": "claimed_before_generation"}, stream)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
