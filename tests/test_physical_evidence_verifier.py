import unittest
import json
from fractions import Fraction
import subprocess
import sys
import tempfile
from pathlib import Path

from src.physical_evidence_verifier import (
    Certificate, Observation, Witness, WitnessPair, verify_contact_event, verify_payload,
)


def obs(t, x, *, err_a=0.0, err_b=0.0):
    return Observation(float(t), (float(x), 0.0), (0.0, 0.0), err_a, err_b)


class PhysicalEvidenceVerifierTests(unittest.TestCase):
    def test_observed_contact_is_certified_only_after_uncertainty_margin(self):
        result = verify_contact_event(
            [obs(0, 0.8, err_a=0.05, err_b=0.05), obs(1, 3)],
            (0, 1), 0.5, 0.5, 5.0,
        )
        self.assertEqual(result.certificate, Certificate.CERTIFIED_POSITIVE)
        self.assertAlmostEqual(result.diagnostics["positive_contact_margin"], 0.1)

    def test_positive_witness_does_not_require_full_window_coverage(self):
        result = verify_contact_event([obs(0.5, 0.8)], (0, 1), 0.5, 0.5, 5.0)
        self.assertEqual(result.certificate, Certificate.CERTIFIED_POSITIVE)
        self.assertFalse(result.diagnostics["coverage_complete"])

    def test_complete_window_can_be_certified_non_contact(self):
        result = verify_contact_event(
            [obs(0, 5, err_a=0.1), obs(0.5, 5, err_a=0.1), obs(1, 5, err_a=0.1)],
            (0, 1), 0.5, 0.5, 1.0,
        )
        self.assertEqual(result.certificate, Certificate.CERTIFIED_NEGATIVE)
        self.assertEqual(result.diagnostics["certified_interval_count"], 2)
        self.assertGreater(result.diagnostics["minimum_surface_clearance_lower_bound"], 0)
        self.assertGreater(Fraction(result.diagnostics["minimum_squared_clearance_margin_exact"]), 0)

    def test_exact_tangency_counts_as_contact_under_closed_disk_semantics(self):
        result = verify_contact_event(
            [obs(0, 1), obs(0.5, 1), obs(1, 1)],
            (0, 1), 0.5, 0.5, 0.0,
        )
        self.assertEqual(result.certificate, Certificate.CERTIFIED_POSITIVE)
        self.assertAlmostEqual(result.diagnostics["positive_contact_margin"], 0.0)

    def test_hidden_between_frame_contact_is_not_certified_negative(self):
        observations = [obs(0, -2), obs(1, 2)]
        unresolved = verify_contact_event(observations, (0, 1), 0.5, 0.5, 10.0)
        self.assertEqual(unresolved.certificate, Certificate.UNRESOLVED)
        self.assertIn("not evidence of ambiguity", unresolved.reason)

        witnesses = WitnessPair(
            contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 0.0)), (1.0, (2.0, 0.0)))),
            non_contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 3.0)), (1.0, (2.0, 0.0)))),
        )
        ambiguous = verify_contact_event(observations, (0, 1), 0.5, 0.5, 10.0, witnesses)
        self.assertEqual(ambiguous.certificate, Certificate.PHYSICALLY_AMBIGUOUS)
        self.assertTrue(ambiguous.diagnostics["contact_witness_valid"])
        self.assertTrue(ambiguous.diagnostics["non_contact_witness_valid"])

    def test_incomplete_temporal_coverage_is_unresolved(self):
        result = verify_contact_event([obs(0, 5), obs(0.5, 5)], (0, 1), 0.5, 0.5, 1.0)
        self.assertEqual(result.certificate, Certificate.UNRESOLVED)
        self.assertFalse(result.diagnostics["coverage_complete"])

    def test_invalid_speed_bound_and_inconsistent_witnesses_are_unresolved(self):
        observations = [obs(0, -2), obs(1, 2)]
        invalid_assumption = verify_contact_event(observations, (0, 1), 0.5, 0.5, -1.0)
        self.assertEqual(invalid_assumption.certificate, Certificate.UNRESOLVED)
        self.assertIn("nonnegative", invalid_assumption.reason)

        witnesses = WitnessPair(
            contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 0.0)), (1.0, (2.0, 0.0)))),
            non_contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 3.0)), (1.0, (1.0, 0.0)))),
        )
        inconsistent = verify_contact_event(observations, (0, 1), 0.5, 0.5, 10.0, witnesses)
        self.assertEqual(inconsistent.certificate, Certificate.UNRESOLVED)
        self.assertFalse(inconsistent.diagnostics["opposing_witnesses_valid"])

    def test_observation_noise_can_prevent_positive_certificate(self):
        result = verify_contact_event(
            [obs(0, 0.5, err_a=0.3, err_b=0.3), obs(1, 0.5, err_a=0.3, err_b=0.3)],
            (0, 1), 0.5, 0.5, 0.0,
        )
        self.assertEqual(result.certificate, Certificate.UNRESOLVED)
        self.assertNotIn("positive_contact_margin", result.diagnostics)

    def test_opposing_witness_must_fit_speed_and_observations(self):
        observations = [obs(0, -2), obs(1, 2)]
        invalid = WitnessPair(
            contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 0.0)), (1.0, (2.0, 0.0)))),
            non_contact=Witness(((0.0, (-2.0, 0.0)), (0.5, (0.0, 3.0)), (1.0, (2.0, 0.0)))),
        )
        result = verify_contact_event(observations, (0, 1), 0.5, 0.5, 2.0, invalid)
        self.assertEqual(result.certificate, Certificate.UNRESOLVED)
        self.assertFalse(result.diagnostics["opposing_witnesses_valid"])

    def test_json_adapter_rejects_private_labels_and_intervals(self):
        payload = {
            "observations": [
                {"timestamp": 0, "object_a": [5, 0], "object_b": [0, 0], "error_a": 0, "error_b": 0},
                {"timestamp": 1, "object_a": [5, 0], "object_b": [0, 0], "error_a": 0, "error_b": 0},
            ],
            "opportunity_window": [0, 1], "radius_a": 0.5, "radius_b": 0.5,
            "relative_speed_bound": 1.0,
        }
        result = verify_payload(payload)
        self.assertEqual(result.certificate, Certificate.CERTIFIED_NEGATIVE)
        payload["ground_truth_answer"] = "no"
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            verify_payload(payload)

    def test_command_line_emits_machine_readable_certificate(self):
        payload = {
            "observations": [
                {"timestamp": 0, "object_a": [5, 0], "object_b": [0, 0], "error_a": 0, "error_b": 0},
                {"timestamp": 1, "object_a": [5, 0], "object_b": [0, 0], "error_a": 0, "error_b": 0},
            ],
            "opportunity_window": [0, 1], "radius_a": 0.5, "radius_b": 0.5,
            "relative_speed_bound": 1.0,
        }
        with tempfile.TemporaryDirectory() as td:
            source = Path(td) / "observations.json"
            source.write_text(json.dumps(payload), encoding="utf-8")
            run = subprocess.run([sys.executable, "-m", "src.physical_evidence_verifier", "--input", str(source)],
                                 check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(run.stdout)["certificate"], "certified_negative")


if __name__ == "__main__":
    unittest.main()
