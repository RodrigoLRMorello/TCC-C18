"""Module 4: ranking with the three tie rules.

Rule C5: every statement gets three positions. Statements with the same score form a
tied group that occupies a block of positions; inside it:
    optimistic   the best position of the group  (1, 2, 2, 4: "1224")
    average      the middle of the group         (1, 2.5, 2.5, 4)
    pessimistic  the worst position of the group (1, 3, 3, 4: "1334")
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Position:
    optimistic: int
    average: float
    pessimistic: int


def positions(scores):
    """{key: score} -> {key: Position}, highest score first."""
    ordered = sorted(scores.values(), reverse=True)
    group_size, group_end = {}, {}
    for index, value in enumerate(ordered, start=1):
        group_size[value] = group_size.get(value, 0) + 1
        group_end[value] = index

    result = {}
    for key, value in scores.items():
        last = group_end[value]
        first = last - group_size[value] + 1
        result[key] = Position(optimistic=first, average=(first + last) / 2, pessimistic=last)
    return result
