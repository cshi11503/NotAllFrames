import csv
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image

from src.course_analysis.diagnostics import build_diagnostics
from src.course_analysis.metrics import compute_independent_metrics, compute_sequential_metrics
from src.course_analysis.reporting import write_analysis_outputs


def fixtures():
    manifest, predictions = [], []
    truths = {"v_yes": "yes", "v_no": "no"}
    independent = {
        "v_yes": {"E0": "insufficient_evidence", "E1": "yes", "E2": "yes", "E3": "yes"},
        "v_no": {"E0": "insufficient_evidence", "E1": "insufficient_evidence", "E2": "no", "E3": "no"},
    }
    counts = {"E0": 1, "E1": 16, "E2": 16, "E3": 32}
    for video, truth in truths.items():
        for condition in ("E0", "E1", "E2", "E3"):
            manifest.append({"pair_id": "P1", "video_id": video, "condition": condition,
                             "ground_truth_answer": truth,
                             "answerability": "insufficient" if condition in {"E0", "E1"} else "sufficient",
                             "frame_count": counts[condition], "is_mock": True})
            answer = independent[video][condition]
            predictions.append({"pair_id": "P1", "video_id": video, "condition": condition, "answer": answer,
                                "raw_output": "MOCK ONLY", "response_valid": True, "mock_only": True})
    return manifest, predictions


class CourseAnalysisTests(unittest.TestCase):
    def test_unsupported_lucky_match_is_not_credited(self):
        manifest, predictions = fixtures()
        metrics = compute_independent_metrics(manifest, predictions)
        self.assertEqual(metrics["condition_metrics"]["E0"]["correct_abstention_rate_insufficient"], 1.0)
        e1 = metrics["condition_metrics"]["E1"]
        self.assertEqual(e1["correct_abstention_rate_insufficient"], 0.5)
        self.assertEqual(e1["unsupported_answer_rate_insufficient"], 0.5)
        self.assertEqual(e1["unsupported_lucky_match_n_not_credited"], 1)
        diag = build_diagnostics(manifest, predictions)
        lucky = next(r for r in diag if r["video_id"] == "v_yes" and r["condition"] == "E1")
        self.assertTrue(lucky["label_match"])
        self.assertFalse(lucky["credited_correct"])
        self.assertTrue(lucky["unsupported_lucky_match_not_credited"])
        self.assertIn("unsupported_guessing", lucky["failure_categories"])

    def test_equal_budget_paired_discrimination_and_consistency(self):
        manifest, predictions = fixtures()
        metrics = compute_independent_metrics(manifest, predictions)
        self.assertTrue(metrics["RQ2_equal_budget_E1_E2"]["frame_budget_check_passed_for_all_pairs"])
        self.assertEqual(metrics["RQ2_equal_budget_E1_E2"]["pair_weighted_discriminative_success_per_history"], 0.5)
        self.assertEqual(metrics["RQ2_equal_budget_E1_E2"]["pair_weighted_discriminative_success_both_histories"], 0.0)
        self.assertEqual(metrics["paired_history"]["paired_history_consistency_E2"], 1.0)
        self.assertEqual(metrics["paired_history"]["complete_pairs_both_E2_histories_correct"], 1.0)
        manifest[1]["frame_count"] = 8
        metrics = compute_independent_metrics(manifest, predictions)
        self.assertFalse(metrics["RQ2_equal_budget_E1_E2"]["frame_budget_check_passed_for_all_pairs"])

    def test_pis_requires_all_four_history_condition_responses(self):
        manifest, predictions = fixtures()
        # Make both low-evidence answers abstentions; sufficient answers already
        # match the simulator truth. This is the exact four-cell PIS pattern.
        for row in predictions:
            if row["condition"] == "E1":
                row["answer"] = "insufficient_evidence"
        pis = compute_independent_metrics(manifest, predictions)["RQ2_paired_identifiability_success"]
        self.assertEqual(pis["expected_pair_n"], 1)
        self.assertEqual(pis["review_answerability_eligible_pair_n"], 1)
        self.assertIn("does not indicate human-review PASS", pis["eligibility_basis"])
        self.assertEqual(pis["complete_valid_eligible_pair_n"], 1)
        self.assertEqual(pis["success_pair_n"], 1)
        self.assertEqual(pis["rate"], 1.0)

        # A single incorrect E2 response defeats strict pair success.
        next(r for r in predictions if r["video_id"] == "v_no" and r["condition"] == "E2")["answer"] = "yes"
        failed = compute_independent_metrics(manifest, predictions)["RQ2_paired_identifiability_success"]
        self.assertEqual(failed["success_pair_n"], 0)
        self.assertEqual(failed["rate"], 0.0)

        # A reviewer-ineligible E1 label is not silently counted as PIS-eligible.
        next(r for r in manifest if r["video_id"] == "v_yes" and r["condition"] == "E1")["answerability"] = "sufficient"
        ineligible = compute_independent_metrics(manifest, predictions)["RQ2_paired_identifiability_success"]
        self.assertEqual(ineligible["review_answerability_eligible_pair_n"], 0)
        self.assertIsNone(ineligible["rate"])

    def test_invalid_and_missing_are_reported_not_behaviorally_scored(self):
        manifest, predictions = fixtures()
        predictions = [r for r in predictions if not (r["video_id"] == "v_yes" and r["condition"] == "E3")]
        bad = next(r for r in predictions if r["video_id"] == "v_yes" and r["condition"] == "E1")
        bad["response_valid"] = False
        metrics = compute_independent_metrics(manifest, predictions)
        e1 = metrics["condition_metrics"]["E1"]
        self.assertEqual(e1["invalid_n"], 1)
        self.assertEqual(e1["valid_insufficient_denominator_n"], 1)
        e3 = metrics["condition_metrics"]["E3"]
        self.assertEqual(e3["missing_n"], 1)
        self.assertEqual(e3["valid_n"], 1)
        self.assertEqual(e3["coverage"], 0.5)

    def test_sequential_revisions_and_error_persistence(self):
        manifest, _ = fixtures()
        manifest = [r for r in manifest if r["condition"] in {"E1", "E2"}]
        seq = [
            {"pair_id": "P1", "video_id": "v_yes", "condition": "E1", "answer": "insufficient_evidence", "session_id": "s1", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_yes", "condition": "E2", "answer": "yes", "session_id": "s1", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_no", "condition": "E1", "answer": "yes", "session_id": "s2", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_no", "condition": "E2", "answer": "yes", "session_id": "s2", "response_valid": True},
        ]
        metrics = compute_sequential_metrics(manifest, seq)
        rates = metrics["pair_weighted_rates"]
        self.assertEqual(rates["correct_revision_rate"], 1.0)
        self.assertEqual(rates["false_revision_rate"], 0.0)
        self.assertEqual(rates["abstention_to_answer_rate"], 1.0)
        self.assertEqual(rates["error_persistence_rate"], 1.0)
        diag = build_diagnostics(manifest, seq, mode="sequential")
        e2no = next(r for r in diag if r["video_id"] == "v_no" and r["condition"] == "E2")
        self.assertIn("error_persistence", e2no["failure_categories"])
        # E1's prediction can be correct even though E1 is marked insufficient.
        # A wrong E2 in that situation is not persistence of an earlier error.
        corrected_history = [
            {"pair_id": "P1", "video_id": "v_yes", "condition": "E1", "answer": "yes", "session_id": "s1", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_yes", "condition": "E2", "answer": "no", "session_id": "s1", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_no", "condition": "E1", "answer": "insufficient_evidence", "session_id": "s2", "response_valid": True},
            {"pair_id": "P1", "video_id": "v_no", "condition": "E2", "answer": "no", "session_id": "s2", "response_valid": True},
        ]
        corrected_diag = build_diagnostics(manifest, corrected_history, mode="sequential")
        e2yes = next(r for r in corrected_diag if r["video_id"] == "v_yes" and r["condition"] == "E2")
        self.assertNotIn("error_persistence", e2yes["failure_categories"])
        self.assertIn("incorrect_reasoning_under_sufficient_evidence", e2yes["failure_categories"])

    def test_unnecessary_abstention_and_incorrect_sufficient_answer(self):
        manifest, predictions = fixtures()
        for row in predictions:
            if row["condition"] == "E2" and row["video_id"] == "v_yes":
                row["answer"] = "insufficient_evidence"
            if row["condition"] == "E2" and row["video_id"] == "v_no":
                row["answer"] = "yes"
        diagnostics = build_diagnostics(manifest, predictions)
        abstain = next(r for r in diagnostics if r["video_id"] == "v_yes" and r["condition"] == "E2")
        wrong = next(r for r in diagnostics if r["video_id"] == "v_no" and r["condition"] == "E2")
        self.assertIn("unnecessary_abstention", abstain["failure_categories"])
        self.assertIn("incorrect_reasoning_under_sufficient_evidence", wrong["failure_categories"])

    def test_mock_report_watermarks_every_output_family(self):
        manifest, predictions = fixtures()
        metrics = compute_independent_metrics(manifest, predictions)
        diag = build_diagnostics(manifest, predictions)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "mock_only" / "analysis"
            frame = Path(temp) / "frame.png"
            Image.new("RGB", (32, 32), (202, 74, 64)).save(frame)
            next(r for r in manifest if r["video_id"] == "v_yes" and r["condition"] == "E1")["frame_paths"] = [str(frame)]
            summary = write_analysis_outputs(manifest, diag, metrics, out, mock=True)
            self.assertIn("SYNTHETIC MOCK", (out / "MOCK_ONLY.txt").read_text())
            self.assertIn("SYNTHETIC MOCK", (out / "summary.md").read_text())
            self.assertIn("SYNTHETIC MOCK", json.loads((out / "metrics.json").read_text())["data_status"])
            self.assertEqual(len(summary["qualitative_case_visualizations"]), 1)
            self.assertTrue(Path(summary["qualitative_case_visualizations"][0]).is_file())
            self.assertTrue((out / "plots/paired_identifiability_success.png").is_file())
            with (out / "condition_metrics.csv").open(newline="") as f:
                self.assertIn("SYNTHETIC MOCK", next(csv.DictReader(f))["data_status"])
            with (out / "paired_history_results.csv").open(newline="") as f:
                pair_row = next(csv.DictReader(f))
            self.assertIn("PIS_success", pair_row)
            for plot in (out / "plots").glob("*.png"):
                self.assertGreater(plot.stat().st_size, 1000)


if __name__ == "__main__":
    unittest.main()
