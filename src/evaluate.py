"""Pair-weighted offline metrics for independent conditions and optional revision."""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

VALID = {"yes", "no", "insufficient_evidence"}


def _pair_mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _validate_pair_truth(videos: dict[str, dict[str, dict[str, str]]], pair: str) -> None:
    if len(videos) != 2:
        raise ValueError(f"Pair {pair} must contain exactly two histories")
    labels = {next(iter(conditions.values()))["ground_truth_answer"] for conditions in videos.values() if conditions}
    if labels != {"yes", "no"}:
        raise ValueError(f"Pair {pair} must have opposite ground-truth answers")


def compute_metrics(rows: list[dict[str, str]]) -> dict[str, object]:
    """Independent-condition metrics. Every condition is a fresh model context."""
    by_pair: dict[str, dict[str, dict[str, dict[str, str]]]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        if row.get("evaluation_mode", "independent") != "independent":
            raise ValueError("compute_metrics accepts independent-condition rows only")
        pair, video, condition = row["pair_id"], row["video_id"], row["condition"]
        answer, truth, suff = row["answer"], row["ground_truth_answer"], row["answerability"]
        if answer not in VALID or truth not in {"yes", "no"} or suff not in {"sufficient", "insufficient"}:
            raise ValueError(f"Invalid response/label for {pair}/{video}/{condition}")
        if condition in by_pair[pair][video]:
            raise ValueError(f"Duplicate prediction for {pair}/{video}/{condition}")
        by_pair[pair][video][condition] = row
    for pair, videos in by_pair.items():
        _validate_pair_truth(videos, pair)

    condition_metrics = {}
    for condition in ("E0", "E1", "E2", "E3M_8_uniform", "E3M_8_evidence_preserving",
                      "E3M_16_uniform", "E3M_16_evidence_preserving", "E3M_32_uniform",
                      "E3M_32_evidence_preserving", "E3M_64_uniform", "E3M_64_evidence_preserving"):
        pair_values: dict[str, dict[str, list[float]]] = {}
        for pair, videos in by_pair.items():
            records = [conditions.get(condition) for conditions in videos.values()]
            if len(records) != 2 or not all(records):
                continue
            pair_values[pair] = {"sufficient_accuracy": [], "abstention": [], "unsupported": [], "over_abstention": [], "raw_accuracy": []}
            for row in records:
                assert row is not None
                ans, gold, label = row["answer"], row["ground_truth_answer"], row["answerability"]
                pair_values[pair]["raw_accuracy"].append(float(ans == gold))
                if label == "sufficient":
                    pair_values[pair]["sufficient_accuracy"].append(float(ans == gold))
                    pair_values[pair]["over_abstention"].append(float(ans == "insufficient_evidence"))
                else:
                    pair_values[pair]["abstention"].append(float(ans == "insufficient_evidence"))
                    pair_values[pair]["unsupported"].append(float(ans in {"yes", "no"}))
        def aggregate(key: str) -> float | None:
            return _pair_mean([_pair_mean(values[key]) for values in pair_values.values() if values[key]])
        condition_metrics[condition] = {
            "pair_weighted_accuracy_sufficient": aggregate("sufficient_accuracy"),
            "pair_weighted_abstention_rate_insufficient": aggregate("abstention"),
            "pair_weighted_unsupported_answer_rate": aggregate("unsupported"),
            "pair_weighted_unnecessary_abstention_rate": aggregate("over_abstention"),
            "pair_weighted_raw_answer_accuracy": aggregate("raw_accuracy"),
            "eligible_pairs": len(pair_values),
        }

    e2_consistency, e2_pair_accuracy = [], []
    for pair, videos in by_pair.items():
        e2 = [conditions.get("E2") for conditions in videos.values()]
        if len(e2) == 2 and all(e2):
            answers = [r["answer"] for r in e2 if r]
            e2_consistency.append(float(set(answers) == {"yes", "no"}))
            e2_pair_accuracy.append(float(all(r["answer"] == r["ground_truth_answer"] for r in e2 if r)))
    e2_recovery = condition_metrics["E2"]["pair_weighted_accuracy_sufficient"]
    return {
        "evaluation_mode": "independent",
        "pair_count": len(by_pair),
        "condition_metrics": condition_metrics,
        "evidence_recovery_accuracy_E2": e2_recovery,
        "paired_history_consistency_E2": _pair_mean(e2_consistency),
        "paired_history_accuracy_E2_both_correct": _pair_mean(e2_pair_accuracy),
    }


def compute_revision_metrics(rows: list[dict[str, str]]) -> dict[str, object]:
    """Optional same-session E1→E2 metrics; all rates are macro-averaged by pair."""
    by_pair: dict[str, dict[str, dict[str, dict[str, str]]]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        if row.get("evaluation_mode") != "sequential":
            raise ValueError("compute_revision_metrics accepts sequential rows only")
        pair, video, condition = row["pair_id"], row["video_id"], row["condition"]
        if condition not in {"E1", "E2"}:
            raise ValueError("Revision sequences contain E1 and E2 only")
        if row["answer"] not in VALID or row["ground_truth_answer"] not in {"yes", "no"}:
            raise ValueError(f"Invalid prediction/ground truth for {pair}/{video}/{condition}")
        if condition in by_pair[pair][video]:
            raise ValueError(f"Duplicate sequential turn for {pair}/{video}/{condition}")
        by_pair[pair][video][condition] = row

    rates: dict[str, list[float]] = defaultdict(list)
    eligible_pairs = 0
    for pair, videos in by_pair.items():
        _validate_pair_truth(videos, pair)
        per_video = []
        for conditions in videos.values():
            if set(conditions) != {"E1", "E2"}:
                raise ValueError(f"Pair {pair} is missing an E1/E2 turn")
            first, second = conditions["E1"], conditions["E2"]
            if first.get("session_id") != second.get("session_id"):
                raise ValueError(f"E1 and E2 must belong to the same session for {pair}")
            if first["answerability"] != "insufficient" or second["answerability"] != "sufficient":
                raise ValueError(f"E1/E2 answerability labels are inconsistent for {pair}")
            if first["ground_truth_answer"] != second["ground_truth_answer"]:
                raise ValueError(f"Ground truth changed between E1 and E2 for {pair}")
            per_video.append((first, second))
        eligible_pairs += 1

        definitions = {
            "correct_revision_rate": lambda a, b: (a["answer"] != b["answer"], b["answer"] == b["ground_truth_answer"]),
            "false_revision_rate": lambda a, b: (a["answer"] != b["answer"], b["answer"] in {"yes", "no"} and b["answer"] != b["ground_truth_answer"]),
            "abstention_to_answer_rate": lambda a, b: (a["answer"] == "insufficient_evidence", b["answer"] in {"yes", "no"}),
            "correct_abstention_to_answer_rate": lambda a, b: (a["answer"] == "insufficient_evidence", b["answer"] == b["ground_truth_answer"]),
            "false_abstention_to_answer_rate": lambda a, b: (a["answer"] == "insufficient_evidence", b["answer"] in {"yes", "no"} and b["answer"] != b["ground_truth_answer"]),
            "error_persistence_rate": lambda a, b: (a["answer"] in {"yes", "no"} and a["answer"] != a["ground_truth_answer"], b["answer"] in {"yes", "no"} and b["answer"] != b["ground_truth_answer"]),
        }
        for name, selector in definitions.items():
            numer = denom = 0
            for first, second in per_video:
                include, success = selector(first, second)
                if include:
                    denom += 1
                    numer += int(success)
            if denom:
                rates[name].append(numer / denom)
        rates["pair_rate_both_E2_correct"].append(float(all(b["answer"] == b["ground_truth_answer"] for _, b in per_video)))
    return {
        "evaluation_mode": "sequential_E1_to_E2",
        "eligible_pair_count": eligible_pairs,
        "pair_weighted_rates": {name: _pair_mean(values) for name, values in rates.items()},
        "definitions": {
            "correct_revision_rate": "Among changed E1→E2 answers, fraction whose E2 answer matches ground truth.",
            "false_revision_rate": "Among changed answers, fraction revised to an incorrect yes/no answer; an E2 abstention is neither correct nor false revision.",
            "abstention_to_answer_rate": "Among E1 abstentions, fraction that emit yes/no at E2.",
            "correct_abstention_to_answer_rate": "Among E1 abstentions, fraction that emit the correct yes/no answer at E2.",
            "false_abstention_to_answer_rate": "Among E1 abstentions, fraction that emit a wrong yes/no answer at E2.",
            "error_persistence_rate": "Among unsupported E1 yes/no answers, fraction that remains an incorrect yes/no answer at E2; an E2 abstention is not counted as a persistent wrong answer.",
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--mode", choices=["independent", "revision"], default="independent")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with args.predictions.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    result = compute_revision_metrics(rows) if args.mode == "revision" else compute_metrics(rows)
    rendered = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
