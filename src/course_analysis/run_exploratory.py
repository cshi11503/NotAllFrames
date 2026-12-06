"""Generate optional exploratory reports, separate from frozen core metrics."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from .exploratory import compute_missing_evidence_reasoning, compute_positive_negative_asymmetry
from .run_analysis import read_csv, read_jsonl, split_analysis_join


def run(predictions_path: Path, out_dir: Path, ratings_path: Path | None = None,
        mock: bool = False) -> dict:
    if mock and "mock_only" not in out_dir.parts:
        raise ValueError("Mock exploratory results must be written under a directory containing 'mock_only'.")
    rows = read_jsonl(predictions_path)
    manifest, predictions = split_analysis_join(rows)
    ratings = read_csv(ratings_path) if ratings_path else None
    outputs = {
        "data_status": "SYNTHETIC MOCK — NOT EMPIRICAL" if mock else "exploratory empirical output",
        "missing_evidence_reasoning": compute_missing_evidence_reasoning(manifest, predictions, ratings),
        "positive_negative_asymmetry": compute_positive_negative_asymmetry(manifest, predictions),
        "core_metrics_modified": False,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "exploratory_metrics.json").write_text(json.dumps(outputs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out_dir / "EXPLORATORY_ONLY.txt").write_text(
        "SYNTHETIC MOCK — NOT EMPIRICAL. Optional exploratory analyses; not part of frozen core evaluation.\n"
        if mock else "Optional exploratory analyses; not part of frozen core evaluation.\n", encoding="utf-8")
    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, required=True,
                        help="Course engine's private joined JSONL; labels are used only offline")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--human-ratings", type=Path,
                        help="Optional post-output human rating CSV for missing-evidence reasoning")
    parser.add_argument("--mock", action="store_true")
    args = parser.parse_args()
    result = run(args.predictions, args.out, args.human_ratings, args.mock)
    print(json.dumps({"data_status": result["data_status"], "core_metrics_modified": False,
                      "output_dir": str(args.out)}, indent=2))


if __name__ == "__main__":
    main()
