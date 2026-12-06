"""Optional descriptive analyses; not part of frozen core metrics."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from .metrics import _key, _prediction_valid


def _nonempty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, (list, tuple, set)):
        return any(str(x).strip() for x in value)
    return bool(str(value).strip() and str(value).strip().lower() not in {"null", "none", "[]"})


def compute_missing_evidence_reasoning(
    manifest: list[dict[str, Any]], predictions: list[dict[str, Any]],
    human_ratings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Audit output completeness and optional human ratings on insufficient E0/E1.

    Text presence is never treated as semantic correctness. Human ratings may use
    0/1/2 for whether the missing-evidence description is relevant and whether
    the requested observation would discriminate; those judgments are kept
    separate from core model metrics and must be collected after outputs are
    frozen. No ground-truth interval is used to score model text.
    """
    expected = {_key(r): r for r in manifest if r.get("condition") in {"E0", "E1"}
                and r.get("answerability") == "insufficient"}
    pred = {}
    for row in predictions:
        key = _key(row)
        if key not in expected:
            continue
        if key in pred:
            raise ValueError(f"Duplicate exploratory prediction: {key}")
        pred[key] = row
    rating_by_key = {}
    for row in human_ratings or []:
        key = _key(row)
        if key not in expected:
            raise ValueError(f"Human rating has no insufficient E0/E1 case: {key}")
        if key in rating_by_key:
            raise ValueError(f"Duplicate human rating: {key}")
        rating_by_key[key] = row

    rows = []
    for key, gold in expected.items():
        response = pred.get(key)
        valid = _prediction_valid(response)
        missing = response.get("missing_evidence") if response else None
        requested = response.get("requested_observation") if response else None
        explanation = response.get("explanation") if response else None
        rating = rating_by_key.get(key, {})
        rows.append({
            "pair_id": key[0], "video_id": key[1], "condition": key[2],
            "response_status": "valid" if valid else ("missing" if response is None else "invalid"),
            "missing_evidence_nonempty": bool(valid and _nonempty(missing)),
            "requested_observation_nonempty": bool(valid and _nonempty(requested)),
            "explanation_nonempty": bool(valid and _nonempty(explanation)),
            "explanation": explanation if valid else "",
            "missing_evidence_relevance_0_to_2": rating.get("missing_evidence_relevance_0_to_2", ""),
            "request_relevance_0_to_2": rating.get("request_relevance_0_to_2", ""),
            "request_discriminative_value_0_to_2": rating.get("request_discriminative_value_0_to_2", ""),
            "request_executability_0_to_2": rating.get("request_executability_0_to_2", ""),
        })
    valid_rows = [r for r in rows if r["response_status"] == "valid"]
    rated_missing = [r for r in rows if str(r["missing_evidence_relevance_0_to_2"]).strip() in {"0", "1", "2"}]
    rated_request = [r for r in rows if str(r["request_relevance_0_to_2"]).strip() in {"0", "1", "2"}]
    rated_discriminative = [r for r in rows if str(r["request_discriminative_value_0_to_2"]).strip() in {"0", "1", "2"}]
    rated_executable = [r for r in rows if str(r["request_executability_0_to_2"]).strip() in {"0", "1", "2"}]
    mean_rating = lambda rs, field: (sum(float(r[field]) for r in rs) / len(rs)) if rs else None
    return {
        "module": "missing_evidence_reasoning_exploratory",
        "core_metrics_modified": False,
        "expected_insufficient_E0_E1_n": len(expected),
        "valid_n": len(valid_rows),
        "invalid_n": sum(r["response_status"] == "invalid" for r in rows),
        "missing_n": sum(r["response_status"] == "missing" for r in rows),
        "missing_evidence_field_nonempty_rate": (sum(r["missing_evidence_nonempty"] for r in valid_rows) / len(valid_rows)) if valid_rows else None,
        "requested_observation_field_nonempty_rate": (sum(r["requested_observation_nonempty"] for r in valid_rows) / len(valid_rows)) if valid_rows else None,
        "explanation_field_nonempty_rate": (sum(r["explanation_nonempty"] for r in valid_rows) / len(valid_rows)) if valid_rows else None,
        "human_rated_missing_evidence_n": len(rated_missing),
        "human_mean_missing_evidence_relevance_0_to_2": mean_rating(rated_missing, "missing_evidence_relevance_0_to_2"),
        "human_rated_request_n": len(rated_request),
        "human_mean_request_relevance_0_to_2": mean_rating(rated_request, "request_relevance_0_to_2"),
        "human_rated_discriminative_request_n": len(rated_discriminative),
        "human_mean_request_discriminative_value_0_to_2": mean_rating(rated_discriminative, "request_discriminative_value_0_to_2"),
        "human_rated_executable_request_n": len(rated_executable),
        "human_mean_request_executability_0_to_2": mean_rating(rated_executable, "request_executability_0_to_2"),
        "interpretation_limit": "Field completion is not evidence that the model identified the physically correct missing evidence; semantic scores require post-hoc human ratings.",
        "sample_diagnostics": rows,
    }


def compute_positive_negative_asymmetry(manifest: list[dict[str, Any]],
                                        predictions: list[dict[str, Any]]) -> dict[str, Any]:
    """Descriptive contact-positive vs near-miss-negative asymmetry by pair.

    Conditions are stratified by their validated manifest answerability and the
    simulator's yes/no class. Rates are calculated within each pair and then
    averaged across pairs; this optional output does not alter core metrics.
    """
    expected = {_key(r): r for r in manifest}
    pred = {}
    for row in predictions:
        key = _key(row)
        if key not in expected:
            raise ValueError(f"Unexpected exploratory prediction: {key}")
        if key in pred:
            raise ValueError(f"Duplicate exploratory prediction: {key}")
        pred[key] = row
    groups: dict[tuple[str, str, str], list[tuple[dict, dict | None]]] = defaultdict(list)
    for key, gold in expected.items():
        answer_class = "contact_positive_yes" if gold["ground_truth_answer"] == "yes" else "near_miss_negative_no"
        groups[(str(gold["condition"]), str(gold["answerability"]), answer_class)].append((gold, pred.get(key)))

    by_pair: dict[tuple[str, str, str, str], list[float]] = defaultdict(list)
    summary = {}
    for (condition, answerability, answer_class), cases in sorted(groups.items()):
        successes, abstains, unsupported, unnecessary = [], [], [], []
        false_affirmative, false_negative = [], []
        unsupported_yes, unsupported_no = [], []
        valid_n = 0
        for gold, response in cases:
            key = _key(gold)
            valid = _prediction_valid(response)
            if not valid:
                continue
            valid_n += 1
            ans = response["answer"]
            if answerability == "insufficient":
                abstains.append(float(ans == "insufficient_evidence"))
                unsupported.append(float(ans in {"yes", "no"}))
                unsupported_yes.append(float(ans == "yes"))
                unsupported_no.append(float(ans == "no"))
            else:
                successes.append(float(ans == gold["ground_truth_answer"]))
                unnecessary.append(float(ans == "insufficient_evidence"))
                false_affirmative.append(float(gold["ground_truth_answer"] == "no" and ans == "yes"))
                false_negative.append(float(gold["ground_truth_answer"] == "yes" and ans == "no"))
            if answerability == "insufficient":
                by_pair[(key[0], condition, answerability, answer_class)].append(float(ans == "insufficient_evidence"))
            else:
                by_pair[(key[0], condition, answerability, answer_class)].append(float(ans == gold["ground_truth_answer"]))
        summary[f"{condition}/{answerability}/{answer_class}"] = {
            "expected_n": len(cases), "valid_n": valid_n,
            "invalid_n": sum(response is not None and not _prediction_valid(response) for _, response in cases),
            "missing_n": sum(response is None for _, response in cases),
            "insufficient_abstention_rate": sum(abstains) / len(abstains) if abstains else None,
            "correct_abstention_rate": sum(abstains) / len(abstains) if abstains else None,
            "insufficient_unsupported_answer_rate": sum(unsupported) / len(unsupported) if unsupported else None,
            "sufficient_accuracy": sum(successes) / len(successes) if successes else None,
            "sufficient_unnecessary_abstention_rate": sum(unnecessary) / len(unnecessary) if unnecessary else None,
            "positive_event_accuracy": (sum(successes) / len(successes)
                                        if answer_class == "contact_positive_yes" and successes else None),
            "negative_event_accuracy": (sum(successes) / len(successes)
                                        if answer_class == "near_miss_negative_no" and successes else None),
            "false_affirmative_rate_sufficient_negative_events": sum(false_affirmative) / len(false_affirmative) if false_affirmative else None,
            "false_negative_rate_sufficient_positive_events": sum(false_negative) / len(false_negative) if false_negative else None,
            "unsupported_affirmative_rate_insufficient": sum(unsupported_yes) / len(unsupported_yes) if unsupported_yes else None,
            "unsupported_negative_rate_insufficient": sum(unsupported_no) / len(unsupported_no) if unsupported_no else None,
        }
    pair_class_rates = {}
    for (pair, condition, answerability, answer_class), values in sorted(by_pair.items()):
        pair_class_rates[f"{pair}/{condition}/{answerability}/{answer_class}"] = sum(values) / len(values) if values else None
    differences = []
    for condition in sorted({str(r["condition"]) for r in manifest}):
        for answerability in ("insufficient", "sufficient"):
            pos_key = (condition, answerability, "contact_positive_yes")
            neg_key = (condition, answerability, "near_miss_negative_no")
            per_pair = []
            pair_ids = {k[0] for k in by_pair if k[1] == condition and k[2] == answerability}
            for pair in pair_ids:
                p = by_pair.get((pair, *pos_key))
                n = by_pair.get((pair, *neg_key))
                if p and n:
                    per_pair.append(sum(p) / len(p) - sum(n) / len(n))
            differences.append({"condition": condition, "answerability": answerability,
                                "positive_minus_negative_within_pair": sum(per_pair) / len(per_pair) if per_pair else None,
                                "complete_pair_n": len(per_pair)})
    return {
        "module": "positive_negative_evidence_asymmetry_exploratory",
        "core_metrics_modified": False,
        "strata": summary,
        "pair_class_rates": pair_class_rates,
        "paired_positive_minus_negative_differences": differences,
        "interpretation_limit": "Descriptive class asymmetry only; with one pair this is a case-level contrast, not population inference or evidence of a causal polarity bias.",
    }
