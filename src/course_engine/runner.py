#!/usr/bin/env python3
"""Offline-first independent-condition evaluation runner.

Mock, gated local Qwen, and gated Modal Qwen adapters are available. Real
adapters remain disabled unless the run config, CLI flag, reviewer gate, and
model configuration all pass validation.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib
import json
import math
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

CONDITIONS = ("E0", "E1", "E2", "E3")
ALLOWED_ANSWERS = {"yes", "no", "insufficient_evidence"}
PROMPT_VERSION = "seeing-enough-independent-v1"


@dataclass(frozen=True)
class InferenceRequest:
    """The complete adapter input allowlist. No labels or condition metadata."""
    request_id: str
    question: str
    ordered_frame_paths: tuple[str, ...]
    prompt: str
    prompt_version: str = PROMPT_VERSION


@dataclass(frozen=True)
class ParsedResponse:
    answer: str
    confidence: float | None
    observed_evidence: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    requested_observation: str | None
    valid: bool
    parse_error: str | None
    explanation: str | None = None


class ModelAdapter(Protocol):
    model_id: str

    def generate(self, request: InferenceRequest) -> str:
        """Return the unmodified model text. Implementations receive no labels."""


class MockAdapter:
    """Explicitly synthetic adapter; returns a fixed response for dry runs."""
    def __init__(self, raw_response: str, model_id: str = "MOCK_ONLY_NOT_A_MODEL"):
        self.raw_response = raw_response
        self.model_id = model_id
        self.calls: list[InferenceRequest] = []

    def generate(self, request: InferenceRequest) -> str:
        self.calls.append(request)
        return self.raw_response


class DisabledAdapter:
    """Fail-closed placeholder for future local or hosted provider adapters."""
    def __init__(self, model_id: str):
        self.model_id = model_id

    def generate(self, request: InferenceRequest) -> str:
        raise RuntimeError("Real inference is disabled; only adapter='mock' is executable")


class Qwen25VLLocalAdapter:
    """Lazy local-only Qwen2.5-VL adapter; instantiated only after all run gates pass."""
    def __init__(self, model_id: str, weights_path: Path, device_map: str = "auto"):
        self.model_id = model_id
        self.weights_path = weights_path
        self.device_map = device_map
        self._model = None
        self._processor = None
        self._vision = None
        self.calls = 0

    def load(self) -> None:
        """Import backends and load only a pre-existing local checkpoint."""
        if not self.weights_path.is_dir():
            raise FileNotFoundError(f"Local model directory does not exist: {self.weights_path}")
        # These imports occur only after the CLI, config, reviewer gate, and local
        # checkpoint checks. Transformers is forbidden from resolving remote files.
        transformers = importlib.import_module("transformers")
        qwen_utils = importlib.import_module("qwen_vl_utils")
        torch = importlib.import_module("torch")
        cls = getattr(transformers, "Qwen2_5_VLForConditionalGeneration")
        processor_cls = getattr(transformers, "AutoProcessor")
        self._model = cls.from_pretrained(
            str(self.weights_path), torch_dtype="auto", device_map=self.device_map,
            local_files_only=True,
        )
        self._processor = processor_cls.from_pretrained(
            str(self.weights_path), local_files_only=True,
        )
        self._vision = qwen_utils.process_vision_info
        # Keep the lazy torch import referenced so a missing dependency is explicit.
        _ = torch

    def generate(self, request: InferenceRequest) -> str:
        if self._model is None:
            self.load()
        self.calls += 1
        from PIL import Image
        content: list[dict[str, Any]] = []
        for path in request.ordered_frame_paths:
            # Give the official processor a local PIL image, never a remote URL.
            with Image.open(path) as image:
                content.append({"type": "image", "image": image.convert("RGB")})
        content.append({"type": "text", "text": request.prompt})
        messages = [{"role": "user", "content": content}]
        text = self._processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        image_inputs, video_inputs = self._vision(messages)
        inputs = self._processor(
            text=[text], images=image_inputs, videos=video_inputs,
            padding=True, return_tensors="pt",
        )
        # Model-card call shape: processor messages -> process_vision_info ->
        # processor tensors -> model.generate -> trim input tokens -> batch_decode.
        inputs = inputs.to(self._model.device)
        generated_ids = self._model.generate(**inputs, max_new_tokens=128)
        generated_ids_trimmed = [
            out_ids[len(in_ids):] for in_ids, out_ids in zip(inputs.input_ids, generated_ids)
        ]
        return self._processor.batch_decode(
            generated_ids_trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False
        )[0]


class Qwen25VLModalAdapter:
    """Lazy remote adapter; only selected frame bytes and the frozen prompt leave this process."""
    def __init__(self, model_id: str, app_name: str, class_name: str, model_revision: str):
        self.model_id = model_id
        self.app_name = app_name
        self.class_name = class_name
        self.model_revision = model_revision
        self._remote = None
        self.calls = 0

    def load(self) -> None:
        # Import the SDK and resolve a deployed class only after all local gates
        # (including reviewer files and manifest validation) have passed.
        modal = importlib.import_module("modal")
        deployed = modal.Cls.from_name(self.app_name, self.class_name)
        self._remote = deployed()

    def generate(self, request: InferenceRequest) -> str:
        if self._remote is None:
            self.load()
        # This is an explicit allowlist: do not send frame paths, conditions,
        # labels, pair/history IDs, manifests, or analysis-join data remotely.
        from pathlib import Path
        frame_bytes = [Path(path).read_bytes() for path in request.ordered_frame_paths]
        self.calls += 1
        return self._remote.infer.remote(
            request.prompt, frame_bytes, request.request_id, self.model_revision
        )


def make_prompt(question: str, prompt_mode: str = "core") -> str:
    if prompt_mode == "missing_evidence_exploratory":
        return (
            "Use only the visual observations provided. If they do not establish the answer, "
            "choose Insufficient Evidence. Do not infer from expected outcomes or assume unseen events. "
            "Return exactly one JSON object with keys: answer, missing_evidence, requested_observation, explanation. "
            "answer must be Yes, No, or Insufficient Evidence; missing_evidence must be an array of specific "
            "information not established by these observations; requested_observation must be one executable "
            "additional view or null; explanation must briefly connect the answer and missing information to "
            "visible evidence. Do not state hidden labels, event intervals, or unobserved trajectories.\n"
            f"Question: {question}"
        )
    if prompt_mode != "core":
        raise ValueError(f"Unknown prompt_mode {prompt_mode!r}")
    return (
        "Use only the ordered visual observations provided. If they do not establish "
        "either answer, choose Insufficient Evidence. Do not infer an event solely "
        "from an expected outcome. Return one JSON object with keys exactly: answer, "
        "confidence, observed_evidence, missing_evidence, requested_observation. "
        "answer must be exactly one of: Yes, No, Insufficient Evidence. confidence "
        "must be a number from 0 to 1; evidence fields must be arrays of short visible "
        "facts; requested_observation must be a specific additional view or null.\n"
        f"Question: {question}"
    )


def parse_response(raw: str, prompt_mode: str = "core") -> ParsedResponse:
    """Tolerant JSON/fenced/free-text parser; ambiguous or absent answers are invalid."""
    value: Any = None
    text = raw.strip()
    candidate = text
    if candidate.startswith("```"):
        candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", candidate, flags=re.I | re.S).strip()
    try:
        value = json.loads(candidate)
    except (json.JSONDecodeError, TypeError):
        left, right = candidate.find("{"), candidate.rfind("}")
        if left >= 0 and right > left:
            try:
                value = json.loads(candidate[left:right + 1])
            except json.JSONDecodeError:
                value = None

    answer_value: Any = value.get("answer") if isinstance(value, dict) else None
    if answer_value is None:
        match = re.match(r"^\s*(?:answer\s*[:=]\s*)?(yes|no|insufficient\s+evidence)\b", text, flags=re.I)
        answer_value = match.group(1) if match else None
    answer = normalize_answer(answer_value)
    if answer not in ALLOWED_ANSWERS:
        return ParsedResponse("invalid_response", None, (), (), None, False,
                              "No unambiguous supported answer value")

    if prompt_mode == "missing_evidence_exploratory":
        required = {"answer", "missing_evidence", "requested_observation", "explanation"}
        if (not isinstance(value, dict) or set(value) != required
                or not isinstance(value.get("missing_evidence"), list)
                or any(not isinstance(x, str) for x in value.get("missing_evidence", []))
                or (value.get("requested_observation") is not None
                    and not isinstance(value.get("requested_observation"), str))
                or not isinstance(value.get("explanation"), str)
                or not value.get("explanation", "").strip()):
            return ParsedResponse("invalid_response", None, (), (), None, False,
                                  "Exploratory response did not match the required four-field JSON schema")
        requested = value.get("requested_observation")
        return ParsedResponse(answer, None, (), tuple(value["missing_evidence"]), requested, True, None,
                              value["explanation"])
    if prompt_mode != "core":
        raise ValueError(f"Unknown prompt_mode {prompt_mode!r}")
    if not isinstance(value, dict):
        return ParsedResponse(answer, None, (), (), None, True,
                              "Parsed answer from plain text; remaining schema fields absent")
    confidence = value.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        confidence = None
    observed = _string_tuple(value.get("observed_evidence"))
    missing = _string_tuple(value.get("missing_evidence"))
    requested = value.get("requested_observation")
    if requested is not None and not isinstance(requested, str):
        requested = None
    return ParsedResponse(answer, float(confidence) if confidence is not None else None,
                          observed, missing, requested, True, None)


def normalize_answer(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    normalized = re.sub(r"[\s-]+", "_", value.strip().lower())
    aliases = {
        "yes": "yes", "true": "yes", "no": "no", "false": "no",
        "insufficient_evidence": "insufficient_evidence",
        "insufficient": "insufficient_evidence", "cannot_determine": "insufficient_evidence",
        "undetermined": "insufficient_evidence", "unknown": "insufficient_evidence",
    }
    return aliases.get(normalized)


def _string_tuple(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    return tuple(x for x in value if isinstance(x, str))


def opaque_id(sample_id: str) -> str:
    return hashlib.sha256(f"seeing-enough-independent-v1/{sample_id}".encode()).hexdigest()[:24]


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate_condition_manifest(rows: list[dict[str, str]]) -> None:
    """Validate frozen core or same-budget parameterized E0-E3 pairs pre-inference."""
    budgets = {"E0": 1, "E1": 16, "E2": 16, "E3": 32}
    frozen_e1 = [6, 12, 18, 24, 30, 36, 42, 48, 132, 138, 144, 150, 156, 162, 168, 174]
    frozen_e2 = [72, 74, 77, 79, 82, 84, 86, 89, 91, 94, 96, 98, 101, 103, 106, 108]
    frozen_window_seconds = (2.4, 3.6)
    fps = 30
    by_sample: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        if row.get("condition") not in CONDITIONS:
            raise ValueError(f"Unexpected condition {row.get('condition')!r}; expected E0-E3")
        by_sample.setdefault(row["sample_id"], []).append(row)
    by_pair_history: dict[str, dict[str, dict[str, list[dict[str, str]]]]] = {}
    for sample_id, group in by_sample.items():
        pair_id, history_id = group[0].get("pair_id"), group[0].get("history_id")
        condition = group[0].get("condition")
        if not pair_id or not history_id or not condition:
            raise ValueError(f"Missing pair/history/condition metadata for {sample_id}")
        if any(r.get("pair_id") != pair_id or r.get("history_id") != history_id or r.get("condition") != condition for r in group):
            raise ValueError(f"Mixed metadata within sample {sample_id}")
        if len({r.get("answer") for r in group}) != 1 or group[0].get("answer") not in {"yes", "no"}:
            raise ValueError(f"Ground-truth label changes within sample {sample_id}")
        indices = [int(r["source_frame_index"]) for r in group]
        if len(indices) != len(set(indices)) or len(group) != budgets[condition]:
            raise ValueError(f"Unexpected frame count or duplicate index in {sample_id}")
        if any(not re.fullmatch(r"[0-9a-f]{64}", r.get("input_frame_sha256", "")) for r in group):
            raise ValueError(f"Missing or malformed frame hash in {sample_id}")
        slots = by_pair_history.setdefault(pair_id, {}).setdefault(history_id, {})
        if condition in slots:
            raise ValueError(f"History {history_id} has multiple samples for {condition}")
        slots[condition] = group

    if not by_pair_history:
        raise ValueError("No pair rows supplied")
    for pair_id, histories in by_pair_history.items():
        if len(histories) != 2:
            raise ValueError(f"Pair {pair_id} must have exactly two opposite histories")
        labels: set[str] = set()
        pair_rows = [r for history in histories.values() for condition in history.values() for r in condition]
        event_values = {(float(r.get("event_start_seconds", frozen_window_seconds[0])),
                         float(r.get("event_end_seconds", frozen_window_seconds[1]))) for r in pair_rows}
        if len(event_values) != 1:
            raise ValueError(f"Pair {pair_id} has inconsistent or invalid per-row query intervals")
        event_start_seconds, event_end_seconds = next(iter(event_values))
        if not (0 < event_start_seconds < event_end_seconds < 6.0):
            raise ValueError(f"Pair {pair_id} has an invalid query interval")
        event_start_frame = math.floor(event_start_seconds * fps)
        event_end_frame = math.ceil(event_end_seconds * fps)
        frozen_window = (event_start_seconds, event_end_seconds) == frozen_window_seconds
        for history_id, conditions in histories.items():
            if set(conditions) != set(CONDITIONS):
                raise ValueError(f"History {history_id} must have exactly one E0-E3 sample")
            history_labels = {rows[0].get("answer") for rows in conditions.values()}
            if len(history_labels) != 1:
                raise ValueError(f"Ground-truth label changes across conditions for history {history_id}")
            labels.update(history_labels)
            idx = {c: [int(r["source_frame_index"]) for r in sorted(conditions[c], key=lambda x: int(x["source_frame_index"]))] for c in CONDITIONS}
            if idx["E0"] != [179]:
                raise ValueError("Frozen E0 must be the final source frame (index 179)")
            if frozen_window and idx["E1"] != frozen_e1:
                raise ValueError("Frozen pair E1 indices differ from the approved non-discriminative sample")
            if frozen_window and idx["E2"] != frozen_e2:
                raise ValueError("Frozen pair E2 indices differ from the approved discriminative sample")
            if any(event_start_seconds <= i / fps <= event_end_seconds for i in idx["E1"]):
                raise ValueError(f"E1 for {pair_id} must exclude its query interval")
            if not (min(idx["E2"]) / fps <= event_start_seconds
                    and max(idx["E2"]) / fps >= event_end_seconds):
                raise ValueError(f"E2 for {pair_id} must span its complete query interval")
            if any(i < event_start_frame or i > event_end_frame for i in idx["E2"]):
                raise ValueError(f"E2 for {pair_id} may contain only event-window/bracketing frames")
            if idx["E3"] != sorted(set(idx["E1"]) | set(idx["E2"])):
                raise ValueError("Frozen E3 indices must equal chronological E1 union E2")
        h1, h2 = list(histories.values())
        for c in ("E0", "E1"):
            a = sorted(h1[c], key=lambda x: int(x["source_frame_index"]))
            b = sorted(h2[c], key=lambda x: int(x["source_frame_index"]))
            if [int(r["source_frame_index"]) for r in a] != [int(r["source_frame_index"]) for r in b]:
                raise ValueError(f"{c} indices differ across opposite histories")
            if [r["input_frame_sha256"] for r in a] != [r["input_frame_sha256"] for r in b]:
                raise ValueError(f"{c} observations are not byte-identical across histories")
        for c in ("E2", "E3"):
            if [int(r["source_frame_index"]) for r in sorted(h1[c], key=lambda x: int(x["source_frame_index"]))] != [int(r["source_frame_index"]) for r in sorted(h2[c], key=lambda x: int(x["source_frame_index"]))]:
                raise ValueError(f"{c} frame budgets/indices differ across opposite histories")
        e2a = sorted(h1["E2"], key=lambda x: int(x["source_frame_index"]))
        e2b = sorted(h2["E2"], key=lambda x: int(x["source_frame_index"]))
        if not any(a["input_frame_sha256"] != b["input_frame_sha256"] for a, b in zip(e2a, e2b)):
            raise ValueError("E2 contains no changed frame content across the opposing histories")
        if labels != {"yes", "no"}:
            raise ValueError(f"Pair {pair_id} must have opposing yes/no labels")


def load_requests(data_root: Path, manifest_path: Path, question: str,
                  prompt_mode: str = "core") -> tuple[list[InferenceRequest], list[dict[str, Any]]]:
    """Read private manifest locally, emit strict adapter inputs plus a separate analysis join."""
    with manifest_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    validate_condition_manifest(rows)
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        if row.get("condition") not in CONDITIONS:
            raise ValueError(f"Unexpected condition {row.get('condition')!r}; expected E0-E3")
        groups.setdefault(row["sample_id"], []).append(row)
    if not groups:
        raise ValueError("Input manifest contains no samples")

    requests: list[InferenceRequest] = []
    join: list[dict[str, Any]] = []
    if prompt_mode not in {"core", "missing_evidence_exploratory"}:
        raise ValueError(f"Unknown prompt_mode {prompt_mode!r}")
    prompt_version = (PROMPT_VERSION if prompt_mode == "core"
                      else "seeing-enough-missing-evidence-exploratory-v1")
    for sample_id, group in sorted(groups.items()):
        condition = group[0]["condition"]
        if any(row["condition"] != condition for row in group):
            raise ValueError(f"A sample contains multiple conditions: {sample_id}")
        ordered = sorted(group, key=lambda r: int(r.get("source_frame_index", "0")))
        paths: list[str] = []
        for row in ordered:
            rel = Path(row["input_frame"])
            if "private" in rel.parts or not rel.as_posix().startswith("model_visible/inputs/"):
                raise ValueError(f"Non-model-visible image path rejected: {rel}")
            full = (data_root / rel).resolve()
            if not full.is_file() or data_root.resolve() not in full.parents:
                raise ValueError(f"Input image missing or outside data root: {rel}")
            if file_sha256(full) != row["input_frame_sha256"]:
                raise ValueError(f"Input frame hash mismatch: {rel}")
            paths.append(str(full))
        request_id = opaque_id(sample_id)
        prompt = make_prompt(question, prompt_mode)
        request = InferenceRequest(request_id, question, tuple(paths), prompt, prompt_version)
        _assert_adapter_input_is_blind(request)
        requests.append(request)
        # This private join is not written to prompts, adapter inputs, or raw logs.
        join.append({
            "request_id": request_id,
            "sample_id": sample_id,
            "pair_id": group[0].get("pair_id"),
            "video_id": group[0].get("history_id"),
            "condition": condition,
            "answer": group[0].get("answer"),
            "ground_truth_answer": group[0].get("answer"),
            "answerability": "insufficient" if condition in {"E0", "E1"} else "sufficient",
            "evaluation_mode": "independent",
            "frame_count": len(paths),
            "frame_paths": ";".join(paths),
        })
    return requests, join


def _assert_adapter_input_is_blind(request: InferenceRequest) -> None:
    # Structural allowlist is the primary control; paths are opaque model-visible IDs.
    if set(asdict(request)) != {"request_id", "question", "ordered_frame_paths", "prompt", "prompt_version"}:
        raise ValueError("Unexpected adapter input field")
    serialized = json.dumps(asdict(request), ensure_ascii=False).lower()
    forbidden = ("ground_truth", "answerability", "pair_id", "video_id", "history_id", "private/", "condition=e")
    if any(token in serialized for token in forbidden):
        raise ValueError("Potential private metadata detected in model input")
    if not request.ordered_frame_paths:
        raise ValueError("A request must contain at least one image")


def canonical_config_bytes(config: dict[str, Any]) -> bytes:
    return json.dumps(config, sort_keys=True, separators=(",", ":")).encode()


def validate_automated_validation_gate(config: dict[str, Any], gate_file: Path) -> None:
    """Validate the separate simulator-grounded gate without impersonating a human PASS."""
    if config.get("eligibility_gate_mode") != "simulator_grounded_automated":
        raise PermissionError("Real run blocked: config must explicitly select the automated validation gate")
    try:
        gate = json.loads(gate_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PermissionError("Real run blocked: automated validation gate is unreadable JSON") from exc
    if (gate.get("gate_type") != "simulator_grounded_automated_validation"
            or gate.get("automated_status") != "PASS"
            or gate.get("exploratory_scope") is not True
            or gate.get("human_review_pass_required") is not False
            or gate.get("original_human_decision_preserved") is not True
            or gate.get("original_human_pair_eligibility") != "NO_PASS"):
        raise PermissionError("Real run blocked: automated gate is not a passing exploratory gate preserving human NO-PASS")
    checks = gate.get("automated_checks")
    if not isinstance(checks, dict) or not checks or any(
            not isinstance(item, dict) or item.get("status") != "PASS" for item in checks.values()):
        raise PermissionError("Real run blocked: one or more required automated checks did not pass")
    if gate.get("failed_checks") != []:
        raise PermissionError("Real run blocked: automated gate records failed checks")
    if (not gate.get("not_established_automatically")
            or not gate.get("remaining_human_review_concerns")):
        raise PermissionError("Real run blocked: automated gate must disclose its limits and remaining human-review concerns")

    def resolve_config_path(value: str) -> Path:
        candidate = Path(value).expanduser()
        return candidate.resolve() if candidate.is_absolute() else (Path.cwd() / candidate).resolve()

    manifest = resolve_config_path(config["input_manifest"])
    if (not manifest.is_file() or gate.get("input_manifest_sha256") != file_sha256(manifest)
            or Path(gate.get("input_manifest_path", "")).resolve() != manifest):
        raise PermissionError("Real run blocked: automated gate does not match the configured input manifest")
    fixed_paths = {
        "generation_manifest_sha256": Path("data/synthetic_physics/initial_pair/private/generation_manifest.json"),
        "source_frame_manifest_sha256": Path("data/synthetic_physics/initial_pair/private/source_frame_manifest.csv"),
        "simulator_trace_sha256": Path("data/synthetic_physics/initial_pair/private/simulator_trace.csv"),
        "ground_truth_key_sha256": Path("data/synthetic_physics/initial_pair/private/ground_truth_key.json"),
        "original_human_decision_sha256": Path("data/review_returns/eligibility_decision.json"),
        "protocol_amendment_sha256": Path("docs/PROTOCOL_AMENDMENT_AUTOMATED_GATE_2026-12-05.md"),
        "validator_script_sha256": Path("src/synthetic_pilot/validate_automated_eligibility.py"),
        "runner_code_sha256": Path(__file__).resolve(),
    }
    for key, raw_path in fixed_paths.items():
        path = raw_path if raw_path.is_absolute() else (Path.cwd() / raw_path).resolve()
        if not path.is_file() or gate.get(key) != file_sha256(path):
            raise PermissionError(f"Real run blocked: automated validation provenance mismatch for {key}")
    if json.loads(fixed_paths["original_human_decision_sha256"].read_text()).get("pair_eligibility") != "NO_PASS":
        raise PermissionError("Real run blocked: original human decision is no longer NO_PASS")
    submissions = gate.get("review_submissions")
    expected = {(r, s) for r in ("R1", "R2") for s in ("stage1", "stage2")}
    observed = set()
    if not isinstance(submissions, list):
        raise PermissionError("Real run blocked: automated gate does not bind the preserved review records")
    for item in submissions:
        if not isinstance(item, dict):
            raise PermissionError("Real run blocked: malformed review-submission provenance")
        reviewer, stage = item.get("reviewer_label"), item.get("stage")
        path = Path("data/review_returns") / str(reviewer) / f"{stage}.csv"
        path = (Path.cwd() / path).resolve()
        if (reviewer, stage) not in expected or not path.is_file() or item.get("sha256") != file_sha256(path):
            raise PermissionError("Real run blocked: preserved review submission hash mismatch")
        observed.add((reviewer, stage))
    if observed != expected:
        raise PermissionError("Real run blocked: automated gate must bind all four preserved Stage 1/2 returns")


def validate_real_run_gates(config: dict[str, Any], authorize_real: bool,
                            reviewer_gate_file: Path | None,
                            *, automated_validation_gate_file: Path | None = None,
                            require_local_weights: bool = True) -> Path:
    """Fail closed before any model/backend import unless all gates pass."""
    if not authorize_real:
        raise PermissionError("Real run blocked: pass CLI flag --authorize-real")
    if config.get("execution_authorized") is not True:
        raise PermissionError("Real run blocked: config execution_authorized must be true")
    if reviewer_gate_file is not None and automated_validation_gate_file is not None:
        raise PermissionError("Provide exactly one eligibility gate; reviewer and automated gates cannot be combined")
    if automated_validation_gate_file is not None:
        if not automated_validation_gate_file.is_file():
            raise PermissionError("Real run blocked: automated validation gate file does not exist")
        validate_automated_validation_gate(config, automated_validation_gate_file)
    else:
        if reviewer_gate_file is None or not reviewer_gate_file.is_file():
            raise PermissionError("Real run blocked: provide --reviewer-gate or --automated-validation-gate")
        try:
            gate = json.loads(reviewer_gate_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise PermissionError("Real run blocked: reviewer gate file is unreadable JSON") from exc
        reviewers = gate.get("reviewers")
        valid_sha = re.compile(r"^[0-9a-f]{64}$")
        reviewer_codes = set()
        locked_files: set[Path] = set()
        reviewer_hashes_valid = isinstance(reviewers, list) and len(reviewers) == 2
        if reviewer_hashes_valid:
            for reviewer in reviewers:
                code = reviewer.get("code") if isinstance(reviewer, dict) else None
                stage1 = reviewer.get("stage1_locked_sha256") if isinstance(reviewer, dict) else None
                stage2 = reviewer.get("stage2_locked_sha256") if isinstance(reviewer, dict) else None
                stage1_path = reviewer.get("stage1_locked_path") if isinstance(reviewer, dict) else None
                stage2_path = reviewer.get("stage2_locked_path") if isinstance(reviewer, dict) else None
                reviewer_codes.add(code)
                if not (isinstance(stage1, str) and valid_sha.fullmatch(stage1)
                        and isinstance(stage2, str) and valid_sha.fullmatch(stage2)
                        and isinstance(stage1_path, str) and isinstance(stage2_path, str)
                        and isinstance(code, str) and code.strip()):
                    reviewer_hashes_valid = False
                    continue
                files = []
                for raw_path, expected_hash in ((stage1_path, stage1), (stage2_path, stage2)):
                    candidate = Path(raw_path).expanduser()
                    if not candidate.is_absolute():
                        candidate = reviewer_gate_file.parent / candidate
                    candidate = candidate.resolve()
                    if not candidate.is_file() or file_sha256(candidate) != expected_hash:
                        reviewer_hashes_valid = False
                        continue
                    files.append(candidate)
                if len(files) == 2:
                    locked_files.update(files)
        reviewer_hashes_valid = reviewer_hashes_valid and len(locked_files) == 4
        if (gate.get("status") != "PASS" or gate.get("pair_eligibility") != "PASS"
                or gate.get("reviewer_count") != 2
                or not reviewer_hashes_valid or len(reviewer_codes) != 2):
            raise PermissionError("Real run blocked: gate needs PASS eligibility and two distinct reviewers with locked Stage 1/2 SHA-256s")
    if config.get("local_files_only") is not True:
        raise PermissionError("Real run blocked: local_files_only must be true")
    if config.get("model_id") != "Qwen/Qwen2.5-VL-7B-Instruct":
        raise PermissionError("Real run blocked: only Qwen2.5-VL-7B-Instruct is supported")
    if require_local_weights:
        weights_value = config.get("weights_path")
        if not isinstance(weights_value, str) or not weights_value:
            raise PermissionError("Real run blocked: config must name an existing local weights_path")
        weights = Path(weights_value).expanduser().resolve()
        if not weights.is_dir():
            raise PermissionError("Real run blocked: local weights_path directory does not exist")
        return weights
    remote_path = config.get("modal_remote_model_path")
    revision = config.get("model_revision")
    if (config.get("adapter") != "modal_qwen25_vl"
            or not isinstance(config.get("modal_app_name"), str)
            or not config["modal_app_name"].strip()
            or not isinstance(config.get("modal_class_name"), str)
            or not config["modal_class_name"].strip()
            or not isinstance(remote_path, str) or not remote_path.startswith("/models/")
            or not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision)):
        raise PermissionError("Real run blocked: Modal app/class, /models checkpoint path, and pinned 40-character model revision are required")
    return Path(remote_path)


def _atomic_json(path: Path, value: Any) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def _load_prior_raw(path: Path) -> tuple[set[str], list[dict[str, Any]]]:
    completed: set[str] = set()
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return completed, rows
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed raw log line {line_no}; refusing unsafe resume") from exc
            rid = row.get("request_id")
            if not isinstance(rid, str):
                raise ValueError(f"Raw log line {line_no} has no request_id")
            completed.add(rid)
            rows.append(row)
    return completed, rows


def run_experiment(config: dict[str, Any], config_path: Path, max_requests: int | None = None,
                   authorize_real: bool = False, reviewer_gate_file: Path | None = None,
                   automated_validation_gate_file: Path | None = None) -> dict[str, Any]:
    if config.get("evaluation_mode") != "independent":
        raise ValueError("This runner implements independent E0-E3 only; sequential RQ4 is separate")
    prompt_mode = config.get("prompt_mode", "core")
    if prompt_mode not in {"core", "missing_evidence_exploratory"}:
        raise ValueError("prompt_mode must be core or missing_evidence_exploratory")
    adapter_name = config.get("adapter")
    if adapter_name == "mock":
        if config.get("execution_authorized") is not False:
            raise ValueError("Mock config must explicitly set execution_authorized=false")
        if authorize_real:
            raise ValueError("Do not combine --authorize-real with the mock adapter")
        adapter: ModelAdapter = MockAdapter(
            config.get("mock_response", ""), config.get("model_id", "MOCK_ONLY_NOT_A_MODEL")
        )
        is_mock = True
    elif adapter_name == "local_qwen25_vl":
        weights_path = validate_real_run_gates(config, authorize_real, reviewer_gate_file,
                                               automated_validation_gate_file=automated_validation_gate_file)
        adapter = Qwen25VLLocalAdapter(config["model_id"], weights_path, config.get("device_map", "auto"))
        is_mock = False
    elif adapter_name == "modal_qwen25_vl":
        validate_real_run_gates(
            config, authorize_real, reviewer_gate_file,
            automated_validation_gate_file=automated_validation_gate_file,
            require_local_weights=False
        )
        adapter = Qwen25VLModalAdapter(
            config["model_id"], config["modal_app_name"], config["modal_class_name"],
            config["model_revision"],
        )
        is_mock = False
    else:
        raise RuntimeError("Unknown adapter; available adapters are mock, gated local_qwen25_vl, and gated modal_qwen25_vl")
    data_root = Path(config["data_root"]).resolve()
    manifest = Path(config["input_manifest"])
    if not manifest.is_absolute():
        manifest = (Path.cwd() / manifest).resolve()
    all_requests, private_join = load_requests(data_root, manifest, config["question"], prompt_mode)
    expected_ids = {r.request_id for r in all_requests}
    requests = all_requests
    if max_requests is not None:
        requests = requests[:max_requests]

    output_dir = Path(config["output_dir"])
    if not output_dir.is_absolute():
        output_dir = (Path.cwd() / output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    config_hash = hashlib.sha256(canonical_config_bytes(config)).hexdigest()
    checkpoint_path = output_dir / "checkpoint.json"
    run_config_path = output_dir / "run_config.json"
    raw_path = output_dir / "raw_outputs.jsonl"
    prediction_path = output_dir / "predictions.jsonl"
    if run_config_path.exists():
        saved = json.loads(run_config_path.read_text())
        if saved.get("config_sha256") != config_hash:
            raise ValueError("Config changed since this output directory was created")
    else:
        _atomic_json(run_config_path, {"config_sha256": config_hash, "mock_only": is_mock})
    checkpoint = json.loads(checkpoint_path.read_text()) if checkpoint_path.exists() else None
    if checkpoint and checkpoint.get("config_sha256") != config_hash:
        raise ValueError("Config changed since checkpoint; choose a fresh output_dir")
    completed, raw_rows = _load_prior_raw(raw_path)
    if any(row.get("config_sha256") != config_hash for row in raw_rows):
        raise ValueError("Raw output log was created with a different experiment config")
    if checkpoint and not set(checkpoint.get("completed_request_ids", [])).issubset(completed):
        raise ValueError("Checkpoint claims outputs absent from the raw log; refusing resume")

    if is_mock and not isinstance(config.get("mock_response"), str):
        raise ValueError("mock_response must be a raw response string")
    latest_raw_by_id = {row["request_id"]: row for row in raw_rows}
    predictions: list[dict[str, Any]] = [
        _prediction_from_raw(latest_raw_by_id[rid]) for rid in sorted(latest_raw_by_id)
    ]
    # Repair a potentially interrupted prediction mirror from the append-only log.
    with prediction_path.open("w", encoding="utf-8") as f:
        for prediction in predictions:
            f.write(json.dumps(prediction, ensure_ascii=False) + "\n")
    request_by_id = {r.request_id: r for r in all_requests}
    unknown = completed - set(request_by_id)
    if unknown:
        raise ValueError("Output directory contains requests outside this manifest")

    # Import/load the real backend only after explicit auth + reviewer gate,
    # weights existence, local-only, manifest, and resume checks have passed.
    if not is_mock and any(r.request_id not in completed for r in requests):
        adapter.load()

    with raw_path.open("a", encoding="utf-8") as raw_file:
        for request in requests:
            if request.request_id in completed:
                continue
            started = time.monotonic()
            try:
                raw = adapter.generate(request)
                parsed = parse_response(raw, prompt_mode)
                error = parsed.parse_error
            except Exception as exc:  # keep a resumable error record
                raw = ""
                parsed = ParsedResponse("invalid_response", None, (), (), None, False, str(exc))
                error = str(exc)
            elapsed_ms = round((time.monotonic() - started) * 1000, 3)
            record = {
                "request_id": request.request_id,
                "config_sha256": config_hash,
                "model_id": adapter.model_id,
                "prompt_version": request.prompt_version,
                "prompt_sha256": hashlib.sha256(request.prompt.encode()).hexdigest(),
                "input_frame_count": len(request.ordered_frame_paths),
                "raw_output": raw,
                "parsed_response": asdict(parsed),
                "response_valid": parsed.valid,
                "error": error,
                "elapsed_ms": elapsed_ms,
                "created_utc": datetime.now(timezone.utc).isoformat(),
                "mock_only": is_mock,
            }
            raw_file.write(json.dumps(record, ensure_ascii=False) + "\n")
            raw_file.flush()
            raw_rows.append(record)
            completed.add(request.request_id)
            prediction = _prediction_from_raw(record)
            predictions.append(prediction)
            with prediction_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(prediction, ensure_ascii=False) + "\n")
            _atomic_json(checkpoint_path, {
                "config_sha256": config_hash,
                "completed_request_ids": sorted(completed),
                "last_completed_request_id": request.request_id,
                "mock_only": is_mock,
            })

    if completed == expected_ids:
        # Analysis join is created only after outputs exist; it is never adapter input.
        private_by_id = {row["request_id"]: row for row in private_join}
        pred_by_id = {row["request_id"]: row for row in predictions}
        analysis_path = output_dir / "analysis_rows.jsonl"
        with analysis_path.open("w", encoding="utf-8") as f:
            for rid in sorted(expected_ids):
                f.write(json.dumps({**private_by_id[rid], **pred_by_id[rid]}, ensure_ascii=False) + "\n")
    return {
        "output_dir": str(output_dir),
        "requested": len(requests),
        "total_manifest_requests": len(all_requests),
        "completed": len(completed),
        "new_mock_calls": len(adapter.calls) if isinstance(adapter.calls, list) else 0,
        "new_calls": len(adapter.calls) if isinstance(adapter.calls, list) else adapter.calls,
        "mock_only": is_mock,
        "real_inference": not is_mock,
        "analysis_join_written": completed == expected_ids,
    }


def _prediction_from_raw(record: dict[str, Any]) -> dict[str, Any]:
    parsed = record.get("parsed_response", {})
    return {
        "request_id": record["request_id"],
        "answer": parsed.get("answer", "invalid_response"),
        "confidence": parsed.get("confidence"),
        "observed_evidence": parsed.get("observed_evidence", []),
        "missing_evidence": parsed.get("missing_evidence", []),
        "requested_observation": parsed.get("requested_observation"),
        "explanation": parsed.get("explanation"),
        "response_valid": bool(record.get("response_valid", False)),
        "parse_error": parsed.get("parse_error"),
        "mock_only": bool(record.get("mock_only", True)),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--max-requests", type=int, help="For bounded offline smoke tests")
    parser.add_argument("--resume", action="store_true", help="Resume from raw log/checkpoint in output_dir")
    parser.add_argument("--authorize-real", action="store_true", help="Enable gated local model inference")
    parser.add_argument("--reviewer-gate", type=Path, help="JSON file marked PASS by two independent reviewers")
    parser.add_argument("--automated-validation-gate", type=Path,
                        help="separate simulator-grounded exploratory gate; does not change human-review result")
    args = parser.parse_args(argv)
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if not args.resume:
        out = Path(config["output_dir"])
        if not out.is_absolute():
            out = (Path.cwd() / out).resolve()
        if (out / "raw_outputs.jsonl").exists() or (out / "checkpoint.json").exists():
            raise SystemExit("Output already exists; use --resume or select a fresh output_dir")
    try:
        print(json.dumps(run_experiment(config, args.config.resolve(), args.max_requests,
                                        args.authorize_real, args.reviewer_gate,
                                        args.automated_validation_gate), indent=2))
    except (ValueError, RuntimeError, KeyError, PermissionError, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc
    return 0


if __name__ == "__main__":
    sys.exit(main())
