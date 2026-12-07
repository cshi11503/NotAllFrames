"""Reproducible descriptive summary of the completed 24-request v2 pilot."""
from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PILOT = ROOT / "outputs/method_development/geometry_guided_v2/pilot_v2"
RUN = PILOT / "formal_resume_01_2026-12-06"


def _numbers(rows: list[dict], field: str, nested: bool = True) -> list[float]:
    values = []
    for row in rows:
        source = row.get("diagnostics", {}) if nested else row
        value = source.get(field)
        if isinstance(value, (int, float)):
            values.append(float(value))
    return values


def summarize() -> dict:
    manifest_path = PILOT / "pilot_manifest_v2.json"
    manifest = json.loads(manifest_path.read_text())
    responses = [json.loads(line) for line in (RUN / "responses.jsonl").read_text().splitlines() if line.strip()]
    scoring = json.loads((RUN / "scoring.json").read_text())
    completion = json.loads((RUN / "completion.json").read_text())
    if len(responses) != 24 or len({r["request_id"] for r in responses}) != 24:
        raise ValueError("expected exactly 24 unique response records")
    expected_ids = {r["request_id"] for r in manifest["requests"]}
    if {r["request_id"] for r in responses} != expected_ids:
        raise ValueError("response IDs differ from frozen manifest")
    by_condition = {}
    cap_failures = []
    total_generated = 0
    total_input = 0
    total_visual = 0
    max_allocated, max_reserved = 0.0, 0.0
    for condition in ("visual_only", "geometry_only", "geometry_augmented"):
        rows = [r for r in responses if r.get("condition_local_only") == condition]
        metric = scoring["conditions"][condition]
        ds = [r.get("diagnostics", {}) for r in rows]
        generated = _numbers(rows, "generated_token_count")
        inputs = _numbers(rows, "input_token_count")
        visual = _numbers(rows, "visual_token_count")
        generation_times = _numbers(rows, "generation_seconds")
        client_times = _numbers(rows, "client_elapsed_seconds", nested=False)
        allocated = _numbers(rows, "peak_allocated_gib")
        reserved = _numbers(rows, "peak_reserved_gib")
        total_generated += sum(generated)
        total_input += sum(inputs)
        total_visual += sum(visual)
        if allocated:
            max_allocated = max(max_allocated, max(allocated))
        if reserved:
            max_reserved = max(max_reserved, max(reserved))
        for row in rows:
            raw = row.get("raw_output", "")
            from sys import path
            if str(ROOT / "src") not in path:
                path.insert(0, str(ROOT / "src"))
            from course_engine.runner import parse_response
            parsed = parse_response(raw, "core")
            tokens = row.get("diagnostics", {}).get("generated_token_count")
            if not parsed.valid:
                cap_failures.append({"request_id": row["request_id"],
                    "condition": condition, "generated_tokens": tokens,
                    "at_output_cap": tokens == 128,
                    "raw_output_ending": raw[-160:]})
        by_condition[condition] = {
            "expected": metric["expected"], "received": metric["received"],
            "parser_valid": metric["parser_valid"],
            "invalid": metric["invalid_or_missing"],
            "response_distribution": metric["response_distribution"],
            "full_denominator_accuracy": metric["full_denominator_label_accuracy"],
            "valid_only_binary_accuracy": metric["valid_only_binary_accuracy"],
            "contact_positive_accuracy": metric["class_accuracy"]["yes"],
            "near_miss_negative_accuracy": metric["class_accuracy"]["no"],
            "pairwise_both_histories_correct": metric["ordinary_pairwise_both_histories_correct"],
            "input_token_count": {"total": int(sum(inputs)), "mean": statistics.mean(inputs) if inputs else None},
            "visual_token_count_per_visual_request": sorted(set(visual)) if visual else [],
            "generated_token_count": {"total": int(sum(generated)), "mean": statistics.mean(generated) if generated else None,
                                      "at_128_cap": sum(v == 128 for v in generated)},
            "generation_latency_seconds": {"mean": statistics.mean(generation_times) if generation_times else None,
                                           "total": sum(generation_times)},
            "client_elapsed_seconds": {"mean": statistics.mean(client_times) if client_times else None,
                                       "max": max(client_times) if client_times else None},
            "peak_allocated_gib": {"max": max(allocated) if allocated else None},
            "peak_reserved_gib": {"max": max(reserved) if reserved else None},
            "visual_dimensions": sorted({tuple(tuple(d) for d in x.get("image_dimensions", [])) for x in ds}),
        }
    offline = json.loads((PILOT / "offline_reference_baselines_v2.json").read_text())
    out = {
        "status": "completed exploratory representation comparison; not independent validation",
        "manifest_sha256": __import__("hashlib").sha256(manifest_path.read_bytes()).hexdigest(),
        "expected_requests": 24, "unique_responses": len(responses),
        "remote_successes": sum(bool(r.get("ok")) for r in responses),
        "invalid_parser_outputs": sum(v["invalid"] for v in by_condition.values()),
        "missing_responses": 0,
        "conditions": by_condition,
        "matched_transitions": scoring["matched_history_transitions"],
        "strict_PIS": "not evaluated: condition-specific answerability not established",
        "unsupported_answer_rates": "not evaluated: condition-specific answerability not established",
        "physical_certification": "not evaluated",
        "generation_tokens_total": total_generated,
        "text_input_tokens_total": total_input,
        "visual_tokens_total": total_visual,
        "overall_peak_allocated_gib": max_allocated,
        "overall_allocator_reserved_high_water_gib": max_reserved,
        "allocator_memory_note": "Per-request peak-reserved counters can retain memory from earlier requests in the same worker; report the overall high-water mark, not condition-separated reserved memory as an isolated comparison.",
        "invalid_output_diagnostics": cap_failures,
        "generation_termination_reason": "not recorded by the frozen adapter; several malformed JSON outputs ended exactly at max_new_tokens=128",
        "offline_geometry_classifier": offline["rgb_minimum_distance_rule"],
        "constant_no_baseline": offline["constant_no"],
        "completion": completion,
        "human_validation": "no independent human validation; legacy human-review NO-PASS preserved",
        "prior_exposure": "all four v2 pairs were previously examined; exploratory development pilot only",
        "claim_limit": "Descriptive full-history labels only. No answerability, evidence-sufficiency, unsupported-answer, correct-abstention, PIS, or physical-certification inference.",
    }
    (RUN / "final_execution_analysis.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(summarize(), indent=2))
