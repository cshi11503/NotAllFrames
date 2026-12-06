"""Gate E3-model candidates on two independent, blinded human reviews."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path


def approve_candidates(candidates: list[dict[str, str]], reviews: list[dict[str, str]], key: list[dict[str, str]]) -> list[dict[str, str]]:
    by_sample: dict[str, list[dict[str, str]]] = {}
    for row in candidates:
        by_sample.setdefault(row["sample_id"], []).append(row)
    sample_meta = {sample: rows[0] for sample, rows in by_sample.items()}
    key_by_packet = {row["packet_id"]: row for row in key}
    if len(key_by_packet) != len(key):
        raise ValueError("Reviewer packet key must have unique packet IDs")
    review_groups: dict[str, list[dict[str, str]]] = {}
    for row in reviews:
        review_groups.setdefault(row["packet_id"], []).append(row)
    approved: set[str] = set()
    covered: set[str] = set()
    for packet, keyrow in key_by_packet.items():
        x_id, y_id = keyrow["sample_id_X"], keyrow["sample_id_Y"]
        if x_id not in by_sample or y_id not in by_sample:
            raise ValueError(f"Unknown sample in private packet key: {packet}")
        if sample_meta[x_id]["pair_id"] != sample_meta[y_id]["pair_id"]:
            raise ValueError(f"Packet sides must come from the same physical pair: {packet}")
        group = review_groups.get(packet, [])
        if len(group) != 2 or len({r["reviewer_code"] for r in group}) != 2:
            raise ValueError(f"Packet {packet} requires two distinct external reviewers")
        covered.update((x_id, y_id))
        passed = True
        for review in group:
            x, y = sample_meta[x_id], sample_meta[y_id]
            if review["answer_guess_X"] != x["ground_truth_answer"] or review["answer_guess_Y"] != y["ground_truth_answer"]:
                passed = False
            if review["sufficiency_X"] != "sufficient" or review["sufficiency_Y"] != "sufficient":
                passed = False
            if review["pair_distinguishable"] != "yes" or review["shortcut_leakage"] != "no":
                passed = False
        if passed:
            approved.update((x_id, y_id))
    if covered != set(by_sample):
        raise ValueError("Every candidate must map to a blinded packet reviewed by two people")
    return [{**row, "answerability": "sufficient" if row["sample_id"] in approved else "insufficient",
             "ambiguity_review_status": "passed" if row["sample_id"] in approved else "failed"}
            for row in candidates if row["sample_id"] in approved]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--private-key", type=Path, required=True)
    parser.add_argument("--approved", type=Path, required=True)
    parser.add_argument("--excluded", type=Path, required=True)
    args = parser.parse_args()
    with args.candidates.open(newline="", encoding="utf-8") as f:
        candidates = list(csv.DictReader(f))
    with args.reviews.open(newline="", encoding="utf-8") as f:
        reviews = list(csv.DictReader(f))
    with args.private_key.open(newline="", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    try:
        approved = approve_candidates(candidates, reviews, key)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    approved_ids = {row["sample_id"] for row in approved}
    excluded = [{**row, "answerability": "insufficient", "ambiguity_review_status": "failed"}
                for row in candidates if row["sample_id"] not in approved_ids]
    for path, rows in ((args.approved, approved), (args.excluded, excluded)):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(candidates[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    print(f"Approved {len(approved_ids)} candidate histories; excluded {len(excluded)}. No model was run.")


if __name__ == "__main__":
    main()
