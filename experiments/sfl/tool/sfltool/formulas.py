"""Module 3: counts and suspiciousness formulas.

Rules (docs/sfl-experiment-rules-pt-br.md and the Python rules):
    C4  Ochiai, Tarantula and Jaccard, computed from the four counts with full
        precision and rounded to 12 decimals before any comparison.
    P9  the four counts per statement: ef, nf (failing test cases that executed /
        did not execute it), ep, np (the same for passing test cases).

With F failing and P passing test cases:
    Ochiai    = ef / sqrt(F * (ef + ep))
    Tarantula = (ef / F) / ((ef / F) + (ep / P))
    Jaccard   = ef / (F + ep)
A zero denominator gives 0.
"""

import math
from dataclasses import dataclass

DECIMALS = 12


@dataclass(frozen=True)
class Counts:
    ef: int
    ep: int
    nf: int
    np: int


def counts(spectrum):
    """Counts of every statement executed by at least one counted test case."""
    total_failed, total_passed = len(spectrum.failed), len(spectrum.passed)
    result = {}
    for key, tests in spectrum.executions.items():
        ef = len(tests & spectrum.failed)
        ep = len(tests & spectrum.passed)
        result[key] = Counts(ef=ef, ep=ep, nf=total_failed - ef, np=total_passed - ep)
    return result


def ochiai(c):
    denominator = math.sqrt((c.ef + c.nf) * (c.ef + c.ep))
    return c.ef / denominator if denominator else 0.0


def tarantula(c):
    failed, passed = c.ef + c.nf, c.ep + c.np
    fail_ratio = c.ef / failed if failed else 0.0
    pass_ratio = c.ep / passed if passed else 0.0
    total = fail_ratio + pass_ratio
    return fail_ratio / total if total else 0.0


def jaccard(c):
    denominator = c.ef + c.nf + c.ep
    return c.ef / denominator if denominator else 0.0


FORMULAS = {"ochiai": ochiai, "tarantula": tarantula, "jaccard": jaccard}


def score(formula, c):
    """Rule C4: the value used for ranking, rounded to 12 decimals."""
    return round(FORMULAS[formula](c), DECIMALS)
