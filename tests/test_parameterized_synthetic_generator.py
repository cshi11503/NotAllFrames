"""Parameterization checks; this test never materializes a new data pair."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from synthetic_pilot.parameterized_generator import (
    EVIDENCE_INDICES,
    SceneConfig,
    batch_plan,
    evidence_indices_for,
    pair_eligibility,
    render_frame,
    materialize_batch,
)

FROZEN = ROOT / "data/synthetic_physics/initial_pair"


class ParameterizedGeneratorTests(unittest.TestCase):
    def test_default_renderer_matches_frozen_initial_pair(self):
        from io import BytesIO
        config = SceneConfig()
        for answer, history in (("yes", "contact"), ("no", "near_miss")):
            source_dir = FROZEN / "private/source_frames" / history
            for index in (0, 72, 90, 108, 179):
                image = render_frame(config, history, index)
                buf = BytesIO()
                image.save(buf, format="PNG", optimize=False)
                # Pixel equality protects the original rendered pair; PNG hash can
                # differ across encoder settings while decoded pixels cannot.
                from PIL import Image
                frozen = Image.open(source_dir / f"frame_{index:06d}.png").convert("RGB")
                self.assertEqual(image.tobytes(), frozen.tobytes())

    def test_reproducible_seed_and_supported_variations(self):
        a = SceneConfig.from_seed(15, pair_id="PTEST")
        b = SceneConfig.from_seed(15, pair_id="PTEST")
        c = SceneConfig.from_seed(16, pair_id="PTEST")
        self.assertEqual(a, b)
        self.assertNotEqual(a.center, c.center)
        custom = SceneConfig.from_seed(15, pair_id="PTEST", bumper_radius=20, puck_radius=12,
                                       bumper_x=318, approach_distance=105, miss_clearance=18,
                                       arc_direction=-1, arc_easing_power=1.1)
        custom.validate()
        self.assertEqual(render_frame(custom, "contact", 90).size, (1280, 720))

    def test_automated_gates_preserve_frozen_budget_and_identity(self):
        report = pair_eligibility(SceneConfig())
        self.assertTrue(report["eligible_by_automated_checks"])
        self.assertTrue(report["E0_bytes_identical"])
        self.assertTrue(report["E1_bytes_identical"])
        self.assertEqual(report["E1_frame_count"], 16)
        self.assertEqual(report["E2_frame_count"], 16)
        self.assertGreater(report["E2_different_frame_count"], 0)
        self.assertTrue(report["E2_covers_event_window"])
        self.assertTrue(report["human_visual_review_required"])
        self.assertEqual(len(EVIDENCE_INDICES["E3"]), 32)

    def test_event_duration_and_observation_timing_vary_without_changing_budget(self):
        frozen = evidence_indices_for(SceneConfig())
        self.assertEqual(frozen, EVIDENCE_INDICES)
        varied = SceneConfig(pair_id="PVARY", event_start=2.5, event_end=3.5)
        indices = evidence_indices_for(varied)
        self.assertEqual(len(indices["E1"]), 16)
        self.assertEqual(len(indices["E2"]), 16)
        self.assertEqual(len(indices["E3"]), 32)
        self.assertLessEqual(indices["E2"][0] / 30, varied.event_start)
        self.assertGreaterEqual(indices["E2"][-1] / 30, varied.event_end)
        self.assertTrue(all(i / 30 < varied.event_start or i / 30 > varied.event_end for i in indices["E1"]))
        self.assertNotEqual(indices["E2"], EVIDENCE_INDICES["E2"])
        gates = pair_eligibility(varied)
        self.assertTrue(gates["eligible_by_automated_checks"])
        self.assertTrue(gates["automated_leakage_checks"]["initial_and_final_frames_identical"])

    def test_batch_planning_does_not_write_pairs_and_guards_materialization(self):
        plan = batch_plan([SceneConfig.from_seed(1, pair_id="P1"), SceneConfig.from_seed(2, pair_id="P2")])
        self.assertEqual(len(plan), 2)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "blocked"
            with self.assertRaises(PermissionError):
                materialize_batch([SceneConfig(pair_id="P1")], root)
            self.assertFalse(root.exists())
        with self.assertRaises(ValueError):
            batch_plan([SceneConfig(pair_id="same"), SceneConfig(pair_id="same")])
        with self.assertRaises(ValueError):
            batch_plan([SceneConfig(pair_id=f"P{i}") for i in range(5)])
        # Even a future approved call cannot write into or under the frozen pair.
        with self.assertRaises(ValueError):
            materialize_batch([SceneConfig(pair_id="P1")], FROZEN, approved=True)

    def test_rejects_clearance_below_frozen_minimum(self):
        with self.assertRaises(ValueError):
            SceneConfig(miss_clearance=10).validate()


if __name__ == "__main__":
    unittest.main()
