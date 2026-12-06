"""Offline tests: no weights, GPUs, network, or hosted calls."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from inference import make_prompt, make_recovery_prompt, parse_response
from evaluate import compute_metrics, compute_revision_metrics
from make_model_inputs import build_requests
from prepare_conditions import expand, validate_pair_annotations
from prepare_e3_candidates import evidence_preserving_indices
from sampling import random_indices, uniform_indices
from validate_e3_reviews import approve_candidates


class PilotOfflineTests(unittest.TestCase):
    def test_sampling_is_ordered_and_reproducible(self):
        self.assertEqual(uniform_indices(10, 4), [0, 3, 6, 9])
        self.assertEqual(random_indices(10, 4, 7), random_indices(10, 4, 7))
        self.assertEqual(random_indices(10, 4, 7), sorted(random_indices(10, 4, 7)))

    def test_response_schema_and_prompt(self):
        response = parse_response(json.dumps({
            "answer": "insufficient_evidence", "confidence": 0.8,
            "observed_evidence": ["object visible on table"],
            "missing_evidence": ["whether it left the surface"],
            "requested_observation": "view during the middle of the clip"
        }))
        self.assertEqual(response.answer, "insufficient_evidence")
        prompt = make_prompt("Was the object lifted?")
        self.assertNotIn("critical interval", prompt.lower())
        self.assertNotIn("ground truth", prompt.lower())
        recovery = make_recovery_prompt("Was the object lifted?")
        self.assertIn("all observations in this conversation", recovery)
        self.assertNotIn("critical interval", recovery.lower())

    def test_condition_expansion_requires_review_and_equal_budget(self):
        row = {
            "pair_id": "L01", "video_id": "vA", "ground_truth_answer": "yes", "source_video_path": "vA.mp4",
            "source_video_sha256": "abc", "frame_count": "100", "fps": "30",
            "question": "Was the object lifted?", "critical_start_frame": "40",
            "critical_end_frame": "55", "e1_indices": "0;20;80;99", "e2_indices": "38;45;52;60",
            "E0_answerability": "insufficient", "E1_answerability": "insufficient",
            "E2_answerability": "sufficient", "E3_source_answerability": "sufficient",
            "ambiguity_reviewer_count": "2", "E0_pair_blinded_answerability": "insufficient",
            "E1_pair_blinded_answerability": "insufficient", "E0_shortcut_leakage": "no",
            "E1_shortcut_leakage": "no", "E2_blinded_reviewer_count": "2",
            "E2_pair_blinded_answerability": "sufficient", "E2_shortcut_leakage": "no",
            "E3_source_blinded_reviewer_count": "2", "E3_source_pair_blinded_answerability": "sufficient",
            "E3_source_shortcut_leakage": "no"
        }
        rows = expand(row)
        self.assertEqual({r["condition"] for r in rows}, {"E0", "E1", "E2"})
        self.assertEqual(sum(r["condition"] == "E0" for r in rows), 1)
        self.assertEqual(sum(r["condition"] == "E1" for r in rows), sum(r["condition"] == "E2" for r in rows))
        self.assertFalse(any(r["condition"].startswith("E3") for r in rows))
        row["E1_pair_blinded_answerability"] = "sufficient"
        with self.assertRaises(ValueError):
            expand(row)

    def test_e3_candidates_have_exact_budgets_and_chronology(self):
        for budget in (8, 16, 32, 64):
            indices = evidence_preserving_indices(120, budget, 42, 54)
            self.assertEqual(len(indices), budget)
            self.assertEqual(indices, sorted(set(indices)))
            self.assertTrue(any(42 <= i <= 54 for i in indices))

    def test_label_stripping_and_distinct_evaluation_modes(self):
        conditions, rendered = [], []
        for condition, indices, suff in (("E0", [9], "insufficient"), ("E1", [0, 3], "insufficient"), ("E2", [4, 7], "sufficient")):
            sample = f"vA__{condition}"
            for order, index in enumerate(indices):
                conditions.append({"sample_id": sample, "pair_id": "L01", "video_id": "vA", "condition": condition,
                                   "answerability": suff, "ambiguity_review_status": "passed", "question": "Was it lifted?",
                                   "ground_truth_answer": "yes", "sample_order": str(order), "frame_index": str(index)})
                rendered.append({"sample_id": sample, "sample_order": str(order), "frame_index": str(index), "image_path": f"opaque/{index}.jpg"})
        independent, revision, private = build_requests(conditions, rendered)
        self.assertEqual(len(independent), 3)
        self.assertEqual(len(revision), 2)
        self.assertEqual(revision[0]["session_id"], revision[1]["session_id"])
        self.assertEqual([r["turn_index"] for r in revision], [0, 1])
        for req in independent + revision:
            self.assertFalse({"condition", "answerability", "ground_truth_answer", "pair_id", "video_id"} & set(req))
        self.assertTrue(any(x["condition"] == "E1" for x in private))

    def test_e3_review_requires_two_reviewers_and_clears_shortcuts(self):
        candidates, key, reviews = [], [], []
        for video, gold in (("vA", "yes"), ("vB", "no")):
            sid = f"{video}__E3M_8_uniform"
            for i in range(8):
                candidates.append({"sample_id": sid, "pair_id": "L01", "video_id": video, "ground_truth_answer": gold,
                                  "frame_index": str(i), "sample_order": str(i)})
        key.append({"packet_id": "pkt", "sample_id_X": "vA__E3M_8_uniform", "sample_id_Y": "vB__E3M_8_uniform"})
        for reviewer in ("r1", "r2"):
            reviews.append({"packet_id": "pkt", "reviewer_code": reviewer, "answer_guess_X": "yes", "answer_guess_Y": "no",
                            "sufficiency_X": "sufficient", "sufficiency_Y": "sufficient", "pair_distinguishable": "yes", "shortcut_leakage": "no"})
        approved = approve_candidates(candidates, reviews, key)
        self.assertEqual(len(approved), 16)
        reviews[1]["shortcut_leakage"] = "yes"
        self.assertEqual(approve_candidates(candidates, reviews, key), [])

    def test_pair_gate_requires_two_opposite_histories_and_matched_states(self):
        rows = [{"pair_id": "L01", "video_id": "A", "question": "Did it slip?", "source_video_sha256": "a",
                 "ground_truth_answer": "yes", "initial_state_match_review": "yes", "final_state_match_review": "yes"},
                {"pair_id": "L01", "video_id": "B", "question": "Did it slip?", "source_video_sha256": "b",
                 "ground_truth_answer": "no", "initial_state_match_review": "yes", "final_state_match_review": "yes"}]
        validate_pair_annotations(rows)
        rows[1]["final_state_match_review"] = "no"
        with self.assertRaises(ValueError):
            validate_pair_annotations(rows)

    def test_pair_weighted_metrics_and_recovery(self):
        rows = []
        for pair, truths in (("P1", ("yes", "no")), ("P2", ("no", "yes"))):
            for idx, truth in enumerate(truths):
                video = f"{pair}_{idx}"
                for condition in ("E0", "E1", "E2", "E3"):
                    sufficient = condition in {"E2", "E3"}
                    answer = "insufficient_evidence" if condition in {"E0", "E1"} else truth
                    rows.append({"pair_id": pair, "video_id": video, "condition": condition,
                                 "answer": answer, "ground_truth_answer": truth,
                                 "answerability": "sufficient" if sufficient else "insufficient"})
        scores = compute_metrics(rows)
        self.assertEqual(scores["pair_count"], 2)
        self.assertEqual(scores["paired_history_consistency_E2"], 1.0)
        self.assertEqual(scores["condition_metrics"]["E2"]["pair_weighted_accuracy_sufficient"], 1.0)
        self.assertEqual(scores["evidence_recovery_accuracy_E2"], 1.0)
        self.assertEqual(scores["condition_metrics"]["E1"]["pair_weighted_abstention_rate_insufficient"], 1.0)

    def test_sequential_revision_metrics_and_error_persistence(self):
        rows = []
        for video, truth, e1, e2 in (("a", "yes", "insufficient_evidence", "yes"),
                                     ("b", "no", "yes", "no")):
            for turn, condition, answer, suff in ((0, "E1", e1, "insufficient"), (1, "E2", e2, "sufficient")):
                rows.append({"evaluation_mode": "sequential", "session_id": video, "turn_index": str(turn),
                             "pair_id": "L01", "video_id": video, "condition": condition, "answer": answer,
                             "ground_truth_answer": truth, "answerability": suff})
        metrics = compute_revision_metrics(rows)["pair_weighted_rates"]
        self.assertEqual(metrics["correct_revision_rate"], 1.0)
        self.assertEqual(metrics["abstention_to_answer_rate"], 1.0)
        self.assertEqual(metrics["error_persistence_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
