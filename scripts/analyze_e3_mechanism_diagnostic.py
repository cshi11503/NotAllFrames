#!/usr/bin/env python3
"""Analyze the frozen 48-request E3 mechanism diagnostic (no inference)."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "outputs/expanded_primary_h200_20261205"
STUDY = BASE / "analysis_e3_failure_mechanism"
RUN = STUDY / "diagnostic_run"
OUT = STUDY / "diagnostic_analysis"


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def write_csv(path: Path, rows, fields):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    public = json.loads((STUDY / "mechanism_diagnostic_public_manifest.json").read_text())
    private = json.loads((STUDY / "mechanism_diagnostic_private_key.json").read_text())
    new_meta = {r["request_id"]: r for r in public["requests"]}
    scoring = {r["request_id"]: r for r in private["records"]}
    new_raw = read_jsonl(RUN / "raw_outputs.jsonl")
    original_raw = read_jsonl(BASE / "raw_outputs.jsonl")
    assert len(new_raw) == 48
    assert len({r["request_id"] for r in new_raw}) == 48
    assert set(new_meta) == set(scoring)
    selected = {r["pair_id"] for r in scoring.values()}

    def norm_answer(r):
        ans = r.get("semantic_answer_from_frozen_parser")
        if ans in ("yes", "no", "insufficient_evidence"):
            return ans
        return "invalid_response"

    def raw_semantic_answer(text):
        """Sensitivity-only extraction; never replaces the frozen parser."""
        m = re.search(r"answer\s*[\"']?\s*:\s*[\"']?\s*(yes|no|insufficient evidence)\b", text, re.I)
        return m.group(1).lower().replace(" ", "_") if m else "no_explicit_answer_found"

    rows = []
    for r in new_raw:
        rid = r["request_id"]
        m, g = new_meta[rid], scoring[rid]
        d = r.get("diagnostics", {})
        answer = norm_answer(r)
        truth = g["scoring_ground_truth"]
        rows.append({
            "request_id": rid, "pair_id": g["pair_id"], "history_id": g["history_id"],
            "condition": g["diagnostic_condition"], "answer_mapping": g["answer_mapping"],
            "original_ground_truth": g["original_ground_truth"], "scoring_ground_truth": truth,
            "question": m["question"], "frames": d.get("input_frame_count"),
            "frame_count_matches_manifest": d.get("input_frame_count") == len(m["ordered_frames"]),
            "ordered_hashes_match_manifest": d.get("received_frame_sha256") == [x["source_sha256"] for x in m["ordered_frames"]],
            "source_resolution": json.dumps(d.get("source_resolutions_unique")),
            "input_ids_shape": json.dumps(d.get("input_ids_shape")),
            "input_tokens": d.get("total_input_tokens"),
            "attention_mask_shape": json.dumps(d.get("attention_mask_shape")),
            "pixel_values_shape": json.dumps(d.get("pixel_values", {}).get("shape")),
            "pixel_values_sha256": d.get("pixel_values", {}).get("sha256_dtype_shape_and_bytes"),
            "image_grid_thw": json.dumps(d.get("image_grid_thw")),
            "vision_tokens_architecture_derived": d.get("merged_visual_token_count_architecture_derived"),
            "generated_tokens": d.get("generated_token_count"),
            "termination": d.get("generation_termination"),
            "valid_parser_response": r.get("response_valid"), "answer": answer,
            "raw_text_answer_sensitivity_only": raw_semantic_answer(r.get("raw_output", "")),
            "correct": answer == truth,
            "raw_output": r.get("raw_output", ""),
            "parse_error": (r.get("parsed_response") or {}).get("parse_error"),
            "runtime_s": d.get("inference_seconds"),
            "peak_allocated_gib": d.get("peak_allocated_gib"),
            "peak_reserved_gib": d.get("peak_reserved_gib"),
            "gpu": d.get("gpu_name"), "model_revision": d.get("model_revision"),
        })

    ref_rows = []
    for r in original_raw:
        if r.get("pair_id") not in selected or r.get("condition") not in ("E2", "E3"):
            continue
        ref_rows.append({
            "request_id": r["request_id"], "pair_id": r["pair_id"], "history_id": r["history_id"],
            "condition": r["condition"], "answer": r.get("answer") or "invalid_response",
            "valid": r.get("response_valid"), "raw_output": r.get("raw_output"),
            "frames": r.get("input_frame_count"),
        })
    ref = {(r["pair_id"], r["history_id"], r["condition"]): r for r in ref_rows}
    for row in rows:
        cond = row["condition"]
        basecond = "E2" if cond.startswith("E2_") else "E3"
        key = (row["pair_id"], row["history_id"], basecond)
        rr = ref.get(key)
        row["matched_reference_condition"] = basecond
        row["matched_reference_answer"] = rr["answer"] if rr else "MISSING"
        row["matched_reference_valid"] = rr["valid"] if rr else "MISSING"
        row["matched_reference_request_id"] = rr["request_id"] if rr else "MISSING"
        row["change_vs_reference"] = (f"{rr['answer']}->{row['answer']}" if rr else "MISSING")

    fields = list(rows[0].keys())
    write_csv(OUT / "request_level_diagnostic_results.csv", rows, fields)
    write_csv(OUT / "matched_reference_responses.csv", ref_rows,
              ["request_id", "pair_id", "history_id", "condition", "answer", "valid", "frames", "raw_output"])

    bycond = defaultdict(list)
    for r in rows:
        bycond[r["condition"]].append(r)
    summary = []
    for cond, group in sorted(bycond.items()):
        valid = [r for r in group if r["valid_parser_response"]]
        summary.append({
            "condition": cond, "n": len(group), "valid_n": len(valid),
            "invalid_n": len(group)-len(valid), "yes_n": sum(r["answer"] == "yes" for r in group),
            "no_n": sum(r["answer"] == "no" for r in group),
            "abstain_n": sum(r["answer"] == "insufficient_evidence" for r in group),
            "correct_full_denominator": sum(r["correct"] for r in group),
            "correct_valid_only": sum(r["correct"] for r in valid),
            "accuracy_full": sum(r["correct"] for r in group)/len(group),
            "accuracy_valid_only": sum(r["correct"] for r in valid)/len(valid) if valid else None,
            "mean_input_tokens": sum(r["input_tokens"] or 0 for r in group)/len(group),
            "mean_generated_tokens": sum(r["generated_tokens"] or 0 for r in group)/len(group),
            "mean_runtime_s": sum(r["runtime_s"] or 0 for r in group)/len(group),
            "max_peak_allocated_gib": max(r["peak_allocated_gib"] or 0 for r in group),
        })
    write_csv(OUT / "condition_summary.csv", summary, list(summary[0].keys()))

    # Pair/history transitions relative to the condition each intervention modifies.
    trans = []
    for r in rows:
        rr = ref.get((r["pair_id"], r["history_id"], r["matched_reference_condition"]))
        if not rr:
            continue
        gt = r["scoring_ground_truth"]
        trans.append({
            "pair_id": r["pair_id"], "history_id": r["history_id"], "condition": r["condition"],
            "ground_truth_for_question": gt, "reference": rr["answer"], "intervention": r["answer"],
            "reference_correct": rr["answer"] == gt, "intervention_correct": r["correct"],
            "transition": f"{rr['answer']}->{r['answer']}",
            "reference_id": rr["request_id"], "diagnostic_id": r["request_id"],
        })
    write_csv(OUT / "matched_history_transitions.csv", trans,
              ["pair_id", "history_id", "condition", "ground_truth_for_question", "reference", "intervention", "reference_correct", "intervention_correct", "transition", "reference_id", "diagnostic_id"])

    # Pair-level directional concordance / transition counts. Four pairs, descriptive only.
    pairrows = []
    conditions = sorted(bycond)
    for pair in sorted(selected):
        for cond in conditions:
            group = [r for r in rows if r["pair_id"] == pair and r["condition"] == cond]
            if not group:
                continue
            answers = {r["answer"] for r in group}
            pairrows.append({
                "pair_id": pair, "condition": cond, "history_n": len(group),
                "both_valid": all(r["valid_parser_response"] for r in group),
                "answers_by_history": ";".join(f"{r['history_id']}={r['answer']}" for r in group),
                "correct_count": sum(r["correct"] for r in group),
                "opposing_answer_consistent": len(answers) > 1,
                "all_no": answers == {"no"}, "any_invalid": any(not r["valid_parser_response"] for r in group),
            })
    write_csv(OUT / "pair_level_transitions.csv", pairrows,
              ["pair_id", "condition", "history_n", "both_valid", "answers_by_history", "correct_count", "opposing_answer_consistent", "all_no", "any_invalid"])

    parse_types = Counter()
    raw_alt = Counter()
    for r in rows:
        raw_alt[r["raw_text_answer_sensitivity_only"]] += 1
        if not r["valid_parser_response"]:
            e = (r["parse_error"] or "unknown").lower()
            label = "unterminated_or_truncated" if any(x in e for x in ("unterminated", "expecting value", "unexpected end")) else "other_parser_invalid"
            parse_types[label] += 1
    summary_json = {
        "study_id": public["study_id"], "new_requests": len(rows), "conditions": summary,
        "parser_invalid_categories_heuristic": dict(parse_types),
        "raw_text_answer_sensitivity_only_all_48": dict(raw_alt),
        "raw_text_answer_sensitivity_only_invalid_13": dict(Counter(r["raw_text_answer_sensitivity_only"] for r in rows if not r["valid_parser_response"])),
        "all_frame_counts_match_manifest": all(r["frame_count_matches_manifest"] for r in rows),
        "all_ordered_hashes_match_manifest": all(r["ordered_hashes_match_manifest"] for r in rows),
        "all_outputs_use_frozen_parser_validity": True,
        "references_reused_not_rerun": len(ref_rows),
        "selected_pairs": sorted(selected),
        "interpretive_limit": "Four parameter-selected pairs; exploratory diagnostic only, not definitive causal identification or independent scenario generalization.",
    }
    (OUT / "diagnostic_summary.json").write_text(json.dumps(summary_json, indent=2)+"\n")
    print(json.dumps(summary_json, indent=2))


if __name__ == "__main__":
    main()
