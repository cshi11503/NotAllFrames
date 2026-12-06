from __future__ import annotations

import csv
import hashlib
import json
import sys
import unittest
from pathlib import Path
from PIL import Image
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from run_expanded_h200_primary import (  # noqa: E402
    PRIVATE_KEY, STUDY_ROOT, build_input_rows, smoke_images, validate_dataset_structure,
    validate_execution_journal, verify_runtime_and_smoke, MODEL_REVISION,
)


class ExpandedH200RunnerTests(unittest.TestCase):
    def test_frozen_jsonl_manifest_loads_152_blind_model_requests(self):
        public, private, requests, joins = build_input_rows()
        self.assertEqual(len(public), 152)
        self.assertEqual(len(private), 152)
        self.assertEqual(len(requests), 152)
        self.assertEqual(len(joins), 152)
        self.assertEqual({r["condition"] for r in joins.values()}, {"E0", "E1", "E2", "E3"})
        self.assertTrue(all(not ({"answer", "condition", "pair_id", "history_id"} & set(row)) for row in public))
        self.assertEqual({len(r.ordered_frame_paths) for r in requests}, {1, 16, 32})
        for request in requests:
            serialized = json.dumps({"request_id": request.request_id, "question": request.question,
                                     "ordered_frame_paths": request.ordered_frame_paths,
                                     "prompt": request.prompt, "prompt_version": request.prompt_version}).lower()
            self.assertNotIn("ground_truth", serialized)
            self.assertNotIn("answerability", serialized)
            self.assertNotIn("condition=e", serialized)
            self.assertNotIn("history_id", serialized)

    def test_expanded_parameterized_indices_pass_without_relaxing_legacy_default(self):
        public, private, _requests, _joins = build_input_rows()
        result = validate_dataset_structure(public, private)
        self.assertEqual(result["pair_count"], 19)
        self.assertEqual(result["request_count"], 152)
        self.assertEqual(result["condition_request_counts"], {"E0": 38, "E1": 38, "E2": 38, "E3": 38})
        rows = []
        key = json.loads(PRIVATE_KEY.read_text())
        for pair_dir in sorted((STUDY_ROOT / "pairs").iterdir()):
            if not pair_dir.is_dir():
                continue
            path = pair_dir / "private/input_manifest.csv"
            if path.exists():
                with path.open(newline="", encoding="utf-8") as f:
                    rows.extend(csv.DictReader(f))
        self.assertEqual(len(rows), 19 * 2 * (1 + 16 + 16 + 32))
        self.assertEqual(len(key), 152)

    def test_synthetic_smoke_is_32_full_resolution_unique_frames(self):
        frames = smoke_images()
        self.assertEqual(len(frames), 32)
        hashes = [hashlib.sha256(frame).hexdigest() for frame in frames]
        self.assertEqual(len(set(hashes)), 32)
        for raw in frames:
            with Image.open(BytesIO(raw)) as im:
                self.assertEqual(im.size, (1280, 720))
                self.assertEqual(im.format, "PNG")

    def test_journal_accepts_one_start_and_one_result_but_blocks_interrupted_request(self):
        known = {"a", "b"}
        starts_and_results = [
            {"event": "attempt_started", "request_id": "a"},
            {"event": "result", "request_id": "a"},
        ]
        attempted, result_map = validate_execution_journal(
            starts_and_results, [{"request_id": "a"}], known
        )
        self.assertEqual(attempted, {"a"})
        self.assertEqual(set(result_map), {"a"})
        with self.assertRaisesRegex(ValueError, "manual disposition"):
            validate_execution_journal(
                [{"event": "attempt_started", "request_id": "b"}], [], known
            )
        with self.assertRaisesRegex(ValueError, "duplicate attempt-start"):
            validate_execution_journal(
                [
                    {"event": "attempt_started", "request_id": "a"},
                    {"event": "attempt_started", "request_id": "a"},
                ], [], known
            )

    def test_smoke_preflight_compares_expected_string_values_to_fields(self):
        diag = {
            "preflight_passed": True, "cuda_available": True, "bf16_supported": True,
            "model_parameter_dtype": "torch.bfloat16", "resolved_text_attention": "sdpa",
            "visual_forward_uses_sdpa": True, "model_revision": MODEL_REVISION,
            "gpu_name": "NVIDIA H200", "gpu_total_memory_gib": 139.8,
            "received_frame_sha256": ["abc"], "inference_seconds": 1.0,
            "peak_allocated_gib": 80.0, "peak_reserved_gib": 85.0,
        }
        result = {"ok": True, "raw_output": "Insufficient Evidence", "diagnostics": diag}
        checked = verify_runtime_and_smoke(result, ["abc"])
        self.assertEqual(checked["status"], "PASS")
        self.assertTrue(checked["checks"]["model_parameter_dtype"])
        self.assertTrue(checked["checks"]["model_revision"])
        self.assertTrue(checked["checks"]["parse_valid"])


if __name__ == "__main__":
    unittest.main()
