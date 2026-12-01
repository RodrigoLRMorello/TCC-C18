import unittest

from production import selected
from production.support import increment


class ProductionTests(unittest.TestCase):
    def test_comparisons(self):
        for function, expected in (
            (selected.less, False), (selected.less_equal, True),
            (selected.greater, False), (selected.greater_equal, True),
            (selected.equal, True), (selected.not_equal, False),
        ):
            with self.subTest(function=function.__name__):
                self.assertEqual(function(2, 2), expected)

    def test_logic(self):
        self.assertFalse(selected.conjunction(True, False))
        self.assertTrue(selected.disjunction(True, False))
        self.assertTrue(selected.true_value())
        self.assertFalse(selected.false_value())
        self.assertTrue(selected.logical_not(False))

    def test_arithmetic(self):
        self.assertEqual(selected.add(3, 2), 5)
        self.assertEqual(selected.subtract(3, 2), 1)
        self.assertEqual(selected.multiply(6, 2), 12)
        self.assertEqual(selected.divide(6, 2), 3)
        self.assertEqual(selected.constant(), 5)
        self.assertEqual(selected.negate(5), -5)

    def test_imported_unselected_production(self):
        self.assertEqual(selected.dependency(3), 4)
        self.assertEqual(increment(7), 8)
