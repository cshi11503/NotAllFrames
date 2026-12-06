#!/usr/bin/env python3
"""Frozen, resumable H200/SDPA primary run for the 19-pair expansion.

Preparation and local integrity checks are offline. --run performs one bounded
synthetic H200 compatibility request first, then the 152 authorized requests
sequentially in one worker. Requests are at-most-once: a durable start record
blocks automatic retry after interruption or error.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from course_engine.runner import (  # noqa: E402
    InferenceRequest, _assert_adapter_input_is_blind, make_prompt, parse_response,
)
from course_engine.runner import file_sha256 as sha256_file  # noqa: E402

STUDY_ROOT = ROOT / "data/synthetic_physics/expanded_contact_study_v1"
PUBLIC_MANIFEST = STUDY_ROOT / "model_visible/request_manifest.jsonl"
PRIVATE_KEY = STUDY_ROOT / "private/analysis_key.json"
DESIGN = ROOT / "configs/expanded_contact_study_v1.json"
FROZEN_CONFIG = STUDY_ROOT / "frozen_primary_config.json"
AUDIT_REPORT = ROOT / "outputs/dataset_validation/expanded_contact_study_v1_readonly_audit_20261205.json"
ORIGINAL_HUMAN_DECISION = ROOT / "data/review_returns/eligibility_decision.json"
PROTOCOL_AMENDMENT = ROOT / "docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md"
CONFIG_PATH = ROOT / "configs/expanded_primary_h200_approved_20261205.json"
ALLOWLIST_PATH = ROOT / "configs/expanded_primary_h200_allowlist.json"
GATE_PATH = ROOT / "data/validation/expanded_contact_study_v1_automated_gate_20261205.json"
OUTPUT = ROOT / "outputs/expanded_primary_h200_20261205"

MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"
QUESTION = "During its pass around the blue bumper, does the red puck touch it?"
PROMPT_MODE = "core"
MAX_NEW_TOKENS = 128
EXPECTED_FRAMES = {"E0": 1, "E1": 16, "E2": 16, "E3": 32}
GPU_RATE = 0.001386
CPU_RATE_PER_CORE = 0.0000131
MEMORY_RATE_PER_GIB = 0.00000222
H200_CPU_CORES = 4
HOST_MEMORY_GIB = 32
EFFECTIVE_RATE = GPU_RATE + H200_CPU_CORES * CPU_RATE_PER_CORE + HOST_MEMORY_GIB * MEMORY_RATE_PER_GIB
PLANNING_BUDGET_USD = 12.0
SCALEDOWN_SECONDS = 120
PER_REQUEST_TIMEOUT_SECONDS = 300


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_hash(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
        f.flush()
        import os
        os.fsync(f.fileno())


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()] if path.exists() else []


def validate_execution_journal(events: list[dict[str, Any]], raw_rows: list[dict[str, Any]],
                               known_ids: set[str]) -> tuple[set[str], dict[str, dict[str, Any]]]:
    """Validate at-most-once attempt/result records without treating a pair as duplicate."""
    starts = [e for e in events if e.get("event") == "attempt_started"]
    results = [e for e in events if e.get("event") == "result"]
    start_ids = [e.get("request_id") for e in starts]
    result_ids = [e.get("request_id") for e in results]
    if None in start_ids or None in result_ids:
        raise ValueError("Execution journal contains a row without request_id")
    if len(start_ids) != len(set(start_ids)):
        raise ValueError("Execution journal contains duplicate attempt-start records")
    if len(result_ids) != len(set(result_ids)):
        raise ValueError("Execution journal contains duplicate result records")
    attempted = set(start_ids)
    if not attempted.issubset(known_ids) or not set(result_ids).issubset(attempted):
        raise ValueError("Execution journal contains an unknown request or result without a start")
    raw_ids = [r.get("request_id") for r in raw_rows]
    if None in raw_ids or len(raw_ids) != len(set(raw_ids)):
        raise ValueError("Raw output log contains missing or duplicate request IDs")
    result_by_id = {e["request_id"]: e for e in results}
    if set(raw_ids) != set(result_by_id):
        raise ValueError("Raw log and durable execution journal disagree")
    # At-most-once semantics prohibit silently replaying a request whose durable
    # start exists but whose result was not durably recorded.
    interrupted = attempted - set(result_by_id)
    if interrupted:
        raise ValueError("Interrupted at-most-once request(s) require explicit manual disposition; refusing new calls: "
                         + ", ".join(sorted(interrupted)))
    return attempted, result_by_id


def frozen_paths() -> dict[str, Path]:
    return {
        "design": DESIGN,
        "public_manifest": PUBLIC_MANIFEST,
        "private_key": PRIVATE_KEY,
        "frozen_primary_config": FROZEN_CONFIG,
        "audit_report": AUDIT_REPORT,
        "legacy_human_decision": ORIGINAL_HUMAN_DECISION,
        "protocol_amendment": PROTOCOL_AMENDMENT,
    }


def build_input_rows() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[InferenceRequest], dict[str, dict[str, Any]]]:
    public = [json.loads(line) for line in PUBLIC_MANIFEST.read_text(encoding="utf-8").splitlines() if line.strip()]
    private = json.loads(PRIVATE_KEY.read_text(encoding="utf-8"))
    if len(public) != 152 or len(private) != 152:
        raise ValueError(f"Expected 152 public/private request rows, got {len(public)}/{len(private)}")
    public_by_id = {row["request_id"]: row for row in public}
    private_by_id = {row["request_id"]: row for row in private}
    if len(public_by_id) != 152 or len(private_by_id) != 152 or set(public_by_id) != set(private_by_id):
        raise ValueError("Duplicate or mismatched public/private request IDs")
    if any({"answer", "condition", "pair_id", "history_id"} & set(row) for row in public):
        raise ValueError("Public request manifest contains private label metadata")
    prompt = make_prompt(QUESTION, PROMPT_MODE)
    requests: list[InferenceRequest] = []
    joins: dict[str, dict[str, Any]] = {}
    for request_id in sorted(public_by_id):
        row = public_by_id[request_id]
        priv = private_by_id[request_id]
        if row.get("frame_count") != len(row.get("relative_frames", [])) or row.get("frame_count") != len(row.get("frame_sha256", [])):
            raise ValueError(f"Frozen frame count/hash list mismatch: {request_id}")
        if row.get("frame_count") != priv.get("frame_count"):
            raise ValueError(f"Public/private frame count mismatch: {request_id}")
        pair_root = ROOT / row["pair_directory"]
        ordered_paths = tuple(str((pair_root / rel).resolve()) for rel in row["relative_frames"])
        hashes = [sha256_file(Path(path)) for path in ordered_paths]
        if hashes != row["frame_sha256"]:
            raise ValueError(f"Frozen image bytes or ordering mismatch: {request_id}")
        if hashes != [sha256_file(pair_root / rel) for rel in priv["relative_frames"]]:
            raise ValueError(f"Public/private source image mismatch: {request_id}")
        req = InferenceRequest(request_id, QUESTION, ordered_paths, prompt)
        _assert_adapter_input_is_blind(req)
        serialized = json.dumps({"request_id": req.request_id, "question": req.question,
                                 "prompt": req.prompt, "prompt_version": req.prompt_version}, ensure_ascii=False).lower()
        if any(token in serialized for token in ("ground_truth", "answerability", "pair_id", "history_id", "condition=e")):
            raise ValueError("Private metadata found in serialized adapter input")
        requests.append(req)
        joins[request_id] = {
            "request_id": request_id,
            "sample_id": request_id,
            "pair_id": priv["pair_id"],
            "video_id": priv["history_id"],
            "condition": priv["condition"],
            "ground_truth_answer": priv["answer"],
            "answerability": "insufficient" if priv["condition"] in {"E0", "E1"} else "sufficient",
            "evaluation_mode": "independent",
            "frame_count": priv["frame_count"],
            "frame_paths": ";".join(ordered_paths),
        }
    if len({req.request_id for req in requests}) != 152:
        raise ValueError("Request IDs are not unique")
    return public, private, requests, joins


def validate_dataset_structure(public: list[dict[str, Any]], private: list[dict[str, Any]]) -> dict[str, Any]:
    frozen = json.loads(FROZEN_CONFIG.read_text(encoding="utf-8"))
    if frozen.get("model_inference_enabled") is not False or frozen.get("new_primary_request_count") != 152:
        raise ValueError("Frozen primary config no longer states 152 calls and inference disabled")
    if frozen.get("dataset_pair_count_including_legacy") != 20 or frozen.get("new_pair_count") != 19:
        raise ValueError("Frozen dataset scope mismatch")
    if [row["frame_count"] for row in public].count(1) != 38 or [row["frame_count"] for row in public].count(16) != 76 or [row["frame_count"] for row in public].count(32) != 38:
        raise ValueError("E0-E3 frame budget distribution mismatch")
    audit = json.loads(AUDIT_REPORT.read_text(encoding="utf-8"))
    if audit.get("passes") is not True or audit.get("pair_count") != 19 or audit.get("automated_fail_count") != 0:
        raise ValueError("Expanded read-only automated audit is not a 19-pair PASS")
    if audit.get("human_review_performed") is not False:
        raise ValueError("Expanded audit unexpectedly claims human review")
    human = json.loads(ORIGINAL_HUMAN_DECISION.read_text(encoding="utf-8"))
    if human.get("pair_eligibility") != "NO_PASS":
        raise ValueError("Legacy human-review NO-PASS is absent or changed")

    design = json.loads(DESIGN.read_text(encoding="utf-8"))
    expected_pairs = {f"P{i:03d}" for i in range(1, 20)}
    if {p["pair_id"] for p in design["pairs"]} != expected_pairs:
        raise ValueError("Frozen design does not contain precisely P001-P019")
    condition_rows_by_pair: dict[str, list[dict[str, str]]] = {}
    for pair in design["pairs"]:
        pair_root = ROOT / "data/synthetic_physics/expanded_contact_study_v1/pairs" / hashlib.sha256(
            json.dumps(pair["config"], sort_keys=True).encode()).hexdigest()[:16]
        input_manifest = pair_root / "private/input_manifest.csv"
        if not input_manifest.is_file():
            raise FileNotFoundError(input_manifest)
        import csv
        with input_manifest.open(newline="", encoding="utf-8") as f:
            condition_rows_by_pair[pair["pair_id"]] = list(csv.DictReader(f))
        rows = condition_rows_by_pair[pair["pair_id"]]
        expected_indices = pair["pre_generation_gate"]["evidence_indices"]
        per_history: dict[str, dict[str, list[dict[str, str]]]] = {}
        for row in rows:
            per_history.setdefault(row["history_id"], {}).setdefault(row["condition"], []).append(row)
        if len(per_history) != 2:
            raise ValueError(f"{pair['pair_id']} does not contain exactly two histories")
        labels = set()
        for history_id, conditions in per_history.items():
            if set(conditions) != {"E0", "E1", "E2", "E3"}:
                raise ValueError(f"{pair['pair_id']}/{history_id} is missing a frozen condition")
            history_labels = {r["answer"] for group in conditions.values() for r in group}
            if len(history_labels) != 1:
                raise ValueError(f"{pair['pair_id']}/{history_id} has inconsistent simulator labels")
            labels.update(history_labels)
            for condition, group in conditions.items():
                ordered = sorted(group, key=lambda x: int(x["source_frame_index"]))
                actual_indices = [int(r["source_frame_index"]) for r in ordered]
                if actual_indices != expected_indices[condition]:
                    raise ValueError(f"{pair['pair_id']}/{condition} differs from its frozen per-pair indices")
                if len(ordered) != EXPECTED_FRAMES[condition]:
                    raise ValueError(f"{pair['pair_id']}/{condition} has an unexpected frame budget")
        if labels != {"yes", "no"}:
            raise ValueError(f"{pair['pair_id']} does not have opposite physical-history labels")
        histories = list(per_history.values())
        for condition in ("E0", "E1", "E2", "E3"):
            first = sorted(histories[0][condition], key=lambda x: int(x["source_frame_index"]))
            second = sorted(histories[1][condition], key=lambda x: int(x["source_frame_index"]))
            if [r["source_frame_index"] for r in first] != [r["source_frame_index"] for r in second]:
                raise ValueError(f"{pair['pair_id']}/{condition} indices differ across histories")
        yes_history = next(history for history, conditions in per_history.items()
                           if next(iter(conditions.values()))[0]["answer"] == "yes")
        contact_e2 = sorted(per_history[yes_history]["E2"], key=lambda x: int(x["source_frame_index"]))
        event_start = float(contact_e2[0]["event_start_seconds"])
        event_end = float(contact_e2[0]["event_end_seconds"])
        contact_start = event_start + 0.2 * (event_end - event_start)
        contact_end = event_start + 0.8 * (event_end - event_start)
        contact_sample_times = [float(r["timestamp_seconds"]) for r in contact_e2]
        if not any(contact_start - 1e-8 <= t <= contact_end + 1e-8 for t in contact_sample_times):
            raise ValueError(f"{pair['pair_id']} E2 does not sample the analytic contact interval")
    expected_ids = {r["request_id"] for r in public}
    if expected_ids != {r["request_id"] for r in private}:
        raise ValueError("Request ID sets disagree")
    conditions = {condition: sum(1 for r in private if r["condition"] == condition) for condition in ("E0", "E1", "E2", "E3")}
    if conditions != {c: 38 for c in conditions}:
        raise ValueError(f"Expected 38 requests per condition, got {conditions}")
    return {"pair_count": 19, "history_count": 38, "request_count": 152,
            "condition_request_counts": conditions,
            "frame_count_distribution": {str(n): sum(r["frame_count"] == n for r in public) for n in (1, 16, 32)},
            "total_frames": sum(r["frame_count"] for r in public),
            "total_image_bytes": sum((ROOT / r["pair_directory"] / rel).stat().st_size
                                     for r in public for rel in r["relative_frames"]),
            "legacy_human_review_decision": "NO_PASS",
            "expanded_human_review_performed": False}


def generate_gate_and_allowlist(public: list[dict[str, Any]], private: list[dict[str, Any]], joins: dict[str, dict[str, Any]]) -> dict[str, Any]:
    audit = json.loads(AUDIT_REPORT.read_text(encoding="utf-8"))
    checks = {"nineteen_pair_readonly_audit": "PASS",
              "simulator_labels_and_event_geometry": "PASS",
              "matched_initial_final_and_E0_E1_identity": "PASS",
              "equal_E1_E2_budget_and_event_coverage": "PASS",
              "render_integrity_frame_order_and_hashes": "PASS",
              "label_free_model_visible_manifest": "PASS",
              "original_human_NO_PASS_preserved": "PASS"}
    gate = {
        "gate_type": "simulator_grounded_expanded_automated_validation",
        "automated_status": "PASS",
        "exploratory_scope": True,
        "pair_count": 19,
        "history_count": 38,
        "request_count": 152,
        "request_ids": sorted(r["request_id"] for r in public),
        "request_ids_sha256": hashlib.sha256("\n".join(sorted(r["request_id"] for r in public)).encode()).hexdigest(),
        "public_manifest_sha256": sha256_file(PUBLIC_MANIFEST),
        "private_analysis_key_sha256": sha256_file(PRIVATE_KEY),
        "design_sha256": sha256_file(DESIGN),
        "frozen_primary_config_sha256": sha256_file(FROZEN_CONFIG),
        "read_only_audit_report_sha256": sha256_file(AUDIT_REPORT),
        "automated_checks": checks,
        "failed_checks": [],
        "not_established_automatically": ["human answerability", "absence of every trajectory-based visual shortcut"],
        "remaining_human_review_concerns": ["Legacy review eligibility remains NO_PASS", "Expanded independent human review has not occurred", "Possible path-shape shortcut in E2/E3 is not ruled out"],
        "original_human_decision": "NO_PASS",
        "original_human_decision_sha256": sha256_file(ORIGINAL_HUMAN_DECISION),
        "protocol_amendment_sha256": sha256_file(PROTOCOL_AMENDMENT),
        "human_review_pass_required": False,
        "original_human_decision_preserved": True,
        "human_review_performed": False,
        "model_inference_performed_at_gate_creation": False,
        "legacy_reviewer_submissions_and_hashes_preserved": True,
        "legacy_two_shortcut_flags_preserved": True,
        "audit_asserted_pair_count": audit["pair_count"],
    }
    allowlist = {"study_id": "seeing-enough-contact-v1", "design_sha256": gate["design_sha256"],
                 "public_manifest_sha256": gate["public_manifest_sha256"], "request_count": 152,
                 "requests": {r["request_id"]: {"frame_count": r["frame_count"], "frame_sha256": r["frame_sha256"]}
                              for r in public}}
    atomic_json(GATE_PATH, gate)
    atomic_json(ALLOWLIST_PATH, allowlist)
    return {"gate_path": str(GATE_PATH), "gate_sha256": sha256_file(GATE_PATH),
            "allowlist_path": str(ALLOWLIST_PATH), "allowlist_sha256": sha256_file(ALLOWLIST_PATH),
            "request_ids_sha256": gate["request_ids_sha256"]}


def make_config() -> dict[str, Any]:
    return {
        "study_id": "seeing-enough-contact-v1",
        "design_version": "1.0.0",
        "execution_authorized": True,
        "authorization_scope": "152 expanded primary requests plus one synthetic-only H200 compatibility smoke request; no sampling baselines",
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "dtype": "bfloat16",
        "attention_implementation": "sdpa",
        "gpu": "H200",
        "minimum_gpu_memory_gib": 130,
        "app_name": "seeing-enough-expanded-primary-h200-sdpa",
        "class_name": "ExpandedQwen25VLInference",
        "volume_name": "seeing-enough-qwen-cache",
        "prompt_mode": PROMPT_MODE,
        "question": QUESTION,
        "max_new_tokens": MAX_NEW_TOKENS,
        "preprocessing": "frozen Qwen2.5-VL processor plus qwen-vl-utils process_vision_info; ordered RGB images at source resolution",
        "evaluation_mode": "independent_E0_E3",
        "request_count": 152,
        "requests_per_condition": 38,
        "retry_limit": 0,
        "max_workers": 1,
        "sequential": True,
        "timeout_seconds_per_request": PER_REQUEST_TIMEOUT_SECONDS,
        "startup_timeout_seconds": 900,
        "scaledown_window_seconds": SCALEDOWN_SECONDS,
        "planning_budget_usd_not_enforced": PLANNING_BUDGET_USD,
        "effective_list_rate_usd_per_second_assumption": EFFECTIVE_RATE,
        "frame_count_distribution": {"1": 38, "16": 76, "32": 38},
        "legacy_pilot_rerun": False,
        "sampling_baselines_included": False,
        "human_review_gate": "exploratory automated validation amendment; legacy NO_PASS preserved",
    }


def prepare() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[InferenceRequest], dict[str, dict[str, Any]], dict[str, Any]]:
    public, private, requests, joins = build_input_rows()
    structural = validate_dataset_structure(public, private)
    gate = generate_gate_and_allowlist(public, private, joins)
    config = make_config()
    config["frozen_file_hashes"] = {name: sha256_file(path) for name, path in frozen_paths().items()}
    config["automated_gate_sha256"] = gate["gate_sha256"]
    config["request_allowlist_sha256"] = gate["allowlist_sha256"]
    config["request_ids_sha256"] = gate["request_ids_sha256"]
    config["config_sha256"] = canonical_hash(config)
    if CONFIG_PATH.exists():
        if json.loads(CONFIG_PATH.read_text(encoding="utf-8")) != config:
            raise FileExistsError(f"Frozen H200 config exists and differs: {CONFIG_PATH}")
    else:
        atomic_json(CONFIG_PATH, config)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    run_meta = {"status": "offline_preflight_passed_gpu_smoke_pending", "created_utc": datetime.now(timezone.utc).isoformat(),
                "structural_preflight": structural, "config_sha256": config["config_sha256"],
                "request_ids_sha256": gate["request_ids_sha256"],
                "manifest_sha256": gate["gate_sha256"], "model_id": MODEL_ID,
                "model_revision": MODEL_REVISION, "dtype": "bfloat16", "attention": "sdpa",
                "legacy_human_review": "NO_PASS", "expanded_human_review_performed": False,
                "gpu_execution_started": False}
    status_path = OUTPUT / "execution_status.json"
    if status_path.exists():
        prior = json.loads(status_path.read_text(encoding="utf-8"))
        if prior.get("config_sha256") != config["config_sha256"]:
            raise ValueError("Existing output belongs to a different frozen config")
    else:
        atomic_json(status_path, run_meta)
    return public, private, requests, joins, {"structural": structural, "gate": gate, "config": config, "run_meta": run_meta}


def smoke_images(count: int = 32) -> list[bytes]:
    """Create unrelated, deterministic 1280x720 synthetic puck/bumper frames."""
    from io import BytesIO
    payloads = []
    width, height = 1280, 720
    cx, cy, bumper_r, puck_r = 640, 360, 64, 36
    for i in range(count):
        image = Image.new("RGB", (width, height), (235, 232, 220))
        draw = ImageDraw.Draw(image)
        draw.line((40, 620, 1240, 620), fill=(125, 120, 108), width=3)
        draw.ellipse((cx-bumper_r, cy-bumper_r, cx+bumper_r, cy+bumper_r), fill=(45, 93, 142), outline=(25, 50, 78), width=4)
        phase = i / (count - 1)
        x = round(260 + phase * 760)
        y = round(cy - 100 * math.sin(math.pi * phase))
        draw.ellipse((x-puck_r, y-puck_r, x+puck_r, y+puck_r), fill=(204, 76, 65), outline=(120, 35, 30), width=4)
        stream = BytesIO()
        image.save(stream, format="PNG", optimize=True)
        payloads.append(stream.getvalue())
    return payloads


def parse_remote(value: str) -> dict[str, Any]:
    if not isinstance(value, str):
        raise TypeError(f"Expected JSON string from remote worker; got {type(value).__name__}")
    result = json.loads(value)
    if not isinstance(result, dict):
        raise TypeError("Remote worker returned non-object JSON")
    return result


def verify_runtime_and_smoke(result: dict[str, Any], ordered_hashes: list[str]) -> dict[str, Any]:
    diag = result.get("diagnostics", {})
    checks = {
        "preflight_passed": diag.get("preflight_passed") is True,
        "cuda_available": diag.get("cuda_available") is True,
        "bf16_supported": diag.get("bf16_supported") is True,
        "model_parameter_dtype": diag.get("model_parameter_dtype") == "torch.bfloat16",
        "resolved_text_attention": diag.get("resolved_text_attention") == "sdpa",
        "visual_forward_uses_sdpa": diag.get("visual_forward_uses_sdpa") is True,
        "model_revision": diag.get("model_revision") == MODEL_REVISION,
        "gpu_name_contains_H200": "H200" in str(diag.get("gpu_name")),
        "gpu_memory_at_least_130_gib": isinstance(diag.get("gpu_total_memory_gib"), (int, float))
        and diag.get("gpu_total_memory_gib", 0) >= 130,
        "synthetic_frame_integrity_and_order": diag.get("received_frame_sha256") == ordered_hashes,
        "remote_smoke_ok": result.get("ok") is True,
    }
    parsed = parse_response(result.get("raw_output", ""), PROMPT_MODE) if result.get("ok") else None
    checks["parse_valid"] = bool(parsed and parsed.valid)
    failed = {k: v for k, v in checks.items() if v is not True}
    if failed:
        raise RuntimeError(f"H200 compatibility smoke failed: {failed}; result={result}")
    return {"status": "PASS", "input_kind": "synthetic_only_not_benchmark",
            "frame_count": len(ordered_hashes), "frame_resolution": [1280, 720],
            "ordered_frame_sha256": ordered_hashes, "raw_output": result["raw_output"],
            "parsed_response": parsed.__dict__, "checks": checks, "diagnostics": diag}


def run_primary(public: list[dict[str, Any]], requests: list[InferenceRequest], joins: dict[str, dict[str, Any]],
                prep: dict[str, Any], *, smoke_only: bool = False) -> None:
    import modal

    config = prep["config"]
    records_path = OUTPUT / "execution_records.jsonl"
    raw_path = OUTPUT / "raw_outputs.jsonl"
    checkpoint_path = OUTPUT / "checkpoint.json"
    saved_config = OUTPUT / "run_config.json"
    if saved_config.exists():
        if json.loads(saved_config.read_text()).get("config_sha256") != config["config_sha256"]:
            raise ValueError("Refusing resume with a changed config")
    else:
        atomic_json(saved_config, {"config_sha256": config["config_sha256"], "config": config})
    events = load_jsonl(records_path)
    known_ids = {r.request_id for r in requests}
    raw_rows = load_jsonl(raw_path)
    attempted, result_by_id = validate_execution_journal(events, raw_rows, known_ids)
    if len(attempted) == 152:
        print("All 152 IDs are already attempted; nothing will be resent.", flush=True)
        return

    deployed = modal.Cls.from_name(config["app_name"], config["class_name"])
    remote = deployed()
    start_wall = time.monotonic()
    start_time = datetime.now(timezone.utc).isoformat()
    prior_status = json.loads((OUTPUT / "execution_status.json").read_text(encoding="utf-8"))
    prior_cost = float(prior_status.get(
        "estimated_metered_cost_usd_including_scale",
        prior_status.get("estimated_cost_usd_including_scale",
                         prior_status.get("prior_incurred_metered_cost_usd", 0.0)),
    ))
    smoke_path = OUTPUT / "compatibility_smoke.json"
    if smoke_path.exists():
        smoke = json.loads(smoke_path.read_text(encoding="utf-8"))
        if smoke.get("status") != "PASS" or smoke.get("allowlist_sha256") != config["request_allowlist_sha256"]:
            raise ValueError("Existing compatibility record is not a passing check for this exact run")
        print("Reusing prior passing synthetic smoke; no second smoke request.", flush=True)
    else:
        payloads = smoke_images()
        ordered_hashes = [sha256_bytes(x) for x in payloads]
        smoke_started = time.monotonic()
        try:
            result = parse_remote(remote.smoke_infer.remote(make_prompt(QUESTION, PROMPT_MODE), payloads, ordered_hashes))
            smoke = verify_runtime_and_smoke(result, ordered_hashes)
            smoke.update({"created_utc": datetime.now(timezone.utc).isoformat(),
                          "wall_seconds": time.monotonic() - smoke_started,
                          "allowlist_sha256": config["request_allowlist_sha256"],
                          "model_revision": MODEL_REVISION, "dtype": "bfloat16", "attention": "sdpa"})
            atomic_json(smoke_path, smoke)
            print(json.dumps({"event": "compatibility_smoke_passed", "frame_count": 32,
                              "gpu_name": smoke["diagnostics"].get("gpu_name"),
                              "total_memory_gib": smoke["diagnostics"].get("gpu_total_memory_gib"),
                              "model_revision": smoke["diagnostics"].get("model_revision"),
                              "dtype": smoke["diagnostics"].get("model_parameter_dtype"),
                              "text_attention": smoke["diagnostics"].get("resolved_text_attention"),
                              "visual_sdpa": smoke["diagnostics"].get("visual_forward_uses_sdpa"),
                              "inference_seconds": smoke["diagnostics"].get("inference_seconds"),
                              "peak_allocated_gib": smoke["diagnostics"].get("peak_allocated_gib"),
                              "peak_reserved_gib": smoke["diagnostics"].get("peak_reserved_gib"),
                              "raw_output": smoke["raw_output"]}, ensure_ascii=False), flush=True)
        except BaseException as exc:
            fail = {"status": "FAIL", "event": "compatibility_smoke_failed",
                    "error_type": type(exc).__module__ + "." + type(exc).__name__,
                    "message": str(exc), "traceback": traceback.format_exc(),
                    "remote_result": locals().get("result"),
                    "created_utc": datetime.now(timezone.utc).isoformat()}
            atomic_json(OUTPUT / "compatibility_smoke_failed.json", fail)
            atomic_json(OUTPUT / "execution_status.json", {
                **prep["run_meta"], "status": "stopped_on_compatibility_smoke_failure",
                "config_sha256": config["config_sha256"], "smoke_failure": fail,
                "gpu_execution_started": True,
            })
            raise

    if smoke_only:
        status = {
            **prep["run_meta"], "status": "compatibility_smoke_passed_primary_pending",
            "config_sha256": config["config_sha256"],
            "compatibility_smoke_path": str(smoke_path),
            "compatibility_smoke_inference_seconds": smoke["diagnostics"].get("inference_seconds"),
            "compatibility_smoke_peak_allocated_gib": smoke["diagnostics"].get("peak_allocated_gib"),
            "compatibility_smoke_peak_reserved_gib": smoke["diagnostics"].get("peak_reserved_gib"),
            "primary_requests_started": 0,
            "gpu_execution_started": True,
            "provider_enforced_cap": False,
        }
        atomic_json(OUTPUT / "execution_status.json", status)
        print(json.dumps(status, indent=2), flush=True)
        return

    # Smoke has passed; future requests are strictly sequential. Project the full
    # remainder against the approved $12 planning amount before each one.
    by_id_public = {r["request_id"]: r for r in public}
    by_id_req = {r.request_id: r for r in requests}
    remaining_ids = [r.request_id for r in requests if r.request_id not in attempted]
    if len(remaining_ids) != 152 - len(attempted):
        raise ValueError("Frozen manifest and attempt ledger differ")
    per_frame_seconds = {1: 3.63, 16: 25.57, 32: 65.76}
    first_call_epoch = start_wall
    last_memory = smoke["diagnostics"].get("peak_allocated_gib")
    for index, request_id in enumerate(remaining_ids):
        remaining = remaining_ids[index:]
        raw_remaining = sum(per_frame_seconds[by_id_public[rid]["frame_count"]] for rid in remaining)
        projected_billable_seconds = (
            (time.monotonic() - first_call_epoch)
            + raw_remaining * 1.30
            + len(remaining) * 2.0
            + SCALEDOWN_SECONDS
        )
        projected_cost = prior_cost + projected_billable_seconds * EFFECTIVE_RATE
        if projected_cost > PLANNING_BUDGET_USD:
            status = {**prep["run_meta"], "status": "stopped_projected_budget_exceeded",
                      "config_sha256": config["config_sha256"], "attempted_count": len(attempted),
                      "remaining_count": len(remaining), "projected_cost_usd": projected_cost,
                      "planning_budget_usd": PLANNING_BUDGET_USD,
                      "provider_enforced_cap": False}
            atomic_json(OUTPUT / "execution_status.json", status)
            print(json.dumps(status, indent=2), flush=True)
            return

        request = by_id_req[request_id]
        public_row = by_id_public[request_id]
        hashes = list(public_row["frame_sha256"])
        payloads = [Path(path).read_bytes() for path in request.ordered_frame_paths]
        if [sha256_bytes(x) for x in payloads] != hashes:
            raise ValueError(f"Input changed after preflight: {request_id}")
        _assert_adapter_input_is_blind(request)
        started_utc = datetime.now(timezone.utc).isoformat()
        append_jsonl(records_path, {"event": "attempt_started", "request_id": request_id,
                                    "started_utc": started_utc, "frame_count": len(payloads),
                                    "ordered_frame_sha256": hashes,
                                    "prompt_sha256": sha256_bytes(request.prompt.encode()),
                                    "config_sha256": config["config_sha256"]})
        attempted.add(request_id)
        one_started = time.monotonic()
        remote_error = None
        try:
            response = parse_remote(remote.infer.remote(request_id, request.prompt, payloads, hashes))
            if response.get("ok") is not True:
                remote_error = response.get("error") or {"error_type": "RemoteError", "message": "Remote worker returned ok=false"}
                raw = ""
                parsed = parse_response("", PROMPT_MODE)
                diag = response.get("diagnostics", {})
            else:
                raw = response.get("raw_output", "")
                parsed = parse_response(raw, PROMPT_MODE)
                diag = response.get("diagnostics", {})
                if diag.get("request_id") != request_id or diag.get("received_frame_sha256") != hashes:
                    remote_error = {"error_type": "RemoteIntegrityError", "message": "Remote response request/hash audit mismatch"}
                    parsed = parse_response("", PROMPT_MODE)
                    raw = ""
        except BaseException as exc:
            remote_error = {"error_type": type(exc).__module__ + "." + type(exc).__name__,
                            "message": str(exc), "traceback": traceback.format_exc()}
            parsed = parse_response("", PROMPT_MODE)
            raw = ""
            diag = {}
        elapsed = time.monotonic() - one_started
        record = {
            "event": "result", "request_id": request_id,
            "condition": joins[request_id]["condition"],
            "pair_id": joins[request_id]["pair_id"],
            "history_id": joins[request_id]["video_id"],
            "model_id": MODEL_ID, "model_revision": MODEL_REVISION,
            "prompt_version": request.prompt_version,
            "prompt_sha256": sha256_bytes(request.prompt.encode()),
            "input_frame_count": len(payloads), "ordered_frame_sha256": hashes,
            "raw_output": raw, "parsed_response": parsed.__dict__,
            "answer": parsed.answer, "response_valid": parsed.valid and remote_error is None,
            "error": remote_error or parsed.parse_error,
            "remote_diagnostics": diag, "elapsed_wall_seconds": elapsed,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "attention_implementation": "sdpa", "dtype": "bfloat16", "gpu": "H200",
            "mock_only": False, "synthetic_smoke": False,
            "projected_cost_before_request_usd": projected_cost,
        }
        append_jsonl(records_path, record)
        # The analysis raw log contains exactly one completed row per request;
        # private labels are joined only later by the offline analysis script.
        append_jsonl(raw_path, {k: v for k, v in record.items() if k != "event"})
        atomic_json(checkpoint_path, {
            "config_sha256": config["config_sha256"],
            "attempted_request_ids": sorted(attempted),
            "completed_response_count": sum(1 for e in load_jsonl(records_path) if e.get("event") == "result"),
            "last_request_id": request_id,
            "resume_policy": "at-most-once; started-without-result IDs are never resent automatically",
        })
        elapsed_total = time.monotonic() - first_call_epoch
        actual_estimated_meter = prior_cost + (elapsed_total + SCALEDOWN_SECONDS) * EFFECTIVE_RATE
        atomic_json(OUTPUT / "execution_status.json", {
            **prep["run_meta"], "status": "running_primary_requests",
            "config_sha256": config["config_sha256"],
            "attempted_count": len(attempted), "completed_response_count": len(raw_rows) + 1,
            "remaining_count": 152-len(attempted),
            "estimated_metered_cost_usd_including_scale": actual_estimated_meter,
            "planning_budget_usd": PLANNING_BUDGET_USD,
            "provider_enforced_cap": False,
            "last_request_id": request_id,
        })
        mem = diag.get("peak_allocated_gib")
        last_memory = mem if mem is not None else last_memory
        print(json.dumps({
            "event": "expanded_primary_request_finished",
            "request_id": request_id,
            "request_index": len(attempted), "expected_total": 152,
            "frame_count": len(payloads), "response_valid": record["response_valid"],
            "answer": parsed.answer, "elapsed_wall_seconds": elapsed,
            "gpu_name": diag.get("gpu_name"), "peak_allocated_gib": mem,
            "peak_reserved_gib": diag.get("peak_reserved_gib"),
            "estimated_current_meter_usd_including_final_scale": actual_estimated_meter,
            "projected_total_usd_before_this_request": projected_cost,
            "error": remote_error,
        }, ensure_ascii=False), flush=True)
        if remote_error is not None:
            status = {**prep["run_meta"], "status": "stopped_on_remote_execution_or_integrity_failure",
                      "config_sha256": config["config_sha256"], "attempted_count": len(attempted),
                      "remaining_count": 152-len(attempted), "last_request_id": request_id,
                      "error": remote_error, "estimated_cost_usd_including_scale": actual_estimated_meter,
                      "provider_enforced_cap": False}
            atomic_json(OUTPUT / "execution_status.json", status)
            return

    total_wall = time.monotonic() - first_call_epoch
    estimated_cost = prior_cost + (total_wall + SCALEDOWN_SECONDS) * EFFECTIVE_RATE
    final_status = {
        **prep["run_meta"], "status": "all_152_requests_attempted",
        "created_utc": start_time, "completed_utc": datetime.now(timezone.utc).isoformat(),
        "config_sha256": config["config_sha256"], "attempted_count": len(attempted),
        "response_count": len(load_jsonl(raw_path)), "missing_or_invalid_count": sum(
            not r.get("response_valid", False) for r in load_jsonl(raw_path)),
        "runtime_since_first_smoke_seconds": total_wall,
        "estimated_metered_cost_usd_including_scale": estimated_cost,
        "cost_estimate_basis": "wall-clock × current published H200+4-core+32GiB list-rate assumption; reconcile with Modal usage meter",
        "last_peak_allocated_gib": last_memory,
        "planning_budget_usd": PLANNING_BUDGET_USD,
        "provider_enforced_cap": False,
        "gpu_execution_started": True,
        "max_containers": 1, "retries": 0,
        "legacy_human_review": "NO_PASS preserved",
        "expanded_human_validation": "not performed",
    }
    atomic_json(OUTPUT / "execution_status.json", final_status)
    print(json.dumps(final_status, indent=2), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", help="Verify frozen data and write the bound gate/config; no GPU calls")
    parser.add_argument("--smoke-only", action="store_true", help="Run only the synthetic H200 compatibility check; no benchmark request IDs")
    parser.add_argument("--run-primary", action="store_true", help="Run synthetic GPU smoke, then up to the 152 at-most-once primary requests")
    args = parser.parse_args()
    if sum((args.prepare_only, args.smoke_only, args.run_primary)) != 1:
        parser.error("Choose exactly one of --prepare-only, --smoke-only, or --run-primary")
    public, private, requests, joins, prep = prepare()
    print(json.dumps({"event": "expanded_h200_offline_preflight_passed",
                      "structural": prep["structural"], "gate": prep["gate"],
                      "config_sha256": prep["config"]["config_sha256"],
                      "execution_mode": ("GPU smoke only" if args.smoke_only else
                                         "GPU smoke + real inference" if args.run_primary else "offline only")}, indent=2), flush=True)
    if args.smoke_only or args.run_primary:
        run_primary(public, requests, joins, prep, smoke_only=args.smoke_only)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
