"""Strategy-neutral budget interface; no observation-selection algorithms run here."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class AcquisitionStrategy(str, Enum):
    RANDOM = "random"
    UNIFORM = "uniform"
    MOTION_BASED = "motion_based"
    QUESTION_GUIDED = "question_guided"
    PHYSICAL_CONSTRAINT_GUIDED = "physical_constraint_guided"
    PRIVILEGED_ORACLE = "privileged_oracle"


@dataclass(frozen=True)
class ObservationBudget:
    max_frames: int
    frame_cost: float = 1.0
    max_total_cost: float | None = None

    def __post_init__(self) -> None:
        if self.max_frames < 0 or self.frame_cost <= 0:
            raise ValueError("max_frames must be nonnegative and frame_cost positive")
        if self.max_total_cost is not None and self.max_total_cost < 0:
            raise ValueError("max_total_cost must be nonnegative")


@dataclass(frozen=True)
class SelectionRequest:
    candidate_ids: tuple[int, ...]
    already_observed_ids: tuple[int, ...]
    budget: ObservationBudget
    strategy: AcquisitionStrategy
    question: str | None = None


@dataclass(frozen=True)
class SelectionResult:
    selected_ids: tuple[int, ...]
    declared_cost: float


class EvidenceSelector(Protocol):
    strategy: AcquisitionStrategy

    def select(self, request: SelectionRequest) -> SelectionResult:
        """Choose candidate observations without access to hidden labels or traces."""


def validate_selection(request: SelectionRequest, result: SelectionResult) -> None:
    """Enforce shared frame and cost budgets, independent of strategy implementation."""
    if len(result.selected_ids) != len(set(result.selected_ids)):
        raise ValueError("selection contains duplicate observation IDs")
    if set(result.selected_ids) & set(request.already_observed_ids):
        raise ValueError("selection repeats an already observed frame")
    if not set(result.selected_ids).issubset(request.candidate_ids):
        raise ValueError("selection contains an ID outside the public candidate set")
    if len(result.selected_ids) > request.budget.max_frames:
        raise ValueError("selection exceeds the frame budget")
    computed_cost = len(result.selected_ids) * request.budget.frame_cost
    if abs(result.declared_cost - computed_cost) > 1e-9:
        raise ValueError("declared cost does not match frame count and per-frame cost")
    if request.budget.max_total_cost is not None and computed_cost > request.budget.max_total_cost:
        raise ValueError("selection exceeds the total acquisition-cost budget")
