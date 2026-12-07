"""Selected-frame-only geometric observations for geometry pilot v2.

This module accepts only the explicitly selected RGB frames. It has no API for
full clips, labels, simulator traces, event windows, or neighboring frames.
All geometric values are tracker estimates; error allowances are assumptions,
not calibrated confidence intervals or physical certificates.
"""
from __future__ import annotations

import hashlib
from typing import Callable, Iterable, Sequence

import numpy as np


class SelectedFrameAccess:
    """Guarded source-frame accessor; attempts outside the frozen set fail."""

    def __init__(self, allowed_indices: Sequence[int], loader: Callable[[int], np.ndarray]):
        self.allowed = frozenset(int(i) for i in allowed_indices)
        if len(self.allowed) != len(allowed_indices):
            raise ValueError("selected indices must be unique")
        self.loader = loader
        self.accessed: list[int] = []

    def get(self, index: int) -> np.ndarray:
        index = int(index)
        if index not in self.allowed:
            raise PermissionError(f"unselected frame access rejected: {index}")
        self.accessed.append(index)
        frame = self.loader(index)
        if frame.ndim != 3 or frame.shape[2] != 3 or frame.dtype != np.uint8:
            raise ValueError("selected frame must be HxWx3 uint8 RGB")
        return frame


def _track_frame(rgb: np.ndarray):
    # Import only the per-image detector. track_video computes adjacent-frame
    # rates and is intentionally not called from this module.
    from geometry_guided import track_rgb_frame
    return track_rgb_frame(rgb)


def observations_from_selected_frames(
    selected_indices: Sequence[int],
    timestamps_s: Sequence[float],
    frames_rgb: Sequence[np.ndarray],
    rgb_array_sha256: Sequence[str],
    source_file_sha256: Sequence[str],
) -> list[dict]:
    n = len(selected_indices)
    if (n != 16 or len(timestamps_s) != n or len(frames_rgb) != n
            or len(rgb_array_sha256) != n or len(source_file_sha256) != n):
        raise ValueError("v2 requires exactly 16 matched indices, timestamps, RGB frames, and hashes")
    if list(selected_indices) != sorted(set(int(i) for i in selected_indices)):
        raise ValueError("selected frame indices must be unique and chronological")
    rows = []
    for source_index, timestamp, rgb, expected_hash, source_file_hash in zip(
        selected_indices, timestamps_s, frames_rgb, rgb_array_sha256, source_file_sha256
    ):
        if hashlib.sha256(np.ascontiguousarray(rgb).tobytes()).hexdigest() != expected_hash:
            raise ValueError(f"selected RGB frame hash mismatch at source index {source_index}")
        red, blue = _track_frame(rgb)
        if not red.visible or not blue.visible:
            raise ValueError(f"RGB tracking failed at selected source index {source_index}")
        center_distance = float(np.hypot(red.center_x - blue.center_x, red.center_y - blue.center_y))
        surface_distance = center_distance - red.radius - blue.radius
        distance_error = (
            np.sqrt(2) * red.center_error_bound
            + np.sqrt(2) * blue.center_error_bound
            + red.radius_error_bound + blue.radius_error_bound
        )
        # Each feature is tied to one and only one selected frame. No motion or
        # finite-difference features are emitted in v2.
        provenance = {
            "source_frame_index": int(source_index),
            "source_timestamp_s": float(timestamp),
            "source_rgb_array_sha256": expected_hash,
            "source_file_sha256": source_file_hash,
            "feature_scope": "single selected RGB frame",
        }
        rows.append({
            "frame_index": int(source_index),
            "timestamp_s": float(timestamp),
            "coordinate_system": "source RGB pixels; origin top-left; x right; y down",
            "red_object": {
                "center_px": [round(red.center_x, 3), round(red.center_y, 3)],
                "center_error_allowance_px": float(red.center_error_bound),
                "estimated_radius_px": round(float(red.radius), 3),
                "radius_error_allowance_px": float(red.radius_error_bound),
            },
            "blue_object": {
                "center_px": [round(blue.center_x, 3), round(blue.center_y, 3)],
                "center_error_allowance_px": float(blue.center_error_bound),
                "estimated_radius_px": round(float(blue.radius), 3),
                "radius_error_allowance_px": float(blue.radius_error_bound),
            },
            "surface_separation_estimate_px": round(surface_distance, 3),
            "surface_separation_error_allowance_px": round(float(distance_error), 3),
            "surface_separation_interval_px": [
                round(surface_distance - distance_error, 3),
                round(surface_distance + distance_error, 3),
            ],
            "provenance": provenance,
            "uncertainty_semantics": (
                "Frozen synthetic RGB tracker allowance; not a calibrated confidence interval, "
                "certified physical bound, or real-world uncertainty guarantee."
            ),
        })
    return rows


def model_visible_geometry(observations: Sequence[dict]) -> list[dict]:
    """Strip local provenance identifiers; return only measurements and timestamps."""
    return [{k: v for k, v in row.items() if k != "provenance"} for row in observations]


def prompt_for(condition: str, question: str, observations: Sequence[dict]) -> str:
    common = (
        "Answer the same factual question using only the supplied observations. Do not infer hidden events "
        "or treat tracker estimates as certain. Return exactly one JSON object with keys answer, confidence, "
        "observed_evidence, missing_evidence, requested_observation. answer must be Yes, No, or "
        "Insufficient Evidence; confidence must be 0..1; evidence fields must be arrays of short statements; "
        "requested_observation must be a string or null.\n"
    )
    if condition == "visual_only":
        instruction = "Use only the ordered RGB frames.\n"
    elif condition == "geometry_only":
        instruction = "Use only these per-frame RGB-tracker estimates (not labels or event classifications):\n"
    elif condition == "geometry_augmented":
        instruction = "Use the ordered RGB frames and these per-frame RGB-tracker estimates:\n"
    else:
        raise ValueError(f"unknown condition: {condition}")
    import json
    # Hashes and source-path provenance remain in the local manifest only;
    # they are not useful evidence and must not become model-visible tokens.
    visible_geometry = model_visible_geometry(observations)
    geometry_text = "" if condition == "visual_only" else json.dumps(
        visible_geometry, sort_keys=True, separators=(",", ":")
    ) + "\n"
    if condition == "visual_only" and observations:
        raise ValueError("visual-only must not include geometry")
    if condition != "visual_only" and len(observations) != 16:
        raise ValueError("geometry conditions require one observation per selected frame")
    return f"{common}{instruction}{geometry_text}Question: {question}"
