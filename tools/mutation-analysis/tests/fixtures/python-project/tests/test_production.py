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

    def test_arithmetic(self):
        self.assertEqual(selected.add(3, 2), 5)
        self.assertEqual(selected.subtract(3, 2), 1)

    def test_imported_unselected_production(self):
        self.assertEqual(selected.dependency(3), 4)
        self.assertEqual(increment(7), 8)
