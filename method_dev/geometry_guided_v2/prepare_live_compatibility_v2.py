"""Create exactly two non-evaluation fixtures for the v2 live endpoint check."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

from geometry import prompt_for

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2/live_compatibility_2026-12-06"
WIDTH, HEIGHT, COUNT = 1280, 720, 16


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _atomic(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)


def _observation(i: int) -> dict:
    # Synthetic toy coordinates only; these are not read from project videos.
    red_x = 220 + i * 46
    blue_x = 890
    red_r, blue_r, y = 30.0, 54.0, 360.0
    separation = float(red_x - blue_x)  # signed center offset; explicitly toy data
    return {
        "frame_index": i,
        "timestamp_s": round(i / 15.0, 6),
        "coordinate_system": "synthetic demo pixels; origin top-left",
        "red_object": {"center_px": [red_x, y], "center_error_allowance_px": 2.0,
                       "estimated_radius_px": red_r, "radius_error_allowance_px": 1.0},
        "blue_object": {"center_px": [blue_x, y], "center_error_allowance_px": 2.0,
                        "estimated_radius_px": blue_r, "radius_error_allowance_px": 1.0},
        "surface_separation_estimate_px": round(abs(separation) - red_r - blue_r, 3),
        "surface_separation_error_allowance_px": 7.0,
        "surface_separation_interval_px": [round(abs(separation)-red_r-blue_r-7, 3),
                                           round(abs(separation)-red_r-blue_r+7, 3)],
        "uncertainty_semantics": "synthetic fixture values for software compatibility only; not calibrated or certified",
    }


def build() -> dict:
    if (OUT / "responses.jsonl").exists() or (OUT / "compatibility_pass.json").exists():
        raise RuntimeError("live compatibility already attempted; preserve records and do not repeat")
    OUT.mkdir(parents=True, exist_ok=True)
    rows = [_observation(i) for i in range(COUNT)]
    question = "Did the red disc touch the blue disc in these synthetic observations?"
    geom_prompt = prompt_for("geometry_only", question, rows)
    visual_prompt = (
        "Answer the factual question using only the ordered synthetic RGB frames. "
        "Do not infer unobserved events. Return exactly one JSON object with keys answer, confidence, "
        "observed_evidence, missing_evidence, requested_observation. answer must be Yes, No, or "
        "Insufficient Evidence; confidence must be 0..1; evidence fields must be arrays of short statements; "
        "requested_observation must be a string or null.\nQuestion: " + question
    )
    frame_paths, frame_hashes = [], []
    for i in range(COUNT):
        frame = Image.new("RGB", (WIDTH, HEIGHT), (238, 236, 228))
        draw = ImageDraw.Draw(frame)
        red_x = 220 + i * 46
        blue_x, y = 890, 360
        draw.ellipse((red_x-30, y-30, red_x+30, y+30), fill=(205, 70, 62), outline=(93, 31, 28), width=4)
        draw.ellipse((blue_x-54, y-54, blue_x+54, y+54), fill=(52, 105, 153), outline=(27, 49, 70), width=4)
        frame_path = OUT / "synthetic_frames" / f"frame_{i:02d}.png"
        frame_path.parent.mkdir(parents=True, exist_ok=True)
        frame.save(frame_path, format="PNG", optimize=False)
        data = frame_path.read_bytes()
        frame_paths.append(str(frame_path.relative_to(OUT)))
        frame_hashes.append(sha(data))

    model = {
        "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
        "revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
        "precision": "bfloat16", "attention": "sdpa", "max_new_tokens": 128,
    }
    requests = [
        {"request_id": "compat-text-only-v2", "input_kind": "text-only",
         "prompt": geom_prompt, "image_paths": [], "frame_sha256": [],
         "input_sha256": sha(geom_prompt.encode()), "toy_observation_count": COUNT},
        {"request_id": "compat-image-text-v2", "input_kind": "image-text",
         "prompt": visual_prompt, "image_paths": frame_paths, "frame_sha256": frame_hashes,
         "input_sha256": sha(visual_prompt.encode() + b"\n" + "\n".join(frame_hashes).encode()),
         "frame_count": COUNT, "dimensions": [WIDTH, HEIGHT]},
    ]
    manifest = {"purpose": "synthetic_endpoint_compatibility_only", "not_evaluation_data": True,
                "model": model, "requests": requests}
    manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    _atomic(OUT / "compatibility_manifest.json", manifest_bytes)
    manifest_sha = sha(manifest_bytes)
    _atomic(OUT / "compatibility_manifest.sha256", f"{manifest_sha}  compatibility_manifest.json\n".encode())
    allow = {"purpose": "synthetic_endpoint_compatibility_only", "manifest_sha256": manifest_sha,
             "requests": {r["request_id"]: {"prompt_sha256": sha(r["prompt"].encode()),
                 "frame_sha256": r["frame_sha256"], "input_sha256": r["input_sha256"]} for r in requests}}
    allow_bytes = (json.dumps(allow, indent=2, sort_keys=True) + "\n").encode()
    _atomic(OUT / "compatibility_allowlist.json", allow_bytes)
    result = {"manifest_sha256": manifest_sha, "allowlist_sha256": sha(allow_bytes),
              "request_ids": [r["request_id"] for r in requests],
              "synthetic_frames": COUNT, "frame_size": [WIDTH, HEIGHT],
              "evaluation_frames_used": False, "existing_v2_manifest_modified": False}
    _atomic(OUT / "preparation_record.json", (json.dumps(result, indent=2) + "\n").encode())
    return result


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
