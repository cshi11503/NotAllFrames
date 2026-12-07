#!/usr/bin/env python3
"""Offline audit and analysis for the frozen H200 sampling comparison."""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/sampling_baselines_h200_20261206"
RUN = BASE / "recovery_01"
DATA = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
MANIFEST_DIR = ROOT / "outputs/expanded_primary_h200_20261205/sampling_baselines_v1"
STRATEGY_ORDER = ["uniform", "random", "motion_based", "oracle_event_aware"]
DISPLAY = {"uniform": "Uniform", "random": "Seeded random",
           "motion_based": "Motion-based", "oracle_event_aware": "Oracle E2 (reused)"}


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_map(path: Path, key_fields: tuple[str, ...]) -> dict[tuple, dict]:
    result = {}
    for row in jsonl(path):
        key = tuple(row[k] for k in key_fields)
        if key in result:
            raise ValueError(f"Duplicate key {key} in {path}")
        result[key] = row
    return result


def load_trace(pair_dir: Path, pair_id: str, history_id: str) -> list[dict]:
    path = pair_dir / "private/simulator_trace.csv"
    with path.open(newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["pair_id"] == pair_id and r["history_id"] == history_id]
    if not rows:
        raise ValueError(f"No simulator trace for {pair_id}/{history_id}")
    return [{"t": float(r["time_seconds"]), "gap": float(r["signed_surface_gap_scene_units"]),
             "contact": r["contact"].lower() == "true"} for r in rows]


def nearest_trace(trace: list[dict], t: float) -> dict:
    row = min(trace, key=lambda x: abs(x["t"] - t))
    if abs(row["t"] - t) > 1e-5:
        raise ValueError(f"Source timestamp {t} does not align with simulator trace")
    return row


def source_eval_coverage(row: dict, private_map: dict, event_audit: dict,
                         traces: dict, full_frame_times: dict, gt: str) -> dict:
    trace = traces[(row["pair_id"], row["history_id"])]
    indices = row["frame_indices"]
    frame_index_to_time = full_frame_times[(row["pair_id"], row["history_id"])]
    chosen_times = [frame_index_to_time[i] for i in indices]
    selected_trace = [nearest_trace(trace, t) for t in chosen_times]
    event_start, event_end = event_audit["event_window_seconds"]
    selected_inside = sum(event_start <= t <= event_end for t in chosen_times)
    contact_trace = [x for x in trace if x["contact"]]
    event_trace = [x for x in trace if event_start <= x["t"] <= event_end]
    # Contact-frame coverage is measured on rendered source-frame timestamps,
    # against simulator labels for evaluation only; it is not a selector input.
    contact_source_times = [t for t in frame_index_to_time.values() if nearest_trace(trace, t)["contact"]]
    selected_contact_times = [t for t, sample in zip(chosen_times, selected_trace) if sample["contact"]]
    opportunity_source = [(i, t, nearest_trace(trace, t)) for i, t in frame_index_to_time.items()
                          if event_start <= t <= event_end]
    if not opportunity_source:
        raise ValueError("No source frames in event opportunity window")
    min_gap = min(x[2]["gap"] for x in opportunity_source)
    closest_idxs = {i for i, _, sample in opportunity_source if abs(sample["gap"] - min_gap) <= 1e-8}
    selected_closest = sorted(set(indices) & closest_idxs)
    return {
        "selected_event_window_frames": selected_inside,
        "any_event_window_frame": selected_inside > 0,
        "actual_contact_source_frame_total": len(contact_source_times),
        "selected_actual_contact_frames": len(selected_contact_times),
        "any_actual_contact_frame": bool(selected_contact_times),
        "closest_approach_source_frame_indices": sorted(closest_idxs),
        "selected_closest_approach_frames": selected_closest,
        "any_closest_approach_frame": bool(selected_closest),
        "contact_samples_in_full_simulator_trace": len(contact_trace),
        "event_window_trace_samples": len(event_trace),
        "coverage_class": "positive" if gt == "yes" else "negative",
    }


def percentile_interval(values: list[float], seed: int = 7841, n_boot: int = 20000) -> tuple[float, float]:
    # Pair-cluster bootstrap: resample 19 pair means, not 38 correlated histories.
    import random
    rng = random.Random(seed)
    n = len(values)
    samples = []
    for _ in range(n_boot):
        samples.append(mean(values[rng.randrange(n)] for _ in range(n)))
    samples.sort()
    return samples[int(0.025 * n_boot)], samples[int(0.975 * n_boot)]


def main() -> None:
    status_path = RUN / "execution_status.json"
    status = json.loads(status_path.read_text())
    if status.get("status") != "COMPLETE" or status.get("completed_new_requests") != 114:
        raise SystemExit("Sampling analysis requires 114 completed new requests")
    raw_rows = jsonl(RUN / "raw_outputs.jsonl")
    eval_rows = jsonl(RUN / "evaluation_rows.jsonl")
    oracle_rows = jsonl(RUN / "oracle_reused_e2.jsonl")
    expected_ids = {r["request_id"] for r in eval_rows}
    if len(raw_rows) != 114 or len(eval_rows) != 114 or len(expected_ids) != 114:
        raise ValueError("New-run raw/evaluation counts or IDs do not equal the 114-call design")
    if any(r.get("mock_only") for r in raw_rows):
        raise ValueError("Mock output detected in empirical run")
    if {r["request_id"] for r in raw_rows} != expected_ids:
        raise ValueError("Raw/evaluation request ID mismatch")
    attempts = jsonl(RUN / "execution_records.jsonl")
    starts = [r for r in attempts if r.get("event") == "attempt_started"]
    terminals = [r for r in attempts if r.get("event") in {"result", "result_recovered"}]
    fails = [r for r in attempts if r.get("event") == "failed"]
    if len(starts) != 114 or len(terminals) != 114 or fails:
        raise ValueError(f"Unexpected attempt journal: starts={len(starts)} terminal={len(terminals)} failed={len(fails)}")
    counts = Counter(r["strategy"] for r in eval_rows)
    if counts != Counter({"uniform": 38, "random": 38, "motion_based": 38}):
        raise ValueError(f"Unexpected method sample counts: {counts}")
    if len(oracle_rows) != 38 or any(not r.get("response_valid") for r in oracle_rows):
        raise ValueError("Oracle reuse records are incomplete or invalid")

    eval_by_id = {r["request_id"]: r for r in eval_rows}
    raw_by_id = {r["request_id"]: r for r in raw_rows}
    oracle_by_id = {r["request_id"]: r for r in oracle_rows}
    coverage_manifest = load_map(MANIFEST_DIR / "event_coverage_audit_private.jsonl", ("pair_id", "history_id", "strategy"))
    frame_maps = load_map(MANIFEST_DIR / "sampling_frame_map_private.jsonl", ("pair_id", "history_id", "strategy"))
    keys = json.loads((DATA / "private/analysis_key.json").read_text())
    gt = {}
    for row in keys:
        if row.get("condition") == "E2":
            k = (row["pair_id"], row["history_id"])
            if k in gt:
                raise ValueError(f"Duplicate hidden evaluation key {k}")
            gt[k] = row["answer"]
    # Pair directories map to IDs through the frozen supplemental validation record.
    val = json.loads((DATA / "automated_validation_report_supplemental_v2.json").read_text())
    pair_dir = {x["pair_id"]: ROOT / x["pair_directory"] for x in val["pairs"]}
    traces = {}
    full_frame_times = {}
    for pair_id in pair_dir:
        source_manifest = pair_dir[pair_id] / "private/source_frame_manifest.csv"
        with source_manifest.open(newline="", encoding="utf-8") as f:
            source_rows = list(csv.DictReader(f))
        for hid in {r["history_id"] for r in source_rows}:
            full_frame_times[(pair_id, hid)] = {int(r["source_frame_index"]): float(r["timestamp_seconds"])
                                                for r in source_rows if r["history_id"] == hid}
        trace_path = pair_dir[pair_id] / "private/simulator_trace.csv"
        with trace_path.open(newline="", encoding="utf-8") as f:
            all_rows = list(csv.DictReader(f))
        histories = {r["history_id"] for r in all_rows}
        for history_id in histories:
            rows = [r for r in all_rows if r["history_id"] == history_id]
            traces[(pair_id, history_id)] = [
                {"t": float(r["time_seconds"]), "gap": float(r["signed_surface_gap_scene_units"]),
                 "contact": r["contact"].lower() == "true"} for r in rows]

    combined: list[dict] = []
    by_strat_history: dict[tuple[str, str, str], dict] = {}
    for r in eval_rows:
        s, pid, hid = r["strategy"], r["pair_id"], r["history_id"]
        raw = raw_by_id[r["request_id"]]
        diagnostics = raw["remote_diagnostics"]
        cov = source_eval_coverage(r, frame_maps[(pid, hid, s)], coverage_manifest[(pid, hid, s)],
                                   traces, full_frame_times, r["ground_truth"])
        item = {**r, "source": "new_inference", "raw_output": raw["raw_output"],
                "generated_tokens": diagnostics.get("generated_token_count"),
                "generation_termination": diagnostics.get("generation_termination"),
                "visual_tokens": diagnostics.get("visual_token_count"),
                "input_tokens": diagnostics.get("total_input_token_count"),
                "inference_seconds": diagnostics.get("inference_seconds"),
                "peak_allocated_gib": diagnostics.get("peak_allocated_gib"),
                "peak_reserved_gib": diagnostics.get("peak_reserved_gib"), **cov}
        combined.append(item)
        by_strat_history[(s, pid, hid)] = item
    primary = {r["request_id"]: r for r in jsonl(ROOT / "outputs/expanded_primary_h200_20261205/raw_outputs.jsonl")}
    primary_e2 = {}
    for o in oracle_rows:
        source = primary[o["reused_primary_e2_request_id"]]
        diagnostics = source.get("remote_diagnostics", {})
        pid, hid = o["pair_id"], o["history_id"]
        indices = frame_maps[(pid, hid, "oracle_event_aware")]["source_frame_indices"]
        cov = source_eval_coverage({**o, "frame_indices": indices}, frame_maps[(pid, hid, "oracle_event_aware")],
                                   coverage_manifest[(pid, hid, "oracle_event_aware")], traces,
                                   full_frame_times, o["ground_truth"])
        item = {**o, "strategy": "oracle_event_aware", "source": "reused_primary_E2",
                "inference_seconds": diagnostics.get("inference_seconds"),
                "generated_tokens": diagnostics.get("generated_token_count"),
                "visual_tokens": diagnostics.get("visual_token_count"),
                "input_tokens": diagnostics.get("total_input_token_count"),
                "peak_allocated_gib": diagnostics.get("peak_allocated_gib"),
                "peak_reserved_gib": diagnostics.get("peak_reserved_gib"), **cov}
        combined.append(item)
        primary_e2[(pid, hid)] = item

    out = RUN / "analysis_v1"
    out.mkdir(parents=True, exist_ok=True)
    fields = ["request_id", "pair_id", "history_id", "strategy", "source", "ground_truth", "answer", "response_valid", "correct",
              "frame_count", "frame_indices", "selected_event_window_frames", "any_event_window_frame",
              "actual_contact_source_frame_total", "selected_actual_contact_frames", "any_actual_contact_frame",
              "closest_approach_source_frame_indices", "selected_closest_approach_frames", "any_closest_approach_frame",
              "generated_tokens", "generation_termination", "input_tokens", "visual_tokens", "inference_seconds",
              "peak_allocated_gib", "peak_reserved_gib", "raw_output"]
    with (out / "request_level_results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in combined:
            w.writerow(r)

    rows_by_strategy = defaultdict(list)
    for r in combined:
        rows_by_strategy[r["strategy"]].append(r)
    summaries = []
    pair_scores = {}
    for s in STRATEGY_ORDER:
        rows = rows_by_strategy[s]
        labels = Counter(r["ground_truth"] for r in rows)
        ans = Counter((r.get("answer") or "invalid").lower() if r.get("response_valid") else "invalid" for r in rows)
        valid = [r for r in rows if r.get("response_valid")]
        correct = sum(bool(r.get("correct")) for r in valid)
        positives = [r for r in valid if r["ground_truth"] == "yes"]
        negatives = [r for r in valid if r["ground_truth"] == "no"]
        pair_correct = []
        for pair_id in sorted({r["pair_id"] for r in rows}):
            rr = [r for r in rows if r["pair_id"] == pair_id]
            if len(rr) != 2:
                raise ValueError(f"Expected two histories per pair, got {pair_id}/{s}: {len(rr)}")
            pair_correct.append(sum(bool(x.get("correct")) for x in rr) / 2)
        pair_scores[s] = pair_correct
        event_frames = [r["selected_event_window_frames"] for r in rows]
        positive_rows = [r for r in rows if r["ground_truth"] == "yes"]
        negative_rows = [r for r in rows if r["ground_truth"] == "no"]
        inference_values = [float(r["inference_seconds"]) for r in rows if r.get("inference_seconds") is not None]
        peak_alloc = [float(r["peak_allocated_gib"]) for r in rows if r.get("peak_allocated_gib") is not None]
        peak_res = [float(r["peak_reserved_gib"]) for r in rows if r.get("peak_reserved_gib") is not None]
        summaries.append({
            "strategy": DISPLAY[s], "strategy_key": s, "histories": len(rows), "pairs": len(pair_correct),
            "new_model_calls": 0 if s == "oracle_event_aware" else len(rows),
            "valid": len(valid), "invalid": len(rows)-len(valid), "accuracy_full_denominator": correct/len(rows),
            "accuracy_valid_only": correct/len(valid) if valid else None,
            "correct": correct, "yes": ans["yes"], "no": ans["no"], "abstain": ans["insufficient_evidence"],
            "invalid_count": ans["invalid"],
            "positive_accuracy": sum(r["correct"] for r in positives)/len(positives) if positives else None,
            "negative_accuracy": sum(r["correct"] for r in negatives)/len(negatives) if negatives else None,
            "both_histories_correct_pairs": sum(x == 1.0 for x in pair_correct),
            "pair_macro_accuracy": mean(pair_correct),
            "pair_bootstrap_95_ci_low": percentile_interval(pair_correct)[0],
            "pair_bootstrap_95_ci_high": percentile_interval(pair_correct)[1],
            "any_event_window_frame_histories": sum(bool(r["any_event_window_frame"]) for r in rows),
            "mean_event_window_frames": mean(event_frames),
            "positive_histories_with_actual_contact_frame": sum(bool(r["any_actual_contact_frame"]) for r in positive_rows),
            "positive_histories_total": len(positive_rows),
            "selected_actual_contact_frames_total": sum(r["selected_actual_contact_frames"] for r in positive_rows),
            "available_contact_source_frames_total": sum(r["actual_contact_source_frame_total"] for r in positive_rows),
            "mean_selected_contact_frames_per_positive": mean(r["selected_actual_contact_frames"] for r in positive_rows),
            "negative_histories_with_closest_approach_frame": sum(bool(r["any_closest_approach_frame"]) for r in negative_rows),
            "negative_histories_total": len(negative_rows),
            "mean_inference_seconds": mean(inference_values) if inference_values else None,
            "median_inference_seconds": median(inference_values) if inference_values else None,
            "mean_peak_allocated_gib": mean(peak_alloc) if peak_alloc else None,
            "max_peak_allocated_gib": max(peak_alloc) if peak_alloc else None,
            "mean_peak_reserved_gib": mean(peak_res) if peak_res else None,
            "max_peak_reserved_gib": max(peak_res) if peak_res else None,
            "visual_tokens_per_request": sorted({r.get("visual_tokens") for r in rows if r.get("visual_tokens") is not None}),
            "input_tokens_per_request": sorted({r.get("input_tokens") for r in rows if r.get("input_tokens") is not None}),
        })
    with (out / "strategy_summary.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(summaries[0]))
        w.writeheader(); w.writerows(summaries)

    # Paired correctness transitions versus reused E2, evaluated per history and pair.
    transition_rows = []
    for s in STRATEGY_ORDER[:-1]:
        by_transition = Counter()
        pair_both = Counter()
        strategy_scores, oracle_scores = [], []
        for pair_id in sorted({r["pair_id"] for r in rows_by_strategy[s]}):
            per_pair = []
            for r in [x for x in rows_by_strategy[s] if x["pair_id"] == pair_id]:
                oracle = primary_e2[(pair_id, r["history_id"])]
                a = bool(r.get("correct")); b = bool(oracle.get("correct"))
                tr = ("correct" if b else "incorrect", "correct" if a else "incorrect")
                by_transition[f"{tr[0]}_to_{tr[1]}"] += 1
                per_pair.append((a, b))
                strategy_scores.append(int(a)); oracle_scores.append(int(b))
            pair_both["both_correct_strategy"] += sum(a and b for a,b in per_pair) == 2
            pair_both["strategy_only_both_correct"] += all(a for a,b in per_pair) and not all(b for a,b in per_pair)
            pair_both["oracle_only_both_correct"] += all(b for a,b in per_pair) and not all(a for a,b in per_pair)
        transition_rows.append({"strategy": DISPLAY[s], "history_transitions": json.dumps(dict(by_transition),sort_keys=True),
                                "pairs_both_correct_under_strategy_and_oracle": pair_both["both_correct_strategy"],
                                "strategy_only_pair_both_correct": pair_both["strategy_only_both_correct"],
                                "oracle_only_pair_both_correct": pair_both["oracle_only_both_correct"],
                                "oracle_correct_to_strategy_incorrect_histories": by_transition["correct_to_incorrect"],
                                "strategy_incorrect_to_oracle_correct_histories": by_transition["incorrect_to_correct"]})
    with (out / "paired_transitions.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(transition_rows[0])); w.writeheader(); w.writerows(transition_rows)

    pair_method_comparisons = []
    for a, b in [("uniform", "random"), ("uniform", "motion_based"), ("random", "motion_based")]:
        diffs = []
        better = worse = tie = 0
        same_prediction_histories = 0
        same_selected_histories = 0
        jaccards = []
        for pid in sorted({r["pair_id"] for r in rows_by_strategy[a]}):
            pair_diff = 0.0
            for hist in sorted(r["history_id"] for r in rows_by_strategy[a] if r["pair_id"] == pid):
                ra, rb = by_strat_history[(a, pid, hist)], by_strat_history[(b, pid, hist)]
                pair_diff += int(bool(rb["correct"])) - int(bool(ra["correct"]))
                same_prediction_histories += (ra["answer"] == rb["answer"])
                same_selected_histories += (ra["frame_indices"] == rb["frame_indices"])
                sa, sb = set(ra["frame_indices"]), set(rb["frame_indices"])
                jaccards.append(len(sa & sb) / len(sa | sb))
            diffs.append(pair_diff / 2)
            better += pair_diff > 0; worse += pair_diff < 0; tie += pair_diff == 0
        ci = percentile_interval(diffs)
        pair_method_comparisons.append({"comparison": f"{DISPLAY[b]} minus {DISPLAY[a]}",
                                        "pair_mean_accuracy_difference": mean(diffs),
                                        "pair_bootstrap_95_ci_low": ci[0], "pair_bootstrap_95_ci_high": ci[1],
                                        "pairs_better": better, "pairs_tied": tie, "pairs_worse": worse,
                                        "same_prediction_histories": same_prediction_histories,
                                        "same_selected_frame_histories": same_selected_histories,
                                        "mean_selected_frame_jaccard": mean(jaccards)})
    with (out / "pair_method_comparisons.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(pair_method_comparisons[0])); w.writeheader(); w.writerows(pair_method_comparisons)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(9.2, 3.65), constrained_layout=True)
    labels = [DISPLAY[s] for s in STRATEGY_ORDER]
    x = list(range(len(labels)))
    colors = ["#426A8C", "#E3A547", "#4B8B6B", "#81699A"]
    acc = [next(s for s in summaries if s["strategy_key"] == k)["accuracy_full_denominator"] * 100 for k in STRATEGY_ORDER]
    axes[0].bar(x, acc, color=colors, width=.68)
    axes[0].set_ylim(0, 110); axes[0].set_ylabel("Accuracy (%)")
    axes[0].set_title("VLM answers (38 histories; 19 pairs)")
    axes[0].set_xticks(x, labels, rotation=20, ha="right")
    for xx, val in zip(x, acc): axes[0].text(xx, val + 2, f"{round(val*38/100)}/38", ha="center", fontsize=8)
    cov_series = [
        ("Any event-window frame\n(all 38)", [next(s for s in summaries if s["strategy_key"] == k)["any_event_window_frame_histories"] / 38 * 100 for k in STRATEGY_ORDER], "#426A8C"),
        ("Any actual contact frame\n(19 positive histories)", [next(s for s in summaries if s["strategy_key"] == k)["positive_histories_with_actual_contact_frame"] / 19 * 100 for k in STRATEGY_ORDER], "#4B8B6B"),
        ("Closest-approach frame\n(19 negative histories)", [next(s for s in summaries if s["strategy_key"] == k)["negative_histories_with_closest_approach_frame"] / 19 * 100 for k in STRATEGY_ORDER], "#E3A547"),
    ]
    width = .23
    for j, (lab, vals, color) in enumerate(cov_series):
        positions = [xx + (j - 1) * width for xx in x]
        axes[1].bar(positions, vals, width=width, label=lab.replace("\n", " "), color=color)
        for xx, val in zip(positions, vals): axes[1].text(xx, val + 2, f"{round(val)}", ha="center", fontsize=7)
    axes[1].set_ylim(0, 115); axes[1].set_ylabel("Histories covered (%)")
    axes[1].set_title("Coverage measures (not answerability)")
    axes[1].set_xticks(x, labels, rotation=20, ha="right")
    axes[1].legend(loc="upper center", bbox_to_anchor=(.5, -.28), ncol=1, frameon=False, fontsize=7)
    fig.suptitle("Equal-budget 16-frame sampling comparison", fontsize=12, fontweight="bold")
    fig.savefig(out / "sampling_results.pdf", bbox_inches="tight")
    fig.savefig(out / "sampling_results.png", dpi=220, bbox_inches="tight")
    plt.close(fig)

    cost_events = jsonl(RUN / "cost_checkpoints.jsonl")
    billing = [r for r in cost_events if r.get("event") == "billing_snapshot"]
    progress = [r for r in cost_events if r.get("request_id")]
    initial_failed_dir = json.loads((BASE / "preflight.json").read_text())
    initial_metered = float(initial_failed_dir["workspace_metered_before_run"])
    final_billing_path = RUN / "final_billing_snapshot.json"
    final_billing_data = json.loads(final_billing_path.read_text()) if final_billing_path.is_file() else None
    final_snapshot = float(final_billing_data["metered_cost"]) if final_billing_data else (float(billing[-1]["metered_cost"]) if billing else None)
    final_status = {
        "recovery_status": status,
        "new_effective_generation_requests": 114,
        "pre_generation_failure_attempts_preserved_separately": 1,
        "oracle_e2_rows_reused": 38,
        "raw_output_sha256": sha256(RUN / "raw_outputs.jsonl"),
        "evaluation_rows_sha256": sha256(RUN / "evaluation_rows.jsonl"),
        "manifest_sha256": json.loads((RUN / "preflight.json").read_text())["manifest_audit"]["manifest_sha256"],
        "allowlist_sha256": json.loads((RUN / "preflight.json").read_text())["allowlist_sha256"],
        "workspace_metered_before_first_attempt": initial_metered,
        "workspace_metered_final_snapshot": final_snapshot,
        "observed_workspace_metered_delta_usd": final_snapshot - initial_metered if final_snapshot is not None else None,
        "final_snapshot_billed_cost_usd": final_billing_data.get("billed_cost") if final_billing_data else "not_recorded",
        "recovery_elapsed_seconds": status["total_elapsed_seconds"],
        "inference_attempt_records": len(progress),
        "billing_snapshot_count": len(billing),
        "provider_enforced_per_run_hard_cap": False,
    }
    (out / "run_audit.json").write_text(json.dumps(final_status, indent=2)+"\n")
    report = [
        "# Frozen 16-Frame Sampling Comparison — Results",
        "",
        "This is the 19-pair expanded cohort only. Oracle E2 outputs are reused from the frozen primary experiment; only Uniform, Seeded Random, and Motion-based required 114 new generations. The earlier pre-generation failure is preserved separately and is not an extra generated response.",
        "",
        "All four methods contain 38 histories (19 pairs, 19 positive and 19 negative). Per-method accuracy uses the full 38-history denominator; pair-macro accuracy gives each two-history pair equal weight. This small synthetic set supports descriptive comparisons, not broad generalization.",
        "",
        "## Results",
        "",
        "| Strategy | Correct / 38 | Valid / 38 | Yes | No | Abstain | Invalid | Positive acc. | Negative acc. | Both histories correct pairs | Any event-window frame | Mean event-window frames | Pos. with actual contact frame | Neg. with closest-approach frame | Mean infer sec | Peak allocated GiB |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        report.append(f"| {s['strategy']} | {s['correct']}/38 ({s['accuracy_full_denominator']:.1%}) | {s['valid']}/38 | {s['yes']} | {s['no']} | {s['abstain']} | {s['invalid_count']} | {s['positive_accuracy']:.1%} | {s['negative_accuracy']:.1%} | {s['both_histories_correct_pairs']}/19 | {s['any_event_window_frame_histories']}/38 | {s['mean_event_window_frames']:.2f} | {s['positive_histories_with_actual_contact_frame']}/19 ({s['selected_actual_contact_frames_total']}/{s['available_contact_source_frames_total']} frames) | {s['negative_histories_with_closest_approach_frame']}/19 | {s['mean_inference_seconds'] if s['mean_inference_seconds'] is not None else 0:.2f} | {s['max_peak_allocated_gib'] if s['max_peak_allocated_gib'] is not None else 0:.2f} |")
    report += ["", "## Pair-matched transitions relative to Oracle E2", "",
               "| Strategy | Valid-history transitions (Oracle → strategy) | Pairs both fully correct (strategy) | Strategy-only fully correct pairs | Oracle-only fully correct pairs | Oracle correct → strategy incorrect | Oracle incorrect → strategy correct |",
               "|---|---|---:|---:|---:|---:|---:|"]
    for r in transition_rows:
        report.append(f"| {r['strategy']} | `{r['history_transitions']}` | {r['pairs_both_correct_under_strategy_and_oracle']}/19 | {r['strategy_only_pair_both_correct']}/19 | {r['oracle_only_pair_both_correct']}/19 | {r['oracle_correct_to_strategy_incorrect_histories']} | {r['strategy_incorrect_to_oracle_correct_histories']} |")
    report += ["", "## Matched comparison between non-oracle methods", "",
               "| Comparison | Pair-mean accuracy difference | Pair bootstrap 95% interval | Pairs better / tied / worse | Identical model answers | Identical selected sets | Mean frame-set Jaccard |",
               "|---|---:|---:|---:|---:|---:|---:|"]
    for r in pair_method_comparisons:
        report.append(f"| {r['comparison']} | {r['pair_mean_accuracy_difference']:+.3f} | [{r['pair_bootstrap_95_ci_low']:+.3f}, {r['pair_bootstrap_95_ci_high']:+.3f}] | {r['pairs_better']}/{r['pairs_tied']}/{r['pairs_worse']} | {r['same_prediction_histories']}/38 | {r['same_selected_frame_histories']}/38 | {r['mean_selected_frame_jaccard']:.3f} |")
    report += ["", "## Interpretation guardrails", "",
               "Event-opportunity-window coverage, exact simulator contact-frame coverage, and closest-approach frame coverage are reported separately. Frame inclusion alone does not establish that a human or model can answer the question. The Oracle column is privileged and reuses prior E2 results; it is not an additional deployable method or a new inference condition. Motion sampling inspected source imagery to compute image differences; its 16-frame VLM budget does not represent only 16 source observations. The sampling comparison does not establish causal effects of event coverage because selected inputs differ in many correlated ways.",
               "",
               f"The recovery generated 114/114 validly recorded requests in {status['total_elapsed_seconds']:.1f} seconds. Workspace metering changed by ${final_status['observed_workspace_metered_delta_usd']:.2f} from the pre-attempt baseline to the final snapshot; billed amount was zero after credits. The first, pre-generation processor-check failure cost is included in that workspace delta. Metering is workspace-level and may be delayed; it is not exact per-app attribution, and no provider-enforced per-run cap was active.",
               "",
               "## Reproducibility artifacts", "",
               "- `raw_outputs.jsonl`: all 114 raw VLM outputs and per-request processor, runtime, and memory diagnostics.",
               "- `evaluation_rows.jsonl`: frozen parser answer and evaluation label join.",
               "- `oracle_reused_e2.jsonl`: 38 valid prior E2 outputs with source hashes.",
               "- `request_level_results.csv`: request results joined to simulator-only coverage evaluation.",
               "- `strategy_summary.csv`: strategy-level metrics.",
               "- `paired_transitions.csv`: history and pair-level transitions versus Oracle E2.",
               "- `pair_method_comparisons.csv`: within-pair bootstrap differences and frame-set overlap.",
               "- `sampling_results.pdf` / `.png`: reproducible strategy accuracy and coverage figure.",
               "- `run_audit.json`: completion, hashes, metering snapshots, and provenance.",
               "- Failed pre-generation attempt remains in the parent directory and is not overwritten.", ""]
    (out / "SAMPLING_COMPARISON_RESULTS.md").write_text("\n".join(report), encoding="utf-8")
    print(json.dumps({"output_dir": str(out), "summary": summaries, "paired_transitions": transition_rows,
                      "pair_method_comparisons": pair_method_comparisons,
                      "run_audit": final_status}, indent=2))


if __name__ == "__main__":
    main()
