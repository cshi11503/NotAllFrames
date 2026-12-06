"""Provider-neutral request/response contract. This module performs no inference."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol, Sequence
import json

Answer = Literal["yes", "no", "insufficient_evidence"]


@dataclass(frozen=True)
class InferenceRequest:
    sample_id: str
    question: str
    prompt_version: str
    ordered_frame_paths: tuple[str, ...] = ()
    video_path: str | None = None
    video_fps: float | None = None


@dataclass(frozen=True)
class InferenceTurn:
    """One chronological observation batch in a persistent model session."""
    session_id: str
    turn_index: int
    question: str
    new_frame_paths: tuple[str, ...]
    prompt_version: str


@dataclass(frozen=True)
class InferenceResponse:
    answer: Answer
    confidence: float
    observed_evidence: tuple[str, ...]
    missing_evidence: tuple[str, ...]
    requested_observation: str | None


class ModelAdapter(Protocol):
    model_id: str

    def generate(self, request: InferenceRequest) -> str: ...

    def generate_turn(self, request: InferenceTurn) -> str: ...


def make_prompt(question: str) -> str:
    """Prompt has no ground-truth label or critical interval fields."""
    return (
        "Use only the ordered visual observations supplied. Do not infer an event "
        "solely from an expected outcome. Return one JSON object with keys: answer "
        "(yes, no, or insufficient_evidence), confidence (0 to 1), observed_evidence "
        "(array of concise visible facts), missing_evidence (array), and "
        "requested_observation (a specific additional view/time needed, or null). "
        f"Question: {question}"
    )


def make_recovery_prompt(question: str) -> str:
    return (
        "New ordered visual observations are now available. Reassess the same question "
        "using all observations in this conversation, and revise your answer if the "
        "new evidence changes it. Return the required JSON object. "
        f"Question: {question}"
    )


def parse_response(raw: str) -> InferenceResponse:
    try:
        value = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Response must be valid JSON") from exc
    required = {"answer", "confidence", "observed_evidence", "missing_evidence", "requested_observation"}
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError(f"Response keys must be exactly {sorted(required)}")
    if value["answer"] not in {"yes", "no", "insufficient_evidence"}:
        raise ValueError("Invalid answer")
    confidence = value["confidence"]
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
        raise ValueError("confidence must be a number in [0, 1]")
    for key in ("observed_evidence", "missing_evidence"):
        if not isinstance(value[key], list) or not all(isinstance(x, str) for x in value[key]):
            raise ValueError(f"{key} must be an array of strings")
    requested = value["requested_observation"]
    if requested is not None and not isinstance(requested, str):
        raise ValueError("requested_observation must be a string or null")
    return InferenceResponse(value["answer"], float(confidence), tuple(value["observed_evidence"]), tuple(value["missing_evidence"]), requested)


class DisabledAdapter:
    """Placeholder for optional local/hosted providers; cannot make a call."""

    def __init__(self, model_id: str):
        self.model_id = model_id

    def generate(self, request: InferenceRequest) -> str:
        raise RuntimeError("Inference disabled: no model weights or hosted credentials are configured")

    def generate_turn(self, request: InferenceTurn) -> str:
        raise RuntimeError("Inference disabled: no model weights or hosted credentials are configured")


class Qwen25VL7BAdapter(DisabledAdapter):
    """Reserved Qwen2.5-VL-7B-Instruct adapter; loading is intentionally absent."""

    def __init__(self):
        super().__init__("Qwen/Qwen2.5-VL-7B-Instruct")


class HostedMultimodalAdapter(DisabledAdapter):
    """Reserved hosted adapter; never reads credentials or performs paid calls."""

    def __init__(self, provider: str = "unset"):
        super().__init__(f"hosted:{provider}")
