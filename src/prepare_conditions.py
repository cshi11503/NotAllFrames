"""Expand reviewed per-video evidence annotations into E0-E3 frame manifests.

Input CSV columns are documented in data/templates/evidence_annotations.csv.
This creates manifests only; it does not render frames or make model calls.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

INITIAL_PAIR_IDS = {"L01", "C01"}


def parse_indices(value: str) -> list[int]:
    return [int(token) for token in value.split(";") if token.strip()]


def expand(row: dict[str, str]) -> list[dict[str, object]]:
    count = int(row["frame_count"])
    fps = float(row["fps"])
    if count < 1 or fps <= 0:
        raise ValueError(f"Invalid frame count/FPS for {row['video_id']}")
    critical_start, critical_end = int(row["critical_start_frame"]), int(row["critical_end_frame"])
    e1, e2 = parse_indices(row["e1_indices"]), parse_indices(row["e2_indices"])
    if any(i < 0 or i >= count for i in e1 + e2):
        raise ValueError(f"Out-of-range evidence frame for {row['video_id']}")
    if any(critical_start <= i <= critical_end for i in e1):
        raise ValueError(f"E1 includes critical interval for {row['video_id']}")
    if not any(critical_start <= i <= critical_end for i in e2):
        raise ValueError(f"E2 must include decisive interval for {row['video_id']}")
    if len(e1) != len(e2) or not e1:
        raise ValueError(f"E1/E2 must have the same positive frame count for {row['video_id']}")
    if int(row["ambiguity_reviewer_count"]) < 2:
        raise ValueError(f"At least two blinded ambiguity reviewers are required: {row['pair_id']}")
    if row["E0_pair_blinded_answerability"] != "insufficient" or row["E1_pair_blinded_answerability"] != "insufficient":
        raise ValueError(f"Blinded reviewers did not confirm E0/E1 pair ambiguity: {row['pair_id']}")
    if row["E0_shortcut_leakage"] != "no" or row["E1_shortcut_leakage"] != "no":
        raise ValueError(f"Potential E0/E1 label leakage must be resolved: {row['pair_id']}")
    if int(row["E2_blinded_reviewer_count"]) < 2 or row["E2_pair_blinded_answerability"] != "sufficient" or row["E2_shortcut_leakage"] != "no":
        raise ValueError(f"E2 requires two blinded sufficiency reviews and cleared shortcuts: {row['pair_id']}")
    if int(row["E3_source_blinded_reviewer_count"]) < 2 or row["E3_source_pair_blinded_answerability"] != "sufficient" or row["E3_source_shortcut_leakage"] != "no":
        raise ValueError(f"E3-source requires two blinded sufficiency reviews and cleared shortcuts: {row['pair_id']}")
    if row["E0_answerability"] != "insufficient" or row["E1_answerability"] != "insufficient":
        raise ValueError(f"E0 and E1 must be human-labeled insufficient: {row['video_id']}")
    if row["E2_answerability"] != "sufficient" or row["E3_source_answerability"] != "sufficient":
        raise ValueError(f"E2 and E3-source must be human-labeled sufficient: {row['video_id']}")

    selections = {
        "E0": [count - 1],
        "E1": sorted(e1),
        "E2": sorted(e2),
        # E3-source is the untouched original file used by human validators.
        # It is deliberately not expanded into model-frame requests here.
    }
    rows: list[dict[str, object]] = []
    for condition, indices in selections.items():
        for order, index in enumerate(indices):
            rows.append({
                "sample_id": f"{row['video_id']}__{condition}",
                "pair_id": row["pair_id"],
                "video_id": row["video_id"],
                "source_video_path": row["source_video_path"],
                "source_video_sha256": row["source_video_sha256"],
                "source_fps": fps,
                "condition": condition,
                "sample_order": order,
                "frame_index": index,
                "timestamp_seconds": f"{index / fps:.6f}",
                "answerability": row[f"{condition}_answerability"],
                "ambiguity_review_status": "passed",
                "question": row["question"],
                "ground_truth_answer": row["ground_truth_answer"],
                "frozen": "false",
            })
    return rows


def validate_pair_annotations(rows: list[dict[str, str]]) -> None:
    pairs: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        pairs.setdefault(row["pair_id"], []).append(row)
    if set(pairs) - INITIAL_PAIR_IDS:
        raise ValueError("Collection is locked to initial pairs L01 and C01 until the pilot gate passes")
    for pair_id, members in pairs.items():
        if len(members) != 2 or len({r["video_id"] for r in members}) != 2:
            raise ValueError(f"{pair_id} must contain exactly two distinct histories")
        if {r["ground_truth_answer"] for r in members} != {"yes", "no"}:
            raise ValueError(f"{pair_id} must have opposite history answers")
        if len({r["question"] for r in members}) != 1:
            raise ValueError(f"{pair_id} must use an identical question for both histories")
        if len({r["source_video_sha256"] for r in members}) != 2:
            raise ValueError(f"{pair_id} must refer to two distinct source videos")
        if any(r["initial_state_match_review"] != "yes" or r["final_state_match_review"] != "yes" for r in members):
            raise ValueError(f"{pair_id} must pass blinded initial/final state matching review")


def verify_source_hashes(rows: list[dict[str, str]]) -> None:
    for row in rows:
        path = Path(row["source_video_path"])
        if not path.is_file():
            raise ValueError(f"Source video is missing: {path}")
        digest = hashlib.sha256()
        with path.open("rb") as video:
            for chunk in iter(lambda: video.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest().lower() != row["source_video_sha256"].lower():
            raise ValueError(f"Source video hash mismatch: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with args.annotations.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        expected = {"pair_id", "video_id", "ground_truth_answer", "source_video_path", "source_video_sha256", "frame_count", "fps", "question", "critical_start_frame", "critical_end_frame", "e1_indices", "e2_indices", "E0_answerability", "E1_answerability", "E2_answerability", "E3_source_answerability", "ambiguity_reviewer_count", "E0_pair_blinded_answerability", "E1_pair_blinded_answerability", "E0_shortcut_leakage", "E1_shortcut_leakage", "E2_blinded_reviewer_count", "E2_pair_blinded_answerability", "E2_shortcut_leakage", "E3_source_blinded_reviewer_count", "E3_source_pair_blinded_answerability", "E3_source_shortcut_leakage", "initial_state_match_review", "final_state_match_review"}
        if not expected.issubset(reader.fieldnames or []):
            raise SystemExit(f"Missing CSV columns: {sorted(expected - set(reader.fieldnames or []))}")
        annotations = list(reader)
        if not annotations:
            raise SystemExit("Evidence annotation file contains no videos")
        validate_pair_annotations(annotations)
        verify_source_hashes(annotations)
        output = [item for row in annotations for item in expand(row)]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(output[0].keys()))
        writer.writeheader()
        writer.writerows(output)
    print(f"Wrote {len(output)} condition-frame rows; no images or inference were run.")


if __name__ == "__main__":
    main()
