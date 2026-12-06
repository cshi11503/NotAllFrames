"""Render only manifest-selected frames; uses opaque output filenames."""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path
import cv2


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", type=Path, required=True, help="condition frame manifest")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True, help="opaque frame-id to path mapping")
    parser.add_argument("--max-side", type=int, default=448)
    parser.add_argument("--jpeg-quality", type=int, default=95)
    args = parser.parse_args()

    with args.manifest.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    rendered: list[dict[str, str]] = []
    captures: dict[str, cv2.VideoCapture] = {}
    try:
        for row in rows:
            if row["condition"] == "E3":
                # E3 is delivered as the full source video, not as thousands of images.
                continue
            video_path = row["source_video_path"]
            if video_path not in captures:
                cap = cv2.VideoCapture(video_path)
                if not cap.isOpened():
                    raise SystemExit(f"Cannot open source video: {video_path}")
                captures[video_path] = cap
            cap = captures[video_path]
            frame_index = int(row["frame_index"])
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = cap.read()
            if not ok:
                raise SystemExit(f"Failed reading frame {frame_index} from {video_path}")
            h, w = frame.shape[:2]
            scale = min(1.0, args.max_side / max(w, h))
            if scale < 1.0:
                frame = cv2.resize(frame, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
            visual_id = hashlib.sha256(f"{row['sample_id']}:{frame_index}".encode()).hexdigest()[:20]
            dest = args.output_dir / f"{visual_id}.jpg"
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(dest), frame, [cv2.IMWRITE_JPEG_QUALITY, args.jpeg_quality]):
                raise SystemExit(f"Failed writing image: {dest}")
            rendered.append({"sample_id": row["sample_id"], "sample_order": row["sample_order"],
                             "visual_id": visual_id, "image_path": str(dest),
                             "frame_index": str(frame_index), "timestamp_seconds": row["timestamp_seconds"],
                             "width": str(frame.shape[1]), "height": str(frame.shape[0]),
                             "jpeg_quality": str(args.jpeg_quality)})
    finally:
        for cap in captures.values():
            cap.release()
    args.index.parent.mkdir(parents=True, exist_ok=True)
    with args.index.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rendered[0].keys()))
        writer.writeheader()
        writer.writerows(rendered)
    print(f"Rendered {len(rendered)} frames; no model inference was run.")


if __name__ == "__main__":
    main()
