"""Score approved pilot responses; does not run inference or alter raw records."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.runner import parse_response  # noqa: E402

LABELS = ("yes", "no", "insufficient_evidence")


def score(scoring_rows: list[dict], response_rows: list[dict]) -> dict:
    by_id = {r["request_id"]: r for r in response_rows}
    gold = {r["request_id"]: r for r in scoring_rows}
    if len(by_id) != len(response_rows):
        raise ValueError("duplicate request_id in responses")
    unknown = set(by_id) - set(gold)
    if unknown:
        raise ValueError("response contains request IDs outside the frozen pilot")
    by_condition = defaultdict(list)
    clip_answers = defaultdict(dict)
    for request_id, response in by_id.items():
        meta = gold[request_id]
        parsed = parse_response(response["raw_output"], "core")
        answer = parsed.answer if parsed.valid else "invalid_response"
        item = {"gold": meta["gold_label"], "answer": answer, "valid": parsed.valid}
        by_condition[meta["condition"]].append(item)
        clip_answers[(meta["pair_id"], meta["history_id"])][meta["condition"]] = answer

    metrics = {}
    for condition, items in by_condition.items():
        correct = sum(x["gold"] == x["answer"] for x in items)
        supports, refutes, abstains = Counter(x["answer"] for x in items), None, None
        per_class = {}
        f1s = []
        for label in LABELS:
            tp = sum(x["gold"] == label and x["answer"] == label for x in items)
            fp = sum(x["gold"] != label and x["answer"] == label for x in items)
            fn = sum(x["gold"] == label and x["answer"] != label for x in items)
            precision = tp / (tp + fp) if tp + fp else 0.0
            recall = tp / (tp + fn) if tp + fn else 0.0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
            per_class[label] = {"precision": precision, "recall": recall, "f1": f1, "support": tp + fn}
            f1s.append(f1)
        metrics[condition] = {
            "n": len(items), "accuracy": correct / len(items) if items else None,
            "macro_f1_three_class": sum(f1s) / len(LABELS),
            "parser_valid_rate": sum(x["valid"] for x in items) / len(items) if items else None,
            "answer_distribution": dict(supports), "per_class": per_class,
            "positive_accuracy": (sum(x["gold"] == "yes" and x["answer"] == "yes" for x in items)
                                  / sum(x["gold"] == "yes" for x in items)
                                  if any(x["gold"] == "yes" for x in items) else None),
            "negative_accuracy": (sum(x["gold"] == "no" and x["answer"] == "no" for x in items)
                                  / sum(x["gold"] == "no" for x in items)
                                  if any(x["gold"] == "no" for x in items) else None),
        }
    transitions = {}
    for left, right in (("visual_only", "geometry_only"), ("visual_only", "geometry_augmented"),
                        ("geometry_only", "geometry_augmented")):
        counts = Counter()
        for clip, answers in clip_answers.items():
            if left in answers and right in answers:
                counts[f"{answers[left]}->{answers[right]}"] += 1
        transitions[f"{left}_to_{right}"] = dict(counts)
    return {"status": "scored supplied records; no inference performed", "responses_received": len(response_rows),
            "responses_expected": len(scoring_rows), "by_condition": metrics, "matched_answer_transitions": transitions,
            "limitations": "Only diagnostic on exposed pairs. Invalid responses remain invalid. No statistical or generalization claim."}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("responses", type=Path, help="JSONL of approved raw response records with request_id and raw_output")
    args = parser.parse_args()
    pilot = ROOT / "outputs/method_development/geometry_guided_v1/pilot_v1"
    scoring = json.loads((pilot / "private_scoring_key.json").read_text())["rows"]
    responses = [json.loads(line) for line in args.responses.read_text().splitlines() if line.strip()]
    print(json.dumps(score(scoring, responses), indent=2))


if __name__ == "__main__":
    main()
