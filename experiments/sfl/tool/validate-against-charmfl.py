"""Validation 3: our spectrum against CharmFL's on the same bug (luigi-3).

Usage: python validate-against-charmfl.py ../results/luigi-3-ranking.csv \
           ../bugs/luigi-3/charmfl-results.json

For every statement in our full ranking, compares with CharmFL:
    Ochiai rounded to 2 decimals (CharmFL's precision) and Wong2 = ef - ep (exact).
Expected differences, all from CharmFL's per-function contexts (rules doc §2):
    - lines run by unittest setUp/tearDown: CharmFL credits them to the PREVIOUS test,
      we credit them to the test case they belong to (rule P7);
    - lines run by inherited test methods, which CharmFL drops.
The run prints every difference so each one can be explained by hand.
"""

import csv
import json
import sys


def charmfl_lines(path):
    with open(path, encoding="utf-8") as handle:
        report = json.load(handle)
    lines = {}
    for file in report["files"]:
        for klass in file["classes"]:
            for method in klass["methods"]:
                for statement in method["statements"]:
                    lines[(file["relativePath"], int(statement["line"]))] = statement
    return lines


def main():
    if len(sys.argv) != 3:
        print("usage: validate-against-charmfl.py <ranking.csv> <charmfl-results.json>",
              file=sys.stderr)
        return 1
    with open(sys.argv[1], encoding="utf-8", newline="") as handle:
        ours = {(row["arquivo"], int(row["linha"])): row for row in csv.DictReader(handle)}
    theirs = charmfl_lines(sys.argv[2])

    same, different, missing = [], [], []
    for key, row in sorted(ours.items()):
        other = theirs.get(key)
        if other is None:
            missing.append(key)
            continue
        ochiai_ok = round(float(row["ochiai"]), 2) == other["och"]
        wong2_ok = int(row["ef"]) - int(row["ep"]) == other["wong2"]
        (same if ochiai_ok and wong2_ok else different).append(key)

    print(f"{len(ours)} statements in our full ranking: {len(same)} identical to CharmFL, "
          f"{len(different)} different, {len(missing)} absent from CharmFL")
    for key in different:
        row, other = ours[key], theirs[key]
        print(f"  {key[0]}:{key[1]}  ours ef={row['ef']} ep={row['ep']} "
              f"och={float(row['ochiai']):.2f} | CharmFL och={other['och']} wong2={other['wong2']}")
    for key in missing:
        print(f"  {key[0]}:{key[1]}  absent from CharmFL")
    return 0


if __name__ == "__main__":
    sys.exit(main())
