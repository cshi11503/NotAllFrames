"""RGB-only tracking and fixed-budget selection for the controlled 2-D videos.

This module deliberately has no access to dataset manifests, labels, trajectories,
or event intervals.  Its public API accepts RGB arrays and frame times only.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import math
from typing import Iterable, Sequence

import cv2
import numpy as np


@dataclass(frozen=True)
class Detection:
    center_x: float
    center_y: float
    radius: float
    center_error_bound: float = 2.5
    radius_error_bound: float = 1.5
    visible: bool = True
    failure: str | None = None


@dataclass(frozen=True)
class TrackedFrame:
    frame_index: int
    timestamp_s: float
    red: Detection
    blue: Detection
    surface_distance_px: float | None
    distance_error_bound_px: float | None
    relative_speed_px_s: float | None = None


def _largest_round_component(mask: np.ndarray, name: str) -> Detection:
    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), 8)
    if n <= 1:
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_not_found")
    candidates = []
    for i in range(1, n):
        x, y, w, h, area = (int(v) for v in stats[i])
        if area < 250 or min(w, h) < 12:
            continue
        aspect = w / h
        if not 0.35 <= aspect <= 2.85:
            continue
        candidates.append((area, x, y, w, h))
    if not candidates:
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_component_rejected")
    _, x, y, w, h = max(candidates)
    component = (labels[y:y+h, x:x+w] == int(np.argmax(stats[1:, cv2.CC_STAT_AREA])+1)).astype(np.uint8)
    contours, _ = cv2.findContours(component, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_contour_missing")
    pts = contours[0].reshape(-1, 2).astype(np.float64)
    # Algebraic circle fit can recover a disk center when the other disk
    # occludes part of the colored boundary. Residual-based uncertainty is
    # widened for strongly partial silhouettes; poor fits fail closed.
    if len(pts) < 12:
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_insufficient_contour")
    xx, yy = pts[:, 0], pts[:, 1]
    A = np.column_stack((2*xx, 2*yy, np.ones(len(pts))))
    b = xx*xx + yy*yy
    try:
        cx0, cy0, c0 = np.linalg.lstsq(A, b, rcond=None)[0]
        radius = float(math.sqrt(max(0.0, c0+cx0*cx0+cy0*cy0)))
    except (ValueError, np.linalg.LinAlgError):
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_circle_fit_failed")
    resid = np.abs(np.hypot(xx-cx0, yy-cy0)-radius)
    aspect = w/h
    if radius < 10 or radius > 80 or float(np.percentile(resid, 90)) > 5.0:
        return Detection(0.0, 0.0, 0.0, visible=False, failure=f"{name}_circle_fit_rejected")
    partial = not 0.72 <= aspect <= 1.38
    return Detection(float(cx0+x), float(cy0+y), radius,
                     center_error_bound=5.0 if partial else 2.5,
                     radius_error_bound=3.0 if partial else 1.5)


def track_rgb_frame(rgb: np.ndarray) -> tuple[Detection, Detection]:
    """Detect the largest red and blue disk in a uint8 RGB frame.

    Controlled-domain assumptions: solid red moving disk, solid blue static disk,
    light neutral background, both disks visible, and no similarly colored objects.
    These assumptions are specific to this renderer and do not imply real-world
    tracking performance.
    """
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError("rgb must be an HxWx3 uint8 array")
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    hue, sat, val = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    red_mask = (((hue <= 10) | (hue >= 170)) & (sat >= 85) & (val >= 65))
    blue_mask = ((hue >= 95) & (hue <= 135) & (sat >= 65) & (val >= 45))
    red = _largest_round_component(red_mask, "red")
    blue = _largest_round_component(blue_mask, "blue")
    return red, blue


def track_video(frames: Sequence[np.ndarray], fps: float = 30.0) -> list[TrackedFrame]:
    if not frames or not math.isfinite(fps) or fps <= 0:
        raise ValueError("non-empty frames and a positive finite fps are required")
    raw: list[TrackedFrame] = []
    for i, rgb in enumerate(frames):
        red, blue = track_rgb_frame(rgb)
        if red.visible and blue.visible:
            center_distance = math.hypot(red.center_x-blue.center_x, red.center_y-blue.center_y)
            d = center_distance-red.radius-blue.radius
            err = (math.sqrt(2)*red.center_error_bound + math.sqrt(2)*blue.center_error_bound
                   + red.radius_error_bound + blue.radius_error_bound)
        else:
            d, err = None, None
        raw.append(TrackedFrame(i, i/fps, red, blue, d, err))
    out = []
    for i, row in enumerate(raw):
        if row.surface_distance_px is None:
            speed = None
        else:
            lo, hi = max(0, i-1), min(len(raw)-1, i+1)
            if lo == hi or raw[lo].surface_distance_px is None or raw[hi].surface_distance_px is None:
                speed = None
            else:
                speed = (raw[hi].surface_distance_px-raw[lo].surface_distance_px) / ((hi-lo)/fps)
        out.append(TrackedFrame(row.frame_index, row.timestamp_s, row.red, row.blue,
                                row.surface_distance_px, row.distance_error_bound_px, speed))
    return out


def _require_distances(track: Sequence[TrackedFrame]) -> np.ndarray:
    if not track:
        raise ValueError("empty tracking sequence")
    values=np.asarray([np.nan if x.surface_distance_px is None else float(x.surface_distance_px) for x in track],dtype=float)
    if int(np.isfinite(values).sum()) < 16:
        raise ValueError("fewer than 16 frames have valid RGB object tracks")
    return values


def _nonmax_rank(scores: np.ndarray, k: int, radius: int, descending: bool = True,
                 valid: np.ndarray | None = None) -> list[int]:
    order = np.argsort(-scores if descending else scores, kind="stable")
    chosen: list[int] = []
    for idx in order.tolist():
        if valid is not None and not bool(valid[idx]):
            continue
        if all(abs(idx-j) > radius for j in chosen):
            chosen.append(idx)
            if len(chosen) == k:
                break
    return chosen


def uniform_indices(n: int, budget: int = 16) -> list[int]:
    if n < budget:
        raise ValueError("frame count must be at least the budget")
    return np.rint(np.linspace(0, n-1, budget)).astype(int).tolist()


def seeded_random_indices(n: int, budget: int = 16, seed: int = 0) -> list[int]:
    if n < budget:
        raise ValueError("frame count must be at least the budget")
    return sorted(np.random.default_rng(seed).choice(n, budget, replace=False).astype(int).tolist())


def motion_indices(frames: Sequence[np.ndarray], budget: int = 16) -> list[int]:
    """Select high mean absolute grayscale-difference frames, with 1-frame NMS."""
    if len(frames) < budget:
        raise ValueError("frame count must be at least the budget")
    gray = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in frames]
    scores = np.zeros(len(frames), dtype=float)
    for i in range(1, len(frames)):
        scores[i] = float(np.mean(cv2.absdiff(gray[i], gray[i-1])))
    chosen = _nonmax_rank(scores, budget, radius=1)
    # If a long static segment prevents filling the budget under NMS, fill by
    # score without NMS. Chronological order is imposed at the interface.
    chosen_set = set(chosen)
    for i in np.argsort(-scores, kind="stable").tolist():
        if len(chosen_set) == budget:
            break
        chosen_set.add(i)
    return sorted(chosen_set)


def minimum_distance_indices(track: Sequence[TrackedFrame], budget: int = 16) -> list[int]:
    d = _require_distances(track)
    valid=np.flatnonzero(np.isfinite(d))
    return sorted(valid[np.argsort(d[valid],kind="stable")[:budget]].astype(int).tolist())


def geometry_guided_indices(track: Sequence[TrackedFrame], budget: int = 16) -> list[int]:
    """Predeclared interpretable rule: minima + approach/departure + context.

    Six temporally de-correlated proximity frames, four strongest closing frames,
    four strongest opening frames, and two fixed broad-context frames. Any
    collisions are filled by alternating proximity and absolute distance-rate
    ranks with NMS. No labels or event windows are consumed.
    """
    d = _require_distances(track)
    n = len(d)
    if budget != 16:
        raise ValueError("frozen geometry-guided rule is defined for exactly 16 frames")
    valid=np.isfinite(d)
    filled=np.interp(np.arange(n),np.flatnonzero(valid),d[valid])
    smooth = np.convolve(np.pad(filled, (2, 2), mode="edge"), np.ones(5)/5, mode="valid")
    rate = np.gradient(smooth) * 30.0
    selected: list[int] = []
    for part in (_nonmax_rank(smooth, 6, 3, descending=False,valid=valid),
                 _nonmax_rank(np.maximum(-rate, 0), 4, 2,valid=valid),
                 _nonmax_rank(np.maximum(rate, 0), 4, 2,valid=valid),
                 [int(round(.20*(n-1))), int(round(.80*(n-1))) ]):
        for idx in part:
            if idx not in selected and valid[idx] and len(selected) < budget:
                selected.append(idx)
    proximity_rank = np.argsort(np.where(valid,smooth,np.inf), kind="stable").tolist()
    rate_rank = np.argsort(np.where(valid,-np.abs(rate),np.inf), kind="stable").tolist()
    for rank in range(max(len(proximity_rank), len(rate_rank))):
        for order in (proximity_rank, rate_rank):
            idx = order[rank] if rank < len(order) else -1
            if idx >= 0 and valid[idx] and idx not in selected and all(abs(idx-j)>1 for j in selected):
                selected.append(idx)
                if len(selected) == budget:
                    break
        if len(selected) == budget:
            break
    if len(selected) < budget:
        for idx in np.flatnonzero(valid).tolist():
            if idx not in selected:
                selected.append(idx)
                if len(selected) == budget:
                    break
    return sorted(selected)


def oracle_event_indices(event_window_s: tuple[float, float], n: int = 180,
                         fps: float = 30.0, budget: int = 16) -> list[int]:
    """Privileged evaluator reference only; never call from a deployed selector."""
    lo = max(0, int(math.ceil(event_window_s[0]*fps)))
    hi = min(n-1, int(math.floor(event_window_s[1]*fps)))
    if hi-lo+1 < budget:
        raise ValueError("event window cannot supply the requested unique-frame budget")
    return np.rint(np.linspace(lo, hi, budget)).astype(int).tolist()


def content_seed(frames: Sequence[np.ndarray]) -> int:
    """Stable per-clip seed from a compact RGB-only thumbnail signature."""
    h = hashlib.sha256()
    for frame in frames:
        thumb=cv2.resize(frame,(32,18),interpolation=cv2.INTER_AREA)
        h.update(np.ascontiguousarray(thumb).tobytes())
    return int.from_bytes(h.digest()[:8], "big")


def to_jsonable(track: Iterable[TrackedFrame]) -> list[dict]:
    return [asdict(x) for x in track]
