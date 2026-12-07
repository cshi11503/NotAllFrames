import sys
import json
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from geometry_guided import Detection, TrackedFrame
from structured_evidence import build_structured_observations, reasoning_prompt


class StructuredEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.track = []
        for i, x in enumerate((0.0, 2.0, 4.0)):
            red = Detection(x, 4.0, 2.0)
            blue = Detection(10.0, 4.0, 3.0)
            self.track.append(TrackedFrame(i, i / 30.0, red, blue, 5.0 - x, 9.0, -60.0))

    def test_observation_contains_requested_measures_and_provenance(self):
        row = build_structured_observations(self.track, [1])[0]
        self.assertEqual(row["timestamp_s"], round(1 / 30, 6))
        self.assertEqual(row["red_object"]["center_px"], [2.0, 4.0])
        self.assertEqual(row["surface_separation"]["interval_px"], [-6.0, 12.0])
        self.assertEqual(row["relative_motion"]["red_minus_blue_velocity_px_s"], [60.0, 0.0])
        self.assertEqual(row["provenance"], "RGB tracker estimate; not ground truth")
        serialized = str(row).lower()
        for forbidden in ("ground_truth", "label", "event_window", "trajectory"):
            self.assertNotIn(forbidden, serialized)

    def test_conditions_share_question_and_schema_but_modality_is_explicit(self):
        obs = build_structured_observations(self.track, [1])
        prompts = [reasoning_prompt(c, "Same question?", None if c == "visual_only" else obs)
                   for c in ("visual_only", "geometry_only", "geometry_augmented")]
        self.assertTrue(all(p.endswith("Question: Same question?") for p in prompts))
        self.assertTrue(all("answer must be Yes, No, or Insufficient Evidence" in p
                            and "requested_observation must be a string or null" in p for p in prompts))
        self.assertNotIn("STRUCTURED RGB OBSERVATIONS", prompts[0])
        self.assertIn("STRUCTURED RGB OBSERVATIONS", prompts[1])
        self.assertIn("STRUCTURED RGB OBSERVATIONS", prompts[2])

    def test_incomplete_tracker_fails_closed(self):
        invalid = TrackedFrame(0, 0.0, Detection(0, 0, 0, visible=False), Detection(1, 1, 1), None, None)
        with self.assertRaises(ValueError):
            build_structured_observations([invalid], [0])

    def test_frozen_pilot_has_matched_condition_inputs_without_private_labels(self):
        manifest_path = Path(__file__).resolve().parents[3] / "outputs/method_development/geometry_guided_v1/pilot_v1/pilot_manifest.json"
        if not manifest_path.exists():
            self.skipTest("run prepare_geometry_pilot.py first")
        manifest = json.loads(manifest_path.read_text())
        self.assertEqual(manifest["request_count_max"], 24)
        self.assertEqual(manifest["compatible_cached_requests"], 0)
        self.assertEqual(len(manifest["requests"]), 24)
        groups = {}
        forbidden = ("gold_label", "ground_truth", "history_id", "pair_id", "answerability", "event_window", "label")
        for request in manifest["requests"]:
            payload = json.dumps(request["model_input"]).lower()
            for token in forbidden:
                self.assertNotIn(token, payload)
            groups.setdefault(request["history_id_local_only"], {})[request["condition"]] = request
        self.assertEqual(len(groups), 8)
        for variants in groups.values():
            self.assertEqual(set(variants), {"visual_only", "geometry_only", "geometry_augmented"})
            self.assertEqual(variants["visual_only"]["frame_indices"], variants["geometry_augmented"]["frame_indices"])
            self.assertEqual(variants["geometry_only"]["frame_indices"], [])
            self.assertIsNone(variants["visual_only"]["model_input"]["structured_observations"])
            self.assertEqual(len(variants["geometry_only"]["model_input"]["structured_observations"]), 16)


if __name__ == "__main__":
    unittest.main()
