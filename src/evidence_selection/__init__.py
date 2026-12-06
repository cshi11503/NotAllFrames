"""Interfaces for future budgeted evidence acquisition experiments."""

from .interface import (
    AcquisitionStrategy,
    ObservationBudget,
    SelectionRequest,
    SelectionResult,
    EvidenceSelector,
    validate_selection,
)

__all__ = [
    "AcquisitionStrategy", "ObservationBudget", "SelectionRequest",
    "SelectionResult", "EvidenceSelector", "validate_selection",
]
