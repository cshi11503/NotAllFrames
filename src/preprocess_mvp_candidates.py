#!/usr/bin/env python3
"""Offline, CPU-only E0/E3 candidate extraction for the frozen four MVP-PT clips.

This does not create E1/E2: those require independently reviewed evidence
intervals, which are intentionally not inferred by the researcher.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw_videos"
OUT = ROOT / "data/extracted_frames/mvp_pt"
PRIVATE = ROOT / "data/annotations/private"
KEY = PRIVATE / "video_key.csv"
SIZES = (8, 16, 32, 64)
MODEL_WIDTH, MODEL_HEIGHT = 1280, 720


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def indices(frame_count: int, n: int) -> list[int]:
    # Midpoint stratification gives unique, ordered source frames.
    values = [min(frame_count - 1, int((i + 0.5) * frame_count / n)) for i in range(n)]
    if len(set(values)) != n:
        raise ValueError(f"Cannot select {n} unique frames from {frame_count} frames")
    return values


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with KEY.open(newline="", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    entries = []
    for row in key:
        opaque = Path(row["opaque_video_id"]).stem
        source = RAW / row["opaque_video_id"]
        if not source.is_file():
            raise FileNotFoundError(source)
        cap = cv2.VideoCapture(str(source))
        if not cap.isOpened():
            raise RuntimeError(f"Cannot open {row['opaque_video_id']}")
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if frame_count < 1 or fps <= 0:
            cap.release()
            raise RuntimeError(f"Invalid stream metadata: {row['opaque_video_id']}")
        if abs(width / height - MODEL_WIDTH / MODEL_HEIGHT) > 0.002:
            cap.release()
            raise RuntimeError(f"Unexpected aspect ratio; refusing to crop: {row['opaque_video_id']}")
        plans: dict[str, list[int]] = {"E0": [frame_count - 1]}
        for n in SIZES:
            plans[f"E3-model-{n}"] = indices(frame_count, n)
        wanted = {idx for values in plans.values() for idx in values}
        written: dict[tuple[str, int], Path] = {}
        decoded = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if decoded in wanted:
                for condition, values in plans.items():
                    if decoded not in values:
                        continue
                    label = condition.lower().replace("-", "_")
                    dest = OUT / f"{opaque}_{label}_f{decoded:06d}.jpg"
                    normalized = cv2.resize(frame, (MODEL_WIDTH, MODEL_HEIGHT), interpolation=cv2.INTER_AREA)
                    if not cv2.imwrite(str(dest), normalized, [cv2.IMWRITE_JPEG_QUALITY, 95]):
                        raise RuntimeError(f"Failed to write {dest}")
                    written[(condition, decoded)] = dest
            decoded += 1
        cap.release()
        if decoded != frame_count:
            raise RuntimeError(f"Decoded {decoded}/{frame_count} frames for {row['opaque_video_id']}")
        source_hash = sha256(source)
        for condition, selected in plans.items():
            for order, idx in enumerate(selected):
                entries.append({
                    "opaque_video_id": row["opaque_video_id"],
                    "condition_candidate": condition,
                    "sample_order": order,
                    "source_frame_index": idx,
                    "timestamp_seconds": f"{idx / fps:.6f}",
                    "source_video_sha256": source_hash,
                    "frame_file": written[(condition, idx)].relative_to(ROOT).as_posix(),
                    "frame_sha256": sha256(written[(condition, idx)]),
                    "answerability_review": "pending two independent reviewers",
                    "shortcut_review": "pending two independent reviewers",
                })
        entries.append({
            "opaque_video_id": row["opaque_video_id"],
            "condition_candidate": "E3-source",
            "sample_order": "",
            "source_frame_index": "",
            "timestamp_seconds": "",
            "source_video_sha256": source_hash,
            "frame_file": row["opaque_video_id"],
            "frame_sha256": source_hash,
            "answerability_review": "pending two independent reviewers",
            "shortcut_review": "pending two independent reviewers",
        })
        entries.append({
            "opaque_video_id": row["opaque_video_id"],
            "condition_candidate": "E1/E2",
            "sample_order": "",
            "source_frame_index": "",
            "timestamp_seconds": "",
            "source_video_sha256": source_hash,
            "frame_file": "",
            "frame_sha256": "",
            "answerability_review": "not generated: discriminative interval not independently annotated",
            "shortcut_review": "not generated",
        })
    report = {
        "source_scope": "exactly the four frozen MVP-PT clips",
        "processing": "offline OpenCV CPU decode; no model inference",
        "frame_sampling": "midpoint-stratified source-frame indices; 16:9 resized to 1280x720 with INTER_AREA; JPEG quality 95",
        "conditions": "E0 final frame; E3-source original; E3-model 8/16/32/64 frames",
        "E1_E2": "deferred until independent blinded event interval and sufficiency review",
        "reviewers_required": 2,
        "videos": entries,
    }
    (PRIVATE / "mvp_preprocessing_manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    with (PRIVATE / "mvp_evidence_frame_manifest.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(entries[0]))
        writer.writeheader()
        writer.writerows(entries)
    print(json.dumps({"videos": 4, "fully_decoded": True, "candidate_rows": len(entries), "e0_and_e3_frames_written": True, "e1_e2": "deferred"}, indent=2))


if __name__ == "__main__":
    main()
