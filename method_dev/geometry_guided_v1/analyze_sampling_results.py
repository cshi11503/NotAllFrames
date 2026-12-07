"""Reproduce descriptive comparisons from the frozen six-strategy CSV."""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs/method_development/geometry_guided_v1"
METHODS = ("uniform", "seeded_random", "motion", "minimum_distance", "geometry_guided", "oracle_event_aware")


def analyze(rows: list[dict[str, str]]) -> dict:
    rows = [r for r in rows if r["pair_stage"] == "B_expansion"]
    by_method: dict[str, list[dict[str, str]]] = defaultdict(list)
    pairs: dict[tuple[str, str], dict[str, dict[str, str]]] = defaultdict(dict)
    for row in rows:
        by_method[row["method"]].append(row)
        pairs[(row["pair_id"], row["method"])][row["label"]] = row
    summary = {}
    for method in METHODS:
        group = by_method[method]
        contact = [r for r in group if r["label"] == "yes"]
        near = [r for r in group if r["label"] == "no"]
        complete_pairs = [p for (p, m), labels in pairs.items()
                          if m == method and set(labels) == {"yes", "no"}]
        discriminative = 0
        for pair_id in complete_pairs:
            pos, neg = pairs[(pair_id, method)]["yes"], pairs[(pair_id, method)]["no"]
            pos_gap = float(pos["minimum_selected_rgb_surface_gap_px"])
            neg_gap = float(neg["minimum_selected_rgb_surface_gap_px"])
            if pos_gap <= 8.0 and neg_gap > 8.0:
                discriminative += 1
        summary[method] = {
            "histories": len(group), "pairs": len(complete_pairs),
            "contact_frame_coverage_mean_contact": mean(contact, "contact_frame_coverage_fraction"),
            "near_miss_closest_approach_within_2_frames": sum(bool_value(r["closest_approach_within_2_frames"]) for r in near),
            "near_miss_histories": len(near),
            "event_window_coverage": sum(bool_value(r["event_window_coverage"]) for r in group),
            "approach_coverage_contact": sum(bool_value(r["approach_coverage"]) for r in contact),
            "departure_coverage_contact": sum(bool_value(r["departure_coverage"]) for r in contact),
            "approach_coverage_near_miss": sum(bool_value(r["approach_coverage"]) for r in near),
            "departure_coverage_near_miss": sum(bool_value(r["departure_coverage"]) for r in near),
            "temporal_redundant_pairs_mean_contact": mean(contact, "temporal_redundant_pairs_within_3_frames"),
            "temporal_redundant_pairs_mean_near_miss": mean(near, "temporal_redundant_pairs_within_3_frames"),
            "mean_one_second_bins_contact": mean_bins(contact),
            "mean_one_second_bins_near_miss": mean_bins(near),
            "mean_selected_spacing_frames": mean(group, "mean_selected_spacing_frames"),
            "paired_discriminative_evidence_coverage": discriminative,
            "mean_selector_runtime_ms": 1000 * mean(group, "selector_runtime_s"),
            "mean_full_rgb_preprocessing_s": mean(group, "rgb_full_clip_preprocessing_s"),
            "geometry_classifier_correct_contact": sum(r["geometry_only_prediction_tolerance_8px"] == "yes" for r in contact),
            "geometry_classifier_correct_near_miss": sum(r["geometry_only_prediction_tolerance_8px"] == "no" for r in near),
        }
    return {"slice": "P005-P019; 15 pairs / 30 histories; previously exposed, descriptive only",
            "definitions": {
                "paired_discriminative_evidence_coverage": "Pair counts only if selected RGB-estimated min gap is <=8 px on the contact clip and >8 px on its matched near-miss clip; tolerance baseline, not certification.",
                "temporal_diversity": "Reported as number of selected-frame pairs no more than 3 frames apart; lower means less local redundancy, not automatically better coverage.",
                "preprocessing": "Full 180-frame RGB tracker runtime plus selector time; timing from frozen offline CSV, machine-specific.",
            }, "methods": summary}


def mean(rows: list[dict[str, str]], key: str) -> float | None:
    values = [float(r[key]) for r in rows if r.get(key) not in (None, "")]
    return sum(values) / len(values) if values else None


def mean_bins(rows: list[dict[str, str]]) -> float | None:
    values = [len({int(i) // 30 for i in r["selected_indices"].split()}) for r in rows]
    return sum(values) / len(values) if values else None


def bool_value(value: str) -> bool:
    return value.strip().lower() == "true"


def main() -> None:
    rows = list(csv.DictReader((OUT / "frame_selection_by_history.csv").open()))
    result = analyze(rows)
    (OUT / "six_strategy_reanalysis.json").write_text(json.dumps(result, indent=2) + "\n")
    lines = ["# Six-strategy offline reanalysis", "", result["slice"], "",
             "| Strategy | Contact coverage | Near miss closest ±2 | Approach/departure (contact; near-miss) | ≤3-frame redundant pairs (contact; near-miss) | Distinct 1s bins (contact; near-miss) | Mean spacing | Paired discriminative pairs | Selector ms | Full preprocessing s |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for method, v in result["methods"].items():
        lines.append(f"| {method} | {100*v['contact_frame_coverage_mean_contact']:.1f}% | {v['near_miss_closest_approach_within_2_frames']}/{v['near_miss_histories']} | {v['approach_coverage_contact']}/{v['pairs']}; {v['departure_coverage_contact']}/{v['pairs']} · {v['approach_coverage_near_miss']}/{v['pairs']}; {v['departure_coverage_near_miss']}/{v['pairs']} | {v['temporal_redundant_pairs_mean_contact']:.2f}; {v['temporal_redundant_pairs_mean_near_miss']:.2f} | {v['mean_one_second_bins_contact']:.2f}; {v['mean_one_second_bins_near_miss']:.2f} | {v['mean_selected_spacing_frames']:.2f} | {v['paired_discriminative_evidence_coverage']}/{v['pairs']} | {v['mean_selector_runtime_ms']:.3f} | {v['mean_full_rgb_preprocessing_s']:.3f} |")
    lines += ["", "## Interpretation", "",
              "Geometry-guided sampling has no demonstrated advantage in pair-level discriminative evidence over the simpler strategies: the 8 px geometry baseline saturates this exposed slice. It improves contact-frame coverage over uniform/random and reduces local redundancy relative to motion/minimum-distance, while retaining approach/departure and closest-approach capture. It is dominated by minimum-distance on contact-frame coverage and is not an accuracy gain. Relative to uniform/minimum-distance, its selector overhead is negligible; the full-clip RGB tracker dominates preprocessing. The available offline evidence therefore supports a diversity/coverage trade-off, not a method superiority claim.", "",
              "No parameters were tuned here. P005–P019 were previously exposed and are not independent validation."]
    (OUT / "SIX_STRATEGY_REANALYSIS.md").write_text("\n".join(lines) + "\n")
    print("wrote six_strategy_reanalysis.json and SIX_STRATEGY_REANALYSIS.md")


if __name__ == "__main__":
    main()
