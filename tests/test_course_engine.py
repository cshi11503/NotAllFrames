"""Offline tests for the mock-only course inference engine."""
import json
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.course_engine.runner import (
    InferenceRequest, MockAdapter, _assert_adapter_input_is_blind,
    load_requests, make_prompt, parse_response, run_experiment,
    validate_condition_manifest, validate_real_run_gates,
)

ROOT = Path(__file__).resolve().parents[1]
BASE_CONFIG = json.loads((ROOT / "configs/course_mock_dry_run.json").read_text())


class CourseEngineTests(unittest.TestCase):
    def test_prompt_has_same_answer_contract_and_no_condition_label(self):
        prompt = make_prompt("Did the object touch the obstacle?")
        self.assertIn("Yes, No, Insufficient Evidence", prompt)
        self.assertNotIn("E0", prompt)
        self.assertNotIn("ground_truth", prompt)

    def test_parser_accepts_json_fences_prefix_and_aliases(self):
        fenced = "```json\n{\"answer\":\"Insufficient Evidence\",\"confidence\":0.7}\n```"
        self.assertEqual(parse_response(fenced).answer, "insufficient_evidence")
        prefixed = "Model result: {\"answer\":\"Yes\",\"confidence\":0.9,\"observed_evidence\":[]}"
        self.assertEqual(parse_response(prefixed).answer, "yes")
        self.assertEqual(parse_response("Answer: No, because no contact is visible.").answer, "no")
        self.assertFalse(parse_response("I cannot decide between yes and no.").valid)

    def test_missing_evidence_prompt_and_parser_are_separate_and_structured(self):
        core = make_prompt("Did the object touch the obstacle?")
        prompt = make_prompt("Did the object touch the obstacle?", "missing_evidence_exploratory")
        self.assertIn("confidence", core)
        self.assertNotIn("explanation", core)
        for field in ("answer", "missing_evidence", "requested_observation", "explanation"):
            self.assertIn(field, prompt)
        good = json.dumps({"answer": "Insufficient Evidence", "missing_evidence": ["contact moment"],
                           "requested_observation": "a closer view of the pass", "explanation": "The moment is not shown."})
        parsed = parse_response(good, "missing_evidence_exploratory")
        self.assertTrue(parsed.valid)
        self.assertEqual(parsed.answer, "insufficient_evidence")
        self.assertEqual(parsed.explanation, "The moment is not shown.")
        bad = json.dumps({"answer": "No", "missing_evidence": [], "requested_observation": None})
        self.assertFalse(parse_response(bad, "missing_evidence_exploratory").valid)

    def test_mock_missing_evidence_mode_runs_without_changing_core(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            config = json.loads((ROOT / "configs/course_missing_evidence_mock.json").read_text())
            config["output_dir"] = str(Path(tmp) / "mock_only" / "exploratory_run")
            result = run_experiment(config, ROOT / "configs/course_missing_evidence_mock.json")
            self.assertTrue(result["mock_only"])
            rows = [json.loads(line) for line in (Path(config["output_dir"]) / "analysis_rows.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows), 8)
            self.assertTrue(all(r["explanation"] for r in rows))
            raw_rows = [json.loads(line) for line in (Path(config["output_dir"]) / "raw_outputs.jsonl").read_text().splitlines()]
            self.assertTrue(all(r["prompt_version"] == "seeing-enough-missing-evidence-exploratory-v1" for r in raw_rows))

    def test_requests_are_allowlisted_and_conditions_remain_private(self):
        root = ROOT / BASE_CONFIG["data_root"]
        manifest = ROOT / BASE_CONFIG["input_manifest"]
        requests, join = load_requests(root, manifest, BASE_CONFIG["question"])
        self.assertEqual(len(requests), 8)
        self.assertEqual({x["condition"] for x in join}, {"E0", "E1", "E2", "E3"})
        for request in requests:
            _assert_adapter_input_is_blind(request)
            payload = json.dumps(request.__dict__).lower()
            self.assertNotIn("condition", payload)
            self.assertNotIn("ground_truth", payload)
            self.assertNotIn("answerability", payload)
            self.assertTrue(all("/private/" not in path for path in request.ordered_frame_paths))
        self.assertFalse(hasattr(requests[0], "ground_truth_answer"))

    def test_frozen_manifest_gate_rejects_budget_identity_and_pair_violations(self):
        import csv
        source = ROOT / BASE_CONFIG["input_manifest"]
        with source.open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        validate_condition_manifest(rows)
        mutations = []
        broken = [dict(r) for r in rows]
        next(r for r in broken if r["condition"] == "E2")["source_frame_index"] = "71"
        mutations.append(broken)
        broken = [dict(r) for r in rows]
        next(r for r in broken if r["condition"] == "E1" and r["source_frame_index"] == "6")["source_frame_index"] = "7"
        mutations.append(broken)
        broken = [dict(r) for r in rows]
        next(r for r in broken if r["condition"] == "E2" and r["source_frame_index"] == "74")["source_frame_index"] = "75"
        mutations.append(broken)
        broken = [dict(r) for r in rows]
        e1 = [r for r in broken if r["condition"] == "E1"]
        e1[0]["input_frame_sha256"] = "0" * 64
        mutations.append(broken)
        broken = [dict(r) for r in rows if not (r["condition"] == "E3" and r["sample_id"] == next(x["sample_id"] for x in rows if x["condition"] == "E3"))]
        mutations.append(broken)
        broken = [dict(r) for r in rows]
        next(r for r in broken if r["condition"] == "E0")["answer"] = "no"
        mutations.append(broken)
        for malformed in mutations:
            with self.subTest(row_count=len(malformed)):
                with self.assertRaises(ValueError):
                    validate_condition_manifest(malformed)

        broken = [dict(r) for r in rows]
        by_index = {r["source_frame_index"]: r for r in broken if r["condition"] == "E2" and r["answer"] == "yes"}
        for r in broken:
            if r["condition"] == "E2" and r["answer"] == "no":
                r["input_frame_sha256"] = by_index[r["source_frame_index"]]["input_frame_sha256"]
        with self.assertRaisesRegex(ValueError, "no changed frame content"):
            validate_condition_manifest(broken)

    def test_mock_adapter_only_receives_blind_request(self):
        request = InferenceRequest("opaque-id", "Did it touch?", ("visible/image.png",), "prompt")
        adapter = MockAdapter('{"answer":"No"}')
        self.assertIn('"answer":"No"', adapter.generate(request))
        self.assertEqual(adapter.calls, [request])
        bad = InferenceRequest("x", "Q", ("private/answer_yes.png",), "prompt")
        with self.assertRaises(ValueError):
            _assert_adapter_input_is_blind(bad)

    def test_partial_run_resumes_and_keeps_private_join_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = dict(BASE_CONFIG)
            config["output_dir"] = str(Path(tmp) / "run")
            partial = run_experiment(config, Path("config.json"), max_requests=2)
            self.assertEqual(partial["completed"], 2)
            self.assertFalse(partial["analysis_join_written"])
            out = Path(config["output_dir"])
            # Simulate a crash after raw append but before checkpoint/prediction sync.
            checkpoint_path = out / "checkpoint.json"
            checkpoint = json.loads(checkpoint_path.read_text())
            checkpoint["completed_request_ids"] = []
            checkpoint_path.write_text(json.dumps(checkpoint))
            (out / "predictions.jsonl").unlink()
            full = run_experiment(config, Path("config.json"))
            self.assertEqual(full["completed"], 8)
            self.assertTrue(full["analysis_join_written"])
            resumed = run_experiment(config, Path("config.json"))
            self.assertEqual(resumed["new_mock_calls"], 0)
            raw_text = (out / "raw_outputs.jsonl").read_text()
            pred_text = (out / "predictions.jsonl").read_text()
            analysis = [json.loads(line) for line in (out / "analysis_rows.jsonl").read_text().splitlines()]
            self.assertEqual(len(raw_text.splitlines()), 8)
            self.assertEqual(len(pred_text.splitlines()), 8)
            self.assertNotIn("ground_truth_answer", raw_text)
            self.assertNotIn("condition", raw_text)
            self.assertNotIn("ground_truth_answer", pred_text)
            self.assertIn("ground_truth_answer", analysis[0])
            self.assertEqual({row["condition"] for row in analysis}, {"E0", "E1", "E2", "E3"})
            self.assertEqual({row["frame_count"] for row in analysis if row["condition"] in {"E1", "E2"}}, {16})
            self.assertTrue(all(Path(path).is_file() for row in analysis for path in row["frame_paths"].split(";")))
            self.assertNotIn("frame_paths", pred_text)
            self.assertNotIn("frame_paths", raw_text)

    def test_non_mock_adapter_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = dict(BASE_CONFIG)
            config.update({"adapter": "local_qwen25_vl", "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
                           "execution_authorized": False, "local_files_only": True, "weights_path": None})
            config["output_dir"] = str(Path(tmp) / "blocked")
            with patch("src.course_engine.runner.importlib.import_module") as imported:
                with self.assertRaises(PermissionError):
                    run_experiment(config, Path("config.json"), max_requests=1)
                imported.assert_not_called()

    def test_all_real_run_gates_fail_before_any_backend_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            weights = root / "weights"
            weights.mkdir()
            pass_gate = root / "pass.json"
            fixture_bytes = b"TEST FIXTURE ONLY; not a reviewer response or judgment.\n"
            valid_reviews = []
            for code in ("TEST_REVIEWER_A", "TEST_REVIEWER_B"):
                record = {"code": code}
                for phase in ("stage1", "stage2"):
                    name = f"{code}_{phase}.txt"
                    (root / name).write_bytes(fixture_bytes)
                    record[f"{phase}_locked_path"] = name
                    record[f"{phase}_locked_sha256"] = hashlib.sha256(fixture_bytes).hexdigest()
                valid_reviews.append(record)
            pass_value = {"status": "PASS", "reviewer_count": 2,
                          "pair_eligibility": "PASS", "reviewers": valid_reviews}
            pass_gate.write_text(json.dumps(pass_value))
            pending_gate = root / "pending.json"
            pending_gate.write_text(json.dumps({"status": "PENDING", "reviewer_count": 2,
                                                "pair_eligibility": "PENDING", "reviewers": valid_reviews}))
            config = dict(BASE_CONFIG)
            config.update({"adapter": "local_qwen25_vl", "model_id": "Qwen/Qwen2.5-VL-7B-Instruct",
                           "execution_authorized": True, "local_files_only": True,
                           "weights_path": str(weights), "output_dir": str(root / "run")})
            self.assertEqual(validate_real_run_gates(config, True, pass_gate), weights.resolve())
            bad_hash_gate = root / "bad_hash.json"
            bad_hash = json.loads(json.dumps(pass_value))
            bad_hash["reviewers"][0]["stage2_locked_sha256"] = "0" * 64
            bad_hash_gate.write_text(json.dumps(bad_hash))
            cases = [
                (dict(config, execution_authorized=False), True, pass_gate),
                (dict(config, weights_path=None), True, pass_gate),
                (dict(config, weights_path=str(root / "missing")), True, pass_gate),
                (dict(config, local_files_only=False), True, pass_gate),
                (dict(config), True, None),
                (dict(config), True, pending_gate),
                (dict(config), True, bad_hash_gate),
                (dict(config), True,
                 self._write_duplicate_code_gate(root / "bad_reviewers.json", pass_value)),
            ]
            for case, cli_auth, gate_path in cases:
                with self.subTest(config=case, gate=gate_path):
                    with patch("src.course_engine.runner.importlib.import_module") as imported:
                        with self.assertRaises(PermissionError):
                            run_experiment(case, Path("config.json"), max_requests=1,
                                           authorize_real=cli_auth, reviewer_gate_file=gate_path)
                        imported.assert_not_called()

    @staticmethod
    def _write_duplicate_code_gate(path, gate):
        bad = json.loads(json.dumps(gate))
        bad["reviewers"][1]["code"] = bad["reviewers"][0]["code"]
        path.write_text(json.dumps(bad))
        return path

    def test_config_change_cannot_resume_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = dict(BASE_CONFIG)
            config["output_dir"] = str(Path(tmp) / "run")
            run_experiment(config, Path("config.json"), max_requests=1)
            changed = dict(config)
            changed["question"] = "changed question"
            with self.assertRaises(ValueError):
                run_experiment(changed, Path("config.json"))


if __name__ == "__main__":
    unittest.main()
