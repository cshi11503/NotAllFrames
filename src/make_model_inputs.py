"""Export label-free inputs for independent conditions and optional revisions."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path

INITIAL_PAIR_IDS = {"L01", "C01"}


def opaque_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def build_requests(conditions: list[dict[str, str]], rendered: list[dict[str, str]]) -> tuple[list[dict], list[dict], list[dict]]:
    by_sample: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in rendered:
        by_sample[row["sample_id"]].append(row)
    metadata: dict[str, dict[str, str]] = {}
    for row in conditions:
        if row["pair_id"] not in INITIAL_PAIR_IDS:
            raise ValueError("Model-input export is locked to L01 and C01 until the pilot gate passes")
        if row["condition"] == "E3":
            # The full E3-source video is for human validation only.
            continue
        if row["condition"] in {"E0", "E1"}:
            if row["answerability"] != "insufficient" or row["ambiguity_review_status"] != "passed":
                raise ValueError(f"Unvalidated insufficient condition: {row['sample_id']}")
        elif row["condition"] == "E2":
            if row["answerability"] != "sufficient" or row["ambiguity_review_status"] != "passed":
                raise ValueError(f"Unvalidated E2 condition: {row['sample_id']}")
        elif row["condition"].startswith("E3M_"):
            if row["answerability"] != "sufficient" or row["ambiguity_review_status"] != "passed":
                raise ValueError(f"E3-model candidate has not passed two-reviewer sufficiency: {row['sample_id']}")
        else:
            raise ValueError(f"Unknown condition: {row['condition']}")
        metadata[row["sample_id"]] = row

    expected_samples = set(metadata)
    if set(by_sample) - expected_samples:
        raise ValueError("Rendered index contains samples absent from the private condition manifest")

    independent: list[dict] = []
    sequential: list[dict] = []
    join: list[dict] = []
    for sample_id, meta in metadata.items():
        condition = meta["condition"]
        if condition == "E3":
            continue
        frames = sorted(by_sample.get(sample_id, []), key=lambda r: int(r["sample_order"]))
        expected = sorted((r for r in conditions if r["sample_id"] == sample_id), key=lambda r: int(r["sample_order"]))
        if not frames:
            raise ValueError(f"No rendered frames for {sample_id}")
        if [int(r["frame_index"]) for r in frames] != [int(r["frame_index"]) for r in expected]:
            raise ValueError(f"Rendered frame order/index mismatch for {sample_id}")
        video_id = meta["video_id"]
        request_id = opaque_id(f"{sample_id}")
        base = {"request_id": request_id, "question": meta["question"],
                "ordered_frame_paths": [r["image_path"] for r in frames]}

        # Every condition is a fresh context in independent evaluation.
        independent.append({**base, "session_id": opaque_id(f"independent:{sample_id}"), "turn_index": 0})
        join.append({"request_id": request_id, "evaluation_mode": "independent", "session_id": opaque_id(f"independent:{sample_id}"), "turn_index": 0, **private_fields(meta)})

        # Only E1 and E2 form the optional, single-session update sequence.
        if condition in {"E1", "E2"}:
            seq_id = opaque_id(f"revision:{video_id}")
            seq_request_id = opaque_id(f"revision:{sample_id}")
            turn = 0 if condition == "E1" else 1
            sequential.append({"request_id": seq_request_id, "session_id": seq_id, "turn_index": turn,
                               "question": meta["question"], "ordered_frame_paths": [r["image_path"] for r in frames]})
            join.append({"request_id": seq_request_id, "evaluation_mode": "sequential", "session_id": seq_id,
                         "turn_index": turn, **private_fields(meta)})
    sequential.sort(key=lambda r: (r["session_id"], r["turn_index"]))
    return independent, sequential, join


def private_fields(meta: dict[str, str]) -> dict[str, str]:
    return {key: meta[key] for key in ("pair_id", "video_id", "condition", "answerability", "ground_truth_answer", "question")}


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--conditions", type=Path, required=True, help="private condition manifest")
    parser.add_argument("--rendered-index", type=Path, required=True)
    parser.add_argument("--independent-requests", type=Path, required=True)
    parser.add_argument("--revision-requests", type=Path, required=True)
    parser.add_argument("--private-join", type=Path, required=True)
    args = parser.parse_args()
    with args.conditions.open(newline="", encoding="utf-8") as f:
        conditions = list(csv.DictReader(f))
    with args.rendered_index.open(newline="", encoding="utf-8") as f:
        rendered = list(csv.DictReader(f))
    try:
        independent, sequential, join = build_requests(conditions, rendered)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    write_jsonl(args.independent_requests, independent)
    write_jsonl(args.revision_requests, sequential)
    args.private_join.parent.mkdir(parents=True, exist_ok=True)
    with args.private_join.open("w", newline="", encoding="utf-8") as f:
        fields = ["request_id", "evaluation_mode", "session_id", "turn_index", "pair_id", "video_id", "condition", "answerability", "ground_truth_answer", "question"]
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(join)
    print(f"Wrote {len(independent)} independent requests, {len(sequential)} optional revision turns, and a private join map.")


if __name__ == "__main__":
    main()
