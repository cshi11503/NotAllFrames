#!/usr/bin/env python3
"""Generate one deterministic 2D contact/near-miss pair and E0-E3 PNG inputs.

The renderer is deliberately small and kinematic. Ground truth comes from a
fixed-step swept-circle geometry check, not from model output or filenames.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import platform
import shutil
from pathlib import Path

from PIL import Image, ImageDraw
import PIL

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "data/synthetic_physics/initial_pair"
FPS = 30
DURATION = 6.0
FRAME_COUNT = int(FPS * DURATION)
SUBSTEPS_PER_SECOND = 240
WIDTH, HEIGHT = 1280, 720
SCALE = 2
BUMPER = (320.0, 180.0)  # scene units; rendered at 2x to output pixels
BUMPER_RADIUS = 24.0
PUCK_RADIUS = 16.0
CONTACT_RADIUS = BUMPER_RADIUS + PUCK_RADIUS
START_DISTANCE = 120.0
MISS_RADIUS = 64.0
EVENT_START = 2.4
EVENT_END = 3.6
SEED = 20261203
CONDITIONS = {
    "E0": [FRAME_COUNT - 1],
    "E1": [6, 12, 18, 24, 30, 36, 42, 48, 132, 138, 144, 150, 156, 162, 168, 174],
    "E2": [72, 74, 77, 79, 82, 84, 86, 89, 91, 94, 96, 98, 101, 103, 106, 108],
}
CONDITIONS["E3"] = sorted(set(CONDITIONS["E1"] + CONDITIONS["E2"]))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def state(history: str, t: float) -> tuple[float, float]:
    """Return puck center. Histories share state outside [EVENT_START, EVENT_END]."""
    left = BUMPER[0] - START_DISTANCE
    right = BUMPER[0] + START_DISTANCE
    if t <= EVENT_START:
        u = smoothstep(t / EVENT_START)
        return (80.0 + (left - 80.0) * u, BUMPER[1])
    if t >= EVENT_END:
        u = smoothstep((t - EVENT_END) / (DURATION - EVENT_END))
        return (right + (520.0 - right) * u, BUMPER[1])

    u = (t - EVENT_START) / (EVENT_END - EVENT_START)
    theta = math.pi * (1.0 - smoothstep(u))
    if history == "contact":
        if u < 0.2:
            radius = START_DISTANCE - (START_DISTANCE - CONTACT_RADIUS) * smoothstep(u / 0.2)
        elif u <= 0.8:
            radius = CONTACT_RADIUS
        else:
            radius = CONTACT_RADIUS + (START_DISTANCE - CONTACT_RADIUS) * smoothstep((u - 0.8) / 0.2)
    elif history == "near_miss":
        radius = START_DISTANCE - (START_DISTANCE - MISS_RADIUS) * math.sin(math.pi * u) ** 2
    else:
        raise ValueError(f"Unknown history: {history}")
    return (
        BUMPER[0] + radius * math.cos(theta),
        BUMPER[1] - radius * math.sin(theta),
    )


def separation(x: float, y: float) -> float:
    return math.hypot(x - BUMPER[0], y - BUMPER[1]) - CONTACT_RADIUS


def render(history: str, t: float) -> Image.Image:
    """Render one lossless 1280x720 frame with deterministic Pillow primitives."""
    s = SCALE
    image = Image.new("RGB", (WIDTH, HEIGHT), (246, 246, 242))
    d = ImageDraw.Draw(image)
    # Fixed tabletop and border; no text, labels, shadows, or animated lighting.
    d.rounded_rectangle((38*s, 34*s, 602*s, 326*s), radius=16*s,
                        fill=(239, 237, 229), outline=(192, 190, 183), width=2*s)
    d.line((54*s, 300*s, 586*s, 300*s), fill=(218, 216, 207), width=2*s)
    # Fixed bumper.
    cx, cy = BUMPER
    br = BUMPER_RADIUS
    d.ellipse(((cx-br)*s, (cy-br)*s, (cx+br)*s, (cy+br)*s),
              fill=(62, 104, 148), outline=(35, 65, 96), width=4*s)
    d.ellipse(((cx-13)*s, (cy-15)*s, (cx+2)*s, (cy-1)*s), fill=(111, 148, 184))
    # Moving red puck.
    x, y = state(history, t)
    pr = PUCK_RADIUS
    d.ellipse(((x-pr)*s, (y-pr)*s, (x+pr)*s, (y+pr)*s),
              fill=(202, 74, 64), outline=(120, 41, 38), width=4*s)
    d.ellipse(((x-13)*s, (y-16)*s, (x+1)*s, (y-2)*s), fill=(233, 131, 118))
    return image


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def id_for(value: str, prefix: str) -> str:
    return prefix + hashlib.sha256(f"seeing-enough-course-v1/{SEED}/{value}".encode()).hexdigest()[:12].upper()


def generate(out: Path, force: bool = False) -> dict:
    if out.exists():
        if not force:
            raise FileExistsError(f"Output exists; refusing to overwrite: {out}")
        shutil.rmtree(out)
    full = out / "private/source_frames"
    visible = out / "model_visible/inputs"
    full.mkdir(parents=True, exist_ok=True)
    visible.mkdir(parents=True, exist_ok=True)

    private_histories = {"contact": "yes", "near_miss": "no"}
    frame_manifest: list[dict] = []
    input_manifest: list[dict] = []
    pair_id = id_for("pair-001", "P")
    history_ids = {h: id_for(h, "H") for h in private_histories}
    frames: dict[str, list[Path]] = {}

    for history, answer in private_histories.items():
        hdir = full / history
        hdir.mkdir(parents=True, exist_ok=True)
        frames[history] = []
        for index in range(FRAME_COUNT):
            t = index / FPS
            p = hdir / f"frame_{index:06d}.png"
            render(history, t).save(p, format="PNG", optimize=False)
            frames[history].append(p)
            x, y = state(history, t)
            frame_manifest.append({
                "pair_id": pair_id,
                "history_id": history_ids[history],
                "source_frame_index": index,
                "timestamp_seconds": f"{t:.6f}",
                "source_frame_sha256": sha256(p),
                "puck_x": f"{x:.6f}",
                "puck_y": f"{y:.6f}",
                "answer": answer,
            })
        for condition, indices in CONDITIONS.items():
            sample_id = id_for(f"{history}/{condition}", "S")
            sample_dir = visible / sample_id
            sample_dir.mkdir(parents=True, exist_ok=True)
            for order, index in enumerate(indices):
                dest = sample_dir / f"frame_{order:03d}.png"
                shutil.copyfile(frames[history][index], dest)
                input_manifest.append({
                    "sample_id": sample_id,
                    "pair_id": pair_id,
                    "history_id": history_ids[history],
                    "condition": condition,
                    "source_frame_index": index,
                    "timestamp_seconds": f"{index/FPS:.6f}",
                    "answer": answer,
                    "input_frame": dest.relative_to(out).as_posix(),
                    "input_frame_sha256": sha256(dest),
                })

    # Simulator-derived event trace, sampled at a fixed 1/240-second step.
    trace_rows: list[dict] = []
    steps = int(DURATION * SUBSTEPS_PER_SECOND)
    for history, answer in private_histories.items():
        min_gap = float("inf")
        contact_steps = 0
        for step in range(steps + 1):
            t = step / SUBSTEPS_PER_SECOND
            x, y = state(history, t)
            gap = separation(x, y)
            min_gap = min(min_gap, gap)
            is_contact = gap <= 0.5
            contact_steps += int(is_contact)
            trace_rows.append({
                "pair_id": pair_id,
                "history_id": history_ids[history],
                "time_seconds": f"{t:.6f}",
                "puck_x": f"{x:.6f}",
                "puck_y": f"{y:.6f}",
                "signed_surface_gap_px": f"{gap:.6f}",
                "contact": str(is_contact).lower(),
            })
        if answer == "yes" and contact_steps < int(0.40 * SUBSTEPS_PER_SECOND):
            raise AssertionError("Positive history lacks sustained contact")
        if answer == "no" and min_gap < 1.5 * PUCK_RADIUS:
            raise AssertionError(f"Negative history clearance below 1.5 puck radii: {min_gap}")

    manifest = {
        "project": "Seeing Enough: Evidence Sufficiency and Recovery in Embodied Video Reasoning",
        "pilot": "controlled_synthetic_physics_initial_pair",
        "model_question": "During its pass around the blue bumper, does the red puck touch it?",
        "generation_seed": SEED,
        "renderer": "Pillow deterministic vector renderer; 2D kinematic path",
        "python_version": platform.python_version(),
        "pillow_version": PIL.__version__,
        "ground_truth": "fixed-step swept-circle signed separation at 240 Hz; contact threshold <=0.5 px",
        "negative_path_minimum_clearance_scene_units": 1.5 * PUCK_RADIUS,
        "negative_path_minimum_clearance_output_pixels": 1.5 * PUCK_RADIUS * SCALE,
        "render_scale": SCALE,
        "fps": FPS,
        "duration_seconds": DURATION,
        "frame_count_per_history": FRAME_COUNT,
        "resolution": [WIDTH, HEIGHT],
        "event_opportunity_window_seconds": [EVENT_START, EVENT_END],
        "conditions": {k: list(v) for k, v in CONDITIONS.items()},
        "history_labels": private_histories,
        "model_inference_performed": False,
        "human_validation_status": "pending two independent external reviewers",
        "note": "Only one initial pair is generated. This is not an inferential sample.",
    }
    write_csv(out / "private/source_frame_manifest.csv", frame_manifest, list(frame_manifest[0]))
    write_csv(out / "private/input_manifest.csv", input_manifest, list(input_manifest[0]))
    write_csv(out / "private/simulator_trace.csv", trace_rows, list(trace_rows[0]))
    (out / "private/ground_truth_key.json").write_text(json.dumps({
        "pair_id": pair_id,
        "history_id_to_answer": {history_ids[h]: a for h, a in private_histories.items()},
        "history_id_to_private_label": history_ids,
        "event_opportunity_window_seconds": [EVENT_START, EVENT_END],
        "contact_ground_truth": {history_ids[h]: a == "yes" for h, a in private_histories.items()},
    }, indent=2) + "\n", encoding="utf-8")
    (out / "private/generation_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    report = generate(args.output, force=args.force)
    print(json.dumps({
        "output": str(args.output),
        "histories": 2,
        "source_frames": FRAME_COUNT * 2,
        "model_visible_inputs": sum(len(v) for v in CONDITIONS.values()) * 2,
        "condition_frame_counts": {k: len(v) for k, v in CONDITIONS.items()},
        "human_validation_status": report["human_validation_status"],
        "inference": False,
    }, indent=2))


if __name__ == "__main__":
    main()
