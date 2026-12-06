import json
import tempfile
import unittest
from pathlib import Path

from src.course_analysis.exploratory import (
    compute_missing_evidence_reasoning, compute_positive_negative_asymmetry,
)
from src.course_analysis.run_exploratory import run


def data():
    manifest, predictions = [], []
    answers = {"contact": "yes", "near_miss": "no"}
    outputs = {
        "contact": {"E0": "insufficient_evidence", "E1": "yes", "E2": "yes", "E3": "yes"},
        "near_miss": {"E0": "insufficient_evidence", "E1": "insufficient_evidence", "E2": "yes", "E3": "no"},
    }
    for history, truth in answers.items():
        for condition in ("E0", "E1", "E2", "E3"):
            insuff = condition in {"E0", "E1"}
            manifest.append({"pair_id": "P1", "video_id": history, "condition": condition,
                             "ground_truth_answer": truth, "answerability": "insufficient" if insuff else "sufficient"})
            predictions.append({"pair_id": "P1", "video_id": history, "condition": condition,
                                "answer": outputs[history][condition], "response_valid": True,
                                "missing_evidence": ["brief contact interval"] if insuff else [],
                                "requested_observation": "view the interaction interval" if insuff else None})
    return manifest, predictions


class ExploratoryAnalysisTests(unittest.TestCase):
    def test_missing_evidence_completeness_is_not_semantic_accuracy(self):
        manifest, predictions = data()
        ratings = [
            {"pair_id": "P1", "video_id": "contact", "condition": "E1",
             "missing_evidence_relevance_0_to_2": "2", "request_discriminative_value_0_to_2": "1"},
        ]
        result = compute_missing_evidence_reasoning(manifest, predictions, ratings)
        self.assertFalse(result["core_metrics_modified"])
        self.assertEqual(result["expected_insufficient_E0_E1_n"], 4)
        self.assertEqual(result["missing_evidence_field_nonempty_rate"], 1.0)
        self.assertEqual(result["requested_observation_field_nonempty_rate"], 1.0)
        self.assertEqual(result["human_mean_missing_evidence_relevance_0_to_2"], 2.0)
        self.assertIn("not evidence", result["interpretation_limit"])

    def test_positive_negative_asymmetry_is_pair_stratified_descriptive(self):
        manifest, predictions = data()
        result = compute_positive_negative_asymmetry(manifest, predictions)
        self.assertFalse(result["core_metrics_modified"])
        by_key = {(r["condition"], r["answerability"]): r
                  for r in result["paired_positive_minus_negative_differences"]}
        self.assertEqual(by_key[("E1", "insufficient")]["positive_minus_negative_within_pair"], -1.0)
        self.assertEqual(by_key[("E2", "sufficient")]["positive_minus_negative_within_pair"], 1.0)
        self.assertEqual(result["strata"]["E2/sufficient/contact_positive_yes"]["positive_event_accuracy"], 1.0)
        negative = result["strata"]["E2/sufficient/near_miss_negative_no"]
        self.assertEqual(negative["negative_event_accuracy"], 0.0)
        self.assertEqual(negative["false_affirmative_rate_sufficient_negative_events"], 1.0)
        positive_ambiguous = result["strata"]["E1/insufficient/contact_positive_yes"]
        self.assertEqual(positive_ambiguous["unsupported_affirmative_rate_insufficient"], 1.0)
        self.assertIn("not population inference", result["interpretation_limit"])

    def test_exploratory_cli_keeps_outputs_separate_and_watermarked(self):
        manifest, predictions = data()
        joined = []
        for gold in manifest:
            pred = next(p for p in predictions if p["video_id"] == gold["video_id"] and p["condition"] == gold["condition"])
            joined.append({**gold, **pred, "frame_count": 16})
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            source = base / "joined.jsonl"
            source.write_text("".join(json.dumps(r) + "\n" for r in joined), encoding="utf-8")
            out = base / "mock_only" / "exploratory"
            result = run(source, out, mock=True)
            self.assertFalse(result["core_metrics_modified"])
            stored = json.loads((out / "exploratory_metrics.json").read_text())
            self.assertIn("SYNTHETIC MOCK", stored["data_status"])
            self.assertTrue((out / "EXPLORATORY_ONLY.txt").is_file())


if __name__ == "__main__":
    unittest.main()
