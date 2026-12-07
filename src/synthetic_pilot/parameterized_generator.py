"""Parameterized, deterministic contact-pair renderer and guarded batch planner.

This module is an infrastructure fork. It never touches the frozen initial_pair
directory. Batch materialization is disabled unless the caller explicitly passes
``approved=True``; this sprint only exercises pure in-memory functions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
import csv
import json
import platform
import shutil
import tempfile
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw
import PIL

FPS = 30
DURATION = 6.0
FRAME_COUNT = int(FPS * DURATION)
TRACE_HZ = 240
EVENT_START = 2.4
EVENT_END = 3.6
WIDTH, HEIGHT = 1280, 720
SCALE = 2
MAX_TOTAL_PILOT_PAIRS = 5
FROZEN_INITIAL_PAIR = Path(__file__).resolve().parents[2] / "data/synthetic_physics/initial_pair"
EVIDENCE_INDICES = {
    "E0": (179,),
    "E1": (6, 12, 18, 24, 30, 36, 42, 48, 132, 138, 144, 150, 156, 162, 168, 174),
    "E2": (72, 74, 77, 79, 82, 84, 86, 89, 91, 94, 96, 98, 101, 103, 106, 108),
}
EVIDENCE_INDICES["E3"] = tuple(sorted(set(EVIDENCE_INDICES["E1"] + EVIDENCE_INDICES["E2"])))


@dataclass(frozen=True)
class SceneConfig:
    """A matched pair configuration. Keep event timing and evidence budgets frozen."""

    pair_id: str = "P000"
    seed: int = 20261203
    bumper_x: float = 320.0
    bumper_y: float = 180.0
    bumper_radius: float = 24.0
    puck_radius: float = 16.0
    approach_distance: float = 120.0
    miss_clearance: float = 24.0  # surface gap in logical scene units
    outer_start_x: float = 80.0
    outer_end_x: float = 520.0
    arc_direction: int = 1  # +1 upper arc; -1 lower arc
    arc_easing_power: float = 1.0
    trajectory_easing: str = "smoothstep"
    event_start: float = EVENT_START
    event_end: float = EVENT_END
    # Optional balanced nuisance translation, applied to all objects equally.
    scene_offset_x: float = 0.0
    scene_offset_y: float = 0.0

    @property
    def contact_radius(self) -> float:
        return self.bumper_radius + self.puck_radius

    @property
    def miss_radius(self) -> float:
        return self.contact_radius + self.miss_clearance

    def validate(self) -> None:
        if self.arc_direction not in (-1, 1):
            raise ValueError("arc_direction must be -1 or +1")
        if self.trajectory_easing != "smoothstep":
            raise ValueError("Only the frozen smoothstep timing profile is supported")
        if not 0.75 <= self.arc_easing_power <= 1.25:
            raise ValueError("arc_easing_power must remain in the prereview range [0.75, 1.25]")
        if min(self.bumper_radius, self.puck_radius, self.approach_distance, self.miss_clearance) <= 0:
            raise ValueError("Radii, approach distance, and miss clearance must be positive")
        if self.miss_clearance < 1.5 * self.puck_radius:
            raise ValueError("Near-miss clearance must be at least 1.5 puck radii")
        if not (0 < self.event_start < self.event_end < DURATION):
            raise ValueError("Event interval must lie inside the fixed six-second clip")
        start_frame, end_frame = math.floor(self.event_start * FPS), math.ceil(self.event_end * FPS)
        if start_frame < 9 or end_frame > FRAME_COUNT - 10 or end_frame - start_frame < 15:
            raise ValueError("Event window leaves too few frames for E1/E2 sampling")
        if len(EVIDENCE_INDICES["E1"]) != 16 or len(EVIDENCE_INDICES["E2"]) != 16:
            raise AssertionError("Frozen E1/E2 budgets were changed")
        # Ensure all puck centers fit inside the rendered scene with a visible margin.
        cx, cy = self.center
        max_r = max(self.approach_distance, self.miss_radius)
        if cx - max_r - self.puck_radius < 0 or cx + max_r + self.puck_radius > WIDTH / SCALE:
            raise ValueError("Scene configuration moves puck outside horizontal canvas")
        if cy - max_r - self.puck_radius < 0 or cy + max_r + self.puck_radius > HEIGHT / SCALE:
            raise ValueError("Scene configuration moves puck outside vertical canvas")
        if (cx - max_r - self.puck_radius < 38 or cx + max_r + self.puck_radius > 602
                or cy - max_r - self.puck_radius < 34 or cy + max_r + self.puck_radius > 326):
            raise ValueError("Scene objects leave the tabletop/background region")
        if not 0 < self.outer_start_x + self.scene_offset_x < WIDTH / SCALE:
            raise ValueError("outer_start_x is outside scene")
        if not 0 < self.outer_end_x + self.scene_offset_x < WIDTH / SCALE:
            raise ValueError("outer_end_x is outside scene")

    @property
    def center(self) -> tuple[float, float]:
        return self.bumper_x + self.scene_offset_x, self.bumper_y + self.scene_offset_y

    @classmethod
    def from_seed(cls, seed: int, **overrides) -> "SceneConfig":
        """Derive a reproducible balanced scene translation from a seed.

        Seed-based variation changes only common scene translation; explicit
        size/path variations remain visible in the serialized config and should
        be balanced across the two opposed histories.
        """
        digest = hashlib.sha256(f"seeing-enough-scene-v1/{int(seed)}".encode()).digest()
        dx = (int.from_bytes(digest[:2], "big") / 65535.0 - 0.5) * 8.0
        dy = (int.from_bytes(digest[2:4], "big") / 65535.0 - 0.5) * 8.0
        values = {"seed": int(seed), "scene_offset_x": round(dx, 4), "scene_offset_y": round(dy, 4)}
        values.update(overrides)
        return cls(**values)


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def evidence_indices_for(config: SceneConfig) -> dict[str, tuple[int, ...]]:
    """Return per-config indices; defaults retain the exact frozen indices."""
    if config.event_start == EVENT_START and config.event_end == EVENT_END:
        return EVIDENCE_INDICES
    start = math.floor(config.event_start * FPS)
    end = math.ceil(config.event_end * FPS)
    before = tuple(round((j + 1) * (start - 1) / 8) for j in range(8))
    after_start = end + 1
    after_last = FRAME_COUNT - 2  # keep the separate E0 final frame out of E1
    after = tuple(after_start + round(j * (after_last - after_start) / 7) for j in range(8))
    event = tuple(round(start + j * (end - start) / 15) for j in range(16))
    indices = {"E0": (FRAME_COUNT - 1,), "E1": before + after, "E2": event}
    indices["E3"] = tuple(sorted(set(indices["E1"] + indices["E2"])))
    if len(set(indices["E1"])) != 16 or len(set(indices["E2"])) != 16 or len(indices["E3"]) != 32:
        raise ValueError("Could not construct unique equal-budget 16-frame E1/E2 conditions")
    return indices


def state(config: SceneConfig, history: str, t: float) -> tuple[float, float]:
    config.validate()
    cx, cy = config.center
    left, right = cx - config.approach_distance, cx + config.approach_distance
    if t <= config.event_start:
        u = smoothstep(t / config.event_start)
        return (config.outer_start_x + config.scene_offset_x + (left - (config.outer_start_x + config.scene_offset_x)) * u, cy)
    if t >= config.event_end:
        u = smoothstep((t - config.event_end) / (DURATION - config.event_end))
        return (right + (config.outer_end_x - cx - config.approach_distance) * u, cy)

    u = (t - config.event_start) / (config.event_end - config.event_start)
    theta = math.pi * (1.0 - smoothstep(u) ** config.arc_easing_power)
    contact_r = config.contact_radius
    if history == "contact":
        if u < 0.2:
            radius = config.approach_distance - (config.approach_distance - contact_r) * smoothstep(u / 0.2)
        elif u <= 0.8:
            radius = contact_r
        else:
            radius = contact_r + (config.approach_distance - contact_r) * smoothstep((u - 0.8) / 0.2)
    elif history == "near_miss":
        radius = config.approach_distance - (config.approach_distance - config.miss_radius) * math.sin(math.pi * u) ** 2
    else:
        raise ValueError(f"Unknown history {history!r}")
    return cx + radius * math.cos(theta), cy - config.arc_direction * radius * math.sin(theta)


def signed_gap(config: SceneConfig, x: float, y: float) -> float:
    cx, cy = config.center
    return math.hypot(x - cx, y - cy) - config.contact_radius


def render_frame(config: SceneConfig, history: str, frame_index: int) -> Image.Image:
    """Render one parameterized frame in memory; no files are written."""
    config.validate()
    if not 0 <= frame_index < FRAME_COUNT:
        raise IndexError(frame_index)
    return render_frame_at_time(config, history, frame_index / FPS)


def render_frame_at_time(config: SceneConfig, history: str, t: float) -> Image.Image:
    """Render the scene at any time t (seconds), including between 30 fps frames.

    render_frame(config, history, i) is exactly render_frame_at_time(config, history, i / FPS).
    """
    config.validate()
    if not 0.0 <= t <= DURATION:
        raise ValueError(f"t={t} outside [0, {DURATION}]")
    s = SCALE
    im = Image.new("RGB", (WIDTH, HEIGHT), (246, 246, 242))
    draw = ImageDraw.Draw(im)
    draw.rounded_rectangle((38*s, 34*s, 602*s, 326*s), radius=16*s,
                           fill=(239, 237, 229), outline=(192, 190, 183), width=2*s)
    draw.line((54*s, 300*s, 586*s, 300*s), fill=(218, 216, 207), width=2*s)
    cx, cy = config.center
    br = config.bumper_radius
    draw.ellipse(((cx-br)*s, (cy-br)*s, (cx+br)*s, (cy+br)*s),
                 fill=(62, 104, 148), outline=(35, 65, 96), width=4*s)
    draw.ellipse(((cx+round(-13/24*br))*s, (cy+round(-15/24*br))*s,
                  (cx+round(2/24*br))*s, (cy+round(-1/24*br))*s), fill=(111, 148, 184))
    x, y = state(config, history, t)
    pr = config.puck_radius
    draw.ellipse(((x-pr)*s, (y-pr)*s, (x+pr)*s, (y+pr)*s),
                 fill=(202, 74, 64), outline=(120, 41, 38), width=4*s)
    draw.ellipse(((x+round(-13/16*pr))*s, (y+round(-16/16*pr))*s,
                  (x+round(1/16*pr))*s, (y+round(-2/16*pr))*s), fill=(233, 131, 118))
    return im


def pair_eligibility(config: SceneConfig) -> dict:
    """Automated geometry/budget gates; human visual validation remains required."""
    config.validate()
    evidence_indices = evidence_indices_for(config)
    min_gaps = {"contact": float("inf"), "near_miss": float("inf")}
    contact_steps = 0
    for history in ("contact", "near_miss"):
        for step in range(int(DURATION * TRACE_HZ) + 1):
            t = step / TRACE_HZ
            x, y = state(config, history, t)
            gap = signed_gap(config, x, y)
            min_gaps[history] = min(min_gaps[history], gap)
            if history == "contact" and gap <= 0.5:
                contact_steps += 1
    # All observations outside the event window are common by construction.
    outside_states_match = all(
        state(config, "contact", i / FPS) == state(config, "near_miss", i / FPS)
        for i in range(FRAME_COUNT) if not config.event_start <= i / FPS <= config.event_end
    )
    counts_ok = len(evidence_indices["E1"]) == len(evidence_indices["E2"]) == 16
    contact_ok = contact_steps >= int(0.40 * TRACE_HZ)
    clearance_ok = min_gaps["near_miss"] >= 1.5 * config.puck_radius
    # Hash-check event-independent state and evidence frames without writing files.
    initial_equal = _image_bytes(render_frame(config, "contact", 0)) == _image_bytes(render_frame(config, "near_miss", 0))
    e0_equal = _image_bytes(render_frame(config, "contact", 179)) == _image_bytes(render_frame(config, "near_miss", 179))
    e1_equal = all(
        _image_bytes(render_frame(config, "contact", i)) == _image_bytes(render_frame(config, "near_miss", i))
        for i in evidence_indices["E1"]
    )
    e2_different_frames = sum(
        _image_bytes(render_frame(config, "contact", i)) != _image_bytes(render_frame(config, "near_miss", i))
        for i in evidence_indices["E2"]
    )
    event_coverage_ok = (
        evidence_indices["E2"][0] / FPS <= config.event_start
        and evidence_indices["E2"][-1] / FPS >= config.event_end
    )
    leakage_checks = {
        "initial_and_final_frames_identical": initial_equal and e0_equal,
        "E1_frames_identical_across_histories": e1_equal,
        "outside_event_states_match": outside_states_match,
        "E1_E2_equal_budget": counts_ok,
        "E2_has_history_discriminative_pixels": e2_different_frames > 0,
        "no_text_or_condition_overlay": True,
        "human_visual_shortcut_review_required": True,
    }
    return {
        "pair_id": config.pair_id,
        "eligible_by_automated_checks": all((outside_states_match, counts_ok, contact_ok, clearance_ok, initial_equal, e0_equal, e1_equal,
                                               e2_different_frames > 0, event_coverage_ok)),
        "outside_event_states_match": outside_states_match,
        "initial_frame_bytes_identical": initial_equal,
        "E0_bytes_identical": e0_equal,
        "E1_bytes_identical": e1_equal,
        "E1_frame_count": len(evidence_indices["E1"]),
        "E2_frame_count": len(evidence_indices["E2"]),
        "E2_different_frame_count": e2_different_frames,
        "E2_covers_event_window": event_coverage_ok,
        "event_window_seconds": [config.event_start, config.event_end],
        "evidence_indices": {k: list(v) for k, v in evidence_indices.items()},
        "positive_contact_dwell_seconds": contact_steps / TRACE_HZ,
        "negative_minimum_clearance_scene_units": min_gaps["near_miss"],
        "automated_leakage_checks": leakage_checks,
        "human_visual_review_required": True,
    }


def _image_bytes(image: Image.Image) -> bytes:
    from io import BytesIO
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=False)
    return buffer.getvalue()


def batch_plan(configs: Iterable[SceneConfig]) -> list[dict]:
    """Return deterministic configs/gate results only; never renders or saves pairs."""
    configs = list(configs)
    # The frozen initial pair is already one of the five permitted pilot pairs.
    # A future newly materialized batch is therefore capped at four.
    if len(configs) > MAX_TOTAL_PILOT_PAIRS - 1:
        raise ValueError(f"At most {MAX_TOTAL_PILOT_PAIRS - 1} additional pilot pairs may be planned")
    plan = []
    seen = set()
    for config in configs:
        if config.pair_id in seen:
            raise ValueError(f"Duplicate pair_id: {config.pair_id}")
        seen.add(config.pair_id)
        plan.append({"config": asdict(config), "checks": pair_eligibility(config)})
    return plan


def materialize_batch(configs: Iterable[SceneConfig], output_root, *, approved: bool = False) -> None:
    """Write a batch only after explicit approval; never overwrite existing data."""
    if not approved:
        raise PermissionError("Pair generation requires separate explicit approval")
    configs = list(configs)
    output_root = Path(output_root).expanduser().resolve()
    frozen_root = FROZEN_INITIAL_PAIR.resolve()
    if output_root == frozen_root or frozen_root in output_root.parents:
        raise ValueError("Batch output may not modify the frozen initial_pair directory")
    plans = batch_plan(configs)
    failed = [p for p in plans if not p["checks"]["eligible_by_automated_checks"]]
    if failed:
        raise ValueError(f"Automated eligibility checks failed for {[p['config']['pair_id'] for p in failed]}")
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    pair_keys = {c.pair_id: hashlib.sha256(json.dumps(asdict(c), sort_keys=True).encode()).hexdigest()[:16] for c in configs}
    destinations = [output_root / pair_keys[c.pair_id] for c in configs]
    if any(p.exists() for p in destinations):
        raise FileExistsError("Refusing to overwrite an existing pair directory")
    stage = Path(tempfile.mkdtemp(prefix=".seeing-enough-stage-", dir=output_root))
    try:
        for config in configs:
            _write_pair(config, stage / pair_keys[config.pair_id])
        for config in configs:
            shutil.move(str(stage / pair_keys[config.pair_id]), str(output_root / pair_keys[config.pair_id]))
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def _write_pair(config: SceneConfig, out: Path) -> None:
    """Internal writer used only by approval-guarded materialize_batch()."""
    import hashlib
    out.mkdir(parents=True, exist_ok=False)
    full_root = out / "private/source_frames"
    input_root = out / "model_visible/inputs"
    frame_rows, input_rows, trace_rows = [], [], []
    pair_key = out.name
    answers = {"contact": "yes", "near_miss": "no"}
    history_ids = {h: hashlib.sha256(f"{pair_key}/{h}".encode()).hexdigest()[:16].upper() for h in answers}
    frame_paths = {}
    evidence_indices = evidence_indices_for(config)
    for history, answer in answers.items():
        frame_paths[history] = []
        hdir = full_root / history
        hdir.mkdir(parents=True, exist_ok=True)
        for index in range(FRAME_COUNT):
            path = hdir / f"frame_{index:06d}.png"
            render_frame(config, history, index).save(path, format="PNG", optimize=False)
            frame_paths[history].append(path)
            x, y = state(config, history, index / FPS)
            frame_rows.append({"pair_id": config.pair_id, "history_id": history_ids[history], "source_frame_index": index,
                               "timestamp_seconds": f"{index/FPS:.6f}", "source_frame_sha256": _sha256_file(path),
                               "puck_x": f"{x:.6f}", "puck_y": f"{y:.6f}", "answer": answer})
        for condition, indices in evidence_indices.items():
            sample_id = hashlib.sha256(f"{pair_key}/{history}/{condition}".encode()).hexdigest()[:20].upper()
            sdir = input_root / sample_id
            sdir.mkdir(parents=True, exist_ok=True)
            for order, index in enumerate(indices):
                dest = sdir / f"frame_{order:03d}.png"
                shutil.copyfile(frame_paths[history][index], dest)
                input_rows.append({"sample_id": sample_id, "pair_id": config.pair_id, "history_id": history_ids[history],
                                   "condition": condition, "source_frame_index": index,
                                   "timestamp_seconds": f"{index/FPS:.6f}", "answer": answer,
                                   "event_start_seconds": f"{config.event_start:.6f}",
                                   "event_end_seconds": f"{config.event_end:.6f}",
                                   "input_frame": dest.relative_to(out).as_posix(), "input_frame_sha256": _sha256_file(dest)})
    for history, answer in answers.items():
        for step in range(int(DURATION * TRACE_HZ) + 1):
            t = step / TRACE_HZ
            x, y = state(config, history, t)
            gap = signed_gap(config, x, y)
            trace_rows.append({"pair_id": config.pair_id, "history_id": history_ids[history], "time_seconds": f"{t:.6f}",
                               "puck_x": f"{x:.6f}", "puck_y": f"{y:.6f}",
                               "signed_surface_gap_scene_units": f"{gap:.6f}", "contact": str(gap <= 0.5).lower()})
    _write_csv(out / "private/source_frame_manifest.csv", frame_rows)
    _write_csv(out / "private/input_manifest.csv", input_rows)
    _write_csv(out / "private/simulator_trace.csv", trace_rows)
    (out / "private/ground_truth_key.json").write_text(json.dumps({
        "pair_id": config.pair_id, "history_id_to_answer": {history_ids[h]: a for h, a in answers.items()},
        "event_opportunity_window_seconds": [config.event_start, config.event_end],
    }, indent=2) + "\n", encoding="utf-8")
    (out / "private/generation_config.json").write_text(json.dumps(asdict(config), indent=2) + "\n", encoding="utf-8")
    (out / "private/generation_manifest.json").write_text(json.dumps({
        "renderer": "parameterized Pillow renderer; analytic 2D kinematics",
        "python_version": platform.python_version(), "pillow_version": PIL.__version__,
        "fps": FPS, "duration_seconds": DURATION, "frame_count_per_history": FRAME_COUNT,
        "resolution": [WIDTH, HEIGHT], "render_scale": SCALE,
        "event_window_seconds": [config.event_start, config.event_end],
        "evidence_indices": {k: list(v) for k, v in evidence_indices.items()},
        "automated_eligibility": pair_eligibility(config),
        "human_validation_required": True, "model_inference_performed": False,
    }, indent=2) + "\n", encoding="utf-8")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=20261203)
    parser.add_argument("--pair-id", default="P000")
    parser.add_argument("--config-file", type=Path, help="JSON array of SceneConfig objects for batch planning/materialization")
    parser.add_argument("--plan-only", action="store_true", help="Explicitly run checks without creating any files (default)")
    parser.add_argument("--materialize", action="store_true", help="Write only with --approved; otherwise fails closed")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--approved", action="store_true", help="Explicit separate approval to create pairs")
    args = parser.parse_args()
    if args.config_file:
        configs = [SceneConfig(**item) for item in json.loads(args.config_file.read_text(encoding="utf-8"))]
    else:
        configs = [SceneConfig.from_seed(args.seed, pair_id=args.pair_id)]
    if args.materialize:
        if args.plan_only:
            parser.error("--plan-only and --materialize cannot be combined")
        if args.output is None:
            parser.error("--output is required with --materialize")
        materialize_batch(configs, args.output, approved=args.approved)
    print(json.dumps({"plan": batch_plan(configs), "files_generated": bool(args.materialize)}, indent=2))


if __name__ == "__main__":
    main()
