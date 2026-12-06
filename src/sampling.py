"""Deterministic frame-index selection for the pilot."""
from __future__ import annotations
import numpy as np


def uniform_indices(frame_count: int, budget: int) -> list[int]:
    if frame_count < 1 or budget < 1:
        raise ValueError("frame_count and budget must be positive")
    return np.linspace(0, frame_count - 1, min(frame_count, budget), dtype=int).tolist()


def random_indices(frame_count: int, budget: int, seed: int) -> list[int]:
    if frame_count < 1 or budget < 1:
        raise ValueError("frame_count and budget must be positive")
    return sorted(np.random.default_rng(seed).choice(frame_count, size=min(frame_count, budget), replace=False).tolist())
