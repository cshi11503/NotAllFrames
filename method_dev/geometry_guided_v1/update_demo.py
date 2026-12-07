"""Refresh only the interactive P008 demo; does not rewrite evaluation outputs."""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "src"))
from geometry_guided import track_video  # noqa: E402
from run_offline_evaluation import _make_demo  # noqa: E402


def main() -> None:
    out = ROOT / "outputs/method_development/geometry_guided_v1"
    data = ROOT / "data/synthetic_physics/expanded_contact_study_v1/pairs"
    selected = list(csv.DictReader((out / "frame_selection_by_history.csv").open()))
    row = next(x for x in selected if x["pair_id"] == "P008" and x["label"] == "yes" and x["method"] == "geometry_guided")
    pair = None
    for candidate in data.iterdir():
        metadata = json.loads((candidate / "private/generation_manifest.json").read_text())
        if metadata["automated_eligibility"]["pair_id"] == "P008":
            pair = candidate
            break
    if pair is None:
        raise FileNotFoundError("P008 RGB source not found")
    paths = sorted((pair / "private/source_frames/contact").glob("frame_*.png"))
    frames = [np.asarray(Image.open(path).convert("RGB")) for path in paths]
    track = track_video(frames, 30.0)
    methods = {r["method"]: [int(x) for x in r["selected_indices"].split()]
               for r in selected if r["pair_id"] == "P008" and r["history_id"] == row["history_id"]}
    cache = {("P008", row["history_id"]): (pair, [], paths, track, methods, "yes", None, None, None, None, None)}
    _make_demo(cache)
    print(f"Updated {out / 'demo/index.html'} with measured tracker observations only")


if __name__ == "__main__":
    main()
