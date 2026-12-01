"""Ranking with the three tie rules (C5) and the metrics (C1, C2, C6), by hand."""

import unittest

from sfltool.formulas import counts, score
from sfltool.metrics import bug_position, exam, ground_truth_statements, parse_ground_truth
from sfltool.ranking import Position, positions
from sfltool.spectrum import Spectrum
from tests.test_formulas import TOY


class PositionsTest(unittest.TestCase):
    def test_no_ties(self):
        result = positions({"a": 0.9, "b": 0.5, "c": 0.1})
        self.assertEqual(result["a"], Position(1, 1.0, 1))
        self.assertEqual(result["c"], Position(3, 3.0, 3))

    def test_tie_in_the_middle(self):
        # Scores 1, 0.5, 0.5, 0.2: optimistic 1 2 2 4, average 1 2.5 2.5 4,
        # pessimistic 1 3 3 4.
        result = positions({"a": 1.0, "b": 0.5, "c": 0.5, "d": 0.2})
        self.assertEqual(result["b"], Position(2, 2.5, 3))
        self.assertEqual(result["c"], Position(2, 2.5, 3))
        self.assertEqual(result["d"], Position(4, 4.0, 4))

    def test_everything_tied(self):
        result = positions({key: 0.0 for key in "abcd"})
        self.assertEqual(result["a"], Position(1, 2.5, 4))

    def test_toy_example_ranks_the_bug_first(self):
        c = counts(TOY)
        ranked = {key: value for key, value in c.items() if value.ef > 0}  # L4 has ef 0
        for formula in ("ochiai", "tarantula", "jaccard"):
            result = positions({key: score(formula, ranked[key]) for key in ranked})
            self.assertEqual(result[("m.py", 3)], Position(1, 1.0, 1))
            self.assertEqual(result[("m.py", 1)], Position(3, 3.0, 3))


class MetricsTest(unittest.TestCase):
    def test_parse_ground_truth(self):
        self.assertEqual(parse_ground_truth("luigi/parameter.py:1117;luigi/parameter.py:1118"),
                         [("luigi/parameter.py", 1117), ("luigi/parameter.py", 1118)])

    def test_continuation_line_maps_to_its_statement(self):
        spectrum = Spectrum(frozenset(), frozenset(), {}, {"m.py": (10, 12, 20)})
        truth = ground_truth_statements([("m.py", 11), ("m.py", 20), ("other.py", 5)],
                                        spectrum)
        self.assertEqual(truth, {("m.py", 10), ("m.py", 20)})  # other.py not measured

    def test_bug_position_is_the_best_ground_truth_statement(self):
        ranked = {"x": Position(5, 6.0, 7), "y": Position(2, 2.0, 2), "z": Position(1, 1, 1)}
        self.assertEqual(bug_position(ranked, {"x", "y"}), Position(2, 2.0, 2))

    def test_not_ranked(self):
        self.assertIsNone(bug_position({"x": Position(1, 1.0, 1)}, {"y"}))

    def test_exam_uses_the_full_ranking(self):
        self.assertEqual(exam(3, 120), 0.025)


if __name__ == "__main__":
    unittest.main()
