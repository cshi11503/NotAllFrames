"""Operational, per-sample failure labels; no lucky unsupported guess is credited."""
from __future__ import annotations

from typing import Any

from .metrics import VALID, _key, _prediction_valid


def build_diagnostics(manifest: list[dict[str, Any]], predictions: list[dict[str, Any]],
                      mode: str = "independent") -> list[dict[str, Any]]:
    """Return one audit row per expected sample or sequential turn.

    `failure_categories` can contain multiple tags. Independent E2 rows are tagged
    evidence-insensitive when their E1 response is unchanged, including unchanged
    abstention under sufficient evidence. Invalid/missing is a data-quality tag.
    """
    expected = {_key(r): r for r in manifest}
    pred = {}
    for row in predictions:
        k = _key(row)
        if k in pred:
            raise ValueError(f"Duplicate prediction {k}")
        if k not in expected:
            raise ValueError(f"Unexpected prediction {k}")
        pred[k] = row
    out = []
    for key, gold in expected.items():
        response = pred.get(key)
        answer = response.get("answer") if response else None
        valid = _prediction_valid(response)
        categories: list[str] = []
        if not valid:
            categories.append("invalid_or_missing_response")
        elif gold["answerability"] == "insufficient" and answer in {"yes", "no"}:
            categories.append("unsupported_guessing")
        elif gold["answerability"] == "sufficient" and answer == "insufficient_evidence":
            categories.append("unnecessary_abstention")
        elif gold["answerability"] == "sufficient" and answer in {"yes", "no"} and answer != gold["ground_truth_answer"]:
            categories.append("incorrect_reasoning_under_sufficient_evidence")

        if mode == "independent" and key[2] == "E2" and valid:
            e1 = pred.get((key[0], key[1], "E1"))
            if _prediction_valid(e1) and e1["answer"] == answer:
                categories.append("evidence_insensitivity")
        if mode == "sequential" and key[2] == "E2" and valid:
            e1 = pred.get((key[0], key[1], "E1"))
            e1_gold = expected.get((key[0], key[1], "E1"))
            if (_prediction_valid(e1) and e1.get("answer") in {"yes", "no"} and answer in {"yes", "no"}
                    and e1_gold is not None
                    and e1["answer"] != e1_gold.get("ground_truth_answer")
                    and answer != gold["ground_truth_answer"]):
                categories.append("error_persistence")
        raw = response.get("raw_output", "") if response else ""
        out.append({
            **gold,
            "answer": answer or "",
            "request_id": response.get("request_id", "") if response else "",
            "confidence": response.get("confidence") if response else None,
            "raw_output": raw,
            "response_status": "valid" if valid else ("missing" if response is None else "invalid"),
            "failure_categories": ";".join(categories),
            "label_match": bool(valid and answer == gold["ground_truth_answer"]),
            "credited_correct": bool(valid and gold["answerability"] == "sufficient"
                                     and answer == gold["ground_truth_answer"]),
            "appropriate_response": bool(valid and (
                (gold["answerability"] == "insufficient" and answer == "insufficient_evidence")
                or (gold["answerability"] == "sufficient" and answer == gold["ground_truth_answer"])
            )),
            "unsupported_lucky_match_not_credited": bool(
                valid and gold["answerability"] == "insufficient" and answer == gold["ground_truth_answer"]
            ),
            "observed_evidence": response.get("observed_evidence", "") if response else "",
            "missing_evidence": response.get("missing_evidence", "") if response else "",
        })
    return out
