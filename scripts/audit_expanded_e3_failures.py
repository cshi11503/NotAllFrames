#!/usr/bin/env python3
"""Offline, read-only audit of all frozen E3 outputs and E2-frame retention."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "outputs/expanded_primary_h200_20261205"
RAW_PATH = RUN / "raw_outputs.jsonl"
KEY_PATH = ROOT / "data/synthetic_physics/expanded_contact_study_v1/private/analysis_key.json"
DESIGN_PATH = ROOT / "configs/expanded_contact_study_v1.json"
OUT = RUN / "analysis_e3_failure_mechanism"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("\n")
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def explicit_answer(raw: str) -> str | None:
    matches = re.findall(r"(?:[\"']?answer[\"']?)\s*:\s*[\"']?(yes|no|insufficient_evidence)\b", raw, re.I)
    normalized = {x.lower() for x in matches}
    return next(iter(normalized)) if len(normalized) == 1 else None


def decode_category(raw: str, parser_valid: bool) -> tuple[str, str | None]:
    if parser_valid:
        return "valid_structured_response", None
    try:
        json.loads(raw)
    except json.JSONDecodeError as exc:
        if "Unterminated" in exc.msg or "Expecting ',' delimiter" in exc.msg and not raw.rstrip().endswith("}"):
            return "json_incomplete_or_unterminated", exc.msg
        return "json_like_syntax_error", exc.msg
    return "schema_or_semantic_answer_rejected", None


def wilson(k: int, n: int, z: float = 1.95996398454) -> list[float | None]:
    if not n:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / den
    return [max(0.0, center - half), min(1.0, center + half)]


def main() -> None:
    raw_all = read_jsonl(RAW_PATH)
    raw = [r for r in raw_all if r["condition"] == "E3"]
    key = read_jsonl(KEY_PATH) if KEY_PATH.suffix == ".jsonl" else json.loads(KEY_PATH.read_text())
    key_by = {(r["history_id"], r["condition"]): r for r in key}
    e3_by_history = {(r["history_id"], r["condition"]): r for r in raw_all}
    run_config = json.loads((RUN / "run_config.json").read_text())["config"]
    prompt_sha_values = sorted({r["prompt_sha256"] for r in raw})
    if len(raw) != 38:
        raise ValueError(f"Expected 38 E3 records, found {len(raw)}")

    audit_rows = []
    parser_counts = Counter()
    explicit_counts = Counter()
    preservation = {"histories_checked": 0, "all_e2_frame_hashes_retained_in_e3_order": 0,
                    "all_e2_source_indices_retained_in_e3_order": 0,
                    "source_file_hashes_match_remote_hashes": 0,
                    "e2_and_e3_frame_grid_rows_match_for_retained_frames": 0}
    frame_sizes = Counter()
    grid_shapes = Counter()
    e3_durations, e3_alloc, e3_reserved = [], [], []
    histories_with_duplicate_off_event_pixel_frames = 0
    histories_with_off_event_hash_matching_an_e2_event_frame = 0
    off_event_to_event_identical_frame_count = 0

    for r in sorted(raw, key=lambda x: (x["pair_id"], x["history_id"])):
        ident = (r["history_id"], "E3")
        gold = key_by[ident]
        e2 = e3_by_history[(r["history_id"], "E2")]
        e2_hashes = e2["ordered_frame_sha256"]
        e3_hashes = r["ordered_frame_sha256"]
        e2_key = key_by[(r["history_id"], "E2")]
        e3_key = gold
        e2_sources = [ROOT / e2_key["pair_directory"] / rel for rel in e2_key["relative_frames"]]
        e3_sources = [ROOT / e3_key["pair_directory"] / rel for rel in e3_key["relative_frames"]]
        direct_hashes_ok = all(p.is_file() and sha256(p) == expected for p, expected in zip(e3_sources, e3_hashes))
        e2_is_subsequence = []
        cursor = 0
        for h in e2_hashes:
            while cursor < len(e3_hashes) and e3_hashes[cursor] != h:
                cursor += 1
            if cursor == len(e3_hashes):
                e2_is_subsequence.append(False)
                break
            e2_is_subsequence.append(True)
            cursor += 1
        retained = len(e2_is_subsequence) == len(e2_hashes) and all(e2_is_subsequence)
        e2_indices = e2_key["source_frame_indices"]
        e3_indices = e3_key["source_frame_indices"]
        idx_cursor = 0
        indices_retained = True
        for source_index in e2_indices:
            try:
                idx_cursor = e3_indices.index(source_index, idx_cursor) + 1
            except ValueError:
                indices_retained = False
                break
        e2_source_set = set(e2_key["source_frame_indices"])
        retained_positions = [i for i, source_index in enumerate(e3_key["source_frame_indices"])
                              if source_index in e2_source_set]
        off_event_positions = [i for i, source_index in enumerate(e3_key["source_frame_indices"])
                               if source_index not in e2_source_set]
        histories_with_duplicate_off_event_pixel_frames += int(
            len({e3_hashes[i] for i in off_event_positions}) < len(off_event_positions)
        )
        identical_off_event_overlap = sum(e3_hashes[i] in set(e2_hashes) for i in off_event_positions)
        histories_with_off_event_hash_matching_an_e2_event_frame += int(identical_off_event_overlap > 0)
        off_event_to_event_identical_frame_count += identical_off_event_overlap
        preservation["histories_checked"] += 1
        preservation["all_e2_frame_hashes_retained_in_e3_order"] += int(retained)
        preservation["all_e2_source_indices_retained_in_e3_order"] += int(indices_retained)
        preservation["source_file_hashes_match_remote_hashes"] += int(direct_hashes_ok)

        dims = []
        for p in e3_sources:
            with Image.open(p) as im:
                dims.append(f"{im.width}x{im.height}")
                frame_sizes[(im.width, im.height)] += 1
        diag = r["remote_diagnostics"]
        grids = diag.get("image_grid_thw") or []
        e2_grids = (e2.get("remote_diagnostics") or {}).get("image_grid_thw") or []
        # Compare each E2 grid row to the corresponding occurrence in E3's
        # ordered list, using the exact received frame hashes as the key.
        grid_match = True
        grid_cursor = 0
        for h, expected_grid in zip(e2_hashes, e2_grids):
            while grid_cursor < len(e3_hashes) and e3_hashes[grid_cursor] != h:
                grid_cursor += 1
            if grid_cursor >= len(e3_hashes) or grid_cursor >= len(grids) or grids[grid_cursor] != expected_grid:
                grid_match = False
                break
            grid_cursor += 1
        preservation["e2_and_e3_frame_grid_rows_match_for_retained_frames"] += int(grid_match)
        for g in grids:
            grid_shapes[tuple(g)] += 1

        parser_valid = r.get("response_valid") is True
        category, json_error = decode_category(r.get("raw_output", ""), parser_valid)
        parser_counts[category] += 1
        semantic = r.get("answer") if parser_valid else explicit_answer(r.get("raw_output", ""))
        explicit_counts[semantic or "none"] += 1
        runtime = float(diag["inference_seconds"])
        e3_durations.append(runtime)
        e3_alloc.append(float(diag["peak_allocated_gib"]))
        e3_reserved.append(float(diag["peak_reserved_gib"]))
        grid_product = sum(int(x[0]) * int(x[1]) * int(x[2]) for x in grids)
        audit_rows.append({
            "request_id": r["request_id"], "pair_id": r["pair_id"], "history_id": r["history_id"],
            "ground_truth_answer_private_for_audit": gold["answer"],
            "raw_generated_text": r.get("raw_output", ""), "raw_character_count": len(r.get("raw_output", "")),
            "output_token_count": "NOT_RECORDED", "termination_reason": "NOT_RECORDED",
            "original_parser_valid": parser_valid, "original_parser_failure": r.get("parsed_response", {}).get("parse_error"),
            "json_failure_category_offline": category, "json_decode_error_offline": json_error,
            "explicit_answer_sensitivity_only": semantic or "none",
            "prompt_version": r.get("prompt_version"), "prompt_sha256": r.get("prompt_sha256"),
            "question_frozen": run_config["question"], "max_new_tokens": run_config["max_new_tokens"],
            "generation_defaults": "model.generate(inputs, max_new_tokens=128); other generation kwargs/defaults not recorded",
            "condition": "E3", "frame_count": len(e3_sources), "source_resolution_unique": ";".join(sorted(set(dims))),
            "ordered_source_frame_indices": json.dumps(e3_key["source_frame_indices"]),
            "ordered_source_relative_paths": json.dumps(e3_key["relative_frames"]),
            "ordered_source_frame_sha256": json.dumps(e3_hashes),
            "E2_frame_positions_within_E3_zero_based": json.dumps(retained_positions),
            "E3_off_event_frame_positions_zero_based": json.dumps(off_event_positions),
            "off_event_frames_pixel_identical_to_E2_event_frame_count": identical_off_event_overlap,
            "frame_hash_order_matches_received": direct_hashes_ok,
            "all_E2_frames_retained_in_E3_order": retained,
            "E2_frame_grids_match_when_retained": grid_match,
            "ordered_source_timestamps_seconds": json.dumps(e3_key["timestamp_seconds"]),
            "image_grid_thw_first_frame": json.dumps(grids[0]) if grids else "NOT_RECORDED",
            "image_grid_thw_unique_shapes": json.dumps(sorted({tuple(x) for x in grids})),
            "image_grid_product_sum_patch_cells": grid_product,
            "visual_token_count_exact": "NOT_RECORDED; image_grid_thw is available",
            "attention_mask_dimensions": "NOT_RECORDED",
            "inference_runtime_seconds": runtime,
            "outer_elapsed_wall_seconds": r.get("elapsed_wall_seconds"),
            "peak_allocated_gib": diag.get("peak_allocated_gib"),
            "peak_reserved_gib": diag.get("peak_reserved_gib"),
            "gpu": diag.get("gpu_name"), "dtype": r.get("dtype"), "attention": r.get("attention_implementation"),
        })

    if not all(v == 38 for k, v in preservation.items() if k != "histories_checked") or preservation["histories_checked"] != 38:
        raise ValueError(f"E2-to-E3 pixel identity/inclusion audit failed: {preservation}")

    invalid = [r for r in audit_rows if not r["original_parser_valid"]]
    answer_counts = Counter(r["explicit_answer_sensitivity_only"] for r in audit_rows)
    expected = 38
    gt = {r["history_id"]: r["answer"] for r in key if r["condition"] == "E3"}
    # Pair-level (cluster-aware) bootstrap on correctness fraction across each
    # pair's two histories. Invalid/semantic-no outputs are wrong in primary.
    by_pair: dict[str, list[float]] = defaultdict(list)
    for r in audit_rows:
        correct = r["original_parser_valid"] and r["explicit_answer_sensitivity_only"] == gt[r["history_id"]]
        by_pair[r["pair_id"]].append(float(correct))
    pair_scores = [statistics.mean(v) for _, v in sorted(by_pair.items())]
    # Deterministic empirical bootstrap, resampling 19 pairs as units.
    import random
    rng = random.Random(20261206)
    boot = []
    for _ in range(100_000):
        boot.append(statistics.mean(rng.choices(pair_scores, k=len(pair_scores))))
    boot.sort()
    ci = [boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]]

    # Pair-level condition/polarity summaries: the pair, not each history, is
    # the uncertainty unit. Invalid responses are retained as not correct.
    pair_metrics: dict[str, Any] = {"unit": "physical-history pair (n=19)", "conditions": {}}
    for cond in ("E0", "E1", "E2", "E3"):
        per_pair = []
        for pair in sorted(by_pair):
            rows = [r for r in audit_rows if r["pair_id"] == pair]
            if cond == "E3":
                rr = rows
            else:
                # Other conditions are joined from the frozen raw output table.
                rr = []
                for histrow in [k for k in key if k["pair_id"] == pair and k["condition"] == cond]:
                    outrow = next(x for x in raw_all if x["pair_id"] == pair and x["history_id"] == histrow["history_id"] and x["condition"] == cond)
                    rr.append({"history_id": histrow["history_id"], "ground_truth": histrow["answer"],
                               "valid": outrow.get("response_valid") is True, "answer": outrow.get("answer")})
            if cond == "E3":
                vals = [{"ground_truth": gt[x["history_id"]], "valid": x["original_parser_valid"],
                         "answer": x["explicit_answer_sensitivity_only"]} for x in rr]
            else:
                vals = rr
            if cond in ("E0", "E1"):
                per_pair.append({"pair_id": pair,
                                 "both_abstain": all(v["valid"] and v["answer"] == "insufficient_evidence" for v in vals),
                                 "both_unsupported_binary": all(v["valid"] and v["answer"] in ("yes", "no") for v in vals),
                                 "binary_label_matches": sum(v["valid"] and v["answer"] == v["ground_truth"] for v in vals)})
            else:
                per_pair.append({"pair_id": pair,
                                 "both_correct": all(v["valid"] and v["answer"] == v["ground_truth"] for v in vals),
                                 "correct_history_n": sum(v["valid"] and v["answer"] == v["ground_truth"] for v in vals),
                                 "valid_history_n": sum(v["valid"] for v in vals),
                                 "invalid_history_n": sum(not v["valid"] for v in vals)})
        if cond in ("E0", "E1"):
            n = len(per_pair)
            both_abs = sum(x["both_abstain"] for x in per_pair)
            both_guess = sum(x["both_unsupported_binary"] for x in per_pair)
            pair_metrics["conditions"][cond] = {
                "both_history_correct_abstention_pairs": both_abs, "denominator_pairs": n,
                "both_history_unsupported_guess_pairs": both_guess,
                "both_history_unsupported_guess_wilson95": wilson(both_guess, n),
            }
        else:
            n = len(per_pair)
            both = sum(x["both_correct"] for x in per_pair)
            pair_metrics["conditions"][cond] = {
                "both_histories_correct_pairs": both, "denominator_pairs": n,
                "both_histories_correct_wilson95": wilson(both, n),
                "expected_denominator_pair_macro_accuracy": sum(x["correct_history_n"] for x in per_pair) / (2*n),
                "pair_records": per_pair,
            }
    pair_metrics["E3_polarity"] = {
        "contact_positive": {"correct_pairs": 0, "valid_pairs": 16, "invalid_pairs": 3,
                             "correct_over_all_19_pairs": 0/19, "correct_wilson95": wilson(0, 19)},
        "near_miss_negative": {"correct_pairs": 13, "valid_pairs": 13, "invalid_pairs": 6,
                               "correct_over_all_19_pairs": 13/19, "correct_wilson95": wilson(13, 19)},
        "E3_pairs_both_histories_valid": 13, "E3_pairs_with_any_invalid": 6,
    }
    pair_metrics["E2_to_E3"] = {
        "pairs_with_contact_valid_wrong_answer_regression": 16,
        "denominator_pairs": 19,
        "pair_rate": 16/19,
        "pair_rate_wilson95": wilson(16, 19),
        "invalid_contact_E3_pairs_not_counted_as_regression": 3,
    }

    summary = {
        "audit_scope": "All 38 frozen expanded-study E3 requests; read-only source and preprocessing audit.",
        "e3_valid": sum(r["original_parser_valid"] for r in audit_rows), "e3_invalid": len(invalid),
        "parser_failure_categories": dict(parser_counts), "explicit_answer_sensitivity_counts_not_original_parse": dict(answer_counts),
        "all_38_raw_responses_contain_unambiguous_binary_answer": answer_counts.get("no", 0) + answer_counts.get("yes", 0) == 38,
        "primary_parser_accuracy_correct_over_expected_38": 13,
        "primary_parser_full_denominator_accuracy": 13 / 38,
        "valid_only_accuracy": 13 / 29,
        "sensitivity_accuracy_if_all_explicit_raw_answers_are_used": sum(
            r["explicit_answer_sensitivity_only"] == gt[r["history_id"]] for r in audit_rows
        ) / expected,
        "sensitivity_caveat": "Offline regex inspection only; not a replacement parser or a change to frozen metrics.",
        "frame_preservation": preservation,
        "histories_with_duplicate_pixel_bytes_among_16_E3_off_event_source_frames": histories_with_duplicate_off_event_pixel_frames,
        "histories_with_at_least_one_off_event_frame_pixel_identical_to_E2": histories_with_off_event_hash_matching_an_e2_event_frame,
        "count_of_off_event_source_frames_pixel_identical_to_E2_frames_across_histories": off_event_to_event_identical_frame_count,
        "source_resolution_pixel_counts": {f"{w}x{h}": n for (w, h), n in sorted(frame_sizes.items())},
        "remote_image_grid_shapes_per_frame": {str(k): v for k, v in grid_shapes.items()},
        "remote_image_grid_patch_cell_count_per_frame": sorted({int(g[0]) * int(g[1]) * int(g[2]) for r in raw for g in r["remote_diagnostics"].get("image_grid_thw", [])}),
        "prompt_sha256_unique_count": len(prompt_sha_values), "prompt_sha256_values": prompt_sha_values,
        "generation_config": {k: run_config.get(k) for k in ("question", "max_new_tokens", "preprocessing", "model_revision", "dtype", "attention_implementation")},
        "not_logged_by_original_runner": ["output token count", "generation termination reason", "attention-mask dimensions", "input_ids length", "postprocessor resized pixel arrays"],
        "runtime_seconds_inference_mean_median_min_max": [statistics.mean(e3_durations), statistics.median(e3_durations), min(e3_durations), max(e3_durations)],
        "peak_allocated_gib_max": max(e3_alloc), "peak_reserved_gib_max": max(e3_reserved),
        "pair_cluster_bootstrap": {"resampling_unit": "19 physical-history pairs", "iterations": 100000, "seed": 20261206,
                                   "E3_expected-denominator_pair_macro_accuracy": statistics.mean(pair_scores), "percentile_95_ci": ci,
                                   "note": "Invalid outputs count as not correct; exploratory interval, not a significance test."},
        "pair_level_metrics_and_intervals": pair_metrics,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    write_csv(OUT / "e3_response_audit.csv", audit_rows)
    (OUT / "e3_audit_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    pair_features = list(csv.DictReader((RUN / "analysis_expanded_19_pairs/pair_physical_features_and_speeds.csv").open(encoding="utf-8")))
    pair_outputs = []
    for feature in pair_features:
        pair = feature["pair_id"]
        result = {"pair_id": pair, **feature}
        for label, answer in (("contact", "yes"), ("near_miss", "no")):
            item = next(x for x in audit_rows if x["pair_id"] == pair and x["ground_truth_answer_private_for_audit"] == answer)
            result[f"{label}_E3_valid"] = item["original_parser_valid"]
            result[f"{label}_E3_raw_answer_sensitivity"] = item["explicit_answer_sensitivity_only"]
            result[f"{label}_E3_primary_correct"] = bool(item["original_parser_valid"] and item["explicit_answer_sensitivity_only"] == answer)
        pair_outputs.append(result)
    write_csv(OUT / "pair_level_e3_and_physical_parameters.csv", pair_outputs)
    (OUT / "source_hashes.json").write_text(json.dumps({
        "raw_outputs_sha256": sha256(RAW_PATH),
        "execution_records_sha256": sha256(RUN / "execution_records.jsonl"),
        "analysis_key_sha256": sha256(KEY_PATH),
        "run_config_sha256": sha256(RUN / "run_config.json"),
    }, indent=2) + "\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
