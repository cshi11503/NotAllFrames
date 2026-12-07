from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from course_engine.sampling_runner import (
    PlannedRequest, SamplingPlan, assert_cost_guard, build_remote_allowlist,
    classify_journal, cost_projection, run_requests, validate_remote_payload,
    validate_remote_allowlist, validate_sampling_response,
)


def fixture_plan(tmp_path: Path) -> SamplingPlan:
    images, hashes = [], []
    for i in range(16):
        path = tmp_path / f"frame_{i:02d}.png"
        Image.new("RGB", (32, 24), color=(i, 10, 20)).save(path)
        images.append(path)
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
    prompt = "Answer only from these images: did the moving object contact the obstacle?"
    requests = []
    for i in range(114):
        request_id = hashlib.sha256(f"offline-fixture-{i}".encode()).hexdigest()[:24]
        requests.append(PlannedRequest(
            request_id=request_id, strategy=("uniform", "random", "motion_based")[i % 3],
            pair_id=f"P{i // 2:03d}", history_id=f"H{i:03d}",
            frame_indices=tuple(range(16)), timestamps=tuple(j / 30 for j in range(16)),
            frame_paths=tuple(images), frame_hashes=tuple(hashes),
            ground_truth="yes" if i % 2 == 0 else "no",
        ))
    return SamplingPlan(tuple(requests), prompt, "f" * 64, 38)


def mock_response(answer="Yes", mock_only=True):
    raw = json.dumps({
        "answer": answer, "confidence": 0.8, "observed_evidence": ["synthetic test"],
        "missing_evidence": [], "requested_observation": None,
    })
    return json.dumps({"ok": True, "raw_output": raw, "diagnostics": {"inference_seconds": 0.01},
                       "mock_only": mock_only})


class SamplingRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="seeing-enough-sampling-test-")
        self.root = Path(self.temp.name)
        self.plan = fixture_plan(self.root)

    def tearDown(self):
        self.temp.cleanup()

    def test_remote_allowlist_is_opaque_and_label_free(self):
        allowlist = build_remote_allowlist(self.plan)
        validate_remote_allowlist(allowlist, self.plan)
        self.assertEqual(allowlist["request_count"], 114)
        serialized = json.dumps(allowlist).lower()
        for term in ("ground_truth", "contact", "near_miss", "uniform", "random", "motion_based", "pair_id", "history_id"):
            self.assertNotIn(term, serialized)
        req = self.plan.requests[0]
        payload = req.remote_payload(self.plan.prompt)
        validate_remote_payload(payload, prompt=self.plan.prompt, frame_hashes=req.frame_hashes)
        self.assertEqual(set(payload), {"request_id", "prompt", "image_bytes", "expected_hashes"})
        with self.assertRaises(ValueError):
            validate_remote_payload({**payload, "ground_truth": "yes"}, prompt=self.plan.prompt, frame_hashes=req.frame_hashes)

    def test_remote_response_validator_rejects_preprocessing_or_runtime_mismatch(self):
        req = self.plan.requests[0]
        diagnostics = {
            "request_id": req.request_id, "received_frame_sha256": list(req.frame_hashes),
            "input_frame_count": 16, "input_image_sizes": [[1280, 720]] * 16,
            "processor_tensor_shapes": {"pixel_values": [76544, 1176], "input_ids": [1, 19309]},
            "attention_mask_dimensions": [1, 19309], "visual_token_count": 19136,
            "image_grid_thw": [[1, 52, 92]] * 16,
            "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
            "model_revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5",
            "model_parameter_dtype": "torch.bfloat16", "bf16_supported": True,
            "resolved_text_attention": "sdpa", "visual_forward_uses_sdpa": True,
            "gpu_name": "NVIDIA H200", "gpu_total_memory_gib": 139.8,
            "preflight_passed": True,
        }
        response = {"ok": True, "request_id": req.request_id, "raw_output": "{}", "diagnostics": diagnostics}
        validate_sampling_response(req, response)
        diagnostics["processor_tensor_shapes"]["input_ids"] = [1, 19314]
        diagnostics["attention_mask_dimensions"] = [1, 19314]
        with self.assertRaisesRegex(ValueError, "input token shape, attention mask shape"):
            validate_sampling_response(req, response)
        diagnostics["processor_tensor_shapes"]["input_ids"] = [1, 19309]
        diagnostics["attention_mask_dimensions"] = [1, 19309]
        diagnostics["visual_token_count"] = 19135
        with self.assertRaisesRegex(ValueError, "visual tokens"):
            validate_sampling_response(req, response)

    def test_cost_guard_frozen_rates_and_spike(self):
        config = {
            "cpu_cores": 4, "host_memory_gib": 32, "new_request_count": 114,
            "per_request_timeout_seconds": 30, "timeout_overrun_allowance_seconds": 5,
            "startup_timeout_seconds": 900, "scaledown_window_seconds": 120,
            "estimated_rate_buffer_fraction": 0.2, "fixed_misc_cost_buffer_usd": 0.1,
            "hard_incremental_limit_usd": 10, "cost_guard_threshold_usd": 9.25,
        }
        rates = {"gpu_hour_cost_h200": 4.99, "cpu_hour_cost": 0.0473, "mem_gib_hour_cost": 0.008}
        estimate = cost_projection(config, rates)
        self.assertLess(estimate["guarded_cost_usd"], 9.25)
        self.assertLess(estimate["guarded_cost_usd"], 10)
        self.assertEqual(estimate["max_bounded_resource_seconds"], 5010)
        assert_cost_guard(config, estimate)
        rates["gpu_hour_cost_h200"] = 7.49
        with self.assertRaises(ValueError):
            assert_cost_guard(config, cost_projection(config, rates))

    def test_run_sequential_checkpointed_resumable_and_mock_labeled(self):
        output = self.root / "run"
        calls = []

        def infer(payload):
            calls.append(payload["request_id"])
            self.assertEqual(set(payload), {"request_id", "prompt", "image_bytes", "expected_hashes"})
            return mock_response()

        result = run_requests(self.plan, output_dir=output, infer=infer, max_wall_seconds=120, response_validator=None)
        self.assertEqual(result["completed_new_requests"], 114)
        self.assertEqual(result["newly_completed_this_invocation"], 114)
        self.assertEqual(result["attempts_this_invocation"], 114)
        self.assertEqual(len(calls), 114)
        raw = [json.loads(line) for line in (output / "raw_outputs.jsonl").read_text().splitlines()]
        eval_rows = [json.loads(line) for line in (output / "evaluation_rows.jsonl").read_text().splitlines()]
        self.assertEqual(len(raw), len(eval_rows))
        self.assertEqual(len({row["request_id"] for row in raw}), 114)
        self.assertTrue(all(row["mock_only"] for row in raw))
        self.assertTrue(all("ground_truth" not in row for row in raw))
        self.assertTrue(all("ground_truth" in row for row in eval_rows))
        again = run_requests(self.plan, output_dir=output, infer=infer, max_wall_seconds=120, response_validator=None)
        self.assertEqual(again["attempts_this_invocation"], 0)
        self.assertEqual(len(calls), 114)

    def test_interruption_recovers_committed_result_then_continues(self):
        output = self.root / "recovery"
        output.mkdir()
        first_id = self.plan.requests[0].request_id
        journal = output / "execution_records.jsonl"
        journal.write_text(json.dumps({"event": "attempt_started", "request_id": first_id}) + "\n")
        lookups, calls = [], []

        def lookup(request_id):
            lookups.append(request_id)
            return mock_response()

        def infer(payload):
            calls.append(payload["request_id"])
            return mock_response()

        result = run_requests(self.plan, output_dir=output, infer=infer, lookup_result=lookup, max_wall_seconds=120, response_validator=None)
        self.assertEqual(lookups, [first_id])
        self.assertNotIn(first_id, calls)
        self.assertEqual(len(calls), 113)
        self.assertEqual(result["completed_new_requests"], 114)
        self.assertEqual(len((output / "raw_outputs.jsonl").read_text().splitlines()), 114)
        self.assertIn("result_recovered", journal.read_text())

    def test_unrecoverable_interruption_never_replays(self):
        output = self.root / "ambiguous"
        output.mkdir()
        first_id = self.plan.requests[0].request_id
        (output / "execution_records.jsonl").write_text(json.dumps({"event": "attempt_started", "request_id": first_id}) + "\n")
        calls = []
        with self.assertRaisesRegex(ValueError, "refusing replay"):
            run_requests(self.plan, output_dir=output,
                         infer=lambda payload: calls.append(payload),
                         lookup_result=lambda _rid: None, max_wall_seconds=120, response_validator=None)
        self.assertEqual(calls, [])

    def test_failed_remote_request_stops_and_cannot_be_retried(self):
        output = self.root / "failure"
        calls = []

        def fail(payload):
            calls.append(payload["request_id"])
            return json.dumps({"ok": False, "error": {"type": "synthetic_test_failure"}})

        with self.assertRaisesRegex(RuntimeError, "no retry"):
            run_requests(self.plan, output_dir=output, infer=fail, max_wall_seconds=120, response_validator=None)
        self.assertEqual(len(calls), 1)
        with self.assertRaisesRegex(RuntimeError, "prior request failed"):
            run_requests(self.plan, output_dir=output, infer=fail, max_wall_seconds=120, response_validator=None)
        self.assertEqual(len(calls), 1)

    def test_invalid_output_is_preserved_as_invalid_not_abstention(self):
        output = self.root / "invalid"
        first_id = self.plan.requests[0].request_id

        def infer(payload):
            raw = "not json" if payload["request_id"] == first_id else json.loads(mock_response())["raw_output"]
            return json.dumps({"ok": True, "raw_output": raw, "mock_only": True})

        run_requests(self.plan, output_dir=output, infer=infer, max_wall_seconds=120, response_validator=None)
        rows = [json.loads(line) for line in (output / "raw_outputs.jsonl").read_text().splitlines()]
        first = next(row for row in rows if row["request_id"] == first_id)
        self.assertFalse(first["response_valid"])
        self.assertEqual(first["parsed_response"]["answer"], "invalid_response")
        self.assertTrue(first["mock_only"])

    def test_journal_rejects_duplicates_and_unknown_ids(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            classify_journal([{"event": "attempt_started", "request_id": "a"},
                              {"event": "attempt_started", "request_id": "a"}], [], {"a"})
        with self.assertRaisesRegex(ValueError, "unknown"):
            classify_journal([{"event": "attempt_started", "request_id": "b"}], [], {"a"})


if __name__ == "__main__":
    unittest.main()
