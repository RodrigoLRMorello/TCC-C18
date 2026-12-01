"""Module 5: ground truth and metrics.

Rules:
    P8  ground-truth lines are converted to the first line of their statement.
    C1  the bug position is the position of the best-ranked ground-truth statement.
    C2  if no ground-truth statement is in the ranking, the bug is "not ranked".
    C6  EXAM = position / number of statements in the FULL ranking (the same
        denominator in every window).
    C7  Top-n comes from the positions (position <= n).
"""

from .ranking import Position
from .spectrum import statement_of


def parse_ground_truth(text):
    """'luigi/parameter.py:1117;luigi/parameter.py:1118' -> [(path, line), ...]."""
    pairs = []
    for item in text.split(";"):
        path, _, line = item.rpartition(":")
        if not path or not line.isdigit():
            raise ValueError(f"bad ground-truth item: {item!r}")
        pairs.append((path, int(line)))
    return pairs


def ground_truth_statements(lines, spectrum):
    """Ground-truth lines mapped to statements (P8); lines of unmeasured files drop out."""
    result = set()
    for path, line in lines:
        file_statements = spectrum.statements.get(path)
        if not file_statements:
            continue
        statement = statement_of(line, list(file_statements))
        if statement is not None:
            result.add((path, statement))
    return result


def bug_position(ranked_positions, truth):
    """Rule C1 for each tie rule, or None when no ground-truth statement is ranked (C2)."""
    found = [ranked_positions[key] for key in truth if key in ranked_positions]
    if not found:
        return None
    return Position(optimistic=min(p.optimistic for p in found),
                    average=min(p.average for p in found),
                    pessimistic=min(p.pessimistic for p in found))


def exam(position, full_ranking_size):
    """Rule C6: share of the full ranking inspected until the bug."""
    return position / full_ranking_size
