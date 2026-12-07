"""Leakage-safe structured evidence derived from the RGB tracker.

This is a measured representation, not simulator ground truth or a physical
certificate. Uncertainty values are the tracker's frozen pixel error bounds.
"""
from __future__ import annotations

from typing import Sequence

from geometry_guided import TrackedFrame


def build_structured_observations(
    track: Sequence[TrackedFrame], frame_indices: Sequence[int], fps: float = 30.0
) -> list[dict]:
    if fps <= 0:
        raise ValueError("fps must be positive")
    observations: list[dict] = []
    for index in frame_indices:
        if index < 0 or index >= len(track):
            raise IndexError(f"frame index out of range: {index}")
        row = track[index]
        if not row.red.visible or not row.blue.visible or row.surface_distance_px is None:
            raise ValueError(f"tracker has no complete observation at frame {index}")

        # Relative vector velocity is estimated from adjacent RGB detections;
        # it does not use the simulator trace or a hidden event interval.
        lo, hi = max(0, index - 1), min(len(track) - 1, index + 1)
        dt = track[hi].timestamp_s - track[lo].timestamp_s
        if dt <= 0 or not all(track[j].red.visible and track[j].blue.visible for j in (lo, hi)):
            relative_velocity = None
            velocity_error = None
            separation_rate = row.relative_speed_px_s
        else:
            before, after = track[lo], track[hi]
            relative_before = (before.red.center_x - before.blue.center_x,
                               before.red.center_y - before.blue.center_y)
            relative_after = (after.red.center_x - after.blue.center_x,
                              after.red.center_y - after.blue.center_y)
            relative_velocity = [round((relative_after[k] - relative_before[k]) / dt, 4)
                                 for k in (0, 1)]
            # Conservative propagation of the endpoint center-error bounds.
            endpoint_error = max(
                before.red.center_error_bound + before.blue.center_error_bound,
                after.red.center_error_bound + after.blue.center_error_bound,
            )
            velocity_error = round(2 * endpoint_error / dt, 4)
            separation_rate = row.relative_speed_px_s

        distance_error = row.distance_error_bound_px
        observations.append({
            "frame_index": int(index),
            "timestamp_s": round(float(row.timestamp_s), 6),
            "coordinate_system": "source RGB pixels; origin at top-left; x right; y down",
            "red_object": {
                "center_px": [round(row.red.center_x, 3), round(row.red.center_y, 3)],
                "center_error_bound_px": float(row.red.center_error_bound),
                "estimated_radius_px": round(float(row.red.radius), 3),
                "radius_error_bound_px": float(row.red.radius_error_bound),
            },
            "blue_object": {
                "center_px": [round(row.blue.center_x, 3), round(row.blue.center_y, 3)],
                "center_error_bound_px": float(row.blue.center_error_bound),
                "estimated_radius_px": round(float(row.blue.radius), 3),
                "radius_error_bound_px": float(row.blue.radius_error_bound),
            },
            "surface_separation": {
                "estimate_px": round(float(row.surface_distance_px), 3),
                "error_bound_px": float(distance_error),
                "interval_px": [round(float(row.surface_distance_px) - distance_error, 3),
                                round(float(row.surface_distance_px) + distance_error, 3)],
            },
            "relative_motion": {
                "red_minus_blue_velocity_px_s": relative_velocity,
                "velocity_error_bound_px_s": velocity_error,
                "surface_separation_rate_px_s": (None if separation_rate is None
                                                  else round(float(separation_rate), 4)),
                "rate_source": "central finite difference of RGB-estimated surface separation",
            },
            "provenance": "RGB tracker estimate; not ground truth",
            "uncertainty_note": (
                "Bounds are frozen tracker allowances (2.5 px center/1.5 px radius, "
                "or widened for partial silhouettes); validated only on this synthetic renderer, "
                "not calibrated real-world confidence intervals."
            ),
        })
    return observations


def reasoning_prompt(condition: str, question: str, observations: Sequence[dict] | None = None) -> str:
    """Condition-specific evidence instructions with one shared question/schema."""
    common = (
        "Answer the same factual question from the evidence in this request. "
        "Do not infer hidden events or treat an estimate as certain. Return exactly one JSON object "
        "with keys: answer, confidence, observed_evidence, missing_evidence, requested_observation. "
        "answer must be Yes, No, or Insufficient Evidence; confidence must be 0..1; the two evidence "
        "fields must be arrays of short statements; requested_observation must be a string or null.\n"
    )
    instructions = {
        "visual_only": "Use only visible content in the ordered RGB frames.",
        "geometry_only": (
            "Use only the structured RGB-tracker measurements below. These are estimates with "
            "stated uncertainty, not ground truth or a precomputed event classification.\n"
            + "STRUCTURED RGB OBSERVATIONS:\n"
            + __import__("json").dumps(list(observations or []), sort_keys=True, separators=(",", ":"))
        ),
        "geometry_augmented": (
            "Use both the ordered RGB frames and their corresponding structured RGB-tracker "
            "measurements below. Treat measurements as uncertain estimates, not ground truth or "
            "a precomputed event classification.\nSTRUCTURED RGB OBSERVATIONS:\n"
            + __import__("json").dumps(list(observations or []), sort_keys=True, separators=(",", ":"))
        ),
    }
    if condition not in instructions:
        raise ValueError(f"unknown reasoning condition: {condition}")
    if condition == "visual_only" and observations:
        raise ValueError("visual-only model input must not contain structured observations")
    if condition != "visual_only" and not observations:
        raise ValueError(f"{condition} requires structured observations")
    return f"{common}{instructions[condition]}\nQuestion: {question}"
