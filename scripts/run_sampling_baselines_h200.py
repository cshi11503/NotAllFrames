#!/usr/bin/env python3
"""Offline preflight and at-most-once launcher for frozen 114 sampling requests.

No model call occurs unless both the frozen config is explicitly enabled and
--confirm-paid-execution is supplied. Modal reports are monitoring signals,
not a provider-enforced per-run hard spend cap.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.sampling_runner import (  # noqa: E402
    MODEL_ID, MODEL_REVISION, assert_cost_guard, build_remote_allowlist,
    cost_projection, load_plan, read_jsonl, run_requests, sha256_file,
    validate_remote_allowlist, write_oracle_reuse_rows,
)

CONFIG_ENV = os.environ.get("SEEING_ENOUGH_CONFIG")
CONFIG_PATH = (Path(CONFIG_ENV) if CONFIG_ENV and Path(CONFIG_ENV).is_absolute()
               else ROOT / CONFIG_ENV if CONFIG_ENV else ROOT / "configs/sampling_baselines_h200_20261206.json")
ALLOWLIST_PATH = ROOT / "configs/sampling_baselines_h200_allowlist.json"
RATE_KEYS = {"gpu_hour_cost_h200", "cpu_hour_cost", "mem_gib_hour_cost"}


def load_config() -> dict[str, Any]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def sha_json(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def modal_json(*args: str) -> dict[str, Any]:
    cli = ROOT / ".venv-modal/bin/modal"
    if not cli.is_file():
        raise RuntimeError(f"Pinned Modal CLI missing: {cli}")
    result = subprocess.run([str(cli), *args], cwd=ROOT, text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError(f"Modal command failed ({' '.join(args)}): {result.stderr[-2000:]}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Modal command did not return JSON: {' '.join(args)}") from exc


def validate_frozen_inputs(config: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    if config["model_id"] != MODEL_ID or config["model_revision"] != MODEL_REVISION:
        raise ValueError("Frozen model identity/revision mismatch")
    if (config["dtype"], config["attention_implementation"], config["gpu"]) != ("bfloat16", "sdpa", "H200"):
        raise ValueError("Frozen precision, SDPA, or H200 configuration changed")
    if config["frame_budget"] != 16 or config["new_request_count"] != 114 or config["max_new_tokens"] != 128:
        raise ValueError("Frozen frame/request/generation budget changed")
    plan = load_plan(ROOT, config)
    if len(plan.requests) != 152 or sum(not r.oracle_reused for r in plan.requests) != 114:
        raise ValueError("Expected 152 manifest rows, including exactly 114 new calls")
    if not ALLOWLIST_PATH.is_file():
        raise FileNotFoundError("Run --prepare-allowlist before deployment")
    allowlist = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
    validate_remote_allowlist(allowlist, plan)
    # Check current source pixels and fixed size; no processor or model is loaded.
    size_bytes = 0
    resolutions: set[tuple[int, int]] = set()
    for req in plan.requests:
        if len(req.frame_paths) != 16 or len(req.frame_hashes) != 16:
            raise ValueError(f"Unexpected frame budget: {req.request_id}")
        if tuple(req.frame_indices) != tuple(sorted(set(req.frame_indices))):
            raise ValueError(f"Frame ordering is not strictly chronological: {req.request_id}")
        for path, digest in zip(req.frame_paths, req.frame_hashes):
            if sha256_file(path) != digest:
                raise ValueError(f"Image changed after frozen manifest: {path}")
            if not req.oracle_reused:
                size_bytes += path.stat().st_size
            with Image.open(path) as image:
                resolutions.add(image.size)
                if image.size != (1280, 720):
                    raise ValueError(f"Unexpected source image resolution {image.size}: {path}")
    if resolutions != {(1280, 720)}:
        raise ValueError(f"Mixed source image resolutions: {resolutions}")
    # Explicitly verify that new IDs cannot collide with the frozen primary IDs.
    primary = {r["request_id"] for r in read_jsonl(ROOT / config["primary_raw_outputs_path"])}
    new_ids = {r.request_id for r in plan.requests if not r.oracle_reused}
    if len(new_ids & primary):
        raise ValueError("Sampling request IDs collide with primary requests")
    return plan, {"resolution": [1280, 720], "unique_resolutions": len(resolutions),
                  "new_source_bytes_transferred_upper_bound": size_bytes,
                  "new_source_bytes_gib": size_bytes / 1024**3,
                  "new_request_ids": len(new_ids), "oracle_rows_reused": plan.oracle_reuse_count,
                  "manifest_sha256": plan.manifest_sha256,
                  "remote_allowlist_sha256": sha256_file(ALLOWLIST_PATH)}


def frozen_processor_reference() -> dict[str, Any]:
    path = ROOT / "outputs/expanded_primary_h200_20261205/analysis_e3_failure_mechanism/diagnostic_analysis/request_level_diagnostic_results.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    refs = [r for r in rows if int(r["frames"]) == 16]
    if not refs:
        raise ValueError("No historical 16-frame processor reference is available")
    shapes = {r["pixel_values_shape"] for r in refs}
    tokens = {int(r["vision_tokens_architecture_derived"]) for r in refs}
    ids_shapes = {r["input_ids_shape"] for r in refs}
    masks = {r["attention_mask_shape"] for r in refs}
    resolutions = {r["source_resolution"] for r in refs}
    questions = {r["question"] for r in refs}
    if (shapes != {"[76544, 1176]"} or tokens != {19136}
            or ids_shapes != {"[1, 19314]"} or masks != {"[1, 19314]"}
            or resolutions != {"[[1280, 720]]"} or len(questions) != 1
            or "avoid making contact" not in next(iter(questions))):
        raise ValueError("Historical 16-frame processor reference is not consistent")
    grid = json.loads(refs[0]["image_grid_thw"])
    failed_path = ROOT / "outputs/sampling_baselines_h200_20261206/first_failed_remote_response.json"
    if not failed_path.is_file():
        raise ValueError("No actual sampling-prompt processor reference is available yet")
    failed = json.loads(failed_path.read_text(encoding="utf-8"))
    diag = failed.get("diagnostics", {})
    shapes_actual = diag.get("processor_tensor_shapes", {})
    if (failed.get("ok") is not False
            or diag.get("input_frame_count") != 16
            or diag.get("input_image_sizes") != [[1280, 720]] * 16
            or shapes_actual.get("pixel_values") != [76544, 1176]
            or shapes_actual.get("input_ids") != [1, 19309]
            or diag.get("attention_mask_dimensions") != [1, 19309]
            or diag.get("visual_token_count") != 19136
            or diag.get("image_grid_thw") != [[1, 52, 92]] * 16
            or diag.get("model_revision") != MODEL_REVISION):
        raise ValueError("Captured sampling-prompt processor reference is inconsistent")
    return {
        "historical_16_frame_logical_negation_diagnostic": {
            "count": len(refs), "question": next(iter(questions)),
            "image_grid_thw_per_request": grid,
            "visual_token_count_architecture_derived": 19136,
            "pixel_values_shape": [76544, 1176],
            "input_ids_shape": [1, 19314],
            "attention_mask_shape": [1, 19314],
            "source_resolution": [1280, 720],
            "note": "Retained as historical comparison only; this is a different logical-negation question and is not the expected input length for sampling requests."
        },
        "sampling_prompt_pre_generation_observation": {
            "request_id": diag["request_id"], "source": str(failed_path),
            "source_sha256": sha256_file(failed_path),
            "image_grid_thw_per_request": diag["image_grid_thw"],
            "visual_token_count": diag["visual_token_count"],
            "pixel_values_shape": shapes_actual["pixel_values"],
            "input_ids_shape": shapes_actual["input_ids"],
            "attention_mask_shape": diag["attention_mask_dimensions"],
            "source_resolution": [1280, 720],
            "generation_started": False,
            "note": "Measured on the exact frozen sampling prompt and 16-frame input before generation. Model input and preprocessing were not changed."
        }
    }


def prepare_allowlist() -> dict[str, Any]:
    config = load_config()
    plan = load_plan(ROOT, config)
    expected = build_remote_allowlist(plan)
    if ALLOWLIST_PATH.exists():
        existing = json.loads(ALLOWLIST_PATH.read_text(encoding="utf-8"))
        validate_remote_allowlist(existing, plan)
    else:
        atomic_json(ALLOWLIST_PATH, expected)
    return {"path": str(ALLOWLIST_PATH), "sha256": sha256_file(ALLOWLIST_PATH),
            "request_count": 114, "fields": ["study_id", "manifest_sha256", "request_count", "requests[id].frame_count", "requests[id].frame_sha256"]}


def run_preflight(require_billing: bool = True) -> dict[str, Any]:
    config = load_config()
    plan, input_audit = validate_frozen_inputs(config)
    if sha256_file(ROOT / "configs/sampling_baselines_v1.json") != config["sampling_config_sha256"]:
        raise ValueError("Frozen sampling rule config SHA mismatch")
    if sha256_file(ROOT / "configs/expanded_contact_study_v1.json") != config["dataset_config_sha256"]:
        raise ValueError("Frozen physical-history construction config SHA mismatch")
    if sha256_file(ROOT / "configs/expanded_primary_h200_approved_20261205.json") != config["frozen_primary_execution_config_sha256"]:
        raise ValueError("Frozen primary model/execution config SHA mismatch")
    processor_reference = frozen_processor_reference()
    rates = modal_json("billing", "rates", "--json") if require_billing else {
        "gpu_hour_cost_h200": "4.99", "cpu_hour_cost": "0.04730", "mem_gib_hour_cost": "0.00800"}
    if not RATE_KEYS.issubset(rates):
        raise ValueError("Modal rate snapshot lacks required H200/CPU/memory rates")
    cost = cost_projection(config, {k: float(rates[k]) for k in RATE_KEYS})
    assert_cost_guard(config, cost)
    prior_attempt_cost = float(config.get("prior_attempt_metered_cost_usd", 0.0))
    cumulative_guard = float(config.get("cumulative_guard_threshold_usd", config["hard_incremental_limit_usd"]))
    cumulative_projected = prior_attempt_cost + float(cost["guarded_cost_usd"])
    if cumulative_projected >= cumulative_guard:
        raise ValueError(f"Cumulative operational cost guard refuses run: prior attempt plus projection ${cumulative_projected:.2f} reaches ${cumulative_guard:.2f}")
    billing = modal_json("billing", "summary", "--for", "this month", "--json") if require_billing else None
    output_dir = ROOT / config["output_dir"]
    output_dir.mkdir(parents=True, exist_ok=True)
    oracle_path = write_oracle_reuse_rows(plan, ROOT, output_dir)
    record = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "status": "LOCAL_PREFLIGHT_PASS_NO_INFERENCE",
        "course_scope": "independent Final Course Project; A3-specific requirements are not applied per researcher clarification",
        "config_sha256": sha256_file(CONFIG_PATH), "allowlist_sha256": sha256_file(ALLOWLIST_PATH),
        "manifest_audit": input_audit, "processor_reference": processor_reference,
        "model": {k: config[k] for k in ("model_id", "model_revision", "dtype", "attention_implementation", "gpu", "max_new_tokens")},
        "runtime_limits": {k: config[k] for k in ("per_request_timeout_seconds", "timeout_overrun_allowance_seconds", "startup_timeout_seconds", "scaledown_window_seconds", "max_containers", "retries")},
        "rates_usd_per_hour": {k: float(rates[k]) for k in RATE_KEYS},
        "conservative_cost_projection": cost,
        "prior_attempt_metered_cost_usd": prior_attempt_cost,
        "cumulative_guard_threshold_usd": cumulative_guard,
        "cumulative_guarded_projection_usd": cumulative_projected,
        "provider_enforced_per_run_hard_cap": False,
        "workspace_metered_before_run": float(billing["metered_cost"]) if billing and "metered_cost" in billing else None,
        "billing_scope": "workspace monthly snapshot; may lag and includes unrelated workspace activity",
        "oracle_reuse_count": plan.oracle_reuse_count,
        "oracle_reuse_path": str(oracle_path),
        "oracle_reuse_sha256": sha256_file(oracle_path),
        "new_inference_count": 114,
        "paid_execution_started": False,
    }
    journal = output_dir / "execution_records.jsonl"
    if journal.exists() and journal.stat().st_size:
        original_path = output_dir / "preflight.json"
        if not original_path.is_file():
            raise ValueError("Execution journal exists but original cost-baseline preflight is missing")
        original = json.loads(original_path.read_text(encoding="utf-8"))
        record["workspace_metered_before_run"] = original.get("workspace_metered_before_run")
        record["workspace_metered_at_resume"] = float(billing["metered_cost"]) if billing and "metered_cost" in billing else None
        record["original_preflight_sha256"] = sha256_file(original_path)
        atomic_json(output_dir / "preflight_resume.json", record)
    else:
        atomic_json(output_dir / "preflight.json", record)
    return record


def execute(resume: bool = False) -> None:
    config = load_config()
    if not config.get("execution_enabled"):
        raise SystemExit("Execution remains disabled in config. Do not enable without explicit current authorization.")
    if not os.environ.get("SEEING_ENOUGH_PAID_EXECUTION_APPROVED") == "YES_114_REQUESTS":
        raise SystemExit("Missing explicit one-run approval environment flag; no remote call sent.")
    output_dir = ROOT / config["output_dir"]
    journal_path = output_dir / "execution_records.jsonl"
    has_journal = journal_path.is_file() and journal_path.stat().st_size > 0
    if has_journal and not resume:
        raise SystemExit("Execution journal already exists. Use --resume only after inspecting the prior status; no call sent.")
    if resume and not has_journal:
        raise SystemExit("--resume requested but there is no execution journal.")
    preflight = run_preflight(require_billing=True)
    if preflight["status"] != "LOCAL_PREFLIGHT_PASS_NO_INFERENCE":
        raise SystemExit("Preflight did not pass")
    plan = load_plan(ROOT, config)
    write_oracle_reuse_rows(plan, ROOT, output_dir)
    rates = preflight["rates_usd_per_hour"]
    per_second = preflight["conservative_cost_projection"]["rate_per_hour_usd"] / 3600
    cost_guard_usd = float(config["cost_guard_threshold_usd"])
    baseline_metered = preflight.get("workspace_metered_before_run")
    started = time.monotonic()
    last_metered = {"value": baseline_metered}
    progress_path = output_dir / "cost_checkpoints.jsonl"
    prior_elapsed = 0.0
    if resume and progress_path.exists():
        previous_checkpoints = read_jsonl(progress_path)
        prior_elapsed = max((float(x.get("elapsed_seconds_before_resume", 0.0))
                             + float(x.get("elapsed_seconds", x.get("elapsed_seconds_this_invocation", 0.0)))
                             for x in previous_checkpoints), default=0.0)
    run_deadline_remaining = max(0.0, 5010.0 - prior_elapsed)
    import modal
    from course_engine.modal_app_sampling_h200 import (
        SamplingQwen25VLInference, app as sampling_app,
        lookup_committed_result,
    )
    if sampling_app.name != config["app_name"]:
        raise ValueError("Modal app name differs from the frozen execution config")
    remote = None
    lookup = None

    def current_metered_delta() -> float | None:
        if baseline_metered is None:
            return None
        if last_metered["value"] is None:
            return None
        return max(0.0, float(last_metered["value"]) - float(baseline_metered))

    def guard(remaining: int, elapsed: float) -> None:
        # Refresh provider metering every eight completed requests; protect against
        # delayed reports by taking the larger of metered delta and elapsed-rate cost.
        projected_elapsed_cost = (prior_elapsed + elapsed) * per_second
        metered = current_metered_delta()
        incurred_bound = max(projected_elapsed_cost, metered or 0.0)
        future = remaining * int(config["per_request_timeout_seconds"] + config["timeout_overrun_allowance_seconds"]) * per_second
        if remaining == 114:
            future += int(config["startup_timeout_seconds"]) * per_second
        future += int(config["scaledown_window_seconds"]) * per_second
        projected = (incurred_bound + future) * (1 + float(config["estimated_rate_buffer_fraction"])) + float(config["fixed_misc_cost_buffer_usd"])
        if projected >= cost_guard_usd:
            raise RuntimeError(f"Operational cost guard stopped before next request: estimated cumulative ${projected:.2f} >= ${cost_guard_usd:.2f}")

    completed_counter = {"n": 0}

    def progress(completed: int, elapsed: float, output: dict[str, Any]) -> None:
        completed_counter["n"] += 1
        record = {"completed": completed, "elapsed_seconds": elapsed,
                  "request_id": output["request_id"],
                  "inference_seconds": output.get("remote_diagnostics", {}).get("inference_seconds"),
                  "peak_allocated_gib": output.get("remote_diagnostics", {}).get("peak_allocated_gib"),
                  "utc": datetime.now(timezone.utc).isoformat()}
        with progress_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, sort_keys=True) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        if completed_counter["n"] % 8 == 0:
            snapshot = modal_json("billing", "summary", "--for", "this month", "--json")
            last_metered["value"] = float(snapshot["metered_cost"])
            with progress_path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({"event": "billing_snapshot", "metered_cost": last_metered["value"],
                                         "delta_from_baseline": current_metered_delta(),
                                         "utc": datetime.now(timezone.utc).isoformat()}, sort_keys=True) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
        atomic_json(output_dir / "checkpoint.json", {
            "completed_terminal_request_count": completed,
            "last_request_id": output["request_id"],
            "last_response_valid": output["response_valid"],
            "elapsed_seconds_this_invocation": elapsed,
            "elapsed_seconds_before_resume": prior_elapsed,
            "manifest_sha256": plan.manifest_sha256,
            "remote_allowlist_sha256": sha256_file(ALLOWLIST_PATH),
            "utc": datetime.now(timezone.utc).isoformat(),
        })

    def infer(payload: dict[str, Any]) -> str:
        return remote.infer.remote(payload["request_id"], payload["prompt"], payload["image_bytes"], payload["expected_hashes"])

    def lookup_text(request_id: str) -> str | None:
        return lookup.remote(request_id)

    try:
        with modal.enable_output():
            with sampling_app.run():
                remote = SamplingQwen25VLInference()
                lookup = lookup_committed_result
                result = run_requests(plan, output_dir=output_dir, infer=infer,
                                      lookup_result=lookup_text, max_wall_seconds=run_deadline_remaining,
                                      stop_before_cost_usd=cost_guard_usd,
                                      cost_per_second_usd=per_second,
                                      startup_cost_reserve_usd=(int(config["startup_timeout_seconds"]) + int(config["scaledown_window_seconds"])) * per_second,
                                      request_time_reserve_seconds=int(config["per_request_timeout_seconds"] + config["timeout_overrun_allowance_seconds"]),
                                      pre_call_guard=guard, progress_hook=progress)
        atomic_json(output_dir / "execution_status.json", {
            "status": "COMPLETE" if result["completed_new_requests"] == 114 else "INCOMPLETE",
            **result, "model_revision": MODEL_REVISION,
            "total_elapsed_seconds": prior_elapsed + time.monotonic() - started,
            "provider_enforced_per_run_hard_cap": False,
            "cost_guard_usd": cost_guard_usd,
        })
    except BaseException as exc:
        atomic_json(output_dir / "execution_status.json", {
            "status": "STOPPED", "error_type": type(exc).__name__, "error": str(exc),
            "total_elapsed_seconds": prior_elapsed + time.monotonic() - started,
            "provider_enforced_per_run_hard_cap": False,
            "cost_guard_usd": cost_guard_usd,
        })
        raise


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare-allowlist", "preflight", "run"))
    parser.add_argument("--resume", action="store_true", help="Resume only via remote committed-result lookup; never replays claimed requests")
    args = parser.parse_args()
    if args.mode == "prepare-allowlist":
        print(json.dumps(prepare_allowlist(), indent=2))
    elif args.mode == "preflight":
        print(json.dumps(run_preflight(require_billing=True), indent=2))
    else:
        execute(resume=args.resume)


if __name__ == "__main__":
    main()
