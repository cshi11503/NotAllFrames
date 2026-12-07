"""Descriptive v2 scorer. Support-aware metrics are intentionally omitted."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.runner import parse_response  # noqa: E402


def score(scoring_rows: list[dict], responses: list[dict]) -> dict:
    expected = {r["request_id"]: r for r in scoring_rows}
    got = {r["request_id"]: r for r in responses}
    if len(got) != len(responses):
        raise ValueError("duplicate response request_id")
    if set(got) - set(expected):
        raise ValueError("response has request ID outside v2 manifest")
    output_by_id = {}
    for request_id in expected:
        response = got.get(request_id)
        if response is None or not response.get("ok", True) or not isinstance(response.get("raw_output"), str):
            answer, valid = "missing_response", False
        else:
            parsed = parse_response(response["raw_output"], "core")
            answer, valid = (parsed.answer, parsed.valid) if parsed.valid else ("invalid_response", False)
        output_by_id[request_id] = {"answer": answer, "valid": valid}

    by_condition = defaultdict(list)
    grouped = defaultdict(dict)
    for key in scoring_rows:
        out = output_by_id[key["request_id"]]
        item = {**key, **out}
        by_condition[key["condition"]].append(item)
        grouped[(key["pair_id"], key["history_id"])][key["condition"]] = out["answer"]

    results = {}
    for condition, items in sorted(by_condition.items()):
        n = len(items)
        answer_counts = Counter(x["answer"] for x in items)
        correct = sum(x["answer"] == x["gold_full_history_label"] for x in items)
        valid_binary = [x for x in items if x["valid"] and x["answer"] in ("yes", "no")]
        class_result = {}
        for label in ("yes", "no"):
            class_rows = [x for x in items if x["gold_full_history_label"] == label]
            class_result[label] = {
                "correct": sum(x["answer"] == label for x in class_rows),
                "denominator": len(class_rows),
            }
        pair_results = {}
        for pair_id in sorted({x["pair_id"] for x in items}):
            pair_rows = [x for x in items if x["pair_id"] == pair_id]
            pair_results[pair_id] = len(pair_rows) == 2 and all(
                x["answer"] == x["gold_full_history_label"] for x in pair_rows
            )
        results[condition] = {
            "expected": n,
            "received": sum(x["request_id"] in got for x in items),
            "parser_valid": sum(x["valid"] for x in items),
            "invalid_or_missing": sum(not x["valid"] for x in items),
            "response_distribution": dict(answer_counts),
            "full_denominator_label_accuracy": {"correct": correct, "denominator": n},
            "valid_only_binary_accuracy": {
                "correct": sum(x["answer"] == x["gold_full_history_label"] for x in valid_binary),
                "denominator": len(valid_binary),
            },
            "class_accuracy": class_result,
            "ordinary_pairwise_both_histories_correct": {
                "correct_pairs": sum(pair_results.values()), "denominator": len(pair_results),
                "by_pair": pair_results,
            },
            "answer_coverage": {"count": len(valid_binary), "denominator": n},
            "abstention_response_rate": {"count": answer_counts.get("insufficient_evidence", 0), "denominator": n},
            "condition_answerability": "not assessed; do not score supportedness, unsupported answers, correct abstention, or PIS",
        }
    transitions = {}
    for left, right in (("visual_only", "geometry_only"),
                        ("visual_only", "geometry_augmented"),
                        ("geometry_only", "geometry_augmented")):
        counts = Counter()
        for row in scoring_rows:
            if row["condition"] != left:
                continue
            right_key = next(x["request_id"] for x in scoring_rows
                             if x["pair_id"] == row["pair_id"] and x["history_id"] == row["history_id"]
                             and x["condition"] == right)
            counts[f'{output_by_id[row["request_id"]]["answer"]}->{output_by_id[right_key]["answer"]}'] += 1
        transitions[f"{left}_to_{right}"] = {"counts": dict(counts), "denominator_histories": 8}
    return {
        "status": "descriptive full-history label scoring only; no evidence-sufficiency labels",
        "response_records_received": len(responses),
        "response_records_expected": len(expected),
        "conditions": results,
        "matched_history_transitions": transitions,
        "PIS": "not reported: condition-specific answerability was not established",
        "unsupported_binary_rate": "not reported: condition-specific answerability was not established",
        "correct_abstention_rate": "not reported: condition-specific answerability was not established",
        "prior_exposure": "four exposed development pairs; no held-out generalization claim",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("response_jsonl", type=Path)
    args = ap.parse_args()
    pilot = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2"
    key = json.loads((pilot / "private_scoring_key_v2.json").read_text())["rows"]
    rows = [json.loads(line) for line in args.response_jsonl.read_text().splitlines() if line.strip()]
    print(json.dumps(score(key, rows), indent=2))


if __name__ == "__main__":
    main()
