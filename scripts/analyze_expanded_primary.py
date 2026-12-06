#!/usr/bin/env python3
"""Analyze frozen 19-pair expanded primary outputs; performs no inference."""
from __future__ import annotations

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_analysis.diagnostics import build_diagnostics  # noqa: E402
from course_analysis.metrics import compute_independent_metrics  # noqa: E402

OUT = ROOT / "outputs/expanded_primary_h200_20261205"
RAW = OUT / "raw_outputs.jsonl"
PRIVATE = ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json"
DESIGN = ROOT / "configs/expanded_contact_study_v1.json"
TRACE_ROOT = ROOT / "data/synthetic_physics/expanded_contact_study_v1/pairs"
LEGACY_MERGED = ROOT / "outputs/course_qwen_modal_exploratory_auto_20261205_post_h200/merged_analysis_rows.jsonl"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(s) for s in path.read_text(encoding="utf-8").splitlines() if s.strip()]


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("\n", encoding="utf-8")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def mean(xs: list[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def load_manifest_predictions() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    key = json.loads(PRIVATE.read_text(encoding="utf-8"))
    raw = read_jsonl(RAW)
    if len(key) != 152 or len(raw) != 152:
        raise ValueError(f"Expected 152 private rows and raw rows, got {len(key)} / {len(raw)}")
    raw_by_id = {r["request_id"]: r for r in raw}
    if len(raw_by_id) != 152 or set(raw_by_id) != {r["request_id"] for r in key}:
        raise ValueError("Raw output IDs are duplicate or differ from the frozen private key")
    if any(r.get("mock_only") is not False for r in raw):
        raise ValueError("Mock or missing empirical provenance flag in raw outputs")
    manifest: list[dict[str, Any]] = []
    predictions: list[dict[str, Any]] = []
    for gold in key:
        out = raw_by_id[gold["request_id"]]
        if (out.get("condition"), out.get("pair_id"), out.get("history_id")) != (
                gold["condition"], gold["pair_id"], gold["history_id"]):
            raise ValueError(f"Post-inference analysis join mismatch for {gold['request_id']}")
        manifest.append({
            "request_id": gold["request_id"], "sample_id": gold["request_id"],
            "pair_id": gold["pair_id"], "video_id": gold["history_id"],
            "condition": gold["condition"], "ground_truth_answer": gold["answer"],
            "answerability": "insufficient" if gold["condition"] in {"E0", "E1"} else "sufficient",
            "frame_count": gold["frame_count"], "evaluation_mode": "independent",
        })
        predictions.append({
            **out, "video_id": out["history_id"],
            "confidence": (out.get("parsed_response") or {}).get("confidence"),
            "observed_evidence": (out.get("parsed_response") or {}).get("observed_evidence", []),
            "missing_evidence": (out.get("parsed_response") or {}).get("missing_evidence", []),
        })
    return manifest, predictions, raw


def combined_legacy_metrics(manifest: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    legacy = read_jsonl(LEGACY_MERGED)
    if len(legacy) != 8 or len({r["request_id"] for r in legacy}) != 8:
        raise ValueError("Expected the frozen eight-row legacy pilot analysis file")
    legacy_manifest = [{k: r[k] for k in ("request_id", "sample_id", "pair_id", "video_id", "condition",
                                          "ground_truth_answer", "answerability", "evaluation_mode", "frame_count")}
                       for r in legacy]
    legacy_predictions = [{k: r.get(k) for k in ("request_id", "pair_id", "video_id", "condition", "answer",
                                                "confidence", "observed_evidence", "missing_evidence", "response_valid",
                                                "valid", "raw_output", "parse_error", "mock_only")}
                         for r in legacy]
    combined_metrics = compute_independent_metrics(manifest + legacy_manifest, predictions + legacy_predictions)
    return {
        "legacy_pilot_expected_n": len(legacy),
        "legacy_valid_n": sum(r.get("response_valid") is True for r in legacy),
        "legacy_human_review": "NO_PASS; preserved",
        "legacy_execution_environment": "original six responses plus two H200 SDPA E3 recoveries; hardware differed across conditions",
        "combined_pair_count": 20,
        "combined_request_count": 160,
        "combined_descriptive_metrics": combined_metrics,
        "caveat": "Secondary descriptive combination only. The legacy pilot is a distinct earlier pair with mixed execution hardware and must not replace the 19-pair primary analysis.",
    }


def condition_counts(manifest: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    pred = {(r["pair_id"], r["video_id"], r["condition"]): r for r in predictions}
    result = {}
    for cond in ("E0", "E1", "E2", "E3"):
        cases = [r for r in manifest if r["condition"] == cond]
        valid = [r for r in cases if pred[(r["pair_id"], r["video_id"], cond)].get("response_valid") is True
                 and pred[(r["pair_id"], r["video_id"], cond)].get("answer") in {"yes", "no", "insufficient_evidence"}]
        answers = Counter(pred[(r["pair_id"], r["video_id"], cond)].get("answer", "missing") for r in cases)
        if cond in {"E0", "E1"}:
            correct_abs = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] == "insufficient_evidence" for r in valid)
            unsupported = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] in {"yes", "no"} for r in valid)
            # Descriptive label agreement only. Under insufficient evidence, a
            # matching guess is unsupported and must not count as success.
            raw_match = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] == r["ground_truth_answer"]
                            for r in valid if r["ground_truth_answer"] in {"yes", "no"}
                            and pred[(r["pair_id"], r["video_id"], cond)]["answer"] in {"yes", "no"})
            raw_match_denominator = sum(r["ground_truth_answer"] in {"yes", "no"}
                                        and pred[(r["pair_id"], r["video_id"], cond)].get("answer") in {"yes", "no"}
                                        for r in valid)
            accuracy = None
        else:
            correct_abs = None
            unsupported = None
            raw_match = None
            raw_match_denominator = None
            accuracy = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] == r["ground_truth_answer"] for r in valid)
        result[cond] = {
            "expected_n": len(cases), "valid_n": len(valid), "invalid_or_missing_n": len(cases)-len(valid),
            "valid_answer_counts": dict(answers),
            "correct_abstention_n": correct_abs,
            "correct_abstention_rate": correct_abs/len(valid) if valid and correct_abs is not None else None,
            "unsupported_binary_answer_n": unsupported,
            "unsupported_binary_answer_rate": unsupported/len(valid) if valid and unsupported is not None else None,
            "descriptive_binary_label_match_n_not_credited": raw_match,
            "descriptive_binary_label_match_denominator_n": raw_match_denominator,
            "descriptive_binary_label_match_rate_not_credited": (raw_match/raw_match_denominator
                                                                  if raw_match_denominator else None),
            "accuracy_correct_n": accuracy,
            "accuracy": accuracy/len(valid) if valid and accuracy is not None else None,
            "accuracy_denominator_valid_n": len(valid) if cond in {"E2", "E3"} else None,
        }
    return result


def paired_analysis(manifest: list[dict[str, Any]], predictions: list[dict[str, Any]],
                    metrics: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    exp = {(r["pair_id"], r["video_id"], r["condition"]): r for r in manifest}
    pred = {(r["pair_id"], r["video_id"], r["condition"]): r for r in predictions}
    pairs = sorted({r["pair_id"] for r in manifest})
    pair_rows = []
    transition_rows = []
    trans = Counter()
    valid_transition_n = 0
    for pair in pairs:
        vids = sorted({r["video_id"] for r in manifest if r["pair_id"] == pair})
        for vid in vids:
            e1 = pred[(pair, vid, "E1")]
            e2 = pred[(pair, vid, "E2")]
            e3 = pred[(pair, vid, "E3")]
            gt = exp[(pair, vid, "E2")]["ground_truth_answer"]
            valid_e2e3 = all(x.get("response_valid") is True and x.get("answer") in {"yes", "no", "insufficient_evidence"}
                             for x in (e2, e3))
            e2_correct = valid_e2e3 and e2["answer"] == gt
            e3_correct = valid_e2e3 and e3["answer"] == gt
            if valid_e2e3:
                valid_transition_n += 1
                key = ("correct" if e2_correct else "incorrect", "correct" if e3_correct else "incorrect")
                trans[key] += 1
                category = {("correct", "correct"): "persistent_correct",
                            ("incorrect", "correct"): "improvement_wrong_to_correct",
                            ("correct", "incorrect"): "regression_correct_to_wrong",
                            ("incorrect", "incorrect"): "persistent_incorrect"}[key]
            else:
                category = "excluded_invalid_or_missing"
            transition_rows.append({
                "pair_id": pair, "history_id": vid, "ground_truth_answer": gt,
                "E2_answer": e2.get("answer"), "E3_answer": e3.get("answer"),
                "E2_valid": bool(e2.get("response_valid")), "E3_valid": bool(e3.get("response_valid")),
                "E2_correct": bool(e2_correct), "E3_correct": bool(e3_correct),
                "transition": category,
            })
        by_truth = {exp[(pair, vid, "E2")]["ground_truth_answer"]: vid for vid in vids}
        e1yes, e1no = pred[(pair, by_truth["yes"], "E1")], pred[(pair, by_truth["no"], "E1")]
        e2yes, e2no = pred[(pair, by_truth["yes"], "E2")], pred[(pair, by_truth["no"], "E2")]
        e1e2_rows = [e1yes, e1no, e2yes, e2no]
        all_valid = all(r.get("response_valid") is True and r.get("answer") in {"yes", "no", "insufficient_evidence"} for r in e1e2_rows)
        pis = all_valid and e1yes["answer"] == e1no["answer"] == "insufficient_evidence" and e2yes["answer"] == "yes" and e2no["answer"] == "no"
        e2_valid = all(r.get("response_valid") is True and r.get("answer") in {"yes", "no", "insufficient_evidence"} for r in (e2yes, e2no))
        pair_rows.append({
            "pair_id": pair,
            "E1_contact_answer": e1yes.get("answer"), "E1_nearmiss_answer": e1no.get("answer"),
            "E2_contact_answer": e2yes.get("answer"), "E2_nearmiss_answer": e2no.get("answer"),
            "E3_contact_answer": pred[(pair, by_truth["yes"], "E3")].get("answer"),
            "E3_nearmiss_answer": pred[(pair, by_truth["no"], "E3")].get("answer"),
            "PIS_four_responses_valid": all_valid, "PIS_success": bool(pis),
            "E2_both_correct": bool(e2_valid and e2yes["answer"] == "yes" and e2no["answer"] == "no"),
        })
    completeness = metrics["RQ2_paired_identifiability_success"]
    e3_compared = valid_transition_n
    paired = {
        "expected_pairs": len(pairs),
        "PIS_success_n": sum(r["PIS_success"] for r in pair_rows),
        "PIS_expected_denominator_n": len(pairs),
        "PIS_complete_valid_denominator_n": completeness["complete_valid_eligible_pair_n"],
        "PIS_rate_among_complete_valid": completeness["rate"],
        "PIS_coverage": completeness["coverage_over_expected_pairs"],
        "E2_E3_valid_matched_histories_n": e3_compared,
        "E2_E3_excluded_invalid_or_missing_n": len(transition_rows)-e3_compared,
        "E2_E3_transitions": {
            "persistent_correct": trans[("correct", "correct")],
            "improvement_wrong_to_correct": trans[("incorrect", "correct")],
            "regression_correct_to_wrong": trans[("correct", "incorrect")],
            "persistent_incorrect": trans[("incorrect", "incorrect")],
        },
        "interpretation": "E2 and E3 are independent-condition calls; transitions are paired outcome comparisons, not sequential belief revision.",
    }
    return paired, pair_rows, transition_rows


def trace_speed_features() -> dict[str, dict[str, float]]:
    features = {}
    for pair_dir in TRACE_ROOT.iterdir():
        trace = pair_dir / "private/simulator_trace.csv"
        if not trace.exists():
            continue
        rows = list(csv.DictReader(trace.open(newline="", encoding="utf-8")))
        by_history: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in rows:
            by_history[row["history_id"]].append(row)
        speeds = []
        for history_rows in by_history.values():
            history_rows.sort(key=lambda r: float(r["time_seconds"]))
            for a, b in zip(history_rows, history_rows[1:]):
                dt = float(b["time_seconds"])-float(a["time_seconds"])
                if dt <= 0:
                    raise ValueError(f"Non-increasing simulator timestamps in {trace}")
                speeds.append(math.hypot(float(b["puck_x"])-float(a["puck_x"]),
                                         float(b["puck_y"])-float(a["puck_y"])) / dt)
        if not speeds:
            raise ValueError(f"No realized speed samples in {trace}")
        features[pair_dir.name] = {"mean_speed_scene_units_s": sum(speeds)/len(speeds),
                                   "max_speed_scene_units_s": max(speeds)}
    return features


def factor_analysis(pair_rows: list[dict[str, Any]], transition_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    design = json.loads(DESIGN.read_text(encoding="utf-8"))
    trace_features = trace_speed_features()
    root_to_pair = {}
    features = {}
    for item in design["pairs"]:
        config = item["config"]
        key = next((p.name for p in TRACE_ROOT.iterdir()
                    if (p / "private/generation_config.json").is_file()
                    and json.loads((p / "private/generation_config.json").read_text()).get("pair_id") == item["pair_id"]), None)
        if key is None:
            raise ValueError(f"No generated pair directory for {item['pair_id']}")
        features[item["pair_id"]] = {
            "contact_dwell_s": item["contact_dwell_s_analytic"],
            "near_miss_clearance_scene_units": item["near_miss_clearance_scene_units"],
            "approach_distance_scene_units": item["approach_distance_scene_units"],
            "event_start_s": item["event_window_s"][0],
            "event_window_duration_s": item["event_window_s"][1]-item["event_window_s"][0],
            **trace_features[key],
        }
    trans_by_pair: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in transition_rows:
        trans_by_pair[row["pair_id"]].append(row)
    rows = []
    physical_rows = []
    pair_result_by_id = {r["pair_id"]: r for r in pair_rows}
    for pair, values in sorted(features.items()):
        trans_rows = trans_by_pair[pair]
        e3_valid = [r for r in trans_rows if r["transition"] != "excluded_invalid_or_missing"]
        physical_rows.append({
            "pair_id": pair, **values,
            "E2_both_histories_correct": pair_result_by_id[pair]["E2_both_correct"],
            "PIS_success": pair_result_by_id[pair]["PIS_success"],
            "E3_valid_histories_n": len(e3_valid),
            "E3_correct_histories_n": sum(bool(r["E3_correct"]) for r in e3_valid),
            "E3_accuracy_among_valid_histories": (sum(bool(r["E3_correct"]) for r in e3_valid)/len(e3_valid) if e3_valid else None),
        })
    factors = ("contact_dwell_s", "near_miss_clearance_scene_units", "approach_distance_scene_units", "event_start_s")
    for factor in factors:
        groups: dict[float, list[str]] = defaultdict(list)
        for pair, values in features.items():
            groups[round(values[factor], 4)].append(pair)
        for value, pair_ids in sorted(groups.items()):
            pair_accuracy_values = []
            history_valid = history_correct = 0
            trans_counts = Counter()
            for pair in pair_ids:
                histories = trans_by_pair[pair]
                valids = [r for r in histories if r["transition"] != "excluded_invalid_or_missing"]
                history_valid += len(valids)
                history_correct += sum(bool(r["E3_correct"]) for r in valids)
                if valids:
                    pair_accuracy_values.append(sum(bool(r["E3_correct"]) for r in valids)/len(valids))
                for r in histories:
                    trans_counts[r["transition"]] += 1
            rows.append({
                "factor": factor, "factor_value": value, "pair_n": len(pair_ids),
                "expected_history_n": 2*len(pair_ids), "valid_E2_E3_matched_history_n": history_valid,
                "E3_correct_n_among_valid": history_correct,
                "E3_accuracy_among_valid_histories": history_correct/history_valid if history_valid else None,
                "pair_macro_E3_accuracy": mean(pair_accuracy_values),
                "improvement_wrong_to_correct_n": trans_counts["improvement_wrong_to_correct"],
                "regression_correct_to_wrong_n": trans_counts["regression_correct_to_wrong"],
                "persistent_correct_n": trans_counts["persistent_correct"],
                "persistent_incorrect_n": trans_counts["persistent_incorrect"],
                "exploratory_only": True,
            })
    return rows, physical_rows


def polarity_counts(manifest: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    pred = {(r["pair_id"], r["video_id"], r["condition"]): r for r in predictions}
    out = {}
    for cond in ("E0", "E1", "E2", "E3"):
        out[cond] = {}
        for truth, label in (("yes", "contact_positive"), ("no", "near_miss_negative")):
            cases = [r for r in manifest if r["condition"] == cond and r["ground_truth_answer"] == truth]
            valid = [r for r in cases if pred[(r["pair_id"], r["video_id"], cond)].get("response_valid") is True
                     and pred[(r["pair_id"], r["video_id"], cond)].get("answer") in {"yes", "no", "insufficient_evidence"}]
            if cond in {"E0", "E1"}:
                correct = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] == "insufficient_evidence" for r in valid)
                unsupported = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] in {"yes", "no"} for r in valid)
                out[cond][label] = {"expected_n": len(cases), "valid_n": len(valid),
                                    "correct_abstention_n": correct,
                                    "correct_abstention_rate": correct/len(valid) if valid else None,
                                    "unsupported_binary_n": unsupported,
                                    "unsupported_binary_rate": unsupported/len(valid) if valid else None}
            else:
                correct = sum(pred[(r["pair_id"], r["video_id"], cond)]["answer"] == truth for r in valid)
                answers = Counter(pred[(r["pair_id"], r["video_id"], cond)]["answer"] for r in valid)
                out[cond][label] = {"expected_n": len(cases), "valid_n": len(valid),
                                    "correct_n": correct, "accuracy": correct/len(valid) if valid else None,
                                    "answer_counts_valid": dict(answers)}
    return out


def main() -> None:
    manifest, predictions, raw = load_manifest_predictions()
    metrics = compute_independent_metrics(manifest, predictions)
    diagnostics = build_diagnostics(manifest, predictions, mode="independent")
    conditions = condition_counts(manifest, predictions)
    paired, pair_rows, transitions = paired_analysis(manifest, predictions, metrics)
    factors, physical_features = factor_analysis(pair_rows, transitions)
    combined = combined_legacy_metrics(manifest, predictions)
    out = OUT / "analysis_expanded_19_pairs"
    out.mkdir(parents=True, exist_ok=True)
    payload = {
        "study": "expanded 19-pair primary evaluation; analyzed separately from the legacy one-pair pilot",
        "data_status": "EXPLORATORY EMPIRICAL SYNTHETIC PILOT; automated gate only; not independently human-validated",
        "human_review": {"legacy_decision": "NO_PASS", "expanded_human_review_performed": False,
                         "unresolved_concerns": ["path-shape shortcut not ruled out", "human answerability not validated"]},
        "execution": {
            "planned_requests": 152, "raw_rows": len(raw), "unique_request_ids": len({r['request_id'] for r in raw}),
            "gpu": "NVIDIA H200", "gpu_memory_gib": 139.81341552734375,
            "model_id": "Qwen/Qwen2.5-VL-7B-Instruct", "model_revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
            "precision": "BF16", "attention": "SDPA",
            "runtime_seconds_since_first_smoke": json.loads((OUT/"execution_status.json").read_text()).get("runtime_since_first_smoke_seconds"),
            "peak_allocated_gib": max(float(r["remote_diagnostics"]["peak_allocated_gib"]) for r in raw),
            "peak_reserved_gib": max(float(r["remote_diagnostics"]["peak_reserved_gib"]) for r in raw),
            "metered_cost_baseline_usd": 7.66640586,
            "metered_cost_after_usd": 15.04068664,
            "observed_incremental_metered_cost_usd": 15.04068664-7.66640586,
            "cost_cap_enforced_by_provider": False,
        },
        "condition_counts": conditions,
        "contact_vs_nearmiss_metrics": polarity_counts(manifest, predictions),
        "independent_metrics": metrics,
        "combined_with_legacy_pilot_descriptive_only": combined,
        "paired_summary": paired,
        "raw_response_status_counts": dict(Counter("valid" if r.get("response_valid") is True else "invalid" for r in raw)),
        "metric_denominators": "Invalid and missing outputs remain in expected counts and coverage, but not behavioral accuracy or abstention denominators.",
        "factor_analysis": factors,
        "pair_physical_features_and_realized_speeds": physical_features,
        "limitations": ["19 new pairs from one deterministic synthetic construction", "automated checks do not establish human answerability or rule out all visual shortcuts", "E2/E3 are independent calls; transition counts are not sequential belief revision", "small pair-level subgroups are descriptive and exploratory"],
    }
    (out / "expanded_primary_results.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")
    write_csv(out / "condition_counts.csv", [{"condition": k, **v} for k, v in conditions.items()])
    write_csv(out / "pair_results.csv", pair_rows)
    write_csv(out / "e2_e3_transitions_by_history.csv", transitions)
    write_csv(out / "physical_factor_results.csv", factors)
    write_csv(out / "pair_physical_features_and_speeds.csv", physical_features)
    write_csv(out / "sample_diagnostics.csv", diagnostics)
    write_csv(out / "raw_responses_index.csv", [{k:r.get(k) for k in ("request_id","pair_id","history_id","condition","answer","response_valid","error","raw_output","elapsed_wall_seconds")} for r in raw])
    print(json.dumps({"output_directory": str(out), "conditions": conditions,
                      "paired_summary": paired,
                      "raw_response_status_counts": payload["raw_response_status_counts"],
                      "cost_increment_usd": payload["execution"]["observed_incremental_metered_cost_usd"]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
