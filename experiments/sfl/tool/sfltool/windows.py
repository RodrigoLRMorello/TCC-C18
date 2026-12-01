"""Module 6: temporal windows at FILE level.

Rules (docs/sfl-experiment-rules-pt-br.md):
    A1  anchor = committer date of the buggy commit, in UTC (from the inventory).
    A2  windows of 3, 6, 9 and 12 calendar months back from the anchor, limits
        included; a day missing in the target month becomes the last day of that
        month (May 31 - 3 months = Feb 28 or 29); plus the full history.
    A3  main line of history (--first-parent), following renames; merge commits
        measured against their first parent.
    A4  a real modification adds or removes at least one non-whitespace line;
        pure moves and whitespace-only changes count 0 / 0.
A statement stays in a window when its FILE had a real modification inside it.

The history command is the same as in inventory/collect-file-history.py (stage 2).
"""

import calendar
import subprocess
from datetime import datetime, timezone

WINDOWS = ["completa", 12, 9, 6, 3]
COMMIT_MARK = "@@commit "


class WindowError(Exception):
    """History that cannot be trusted: stop instead of filtering with wrong dates."""


def parse_utc(text):
    """'2019-01-17T08:23:49Z' or any ISO date with an offset -> aware datetime in UTC."""
    moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise WindowError(f"date without a time zone: {text}")
    return moment.astimezone(timezone.utc)


def months_before(moment, months):
    """Rule A2: the same day and time `months` calendar months earlier, clamped."""
    month_index = moment.year * 12 + (moment.month - 1) - months
    year, month = divmod(month_index, 12)
    month += 1
    day = min(moment.day, calendar.monthrange(year, month)[1])
    return moment.replace(year=year, month=month, day=day)


def last_real_change(repo, commit, path):
    """Date (UTC) of the newest real modification of `path` up to `commit` (A3, A4)."""
    result = subprocess.run(
        ["git", "-C", str(repo), "log", "--first-parent", "--diff-merges=first-parent",
         "--follow", "-w", "--numstat", f"--format={COMMIT_MARK}%H %cI", commit, "--", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise WindowError(f"git log failed for {path} at {commit[:8]}: {result.stderr.strip()}")

    date, changed = None, 0
    for line in result.stdout.splitlines():  # newest commit first
        if line.startswith(COMMIT_MARK):
            if date is not None and changed > 0:
                return date
            date, changed = parse_utc(line[len(COMMIT_MARK):].split(" ", 1)[1]), 0
        elif line.strip() and date is not None:
            added, removed, _ = line.split("\t", 2)
            if added == "-" or removed == "-":
                raise WindowError(f"binary change to {path}")
            changed += int(added) + int(removed)
    if date is not None and changed > 0:
        return date
    raise WindowError(f"{path}: no real modification up to {commit[:8]}")


def smallest_window(anchor, last_change):
    """Smallest window that contains the change: 3, 6, 9, 12 or 'completa'."""
    if last_change > anchor:
        raise WindowError(f"change dated after the anchor: {last_change} > {anchor}")
    for months in (3, 6, 9, 12):
        if last_change >= months_before(anchor, months):
            return months
    return "completa"


def in_window(file_window, window):
    """Is a file whose smallest window is `file_window` inside `window`?"""
    if window == "completa":
        return True
    return file_window != "completa" and file_window <= window
