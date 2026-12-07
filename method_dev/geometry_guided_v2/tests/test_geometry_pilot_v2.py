from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "method_dev/geometry_guided_v1"))
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from geometry import SelectedFrameAccess, observations_from_selected_frames, prompt_for
from endpoint_contract import (AtMostOnceClaims, claim_once, generate_frozen,
                               prepare_processor_inputs, remote_payload,
                               verify_allowlisted_payload, sha256)
from src.course_engine.runner import parse_response
from score_pilot_v2 import score as score_v2


def sample_rgb() -> np.ndarray:
    im = Image.new("RGB", (128, 128), (238, 236, 228))
    draw = ImageDraw.Draw(im)
    draw.ellipse((20, 50, 50, 80), fill=(205, 70, 62))
    draw.ellipse((75, 50, 105, 80), fill=(52, 105, 153))
    return np.asarray(im, dtype=np.uint8)


class FakeBatch(dict):
    def to(self, device):
        self.device = device
        return self


class FakeProcessor:
    def __init__(self):
        self.calls = []

    def apply_chat_template(self, messages, **kwargs):
        self.messages = messages
        self.template_kwargs = kwargs
        return "FAKE_CHAT_TEMPLATE"

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return FakeBatch(input_ids=np.zeros((1, 12)), attention_mask=np.ones((1, 12)))


class FakeModel:
    def __init__(self):
        self.calls = []

    def generate(self, **kwargs):
        self.calls.append(kwargs)
        return "generated"


class GeometryPilotV2Tests(unittest.TestCase):
    def test_access_guard_rejects_every_unselected_frame(self):
        indices = list(range(10, 26))
        accesses = []

        def loader(index):
            accesses.append(index)
            return sample_rgb()

        guard = SelectedFrameAccess(indices, loader)
        for index in indices:
            guard.get(index)
        with self.assertRaises(PermissionError):
            guard.get(9)
        self.assertEqual(accesses, indices)
        self.assertEqual(guard.accessed, indices)

    def test_geometry_is_per_selected_frame_with_provenance_and_no_velocity(self):
        frame = sample_rgb()
        frame_hash = hashlib.sha256(frame.tobytes()).hexdigest()
        indices = list(range(16))
        rows = observations_from_selected_frames(indices, [i / 30 for i in indices],
                                                [frame.copy() for _ in indices], [frame_hash] * 16,
                                                ["f" * 64] * 16)
        self.assertEqual(len(rows), 16)
        for i, row in enumerate(rows):
            self.assertEqual(row["provenance"]["source_frame_index"], i)
            self.assertEqual(row["provenance"]["source_rgb_array_sha256"], frame_hash)
            self.assertEqual(row["provenance"]["source_file_sha256"], "f" * 64)
            self.assertEqual(row["provenance"]["feature_scope"], "single selected RGB frame")
            self.assertNotIn("relative_motion", row)
            self.assertNotIn("contact", json.dumps(row).lower())

    def test_three_prompts_keep_question_schema_and_geometry_separate(self):
        obs = [{"frame_index": i} for i in range(16)]
        question = "Does the red puck touch the blue bumper?"
        prompts = [prompt_for(c, question, [] if c == "visual_only" else obs)
                   for c in ("visual_only", "geometry_only", "geometry_augmented")]
        self.assertTrue(all(p.endswith("Question: " + question) for p in prompts))
        self.assertTrue(all("Yes, No, or Insufficient Evidence" in p for p in prompts))
        self.assertNotIn('"frame_index"', prompts[0])
        self.assertIn('"frame_index"', prompts[1])
        self.assertIn('"frame_index"', prompts[2])

    def test_text_only_preprocessing_has_no_dummy_image_and_image_text_path(self):
        processor = FakeProcessor()
        vision_calls = []

        def vision(messages):
            vision_calls.append(messages)
            return ["vision-image"], None

        prepare_processor_inputs(processor, vision, "geometry prompt", [])
        self.assertIsNone(processor.calls[-1]["images"])
        self.assertIsNone(processor.calls[-1]["videos"])
        self.assertEqual(len(processor.messages[0]["content"]), 1)
        self.assertEqual(vision_calls, [])

        prepare_processor_inputs(processor, vision, "visual prompt", ["PIL_IMAGE"])
        self.assertEqual(processor.calls[-1]["images"], ["vision-image"])
        self.assertIsNone(processor.calls[-1]["videos"])
        self.assertEqual(len(vision_calls), 1)
        self.assertEqual(processor.calls[-1]["padding"], True)
        self.assertEqual(processor.calls[-1]["return_tensors"], "pt")

    def test_generation_uses_frozen_token_cap_without_other_overrides(self):
        model = FakeModel()
        inputs = {"input_ids": "ids", "attention_mask": "mask"}
        self.assertEqual(generate_frozen(model, inputs), "generated")
        self.assertEqual(model.calls, [{"input_ids": "ids", "attention_mask": "mask", "max_new_tokens": 128}])

    def test_output_parser_preserves_invalid_and_reads_answer(self):
        valid = parse_response('{"answer":"Yes","confidence":0.7}', "core")
        invalid = parse_response('{"answer":"maybe"}', "core")
        self.assertTrue(valid.valid)
        self.assertEqual(valid.answer, "yes")
        self.assertFalse(invalid.valid)
        self.assertEqual(invalid.answer, "invalid_response")

    def test_remote_payload_is_allowlisted_and_omits_outer_metadata(self):
        h = "a" * 64
        request = {"request_id": "opaque", "prompt": "frozen", "condition_local_only": "geometry_only",
                   "pair_id_local_only": "P005", "history_id_local_only": "hidden", "gold_label": "yes",
                   "model_input": {"question": "q", "prompt": "frozen", "frame_sha256": [],
                                   "structured_observations": [{"x": 1}]}}
        self.assertEqual(remote_payload(request, {}), ("opaque", "frozen", [], []))
        request["model_input"]["frame_sha256"] = [h]
        payload = remote_payload(request, {h: b"image"})
        self.assertEqual(payload, ("opaque", "frozen", [b"image"], [h]))
        with self.assertRaises(FileNotFoundError):
            remote_payload(request, {})
        self.assertNotIn("gold_label", json.dumps(payload, default=str))

    def test_allowlist_checks_prompt_frame_order_and_source_bytes(self):
        frame = b"rgb"
        digest = sha256(frame)
        prompt = "frozen prompt"
        allowlist = {"r": {"prompt_sha256": sha256(prompt.encode()), "frame_sha256": [digest]}}
        verify_allowlisted_payload("r", prompt, [frame], [digest], allowlist)
        with self.assertRaises(ValueError):
            verify_allowlisted_payload("r", prompt, [b"changed"], [digest], allowlist)
        with self.assertRaises(ValueError):
            verify_allowlisted_payload("r", "changed", [frame], [digest], allowlist)
        with self.assertRaises(PermissionError):
            verify_allowlisted_payload("other", prompt, [frame], [digest], allowlist)

    def test_at_most_once_request_claim(self):
        ledger = AtMostOnceClaims(["r1", "r2"])
        ledger.claim("r1")
        with self.assertRaises(FileExistsError):
            ledger.claim("r1")
        with self.assertRaises(PermissionError):
            ledger.claim("r3")

    def test_durable_atomic_claim_refuses_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            claim = Path(temp) / "claims/r1.json"
            claim_once(claim, "r1", ["r1"])
            self.assertTrue(claim.is_file())
            self.assertEqual(json.loads(claim.read_text())["state"], "claimed_before_generation")
            with self.assertRaises(FileExistsError):
                claim_once(claim, "r1", ["r1"])

    def test_v2_scorer_uses_full_history_labels_and_withholds_support_metrics(self):
        key_path = (Path(__file__).resolve().parents[3]
                    / "outputs/method_development/geometry_guided_v2/pilot_v2/private_scoring_key_v2.json")
        if not key_path.is_file():
            self.skipTest("run prepare_pilot_v2.py before scoring test")
        key = json.loads(key_path.read_text())["rows"]
        mocked = [{"request_id": row["request_id"], "raw_output": json.dumps({"answer": row["gold_full_history_label"]})}
                  for row in key]
        result = score_v2(key, mocked)
        self.assertEqual(result["response_records_received"], 24)
        for metrics in result["conditions"].values():
            self.assertEqual(metrics["full_denominator_label_accuracy"], {"correct": 8, "denominator": 8})
            self.assertIn("not assessed", metrics["condition_answerability"])
        self.assertIn("not reported", result["PIS"])
        self.assertIn("not reported", result["unsupported_binary_rate"])
        partial = score_v2(key, mocked[:-1])
        self.assertEqual(partial["response_records_expected"], 24)
        self.assertEqual(sum(m["received"] for m in partial["conditions"].values()), 23)


if __name__ == "__main__":
    unittest.main()
