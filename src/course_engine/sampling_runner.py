"""Offline-first, at-most-once orchestration for the frozen 114-call sampler study.

The planner keeps ground truth and strategy metadata local. The remote payload is
strictly limited to an opaque request ID, the frozen prompt, ordered image bytes,
and hashes. Real Modal calls are only available through the explicit CLI gate.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

from .runner import make_prompt, parse_response

STRATEGIES = {"uniform", "random", "motion_based"}
MODEL_ID = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_jsonl(path: Path) -> str:
    return sha256_file(path)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise FileNotFoundError(path)
    rows = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSONL {path}:{n}") from exc
    return rows


def append_jsonl_durable(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


@dataclass(frozen=True)
class PlannedRequest:
    request_id: str
    strategy: str
    pair_id: str
    history_id: str
    frame_indices: tuple[int, ...]
    timestamps: tuple[float, ...]
    frame_paths: tuple[Path, ...]
    frame_hashes: tuple[str, ...]
    ground_truth: str
    oracle_reused: bool = False
    primary_e2_request_id: str | None = None

    def remote_payload(self, prompt: str) -> dict[str, Any]:
        """The only fields permitted to cross the model boundary."""
        return {
            "request_id": self.request_id,
            "prompt": prompt,
            "image_bytes": [path.read_bytes() for path in self.frame_paths],
            "expected_hashes": list(self.frame_hashes),
        }


@dataclass(frozen=True)
class SamplingPlan:
    requests: tuple[PlannedRequest, ...]
    prompt: str
    manifest_sha256: str
    oracle_reuse_count: int


def build_remote_allowlist(plan: SamplingPlan) -> dict[str, Any]:
    """Create a label-free server-side allowlist for exactly the 114 new calls."""
    requests = [r for r in plan.requests if not r.oracle_reused]
    if len(requests) != 114 or len({r.request_id for r in requests}) != 114:
        raise ValueError("Cannot build remote allowlist: expected 114 unique new requests")
    return {
        "study_id": "sampling-baselines-v1",
        "manifest_sha256": plan.manifest_sha256,
        "request_count": 114,
        "requests": {
            r.request_id: {"frame_count": 16, "frame_sha256": list(r.frame_hashes)}
            for r in requests
        },
    }


def validate_remote_allowlist(allowlist: dict[str, Any], plan: SamplingPlan) -> None:
    if allowlist != build_remote_allowlist(plan):
        raise ValueError("Remote allowlist differs from the frozen label-free 114-request plan")


def write_oracle_reuse_rows(plan: SamplingPlan, root: Path, output_dir: Path) -> Path:
    """Write local-only Oracle rows by reusing valid primary E2 outputs."""
    primary = {r["request_id"]: r for r in read_jsonl(root / "outputs/expanded_primary_h200_20261205/raw_outputs.jsonl")}
    out = output_dir / "oracle_reused_e2.jsonl"
    rows: list[dict[str, Any]] = []
    for req in plan.requests:
        if not req.oracle_reused:
            continue
        source = primary.get(req.primary_e2_request_id or "")
        if not source or source.get("request_id") != req.request_id or not source.get("response_valid"):
            raise ValueError(f"Oracle source is not a valid frozen E2 response: {req.request_id}")
        if source.get("ordered_frame_sha256") != list(req.frame_hashes):
            raise ValueError(f"Oracle frame hashes mismatch: {req.request_id}")
        rows.append({
            "request_id": req.request_id, "strategy": "oracle_event_aware",
            "pair_id": req.pair_id, "history_id": req.history_id,
            "ground_truth": req.ground_truth, "answer": source["parsed_response"]["answer"],
            "response_valid": True,
            "correct": source["parsed_response"]["answer"] == req.ground_truth,
            "reused_primary_e2_request_id": req.primary_e2_request_id,
            "primary_raw_output_sha256": hashlib.sha256(source["raw_output"].encode()).hexdigest(),
            "raw_output": source["raw_output"], "source_model_revision": source.get("model_revision"),
            "source_dtype": source.get("dtype"),
            "source_attention_implementation": source.get("attention_implementation"),
        })
    if len(rows) != 38:
        raise ValueError("Oracle E2 reuse did not produce exactly 38 rows")
    if out.exists():
        if read_jsonl(out) != rows:
            raise ValueError("Existing Oracle reuse artifact differs from frozen E2; refusing overwrite")
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(out.suffix + ".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, out)
    return out


def load_plan(root: Path, config: dict[str, Any]) -> SamplingPlan:
    """Validate frozen manifests, source files, labels, and exact E2 reuse."""
    manifest_path = root / config["manifest_path"]
    private_map_path = root / config["private_frame_map_path"]
    primary_raw_path = root / config["primary_raw_outputs_path"]
    key_path = root / config["private_analysis_key_path"]
    for path in (manifest_path, private_map_path, primary_raw_path, key_path):
        if not path.is_file():
            raise FileNotFoundError(path)
    manifest_hash = sha256_jsonl(manifest_path)
    private_hash = sha256_jsonl(private_map_path)
    if manifest_hash != config["manifest_sha256"]:
        raise ValueError("Frozen sampling public manifest SHA-256 mismatch")
    if private_hash != config["private_frame_map_sha256"]:
        raise ValueError("Frozen private frame map SHA-256 mismatch")

    public_rows = read_jsonl(manifest_path)
    private_rows = read_jsonl(private_map_path)
    if len(public_rows) != 152 or len(private_rows) != 152:
        raise ValueError("Expected 152 rows including 38 Oracle E2 reuse rows")
    public_by_id = {r["request_id"]: r for r in public_rows}
    private_by_id = {r["request_id"]: r for r in private_rows}
    if len(public_by_id) != 152 or set(public_by_id) != set(private_by_id):
        raise ValueError("Sampling public/private request IDs are duplicated or mismatched")
    forbidden = {"answer", "ground_truth", "label", "event_window", "event_window_seconds", "simulator_state"}
    if any(forbidden.intersection(row) for row in public_rows):
        raise ValueError("Public sampling manifest contains privileged labels or event data")

    new_rows = [r for r in public_rows if r.get("request_kind") == "new_inference"]
    reuse_rows = [r for r in public_rows if r.get("request_kind") == "reuse_primary_E2"]
    if len(new_rows) != 114 or len(reuse_rows) != 38:
        raise ValueError(f"Expected 114 new requests and 38 E2 reuse rows, got {len(new_rows)}/{len(reuse_rows)}")
    if len({r["request_id"] for r in new_rows}) != 114:
        raise ValueError("Duplicate IDs in the 114-request inference allowlist")
    counts = {s: sum(r.get("strategy") == s for r in new_rows) for s in STRATEGIES}
    if counts != {s: 38 for s in STRATEGIES}:
        raise ValueError(f"Expected 38 new requests per strategy, found {counts}")

    analysis_rows = json.loads(key_path.read_text(encoding="utf-8"))
    label_by_history: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}
    for row in analysis_rows:
        key = (row["pair_id"], row["history_id"])
        if row.get("condition") == "E2":
            if key in label_by_history:
                raise ValueError(f"Duplicate E2 evaluation key: {key}")
            label_by_history[key] = (row["answer"], row)
    if len(label_by_history) != 38:
        raise ValueError("Expected one E2 evaluation label per frozen history")

    primary_rows = read_jsonl(primary_raw_path)
    if sha256_jsonl(primary_raw_path) != config["primary_raw_sha256"]:
        raise ValueError("Frozen primary raw output log SHA-256 mismatch")
    primary_by_id = {r["request_id"]: r for r in primary_rows}
    if len(primary_by_id) != 152:
        raise ValueError("Expected 152 primary raw request records")

    prompt = make_prompt(config["question"], config["prompt_mode"])
    planned: list[PlannedRequest] = []
    for pub in public_rows:
        priv = private_by_id[pub["request_id"]]
        strategy = pub.get("strategy")
        if strategy == "oracle_event_aware":
            if pub.get("request_kind") != "reuse_primary_E2":
                raise ValueError("Oracle row must reuse primary E2; it cannot generate a new request")
            primary_id = pub.get("reused_primary_e2_request_id")
            e2 = primary_by_id.get(primary_id or "")
            if not e2 or e2.get("condition") != "E2" or not e2.get("response_valid"):
                raise ValueError(f"Missing valid frozen E2 response for Oracle reuse {pub['request_id']}")
            if (e2.get("request_id") != pub["request_id"]
                    or e2.get("ordered_frame_sha256") != pub["ordered_frame_sha256"]
                    or priv.get("ordered_frame_sha256") != pub["ordered_frame_sha256"]):
                raise ValueError(f"Oracle selection is not byte/order-identical to primary E2: {pub['request_id']}")
            if e2.get("model_revision") != MODEL_REVISION or e2.get("dtype") != "bfloat16" or e2.get("attention_implementation") != "sdpa":
                raise ValueError("Oracle E2 reference uses a different frozen model configuration")
            expected_prompt_sha = hashlib.sha256(make_prompt(config["question"], config["prompt_mode"]).encode()).hexdigest()
            if (e2.get("prompt_sha256") != expected_prompt_sha
                    or e2.get("model_id") != MODEL_ID
                    or e2.get("prompt_version") != config["prompt_version"]):
                raise ValueError("Oracle E2 reference prompt/model differs from the frozen sampling configuration")
        elif strategy not in STRATEGIES:
            raise ValueError(f"Unexpected strategy: {strategy}")
        if pub.get("frame_count") != 16 or len(pub.get("ordered_frame_sha256", [])) != 16:
            raise ValueError(f"All sampling candidates must use exactly 16 frames: {pub['request_id']}")
        if pub.get("ordered_frame_sha256") != priv.get("ordered_frame_sha256"):
            raise ValueError(f"Public/private ordered frame hashes differ: {pub['request_id']}")
        if len(priv.get("relative_source_paths", [])) != 16 or len(priv.get("source_frame_indices", [])) != 16 or len(priv.get("source_timestamps_seconds", [])) != 16:
            raise ValueError(f"Private frame map has malformed frame metadata: {pub['request_id']}")
        if list(priv["source_frame_indices"]) != sorted(set(priv["source_frame_indices"])):
            raise ValueError(f"Selected frames must be unique and chronological: {pub['request_id']}")
        if priv.get("source_frame_paths_are_private_and_not_model_inputs") is not True:
            raise ValueError("Private source paths are not explicitly marked local-only")
        paths: list[Path] = []
        for rel, expected_hash in zip(priv["relative_source_paths"], pub["ordered_frame_sha256"]):
            path = (root / rel).resolve()
            if root.resolve() not in path.parents:
                raise ValueError("Source frame path escapes project root")
            if not path.is_file() or sha256_file(path) != expected_hash:
                raise ValueError(f"Source frame missing or hash mismatch: {pub['request_id']} / {rel}")
            paths.append(path)
        pair_id, history_id = pub["pair_id"], pub["history_id"]
        if priv.get("pair_id") != pair_id or priv.get("history_id") != history_id or priv.get("strategy") != strategy:
            raise ValueError(f"Public/private sampling metadata mismatch: {pub['request_id']}")
        if (pair_id, history_id) not in label_by_history:
            raise ValueError(f"No local evaluation label for {pair_id}/{history_id}")
        gt, key_row = label_by_history[(pair_id, history_id)]
        if gt not in {"yes", "no"}:
            raise ValueError("Unexpected hidden answer label")
        planned.append(PlannedRequest(
            request_id=pub["request_id"], strategy=strategy, pair_id=pair_id,
            history_id=history_id, frame_indices=tuple(priv["source_frame_indices"]),
            timestamps=tuple(float(x) for x in priv["source_timestamps_seconds"]),
            frame_paths=tuple(paths), frame_hashes=tuple(pub["ordered_frame_sha256"]),
            ground_truth=gt, oracle_reused=(pub["request_kind"] == "reuse_primary_E2"),
            primary_e2_request_id=pub.get("reused_primary_e2_request_id"),
        ))
    return SamplingPlan(tuple(planned), prompt, manifest_hash, len(reuse_rows))


def validate_remote_payload(payload: dict[str, Any], *, prompt: str, frame_hashes: Iterable[str]) -> None:
    """Ensure payload has no pair/strategy/label/condition fields."""
    expected_keys = {"request_id", "prompt", "image_bytes", "expected_hashes"}
    if set(payload) != expected_keys:
        raise ValueError(f"Remote payload keys must be exactly {sorted(expected_keys)}")
    text = json.dumps({k: payload[k] for k in ("request_id", "prompt")}, ensure_ascii=False).lower()
    if any(term in text for term in ("ground_truth", "contact_label", "event_window", "pair_id", "history_id", "uniform", "random", "motion_based", "oracle")):
        raise ValueError("Remote payload exposes private or sampling-strategy metadata")
    if payload["prompt"] != prompt:
        raise ValueError("Remote prompt differs from frozen prompt")
    hashes = list(frame_hashes)
    if payload["expected_hashes"] != hashes or len(payload["image_bytes"]) != 16:
        raise ValueError("Remote payload frame count/hash list mismatch")
    if [sha256_bytes(b) for b in payload["image_bytes"]] != hashes:
        raise ValueError("Remote payload bytes do not match frozen ordered hashes")


def cost_projection(config: dict[str, Any], rates: dict[str, Any]) -> dict[str, float | int]:
    """Conservative single-worker H200 maximum-resource-time projection."""
    gpu = float(rates["gpu_hour_cost_h200"])
    cpu = float(rates["cpu_hour_cost"]) * int(config["cpu_cores"])
    memory = float(rates["mem_gib_hour_cost"]) * int(config["host_memory_gib"])
    effective_per_hour = gpu + cpu + memory
    requests = int(config["new_request_count"])
    per_request_wall = int(config["per_request_timeout_seconds"]) + int(config["timeout_overrun_allowance_seconds"])
    bounded_seconds = (requests * per_request_wall + int(config["startup_timeout_seconds"])
                       + int(config["scaledown_window_seconds"]))
    base = effective_per_hour * bounded_seconds / 3600.0
    guarded = base * (1 + float(config["estimated_rate_buffer_fraction"])) + float(config["fixed_misc_cost_buffer_usd"])
    return {
        "rate_per_hour_usd": effective_per_hour,
        "max_bounded_resource_seconds": bounded_seconds,
        "base_cost_usd": base,
        "guarded_cost_usd": guarded,
        "hard_limit_usd": float(config["hard_incremental_limit_usd"]),
        "guard_threshold_usd": float(config["cost_guard_threshold_usd"]),
    }


def assert_cost_guard(config: dict[str, Any], projection: dict[str, Any]) -> None:
    if projection["guarded_cost_usd"] > config["cost_guard_threshold_usd"]:
        raise ValueError(f"Cost guard refuses run: projected ${projection['guarded_cost_usd']:.2f} exceeds guard ${config['cost_guard_threshold_usd']:.2f}")
    if projection["guarded_cost_usd"] >= config["hard_incremental_limit_usd"]:
        raise ValueError("Cost guard refuses run: projected spend reaches the hard limit")


def classify_journal(events: list[dict[str, Any]], raw_rows: list[dict[str, Any]], known_ids: set[str]) -> tuple[set[str], set[str]]:
    """Return completed/started IDs; interrupted IDs are never auto-replayed."""
    starts = [r.get("request_id") for r in events if r.get("event") == "attempt_started"]
    finished = [r.get("request_id") for r in events if r.get("event") in {"result", "result_recovered"}]
    failed = [r.get("request_id") for r in events if r.get("event") == "failed"]
    raw_ids = [r.get("request_id") for r in raw_rows]
    if None in starts + finished + failed + raw_ids:
        raise ValueError("Journal or raw output row missing request_id")
    if len(starts) != len(set(starts)) or len(finished) != len(set(finished)) or len(failed) != len(set(failed)) or len(raw_ids) != len(set(raw_ids)):
        raise ValueError("Duplicate start, finish, or raw output record")
    if not set(starts).issubset(known_ids) or not set(finished).issubset(set(starts)) or not set(failed).issubset(set(starts)) or not set(raw_ids).issubset(set(starts)):
        raise ValueError("Journal contains unknown IDs or a finish without a start")
    if set(failed) & set(finished):
        raise ValueError("Request has both failed and successful terminal records")
    if failed:
        raise RuntimeError("A prior request failed; inspect its failure record. No automatic continuation or retry is allowed.")
    if set(raw_ids) != set(finished):
        raise ValueError("Raw outputs and terminal journal events disagree")
    completed = set(finished)
    started = set(starts)
    ambiguous = started - completed
    if not set(raw_ids).issubset(completed):
        raise ValueError("Raw response exists without a terminal journal record")
    return completed, ambiguous


def validate_sampling_response(request: PlannedRequest, response: dict[str, Any]) -> None:
    """Fail closed on a returned output that did not use the frozen inputs/runtime."""
    d = response.get("diagnostics", {})
    checks = {
        "response request ID": response.get("request_id") == request.request_id,
        "diagnostic request ID": d.get("request_id") == request.request_id,
        "ordered frame hashes": d.get("received_frame_sha256") == list(request.frame_hashes),
        "frame count": d.get("input_frame_count") == 16,
        "image resolutions": d.get("input_image_sizes") == [[1280, 720]] * 16,
        "pixel tensor shape": d.get("processor_tensor_shapes", {}).get("pixel_values") == [76544, 1176],
        "input token shape": d.get("processor_tensor_shapes", {}).get("input_ids") == [1, 19309],
        "attention mask shape": d.get("attention_mask_dimensions") == [1, 19309],
        "visual tokens": d.get("visual_token_count") == 19136,
        "vision grid": d.get("image_grid_thw") == [[1, 52, 92]] * 16,
        "pinned model": d.get("model_id") == MODEL_ID and d.get("model_revision") == MODEL_REVISION,
        "BF16": d.get("model_parameter_dtype") == "torch.bfloat16" and d.get("bf16_supported") is True,
        "SDPA": d.get("resolved_text_attention") == "sdpa" and d.get("visual_forward_uses_sdpa") is True,
        "H200 capacity": "H200" in str(d.get("gpu_name")) and float(d.get("gpu_total_memory_gib") or 0) >= 130,
        "model preflight": d.get("preflight_passed") is True,
        "raw response": isinstance(response.get("raw_output"), str),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError("Remote sampling response failed frozen environment/input checks: " + ", ".join(failed))


def run_requests(
    plan: SamplingPlan,
    *,
    output_dir: Path,
    infer: Callable[[dict[str, Any]], str],
    lookup_result: Callable[[str], str | None] | None = None,
    max_wall_seconds: float,
    stop_before_cost_usd: float | None = None,
    cost_per_second_usd: float | None = None,
    startup_cost_reserve_usd: float = 0.0,
    request_time_reserve_seconds: int = 35,
    pre_call_guard: Callable[[int, float], None] | None = None,
    progress_hook: Callable[[int, float, dict[str, Any]], None] | None = None,
    response_validator: Callable[[PlannedRequest, dict[str, Any]], None] | None = validate_sampling_response,
    request_cap: int = 114,
) -> dict[str, Any]:
    """Sequential, durable, no-retry execution core; inject fake infer in tests."""
    new = [r for r in plan.requests if not r.oracle_reused]
    if request_cap != 114 or len(new) != 114:
        raise ValueError("Runner is frozen to exactly 114 new requests")
    if len({r.request_id for r in new}) != 114:
        raise ValueError("Duplicate IDs in new request set")
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / "raw_outputs.jsonl"
    evaluation_path = output_dir / "evaluation_rows.jsonl"
    journal_path = output_dir / "execution_records.jsonl"
    events = read_jsonl(journal_path) if journal_path.exists() else []
    raw_rows = read_jsonl(raw_path) if raw_path.exists() else []
    known_ids = {r.request_id for r in new}
    completed, ambiguous = classify_journal(events, raw_rows, known_ids)
    if ambiguous:
        if lookup_result is None:
            raise ValueError("Interrupted request exists; no remote result lookup configured; refusing replay")
        by_id = {r.request_id: r for r in new}
        for request_id in sorted(ambiguous):
            cached = lookup_result(request_id)
            if cached is None:
                raise ValueError(f"Interrupted request {request_id} has no committed remote result; refusing replay")
            response = json.loads(cached)
            if response.get("ok") is not True:
                raise RuntimeError(f"Cached remote result is an error for {request_id}; refusing further execution")
            request = by_id[request_id]
            _persist_result(request, response, plan, raw_path, evaluation_path, journal_path,
                            event_name="result_recovered")
            completed.add(request_id)
    by_id = {r.request_id: r for r in new}
    start = time.monotonic()
    attempted_this_run = 0
    completed_before = len(completed)
    for request in new:
        if request.request_id in completed:
            continue
        remaining = 114 - len(completed)
        if stop_before_cost_usd is not None:
            if cost_per_second_usd is None or stop_before_cost_usd <= 0:
                raise ValueError("A cost stop requires a positive per-second rate and threshold")
            projected_remaining = startup_cost_reserve_usd + remaining * request_time_reserve_seconds * cost_per_second_usd
            if projected_remaining >= stop_before_cost_usd:
                raise RuntimeError(
                    f"Cost guard stopped before request; conservative remaining estimate "
                    f"${projected_remaining:.2f} reaches guard ${stop_before_cost_usd:.2f}"
                )
        elapsed_before = time.monotonic() - start
        if pre_call_guard is not None:
            pre_call_guard(remaining, elapsed_before)
        if time.monotonic() - start >= max_wall_seconds:
            raise TimeoutError("Whole-run local deadline reached; no further calls submitted")
        payload = request.remote_payload(plan.prompt)
        validate_remote_payload(payload, prompt=plan.prompt, frame_hashes=request.frame_hashes)
        append_jsonl_durable(journal_path, {"event": "attempt_started", "request_id": request.request_id,
                                            "request_kind": "new_inference", "attempt_number": 1,
                                            "utc": time.time()})
        attempted_this_run += 1
        try:
            response_text = infer(payload)
            response = json.loads(response_text)
            if response.get("ok") is not True:
                append_jsonl_durable(journal_path, {"event": "failed", "request_id": request.request_id,
                                                    "error": response.get("error"), "utc": time.time()})
                raise RuntimeError(f"Remote inference failed for {request.request_id}; no retry will occur")
            if response_validator is not None:
                response_validator(request, response)
        except Exception as exc:
            if not any(e.get("event") == "failed" and e.get("request_id") == request.request_id for e in read_jsonl(journal_path)):
                append_jsonl_durable(journal_path, {"event": "failed", "request_id": request.request_id,
                                                    "error": {"type": type(exc).__name__, "message": str(exc)},
                                                    "remote_response": locals().get("response"),
                                                    "utc": time.time()})
            raise
        output_row = _persist_result(request, response, plan, raw_path, evaluation_path, journal_path)
        completed.add(request.request_id)
        if progress_hook is not None:
            progress_hook(len(completed), time.monotonic() - start, output_row)
    return {"expected_new_requests": 114, "completed_new_requests": len(completed),
            "newly_completed_this_invocation": len(completed) - completed_before,
            "attempts_this_invocation": attempted_this_run, "oracle_reused": plan.oracle_reuse_count,
            "raw_output_path": str(raw_path), "evaluation_path": str(evaluation_path),
            "journal_path": str(journal_path)}


def _persist_result(request: PlannedRequest, response: dict[str, Any], plan: SamplingPlan,
                    raw_path: Path, evaluation_path: Path, journal_path: Path,
                    event_name: str = "result") -> dict[str, Any]:
    diagnostics = response.get("diagnostics", {})
    raw_output = response.get("raw_output")
    parsed = parse_response(raw_output or "", prompt_mode="core")
    output_row = {
        "request_id": request.request_id,
        "strategy": request.strategy,
        "pair_id": request.pair_id,
        "history_id": request.history_id,
        "frame_indices": list(request.frame_indices),
        "timestamps_seconds": list(request.timestamps),
        "ordered_frame_sha256": list(request.frame_hashes),
        "frame_count": 16,
        "prompt_version": "seeing-enough-independent-v1",
        "prompt_sha256": hashlib.sha256(plan.prompt.encode()).hexdigest(),
        "model_id": MODEL_ID,
        "model_revision": MODEL_REVISION,
        "dtype": "bfloat16",
        "attention_implementation": "sdpa",
        "raw_output": raw_output,
        "parsed_response": {
            "answer": parsed.answer, "confidence": parsed.confidence,
            "observed_evidence": list(parsed.observed_evidence),
            "missing_evidence": list(parsed.missing_evidence),
            "requested_observation": parsed.requested_observation,
            "valid": parsed.valid, "parse_error": parsed.parse_error,
        },
        "response_valid": parsed.valid,
        "remote_diagnostics": diagnostics,
        "remote_cache_replay": bool(response.get("cached_result", False)),
        "mock_only": bool(response.get("mock_only", False)),
    }
    # Ground truth is kept in a separate local evaluation join and never enters raw
    # model payloads or remote output serialization.
    evaluation_row = {"request_id": request.request_id, "pair_id": request.pair_id,
                      "history_id": request.history_id, "strategy": request.strategy,
                      "ground_truth": request.ground_truth, "answer": parsed.answer,
                      "response_valid": parsed.valid,
                      "correct": bool(parsed.valid and parsed.answer == request.ground_truth),
                      "frame_count": 16, "frame_indices": list(request.frame_indices)}
    append_jsonl_durable(raw_path, output_row)
    append_jsonl_durable(evaluation_path, evaluation_row)
    append_jsonl_durable(journal_path, {"event": event_name, "request_id": request.request_id,
                                        "response_valid": parsed.valid, "utc": time.time()})
    return output_row

