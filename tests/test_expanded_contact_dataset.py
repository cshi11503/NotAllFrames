"""Integrity tests for the frozen expanded contact dataset; never invokes a model."""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from expanded_contact_dataset import design_configs


class ExpandedContactDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exp = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
        cls.design_path = ROOT / "configs/expanded_contact_study_v1.json"

    def test_design_is_reproducible_and_pairwise_balanced(self):
        a = design_configs()
        b = design_configs()
        self.assertEqual(a, b)
        self.assertEqual(19, len(a))
        configs = [x["config"] for x in json.loads(self.design_path.read_text())["pairs"]]
        factor_cols = [
            [round(c["event_end"] - c["event_start"], 1) for c in configs],
            [c["miss_clearance"] for c in configs],
            [c["approach_distance"] for c in configs],
            [c["event_start"] for c in configs],
        ]
        for i in range(4):
            for j in range(i + 1, 4):
                cells = {}
                for x, y in zip(factor_cols[i], factor_cols[j]):
                    cells[(x, y)] = cells.get((x, y), 0) + 1
                self.assertEqual(set(cells.values()), {2, 3})
                self.assertEqual(sum(v == 3 for v in cells.values()), 1)

    def test_stage_gates_and_full_automated_report(self):
        stage_a = json.loads((self.exp / "stage_a_validation_supplemental_exact_index.json").read_text())
        stage_b = json.loads((self.exp / "stage_b_validation.json").read_text())
        report_path = self.exp / "automated_validation_report_supplemental_v3.json"
        if not report_path.exists():
            report_path = self.exp / "automated_validation_report_supplemental_v2.json"
        if not report_path.exists():
            report_path = self.exp / "automated_validation_report.json"
        all_pairs = json.loads(report_path.read_text())
        self.assertTrue(stage_a["passes"])
        self.assertTrue(stage_b["passes"])
        self.assertTrue(all_pairs["passes"])
        self.assertEqual(4, stage_a["pair_count"])
        self.assertEqual(15, stage_b["pair_count"])
        self.assertEqual(19, all_pairs["automated_pass_count"])
        self.assertEqual(0, all_pairs["automated_fail_count"])
        for row in all_pairs["pairs"]:
            self.assertEqual(16, row["automated_check_count"])
            self.assertEqual([], row["errors"])
            self.assertIsNone(row["checks"]["human_answerability"])
            self.assertIsNone(row["checks"]["unintended_shortcut_absence"])

    def test_request_manifest_is_label_free_and_counts_are_frozen(self):
        public = self.exp / "model_visible/request_manifest.jsonl"
        private = self.exp / "private/analysis_key.json"
        requests = [json.loads(x) for x in public.read_text().splitlines()]
        key = json.loads(private.read_text())
        self.assertEqual(152, len(requests))
        self.assertEqual(152, len(key))
        self.assertEqual({"request_id", "pair_directory", "relative_frames", "frame_count", "frame_sha256"}, set(requests[0]))
        self.assertEqual({"request_id", "pair_directory", "relative_frames", "frame_count", "frame_sha256"}, set(requests[-1]))
        self.assertEqual({"1": 38, "16": 76, "32": 38}, json.loads((self.exp / "freeze_record.json").read_text())["frozen_manifests"]["request_frame_count_distribution"])
        for req in requests:
            self.assertEqual(req["frame_count"], len(req["relative_frames"]))
            self.assertEqual(req["frame_count"], len(req["frame_sha256"]))
            for name in req["relative_frames"]:
                lower = name.lower()
                self.assertFalse(any(token in lower for token in ("contact", "near_miss", "yes", "no", "label", "answer")))

    def test_no_inference_and_legacy_source_unchanged(self):
        record = json.loads((self.exp / "freeze_record.json").read_text())
        self.assertFalse(record["model_inference_performed"])
        self.assertTrue(record["legacy_pilot_unchanged"])
        self.assertEqual(20, record["pair_count_including_legacy"])
        run_cfg = json.loads((self.exp / "frozen_primary_config.json").read_text())
        self.assertEqual(160, run_cfg["effective_primary_request_target_including_legacy"])
        inv = json.loads((ROOT / "data/synthetic_physics/archive/legacy_pilot_inventory_20261205.json").read_text())
        original = next(row for row in inv["files"] if row["path"] == "data/synthetic_physics/initial_pair/private/generation_manifest.json")
        path = ROOT / original["path"]
        self.assertEqual(original["sha256"], hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
