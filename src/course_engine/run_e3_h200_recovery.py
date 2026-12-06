"""One-shot, fail-closed runner for exactly the two frozen E3 OOM requests."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import modal

from src.course_engine.modal_app_e3_h200 import (
    app, CONTACT_ID, NEARMISS_ID, recover_contact_e3, recover_nearmiss_e3,
)
from src.course_engine.runner import (
    _assert_adapter_input_is_blind,
    canonical_config_bytes,
    file_sha256,
    load_requests,
    make_prompt,
    parse_response,
    validate_real_run_gates,
)

ALLOWED = {CONTACT_ID, NEARMISS_ID}
FROZEN_MANIFEST_SHA256 = "69802ba24cc23ceced4dae250232a92f7cc733ead48473fdd85872b8182e3b8f"
FROZEN_MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
FROZEN_PROMPT = "During its pass around the blue bumper, does the red puck touch it?"
FROZEN_RUN_CONFIG_SHA256 = "e1c3af1a53d6589c42d601bde871bd7ddcf31de78d4fad15a3e965d451be66c4"
FROZEN_RAW_SHA256 = "aac6094590c1f00b8323c75c48b7713c0fd23bc5c9072bbb471068e2c239b2d3"
FROZEN_PREDICTIONS_SHA256 = "49e4b4a42e19217e443c121d721512eeed7119e8074c75dec78c160b1d612dc9"
FROZEN_ANALYSIS_JOIN_SHA256 = "602cf4d93be87e405944ae965b7df190231cbf81ad5f419a2b02d3b320c24cb5"


def _append_record(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
        f.flush()


def _preflight(config_path: Path) -> tuple[dict, Path, Path, list, dict]:
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    if cfg.get("execution_authorized") is not True:
        raise PermissionError("H200 recovery blocked: config is not execution-authorized")
    if (cfg.get("gpu") != "H200" or cfg.get("attention_implementation") != "sdpa"
            or cfg.get("dtype") != "bfloat16" or cfg.get("retries") != 0):
        raise PermissionError("H200 recovery blocked: GPU, SDPA, BF16, or retry setting differs")
    if cfg.get("model_revision") != FROZEN_MODEL_REVISION:
        raise PermissionError("H200 recovery blocked: model revision mismatch")
    if cfg.get("question") != FROZEN_PROMPT or cfg.get("prompt_mode") != "core":
        raise PermissionError("H200 recovery blocked: frozen question or prompt mode mismatch")
    if cfg.get("max_new_tokens") != 128:
        raise PermissionError("H200 recovery blocked: generation setting mismatch")
    if set(cfg.get("allowed_request_ids", [])) != ALLOWED:
        raise PermissionError("H200 recovery blocked: request allowlist differs from the two E3 OOM IDs")
    execution_ids = set(cfg.get("execution_request_ids", sorted(ALLOWED)))
    if not execution_ids or not execution_ids.issubset(ALLOWED):
        raise PermissionError("H200 recovery blocked: execution IDs exceed the frozen two-request allowlist")
    if cfg.get("estimated_max_runtime_seconds") != 1320:
        raise PermissionError("H200 recovery blocked: cost-bound timeout calculation changed")
    gate_path = Path(cfg["automated_validation_gate"])
    if not gate_path.is_absolute():
        gate_path = Path.cwd() / gate_path
    validate_real_run_gates(
        cfg, True, None, automated_validation_gate_file=gate_path,
        require_local_weights=False,
    )

    manifest_path = Path(cfg["input_manifest"])
    if not manifest_path.is_absolute():
        manifest_path = Path.cwd() / manifest_path
    if file_sha256(manifest_path) != FROZEN_MANIFEST_SHA256:
        raise PermissionError("H200 recovery blocked: frozen manifest hash mismatch")
    original_dir = Path(cfg["original_output_dir"])
    if not original_dir.is_absolute():
        original_dir = Path.cwd() / original_dir
    original_raw = original_dir / "raw_outputs.jsonl"
    original_predictions = original_dir / "predictions.jsonl"
    original_join = original_dir / "analysis_rows.jsonl"
    if (file_sha256(original_raw) != FROZEN_RAW_SHA256
            or file_sha256(original_predictions) != FROZEN_PREDICTIONS_SHA256
            or file_sha256(original_join) != FROZEN_ANALYSIS_JOIN_SHA256):
        raise PermissionError("H200 recovery blocked: frozen original outputs changed")
    run_record = json.loads((original_dir / "run_config.json").read_text(encoding="utf-8"))
    original_cfg = json.loads(Path("configs/course_modal_benchmark_automated_authorized.json").read_text())
    canonical_hash = hashlib.sha256(canonical_config_bytes(original_cfg)).hexdigest()
    if canonical_hash != FROZEN_RUN_CONFIG_SHA256 or run_record.get("config_sha256") != canonical_hash:
        raise PermissionError("H200 recovery blocked: original authorized configuration changed")

    prior = [json.loads(line) for line in original_raw.read_text().splitlines() if line.strip()]
    if len(prior) != 8:
        raise PermissionError("H200 recovery blocked: original raw log is not the frozen eight-request run")
    by_id = {r.get("request_id"): r for r in prior}
    failed_ids = {
        r["request_id"] for r in prior
        if not r.get("response_valid") and r.get("error")
    }
    if failed_ids != ALLOWED:
        raise PermissionError("H200 recovery blocked: original invalid records do not match the two E3 IDs")
    if any(not r.get("response_valid") or r.get("error") for r in prior
           if r.get("request_id") not in ALLOWED):
        raise PermissionError("H200 recovery blocked: one of six successful original records changed")
    for rid in ALLOWED:
        r = by_id[rid]
        if (r.get("input_frame_count") != 32
                or r.get("prompt_sha256") != hashlib.sha256(
                    make_prompt(FROZEN_PROMPT, "core").encode()
                ).hexdigest()):
            raise PermissionError(f"H200 recovery blocked: original E3 settings mismatch for {rid}")
    if original_cfg.get("model_revision") != FROZEN_MODEL_REVISION:
        raise PermissionError("H200 recovery blocked: original run configuration does not pin the frozen revision")

    data_root = Path(cfg["data_root"])
    if not data_root.is_absolute():
        data_root = Path.cwd() / data_root
    requests, private_join = load_requests(
        data_root, manifest_path, FROZEN_PROMPT, "core"
    )
    req_by_id = {req.request_id: req for req in requests}
    join_by_id = {row["request_id"]: row for row in private_join}
    selected = []
    for rid in sorted(execution_ids):
        req = req_by_id.get(rid)
        if req is None or join_by_id[rid].get("condition") != "E3":
            raise PermissionError("H200 recovery blocked: allowlisted ID is not an E3 request")
        if join_by_id[rid].get("frame_count") != 32:
            raise PermissionError("H200 recovery blocked: E3 input is not exactly 32 frames")
        _assert_adapter_input_is_blind(req)
        if req.prompt != make_prompt(FROZEN_PROMPT, "core"):
            raise PermissionError("H200 recovery blocked: prompt bytes differ from the frozen prompt")
        payloads = [Path(path).read_bytes() for path in req.ordered_frame_paths]
        hashes = [hashlib.sha256(payload).hexdigest() for payload in payloads]
        if hashes != [file_sha256(Path(path)) for path in req.ordered_frame_paths]:
            raise PermissionError("H200 recovery blocked: local frame read changed during preflight")
        original_row = by_id[rid]
        prior_hashes = original_row.get("ordered_frame_sha256")
        if prior_hashes and prior_hashes != hashes:
            raise PermissionError("H200 recovery blocked: original frame bytes/order differ")
        selected.append((req, payloads, hashes))

    output = Path(cfg["output_dir"])
    if not output.is_absolute():
        output = Path.cwd() / output
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("H200 recovery blocked: separate output directory is not empty")
    output.mkdir(parents=True, exist_ok=True)
    recovery_hash = hashlib.sha256(canonical_config_bytes(cfg)).hexdigest()
    run_meta = {
        "status": "preflight_passed_h200_execution_pending",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "recovery_config_sha256": recovery_hash,
        "original_authorized_config_sha256": canonical_hash,
        "original_raw_sha256": FROZEN_RAW_SHA256,
        "original_predictions_sha256": FROZEN_PREDICTIONS_SHA256,
        "original_analysis_join_sha256": FROZEN_ANALYSIS_JOIN_SHA256,
        "input_manifest_sha256": FROZEN_MANIFEST_SHA256,
        "allowed_request_ids": sorted(ALLOWED),
        "execution_request_ids": sorted(execution_ids),
        "gpu": "H200",
        "attention_implementation": "sdpa",
        "dtype": "bfloat16",
        "timeout_seconds_per_worker": 480,
        "startup_timeout_seconds_per_worker": 180,
        "retries": 0,
        "fresh_worker_per_request": True,
        "model_weights_downloaded": False,
        "mock_only": False,
    }
    (output / "recovery_config.json").write_text(json.dumps(run_meta, indent=2) + "\n")
    (output / "preflight_inputs.json").write_text(json.dumps({
        rid: {"frame_count": len(payloads), "ordered_frame_sha256": hashes,
              "prompt_sha256": hashlib.sha256(req.prompt.encode()).hexdigest()}
        for req, payloads, hashes in selected
        for rid in [req.request_id]
    }, indent=2) + "\n")
    return cfg, output, original_dir, selected, run_meta


@app.local_entrypoint()
def main(config_path: str = "configs/course_modal_e3_recovery_h200.json") -> None:
    config_path = Path(config_path)
    cfg, output, _original_dir, selected, run_meta = _preflight(config_path)
    print(json.dumps({
        "event": "local_preflight_passed",
        "gpu": cfg["gpu"],
        "attention_implementation": cfg["attention_implementation"],
        "dtype": cfg["dtype"],
        "model_revision": cfg["model_revision"],
        "request_ids": [item[0].request_id for item in selected],
        "frames_per_request": [len(item[1]) for item in selected],
        "max_planned_h200_seconds": cfg["estimated_max_runtime_seconds"],
        "output_dir": str(output),
    }, indent=2), flush=True)

    raw_path = output / "recovery_attempts.jsonl"
    attempt_ids = []
    stopped_on_config_error = False
    total_started = time.monotonic()
    for req, payloads, hashes in selected:
        attempt_ids.append(req.request_id)
        function = recover_contact_e3 if req.request_id == CONTACT_ID else recover_nearmiss_e3
        started = time.monotonic()
        try:
            result = function.remote(
                req.request_id, req.prompt, payloads, cfg["model_revision"], hashes
            )
            if isinstance(result, str):
                result = json.loads(result)
            if not isinstance(result, dict):
                raise TypeError(f"Expected JSON object from remote worker, got {type(result).__name__}")
            remote_error = result.get("error")
            diagnostics = result.get("diagnostics", {})
            if result.get("ok") is not True:
                parsed = parse_response("", "core")
                error = remote_error or {"message": "remote H200 worker returned ok=false"}
            else:
                parsed = parse_response(result.get("raw_output", ""), "core")
                error = None
            record = {
                "request_id": req.request_id,
                "condition": "E3",
                "model_id": cfg["model_id"],
                "model_revision": cfg["model_revision"],
                "prompt_version": req.prompt_version,
                "prompt_sha256": hashlib.sha256(req.prompt.encode()).hexdigest(),
                "input_frame_count": len(payloads),
                "ordered_frame_sha256": hashes,
                "raw_output": result.get("raw_output", ""),
                "parsed_response": parsed.__dict__,
                "response_valid": parsed.valid,
                "error": error,
                "remote_diagnostics": diagnostics,
                "elapsed_wall_seconds": time.monotonic() - started,
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "attention_implementation": "sdpa",
                "mock_only": False,
            }
            _append_record(raw_path, record)
            print(json.dumps({
                "event": "e3_request_finished",
                "request_id": req.request_id,
                "response_valid": parsed.valid,
                "preflight_passed": diagnostics.get("preflight_passed", False),
                "gpu_name": diagnostics.get("gpu_name"),
                "gpu_total_memory_gib": diagnostics.get("gpu_total_memory_gib"),
                "peak_allocated_gib": diagnostics.get("peak_allocated_gib"),
                "peak_reserved_gib": diagnostics.get("peak_reserved_gib"),
                "elapsed_wall_seconds": record["elapsed_wall_seconds"],
                "error": error,
            }, ensure_ascii=False), flush=True)
            if not diagnostics.get("preflight_passed", False):
                stopped_on_config_error = True
                break
        except Exception as exc:
            record = {
                "request_id": req.request_id,
                "condition": "E3",
                "input_frame_count": len(payloads),
                "ordered_frame_sha256": hashes,
                "raw_output": "",
                "response_valid": False,
                "error": {
                    "error_type": type(exc).__module__ + "." + type(exc).__name__,
                    "message": str(exc),
                },
                "remote_diagnostics": None,
                "elapsed_wall_seconds": time.monotonic() - started,
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "attention_implementation": "sdpa",
                "mock_only": False,
            }
            _append_record(raw_path, record)
            print(json.dumps({
                "event": "e3_request_failed",
                "request_id": req.request_id,
                "error": record["error"],
            }, ensure_ascii=False), flush=True)
            stopped_on_config_error = True
            break

    final = {
        **run_meta,
        "status": "stopped_on_preflight_or_remote_error" if stopped_on_config_error else "both_requests_attempted",
        "attempted_request_ids": attempt_ids,
        "elapsed_wall_seconds": time.monotonic() - total_started,
        "attempt_count": len(attempt_ids),
        "stopped_on_preflight_or_remote_error": stopped_on_config_error,
        "completed_utc": datetime.now(timezone.utc).isoformat(),
    }
    (output / "recovery_status.json").write_text(json.dumps(final, indent=2) + "\n")
    print(json.dumps(final, indent=2), flush=True)
