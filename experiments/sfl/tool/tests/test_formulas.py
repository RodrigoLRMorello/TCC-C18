"""Validation 1: the toy example, with every value computed by hand beforehand.

Four statements, three test cases; T1 fails, T2 and T3 pass (F = 1, P = 2):

            T1 (fail)  T2 (pass)  T3 (pass)    ef  ep
    L1         x          x          x          1   2
    L2         x          x                     1   1
    L3 (bug)   x                                1   0
    L4                               x          0   1

    Ochiai    L1 = 1/sqrt(3) = 0.577350   L2 = 1/sqrt(2) = 0.707107   L3 = 1   L4 = 0
    Tarantula L1 = 1/(1+1)   = 0.5        L2 = 1/(1+0.5) = 0.666667   L3 = 1   L4 = 0
    Jaccard   L1 = 1/3                    L2 = 1/2                    L3 = 1   L4 = 0
"""

import math
import unittest

from sfltool.formulas import Counts, counts, jaccard, ochiai, score, tarantula
from sfltool.spectrum import Spectrum

TOY = Spectrum(
    failed=frozenset({"T1"}),
    passed=frozenset({"T2", "T3"}),
    executions={
        ("m.py", 1): frozenset({"T1", "T2", "T3"}),
        ("m.py", 2): frozenset({"T1", "T2"}),
        ("m.py", 3): frozenset({"T1"}),
        ("m.py", 4): frozenset({"T3"}),
    },
    statements={"m.py": (1, 2, 3, 4)},
)


class CountsTest(unittest.TestCase):
    def test_toy_counts(self):
        result = counts(TOY)
        self.assertEqual(result[("m.py", 1)], Counts(ef=1, ep=2, nf=0, np=0))
        self.assertEqual(result[("m.py", 2)], Counts(ef=1, ep=1, nf=0, np=1))
        self.assertEqual(result[("m.py", 3)], Counts(ef=1, ep=0, nf=0, np=2))
        self.assertEqual(result[("m.py", 4)], Counts(ef=0, ep=1, nf=1, np=1))


class FormulasTest(unittest.TestCase):
    def setUp(self):
        self.c = counts(TOY)

    def line(self, number):
        return self.c[("m.py", number)]

    def test_ochiai(self):
        self.assertAlmostEqual(ochiai(self.line(1)), 1 / math.sqrt(3))
        self.assertAlmostEqual(ochiai(self.line(2)), 1 / math.sqrt(2))
        self.assertEqual(ochiai(self.line(3)), 1.0)
        self.assertEqual(ochiai(self.line(4)), 0.0)

    def test_tarantula(self):
        self.assertAlmostEqual(tarantula(self.line(1)), 0.5)
        self.assertAlmostEqual(tarantula(self.line(2)), 2 / 3)
        self.assertEqual(tarantula(self.line(3)), 1.0)
        self.assertEqual(tarantula(self.line(4)), 0.0)

    def test_jaccard(self):
        self.assertAlmostEqual(jaccard(self.line(1)), 1 / 3)
        self.assertAlmostEqual(jaccard(self.line(2)), 1 / 2)
        self.assertEqual(jaccard(self.line(3)), 1.0)
        self.assertEqual(jaccard(self.line(4)), 0.0)

    def test_zero_denominators_give_zero(self):
        nothing = Counts(ef=0, ep=0, nf=0, np=0)
        for formula in (ochiai, tarantula, jaccard):
            self.assertEqual(formula(nothing), 0.0)

    def test_tarantula_without_passing_tests(self):
        only_failures = Counts(ef=1, ep=0, nf=1, np=0)  # P = 0
        self.assertEqual(tarantula(only_failures), 1.0)

    def test_rounding_removes_floating_point_noise(self):
        # Two ways of getting 1/sqrt(2) must tie after rounding to 12 decimals (C4).
        self.assertEqual(round(math.sqrt(0.5), 12), round(1 / math.sqrt(2), 12))
        self.assertEqual(score("ochiai", self.line(2)), round(1 / math.sqrt(2), 12))


if __name__ == "__main__":
    unittest.main()
