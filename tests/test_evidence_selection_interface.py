import unittest

from src.evidence_selection import (
    AcquisitionStrategy, ObservationBudget, SelectionRequest, SelectionResult,
    validate_selection,
)


class EvidenceSelectionInterfaceTests(unittest.TestCase):
    def setUp(self):
        self.request = SelectionRequest(
            candidate_ids=(1, 2, 3, 4), already_observed_ids=(1,),
            budget=ObservationBudget(max_frames=2, frame_cost=1.5, max_total_cost=3),
            strategy=AcquisitionStrategy.RANDOM,
        )

    def test_valid_selection_obeys_shared_frame_and_cost_budget(self):
        validate_selection(self.request, SelectionResult((2, 3), 3.0))

    def test_rejects_budget_overrun_duplicates_and_privileged_ids(self):
        for result in (SelectionResult((2, 3, 4), 4.5), SelectionResult((2, 2), 3.0),
                       SelectionResult((9,), 1.5), SelectionResult((1,), 1.5),
                       SelectionResult((2,), 9.0)):
            with self.subTest(result=result), self.assertRaises(ValueError):
                validate_selection(self.request, result)


if __name__ == "__main__":
    unittest.main()
