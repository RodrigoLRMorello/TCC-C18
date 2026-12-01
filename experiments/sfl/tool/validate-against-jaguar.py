"""Validation 2: our formulas and ranking against Jaguar2's own output (Csv-1, Java).

Usage: python validate-against-jaguar.py ../bugs/csv-1/jaguar2.csv

jaguar2.csv has no header: class, line, cef, cnf, cep, cnp, ochiai (6 decimals).
Checks:
    1. our Ochiai, computed from Jaguar2's four counts, equals Jaguar2's Ochiai
       (to its 6 printed decimals) on every line;
    2. the Csv-1 bug (ExtendedBufferedReader, line 58) gets the positions recorded in
       the Java rules (§7): 103 / 105 / 107.
"""

import csv
import sys

from sfltool.formulas import Counts, ochiai, score
from sfltool.ranking import Position, positions

BUG = ("org/apache/commons/csv/ExtendedBufferedReader", 58)
EXPECTED = Position(103, 105.0, 107)


def main():
    if len(sys.argv) != 2:
        print(__doc__.splitlines()[2], file=sys.stderr)
        return 1
    with open(sys.argv[1], encoding="utf-8", newline="") as handle:
        rows = list(csv.reader(handle))

    counts, jaguar = {}, {}
    for name, line, cef, cnf, cep, cnp, value in rows:
        key = (name, int(line))
        counts[key] = Counts(ef=int(cef), ep=int(cep), nf=int(cnf), np=int(cnp))
        jaguar[key] = float(value)

    worst = max(abs(round(ochiai(c), 6) - jaguar[key]) for key, c in counts.items())
    mismatches = [key for key, c in counts.items() if round(ochiai(c), 6) != jaguar[key]]
    print(f"{len(counts)} lines; Ochiai mismatches at 6 decimals: {len(mismatches)}; "
          f"largest difference: {worst:.1e}")

    bug = positions({key: score("ochiai", c) for key, c in counts.items()})[BUG]
    print(f"Csv-1 line 58: positions {bug.optimistic} / {bug.average} / {bug.pessimistic} "
          f"(expected {EXPECTED.optimistic} / {EXPECTED.average} / {EXPECTED.pessimistic})")
    return 0 if not mismatches and bug == EXPECTED else 1


if __name__ == "__main__":
    sys.exit(main())
