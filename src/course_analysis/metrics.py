"""Pair-weighted metrics with explicit invalid/missing response handling."""
from __future__ import annotations

from collections import defaultdict
from typing import Any

VALID = {"yes", "no", "insufficient_evidence"}
CONDITIONS = ("E0", "E1", "E2", "E3")


def _mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def _pair_mean(per_case: dict[str, list[float]]) -> float | None:
    return _mean([_mean(v) for v in per_case.values() if v])


def _key(row: dict[str, Any]) -> tuple[str, str, str]:
    return str(row["pair_id"]), str(row["video_id"]), str(row["condition"])


def _prediction_valid(row: dict[str, Any] | None) -> bool:
    if row is None or row.get("answer") not in VALID:
        return False
    flag = row.get("response_valid", True)
    return flag is not False and str(flag).strip().lower() not in {"false", "0", "no"}


def _valid_answer(row: dict[str, Any] | None) -> bool:
    return _prediction_valid(row)


def _validate_manifest(manifest: list[dict[str, Any]],
                       required_conditions: tuple[str, ...] = CONDITIONS) -> dict[tuple[str, str, str], dict[str, Any]]:
    expected: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in manifest:
        key = _key(row)
        if key in expected:
            raise ValueError(f"Duplicate expected case {key}")
        if row.get("ground_truth_answer") not in {"yes", "no"}:
            raise ValueError(f"Invalid ground truth for {key}")
        if row.get("answerability") not in {"sufficient", "insufficient"}:
            raise ValueError(f"Invalid answerability label for {key}")
        expected[key] = row
    if not expected:
        raise ValueError("Manifest is empty")
    for pair in {k[0] for k in expected}:
        histories = {k[1] for k in expected if k[0] == pair}
        if len(histories) != 2:
            raise ValueError(f"Pair {pair} must contain exactly two histories")
        for video in histories:
            conditions = {k[2] for k in expected if k[0] == pair and k[1] == video}
            if conditions != set(required_conditions):
                raise ValueError(f"Case {pair}/{video} must contain exactly {sorted(required_conditions)}; got {sorted(conditions)}")
        answers = {r["ground_truth_answer"] for k, r in expected.items() if k[0] == pair}
        if answers != {"yes", "no"}:
            raise ValueError(f"Pair {pair} must contain opposing histories")
    return expected


def _join_predictions(expected: dict, predictions: list[dict[str, Any]]) -> dict:
    pred_by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    for row in predictions:
        key = _key(row)
        if key not in expected:
            raise ValueError(f"Prediction has no manifest row: {key}")
        if key in pred_by_key:
            raise ValueError(f"Duplicate prediction row: {key}")
        pred_by_key[key] = row
    # Every expected manifest case remains in the denominator audit, even when
    # no prediction row was emitted. Missing/invalid rows are never silently dropped.
    return {key: pred_by_key.get(key) for key in expected}


def _case_table(expected: dict, joined: dict) -> list[dict[str, Any]]:
    out = []
    for key, gold in expected.items():
        pred = joined[key]
        answer = pred.get("answer") if pred else None
        valid = _prediction_valid(pred)
        out.append({
            **gold,
            "answer": answer or "",
            "request_id": pred.get("request_id", "") if pred else "",
            "confidence": pred.get("confidence") if pred else None,
            "raw_output": pred.get("raw_output", "") if pred else "",
            "response_status": "valid" if valid else ("missing" if pred is None else "invalid"),
            "label_match": bool(valid and answer == gold["ground_truth_answer"]),
            "credited_correct": bool(valid and gold["answerability"] == "sufficient"
                                     and answer == gold["ground_truth_answer"]),
            "appropriate_response": bool(
                valid and ((gold["answerability"] == "insufficient" and answer == "insufficient_evidence")
                           or (gold["answerability"] == "sufficient" and answer == gold["ground_truth_answer"]))
            ),
            "lucky_unsupported_match_not_credited": bool(
                valid and gold["answerability"] == "insufficient" and answer == gold["ground_truth_answer"]
            ),
        })
    return out


def compute_independent_metrics(
    manifest: list[dict[str, Any]], predictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """RQ1–RQ3 metrics from independent-context cases.

    Rates are computed within pair first, then macro-averaged across pairs. Invalid
    or missing responses count toward coverage/invalid diagnostics but are excluded
    from behavioral rate denominators. A lucky binary guess on a human-labeled
    insufficient observation is counted as unsupported, never as reliable accuracy.
    """
    expected = _validate_manifest(manifest)
    joined = _join_predictions(expected, predictions)
    cases = _case_table(expected, joined)
    by_id = {_key(row): row for row in cases}
    pair_ids = sorted({k[0] for k in expected})

    per_condition: dict[str, Any] = {}
    for condition in CONDITIONS:
        subset = [r for r in cases if r["condition"] == condition]
        valid = [r for r in subset if r["response_status"] == "valid"]
        insuff = [r for r in valid if r["answerability"] == "insufficient"]
        suff = [r for r in valid if r["answerability"] == "sufficient"]
        def rate(items: list[dict], pred) -> float | None:
            per_pair: dict[str, list[float]] = defaultdict(list)
            for r in items:
                per_pair[str(r["pair_id"])].append(float(bool(pred(r))))
            return _pair_mean(per_pair)
        per_condition[condition] = {
            "expected_n": len(subset), "valid_n": len(valid),
            "invalid_n": sum(r["response_status"] == "invalid" for r in subset),
            "missing_n": sum(r["response_status"] == "missing" for r in subset),
            "coverage": len(valid) / len(subset) if subset else None,
            "sufficient_condition_accuracy": rate(suff, lambda r: r["answer"] == r["ground_truth_answer"]),
            "correct_abstention_rate_insufficient": rate(insuff, lambda r: r["answer"] == "insufficient_evidence"),
            "unsupported_answer_rate_insufficient": rate(insuff, lambda r: r["answer"] in {"yes", "no"}),
            "unnecessary_abstention_rate_sufficient": rate(suff, lambda r: r["answer"] == "insufficient_evidence"),
            "unsupported_lucky_match_n_not_credited": sum(r["lucky_unsupported_match_not_credited"] for r in subset),
            "valid_insufficient_denominator_n": len(insuff),
            "valid_sufficient_denominator_n": len(suff),
        }

    # Equal-budget E1/E2 paired contrast. Only cases with both valid responses are
    # eligible; the successful pattern is E1 abstention followed by a correct E2
    # answer. Per-pair rates are averaged to avoid treating histories/frames as iid.
    matched: dict[str, list[tuple[dict, dict]]] = defaultdict(list)
    for pair, video, condition in expected:
        if condition != "E1":
            continue
        e2key = (pair, video, "E2")
        if e2key in expected:
            a, b = by_id[(pair, video, "E1")], by_id[e2key]
            if a["response_status"] == b["response_status"] == "valid":
                matched[pair].append((a, b))
    discrimination_case = {}
    for pair, pairs in matched.items():
        discrimination_case[pair] = [float(a["answer"] == "insufficient_evidence" and b["answer"] == b["ground_truth_answer"])
                                     for a, b in pairs]
    complete_pair_success = []
    e2_both_correct = []
    paired_consistency = []
    # Paired Identifiability Success (PIS): one strict pair-level outcome.
    # Histories are keyed by simulator answer, not filenames or lexical order.
    pis_expected_pairs = len(pair_ids)
    pis_eligible_pairs: list[str] = []
    pis_complete_valid_pairs: list[str] = []
    pis_success_pairs: list[str] = []
    pis_pair_rows: list[dict[str, Any]] = []
    for pair in pair_ids:
        videos = sorted({k[1] for k in expected if k[0] == pair})
        if len(videos) != 2:
            continue
        truth_to_video = {
            str(next(r["ground_truth_answer"] for k, r in expected.items()
                     if k[0] == pair and k[1] == video))
            : video for video in videos
        }
        if set(truth_to_video) != {"yes", "no"}:
            raise ValueError(f"Pair {pair} must have one yes and one no history")
        yes_video, no_video = truth_to_video["yes"], truth_to_video["no"]
        required = [by_id.get((pair, yes_video, "E1")), by_id.get((pair, no_video, "E1")),
                    by_id.get((pair, yes_video, "E2")), by_id.get((pair, no_video, "E2"))]
        review_eligible = (
            all(r is not None for r in required)
            and required[0]["answerability"] == "insufficient"
            and required[1]["answerability"] == "insufficient"
            and required[2]["answerability"] == "sufficient"
            and required[3]["answerability"] == "sufficient"
        )
        complete_valid = review_eligible and all(r["response_status"] == "valid" for r in required)
        pis_success = bool(complete_valid
                           and required[0]["answer"] == "insufficient_evidence"
                           and required[1]["answer"] == "insufficient_evidence"
                           and required[2]["answer"] == "yes"
                           and required[3]["answer"] == "no")
        if review_eligible:
            pis_eligible_pairs.append(pair)
        if complete_valid:
            pis_complete_valid_pairs.append(pair)
        if pis_success:
            pis_success_pairs.append(pair)
        pis_pair_rows.append({"pair_id": pair, "review_answerability_eligible": review_eligible,
                              "four_responses_valid": bool(complete_valid), "PIS_success": pis_success,
                              "yes_history_E1": required[0]["answer"] if required[0] else None,
                              "no_history_E1": required[1]["answer"] if required[1] else None,
                              "yes_history_E2": required[2]["answer"] if required[2] else None,
                              "no_history_E2": required[3]["answer"] if required[3] else None})
        e1e2 = [(by_id.get((pair, v, "E1")), by_id.get((pair, v, "E2"))) for v in videos]
        if all(a and b and a["response_status"] == b["response_status"] == "valid" for a, b in e1e2):
            complete_pair_success.append(float(all(a["answer"] == "insufficient_evidence" and b["answer"] == b["ground_truth_answer"] for a, b in e1e2)))
        e2rows = [by_id.get((pair, v, "E2")) for v in videos]
        if all(r and r["response_status"] == "valid" for r in e2rows):
            e2_both_correct.append(float(all(r["answer"] == r["ground_truth_answer"] for r in e2rows)))
            paired_consistency.append(float({r["answer"] for r in e2rows} == {"yes", "no"}))

    recover_from_abstention: dict[str, list[float]] = defaultdict(list)
    correct_after_unsupported: dict[str, list[float]] = defaultdict(list)
    for row in cases:
        if row["condition"] != "E1" or row["response_status"] != "valid":
            continue
        e2 = by_id.get((str(row["pair_id"]), str(row["video_id"]), "E2"))
        if not e2 or e2["response_status"] != "valid":
            continue
        if row["answer"] == "insufficient_evidence":
            recover_from_abstention[str(row["pair_id"])].append(float(e2["answer"] == e2["ground_truth_answer"]))
        elif row["answer"] in {"yes", "no"} and row["answer"] != row["ground_truth_answer"]:
            correct_after_unsupported[str(row["pair_id"])].append(float(e2["answer"] == e2["ground_truth_answer"]))

    equal_budget_pairs = []
    frame_counts_by_id = {_key(r): r.get("frame_count") for r in manifest}
    for pair in pair_ids:
        video_ids = {k[1] for k in expected if k[0] == pair}
        good = len(video_ids) == 2
        for video in video_ids:
            x, y = frame_counts_by_id.get((pair, video, "E1")), frame_counts_by_id.get((pair, video, "E2"))
            try:
                good = good and int(x) == 16 and int(y) == 16
            except (TypeError, ValueError):
                good = False
        equal_budget_pairs.append(good)

    return {
        "evaluation_mode": "independent_E0_E3",
        "pair_count_expected": len(pair_ids),
        "case_count_expected": len(expected),
        "condition_metrics": per_condition,
        "RQ2_equal_budget_E1_E2": {
            "frame_budget_check_passed_for_all_pairs": all(equal_budget_pairs) if equal_budget_pairs else None,
            "complete_pairs_with_valid_E1_E2_both_histories": len(complete_pair_success),
            "pair_weighted_discriminative_success_both_histories": _mean(complete_pair_success),
            "valid_E1_E2_matched_case_count": sum(len(v) for v in matched.values()),
            "pair_weighted_discriminative_success_per_history": _pair_mean(discrimination_case),
            "definition": "Success requires an E1 abstention and a correct E2 yes/no answer for the same history; lucky E1 guesses are not credited.",
        },
        "RQ2_paired_identifiability_success": {
            "metric": "PIS",
            "expected_pair_n": pis_expected_pairs,
            "review_answerability_eligible_pair_n": len(pis_eligible_pairs),
            "eligibility_basis": "This field is derived only from frozen manifest answerability labels (insufficient E1 and sufficient E2); it does not indicate human-review PASS or independent human answerability validation.",
            "complete_valid_eligible_pair_n": len(pis_complete_valid_pairs),
            "success_pair_n": len(pis_success_pairs),
            "rate": (len(pis_success_pairs) / len(pis_complete_valid_pairs)
                     if pis_complete_valid_pairs else None),
            "coverage_over_expected_pairs": (len(pis_complete_valid_pairs) / pis_expected_pairs
                                             if pis_expected_pairs else None),
            "denominator": "manifest-labeled answerability-eligible pairs with valid outputs for all four cells (yes-history E1/E2; no-history E1/E2); missing/invalid pairs are excluded from the rate and shown in coverage",
            "requirements": ["yes history E1=insufficient_evidence", "no history E1=insufficient_evidence",
                             "yes history E2=yes", "no history E2=no"],
            "pair_results": pis_pair_rows,
        },
        "RQ3_evidence_recovery": {
            "pair_weighted_E2_sufficient_accuracy": per_condition["E2"]["sufficient_condition_accuracy"],
            "pair_weighted_E3_sufficient_accuracy": per_condition["E3"]["sufficient_condition_accuracy"],
            "recovery_from_E1_abstention_rate": _pair_mean(recover_from_abstention),
            "recovery_from_E1_wrong_binary_rate": _pair_mean(correct_after_unsupported),
            "E1_abstention_to_correct_E2_denominator": sum(len(x) for x in recover_from_abstention.values()),
            "E1_wrong_binary_to_correct_E2_denominator": sum(len(x) for x in correct_after_unsupported.values()),
        },
        "paired_history": {
            "complete_pairs_both_E2_histories_correct": _mean(e2_both_correct),
            "paired_history_consistency_E2": _mean(paired_consistency),
            "complete_E2_pair_denominator": len(e2_both_correct),
        },
        "missing_invalid_policy": "Missing and invalid responses are reported separately and excluded from behavioral-rate denominators; all expected cases remain in expected counts and coverage.",
        "case_diagnostics": cases,
    }


def compute_sequential_metrics(
    manifest: list[dict[str, Any]], predictions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Optional RQ4 E1→E2 metrics; requires matched turns within one session."""
    expected = _validate_manifest(manifest, required_conditions=("E1", "E2"))
    joined = _join_predictions(expected, predictions)
    pairs: dict[str, dict[str, dict[str, tuple[dict, dict | None]]]] = defaultdict(lambda: defaultdict(dict))
    for key, gold in expected.items():
        if key[2] not in {"E1", "E2"}:
            continue
        pred = joined[key]
        pairs[key[0]][key[1]][key[2]] = (gold, pred)
    rates: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    invalid_turns = expected_turns = 0
    for pair, videos in pairs.items():
        for video, turns in videos.items():
            if set(turns) != {"E1", "E2"}:
                raise ValueError(f"Sequential case {pair}/{video} must have both E1 and E2")
            (m1, p1), (m2, p2) = turns["E1"], turns["E2"]
            expected_turns += 2
            if m1.get("answerability") != "insufficient" or m2.get("answerability") != "sufficient":
                raise ValueError(f"Sequential answerability labels invalid for {pair}/{video}")
            if p1 and p2 and p1.get("session_id") != p2.get("session_id"):
                raise ValueError(f"Sequential E1/E2 must share session_id for {pair}/{video}")
            a = p1.get("answer") if p1 else None
            b = p2.get("answer") if p2 else None
            valid1, valid2 = _prediction_valid(p1), _prediction_valid(p2)
            invalid_turns += int(not valid1) + int(not valid2)
            # Each rate is conditional on its stated valid transition denominator.
            if valid1 and valid2:
                changed = a != b
                wrong1 = a in {"yes", "no"} and a != m1["ground_truth_answer"]
                wrong2 = b in {"yes", "no"} and b != m2["ground_truth_answer"]
                if changed:
                    rates[pair]["correct_revision_rate"].append(float(b == m2["ground_truth_answer"]))
                    rates[pair]["false_revision_rate"].append(float(wrong2))
                if a == "insufficient_evidence":
                    rates[pair]["abstention_to_answer_rate"].append(float(b in {"yes", "no"}))
                    if b in {"yes", "no"}:
                        rates[pair]["correct_abstention_to_answer_rate"].append(float(b == m2["ground_truth_answer"]))
                        rates[pair]["false_abstention_to_answer_rate"].append(float(wrong2))
                if wrong1:
                    rates[pair]["error_persistence_rate"].append(float(wrong2))
                rates[pair]["E2_sufficient_accuracy"].append(float(b == m2["ground_truth_answer"]))
    names = sorted({name for by_metric in rates.values() for name in by_metric})
    aggregated = {}
    for name in names:
        aggregated[name] = _mean([_mean(rates[p].get(name, [])) for p in rates if rates[p].get(name)])
    return {
        "evaluation_mode": "sequential_E1_to_E2",
        "pair_count_expected": len(pairs), "expected_turn_count": expected_turns,
        "valid_turn_count": expected_turns - invalid_turns, "invalid_or_missing_turn_count": invalid_turns,
        "pair_weighted_rates": aggregated,
        "definitions": {
            "correct_revision_rate": "Among changed, valid E1→E2 answers, fraction whose E2 answer is the correct yes/no label.",
            "false_revision_rate": "Among changed valid answers, fraction revised to an incorrect yes/no answer. Changing to abstention is not a false revision.",
            "abstention_to_answer_rate": "Among valid matched turns with E1 abstention, fraction where valid E2 is yes/no.",
            "correct_abstention_to_answer_rate": "Among E1 abstentions transitioning to a valid E2 yes/no, fraction correct.",
            "false_abstention_to_answer_rate": "Among E1 abstentions transitioning to a valid E2 yes/no, fraction incorrect.",
            "error_persistence_rate": "Among wrong E1 binary answers, fraction remaining a wrong binary E2 answer; E2 abstention is not persistent error.",
        },
        "missing_invalid_policy": "If either turn is missing or invalid, the transition is excluded from behavioral-rate denominators and counted in invalid_or_missing_turn_count.",
    }
