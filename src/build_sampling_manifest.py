"""Create reproducible uniform/random frame selections from a video manifest."""
from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd
import cv2

from sampling import uniform_indices, random_indices


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--videos", type=Path, required=True, help="CSV with video_id,video_path columns")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--seed", type=int, default=20261202)
    args = parser.parse_args()

    videos = pd.read_csv(args.videos)
    if not {"video_id", "video_path"}.issubset(videos.columns):
        raise SystemExit("Input CSV must contain video_id and video_path columns")
    rows: list[dict[str, object]] = []
    for video in videos.itertuples(index=False):
        path = Path(video.video_path)
        cap = cv2.VideoCapture(str(path))
        if not cap.isOpened():
            raise SystemExit(f"Cannot open video: {path}")
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        cap.release()
        if count < 1 or fps <= 0:
            raise SystemExit(f"Invalid frame count/FPS: {path}")
        for policy, indices in (
            ("uniform", uniform_indices(count, args.frames)),
            ("random", random_indices(count, args.frames, args.seed)),
        ):
            for order, index in enumerate(indices):
                rows.append({
                    "video_id": video.video_id,
                    "video_path": str(path),
                    "policy": policy,
                    "seed": args.seed if policy == "random" else "",
                    "sample_order": order,
                    "frame_index": index,
                    "timestamp_seconds": index / fps,
                    "frame_count": count,
                    "fps": fps,
                })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(args.output, index=False)
    print(f"Wrote {len(rows)} frame selections to {args.output}")


if __name__ == "__main__":
    main()
