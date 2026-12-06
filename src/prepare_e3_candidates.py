"""Create label-private E3-model frame candidates for the two-pair pilot.

This is offline manifest generation only; it does not decode video or run a VLM.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from sampling import uniform_indices

INITIAL_PAIR_IDS = {"L01", "C01"}
BUDGETS = (8, 16, 32, 64)


def evidence_preserving_indices(frame_count: int, budget: int, start: int, end: int) -> list[int]:
    if frame_count < budget or budget < 8:
        raise ValueError("source must have at least the requested frames; budget must be >= 8")
    if not (0 <= start <= end < frame_count):
        raise ValueError("invalid critical interval")
    midpoint = (start + end) // 2
    anchors = {max(0, start - 1), start, midpoint, end, min(frame_count - 1, end + 1)}
    if len(anchors) > budget:
        raise ValueError("critical event requires more unique anchors than frame budget")
    selected = set(anchors)
    # Deterministically fill the remaining budget across the whole timeline.
    for index in uniform_indices(frame_count, max(budget * 8, budget)):
        if index not in selected:
            selected.add(index)
            if len(selected) == budget:
                break
    if len(selected) < budget:
        for index in range(frame_count):
            if index not in selected:
                selected.add(index)
                if len(selected) == budget:
                    break
    return sorted(selected)


def build_candidates(annotations: list[dict[str, str]]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    if {row["pair_id"] for row in annotations} - INITIAL_PAIR_IDS:
        raise ValueError("E3 candidate generation is locked to initial pairs L01 and C01")
    for item in annotations:
        count, fps = int(item["frame_count"]), float(item["fps"])
        start, end = int(item["critical_start_frame"]), int(item["critical_end_frame"])
        for budget in BUDGETS:
            policies = {
                "uniform": uniform_indices(count, budget),
                "evidence_preserving": evidence_preserving_indices(count, budget, start, end),
            }
            for policy, indices in policies.items():
                sample_id = f"{item['video_id']}__E3M{budget}_{policy}"
                for order, index in enumerate(indices):
                    rows.append({
                        "sample_id": sample_id, "pair_id": item["pair_id"], "video_id": item["video_id"],
                        "source_video_path": item["source_video_path"], "source_video_sha256": item["source_video_sha256"],
                        "source_fps": fps, "condition": f"E3M_{budget}_{policy}", "frame_budget": budget,
                        "sampling_policy": policy, "sample_order": order, "frame_index": index,
                        "timestamp_seconds": f"{index / fps:.6f}", "question": item["question"],
                        "ground_truth_answer": item["ground_truth_answer"], "answerability": "uncertain",
                        "ambiguity_review_status": "pending", "frozen": "false",
                    })
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.annotations.open(newline="", encoding="utf-8") as f:
        annotations = list(csv.DictReader(f))
    if not annotations:
        raise SystemExit("Evidence annotations contain no initial-pilot videos")
    rows = build_candidates(annotations)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} E3-model candidate-frame rows for offline review; no inference ran.")


if __name__ == "__main__":
    main()
