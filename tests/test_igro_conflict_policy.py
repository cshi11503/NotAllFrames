from fractions import Fraction
import unittest

from src.igro_conflict_policy import History, graph_at_time, _select_graph_time


def history(history_id, answer, x0, x1=None):
    if x1 is None:
        x1 = x0
    return History(history_id, answer, (
        (Fraction(0), (Fraction(x0), Fraction(0))),
        (Fraction(1), (Fraction(x1), Fraction(0))),
    ))


class IgroConflictGraphTests(unittest.TestCase):
    def test_disjoint_observation_regions_guarantee_pair_elimination(self):
        c = history("c", "contact", 0)
        n = history("n", "non_contact", 1)
        result = graph_at_time([c], [n], Fraction(1, 2), Fraction(1, 10))
        self.assertEqual(result["initial_conflict_edges"], 1)
        self.assertEqual(result["guaranteed_pairwise_separated_edges"], 1)
        self.assertEqual(result["worst_case_remaining_conflict_edges"], 0)

    def test_overlapping_regions_leave_the_opposing_edge_in_worst_case(self):
        c = history("c", "contact", 0)
        n = history("n", "non_contact", Fraction(1, 10))
        result = graph_at_time([c], [n], Fraction(1, 2), Fraction(1, 10))
        self.assertEqual(result["guaranteed_pairwise_separated_edges"], 0)
        self.assertEqual(result["worst_case_remaining_conflict_edges"], 1)

    def test_multi_history_graph_measures_worst_case_edge_contraction(self):
        contacts = [history("c0", "contact", 0), history("c1", "contact", 10)]
        noncontacts = [history("n0", "non_contact", Fraction(1, 10)),
                       history("n1", "non_contact", Fraction(101, 10))]
        result = graph_at_time(contacts, noncontacts, Fraction(1, 2), Fraction(1, 10))
        self.assertEqual(result["initial_conflict_edges"], 4)
        self.assertEqual(result["guaranteed_pairwise_separated_edges"], 2)
        self.assertEqual(result["worst_case_remaining_conflict_edges"], 1)
        selected, _, note = _select_graph_time(contacts, noncontacts, [Fraction(1, 2)], Fraction(1, 10))
        self.assertIsNotNone(selected)
        self.assertEqual(note, "multi-history conflict-graph selection")

    def test_single_pair_is_explicitly_pairwise_baseline(self):
        c = history("c", "contact", 0)
        n = history("n", "non_contact", 1)
        selected, _, note = _select_graph_time([c], [n], [Fraction(1, 2)], Fraction(1, 10))
        self.assertIsNotNone(selected)
        self.assertEqual(note, "one opposing pair: graph rule reduces to the existing pairwise selector")


if __name__ == "__main__":
    unittest.main()
